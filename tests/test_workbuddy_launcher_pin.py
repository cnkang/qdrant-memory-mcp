"""The WorkBuddy receipt follows the manifest and never falls back to other consumers."""

import json
from pathlib import Path

import pytest

from integrations.workbuddy.launcher_pin import read_launcher_pin

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "integrations/workbuddy/mcp.json"
RECEIPT = ROOT / "launcher-releases/0.1.0-rc.18.json"


def test_workbuddy_uses_versioned_receipt():
    config = json.loads(MANIFEST.read_text(encoding="utf-8"))
    pin = read_launcher_pin(ROOT, config)
    assert pin == json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert pin["runtime_version"] == "0.8.1"
    assert pin != json.loads((ROOT / "launcher-source.json").read_text(encoding="utf-8"))


def test_missing_receipt_does_not_use_legacy_default(tmp_path):
    config = json.loads(MANIFEST.read_text(encoding="utf-8"))
    (tmp_path / "launcher-source.json").write_bytes((ROOT / "launcher-source.json").read_bytes())
    with pytest.raises(FileNotFoundError):
        read_launcher_pin(tmp_path, config)


@pytest.mark.parametrize("spec", ["@cnkang/qdrant-memory-launcher@next", "@cnkang/qdrant-memory-launcher@../rc.16", "other@0.1.0-rc.18"])
def test_invalid_manifest_package(tmp_path, spec):
    config = json.loads(MANIFEST.read_text(encoding="utf-8"))
    config["mcpServers"]["qdrant-memory"]["args"][1] = spec
    with pytest.raises(ValueError, match="exact public Launcher"):
        read_launcher_pin(tmp_path, config)


def test_conflicting_receipt_fails(tmp_path):
    config = json.loads(MANIFEST.read_text(encoding="utf-8"))
    receipts = tmp_path / RECEIPT.parent.name
    receipts.mkdir()
    (receipts / RECEIPT.name).write_bytes((ROOT / "launcher-source.json").read_bytes())
    with pytest.raises(ValueError, match="receipt disagree"):
        read_launcher_pin(tmp_path, config)
