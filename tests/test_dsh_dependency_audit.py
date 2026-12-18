"""Test ownership using independent, exact npm dependency inventories."""

import sys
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
    with pytest.raises(ValueError):
        audit["audit_details"](data, audit["inventory"](graph, BUNDLE), status)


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
    build = read("dsh-bundle-release.yml")["jobs"]["build"]
    commands = [step.get("run", "") for step in build["steps"]]
    assert any("check_release_gate.py" in item for item in commands)
    assert any("check_dsh_dependency_audit.py bundle dist/dsh-bundle/*.tgz" in item for item in commands)
    assert "continue-on-error" not in build
    gate = run_path(str(ROOT / "scripts/check_release_gate.py"))["REQUIRED_WORKFLOWS"]
    assert "DSH native adapter" in gate and "DSH cross-client acceptance" in gate
    assert optional["name"] not in gate

