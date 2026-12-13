"""Build and inspect the DSH bundle archive without publishing it."""

import argparse
import gzip
import hashlib
import io
import json
import os
import re
import subprocess
import tarfile
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE_JSON = "package.json"
FILES = {PACKAGE_JSON, "cordis.patch.yml", "README.md", "LICENSE", "index.js", "native/index.js"}
PAYLOAD_LIMIT = 1024 * 1024
ARCHIVE_LIMIT = 4 * 1024 * 1024
# Six bounded files plus tar headers, padding and metadata.
EXPANDED_LIMIT = 8 * 1024 * 1024


def bounded_bytes(source, name):
    """Read one reviewed payload file within the bounded inspection size."""
    path = payload_path(source, name)
    with path.open('rb') as payload:
        data = payload.read(PAYLOAD_LIMIT + 1)
    if len(data) > PAYLOAD_LIMIT:
        raise ValueError('Bundle input exceeds the bounded payload size')
    return data


def validate_identity(meta):
    """Reject path-bearing identities before deriving an output filename."""
    if meta.get('name') != '@cnkang/qdrant-memory-dsh-bundle' or not re.fullmatch(
        r'(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)(?:-rc\.[1-9]\d*)?',
        meta.get('version', ''), re.ASCII,
    ):
        raise ValueError('Unexpected bundle package identity')


def payload_path(source, name):
    """Map the single canonical Native source into the reviewed bundle payload."""
    path = source.parent / 'native/index.js' if name == 'native/index.js' else source / name
    if any(part.is_symlink() for part in [path, *path.parents]):
        raise ValueError('Bundle input symlink forbidden')
    return path


def archive_bytes(archive, expected_sha256):
    """Bound compressed and expanded bytes before parsing any tar metadata."""
    if archive.is_symlink() or not archive.is_file():
        raise ValueError("Bundle archive must be a regular file without symlinks")
    with archive.open("rb") as stream:
        data = stream.read(ARCHIVE_LIMIT + 1)
    if len(data) > ARCHIVE_LIMIT:
        raise ValueError("Bundle archive exceeds size limit")
    digest = hashlib.sha256(data).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError("Bundle archive differs from approved SHA-256")
    # Verify the very bytes we hashed, not a second read of a replaceable path.
    with gzip.GzipFile(fileobj=io.BytesIO(data), mode="rb") as stream:
        expanded = stream.read(EXPANDED_LIMIT + 1)
    if len(expanded) > EXPANDED_LIMIT:
        raise ValueError("Expanded bundle archive exceeds size limit")
    return expanded, digest


def inspect(archive, source, *, expected_sha256=None):
    """Require the exact reviewed payload and a valid dsh.bundle manifest."""
    expanded, digest = archive_bytes(archive, expected_sha256)
    with tarfile.open(fileobj=io.BytesIO(expanded), mode="r:") as package:
        members = package.getmembers()
        expected = {"package/" + name for name in FILES}
        if len(members) != len(expected) or {m.name for m in members} != expected:
            raise ValueError("Unexpected bundle package contents")
        for member in members:
            if not member.isfile() or member.size > PAYLOAD_LIMIT:
                raise ValueError("Bundle payload must contain bounded regular files")
            name = member.name.removeprefix("package/")
            path = payload_path(source, name)
            if path.is_symlink() or not path.is_file():
                raise ValueError("Bundle input must be a regular file")
            source_data = bounded_bytes(source, name)
            member_data = package.extractfile(member).read(PAYLOAD_LIMIT + 1)
            if len(member_data) > PAYLOAD_LIMIT:
                raise ValueError("Bundle payload must contain bounded regular files")
            if member_data != source_data:
                raise ValueError("Bundle package differs from source")
    meta = json.loads(bounded_bytes(source, PACKAGE_JSON))
    if meta.get("dsh", {}).get("bundle", {}).get("patch") != "./cordis.patch.yml":
        raise ValueError("Bundle manifest must declare the reviewed patch file")
    if meta.get("private"):
        raise ValueError("Published bundle must not be private")
    validate_identity(meta)
    if meta.get('main') != './index.js' or meta.get('imports') != {'#qdrant-native': './native/index.js'}:
        raise ValueError('Unexpected bundle Host module')
    return digest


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
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output-dir", type=Path)
    mode.add_argument("--verify-archive", nargs=2, metavar=("TGZ", "APPROVED_SHA256"),
                      help="Check an existing archive against the approved digest and this checkout")
    args = parser.parse_args()
    source = ROOT / "integrations/dsh/bundle"
    if args.verify_archive:
        filename, approved = args.verify_archive
        try:
            digest = inspect(Path(filename), source, expected_sha256=approved)
        except (ValueError, OSError, EOFError, zlib.error, tarfile.TarError) as error:
            parser.error(str(error))
        print(json.dumps({"archive": filename, "sha256": digest}))
        return
    output = args.output_dir.absolute()
    if output.is_relative_to(ROOT) and output != ROOT / "dist/dsh-bundle":
        raise ValueError("Repository output must be dist/dsh-bundle")
    if any(p.is_symlink() for p in [output, *output.parents]):
        raise ValueError("Output symlink forbidden")
    output.mkdir(parents=True, exist_ok=True)
    # Pack in a fresh destination: never replace an existing release artifact.
    meta = json.loads(bounded_bytes(source, PACKAGE_JSON))
    validate_identity(meta)
    filename = meta["name"].removeprefix("@").replace("/", "-") + "-" + meta["version"] + ".tgz"
    if (output / filename).exists():
        raise ValueError("Package already exists; choose a fresh output directory")
    env = {**os.environ, "npm_config_pack_destination": str(output)}
    with tempfile.TemporaryDirectory(prefix='qdrant-dsh-pack-') as temporary:
        stage = Path(temporary)
        for name in sorted(FILES):
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(bounded_bytes(source, name))
        raw = subprocess.check_output(
            ['npm.cmd' if os.name == 'nt' else 'npm', 'pack', '--json', '--ignore-scripts'],
            cwd=stage, env=env, text=True, timeout=120,
        )
    packed = normalize(json.loads(raw))
    if packed["filename"] != filename:
        raise ValueError("Unexpected npm package identity")
    archive = output / filename
    print(json.dumps({"archive": str(archive), "sha256": inspect(archive, source), "integrity": packed["integrity"]}))


if __name__ == "__main__":
    main()
