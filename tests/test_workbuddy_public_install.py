"""Preview candidates must not race the protected first PyPI publication."""

import importlib.util
import json
import sys
import tomllib
import urllib.error
import urllib.parse
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def mirror_root(tmp_path):
    """Exercise legacy mirror validation independently of production metadata."""
    (tmp_path / "launcher-source.json").write_text((ROOT / "launcher-source.json").read_text())
    folder = tmp_path / "integrations/workbuddy"
    folder.mkdir(parents=True)
    mcp = json.loads((ROOT / "integrations/workbuddy/mcp.json").read_text())
    mcp["mcpServers"]["qdrant-memory"]["npmRegistries"].append("https://registry.npmmirror.com")
    (folder / "mcp.json").write_text(json.dumps(mcp))
    return tmp_path


def module():
    spec = importlib.util.spec_from_file_location("workbuddy_public", ROOT / "integrations/workbuddy/public_install.py")
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


@pytest.fixture
def dsh_receipt_fixture(mirror_root):
    import json

    index = mirror_root / "integrations/dsh/bundle/index.js"
    index.parent.mkdir(parents=True)
    index.write_text("'@cnkang/qdrant-memory-launcher@0.1.0-rc.16'\n")
    receipts = mirror_root / "launcher-releases"
    receipts.mkdir()
    receipt = receipts / "0.1.0-rc.16.json"
    expected = {
        "name": "@cnkang/qdrant-memory-launcher",
        "version": "0.1.0-rc.16",
        "runtime_version": "0.8.0",
        "integrity": "test fixture only",
    }
    receipt.write_text(json.dumps(expected))
    return mirror_root, index, receipt, expected


def test_dsh_receipt_follows_bundle_without_repinning_workbuddy(dsh_receipt_fixture, monkeypatch):
    root, _, receipt, expected = dsh_receipt_fixture
    check = module()
    monkeypatch.setattr(check, "verify_launcher", lambda _, pin, **kw: pin)
    legacy = check.launcher(root)
    assert legacy["version"] == "0.1.0-rc.15"
    assert check.dsh_launcher_pin(root) == expected

    mcp_path = root / "integrations/workbuddy/mcp.json"
    mcp = json.loads(mcp_path.read_text())
    workbuddy = check.read_launcher_pin(ROOT, mcp)
    receipt.with_name(f"{workbuddy['version']}.json").write_text(json.dumps(workbuddy))
    assert check.workbuddy_launcher(root) == workbuddy
    mcp["mcpServers"]["qdrant-memory"]["args"][1] = f"{legacy['name']}@{legacy['version']}"
    mcp_path.write_text(json.dumps(mcp))
    receipt.with_name("0.1.0-rc.15.json").write_text(json.dumps(legacy))
    assert check.workbuddy_launcher(root) == legacy
    assert check.dsh_launcher_pin(root) == expected


@pytest.mark.parametrize("problem", ["duplicate", "floating", "missing", "identity"])
def test_dsh_receipt_fails_closed(dsh_receipt_fixture, problem):
    import json

    root, index, receipt, expected = dsh_receipt_fixture
    if problem == "duplicate":
        index.write_text(index.read_text() * 2)
    elif problem == "floating":
        index.write_text("'@cnkang/qdrant-memory-launcher@next'\n")
    elif problem == "missing":
        receipt.unlink()
    else:
        receipt.write_text(json.dumps(dict(expected, version="0.1.0-rc.15")))
    read_dsh_launcher_pin = module().dsh_launcher_pin
    with pytest.raises(ValueError, match="DSH Bundle"):
        read_dsh_launcher_pin(root)


@pytest.mark.parametrize(
    "flags",
    [
        ["--dsh-bundle-launcher"],
        ["--require-launcher", "--dsh-bundle-launcher", "--workbuddy-connector"],
    ],
)
def test_conflicting_or_unchecked_dsh_receipt_flags_fail_before_network(monkeypatch, flags):
    check = module()
    monkeypatch.setattr(sys, "argv", ["public_install.py", *flags])
    monkeypatch.setattr(check, "available", lambda *_: pytest.fail("started a registry check"))
    with pytest.raises(SystemExit) as error:
        check.main()
    assert error.value.code == 2


def test_unpublished_candidate_reports_unverified(monkeypatch):
    check = module()
    monkeypatch.setattr(check, "release", lambda *a: None)
    assert check.available(ROOT) is False


def test_matching_public_version_runs_public_gate(monkeypatch):
    check = module()
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    monkeypatch.setattr(check, "release", lambda *a: {"info": {"name": project["name"], "version": project["version"], "requires_dist": project["dependencies"], "description": "<!-- mcp-name: io.github.cnkang/qdrant-memory -->"}})
    assert check.available(ROOT) is True


def test_declared_dev_extras_do_not_conflict(monkeypatch):
    check = module()
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    published = list(project["dependencies"]) + [
        "pytest<10,>=8; extra == \"dev\"",
        "requests<3,>=2; extra == \"dev\"",
    ]
    monkeypatch.setattr(check, "release", lambda *a: {"info": {"name": project["name"], "version": project["version"], "requires_dist": published, "description": "<!-- mcp-name: io.github.cnkang/qdrant-memory -->"}})
    assert check.available(ROOT) is True


def test_undeclared_extra_gated_requirement_fails_closed(monkeypatch):
    check = module()
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    published = list(project["dependencies"]) + ['undici==9.9.9; extra == "dev"']
    monkeypatch.setattr(check, "release", lambda *a: {"info": {"name": project["name"], "version": project["version"], "requires_dist": published, "description": "<!-- mcp-name: io.github.cnkang/qdrant-memory -->"}})
    with pytest.raises(ValueError, match="public"):
        check.available(ROOT)


def test_extra_gated_requirement_must_match_its_own_extra(monkeypatch, tmp_path):
    check = module()
    (tmp_path / "pyproject.toml").write_text(
        """
[project]
name = "qdrant-memory-mcp"
version = "0.2.5"
dependencies = ["runtime==1.0"]

[project.optional-dependencies]
dev = ["pytest>=8"]
docs = ["sphinx>=7"]
""".strip()
        + "\n",
        encoding="utf-8",
    )
    info = {
        "name": "qdrant-memory-mcp",
        "version": "0.2.5",
        "description": "<!-- mcp-name: io.github.cnkang/qdrant-memory -->",
    }

    def publish(*requires):
        monkeypatch.setattr(
            check,
            "release",
            lambda *a: {"info": {**info, "requires_dist": list(requires)}},
        )

    publish("runtime==1.0", 'sphinx>=7; extra == "docs"')
    assert check.available(tmp_path) is True
    publish("runtime==1.0", 'sphinx>=7; extra == "dev"')
    with pytest.raises(ValueError, match="public"):
        check.available(tmp_path)
    # A partial list stays valid when every gated entry belongs to its own extra.
    publish("runtime==1.0", 'pytest>=8; extra == "dev"')
    assert check.available(tmp_path) is True


def test_undeclared_unconditional_requirement_fails_closed(monkeypatch):
    check = module()
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    published = list(project["dependencies"]) + ["undici==9.9.9", "evil-extra==1.0"]
    monkeypatch.setattr(check, "release", lambda *a: {"info": {"name": project["name"], "version": project["version"], "requires_dist": published, "description": "<!-- mcp-name: io.github.cnkang/qdrant-memory -->"}})
    with pytest.raises(ValueError, match="public"):
        check.available(ROOT)


def test_markers_outside_a_declared_extra_fail_closed(monkeypatch):
    check = module()
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    entries = [
        'pytest<10,>=8; extra == "prod"',
        'pytest<10,>=8; extra == "dev" or python_version < "3.11"',
        'pytest<10,>=8; extra != "dev"',
    ]
    for entry in entries:
        published = list(project["dependencies"]) + [entry]
        monkeypatch.setattr(check, "release", lambda *a, published=published: {"info": {"name": project["name"], "version": project["version"], "requires_dist": published, "description": "<!-- mcp-name: io.github.cnkang/qdrant-memory -->"}})
        with pytest.raises(ValueError, match="public"):
            check.available(ROOT)
    # A conjunct inside the declared extra stays gated.
    gated = list(project["dependencies"]) + [
        'pytest<10,>=8; extra == "dev" and python_version < "3.12"'
    ]
    monkeypatch.setattr(check, "release", lambda *a: {"info": {"name": project["name"], "version": project["version"], "requires_dist": gated, "description": "<!-- mcp-name: io.github.cnkang/qdrant-memory -->"}})
    assert check.available(ROOT) is True


def test_conflicting_public_runtime_fails_closed(monkeypatch):
    check = module()
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    monkeypatch.setattr(check, "release", lambda *a: {"info": {"name": project["name"], "version": project["version"], "requires_dist": ["hermes-plugin-qdrant-memory[mcp]==9.9.9"], "description": "<!-- mcp-name: io.github.cnkang/qdrant-memory -->"}})
    with pytest.raises(ValueError, match="public"):
        check.available(ROOT)


def test_tag_build_leaves_public_acceptance_to_protected_publisher():
    workflow = (ROOT / ".github/workflows/workbuddy-release.yml").read_text(encoding="utf-8")
    assert "WORKBUDDY_TEST_UVX" not in workflow
    publisher = (ROOT / ".github/workflows/publish.yml").read_text(encoding="utf-8")
    assert "DIST_TEST_UVX=1" in publisher
    assert "environment: pypi" in publisher
    assert "environment: mcp-registry" in publisher


def test_launcher_pin_reports_unverified_when_unpublished(monkeypatch):
    import urllib.error
    check = module()
    def missing(*args, **kwargs):
        raise urllib.error.HTTPError("https://registry.npmjs.org/x", 404, "Not Found", None, None)
    monkeypatch.setattr(check.urllib.request, "urlopen", missing)
    assert check.launcher(ROOT) is False


def test_launcher_pin_requires_matching_published_integrity(monkeypatch):
    import json as jsonlib
    check = module()
    pin = jsonlib.loads((ROOT / "launcher-source.json").read_text(encoding="utf-8"))
    payload = {"name": pin["name"], "version": pin["version"], "dist": {"integrity": pin["integrity"]}}

    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return jsonlib.dumps(payload).encode()

    monkeypatch.setattr(check.urllib.request, "urlopen", lambda *args, **kwargs: Response())
    assert check.launcher(ROOT) is True
    payload["dist"]["integrity"] = "sha512-" + "B" * 86 + "=="
    with pytest.raises(ValueError, match="integrity"):
        check.launcher(ROOT)
    payload["dist"]["integrity"] = pin["integrity"]
    payload["version"] = "9.9.9"
    with pytest.raises(ValueError, match="identity"):
        check.launcher(ROOT)


def test_launcher_mirror_conflict_fails_closed(monkeypatch, mirror_root):
    import json as jsonlib
    check = module()
    pin = jsonlib.loads((ROOT / "launcher-source.json").read_text(encoding="utf-8"))

    class Response:
        def __init__(self, payload):
            self.payload = payload
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return jsonlib.dumps(self.payload).encode()

    good = {"name": pin["name"], "version": pin["version"], "dist": {"integrity": pin["integrity"]}}
    bad = {"name": pin["name"], "version": pin["version"], "dist": {"integrity": "sha512-" + "C" * 86 + "=="}}

    monkeypatch.setattr(check.urllib.request, "urlopen", lambda *a, **k: Response(good))
    assert check.launcher(mirror_root) is True

    def conflicting(url, *a, **k):
        return Response(bad if urllib.parse.urlparse(url).hostname == "registry.npmmirror.com" else good)

    monkeypatch.setattr(check.urllib.request, "urlopen", conflicting)
    with pytest.raises(ValueError, match="npmmirror"):
        check.launcher(mirror_root)


def test_launcher_mirror_absence_is_informational(monkeypatch, capsys, mirror_root):
    import json as jsonlib
    check = module()
    pin = jsonlib.loads((ROOT / "launcher-source.json").read_text(encoding="utf-8"))
    payload = {"name": pin["name"], "version": pin["version"], "dist": {"integrity": pin["integrity"]}}

    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return jsonlib.dumps(payload).encode()

    def selective(url, *args, **kwargs):
        if urllib.parse.urlparse(url).hostname == "registry.npmmirror.com":
            raise urllib.error.HTTPError(url, 404, "Not Found", None, None)
        return Response()

    monkeypatch.setattr(check.urllib.request, "urlopen", selective)
    assert check.launcher(mirror_root) is True
    assert "does not serve the pinned version" in capsys.readouterr().out


def test_launcher_first_registry_must_be_canonical(tmp_path):
    import json as jsonlib
    check = module()
    pin = (ROOT / "launcher-source.json").read_text(encoding="utf-8")
    mcp = jsonlib.loads((ROOT / "integrations/workbuddy/mcp.json").read_text(encoding="utf-8"))
    servers = mcp["mcpServers"]["qdrant-memory"]
    servers["npmRegistries"] = ["https://registry.npmmirror.com", "https://registry.npmjs.org"]
    (tmp_path / "launcher-source.json").write_text(pin)
    (tmp_path / "integrations/workbuddy").mkdir(parents=True)
    (tmp_path / "integrations/workbuddy/mcp.json").write_text(jsonlib.dumps(mcp))
    with pytest.raises(ValueError, match="canonical registry"):
        check.launcher(tmp_path)


def test_launcher_mirror_version_without_canonical_fails_closed(monkeypatch, mirror_root):
    import json as jsonlib
    check = module()
    pin = jsonlib.loads((ROOT / "launcher-source.json").read_text(encoding="utf-8"))
    payload = {"name": pin["name"], "version": pin["version"], "dist": {"integrity": pin["integrity"]}}

    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return jsonlib.dumps(payload).encode()

    def selective(url, *args, **kwargs):
        if urllib.parse.urlparse(url).hostname == "registry.npmjs.org":
            raise urllib.error.HTTPError(url, 404, "Not Found", None, None)
        return Response()

    monkeypatch.setattr(check.urllib.request, "urlopen", selective)
    with pytest.raises(ValueError, match="does not publish"):
        check.launcher(mirror_root)


def test_launcher_unreachable_mirror_is_informational(monkeypatch, capsys, mirror_root):
    import json as jsonlib
    check = module()
    pin = jsonlib.loads((ROOT / "launcher-source.json").read_text(encoding="utf-8"))
    payload = {"name": pin["name"], "version": pin["version"], "dist": {"integrity": pin["integrity"]}}

    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return jsonlib.dumps(payload).encode()

    def selective(url, *args, **kwargs):
        if urllib.parse.urlparse(url).hostname == "registry.npmmirror.com":
            raise urllib.error.HTTPError(url, 503, "Service Unavailable", None, None)
        return Response()

    monkeypatch.setattr(check.urllib.request, "urlopen", selective)
    assert check.launcher(mirror_root) is True
    assert "unreachable" in capsys.readouterr().out


def test_release_workflow_requires_the_public_launcher_pin():
    workflow = (ROOT / ".github/workflows/workbuddy-release.yml").read_text(encoding="utf-8")
    assert "public_install.py --require-launcher" in workflow
    preview = (ROOT / ".github/workflows/workbuddy-preview.yml").read_text(encoding="utf-8")
    assert "public-launcher-acceptance.mjs" in preview


def test_public_launcher_acceptance_fails_closed_when_pin_is_unpublished():
    workflow = (ROOT / ".github/workflows/cross-harness.yml").read_text(encoding="utf-8")
    assert "Fail when the pinned launcher is unpublished (NOT VERIFIED)" in workflow
    assert "steps.pin.outputs.launcher != 'true'" in workflow
    assert 'echo "Public npm acceptance: NOT VERIFIED' in workflow
    assert "exit 1" in workflow


def test_legacy_dsh_route_and_workbuddy_check_different_public_pins(monkeypatch):
    """A public WorkBuddy tarball must not certify a different DSH dependency."""
    check = module()
    old = json.loads((ROOT / "launcher-source.json").read_text(encoding="utf-8"))
    mcp = json.loads((ROOT / "integrations/workbuddy/mcp.json").read_text(encoding="utf-8"))
    version = mcp["mcpServers"]["qdrant-memory"]["args"][1].rsplit("@", 1)[1]
    workbuddy = json.loads((ROOT / "launcher-releases" / f"{version}.json").read_text(encoding="utf-8"))
    requested = []

    def published_entry(_, pin):
        requested.append(pin)
        return {"name": pin["name"], "version": pin["version"], "dist": {"integrity": pin["integrity"]}}

    monkeypatch.setattr(check, "registry_entry", published_entry)
    assert check.launcher(ROOT)
    assert check.workbuddy_launcher(ROOT)
    assert requested == [old, workbuddy]

    monkeypatch.setattr(check, "registry_entry", lambda *_: published_entry(None, workbuddy))
    with pytest.raises(ValueError, match="Conflicting public launcher identity"):
        check.launcher(ROOT)


def test_workflows_select_workbuddy_pin_explicitly():
    workflow = (ROOT / ".github/workflows/workbuddy-release.yml").read_text(encoding="utf-8")
    cross = (ROOT / ".github/workflows/cross-harness.yml").read_text(encoding="utf-8")
    command = "public_install.py --require-launcher --workbuddy-connector"
    assert command in workflow
    assert cross.count(command) == 2
    assert cross.count("public_install.py\n") == 2
