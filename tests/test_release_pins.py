"""Release pins stay aligned with one source per product line."""

import importlib.util
from functools import lru_cache
import json
import re
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def checker():
    spec = importlib.util.spec_from_file_location(
        "check_release_pins", ROOT / "scripts/check_release_pins.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_current_release_pins_are_consistent():
    checker().check(ROOT)


@lru_cache(maxsize=1)
def _checked_files():
    """Record the repository files read by the release and documentation checks."""
    module = checker()
    files = set()
    original = module._read

    def record(root, relative):
        """Read a file and remember its repository-relative path."""
        files.add(relative)
        return original(root, relative)

    module._read = record
    module.check(ROOT)
    return tuple(sorted(files))


def _copy_pin_tree(tmp_path):
    """Copy the files used by the release checks into an isolated directory."""
    for name in _checked_files():
        destination = tmp_path / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, destination)
    return tmp_path


def test_lockfile_version_drift_fails_with_the_source_to_edit(tmp_path):
    """Reproduce the rc.9/rc.10 class of mistake: one file left on the old version."""
    root = _copy_pin_tree(tmp_path)
    lock_path = root / "integrations/dsh/bundle/package-lock.json"
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    lock["version"] = "0.2.0-rc.9"
    lock["packages"][""]["version"] = "0.2.0-rc.9"
    lock_path.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="package-lock.json") as failure:
        checker().check(root)
    message = str(failure.value)
    assert "0.2.0-rc.9" in message
    assert "integrations/dsh/bundle/package.json" in message


def test_bundle_readme_candidate_drift_fails_with_the_source_to_edit(tmp_path):
    root = _copy_pin_tree(tmp_path)
    readme = root / "integrations/dsh/bundle/README.md"
    text = readme.read_text(encoding="utf-8")
    candidate = json.loads(
        (root / "integrations/dsh/bundle/package.json").read_text(encoding="utf-8")
    )["version"]
    readme.write_text(text.replace(candidate, "0.2.0-rc.9", 1), encoding="utf-8")
    with pytest.raises(SystemExit, match="bundle/README.md") as failure:
        checker().check(root)
    assert "integrations/dsh/bundle/package.json" in str(failure.value)


def _replace(root, relative, old, new):
    """Replace existing text in a copied repository file."""
    path = root / relative
    text = path.read_text(encoding="utf-8")
    assert old in text, (relative, old)
    path.write_text(text.replace(old, new), encoding="utf-8")


def _edit_json(root, relative, change):
    """Apply a mutation to a copied JSON file."""
    path = root / relative
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _set_bundle_version(root, version):
    """Set the source Bundle and lockfile versions together."""
    _edit_json(
        root,
        "integrations/dsh/bundle/package.json",
        lambda data: data.update(version=version),
    )

    def change_lock(data):
        """Keep both lockfile version fields aligned with the source Bundle."""
        data["version"] = version
        data["packages"][""]["version"] = version

    _edit_json(root, "integrations/dsh/bundle/package-lock.json", change_lock)


def test_published_bundle_described_as_candidate_fails(tmp_path):
    """A published prerelease must not be documented as an unpublished candidate."""
    root = _copy_pin_tree(tmp_path)
    published = json.loads((root / "release-channels.json").read_text())["dsh_bundle"][
        "published"
    ]
    source = json.loads((root / "integrations/dsh/bundle/package.json").read_text())[
        "version"
    ]
    _set_bundle_version(root, published)
    if source == published:
        _replace(
            root,
            "integrations/dsh/bundle/README.md",
            f"`{published}` published prerelease",
            f"`{published}` candidate",
        )
    else:
        _replace(
            root,
            "integrations/dsh/bundle/README.md",
            f"`{source}` candidate",
            f"`{published}` candidate",
        )
    with pytest.raises(SystemExit, match="bundle/README.md"):
        checker().check(root)


def test_future_bundle_candidate_requires_candidate_documentation(tmp_path):
    """A newer source Bundle remains a candidate until publication is recorded."""
    root = _copy_pin_tree(tmp_path)
    published = json.loads((root / "release-channels.json").read_text())["dsh_bundle"][
        "published"
    ]
    source = json.loads((root / "integrations/dsh/bundle/package.json").read_text())[
        "version"
    ]
    source_label = (
        ("published prerelease" if "-" in source else "published release")
        if source == published
        else "candidate"
    )
    readiness_heading = (
        f"## {source} {source_label}"
        if source == published
        else f"## {source} candidate (unpublished)"
    )
    future = "0.2.0-rc.99"
    _set_bundle_version(root, future)
    with pytest.raises(SystemExit, match="bundle/README.md"):
        checker().check(root)

    _replace(
        root,
        "integrations/dsh/bundle/README.md",
        f"`{source}` {source_label}",
        f"`{future}` candidate",
    )
    _replace(
        root,
        "docs/dsh-native/release-readiness.md",
        readiness_heading,
        f"## {future} candidate (unpublished)",
    )
    checker().check(root)

    # Public installation commands must continue to select the published Bundle.
    _replace(
        root,
        "docs/dsh-integration.md",
        f"add @cnkang/qdrant-memory-dsh-bundle@{published}",
        f"add @cnkang/qdrant-memory-dsh-bundle@{future}",
    )
    with pytest.raises(SystemExit, match="docs/dsh-integration.md"):
        checker().check(root)


def test_source_bundle_older_than_published_release_fails(tmp_path):
    """Reject a source version that precedes the recorded public release."""
    root = _copy_pin_tree(tmp_path)
    _set_bundle_version(root, "0.2.0-rc.8")
    with pytest.raises(SystemExit, match="newer candidate"):
        checker().check(root)


def test_published_workbuddy_can_replace_draft_documentation(tmp_path):
    """WorkBuddy source and documentation can transition from draft to published."""
    root = _copy_pin_tree(tmp_path)
    channels_path = root / "release-channels.json"
    channels = json.loads(channels_path.read_text())
    connector = json.loads(
        (root / "integrations/workbuddy/connector-meta.json").read_text()
    )
    version = connector["version"]
    mcp = json.loads((root / "integrations/workbuddy/mcp.json").read_text())
    launcher = mcp["mcpServers"]["qdrant-memory"]["args"][1].rsplit("@", 1)[-1]
    receipt = json.loads((root / f"launcher-releases/{launcher}.json").read_text())
    skill = json.loads((root / "integrations/workbuddy/skill-source.json").read_text())
    old = channels["workbuddy"]

    guide = root / "integrations/workbuddy/README.md"
    text = guide.read_text(encoding="utf-8")
    start = text.index("```json\n")
    end = text.index("\n```", start + len("```json\n"))
    text = text[:start] + "```json\n" + json.dumps(mcp, indent=2) + text[end:]
    text = text.replace(f"workbuddy-v{old['published']}", f"workbuddy-v{version}")
    text = text.replace(
        f"### {version} source candidate", f"### {version} published release"
    )
    guide.write_text(text, encoding="utf-8")

    channels["workbuddy"] = {
        "published": version,
        "published_launcher": launcher,
        "published_runtime": receipt["runtime_version"],
        "published_skill": skill["version"],
        "published_skill_commit": skill["commit"],
    }
    channels_path.write_text(json.dumps(channels, indent=2), encoding="utf-8")
    for name in ("README.md", "README.zh-CN.md"):
        path = root / name
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        for index, line in enumerate(lines):
            if line.startswith("| [WorkBuddy connector]"):
                lines[index] = (
                    f"| [WorkBuddy connector](integrations/workbuddy/README.md) | "
                    f"workbuddy-v{version}; launcher {launcher}, "
                    f"Runtime {receipt['runtime_version']}, Skill {skill['version']} | Published |\n"
                )
        path.write_text("".join(lines), encoding="utf-8")
    with pytest.raises(SystemExit, match="expected published status"):
        checker().check(root)

    # Remove remaining draft labels from the synthetic published release.
    module = checker()
    for name in module.INSTALL_DOCS + (
        "docs/desktop-only-compatibility-and-upgrade.md",
        "docs/cross-harness-architecture.md",
        "integrations/managed/README.md",
        "docs/publishing.md",
        "docs/publishing.zh-CN.md",
    ):
        path = root / name
        text = path.read_text(encoding="utf-8")
        text = re.sub(
            rf"(WorkBuddy|Connector)(\s+`?{re.escape(version)}`?)\s+(?:source\s+)?(?:candidate|draft)\b",
            r"\1\2 release",
            text,
        )
        text = re.sub(
            rf"unpublished(\s+(?:WorkBuddy|Connector)\s+`?{re.escape(version)})",
            r"published\1",
            text,
        )
        text = text.replace(
            f"未发布的 WorkBuddy {version}", f"已发布的 WorkBuddy {version}"
        )
        path.write_text(text, encoding="utf-8")
    module.check(root)


@pytest.mark.parametrize(
    ("relative", "old", "new"),
    [
        (
            "docs/quickstart.md",
            "uvx --from qdrant-memory-mcp==0.4.0",
            "uvx --from qdrant-memory-mcp==0.3.7",
        ),
        (
            "README.zh-CN.md",
            "hermes-plugin-qdrant-memory[mcp]==0.8.0",
            "hermes-plugin-qdrant-memory[mcp]==0.8.1",
        ),
        (
            "docs/hermes-compatibility.md",
            "7d015a3892fa865d9c0e22700c8576e9575681c3",
            "62cf418f3de3ab59dd93989eb5f5c40131317605",
        ),
        (
            "README.md",
            "https://github.com/NousResearch/hermes-agent/blob/main/plugin-catalog/qdrant-memory.yaml",
            "https://example.com/catalog",
        ),
        (
            "CHANGELOG.md",
            "## 0.4.0 (2026-12-18)",
            "## 0.4.0 (pending publication)",
        ),
        (
            "docs/architecture.md",
            "the published 0.4.0 MCP distribution",
            "the MCP 0.4.0 candidate",
        ),
        (
            "plugins/qdrant-memory/requirements.txt",
            "hermes-plugin-qdrant-memory[mcp,local]==0.8.0",
            "hermes-plugin-qdrant-memory[mcp,local]==0.8.1",
        ),
        (
            "plugins/qdrant-memory/skills/qdrant-memory/SKILL.md",
            'version: "0.4.10"',
            'version: "0.4.11"',
        ),
    ],
)
def test_documentation_drift_fails(tmp_path, relative, old, new):
    """Detect stale installation, catalog, publication and Skill documentation."""
    root = _copy_pin_tree(tmp_path)
    _replace(root, relative, old, new)
    with pytest.raises(SystemExit) as failure:
        checker().check(root)
    assert relative in str(failure.value) or "README.zh-CN.md" in str(failure.value)


@pytest.mark.parametrize(
    ("relative", "keys", "value"),
    [
        ("release-channels.json", ("dsh_bundle", "published_runtime"), "0.8.0"),
        ("release-channels.json", ("launcher", "published_runtime"), "0.8.0"),
        ("release-channels.json", ("mcp", "published_runtime"), "0.8.1"),
        ("server.json", ("version",), "0.3.7"),
        ("runtime-source.json", ("version",), "0.8.1"),
    ],
)
def test_release_metadata_relationship_drift_fails(tmp_path, relative, keys, value):
    """Detect inconsistent Runtime, MCP, Registry and Launcher metadata."""
    root = _copy_pin_tree(tmp_path)

    def change(data):
        """Set the selected metadata field to an inconsistent value."""
        for key in keys[:-1]:
            data = data[key]
        data[keys[-1]] = value

    _edit_json(root, relative, change)
    with pytest.raises(SystemExit):
        checker().check(root)


def test_historical_records_do_not_affect_current_status_check(tmp_path):
    """Preserve historical descriptions of versions that were once candidates."""
    root = _copy_pin_tree(tmp_path)
    path = root / "docs/dsh-validation.md"
    with path.open("a", encoding="utf-8") as stream:
        stream.write(
            "\nThe unpublished Bundle 0.2.0-rc.10 candidate was tested here.\n"
        )
    checker().check(root)
