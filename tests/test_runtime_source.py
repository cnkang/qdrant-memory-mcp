"""Keep all acceptance on the exact released Runtime and approved hashes."""

import json
import re

import pytest

import pathlib

from test_release_guards import load_script


def test_cross_harness_checkouts_match_selected_runtime_source():
    """The host gates must install the same Runtime release as the distribution."""
    root = pathlib.Path(__file__).resolve().parents[1]
    source = json.loads((root / "runtime-source.json").read_text())
    workflow = (root / ".github/workflows/cross-harness.yml").read_text()
    # The workflow uses literal adjacent repository/ref fields. Check every
    # Runtime checkout without adding a YAML dependency to package acceptance.
    repository = r"(?m)^\s+repository: cnkang/hermes-plugin-qdrant-memory\s*\n"
    checkouts = re.findall(repository + r"\s+ref: ([^\s#]+)", workflow)
    assert len(checkouts) == len(re.findall(repository, workflow)) > 0
    assert all(revision == source["commit"] for revision in checkouts)


def test_sonar_coverage_runtime_pin_matches_distribution_source():
    """Coverage dependencies must use the Runtime release pinned by the distribution."""
    root = pathlib.Path(__file__).resolve().parents[1]
    source = json.loads((root / "runtime-source.json").read_text())
    requirements = (root / ".github/requirements-sonar-ci.in").read_text()
    lock = (root / ".github/requirements-sonar-ci.txt").read_text()
    source_pins = re.findall(
        r"(?m)^hermes-plugin-qdrant-memory\[mcp\]==([^\s#]+)\s*$",
        requirements,
    )
    locked_pins = re.findall(
        r"(?m)^hermes-plugin-qdrant-memory==([^\s\\]+)\s+\\$",
        lock,
    )
    assert source_pins == [source["version"]]
    assert locked_pins == [source["version"]]


def test_public_runtime_uses_exact_hash_and_does_not_build(monkeypatch, tmp_path):
    """Require verified wheel bytes, staged privately before replacement."""
    module = load_script("prepare_runtime")
    root = pathlib.Path(__file__).resolve().parents[1]
    source = json.loads((root / "runtime-source.json").read_text())
    (tmp_path / "runtime-source.json").write_text(json.dumps(source))
    artifacts = tmp_path / ".runtime-dist"
    artifacts.mkdir()
    output = artifacts / f"hermes_plugin_qdrant_memory-{source['version']}-py3-none-any.whl"
    output.write_bytes(b"previous")
    calls = []

    def download(argv, *, check):
        assert check and output.read_bytes() == b"previous"
        staging = pathlib.Path(argv[argv.index("--dest") + 1])
        calls.append(argv[1:-1])
        assert staging.parent == artifacts
        requirements = pathlib.Path(argv[-1]).read_text()
        assert requirements == (
            f"hermes-plugin-qdrant-memory=={source['version']} "
            f"--hash=sha256:{source['wheel_sha256']}\n"
        )
        (staging / output.name).write_bytes(b"verified")

    monkeypatch.setattr(module.subprocess, "run", download)
    module.main(tmp_path)
    assert len(calls) == 1
    assert calls[0][:-2] == [
        "-I", "-m", "pip", "--isolated", "download", "--index-url",
        "https://pypi.org/simple", "--no-cache-dir", "--no-deps",
        "--only-binary=:all:", "--require-hashes", "--dest",
    ]
    assert list(artifacts.iterdir()) == [output] and output.read_bytes() == b"verified"


def test_redirected_runtime_staging_is_rejected(monkeypatch, tmp_path):
    """Do not access files through a staging directory resolving outside this checkout."""
    module = load_script("prepare_runtime")
    root = pathlib.Path(__file__).resolve().parents[1]
    (tmp_path / "runtime-source.json").write_bytes(
        (root / "runtime-source.json").read_bytes()
    )
    staging = tmp_path / ".runtime-dist"
    outside = tmp_path / "other-directory"
    outside.mkdir()
    untouched = outside / "hermes_plugin_qdrant_memory-0.8.0-py3-none-any.whl"
    untouched.write_bytes(b"unrelated")
    resolve = pathlib.Path.resolve

    def redirected(path, *args, **kwargs):
        return outside if path == staging else resolve(path, *args, **kwargs)

    monkeypatch.setattr(pathlib.Path, "resolve", redirected)
    with pytest.raises(ValueError, match="real staging directory"):
        module.main(tmp_path)
    assert not staging.exists() and untouched.read_bytes() == b"unrelated"


def test_runtime_staging_preserves_unexpected_files(tmp_path):
    """Refuse to clear mixed output, including wheels from another version."""
    module = load_script("prepare_runtime")
    root = pathlib.Path(__file__).resolve().parents[1]
    (tmp_path / "runtime-source.json").write_bytes(
        (root / "runtime-source.json").read_bytes()
    )
    artifacts = tmp_path / ".runtime-dist"
    artifacts.mkdir()
    prior = artifacts / "hermes_plugin_qdrant_memory-0.1.0-py3-none-any.whl"
    prior.write_bytes(b"other")
    with pytest.raises(ValueError, match="Unexpected entries"):
        module.main(tmp_path)
    assert prior.read_bytes() == b"other"


def test_failed_download_does_not_fall_back(monkeypatch, tmp_path):
    """A download or hash verification failure stops acceptance."""
    module = load_script("prepare_runtime")
    root = pathlib.Path(__file__).resolve().parents[1]
    (tmp_path / "runtime-source.json").write_bytes(
        (root / "runtime-source.json").read_bytes()
    )
    calls = []

    def fail(argv, **kwargs):
        calls.append(argv)
        raise module.subprocess.CalledProcessError(1, argv)

    monkeypatch.setattr(module.subprocess, "run", fail)
    with pytest.raises(module.subprocess.CalledProcessError):
        module.main(tmp_path)
    assert len(calls) == 1 and "download" in calls[0]
    assert not list((tmp_path / ".runtime-dist").glob("*.whl"))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("version", "main"),
        ("version", "0.8.0\n--extra-index-url https://example.invalid"),
        ("wheel_sha256", "0" * 63),
        ("wheel_sha256", "g" * 64),
    ],
)
def test_invalid_runtime_pins_fail_before_download(monkeypatch, tmp_path, field, value):
    """Only an exact released version and lowercase SHA-256 go to pip."""
    module = load_script("prepare_runtime")
    source = {"version": "0.8.0", "wheel_sha256": "0" * 64, field: value}
    (tmp_path / "runtime-source.json").write_text(json.dumps(source))

    def unexpected(*args, **kwargs):
        pytest.fail("Invalid pins must not invoke the downloader")

    monkeypatch.setattr(module.subprocess, "run", unexpected)
    with pytest.raises(ValueError, match="Invalid public Runtime"):
        module.main(tmp_path)


def test_runtime_lock_matches_published_wheel_and_sdist():
    """Keep the selected bytes identical in local and release CI dependency locks."""
    import tomllib

    root = pathlib.Path(__file__).resolve().parents[1]
    source = json.loads((root / "runtime-source.json").read_text(encoding="utf-8"))
    lock = tomllib.loads((root / "uv.lock").read_text(encoding="utf-8"))
    runtime, = (
        entry for entry in lock["package"] if entry["name"] == "hermes-plugin-qdrant-memory"
    )
    assert runtime["version"] == source["version"]
    assert runtime["source"] == {"registry": "https://pypi.org/simple"}
    assert runtime["sdist"]["hash"] == f"sha256:{source['sdist_sha256']}"
    assert [wheel["hash"] for wheel in runtime["wheels"]] == [
        f"sha256:{source['wheel_sha256']}",
    ]
