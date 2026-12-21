"""Fail when candidate or published release pins drift from their source files."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER_PIN = re.compile(
    r"@cnkang/qdrant-memory-launcher@((?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)(?:-[0-9A-Za-z.-]+)?)"
)


def _read(root: Path, relative: str) -> str:
    return (root / relative).read_text(encoding="utf-8")


def _json(root: Path, relative: str):
    return json.loads(_read(root, relative))


def _fail(path: str, found: str, expected: str, source: str) -> None:
    raise SystemExit(
        f"{path}: found {found}, expected {expected} from {source}. "
        f"Update {path} to match {source}."
    )


def _require(path: str, text: str, expected: str, source: str) -> None:
    if expected not in text:
        _fail(path, "missing pin", expected, source)


def _bundle_launcher(root: Path) -> str:
    pins = LAUNCHER_PIN.findall(_read(root, "integrations/dsh/bundle/index.js"))
    unique = list(dict.fromkeys(pins))
    if len(unique) != 1:
        _fail(
            "integrations/dsh/bundle/index.js",
            ",".join(unique) or "no launcher pin",
            "exactly one @cnkang/qdrant-memory-launcher@VERSION pin",
            "integrations/dsh/bundle/index.js",
        )
    return unique[0]


def _receipt(root: Path, version: str) -> dict:
    relative = f"launcher-releases/{version}.json"
    path = root / relative
    if not path.is_file():
        _fail(relative, "missing receipt", version, "the selected launcher pin")
    receipt = _json(root, relative)
    if receipt.get("version") != version:
        _fail(relative, str(receipt.get("version")), version, "the selected launcher pin")
    return receipt


def check(root: Path | str = ROOT) -> None:
    root = Path(root)
    channels = _json(root, "release-channels.json")
    published_bundle = channels["dsh_bundle"]
    published_workbuddy = channels["workbuddy"]

    bundle = _json(root, "integrations/dsh/bundle/package.json")
    lock = _json(root, "integrations/dsh/bundle/package-lock.json")
    candidate = bundle["version"]
    if lock.get("version") != candidate:
        _fail(
            "integrations/dsh/bundle/package-lock.json",
            str(lock.get("version")),
            candidate,
            "integrations/dsh/bundle/package.json",
        )
    lock_root = lock.get("packages", {}).get("", {}).get("version")
    if lock_root != candidate:
        _fail(
            "integrations/dsh/bundle/package-lock.json packages['']",
            str(lock_root),
            candidate,
            "integrations/dsh/bundle/package.json",
        )

    launcher_version = _bundle_launcher(root)
    launcher = _receipt(root, launcher_version)
    bundle_readme = _read(root, "integrations/dsh/bundle/README.md")
    _require(
        "integrations/dsh/bundle/README.md",
        bundle_readme,
        f"`{candidate}` candidate",
        "integrations/dsh/bundle/package.json",
    )
    _require(
        "integrations/dsh/bundle/README.md",
        bundle_readme,
        f"Launcher `{launcher_version}`",
        "integrations/dsh/bundle/index.js",
    )
    _require(
        "integrations/dsh/bundle/README.md",
        bundle_readme,
        f"Runtime `{launcher['runtime_version']}`",
        f"launcher-releases/{launcher_version}.json",
    )
    _require(
        "integrations/dsh/bundle/README.md",
        bundle_readme,
        published_bundle["published"],
        "release-channels.json dsh_bundle.published",
    )

    readiness = _read(root, "docs/dsh-native/release-readiness.md")
    heading = readiness.splitlines()[2] if len(readiness.splitlines()) > 2 else ""
    expected_heading = f"## {candidate} candidate (unpublished)"
    if heading != expected_heading:
        _fail(
            "docs/dsh-native/release-readiness.md",
            heading or "missing heading",
            expected_heading,
            "integrations/dsh/bundle/package.json",
        )
    _require(
        "docs/dsh-native/release-readiness.md",
        readiness,
        f"launcher-releases/{launcher_version}.json",
        "integrations/dsh/bundle/index.js",
    )

    workbuddy = _json(root, "integrations/workbuddy/connector-meta.json")
    mcp = _json(root, "integrations/workbuddy/mcp.json")
    skill = _json(root, "integrations/workbuddy/skill-source.json")
    spec = mcp["mcpServers"]["qdrant-memory"]["args"][1]
    workbuddy_launcher = spec.rsplit("@", 1)[-1]
    workbuddy_receipt = _receipt(root, workbuddy_launcher)
    guide = _read(root, "integrations/workbuddy/README.md")
    candidate_heading = f"### {workbuddy['version']} source candidate"
    if candidate_heading not in guide:
        _fail(
            "integrations/workbuddy/README.md",
            "missing candidate heading",
            candidate_heading,
            "integrations/workbuddy/connector-meta.json",
        )
    candidate_section = guide.split(candidate_heading, 1)[1].split("## Requirements", 1)[0]
    for value, source in (
        (workbuddy_launcher, "integrations/workbuddy/mcp.json"),
        (workbuddy_receipt["runtime_version"], f"launcher-releases/{workbuddy_launcher}.json"),
        (skill["version"], "integrations/workbuddy/skill-source.json"),
        (skill["commit"], "integrations/workbuddy/skill-source.json"),
    ):
        _require("integrations/workbuddy/README.md candidate section", candidate_section, value, source)

    published_docs = (
        "README.md",
        "README.zh-CN.md",
        "docs/dsh-integration.md",
        "docs/dsh-integration.zh-CN.md",
        "integrations/dsh/README.md",
        "docs/cross-harness-architecture.md",
        "docs/dsh-validation.md",
    )
    for relative in published_docs:
        text = _read(root, relative)
        current = text.split("## Historical records", 1)[0]
        _require(
            relative,
            current,
            published_bundle["published"],
            "release-channels.json dsh_bundle.published",
        )

    architecture = _read(root, "docs/cross-harness-architecture.md")
    bundle_row = next(
        (line for line in architecture.splitlines() if line.startswith("| DSH bundle |")),
        "",
    )
    if f"| DSH bundle | {published_bundle['published']} |" not in bundle_row:
        _fail(
            "docs/cross-harness-architecture.md",
            bundle_row or "missing DSH bundle row",
            f"| DSH bundle | {published_bundle['published']} |",
            "release-channels.json dsh_bundle.published",
        )

    readme = _read(root, "README.md")
    _require(
        "README.md",
        readme,
        f"workbuddy-v{published_workbuddy['published']}",
        "release-channels.json workbuddy.published",
    )


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    check(arguments[0] if arguments else ROOT)
    print("Release pins match their source files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
