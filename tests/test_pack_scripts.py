"""The npm pack steps keep their output policy and identity checks."""

import gzip
import hashlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

SCRIPTS = {
    "pack_launcher": {
        "source": ROOT / "integrations/managed",
        "output": "dist/launcher",
        "executable": "launcher.mjs",
    },
    "pack_dsh_bundle": {
        "source": ROOT / "integrations/dsh/bundle",
        "output": "dist/dsh-bundle",
        "executable": None,
    },
}


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_archive(destination, module, source, executable):
    """Write the payload npm would have produced, from the reviewed source."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(destination, "w:gz") as package:
        for name in sorted(module.FILES):
            path = module.payload_path(source, name) if hasattr(module, 'payload_path') else source / name
            data = path.read_bytes()
            member = tarfile.TarInfo("package/" + name)
            member.mode = 0o755 if name == executable else 0o644
            member.size = len(data)
            package.addfile(member, io.BytesIO(data))


def prepare_launcher_pin(tmp_path, module, source):
    repo_root = tmp_path / "repo"
    managed_source = repo_root / "integrations" / "managed"
    managed_source.parent.mkdir(parents=True)
    managed_source.symlink_to(source, target_is_directory=True)
    fixture_archive = tmp_path / "launcher-fixture.tgz"
    write_archive(fixture_archive, module, source, "launcher.mjs")
    integrity = module.sha512_integrity(fixture_archive)
    package = json.loads((source / "package.json").read_text(encoding="utf-8"))
    runtime = json.loads((source / "runtime.json").read_text(encoding="utf-8"))
    pin = {"name": package["name"], "version": package["version"],
           "runtime_version": runtime["version"], "integrity": integrity}
    receipts = repo_root / "launcher-releases"
    receipts.mkdir()
    (receipts / f"{package['version']}.json").write_text(json.dumps(pin), encoding="utf-8")
    return fixture_archive, integrity, repo_root


@pytest.mark.parametrize("name", sorted(SCRIPTS))
def test_normalize_accepts_both_npm_report_shapes(name):
    module = load(name)
    packed = {"filename": "x.tgz", "integrity": "sha512-abc"}
    assert module.normalize([packed]) == packed
    assert module.normalize({"x": packed}) == packed


@pytest.mark.parametrize("name", sorted(SCRIPTS))
def test_normalize_rejects_an_unknown_report_shape(name):
    module = load(name)
    with pytest.raises(ValueError):
        module.normalize({"a": {"filename": "x.tgz"}, "b": {"filename": "y.tgz"}})
    with pytest.raises(ValueError):
        module.normalize({"a": "not-a-report"})


@pytest.mark.parametrize("name", sorted(SCRIPTS))
def test_main_packs_once_into_an_external_directory(name, tmp_path, monkeypatch, capsys):
    script = SCRIPTS[name]
    module = load(name)
    source = script["source"]
    meta = json.loads((source / "package.json").read_text(encoding="utf-8"))
    filename = meta["name"].removeprefix("@").replace("/", "-") + "-" + meta["version"] + ".tgz"
    integrity = "sha512-abc"
    fixture_archive = None
    if name == "pack_launcher":
        fixture_archive, integrity, repo_root = prepare_launcher_pin(tmp_path, module, source)
        monkeypatch.setattr(module, "ROOT", repo_root)

    def fake_pack(command, cwd, env, text, timeout):
        assert command[0] in ("npm", "npm.cmd")
        assert "--ignore-scripts" in command
        assert env["npm_config_pack_destination"] == str(tmp_path / "out")
        archive = Path(env["npm_config_pack_destination"]) / filename
        if fixture_archive:
            archive.parent.mkdir(parents=True, exist_ok=True)
            archive.write_bytes(fixture_archive.read_bytes())
        else:
            write_archive(archive, module, source, script["executable"])
        return json.dumps([{"filename": filename, "integrity": integrity}])

    monkeypatch.setattr(module.subprocess, "check_output", fake_pack)
    monkeypatch.setattr(sys, "argv", [name + ".py", "--output-dir", str(tmp_path / "out")])
    module.main()

    report = json.loads(capsys.readouterr().out)
    assert report["archive"].endswith(filename)
    assert report["integrity"] == integrity
    assert len(report["sha256"]) == 64
    assert (tmp_path / "out" / filename).is_file()


def test_launcher_pack_rejects_integrity_mismatch(tmp_path, monkeypatch):
    name = "pack_launcher"
    script = SCRIPTS[name]
    module = load(name)
    source = script["source"]
    meta = json.loads((source / "package.json").read_text(encoding="utf-8"))
    filename = meta["name"].removeprefix("@").replace("/", "-") + "-" + meta["version"] + ".tgz"
    archive = tmp_path / "out" / filename
    fixture_archive, pinned_integrity, repo_root = prepare_launcher_pin(tmp_path, module, source)
    wrong_integrity = "sha512-" + "A" * 86 + "=="
    monkeypatch.setattr(module, "ROOT", repo_root)

    def fake_pack(command, cwd, env, text, timeout):
        assert command[0] in ("npm", "npm.cmd")
        assert "--ignore-scripts" in command
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_bytes(fixture_archive.read_bytes())
        return json.dumps([{"filename": filename, "integrity": wrong_integrity}])

    monkeypatch.setattr(module.subprocess, "check_output", fake_pack)
    monkeypatch.setattr(sys, "argv", [name + ".py", "--output-dir", str(tmp_path / "out")])
    with pytest.raises(ValueError, match="integrity differs"):
        module.main()

    assert not archive.exists()


def test_launcher_pack_rejects_modified_archive_bytes(tmp_path, monkeypatch):
    name = "pack_launcher"
    script = SCRIPTS[name]
    module = load(name)
    source = script["source"]
    meta = json.loads((source / "package.json").read_text(encoding="utf-8"))
    filename = meta["name"].removeprefix("@").replace("/", "-") + "-" + meta["version"] + ".tgz"
    archive = tmp_path / "out" / filename
    fixture_archive, pinned_integrity, repo_root = prepare_launcher_pin(tmp_path, module, source)
    monkeypatch.setattr(module, "ROOT", repo_root)

    def fake_pack(command, cwd, env, text, timeout):
        assert command[0] in ("npm", "npm.cmd")
        assert "--ignore-scripts" in command
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_bytes(fixture_archive.read_bytes() + b"tampered")
        return json.dumps([{"filename": filename, "integrity": pinned_integrity}])

    monkeypatch.setattr(module.subprocess, "check_output", fake_pack)
    monkeypatch.setattr(sys, "argv", [name + ".py", "--output-dir", str(tmp_path / "out")])
    with pytest.raises(ValueError, match="integrity differs"):
        module.main()

    assert not archive.exists()


@pytest.mark.parametrize("name", sorted(SCRIPTS))
def test_main_refuses_to_replace_a_release_artifact(name, tmp_path, monkeypatch):
    module = load(name)
    source = SCRIPTS[name]["source"]
    meta = json.loads((source / "package.json").read_text(encoding="utf-8"))
    filename = meta["name"].removeprefix("@").replace("/", "-") + "-" + meta["version"] + ".tgz"
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / filename).write_bytes(b"existing")

    monkeypatch.setattr(sys, "argv", [name + ".py", "--output-dir", str(tmp_path / "out")])
    with pytest.raises(ValueError):
        module.main()


@pytest.mark.parametrize("name", sorted(SCRIPTS))
def test_main_keeps_in_repository_outputs_at_the_reviewed_path(name, tmp_path, monkeypatch):
    module = load(name)
    script = SCRIPTS[name]
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv",
                        [name + ".py", "--output-dir", str(tmp_path / "elsewhere")])
    with pytest.raises(ValueError):
        module.main()

    # The reviewed path inside the repository is the one accepted, and it must be
    # the only one: a symlinked destination is refused before anything is packed.
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / script["output"].split("/")[1]).symlink_to(tmp_path / "target")
    monkeypatch.setattr(sys, "argv",
                        [name + ".py", "--output-dir", str(tmp_path / script["output"])])
    with pytest.raises(ValueError):
        module.main()


def test_dsh_direct_source_pack_fails_before_creating_an_archive(tmp_path):
    npm = shutil.which("npm")
    if not npm:
        pytest.skip("npm is needed to exercise prepack")
    result = subprocess.run(
        [npm, "pack", "--offline", "--ignore-scripts=false", "--pack-destination", str(tmp_path)],
        cwd=SCRIPTS["pack_dsh_bundle"]["source"], capture_output=True, text=True, timeout=30,
    )
    assert result.returncode != 0
    assert "scripts/pack_dsh_bundle.py" in result.stdout + result.stderr
    assert not list(tmp_path.glob("*.tgz"))


@pytest.mark.parametrize("condition", ["approved", "missing-native", "different-digest", "large", "expanded", "non-file"])
def test_verify_dsh_archive_checks_approved_bytes_and_reviewed_payload(
    tmp_path, monkeypatch, capsys, condition,
):
    module = load("pack_dsh_bundle")
    archive = tmp_path / "artifact.tgz"
    source = SCRIPTS["pack_dsh_bundle"]["source"]
    if condition == "missing-native":
        # Model a raw source pack even if its own integrity metadata matches.
        monkeypatch.setattr(module, "FILES", module.FILES - {"native/index.js"})
    write_archive(archive, module, source, None)
    verifier = load("pack_dsh_bundle")
    data = archive.read_bytes()
    approved = hashlib.sha256(data).hexdigest()
    if condition == "different-digest":
        approved = "0" * 64
    if condition == "large":
        verifier.ARCHIVE_LIMIT = len(data) - 1
    if condition == "expanded":
        verifier.EXPANDED_LIMIT = 32
    monkeypatch.setattr(sys, "argv", ["pack_dsh_bundle.py", "--verify-archive", approved])
    with open(os.devnull if condition == "non-file" else archive, "r", encoding="utf-8") as stream:
        monkeypatch.setattr(sys, "stdin", stream)
        if condition == "approved":
            verifier.main()
            assert json.loads(capsys.readouterr().out) == {"sha256": approved}
        else:
            with pytest.raises(SystemExit) as error:
                verifier.main()
            assert error.value.code == 2
            captured = capsys.readouterr()
            assert not captured.out
            if condition == "expanded":
                assert "Expanded bundle archive exceeds size limit" in captured.err
            if condition == "non-file":
                assert "regular file" in captured.err
    assert archive.read_bytes() == data


def test_dsh_verify_cli_takes_a_digest_not_a_path(tmp_path):
    module = load("pack_dsh_bundle")
    archive = tmp_path / "approved.tgz"
    write_archive(archive, module, SCRIPTS["pack_dsh_bundle"]["source"], None)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    command = [sys.executable, str(ROOT / "scripts/pack_dsh_bundle.py"), "--verify-archive"]
    with archive.open("rb") as stream:
        stream.seek(1)  # The child must verify the whole file, not just the unread suffix.
        result = subprocess.run([*command, digest], stdin=stream, capture_output=True, timeout=20)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {"sha256": digest}
    rejected = subprocess.run([*command, str(archive), digest], stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=20)
    assert rejected.returncode == 2
    assert not rejected.stdout


def reviewed_members(module, source):
    """The (name, bytes) pairs an approved Bundle archive must contain."""
    return [(name, module.payload_path(source, name).read_bytes()) for name in sorted(module.FILES)]


def tar_member(name, data=b"", kind=tarfile.REGTYPE, linkname=""):
    member = tarfile.TarInfo(name)
    member.type = kind
    member.linkname = linkname
    member.mode = 0o644
    member.size = len(data) if kind == tarfile.REGTYPE else 0
    return member, io.BytesIO(data) if kind == tarfile.REGTYPE else None


def defective_archive(condition, module, source):
    """Build one gzip tarball whose only defect is the named condition."""
    entries = [tar_member("package/" + name, data) for name, data in reviewed_members(module, source)]
    first_data = reviewed_members(module, source)[0][1]
    if condition == "duplicate-member":
        entries.append(tar_member("package/index.js", first_data))
    elif condition == "unexpected-member":
        entries.append(tar_member("package/postinstall.js", b"process.exit(0)\n"))
    elif condition in {"unsafe-parent-path", "unsafe-absolute-path"}:
        name = "package/../index.js" if condition == "unsafe-parent-path" else "/package/index.js"
        entries = [e for e in entries if e[0].name != "package/index.js"]
        entries.append(tar_member(name, (source / "index.js").read_bytes()))
    elif condition in {"symlink-member", "hardlink-member", "fifo-member", "directory-member"}:
        kind = {"symlink-member": tarfile.SYMTYPE, "hardlink-member": tarfile.LNKTYPE,
                "fifo-member": tarfile.FIFOTYPE, "directory-member": tarfile.DIRTYPE}[condition]
        entries = [e for e in entries if e[0].name != "package/README.md"]
        entries.append(tar_member("package/README.md", kind=kind, linkname="../../etc/passwd"))
    elif condition == "oversized-member":
        entries = [e for e in entries if e[0].name != "package/README.md"]
        entries.append(tar_member("package/README.md", b"\0" * (module.PAYLOAD_LIMIT + 1)))
    elif condition == "source-mismatch":
        entries = [e for e in entries if e[0].name != "package/index.js"]
        entries.append(tar_member("package/index.js", (source / "index.js").read_bytes() + b"\n//x\n"))
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz", format=tarfile.GNU_FORMAT) as package:
        for member, payload in entries:
            package.addfile(member, payload)
    data = buffer.getvalue()
    if condition == "truncated-gzip":
        data = data[: len(data) // 2]
    if condition == "truncated-tar":
        # A complete gzip stream around a tar cut inside the last member's data,
        # so every header is still present.
        raw = gzip.decompress(data)
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as package:
            last = package.getmembers()[-1]
        data = gzip.compress(raw[: last.offset_data + last.size // 2])
    return data


@pytest.mark.parametrize("condition", [
    "duplicate-member", "unexpected-member", "unsafe-parent-path", "unsafe-absolute-path",
    "symlink-member", "hardlink-member", "fifo-member", "directory-member",
    "oversized-member", "source-mismatch", "truncated-gzip", "truncated-tar",
])
def test_verify_dsh_archive_rejects_defective_members_even_with_an_approved_digest(
    tmp_path, monkeypatch, capsys, condition,
):
    """The approved SHA-256 alone is not enough: every member must match source."""
    module = load("pack_dsh_bundle")
    source = SCRIPTS["pack_dsh_bundle"]["source"]
    archive = tmp_path / "artifact.tgz"
    archive.write_bytes(defective_archive(condition, module, source))
    approved = hashlib.sha256(archive.read_bytes()).hexdigest()
    monkeypatch.setattr(sys, "argv", ["pack_dsh_bundle.py", "--verify-archive", approved])
    with archive.open("rb") as stream:
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(stream))
        with pytest.raises(SystemExit) as error:
            module.main()
    assert error.value.code == 2
    captured = capsys.readouterr()
    assert not captured.out
    expected = {
        "duplicate-member": "Unexpected bundle package contents",
        "unexpected-member": "Unexpected bundle package contents",
        "unsafe-parent-path": "Unexpected bundle package contents",
        "unsafe-absolute-path": "Unexpected bundle package contents",
        "source-mismatch": "Bundle package differs from source",
        "truncated-gzip": "end-of-stream marker",
        "truncated-tar": "unexpected end of data",
    }.get(condition, "Bundle payload must contain bounded regular files")
    assert expected in captured.err
    # Nothing was extracted next to the archive or into the source tree.
    assert sorted(p.name for p in tmp_path.iterdir()) == ["artifact.tgz"]


def test_verify_dsh_archive_accepts_only_the_complete_reviewed_payload(tmp_path, monkeypatch, capsys):
    """Positive control for the defect matrix above: same builder, no defect."""
    module = load("pack_dsh_bundle")
    archive = tmp_path / "artifact.tgz"
    archive.write_bytes(defective_archive("none", module, SCRIPTS["pack_dsh_bundle"]["source"]))
    approved = hashlib.sha256(archive.read_bytes()).hexdigest()
    monkeypatch.setattr(sys, "argv", ["pack_dsh_bundle.py", "--verify-archive", approved])
    with archive.open("rb") as stream:
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(stream))
        module.main()
    assert json.loads(capsys.readouterr().out) == {"sha256": approved}


def test_dsh_payload_source_symlink_is_rejected(tmp_path):
    module = load("pack_dsh_bundle")
    real = SCRIPTS["pack_dsh_bundle"]["source"]
    source = tmp_path / "bundle"
    source.mkdir()
    for name in module.FILES - {"native/index.js"}:
        (source / name).write_bytes((real / name).read_bytes())
    (source / "README.md").unlink()
    (source / "README.md").symlink_to(real / "README.md")
    with pytest.raises(ValueError, match="symlink"):
        module.bounded_bytes(source, "README.md")


def test_dsh_packer_stages_all_reviewed_files_and_disables_lifecycle_scripts(tmp_path, monkeypatch, capsys):
    """npm packs a staged copy containing the sibling Native module, never the source directory."""
    module = load("pack_dsh_bundle")
    source = SCRIPTS["pack_dsh_bundle"]["source"]
    meta = json.loads((source / "package.json").read_text(encoding="utf-8"))
    filename = meta["name"].removeprefix("@").replace("/", "-") + "-" + meta["version"] + ".tgz"
    staged = {}

    def fake_pack(command, cwd, env, text, timeout):
        assert "--ignore-scripts" in command
        assert Path(cwd).resolve() != source.resolve()
        stage = Path(cwd)
        staged.update({
            str(p.relative_to(stage)).replace(os.sep, "/"): p.read_bytes()
            for p in stage.rglob("*") if p.is_file()
        })
        write_archive(Path(env["npm_config_pack_destination"]) / filename, module, source, None)
        return json.dumps([{"filename": filename, "integrity": "sha512-abc"}])

    monkeypatch.setattr(module.subprocess, "check_output", fake_pack)
    monkeypatch.setattr(sys, "argv", ["pack_dsh_bundle.py", "--output-dir", str(tmp_path / "out")])
    module.main()
    assert set(staged) == module.FILES
    assert staged["native/index.js"] == (source.parent / "native/index.js").read_bytes()
    assert json.loads(capsys.readouterr().out)["archive"].endswith(filename)


def test_dsh_real_npm_staged_pack_contains_native_module(tmp_path, monkeypatch, capsys):
    """Run the canonical packer with the real npm CLI and verify the exact output bytes."""
    if not shutil.which("npm"):
        pytest.skip("npm is needed for the real staged pack")
    module = load("pack_dsh_bundle")
    monkeypatch.setattr(sys, "argv", ["pack_dsh_bundle.py", "--output-dir", str(tmp_path / "out")])
    module.main()
    report = json.loads(capsys.readouterr().out)
    archive = Path(report["archive"])
    with tarfile.open(archive, "r:gz") as package:
        names = sorted(m.name for m in package.getmembers())
    assert names == sorted("package/" + name for name in module.FILES)
    assert report["sha256"] == hashlib.sha256(archive.read_bytes()).hexdigest()
    with archive.open("rb") as stream:
        assert module.inspect_stream(stream, SCRIPTS["pack_dsh_bundle"]["source"],
                                     expected_sha256=report["sha256"]) == report["sha256"]


def test_dsh_internal_archive_path_must_be_a_regular_file(tmp_path):
    verifier = load("pack_dsh_bundle")
    source = SCRIPTS["pack_dsh_bundle"]["source"]
    with pytest.raises(ValueError, match="regular file"):
        verifier.inspect(tmp_path, source)
