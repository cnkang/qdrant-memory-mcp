"""Pack one same-repository Launcher candidate without changing any publish pin."""

import argparse
import json
import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from pack_launcher import FILES, ROOT, inspect, normalize, sha512_integrity

NAME = "@cnkang/qdrant-memory-launcher"
MAX_FILE = 4 * 1024 * 1024


def git_object_id(value):
    """Canonicalize a Git object ID; never accept a revision expression or option."""
    if not re.fullmatch(r"[0-9a-f]{40}", value):
        raise ValueError("Candidate source or blob must be a full lower-case Git SHA")
    return bytes.fromhex(value).hex()


def checked_source(repo, source_sha):
    """Limit candidates to pushed descendants of the trusted workflow checkout."""
    source = git_object_id(source_sha)
    kind = subprocess.check_output(
        ["git", "cat-file", "-t", "--end-of-options", source], cwd=repo, timeout=30
    )
    if kind.strip() != b"commit":
        raise ValueError("Candidate source must name a commit directly")
    refs = subprocess.check_output(
        [
            "git",
            "for-each-ref",
            f"--contains={source}",
            "--format=%(refname)",
            "--",
            "refs/remotes/origin",
        ],
        cwd=repo,
        timeout=30,
    )
    if not set(refs.splitlines()) - {b"refs/remotes/origin/HEAD"}:
        raise ValueError("Candidate must be reachable from a branch in this repository")
    subprocess.run(
        ["git", "merge-base", "--is-ancestor", "--end-of-options", "HEAD", source],
        cwd=repo,
        timeout=30,
        check=True,
    )
    return source


def stage_source(repo, source, stage):
    """Copy only the allowlisted regular Git blobs to the npm packing directory."""
    for name in sorted(FILES):
        path = "integrations/managed/" + name
        mode, kind, oid, size = subprocess.check_output(
            [
                "git",
                "ls-tree",
                "--format=%(objectmode) %(objecttype) %(objectname) %(objectsize)",
                "--end-of-options",
                source,
                "--",
                path,
            ],
            cwd=repo,
            timeout=30,
        ).split()
        if kind != b"blob" or mode not in {b"100644", b"100755"}:
            raise ValueError(f"Candidate launcher member is not a regular file: {name}")
        if int(size) > MAX_FILE:
            raise ValueError(f"Candidate launcher member is too large: {name}")
        blob = subprocess.check_output(
            [
                "git",
                "cat-file",
                "blob",
                "--end-of-options",
                git_object_id(oid.decode("ascii")),
            ],
            cwd=repo,
            timeout=30,
        )
        local = stage / name
        local.write_bytes(blob)
        local.chmod(0o755 if mode == b"100755" else 0o644)


def candidate_filename(stage, public_version):
    """Reject reusing the public answer or packaging an unrelated npm project."""
    package = json.loads((stage / "package.json").read_text(encoding="utf-8"))
    version = package["version"]
    if package["name"] != NAME or not re.fullmatch(r"\d+\.\d+\.\d+-rc\.\d+", version):
        raise ValueError("Expected a prerelease managed launcher package")
    if version == public_version:
        raise ValueError("Candidate must not reuse the pinned public version")
    if package["bin"] != {"qdrant-memory-launcher": "launcher.mjs"}:
        raise ValueError("Unexpected candidate executable")
    if any(
        package.get(key)
        for key in ("dependencies", "optionalDependencies", "peerDependencies")
    ):
        raise ValueError("The managed launcher must not install npm dependencies")
    if set(package["files"]) | {"package.json"} != FILES:
        raise ValueError("Unexpected candidate npm allowlist")
    return version, f"cnkang-qdrant-memory-launcher-{version}.tgz"


def pack(stage, output, workspace):
    """Run npm without tokens, settings, or lifecycle scripts."""
    user_rc, global_rc = workspace / "user.npmrc", workspace / "global.npmrc"
    user_rc.touch(mode=0o600)
    global_rc.touch(mode=0o600)
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(workspace),
        "npm_config_userconfig": str(user_rc),
        "npm_config_globalconfig": str(global_rc),
        "npm_config_cache": str(workspace / "npm-cache"),
        "npm_config_registry": "https://registry.npmjs.org/",
        "npm_config_pack_destination": str(output),
    }
    raw = subprocess.check_output(
        ["npm", "pack", "--json", "--ignore-scripts"],
        cwd=stage,
        env=env,
        text=True,
        timeout=120,
    )
    return normalize(json.loads(raw))


def build(repo, source_sha, output):
    """Write a single immutable candidate artifact and its evidence manifest."""
    source = checked_source(repo, source_sha)
    public_version = json.loads(
        (repo / "launcher-source.json").read_text(encoding="utf-8")
    )["version"]
    output.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory(prefix="launcher-candidate-") as directory:
        workspace = Path(directory)
        stage = workspace / "source"
        stage.mkdir()
        stage_source(repo, source, stage)
        version, filename = candidate_filename(stage, public_version)
        report = pack(stage, output, workspace)
        if report["filename"] != filename:
            raise ValueError("Unexpected candidate npm package filename")
        archive = output / filename
        sha256 = inspect(archive, stage)
        integrity = sha512_integrity(archive)
        if report["integrity"] != integrity or archive.stat().st_size > MAX_FILE:
            raise ValueError("Candidate package integrity or size mismatch")
    evidence = {
        "kind": "launcher-candidate",
        "name": NAME,
        "version": version,
        "source_sha": source,
        "filename": filename,
        "sha256": sha256,
        "integrity": integrity,
        "size": archive.stat().st_size,
    }
    (output / "candidate.json").write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
    )
    return evidence


def main():
    """Parse an exact source commit and a fresh output directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(build(ROOT, args.source_sha, args.output_dir.absolute())))


if __name__ == "__main__":
    main()
