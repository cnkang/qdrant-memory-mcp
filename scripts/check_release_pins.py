"""Fail when candidate or published release pins drift from their source files."""

from __future__ import annotations

import json
import re
import sys
import tomllib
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
        _fail(
            relative, str(receipt.get("version")), version, "the selected launcher pin"
        )
    return receipt


VERSION = r"\d+\.\d+\.\d+(?:-[0-9A-Za-z]+(?:[.-][0-9A-Za-z]+)*)?"
INSTALL_DOCS = (
    "README.md",
    "README.zh-CN.md",
    "docs/quickstart.md",
    "docs/quickstart.zh-CN.md",
    "docs/dsh-integration.md",
    "docs/dsh-integration.zh-CN.md",
    "integrations/dsh/bundle/README.md",
    "integrations/workbuddy/README.md",
    "plugins/qdrant-memory/README.md",
    "plugins/qdrant-memory/README.zh-CN.md",
)
BILINGUAL_DOCS = (
    ("README.md", "README.zh-CN.md"),
    ("docs/quickstart.md", "docs/quickstart.zh-CN.md"),
    ("docs/dsh-integration.md", "docs/dsh-integration.zh-CN.md"),
    ("plugins/qdrant-memory/README.md", "plugins/qdrant-memory/README.zh-CN.md"),
    ("integrations/dsh/native/README.md", "integrations/dsh/native/README.zh-CN.md"),
)
HERMES_CATALOG = "https://github.com/NousResearch/hermes-agent/blob/main/plugin-catalog/qdrant-memory.yaml"


def _equal(path: str, found, expected, source: str) -> None:
    """Fail when two metadata values or documentation values differ."""
    if found != expected:
        _fail(path, str(found), str(expected), source)


def _version_key(version: str) -> tuple:
    """Return an ordering key for stable and numeric prerelease versions."""
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(?:-(.+))?", version)
    if not match:
        _fail(
            "release version",
            version,
            "MAJOR.MINOR.PATCH[-PRERELEASE]",
            "release metadata",
        )
    major, minor, patch, pre = match.groups()
    parts = tuple(
        (0, int(part), "") if part.isdigit() else (1, 0, part)
        for part in re.split(r"[.-]", pre or "")
        if part
    )
    return int(major), int(minor), int(patch), pre is None, parts


def _is_published(path: str, source: str, published: str) -> bool:
    """Return whether source is published, allowing only newer source candidates."""
    if source == published:
        return True
    if _version_key(source) < _version_key(published):
        _fail(
            path, source, f"{published} or a newer candidate", "release-channels.json"
        )
    return False


def _check_channel_launcher(root: Path, name: str, channel: dict) -> None:
    """Verify that a published component's Runtime matches its Launcher receipt."""
    receipt = _receipt(root, channel["published_launcher"])
    _equal(
        f"release-channels.json {name}.published_runtime",
        channel["published_runtime"],
        receipt["runtime_version"],
        f"launcher-releases/{channel['published_launcher']}.json",
    )


def _code(text: str) -> str:
    """Extract fenced code blocks, where installation commands are recorded."""
    return "\n".join(re.findall(r"```[^\n]*\n(.*?)\n```", text, re.DOTALL))


def _package_pins(text: str) -> set[str]:
    """Extract exact package installation pins from documentation."""
    pattern = (
        r"(?:qdrant-memory-mcp==|hermes-plugin-qdrant-memory(?:\[[a-z,]+\])?==|"
        r"@cnkang/qdrant-memory-(?:launcher|dsh-bundle)@)" + VERSION
    )
    return set(re.findall(pattern, text))


def check_documentation(root: Path | str = ROOT) -> None:
    """Check current installation documentation against recorded public releases."""
    root = Path(root)
    channels = _json(root, "release-channels.json")
    mcp, runtime = channels["mcp"], channels["runtime"]
    catalog, launcher = channels["hermes_catalog"], channels["launcher"]
    bundle, workbuddy = channels["dsh_bundle"], channels["workbuddy"]
    codex, skill = channels["codex"], channels["skill"]
    meta = "release-channels.json"

    project = tomllib.loads(_read(root, "pyproject.toml"))["project"]
    server = _json(root, "server.json")
    source = _json(root, "runtime-source.json")
    mcp_published = _is_published(
        "pyproject.toml", project["version"], mcp["published"]
    )
    _equal("server.json", server["name"], mcp["registry"], meta)
    for found in (server["version"], server["packages"][0]["version"]):
        _equal("server.json version", found, project["version"], "pyproject.toml")
    _equal(
        "pyproject.toml dependencies",
        project["dependencies"],
        [f"hermes-plugin-qdrant-memory[mcp]=={source['version']}"],
        "runtime-source.json",
    )
    if mcp_published:
        _equal("runtime-source.json", source["version"], mcp["published_runtime"], meta)
    lock = tomllib.loads(_read(root, "uv.lock"))["package"]
    for name, expected in (
        ("qdrant-memory-mcp", project["version"]),
        ("hermes-plugin-qdrant-memory", source["version"]),
    ):
        versions = [item["version"] for item in lock if item.get("name") == name]
        _equal(f"uv.lock {name}", versions, [expected], "pyproject.toml")

    for name in ("dsh_bundle", "workbuddy"):
        _check_channel_launcher(root, name, channels[name])
    _equal(
        f"{meta} launcher.published_runtime",
        launcher["published_runtime"],
        _receipt(root, launcher["published"])["runtime_version"],
        f"launcher-releases/{launcher['published']}.json",
    )
    managed = _json(root, "integrations/managed/package.json")["version"]
    _equal(
        "integrations/managed/runtime.json",
        _json(root, "integrations/managed/runtime.json")["version"],
        _receipt(root, managed)["runtime_version"],
        f"launcher-releases/{managed}.json",
    )
    for version in dict.fromkeys((launcher["published"], managed)):
        _require(
            "docs/desktop-only-compatibility-and-upgrade.md",
            _code(_read(root, "docs/desktop-only-compatibility-and-upgrade.md")),
            f"@cnkang/qdrant-memory-launcher@{version}",
            meta,
        )
    _require(
        "integrations/managed/README.md",
        _code(_read(root, "integrations/managed/README.md")),
        f"@cnkang/qdrant-memory-launcher@{managed}",
        "integrations/managed/package.json",
    )

    marketplace = _json(root, ".agents/plugins/marketplace.json")["plugins"]
    entry = next(
        (item for item in marketplace if item.get("name") == "qdrant-memory"), {}
    )
    _equal(
        ".agents/plugins/marketplace.json",
        entry.get("source", {}).get("sha"),
        codex["commit"],
        meta,
    )
    release_path = "plugins/qdrant-memory/release.json"
    release = _json(root, release_path)
    if _is_published(release_path, release["plugin_version"], codex["published"]):
        for key, channel_key in (
            ("mcp_distribution_version", "published_mcp"),
            ("runtime_version", "published_runtime"),
            ("skill_version", "published_skill"),
            ("skill_commit", "published_skill_commit"),
        ):
            _equal(f"{release_path} {key}", release[key], codex[channel_key], meta)
    for manifest in (
        "plugins/qdrant-memory/plugin.json",
        "plugins/qdrant-memory/.codex-plugin/plugin.json",
    ):
        _equal(
            manifest,
            _json(root, manifest)["version"],
            release["plugin_version"],
            release_path,
        )
    requirements = "plugins/qdrant-memory/requirements.txt"
    for requirement in (
        f"qdrant-memory-mcp=={release['mcp_distribution_version']}",
        f"hermes-plugin-qdrant-memory[mcp,local]=={release['runtime_version']}",
    ):
        if requirement not in _read(root, requirements).splitlines():
            _fail(requirements, "missing or different pin", requirement, release_path)
    embedded_path = "plugins/qdrant-memory/skills/qdrant-memory/SKILL.md"
    embedded = re.search(
        r'^\s+version:\s*["\']?([^"\'\s]+)', _read(root, embedded_path), re.M
    )
    _equal(
        embedded_path,
        embedded.group(1) if embedded else None,
        release["skill_version"],
        release_path,
    )

    mcp_pin = f"qdrant-memory-mcp=={mcp['published']}"
    bundle_pin = f"@cnkang/qdrant-memory-dsh-bundle@{bundle['published']}"
    for path in ("README.md", "README.zh-CN.md"):
        text = _read(root, path)
        for value in (
            mcp_pin,
            f"hermes-plugin-qdrant-memory[mcp]=={mcp['published_runtime']}",
            catalog["commit"],
            codex["commit"],
            f"workbuddy-v{workbuddy['published']}",
            launcher["published"],
            skill["snapshot"],
        ):
            _require(path, text, value, meta)

    for path in (
        "README.md",
        "README.zh-CN.md",
        "docs/quickstart.md",
        "docs/quickstart.zh-CN.md",
        "docs/hermes-compatibility.md",
    ):
        _require(path, _read(root, path), HERMES_CATALOG, meta)
    for value in (catalog["published"], catalog["commit"], catalog["fallback_commit"]):
        _require(
            "docs/hermes-compatibility.md",
            _read(root, "docs/hermes-compatibility.md"),
            value,
            meta,
        )

    for path in INSTALL_DOCS:
        code = _code(_read(root, path))
        allowed = {
            "qdrant-memory-mcp==": {mcp["published"]},
            "@cnkang/qdrant-memory-dsh-bundle@": {bundle["published"]},
            "@cnkang/qdrant-memory-launcher@": {
                bundle["published_launcher"],
                launcher["published"],
            },
        }
        if path == "integrations/workbuddy/README.md":
            allowed["@cnkang/qdrant-memory-launcher@"] = {
                workbuddy["published_launcher"]
            }
        for prefix, versions in allowed.items():
            for found in re.findall(re.escape(prefix) + f"({VERSION})", code):
                if found not in versions:
                    _fail(
                        path,
                        prefix + found,
                        ", ".join(sorted(prefix + v for v in versions)),
                        meta,
                    )
        if path in (
            "docs/dsh-integration.md",
            "docs/dsh-integration.zh-CN.md",
            "integrations/dsh/bundle/README.md",
        ):
            _require(path, code, bundle_pin, meta)

    workbuddy_guide = _read(root, "integrations/workbuddy/README.md")
    _require(
        "integrations/workbuddy/README.md",
        _code(workbuddy_guide),
        f"@cnkang/qdrant-memory-launcher@{workbuddy['published_launcher']}",
        meta,
    )
    _require(
        "integrations/workbuddy/README.md",
        workbuddy_guide,
        f"workbuddy-v{workbuddy['published']}",
        meta,
    )

    overlay = f"integrations/dsh/qdrant-memory-mcp-{mcp['published']}.cordis.yml"
    for path in (overlay, "integrations/workbuddy/mcp.uvx.json"):
        _require(path, _read(root, path), mcp_pin, meta)

    for english, chinese in BILINGUAL_DOCS:
        en_pins = _package_pins(_read(root, english))
        zh_pins = _package_pins(_read(root, chinese))
        if en_pins != zh_pins:
            _fail(
                chinese,
                ", ".join(sorted(zh_pins - en_pins)) or "missing package pins",
                ", ".join(sorted(en_pins)),
                english,
            )

    changelog = _read(root, "CHANGELOG.md")
    headings = [
        line
        for line in changelog.splitlines()
        if re.match(rf"## {re.escape(mcp['published'])}(?:\s|$)", line)
    ]
    if not headings or any(
        re.search(r"candidate|unpublished|pending|draft|候选|未发布", line, re.I)
        for line in headings
    ):
        _fail(
            "CHANGELOG.md",
            ", ".join(headings) or "missing heading",
            f"published release heading for {mcp['published']}",
            meta,
        )

    current_docs = INSTALL_DOCS + (
        "docs/architecture.md",
        "docs/desktop-only-compatibility-and-upgrade.md",
        "docs/cross-harness-architecture.md",
        "integrations/dsh/README.md",
        "docs/publishing.md",
        "docs/publishing.zh-CN.md",
    )
    published = (
        ("MCP", mcp["published"]),
        ("Runtime", runtime["published"]),
        ("Runtime", mcp["published_runtime"]),
        ("Bundle", bundle["published"]),
        ("Launcher", launcher["published"]),
        ("WorkBuddy", workbuddy["published"]),
        ("Connector", workbuddy["published"]),
    )
    patterns = []
    for component, version in dict.fromkeys(published):
        subject = (
            re.escape(component) + r"\s+`?" + re.escape(version) + r"`?(?![\w-]|\.\d)"
        )
        patterns.extend(
            (
                subject + r"\s+(?:(?:source|release)\s+)?(?:candidate|draft)\b",
                subject
                + r"\s+(?:is\s+)?(?:unpublished|not yet published|pending publication)\b",
                r"(?:unpublished|unreleased)\s+" + subject,
                r"未发布的?\s*" + subject,
                subject + r"\s*(?:发布候选|候选版|尚未发布|未发布)",
            )
        )
    stale = re.compile("|".join(patterns), re.I)
    for path in current_docs:
        text = _read(root, path).split("## Historical records", 1)[0]
        match = stale.search(" ".join(text.split()))
        if match:
            _fail(path, match.group(0), "published status", meta)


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
    bundle_published = _is_published(
        "integrations/dsh/bundle/package.json", candidate, published_bundle["published"]
    )
    bundle_label = "published prerelease" if "-" in candidate else "published release"
    expected_label = bundle_label if bundle_published else "candidate"
    _require(
        "integrations/dsh/bundle/README.md",
        bundle_readme,
        f"`{candidate}` {expected_label}",
        "integrations/dsh/bundle/package.json",
    )
    if bundle_published:
        _equal(
            "integrations/dsh/bundle/index.js",
            launcher_version,
            published_bundle["published_launcher"],
            "release-channels.json dsh_bundle.published_launcher",
        )
    _check_channel_launcher(root, "dsh_bundle", published_bundle)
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
    expected_heading = (
        f"## {candidate} {bundle_label}"
        if bundle_published
        else f"## {candidate} candidate (unpublished)"
    )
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
    workbuddy_published = _is_published(
        "integrations/workbuddy/connector-meta.json",
        workbuddy["version"],
        published_workbuddy["published"],
    )
    workbuddy_state = "published release" if workbuddy_published else "source candidate"
    candidate_heading = f"### {workbuddy['version']} {workbuddy_state}"
    _check_channel_launcher(root, "workbuddy", published_workbuddy)
    if workbuddy_published:
        for actual, key in (
            (workbuddy_launcher, "published_launcher"),
            (skill["version"], "published_skill"),
        ):
            _equal(
                "integrations/workbuddy",
                actual,
                published_workbuddy[key],
                f"release-channels.json workbuddy.{key}",
            )
    candidate_section = ""
    if not workbuddy_published or candidate_heading in guide:
        if candidate_heading not in guide:
            _fail(
                "integrations/workbuddy/README.md",
                "missing candidate heading",
                candidate_heading,
                "integrations/workbuddy/connector-meta.json",
            )
        candidate_section = guide.split(candidate_heading, 1)[1].split(
            "## Requirements", 1
        )[0]
    for value, source in (
        (workbuddy_launcher, "integrations/workbuddy/mcp.json"),
        (
            workbuddy_receipt["runtime_version"],
            f"launcher-releases/{workbuddy_launcher}.json",
        ),
        (skill["version"], "integrations/workbuddy/skill-source.json"),
        (skill["commit"], "integrations/workbuddy/skill-source.json"),
    ):
        if not workbuddy_published or candidate_section:
            _require(
                "integrations/workbuddy/README.md candidate section",
                candidate_section,
                value,
                source,
            )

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
        (
            line
            for line in architecture.splitlines()
            if line.startswith("| DSH bundle |")
        ),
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
    check_documentation(root)


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    check(arguments[0] if arguments else ROOT)
    print("Release pins match their source files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
