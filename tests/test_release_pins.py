"""Release pins stay aligned with one source per product line."""

import importlib.util
import json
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


def _copy_pin_tree(tmp_path):
    names = [
        "release-channels.json",
        "pyproject.toml",
        "integrations/dsh/bundle/package.json",
        "integrations/dsh/bundle/package-lock.json",
        "integrations/dsh/bundle/index.js",
        "integrations/dsh/bundle/README.md",
        "integrations/dsh/README.md",
        "integrations/workbuddy/connector-meta.json",
        "integrations/workbuddy/mcp.json",
        "integrations/workbuddy/skill-source.json",
        "integrations/workbuddy/README.md",
        "docs/dsh-native/release-readiness.md",
        "docs/cross-harness-architecture.md",
        "docs/dsh-integration.md",
        "docs/dsh-integration.zh-CN.md",
        "docs/dsh-validation.md",
        "README.md",
        "README.zh-CN.md",
        "launcher-releases",
    ]
    for name in names:
        source = ROOT / name
        destination = tmp_path / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, destination)
        else:
            shutil.copy2(source, destination)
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
