"""Keep the candidate builder on exact same-repository Git bytes."""

import importlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

builder = importlib.import_module("pack_launcher_candidate")


def git(root, *args):
    """Run Git using a disposable checkout, with no global hook or template."""
    return subprocess.check_output(
        [
            "git",
            "-c",
            "core.hooksPath=" + str(root / "empty-hooks"),
            "-C",
            str(root),
            *args,
        ],
        text=True,
        timeout=30,
    ).strip()


@pytest.fixture
def staging_repo(tmp_path):
    """Store one updated Launcher candidate and return to its trusted base."""
    repo = tmp_path / "repo"
    repo.mkdir()
    git(
        repo,
        "init",
        "-q",
        "--initial-branch=main",
        "--object-format=sha1",
        "--template=",
    )
    git(repo, "config", "--local", "user.email", "candidate-test@example.invalid")
    git(repo, "config", "--local", "user.name", "Candidate Test")
    git(repo, "config", "--local", "commit.gpgsign", "false")
    source = repo / "integrations/managed"
    shutil.copytree(ROOT / "integrations/managed", source)
    shutil.copy(ROOT / "launcher-source.json", repo / "launcher-source.json")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "public baseline")
    base = git(repo, "rev-parse", "HEAD")
    git(repo, "switch", "-qc", "candidate")
    package = json.loads((source / "package.json").read_text(encoding="utf-8"))
    package["version"] = "0.1.0-rc.999"
    (source / "package.json").write_text(json.dumps(package), encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "release candidate")
    candidate = git(repo, "rev-parse", "HEAD")
    git(repo, "switch", "-q", "main")
    assert git(repo, "rev-parse", "HEAD") == base
    return repo, candidate


def test_candidate_requires_full_sha_and_own_remote_ref(staging_repo):
    repo, candidate = staging_repo
    with pytest.raises(ValueError, match="full lower-case Git SHA"):
        builder.checked_source(repo, "candidate")
    git(repo, "update-ref", "refs/remotes/fork/candidate", candidate)
    with pytest.raises(ValueError, match="branch in this repository"):
        builder.checked_source(repo, candidate)
    git(repo, "update-ref", "refs/remotes/origin/candidate", candidate)
    builder.checked_source(repo, candidate)


def test_candidate_cannot_use_stale_base(staging_repo):
    repo, candidate = staging_repo
    git(repo, "update-ref", "refs/remotes/origin/candidate", candidate)
    git(repo, "commit", "--allow-empty", "-qm", "new trusted base")
    with pytest.raises(subprocess.CalledProcessError):
        builder.checked_source(repo, candidate)


@pytest.mark.skipif(
    os.name == "nt" or shutil.which("npm") is None,
    reason="Pack workflow uses Ubuntu and npm",
)
def test_packer_uses_git_blobs_not_worktree_and_preserves_public_pin(
    staging_repo, tmp_path
):
    repo, candidate = staging_repo
    git(repo, "update-ref", "refs/remotes/origin/candidate", candidate)
    public_pin = (repo / "launcher-source.json").read_bytes()
    (repo / "integrations/managed/tools.json").write_text(
        "uncommitted", encoding="utf-8"
    )
    evidence = builder.build(repo, candidate, tmp_path / "bundle")
    assert evidence["kind"] == "launcher-candidate"
    assert evidence["source_sha"] == candidate
    assert evidence["name"] == builder.NAME
    assert evidence["version"] == "0.1.0-rc.999"
    assert len(evidence["sha256"]) == 64
    assert evidence["integrity"].startswith("sha512-")
    assert (tmp_path / "bundle" / evidence["filename"]).is_file()
    assert (repo / "launcher-source.json").read_bytes() == public_pin


@pytest.mark.skipif(os.name == "nt", reason="Fixture creates a native symlink")
def test_packer_rejects_a_nonregular_candidate_member(staging_repo, tmp_path):
    repo, _ = staging_repo
    git(repo, "switch", "-q", "candidate")
    member = repo / "integrations/managed/tools.json"
    member.unlink()
    member.symlink_to("runtime.json")
    git(repo, "add", str(member))
    git(repo, "commit", "-qm", "unsupported payload member")
    unsafe = git(repo, "rev-parse", "HEAD")
    git(repo, "update-ref", "refs/remotes/origin/candidate", unsafe)
    git(repo, "switch", "-q", "main")
    with pytest.raises(ValueError, match="not a regular file"):
        builder.build(repo, unsafe, tmp_path / "bundle")
