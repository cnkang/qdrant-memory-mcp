"""Keep the candidate builder on exact same-repository Git bytes."""

import importlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from test_pack_scripts import write_archive

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

builder = importlib.import_module("pack_launcher_candidate")
PUBLIC_VERSION = builder.published_launcher_pin(ROOT)["version"]
PUBLIC_RECEIPT = Path("launcher-releases") / f"{PUBLIC_VERSION}.json"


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
    git(repo, "config", "--local", "core.symlinks", "false")
    source = repo / "integrations/managed"
    shutil.copytree(ROOT / "integrations/managed", source)
    shutil.copytree(ROOT / "launcher-releases", repo / "launcher-releases")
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
    for ref in ("candidate", "HEAD~1", "--all", candidate[:-1], candidate.upper()):
        with pytest.raises(ValueError, match="full lower-case Git SHA"):
            builder.checked_source(repo, ref)
    blob = git(repo, "rev-parse", f"{candidate}:integrations/managed/tools.json")
    with pytest.raises(ValueError, match="must name a commit directly"):
        builder.checked_source(repo, blob)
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


def test_packer_uses_git_blobs_not_worktree_and_preserves_public_pin(
    staging_repo, tmp_path, monkeypatch
):
    repo, candidate = staging_repo
    git(repo, "update-ref", "refs/remotes/origin/candidate", candidate)
    public_pin = (repo / PUBLIC_RECEIPT).read_bytes()
    (repo / "integrations/managed/tools.json").write_text(
        "uncommitted", encoding="utf-8"
    )
    expected_tools = subprocess.check_output(
        ["git", "show", f"{candidate}:integrations/managed/tools.json"],
        cwd=repo,
        timeout=30,
    )

    check_output = subprocess.check_output

    def npm_fixture(argv, *args, **kwargs):
        if argv[0] != "npm":
            return check_output(argv, *args, **kwargs)
        # Exercise the actual pack command and its argument/environment
        # contract without requiring an npm launcher or filesystem mode bits.
        assert argv == ["npm", "pack", "--json", "--ignore-scripts"]
        assert kwargs["text"] is True
        assert "NPM_TOKEN" not in kwargs["env"]
        stage = kwargs["cwd"]
        output = Path(kwargs["env"]["npm_config_pack_destination"])
        assert (stage / "tools.json").read_bytes() == expected_tools
        filename = "cnkang-qdrant-memory-launcher-0.1.0-rc.999.tgz"
        archive = output / filename
        write_archive(archive, builder, stage, "launcher.mjs")
        return json.dumps(
            [{"filename": filename, "integrity": builder.sha512_integrity(archive)}]
        )

    monkeypatch.setenv("NPM_TOKEN", "synthetic-candidate-test-token")
    monkeypatch.setattr(builder.subprocess, "check_output", npm_fixture)
    evidence = builder.build(repo, candidate, tmp_path / "bundle")
    assert evidence["kind"] == "launcher-candidate"
    assert evidence["source_sha"] == candidate
    assert evidence["name"] == builder.NAME
    assert evidence["version"] == "0.1.0-rc.999"
    assert len(evidence["sha256"]) == 64
    assert evidence["integrity"].startswith("sha512-")
    assert (tmp_path / "bundle" / evidence["filename"]).is_file()
    assert (repo / PUBLIC_RECEIPT).read_bytes() == public_pin


def test_packer_rejects_a_nonregular_candidate_member(staging_repo, tmp_path):
    repo, _ = staging_repo
    git(repo, "switch", "-q", "candidate")
    relative = "integrations/managed/tools.json"
    member = repo / relative
    # Build the rejected Git mode directly. Windows runners do not need the
    # privilege to create a symlink on disk for this Git object test.
    member.write_bytes(b"runtime.json")
    blob = git(repo, "hash-object", "-w", "--", relative)
    git(repo, "update-index", "--cacheinfo", f"120000,{blob},{relative}")
    git(repo, "commit", "-qm", "unsupported payload member")
    unsafe = git(repo, "rev-parse", "HEAD")
    assert git(repo, "ls-tree", unsafe, "--", relative).startswith("120000 blob ")
    git(repo, "update-ref", "refs/remotes/origin/candidate", unsafe)
    git(repo, "switch", "-q", "main")
    with pytest.raises(ValueError, match="not a regular file"):
        builder.build(repo, unsafe, tmp_path / "bundle")


@pytest.mark.parametrize(
    ("overrides", "error"),
    [
        ({"name": "@other/launcher"}, "Expected a prerelease"),
        ({"version": "0.1.0"}, "Expected a prerelease"),
        ({"version": PUBLIC_VERSION}, "must not reuse the pinned public version"),
        ({"bin": {"launcher": "other.mjs"}}, "Unexpected candidate executable"),
        ({"dependencies": {"other": "1.0.0"}}, "must not install npm dependencies"),
        ({"files": []}, "Unexpected candidate npm allowlist"),
    ],
)
def test_candidate_rejects_wrong_identity_or_install_contract(
    tmp_path, overrides, error
):
    """The prepublication path cannot relabel or extend an unrelated package."""
    manifest = json.loads(
        (ROOT / "integrations/managed/package.json").read_text(encoding="utf-8")
    )
    manifest.update({"version": "0.1.0-rc.999", **overrides})
    (tmp_path / "package.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match=error):
        builder.candidate_filename(tmp_path, PUBLIC_VERSION)
