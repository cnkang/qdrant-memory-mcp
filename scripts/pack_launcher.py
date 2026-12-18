"""Build and inspect the npm launcher archive without publishing it.

npm does not emit identical tarball bytes on every operating system, so the
integrity recorded in ``launcher-releases/<version>.json`` belongs to the machine that
published the archive. Continuous integration compares the published tarball
with this checkout instead of repacking it; see ``verify_published_launcher.py``.
"""

import argparse
import base64
import hashlib
import json
import os
import re
import stat
import subprocess
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "@cnkang/qdrant-memory-launcher"
RELEASES = Path("launcher-releases")
PRERELEASE = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+-rc\.[0-9]+")
FILES = {
    "package.json", "launcher.mjs", "provision.mjs", "bridge.mjs", "bootstrap.mjs",
    "tools.json", "runtime.json", "requirements.in", "requirements.lock",
    "README.md", "LICENSE", "THIRD_PARTY_NOTICES.md",
}


def published_launcher_pin(root):
    """Select the immutable receipt for this checkout, not an adapter's pin."""
    source = root / "integrations/managed"
    package = json.loads((source / "package.json").read_text(encoding="utf-8"))
    version = package["version"]
    if package["name"] != NAME or not isinstance(version, str) or not PRERELEASE.fullmatch(version):
        raise ValueError("Expected an exact managed launcher prerelease identity")
    receipts = root / RELEASES
    receipt = receipts / f"{version}.json"
    if receipts.is_symlink() or receipt.is_symlink():
        raise ValueError("Launcher release receipt must not be a symlink")
    pin = json.loads(receipt.read_text(encoding="utf-8"))
    runtime = json.loads((source / "runtime.json").read_text(encoding="utf-8"))
    if (pin["name"], pin["version"], pin["runtime_version"]) != (NAME, version, runtime["version"]):
        raise ValueError("Launcher release receipt differs from this checkout")
    return pin


def inspect(archive, source):
    """Require the exact reviewed payload, license and executable entry point."""
    with tarfile.open(archive, "r:gz") as package:
        members = package.getmembers()
        expected = {"package/" + name for name in FILES}
        if len(members) != len(expected) or {m.name for m in members} != expected:
            raise ValueError("Unexpected launcher package contents")
        for member in members:
            if not member.isfile() or member.size > 4 * 1024 * 1024:
                raise ValueError("Launcher payload must contain bounded regular files")
            path = source / member.name.removeprefix("package/")
            if path.is_symlink() or not path.is_file():
                raise ValueError("Launcher input must be a regular file")
            if package.extractfile(member).read() != path.read_bytes():
                raise ValueError("Launcher package differs from source")
            if member.name == "package/launcher.mjs" and not member.mode & stat.S_IXUSR:
                raise ValueError("Launcher CLI must be executable")
    return hashlib.sha256(archive.read_bytes()).hexdigest()


def sha512_integrity(archive):
    """Return npm's SHA-512 SRI value for the final archive bytes."""
    digest = hashlib.sha512(archive.read_bytes()).digest()
    return "sha512-" + base64.b64encode(digest).decode("ascii")


def normalize(report):
    """Accept both npm pack --json shapes: one array item or one keyed entry."""
    if isinstance(report, dict):
        values = list(report.values())
        if len(values) != 1 or not isinstance(values[0], dict):
            raise ValueError("Unexpected npm pack report")
        return values[0]
    packed, = report
    return packed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    source = ROOT / "integrations/managed"
    output = args.output_dir.absolute()
    if output.is_relative_to(ROOT) and output != ROOT / "dist/launcher":
        raise ValueError("Repository output must be dist/launcher")
    if any(p.is_symlink() for p in [output, *output.parents]):
        raise ValueError("Output symlink forbidden")
    pin = published_launcher_pin(ROOT)
    output.mkdir(parents=True, exist_ok=True)
    # Pack in a fresh destination: never replace an existing release artifact.
    meta = json.loads((source / "package.json").read_text(encoding="utf-8"))
    filename = meta["name"].removeprefix("@").replace("/", "-") + "-" + meta["version"] + ".tgz"
    if (output / filename).exists():
        raise ValueError("Package already exists; choose a fresh output directory")
    # Keep user paths out of command arguments, including Windows .cmd parsing.
    env = {**os.environ, "npm_config_pack_destination": str(output)}
    if os.name == "nt":
        raw = subprocess.check_output(["npm.cmd", "pack", "--json", "--ignore-scripts"], cwd=source, env=env, text=True, timeout=120)
    else:
        raw = subprocess.check_output(["npm", "pack", "--json", "--ignore-scripts"], cwd=source, env=env, text=True, timeout=120)
    packed = normalize(json.loads(raw))
    if packed["filename"] != filename:
        raise ValueError("Unexpected npm package identity")
    archive = output / filename
    archive_integrity = sha512_integrity(archive)
    if (packed.get("integrity") != pin.get("integrity")
            or archive_integrity != pin.get("integrity")):
        archive.unlink(missing_ok=True)
        raise ValueError("Packed launcher integrity differs from the exact release receipt")
    print(json.dumps({"archive": str(archive), "sha256": inspect(archive, source), "integrity": archive_integrity}))


if __name__ == "__main__":
    main()
