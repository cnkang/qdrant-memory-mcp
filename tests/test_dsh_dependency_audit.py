"""Test ownership using independent, exact npm dependency inventories."""

import json
import subprocess
import sys
from copy import deepcopy
from types import SimpleNamespace
from pathlib import Path
from runpy import run_path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
# The script uses the production packer from the same directory.
sys.path.insert(0, str(ROOT / "scripts"))
try:
    audit = run_path(str(ROOT / "scripts/check_dsh_dependency_audit.py"))
finally:
    sys.path.pop(0)

BUNDLE = "@cnkang/qdrant-memory-dsh-bundle"
HOST = "@deepseek-ai/dsh"
CLIENT = "@modelcontextprotocol/client"


def lock(root, packages, *, dev=False):
    dependencies = "devDependencies" if dev else "dependencies"
    return {
        "lockfileVersion": 3,
        "packages": {
            "": {dependencies: {root: "file:bundle.tgz" if root == BUNDLE else "1.0.0"}},
            f"node_modules/{root}": {"version": "1.0.0"},
            **{node: {"version": version} for node, version in packages.items()},
        },
    }


def report(package=None, *, node=None, source=42, severity="high"):
    counts = dict.fromkeys(("info", "low", "moderate", "high", "critical", "total"), 0)
    vulnerabilities = {}
    if package:
        counts[severity] = counts["total"] = 1
        vulnerabilities[package] = {
            "severity": severity,
            "nodes": [node or f"node_modules/{package}"],
            "via": [{"source": source, "url": f"https://example.invalid/{source}", "range": "<2.3.0"}],
        }
    return {"auditReportVersion": 2, "metadata": {"vulnerabilities": counts}, "vulnerabilities": vulnerabilities}


def assess(probe_version, bundle_version, *, probe_finding=True, bundle_finding=False):
    node = f"node_modules/{CLIENT}"
    probe_lock = audit["inventory"](lock(HOST, {node: probe_version}, dev=True), HOST)
    installed = audit["inventory"](lock(BUNDLE, {node: bundle_version}), BUNDLE)
    host = audit["audit_details"](report(CLIENT if probe_finding else None), probe_lock, int(probe_finding))
    bundle = audit["audit_details"](report(CLIENT if bundle_finding else None), installed, int(bundle_finding))
    return audit["classify"](host, bundle, set(installed.values()))


@pytest.mark.parametrize(
    "probe_version,bundle_version,probe_finding,bundle_finding,expected",
    [
        ("2.2.0", "2.3.0", True, False, "probe_only"),
        ("2.3.0", "2.2.0", False, True, "bundle_only"),
        ("2.2.0", "2.2.0", True, True, "shared"),
        ("2.2.0", "2.1.0", True, True, "shared"),
        ("2.2.0", "2.2.0", True, False, "unattributed"),
    ],
)
def test_ownership_tracks_affected_versions_and_separate_paths(
    probe_version, bundle_version, probe_finding, bundle_finding, expected
):
    result = assess(
        probe_version, bundle_version, probe_finding=probe_finding, bundle_finding=bundle_finding
    )
    assert {category for category, findings in result.items() if findings} == {expected}


def test_finding_provenance_follows_nested_affected_nodes_and_parent_advisories():
    node = f"node_modules/{HOST}/node_modules/{CLIENT}"
    resolved = audit["inventory"](lock(HOST, {node: "2.2.0"}, dev=True), HOST)
    data = report(CLIENT, node=node, severity="moderate")
    data["metadata"]["vulnerabilities"].update(high=1, total=2)
    data["vulnerabilities"][HOST] = {
        "severity": "high", "nodes": [f"node_modules/{HOST}"], "via": [CLIENT]
    }
    result = audit["audit_details"](data, resolved, 1)
    assert result["counts"]["high"] == 1
    assert result["advisories"][0]["blocking"]
    assert result["advisories"][0]["affected"] == {node: "2.2.0"}


@pytest.mark.parametrize("error", ["registry", "missing-node", "counts", "exit", "cyclic", "missing-root"])
def test_incomplete_or_unavailable_audit_cannot_classify(error):
    node = f"node_modules/{CLIENT}"
    graph = lock(BUNDLE, {node: "2.2.0"})
    data, status = report(CLIENT), 1
    if error == "registry":
        data["error"] = {"code": "ETIMEDOUT"}
    elif error == "missing-node":
        del graph["packages"][node]
    elif error == "counts":
        data["metadata"]["vulnerabilities"]["total"] += 1
    elif error == "exit":
        status = 2
    elif error == "cyclic":
        data["vulnerabilities"][CLIENT]["via"].append(CLIENT)
    else:
        del graph["packages"][""]
    if error == "missing-root":
        with pytest.raises(ValueError):
            audit["inventory"](graph, BUNDLE)
    else:
        installed = audit["inventory"](graph, BUNDLE)
        with pytest.raises(ValueError):
            audit["audit_details"](data, installed, status)


def test_workflows_keep_observation_off_the_existing_release_gate():
    workflows = ROOT / ".github/workflows"
    def read(name):
        return yaml.safe_load((workflows / name).read_text(encoding="utf-8"))

    optional = read("dsh-next.yml")
    job = optional["jobs"]["bundle-dependencies"]
    assert optional["permissions"] == {"contents": "read"}
    assert "continue-on-error" not in job
    assert optional["jobs"]["next"]["needs"] == "bundle-dependencies"
    run = [step.get("run", "") for step in optional["jobs"]["next"]["steps"]]
    assert any("check_dsh_dependency_audit.py attribute" in item for item in run)
    assert any("validate_dsh_next_audit.py" in item for item in run)
    assert any("probe-only-high:3" in item for item in run)
    probe = optional["jobs"]["next-smoke"]
    assert probe["needs"] == ["bundle-dependencies", "next"]
    assert "needs.bundle-dependencies.result == 'success'" in probe["if"]
    assert "needs.next.outputs.run_smoke == 'true'" in probe["if"]
    assert "environment" not in probe
    assert "secrets." not in str(probe)
    smoke = [step.get("run", "") for step in probe["steps"]]
    assert any("env -i" in item and "dsh_acceptance.py" in item for item in smoke)
    assert any("sha256sum --check" in item and "npm ci --ignore-scripts" in item for item in smoke)
    build = read("dsh-bundle-release.yml")["jobs"]["build"]
    commands = [step.get("run", "") for step in build["steps"]]
    assert any("check_release_gate.py" in item for item in commands)
    assert any("check_dsh_dependency_audit.py bundle dist/dsh-bundle/*.tgz" in item for item in commands)
    assert "continue-on-error" not in build
    gate = run_path(str(ROOT / "scripts/check_release_gate.py"))["REQUIRED_WORKFLOWS"]
    assert "DSH native adapter" in gate
    assert "DSH cross-client acceptance" in gate
    assert optional["name"] not in gate


@pytest.mark.parametrize("kind,want", [
    ("clean", "clean"),
    ("probe-high", "probe-only-high"),
    ("shared", "blocked"),
    ("bundle-high", "blocked"),
    ("opaque", "blocked"),
    ("critical", "blocked"),
])
def test_smoke_policy_is_limited_to_proven_host_high(kind, want):
    counts = {"high": 0, "critical": 0}
    host, bundle = {"counts": counts.copy()}, {"counts": counts.copy()}
    evidence = {"unattributed": [], "shared": []}
    if kind == "critical":
        host["counts"]["critical"] = 1
    elif kind == "bundle-high":
        bundle["counts"]["high"] = 1
    elif kind in ("probe-high", "shared"):
        host["counts"]["high"] = 1
    if kind == "shared":
        evidence["shared"] = [{"probe": {"blocking": True}}]
    if kind == "opaque":
        evidence["unattributed"] = [{"probe": {"blocking": True}}]
    assert audit["smoke_scope"](host, bundle, evidence) == want


@pytest.mark.parametrize("severity,exit_code", [("moderate", 0), ("high", 1)])
def test_bundle_cli_checks_the_actual_resolution_and_reports_gate(tmp_path, monkeypatch, severity, exit_code):
    archive = tmp_path / "bundle.tgz"
    archive.write_bytes(b"fixture")
    output = tmp_path / "bundle-evidence"
    path = f"node_modules/{CLIENT}"
    expected_lock = lock(BUNDLE, {path: "2.2.0"})
    expected_report = report(CLIENT, severity=severity)
    globals_ = audit["audit_bundle"].__globals__
    monkeypatch.setitem(globals_, "inspect", lambda artifact, source: audit["sha256"](artifact))
    seen = []

    def fake_npm(args, *, cwd, check, stdout=None):
        seen.append(args[1])
        assert "--omit=dev" in args
        if args[1] == "install":
            assert "--ignore-scripts" in args
            assert args[-1] == str(archive)
            audit["write_json"](cwd / "package-lock.json", expected_lock)
        elif args[1] == "audit":
            stdout.write(json.dumps(expected_report).encode())
        return SimpleNamespace(returncode=int(args[1] == "audit"))

    monkeypatch.setattr(globals_["subprocess"], "run", fake_npm)
    monkeypatch.setattr(sys, "argv", ["check_dsh_dependency_audit.py", "bundle", str(archive), str(output)])
    assert audit["main"]() == exit_code
    assert seen == ["install", "ls", "audit"]
    assert audit["load_bundle"](output)[1]["counts"][severity] == 1

    actual_audit = output / "audit.json"
    original_audit = actual_audit.read_bytes()
    actual_audit.write_bytes(original_audit + b" ")
    with pytest.raises(ValueError, match="digest mismatch"):
        audit["load_bundle"](output)
    actual_audit.write_bytes(original_audit)

    host_lock = tmp_path / "host-lock.json"
    host_audit = tmp_path / "host-audit.json"
    attribution = tmp_path / "attribution.json"
    outputs = tmp_path / "github-output"
    summary = tmp_path / "github-summary"
    audit["write_json"](host_lock, lock(HOST, {"node_modules/tar": "7.5.24"}, dev=True))
    audit["write_json"](host_audit, report("tar", source=100))
    monkeypatch.setenv("GITHUB_OUTPUT", str(outputs))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    monkeypatch.setattr(sys, "argv", [
        "check_dsh_dependency_audit.py", "attribute", str(host_lock), str(host_audit), "1",
        str(output), str(attribution),
    ])
    assert audit["main"]() == 0
    assert audit["read_json"](attribution)["probe_only"][0]["probe"]["package"] == "tar"
    expected = "probe-only-high" if severity == "moderate" else "blocked"
    assert outputs.read_text() == f"smoke_scope={expected}\n"
    assert "`probe_only`: 1" in summary.read_text()
    host_audit.unlink()
    with pytest.raises(SystemExit, match="1"):
        audit["main"]()


@pytest.mark.parametrize("case", ["wrong-lock-version", "bad-root", "link", "nonversion"])
def test_inventory_rejects_invalid_dependency_evidence(case):
    path = f"node_modules/{CLIENT}"
    fixture = lock(BUNDLE, {path: "2.2.0"})
    broken = deepcopy(fixture)
    if case == "wrong-lock-version":
        broken["lockfileVersion"] = 2
    elif case == "bad-root":
        broken["packages"][""]["dependencies"][BUNDLE] = "latest"
    elif case == "link":
        broken["packages"][path]["link"] = True
    else:
        broken["packages"][path]["version"] = "^2.2.0"
    with pytest.raises(ValueError):
        audit["inventory"](broken, BUNDLE)


@pytest.mark.skipif(sys.platform == "win32", reason="the DSH next probe uses Linux bash")
@pytest.mark.parametrize("scope,exit_status,run", [
    ("clean", "0", True),
    ("probe-only-high", "3", True),
    ("probe-only-high", "1", False),
    ("probe-only-high", "", False),
    ("clean", "3", False),
    ("blocked", "0", False),
    ("blocked", "3", False),
])
def test_workflow_decision_only_accepts_the_verified_upstream_policy_denial(tmp_path, scope, exit_status, run):
    workflow = yaml.safe_load((ROOT / ".github/workflows/dsh-next.yml").read_text(encoding="utf-8"))
    decision = next(step for step in workflow["jobs"]["next"]["steps"] if step.get("id") == "smoke-decision")
    output = tmp_path / "outputs"
    env = {"SMOKE_SCOPE": scope, "SECURITY_EXIT": exit_status, "GITHUB_OUTPUT": str(output)}
    subprocess.run(["bash", "-eu", "-c", decision["run"]], env=env, check=True)
    assert output.read_text(encoding="utf-8") == f"run={'true' if run else 'false'}\n"

