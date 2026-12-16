"""Guard the development-only Runtime candidate lane and its public metadata boundary."""

import json
import re
from pathlib import Path

import pytest
import yaml

from test_release_guards import load_script

ROOT = Path(__file__).resolve().parents[1]


def test_candidate_source_is_pinned_to_the_reviewed_canonical_commit():
    """The candidate lane must build a reviewed commit and not alter the public pin."""
    candidate = json.loads(
        (ROOT / "runtime-candidate.json").read_text(encoding="utf-8")
    )
    public = json.loads((ROOT / "runtime-source.json").read_text(encoding="utf-8"))
    assert candidate["repository"] == (
        "https://github.com/cnkang/hermes-plugin-qdrant-memory.git"
    )
    assert re.fullmatch(r"[0-9a-f]{40}", candidate["commit"])
    assert candidate["version"] == public["version"]
    assert candidate["commit"] != public["commit"]
    project = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert f"hermes-plugin-qdrant-memory[mcp]=={public['version']}" in project


def test_candidate_lane_is_disabled_for_pull_requests_and_runs_sdk2():
    """Untrusted pull requests keep the public pin; the candidate lane covers SDK 2.x."""
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    )
    job = workflow["jobs"]["candidate-runtime"]
    assert job["if"] == "github.event_name != 'pull_request'"
    steps = job["steps"]
    candidate = next(
        step
        for step in steps
        if "scripts/prepare_candidate_runtime.py" in step.get("run", "")
    )
    assert "python scripts/prepare_candidate_runtime.py" in candidate["run"]
    install = next(
        step
        for step in steps
        if 'pip install "${candidate_wheels[0]}"' in step.get("run", "")
    )
    assert job["strategy"]["matrix"]["include"] == [
        {"profile": "minimum", "sdk": "mcp==2.3.0", "transport": "httpx2==2.18.1"},
        {"profile": "latest", "sdk": "mcp>=2.3,<3", "transport": "httpx2>=2.18.1,<3"},
    ]
    assert "'tests/dev/modern[modern]'" in install["run"]
    assert '"$SDK" "$TRANSPORT"' in install["run"]
    assert (
        'export DIST_TEST_MODERN_RUNTIME_WHEEL="$PWD/${candidate_wheels[0]}"'
        in install["run"]
    )
    assert "tests/dev/modern_acceptance.py" in install["run"]
    assert "pip check" in install["run"]
    assert (
        "candidate_wheels=(.candidate-runtime-dist/hermes_plugin_qdrant_memory-*.whl)"
        in install["run"]
    )
    assert '"${#candidate_wheels[@]}" -ne 1' in install["run"]


def test_candidate_script_rejects_foreign_sources_and_pr_events(monkeypatch, tmp_path):
    """The candidate builder validates source identity, commit format and event trust."""
    module = load_script("prepare_candidate_runtime")
    source = json.loads((ROOT / "runtime-candidate.json").read_text(encoding="utf-8"))
    module.validate_source(source, event="push")
    with pytest.raises(ValueError, match="canonical repository"):
        module.validate_source(
            {**source, "repository": "https://example.invalid/runtime.git"}
        )
    with pytest.raises(ValueError, match="40-character"):
        module.validate_source({**source, "commit": "main"})
    with pytest.raises(ValueError, match="disabled for pull requests"):
        module.validate_source(source, event="pull_request")


def test_candidate_script_builds_the_pinned_wheel(monkeypatch, tmp_path):
    """The candidate builder fetches the reviewed commit and accepts one pinned wheel."""
    module = load_script("prepare_candidate_runtime")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    source = json.loads((ROOT / "runtime-candidate.json").read_text(encoding="utf-8"))
    (tmp_path / "runtime-candidate.json").write_text(
        json.dumps(source), encoding="utf-8"
    )
    commands = []

    def run(command, **kwargs):
        commands.append(command)
        if command[:2] == [module.sys.executable, "-m"]:
            artifacts = Path(command[command.index("--outdir") + 1])
            artifacts.mkdir(exist_ok=True)
            (
                artifacts
                / f"hermes_plugin_qdrant_memory-{source['version']}-py3-none-any.whl"
            ).write_bytes(b"wheel")

    monkeypatch.setattr(module.subprocess, "run", run)
    module.main(tmp_path)
    target = commands[0][-1]
    assert commands[0] == ["git", "init", "--quiet", target]
    assert commands[1] == [
        "git",
        "-C",
        target,
        "fetch",
        "--depth=1",
        "--no-tags",
        source["repository"],
        source["commit"],
    ]
    assert commands[2] == [
        "git",
        "-C",
        target,
        "checkout",
        "--detach",
        source["commit"],
    ]
    assert commands[3][0] == module.sys.executable and "--wheel" in commands[3]
    assert commands[3][-1] == target and not Path(target).exists()
