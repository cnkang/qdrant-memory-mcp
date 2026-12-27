"""Fail when candidate or published release pins drift from their source files."""

from __future__ import annotations

import json
from functools import lru_cache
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


def _row(root: Path, path: str, prefix: str) -> str:
    """Return the first Markdown table row with the given prefix."""
    for line in _read(root, path).splitlines():
        if line.startswith(prefix):
            return line
    _fail(path, "missing table row", prefix, "release-channels.json")
    return ""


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


@lru_cache(maxsize=8)
def _stale_pattern(published: tuple) -> re.Pattern:
    """Compile one pattern for stale publication claims about public versions."""
    patterns = []
    for component, version in dict.fromkeys(published):
        v = r"`?" + re.escape(version) + r"`?(?![\w-]|\.\d)"
        c = re.escape(component)
        patterns.extend(
            [
                rf"{c}\s+{v}\s+(?:(?:source|release)\s+)?(?:candidate|draft)\b",
                rf"(?:unpublished|unreleased)\s+{c}\s+{v}",
                rf"{c}\s+{v}\s+(?:is\s+)?(?:unpublished|not yet published|pending publication)\b",
                rf"未发布的?\s*{c}\s*{v}",
                rf"{c}\s*{v}\s*(?:发布候选|候选版|尚未发布|未发布)",
            ]
        )
    return re.compile("|".join(f"(?:{pattern})" for pattern in patterns), re.IGNORECASE)


def check_documentation(root: Path | str = ROOT) -> None:
    """Check current installation documentation against recorded public releases."""
    root = Path(root)
    channels = _json(root, "release-channels.json")
    mcp = channels["mcp"]
    runtime = channels["runtime"]
    catalog = channels["hermes_catalog"]
    launcher = channels["launcher"]
    bundle = channels["dsh_bundle"]
    workbuddy = channels["workbuddy"]
    codex = channels["codex"]
    skill = channels["skill"]
    meta = "release-channels.json"

    project = tomllib.loads(_read(root, "pyproject.toml"))["project"]
    server = _json(root, "server.json")
    source = _json(root, "runtime-source.json")
    mcp_published = _is_published(
        "pyproject.toml", project["version"], mcp["published"]
    )
    _equal("server.json", server["name"], mcp["registry"], meta)
    _equal(
        "server.json version", server["version"], project["version"], "pyproject.toml"
    )
    _equal(
        "server.json package version",
        server["packages"][0]["version"],
        project["version"],
        "pyproject.toml",
    )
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

    _check_channel_launcher(root, "dsh_bundle", bundle)
    _check_channel_launcher(root, "workbuddy", workbuddy)
    launcher_receipt = _receipt(root, launcher["published"])
    _equal(
        f"{meta} launcher.published_runtime",
        launcher["published_runtime"],
        launcher_receipt["runtime_version"],
        f"launcher-releases/{launcher['published']}.json",
    )
    managed = _json(root, "integrations/managed/package.json")["version"]
    managed_receipt = _receipt(root, managed)
    _equal(
        "integrations/managed/runtime.json",
        _json(root, "integrations/managed/runtime.json")["version"],
        managed_receipt["runtime_version"],
        f"launcher-releases/{managed}.json",
    )
    managed_doc = _read(root, "integrations/managed/README.md")
    for version in dict.fromkeys((launcher["published"], managed)):
        _require(
            "integrations/managed/README.md",
            _code(managed_doc),
            f"npm install --global @cnkang/qdrant-memory-launcher@{version}",
            meta,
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
    release = _json(root, "plugins/qdrant-memory/release.json")
    codex_published = _is_published(
        "plugins/qdrant-memory/release.json",
        release["plugin_version"],
        codex["published"],
    )
    if codex_published:
        for key, channel_key in (
            ("mcp_distribution_version", "published_mcp"),
            ("runtime_version", "published_runtime"),
            ("skill_version", "published_skill"),
            ("skill_commit", "published_skill_commit"),
            ("public_directory_status", "public_directory"),
        ):
            _equal(
                f"plugins/qdrant-memory/release.json {key}",
                release[key],
                codex[channel_key],
                meta,
            )
    for manifest in (
        "plugins/qdrant-memory/plugin.json",
        "plugins/qdrant-memory/.codex-plugin/plugin.json",
    ):
        _equal(
            manifest,
            _json(root, manifest)["version"],
            release["plugin_version"],
            "plugins/qdrant-memory/release.json",
        )
    requirements = _read(root, "plugins/qdrant-memory/requirements.txt")
    for requirement in (
        f"qdrant-memory-mcp=={release['mcp_distribution_version']}",
        f"hermes-plugin-qdrant-memory[mcp,local]=={release['runtime_version']}",
    ):
        if requirement not in requirements.splitlines():
            _fail(
                "plugins/qdrant-memory/requirements.txt",
                "missing or different pin",
                requirement,
                "plugins/qdrant-memory/release.json",
            )
    embedded = re.search(
        r'^\s+version:\s*["\']?([^"\'\s]+)',
        _read(root, "plugins/qdrant-memory/skills/qdrant-memory/SKILL.md"),
        re.MULTILINE,
    )
    _equal(
        "plugins/qdrant-memory/skills/qdrant-memory/SKILL.md",
        embedded.group(1) if embedded else None,
        release["skill_version"],
        "plugins/qdrant-memory/release.json",
    )
    lifecycle = _json(root, "integrations/codex-lifecycle/plugin/plugin.json")
    if lifecycle["name"] == entry.get("name"):
        _fail(
            "integrations/codex-lifecycle/plugin/plugin.json",
            lifecycle["name"],
            "a name separate from the official Codex plugin",
            ".agents/plugins/marketplace.json",
        )
    for path in (
        "plugins/qdrant-memory/plugin.json",
        "plugins/qdrant-memory/.codex-plugin/plugin.json",
    ):
        if "hooks" in _json(root, path):
            _fail(path, "lifecycle hooks", "a hook-free official Codex plugin", meta)

    workbuddy_guide = _read(root, "integrations/workbuddy/README.md")
    workbuddy_example = re.search(r"```json\n(.*?)\n```", workbuddy_guide, re.DOTALL)
    if not workbuddy_example:
        _fail(
            "integrations/workbuddy/README.md",
            "missing JSON",
            "published connector example",
            meta,
        )
    example = json.loads(workbuddy_example.group(1))
    _equal(
        "integrations/workbuddy/README.md published example",
        example["mcpServers"]["qdrant-memory"]["args"][1],
        f"@cnkang/qdrant-memory-launcher@{workbuddy['published_launcher']}",
        meta,
    )

    for path, prefixes in (
        (
            "README.md",
            ("| [Stable stdio MCP]", "| [Hermes Native Provider]", "| [Codex plugin]"),
        ),
        (
            "README.zh-CN.md",
            ("| [稳定 stdio MCP]", "| [Hermes Native Provider]", "| [Codex 插件]"),
        ),
    ):
        text = _read(root, path)
        checks = (
            (
                prefixes[0],
                (
                    f"qdrant-memory-mcp=={mcp['published']}",
                    f"Runtime {mcp['published_runtime']}",
                ),
            ),
            (
                prefixes[1],
                (
                    catalog["published"],
                    catalog["commit"],
                    f"Hermes {catalog['minimum_hermes']}",
                ),
            ),
            (
                prefixes[2],
                (
                    codex["published"],
                    codex["commit"],
                    f"MCP {codex['published_mcp']}",
                    f"Runtime {codex['published_runtime']}",
                    f"Skill {codex['published_skill']}",
                    codex["published_skill_commit"],
                    codex["public_directory"],
                ),
            ),
            (
                "| [DSH Bundle]",
                (
                    f"`{bundle['published']}`",
                    bundle["published_launcher"],
                    f"Runtime {bundle['published_runtime']}",
                ),
            ),
            (
                "| [WorkBuddy connector]",
                (
                    f"workbuddy-v{workbuddy['published']}",
                    workbuddy["published_launcher"],
                    f"Runtime {workbuddy['published_runtime']}",
                    f"Skill {workbuddy['published_skill']}",
                ),
            ),
        )
        for prefix, values in checks:
            row = _row(root, path, prefix)
            for value in values:
                _require(f"{path} {prefix}", row, value, meta)
        for value in (
            f"hermes-plugin-qdrant-memory[mcp]=={mcp['published_runtime']}",
            f"<!-- mcp-name: {mcp['registry']} -->",
            launcher["published"],
            skill["published"],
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
    for path, values in (
        (
            "docs/hermes-compatibility.md",
            (
                catalog["published"],
                catalog["commit"],
                f"Hermes {catalog['minimum_hermes']}",
                catalog["fallback"],
                catalog["fallback_commit"],
                "hermes plugins install qdrant-memory",
            ),
        ),
        (
            "integrations/shared/README.md",
            (f"hermes-plugin-qdrant-memory[remote]=={runtime['published']}",),
        ),
    ):
        for value in values:
            _require(path, _read(root, path), value, meta)

    mcp_pin = f"qdrant-memory-mcp=={mcp['published']}"
    bundle_pin = f"@cnkang/qdrant-memory-dsh-bundle@{bundle['published']}"
    for path in INSTALL_DOCS:
        text = _read(root, path)
        code = _code(text)
        if path.startswith("plugins/qdrant-memory/"):
            for value in (
                codex["published"],
                codex["commit"],
                f"MCP {codex['published_mcp']}",
            ):
                _require(path, text, value, meta)
        else:
            if path != "integrations/dsh/bundle/README.md":
                _require(path, text, mcp_pin, meta)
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
            _require(path, code, f"add {bundle_pin}", meta)

    for path in ("docs/quickstart.md", "docs/quickstart.zh-CN.md"):
        text = _read(root, path)
        for value in (
            f"Runtime {mcp['published_runtime']}",
            f"registry.modelcontextprotocol.io/v0.1/servers/io.github.cnkang%2Fqdrant-memory/versions/{mcp['published']}",
        ):
            _require(path, text, value, meta)
        registry = [part for part in text.split("\n\n") if "active/latest" in part]
        if not registry:
            _fail(path, "missing Registry status", "active/latest", meta)
        for part in registry:
            _require(path, part, f"`{mcp['published']}`", meta)

    overlay = f"integrations/dsh/qdrant-memory-mcp-{mcp['published']}.cordis.yml"
    _require(overlay, _read(root, overlay), mcp_pin, meta)
    _require(
        "integrations/workbuddy/mcp.uvx.json",
        _read(root, "integrations/workbuddy/mcp.uvx.json"),
        mcp_pin,
        meta,
    )

    for english, chinese in BILINGUAL_DOCS:
        en, zh = _read(root, english), _read(root, chinese)
        en_pins, zh_pins = _package_pins(en), _package_pins(zh)
        if en_pins != zh_pins:
            _fail(
                chinese,
                ", ".join(sorted(zh_pins - en_pins)) or "missing package pins",
                ", ".join(sorted(en_pins)),
                english,
            )
        if english in ("README.md", "docs/quickstart.md"):
            _equal(chinese + " code blocks", _code(zh), _code(en), english)
    en_rows = [
        line.split("|")[1].strip()
        for line in _read(root, "README.md")
        .split("## Harness support matrix", 1)[-1]
        .split("\n## ", 1)[0]
        .splitlines()
        if line.startswith("| ")
    ]
    zh_rows = [
        line.split("|")[1].strip()
        for line in _read(root, "README.zh-CN.md")
        .split("## 宿主支持矩阵", 1)[-1]
        .split("\n## ", 1)[0]
        .splitlines()
        if line.startswith("| ")
    ]
    _equal(
        "README.zh-CN.md support matrix rows", len(zh_rows), len(en_rows), "README.md"
    )

    changelog = _read(root, "CHANGELOG.md")
    heading = f"## {mcp['published']} ({mcp['published_date']})"
    if heading not in changelog.splitlines():
        _fail("CHANGELOG.md", "missing published release heading", heading, meta)
    if f"workbuddy-v{workbuddy['published']}" not in workbuddy_guide:
        _fail(
            "integrations/workbuddy/README.md",
            "missing published connector",
            f"workbuddy-v{workbuddy['published']}",
            meta,
        )

    current_docs = INSTALL_DOCS + (
        "docs/architecture.md",
        "docs/cross-harness-architecture.md",
        "integrations/dsh/README.md",
        "integrations/managed/README.md",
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
    stale = _stale_pattern(published)
    for path in current_docs:
        text = _read(root, path).split("## Historical records", 1)[0]
        match = stale.search(" ".join(text.split()))
        if match:
            _fail(path, match.group(0), "published status", "release-channels.json")

    for path in ("docs/dsh-integration.md", "docs/dsh-integration.zh-CN.md"):
        engines = _json(root, "integrations/dsh/bundle/package.json")["engines"]["dsh"]
        if (
            _json(root, "integrations/dsh/bundle/package.json")["version"]
            == bundle["published"]
        ):
            overview = _read(root, path).split("**BLOCKED", 1)[0]
            for host in engines.split("||"):
                _require(
                    path, overview, host.strip(), "integrations/dsh/bundle/package.json"
                )

    ci_runtime = re.search(
        r"repository: cnkang/hermes-plugin-qdrant-memory\s+ref: ([0-9a-f]{40})",
        _read(root, ".github/workflows/cross-harness.yml"),
    )
    if not ci_runtime:
        _fail(
            ".github/workflows/cross-harness.yml",
            "missing Runtime checkout",
            "a pinned Runtime commit",
            "runtime-source.json",
        )
    else:
        for path in (
            "integrations/pi/README.md",
            "docs/universal-owner-status.md",
            "docs/universal-owner-status.zh-CN.md",
        ):
            _require(
                path,
                _read(root, path),
                ci_runtime.group(1),
                ".github/workflows/cross-harness.yml",
            )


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
