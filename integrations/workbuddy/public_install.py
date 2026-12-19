"""Report whether this candidate can be tested through its exact public pins."""

import argparse
import importlib.util
import json
import os
import re
import tomllib
import urllib.error
import urllib.request
import sys
from pathlib import Path

# Support the script entry point and callers that load it by file path.
if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from integrations.workbuddy.launcher_pin import read_launcher_pin  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("workbuddy_pypi_query", ROOT / "scripts/pypi_release.py")
query = importlib.util.module_from_spec(spec)
spec.loader.exec_module(query)
release = query.release

EXTRA_EQUALS = re.compile(r"\bextra\s*==\s*[\"']([^\"']+)[\"']")
REQUIREMENT_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


LAUNCHER_NAME = "@cnkang/qdrant-memory-launcher"
DSH_LAUNCHER_PIN = re.compile(
    rf"""['"]{re.escape(LAUNCHER_NAME)}@((?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)(?:-rc\.[1-9]\d*)?)['"]""",
    re.ASCII,
)


def requirement_name(entry):
    """Return a PEP 503-normalized distribution name, or None when unparseable."""
    match = REQUIREMENT_NAME.match(entry)
    return re.sub(r"[-_.]+", "-", match.group(1)).lower() if match else None


def extra_gated(entry, optional):
    """Report whether every marker branch requires an extra that declares it."""
    requirement, separator, marker = entry.partition(";")
    name = requirement_name(requirement)
    if not separator or name is None:
        return False
    # An `or` branch that does not require a declared extra applies to plain
    # installs, so the whole requirement is unconditional for our purpose.
    # This splits on top-level ` or ` only: a nested parenthesised `or` is
    # rejected rather than parsed, which keeps the guard fail-closed without
    # taking a third-party dependency in this job.
    # Normalising the whitespace first keeps the split literal, so no
    # backtracking expression is needed and the accepted input is unchanged.
    for branch in " ".join(marker.split()).split(" or "):
        declared = EXTRA_EQUALS.findall(branch)
        if not declared or any(group not in optional for group in declared):
            return False
        if any(
            name not in {requirement_name(dep) for dep in optional[group]}
            for group in declared
        ):
            return False
    return True


def available(root):
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    data = release(project, False)
    if data is None:
        return False
    info = data["info"]
    # This check runs without third-party packages, so it compares the declared
    # runtime pins textually: every unconditional entry must be one of them and
    # every other entry must be extra-gated by an extra that declares it.
    declared = project["dependencies"]
    optional = project.get("optional-dependencies", {})
    published = info.get("requires_dist") or []
    missing = [dependency for dependency in declared if dependency not in published]
    unexpected = [
        entry
        for entry in published
        if entry not in declared and not extra_gated(entry, optional)
    ]
    if (
        info.get("name") != project["name"]
        or info.get("version") != project["version"]
        or missing
        or unexpected
        or "<!-- mcp-name: io.github.cnkang/qdrant-memory -->" not in info.get("description", "")
    ):
        raise ValueError("Conflicting public MCP version, ownership or Runtime dependency")
    return True


def registry_entry(base, pin):
    """Fetch one registry document for the exact pinned version; None when absent."""
    url = f"{base}/{pin['name']}/{pin['version']}"
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise


def mirror_entry(base, pin):
    """Best-effort fallback lookup: absence and transient failures are informational."""
    try:
        entry = registry_entry(base, pin)
    except OSError as exc:
        print(f"Registry {base} is unreachable ({type(exc).__name__}); its fallback entry was not verified")
        return None
    if entry is None:
        print(f"Registry {base} does not serve the pinned version; its fallback entry is inert")
    return entry


def dsh_launcher_pin(root):
    """Read only the immutable receipt selected by the DSH Bundle."""
    bundle = (root / "integrations/dsh/bundle/index.js").read_text(encoding="utf-8")
    pins = DSH_LAUNCHER_PIN.findall(bundle)
    if len(pins) != 1:
        raise ValueError("DSH Bundle must select one exact Launcher version")
    version, = pins
    directory = root / "launcher-releases"
    path = directory / f"{version}.json"
    if directory.is_symlink() or not path.is_file() or path.is_symlink():
        raise ValueError("DSH Bundle Launcher receipt is missing or is not a regular file")
    pin = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(pin, dict) or (pin.get("name"), pin.get("version")) != (LAUNCHER_NAME, version):
        raise ValueError("DSH Bundle Launcher receipt identity differs from the source pin")
    return pin


def launcher(root):
    """Verify the legacy default when no consumer is selected."""
    pin = json.loads((root / "launcher-source.json").read_text(encoding="utf-8"))
    return verify_launcher(root, pin)


def workbuddy_launcher(root):
    """Verify the receipt selected by the exact WorkBuddy connector command."""
    mcp = json.loads((root / "integrations/workbuddy/mcp.json").read_text(encoding="utf-8"))
    return verify_launcher(root, read_launcher_pin(root, mcp), mcp=mcp)


def verify_launcher(root, pin, *, mcp=None):
    """Check the chosen pin's public npm identity, integrity and mirror agreement."""
    if mcp is None:
        mcp = json.loads((root / "integrations/workbuddy/mcp.json").read_text(encoding="utf-8"))
    canonical, *mirrors = mcp["mcpServers"]["qdrant-memory"]["npmRegistries"]
    if canonical != "https://registry.npmjs.org":
        raise ValueError("The first npm registry must be the canonical registry")
    data = registry_entry(canonical, pin)
    if data is None:
        for base in mirrors:
            if mirror_entry(base, pin) is not None:
                raise ValueError(f"Registry {base} serves a launcher version that the canonical registry does not publish")
        return False
    if data.get("name") != pin["name"] or data.get("version") != pin["version"]:
        raise ValueError("Conflicting public launcher identity")
    if data.get("dist", {}).get("integrity") != pin["integrity"]:
        raise ValueError("Public launcher integrity differs from the checked-in pin")
    for base in mirrors:
        mirror = mirror_entry(base, pin)
        if mirror is not None and (mirror.get("name") != pin["name"] or mirror.get("version") != pin["version"] \
                or mirror.get("dist", {}).get("integrity") != pin["integrity"]):
            raise ValueError(f"Registry {base} serves a conflicting launcher payload")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-launcher", action="store_true")
    consumer = parser.add_mutually_exclusive_group()
    consumer.add_argument("--workbuddy-connector", action="store_true")
    consumer.add_argument("--dsh-bundle-launcher", action="store_true")
    args = parser.parse_args()
    if args.dsh_bundle_launcher and not args.require_launcher:
        parser.error("--dsh-bundle-launcher requires --require-launcher")
    exists = available(ROOT)
    if args.dsh_bundle_launcher:
        launcher_ok = verify_launcher(ROOT, dsh_launcher_pin(ROOT))
    elif args.workbuddy_connector:
        launcher_ok = workbuddy_launcher(ROOT)
    else:
        launcher_ok = launcher(ROOT)
    if output := os.environ.get("GITHUB_OUTPUT"):
        with open(output, "a", encoding="utf-8") as stream:
            stream.write(f"exists={str(exists).lower()}\n")
            stream.write(f"launcher={str(launcher_ok).lower()}\n")
    print("Exact public uvx acceptance required" if exists else "Public uvx acceptance: NOT VERIFIED (candidate not yet published; protected publish workflow must verify after PyPI approval)")
    print("Pinned public launcher verified" if launcher_ok else "Public launcher pin: NOT VERIFIED (the release must not ship before this pin is published)")
    if args.require_launcher and not launcher_ok:
        raise SystemExit("Pinned public launcher is not published; release assets must not be prepared")


if __name__ == "__main__":
    main()
