"""Resolve the reviewed public Launcher receipt for the WorkBuddy manifest."""

import json
import re

PACKAGE = "@cnkang/qdrant-memory-launcher"
VERSION = re.compile(
    r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
    r"(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
)


def read_launcher_pin(root, mcp):
    """Require the manifest's exact npm version and its matching release receipt."""
    spec = mcp["mcpServers"]["qdrant-memory"]["args"][1]
    name, _, version = spec.rpartition("@")
    if name != PACKAGE or not VERSION.fullmatch(version):
        raise ValueError("WorkBuddy requires an exact public Launcher version")
    directory = root / "launcher-releases"
    receipt = directory / f"{version}.json"
    if directory.is_symlink() or receipt.is_symlink():
        raise ValueError("WorkBuddy Launcher receipt may not be a symlink")
    pin = json.loads(receipt.read_text(encoding="utf-8"))
    if not isinstance(pin, dict) or (pin.get("name"), pin.get("version")) != (name, version):
        raise ValueError("WorkBuddy manifest and Launcher receipt disagree")
    return pin
