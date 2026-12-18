"""Keep public release acceptance and documented launchers on the selected version."""

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BLOCKED_DSH_BUNDLE = "0.2.0-rc.6"
# Source advances before publication. Only change after verifying a public
# registry download and a clean Host installation of that exact version.
PUBLIC_DSH_BUNDLE = "0.2.0-rc.6"


def test_readmes_prioritize_stable_stdio_and_label_host_candidates():
    """Keep stable installation first and host artifact claims separate."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    runtime = json.loads((ROOT / "runtime-source.json").read_text(encoding="utf-8"))["version"]
    english = (ROOT / "README.md").read_text(encoding="utf-8")
    chinese = (ROOT / "README.zh-CN.md").read_text(encoding="utf-8")
    for name, text, quickstart in (
        ("README.md", english, "docs/quickstart.md"),
        ("README.zh-CN.md", chinese, "docs/quickstart.zh-CN.md"),
    ):
        assert quickstart in text[:2500], name
        assert f"qdrant-memory-mcp=={project['version']}" in text
        assert f"Runtime {runtime}" in text
        assert "0.2.0-rc.6" in text
        assert "0.1.0-rc.15" in text
        assert "0.1.0-rc.10" in text
        assert "Runtime 0.6.2" in text
        assert (
            "public directory" in text.lower()
            or "public plugin directory" in text.lower()
            or "公共插件目录" in text
        ), name
        assert "npm package is private" not in text
        assert "npm 包仍为 private" not in text
        assert "GUI Marketplace" in text or "Marketplace GUI" in text

    for name in ("docs/quickstart.md", "docs/quickstart.zh-CN.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert f"qdrant-memory-mcp=={project['version']}" in text
        assert f"Runtime {runtime}" in text
        assert "--force" in text
        assert "does not automatically" in text or "不会自动提取" in text
        assert "recreate the profile" in text or "重建 profile" in text


def test_public_protocol_install_tracks_project_version(tmp_path):
    """Execute the workflow's version lookup against a future synthetic release."""
    workflow = (ROOT / ".github/workflows/publish.yml").read_text(encoding="utf-8")
    step = workflow.split(
        "- name: Verify publicly installed package and uvx protocol", 1
    )[1]
    step = step.split("- uses:", 1)[0]
    assignment = re.search(r"(\w+)=\$\((python -c .+)\)", step)
    assert assignment, (
        "Public verification must derive its version from project metadata"
    )
    variable, command = assignment.groups()
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nversion = "9.8.7"\n', encoding="utf-8"
    )
    argv = shlex.split(command)
    result = subprocess.run(
        [sys.executable, *argv[1:]],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    assert result.stdout.strip() == "9.8.7"
    install = next(line for line in step.splitlines() if "-m pip install" in line)
    arguments = shlex.split(install)
    expanded = [
        value.replace(f"${variable}", result.stdout.strip()) for value in arguments
    ]
    assert "qdrant-memory-mcp==9.8.7" in expanded
    assert not any("find-links" in value for value in arguments)


def test_current_workbuddy_and_dsh_instructions_track_project_version():
    """Keep current integration instructions aligned with public MCP pins."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    version = project["project"]["version"]
    requirement = f"qdrant-memory-mcp=={version}"
    overlay_path = f"integrations/dsh/qdrant-memory-mcp-{version}.cordis.yml"
    published_requirement = "qdrant-memory-mcp==0.3.7"
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    candidate_docs = [
        "docs/quickstart.zh-CN.md",
        "docs/quickstart.md",
        "docs/dsh-integration.md",
        "docs/dsh-integration.zh-CN.md",
        "integrations/workbuddy/README.md",
    ]
    assert requirement in readme
    for relative in candidate_docs:
        contents = (ROOT / relative).read_text(encoding="utf-8")
        assert requirement in contents, relative
        if relative == "integrations/workbuddy/README.md":
            assert f"uvx --from {requirement} qdrant-memory-mcp mcp" in contents, relative
        if relative.startswith("docs/dsh-integration"):
            assert published_requirement in contents, relative
            assert (
                f"qdrant-memory-mcp-{published_requirement.rsplit('==', 1)[1]}.cordis.yml"
                in contents
            ), relative
            assert contents.count(
                f"https://raw.githubusercontent.com/cnkang/qdrant-memory-mcp/main/{overlay_path}"
            ) == 2, relative

    # The DSH source overlay and WorkBuddy uvx alternative use the public
    # package version that the setup instructions document.
    overlay = (ROOT / overlay_path).read_text(encoding="utf-8")
    active_pins = re.findall(
        r"(?m)^\s+- (qdrant-memory-mcp==\S+)\s*$", overlay
    )
    assert active_pins == [requirement]
    legacy_overlay = (ROOT / "integrations/dsh/qdrant-memory.cordis.yml").read_text(
        encoding="utf-8"
    )
    assert re.findall(r"(?m)^\s+- (qdrant-memory-mcp==\S+)\s*$", legacy_overlay) == [
        "qdrant-memory-mcp==0.3.5"
    ]
    assert requirement in (ROOT / "integrations/workbuddy/mcp.uvx.json").read_text(
        encoding="utf-8"
    )

    runtime_version = project["project"]["dependencies"][0].rsplit("==", 1)[1]
    architecture = (ROOT / "docs/cross-harness-architecture.md").read_text(
        encoding="utf-8"
    )
    assert f"| Python MCP | {project['project']['version']} |" in architecture
    assert f"| Runtime | {runtime_version} |" in architecture


def test_current_dsh_contract_pin_docs_match_the_test_lock():
    """The version matrix and CI guide must name the exact DSH test pin."""
    lock = json.loads(
        (ROOT / "integrations/dsh/package.json").read_text(encoding="utf-8")
    )["devDependencies"]
    pins = {lock[name] for name in (
        "@deepseek-ai/dsh",
        "@deepseek-ai/dsh-mcp-client",
        "@deepseek-ai/dsh-skill-filesystem",
    )}
    assert len(pins) == 1, pins
    (pin,) = pins
    prerelease = re.compile(r"\b\d+\.\d+\.\d+-(?:rc|alpha)\.\d+\b")

    architecture = (ROOT / "docs/cross-harness-architecture.md").read_text(
        encoding="utf-8"
    )
    rows = re.findall(r"(?m)^\| DSH contract-test packages \| ([^|]+?) \|", architecture)
    assert rows == [pin]

    ci = (ROOT / "docs/ci.md").read_text(encoding="utf-8")
    section = ci.split("## DSH dependency security and update channels", 1)[1]
    section = section.split("\n## ", 1)[0]
    assert set(prerelease.findall(section)) == {pin}

    # Dated history may name old DSH lines, but never as the current pin.
    validation = (ROOT / "docs/dsh-validation.md").read_text(encoding="utf-8")
    assert pin in validation.split("## Historical records", 1)[0]
    for text in (architecture, ci, validation):
        stale = [
            match.group(0)
            for match in re.finditer(
                r"\b(?:current|remains? at)\b[^.|]*?\b(\d+\.\d+\.\d+-(?:rc|alpha)\.\d+)",
                text,
                re.IGNORECASE,
            )
            if match.group(1) != pin
        ]
        assert stale == []


def _blocked_dsh_install(contents, candidate):
    versions = [BLOCKED_DSH_BUNDLE, "latest", "next"]
    if candidate != PUBLIC_DSH_BUNDLE:
        versions.append(candidate)
    targets = "|".join(map(re.escape, versions))
    return re.search(
        rf"dsh plugin (?:[^\n]* )?(?:add|update) [`'\" ]*@cnkang/qdrant-memory-dsh-bundle"
        rf"(?:@(?:{targets}))?(?![\w.@-])",
        contents,
    )


@pytest.mark.parametrize("command", [
    "dsh plugin add @cnkang/qdrant-memory-dsh-bundle",
    "dsh plugin update @cnkang/qdrant-memory-dsh-bundle@latest",
    "`dsh plugin add @cnkang/qdrant-memory-dsh-bundle@0.2.0-rc.6`",
    "dsh plugin --profile demo add '@cnkang/qdrant-memory-dsh-bundle@0.2.0-rc.99'",
])
def test_dsh_blocked_install_syntax(command):
    assert _blocked_dsh_install(command, "0.2.0-rc.99")


@pytest.mark.parametrize("relative", [
    "README.md", "README.zh-CN.md",
    "docs/dsh-integration.md", "docs/dsh-integration.zh-CN.md",
    "integrations/dsh/README.md", "integrations/dsh/bundle/README.md",
    "docs/cross-harness-architecture.md",
    "integrations/dsh/native/README.md", "integrations/dsh/native/README.zh-CN.md",
    "docs/dsh-native/validation.md", "docs/dsh-native/validation.zh-CN.md",
    "docs/dsh-native/release-readiness.md",
])
def test_dsh_incomplete_npm_bundle_is_not_an_install_target(relative):
    """Reject instructions for the missing-module archive, including aliases."""
    contents = (ROOT / relative).read_text(encoding="utf-8")
    package = "@cnkang/qdrant-memory-dsh-bundle"
    if PUBLIC_DSH_BUNDLE == BLOCKED_DSH_BUNDLE:
        assert "BLOCKED" in contents
        assert "native/index.js" in contents
        assert f"{package}@{BLOCKED_DSH_BUNDLE}" in contents
        # Current text must not present the published archive as a usable
        # route or as the older 0.1.6 release.
        assert not re.search(r"[Bb]undle (?:remains|仍为)(?: at)? `?0\.1\.6", contents)
        assert "published Bundle and Python/uvx overlay remain" not in contents
        assert "已发布的 Bundle 和 Python/uvx overlay 继续" not in contents
        assert "Host bundle candidate" not in contents
    candidate = json.loads((ROOT / "integrations/dsh/bundle/package.json").read_text())["version"]
    assert not _blocked_dsh_install(contents, candidate)
    assert f"qdrant-memory-dsh-bundle-{BLOCKED_DSH_BUNDLE}.tgz" not in contents
    if candidate != PUBLIC_DSH_BUNDLE:
        assert f"qdrant-memory-dsh-bundle-{candidate}.tgz" not in contents


@pytest.mark.parametrize("guide", ["publishing.md", "publishing.zh-CN.md"])
def test_dsh_release_guides_verify_the_exact_draft_archive(guide):
    """Keep the byte-for-byte release guard actionable in both languages."""
    text = (ROOT / "docs" / guide).read_text(encoding="utf-8")
    assert BLOCKED_DSH_BUNDLE in text
    assert "package/native/index.js" in text
    assert "96a17cda9af31b3204a71e4587cdbfddaa7b1d1bd384ba86009e8bebbb641cea" in text
    assert 'test -f "$TGZ" && test ! -L "$TGZ" &&' in text
    assert 'python scripts/pack_dsh_bundle.py --verify-archive "$APPROVED_SHA256" < "$TGZ"' in text
    assert "dist.integrity" in text


def test_dsh_documented_install_commands_match_pinned_bundle():
    """Keep each documented DSH install command tied to the prepared launcher."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    launcher = json.loads((ROOT / "launcher-source.json").read_text(encoding="utf-8"))
    bundle = json.loads(
        (ROOT / "integrations/dsh/bundle/package.json").read_text(encoding="utf-8")
    )
    runtime_version = project["project"]["dependencies"][0].rsplit("==", 1)[1]
    assert f"| Runtime | {runtime_version} |" in (
        ROOT / "docs/cross-harness-architecture.md"
    ).read_text(encoding="utf-8")
    assert f"@cnkang/qdrant-memory-launcher@{launcher['version']}" in (
        ROOT / "integrations/dsh/bundle/index.js"
    ).read_text(encoding="utf-8")
    for relative in (
        "docs/dsh-integration.md",
        "docs/dsh-integration.zh-CN.md",
        "integrations/dsh/bundle/README.md",
    ):
        contents = (ROOT / relative).read_text(encoding="utf-8")
        if PUBLIC_DSH_BUNDLE == BLOCKED_DSH_BUNDLE:
            assert launcher["version"] in contents, relative
            assert " prepare dsh" not in contents, relative
            continue
        assert PUBLIC_DSH_BUNDLE == bundle["version"]
        assert (
            f"@cnkang/qdrant-memory-launcher@{launcher['version']} prepare dsh"
            in contents
        ), relative
        assert (
            "dsh plugin --profile <name> add "
            f"@cnkang/qdrant-memory-dsh-bundle@{bundle['version']}"
            in contents
        ), relative
        assert (
            "dsh plugin --profile <name> add "
            "@cnkang/qdrant-memory-dsh-bundle\n"
        ) not in contents, relative


def test_managed_launcher_tracks_its_own_release_receipt():
    """Managed source parity and historical adapter pins are independent."""
    managed = ROOT / "integrations/managed"
    package = json.loads((managed / "package.json").read_text(encoding="utf-8"))
    version = package["version"]
    pin = json.loads((ROOT / f"launcher-releases/{version}.json").read_text(encoding="utf-8"))
    runtime = json.loads((managed / "runtime.json").read_text(encoding="utf-8"))
    assert (pin["name"], pin["version"], pin["runtime_version"]) == (
        package["name"], version, runtime["version"]
    )
    assert f"| Node launcher | {version} |" in (
        ROOT / "docs/cross-harness-architecture.md"
    ).read_text(encoding="utf-8")


def test_workbuddy_readme_separates_published_and_next_launcher():
    """The published Connector 0.2.6 pin must not drift with the next build."""
    guide = (ROOT / "integrations/workbuddy/README.md").read_text(encoding="utf-8")
    mcp = json.loads(
        (ROOT / "integrations/workbuddy/mcp.json").read_text(encoding="utf-8")
    )
    published = json.loads(guide.split("```json\n", 1)[1].split("\n```", 1)[0])
    assert published["mcpServers"]["qdrant-memory"]["args"][1] == (
        "@cnkang/qdrant-memory-launcher@0.1.0-rc.10"
    )
    assert "It pins launcher 0.1.0-rc.10, Runtime 0.6.2, and Skill 0.4.4." in guide
    name, version = mcp["mcpServers"]["qdrant-memory"]["args"][1].rsplit("@", 1)
    receipt = json.loads((ROOT / "launcher-releases" / f"{version}.json").read_text(encoding="utf-8"))
    skill = json.loads((ROOT / "integrations/workbuddy/skill-source.json").read_text(encoding="utf-8"))
    assert (receipt["name"], receipt["version"]) == (name, version)
    assert (
        f"selects launcher {version}, Runtime {receipt['runtime_version']} "
        f"and an unreleased canonical Skill {skill['version']} Git snapshot"
    ) in guide
    assert f"at commit `{skill['commit']}`" in guide


def test_dsh_tarball_fallback_uses_the_npm_registry():
    """A missing mirror must not point users at a nonexistent GitHub asset."""
    bundle = json.loads(
        (ROOT / "integrations/dsh/bundle/package.json").read_text(encoding="utf-8")
    )
    version = bundle["version"]
    tarball = (
        "https://registry.npmjs.org/@cnkang/qdrant-memory-dsh-bundle/-/"
        f"qdrant-memory-dsh-bundle-{version}.tgz"
    )
    for relative in (
        "docs/dsh-integration.md",
        "docs/dsh-integration.zh-CN.md",
        "integrations/dsh/bundle/README.md",
    ):
        contents = (ROOT / relative).read_text(encoding="utf-8")
        if PUBLIC_DSH_BUNDLE == BLOCKED_DSH_BUNDLE:
            assert tarball not in contents, relative
            assert "dist.tarball" not in contents, relative
            continue
        assert tarball in contents, relative
        assert "dist.tarball dist.integrity" in contents, relative
        assert "repository release" not in contents.lower(), relative
        assert "仓库 Release" not in contents, relative
        assert (
            f"dsh plugin --profile <name> add "
            f"./qdrant-memory-dsh-bundle-{version}.tgz"
        ) in contents, relative


def test_workbuddy_migration_confirms_empty_exports_on_shell_and_powershell():
    """Require operators to confirm an empty WorkBuddy migration export."""
    guide = (ROOT / "integrations/workbuddy/README.md").read_text(encoding="utf-8")

    assert guide.count("Export count does not match exported memories.") == 2
    assert 'if [ "$EXPORT_COUNT" -eq 0 ]; then' in guide
    assert 'if [ "$CONFIRM_EMPTY_EXPORT" != yes ]; then' in guide
    assert "if ($ExportCount -eq 0) {" in guide
    assert "if ($ConfirmEmptyExport -cne 'yes')" in guide


def test_workbuddy_windows_rollback_stops_on_move_failures():
    """Ensure rollback catches non-terminating PowerShell move failures."""
    guide = (ROOT / "integrations/workbuddy/README.md").read_text(encoding="utf-8")
    rollback = guide.split("On Windows, disconnect WorkBuddy", 1)[1]
    block = rollback.split("```powershell\n", 1)[1].split("\n```", 1)[0]

    assert block.startswith("$ErrorActionPreference = 'Stop'\n")


def test_workbuddy_powershell_migration_example_parses_when_available(tmp_path):
    """Parse all documented PowerShell examples when PowerShell exists."""
    executable = shutil.which("pwsh") or shutil.which("powershell")
    if executable is None:
        pytest.skip("PowerShell is unavailable on this platform.")

    guide = (ROOT / "integrations/workbuddy/README.md").read_text(encoding="utf-8")
    parser = (
        "$tokens = $null; $errors = $null; "
        "[System.Management.Automation.Language.Parser]::ParseFile("
        "$env:WORKBUDDY_MIGRATION_SCRIPT, [ref]$tokens, [ref]$errors) | Out-Null; "
        "if ($errors.Count -gt 0) { "
        "$errors | ForEach-Object { [Console]::Error.WriteLine($_.Message) }; exit 1 }"
    )
    blocks = re.findall(r"```powershell\n(.*?)\n```", guide, re.DOTALL)
    assert blocks
    for index, block in enumerate(blocks):
        script_path = tmp_path / f"workbuddy-example-{index}.ps1"
        script_path.write_text(block, encoding="utf-8")
        result = subprocess.run(
            [executable, "-NoProfile", "-NonInteractive", "-Command", parser],
            capture_output=True,
            text=True,
            env={**os.environ, "WORKBUDDY_MIGRATION_SCRIPT": str(script_path)},
            timeout=30,
            check=False,
        )
        assert result.returncode == 0, f"PowerShell example {index}: {result.stderr}"
