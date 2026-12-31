"""Platform scope policy must fail closed and skip native work only for safe changes."""

import importlib.util
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".github" / "scripts" / "ci_platform_scope.py"


def _load():
    spec = importlib.util.spec_from_file_location("ci_platform_scope", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_docs_and_generic_tests_do_not_need_native_platform():
    module = _load()
    assert module.classify("mcp", ["docs/ci.md", "README.md", "CHANGELOG.md"]) is False
    assert module.classify("mcp", ["tests/test_protocol.py"]) is True
    assert module.classify("mcp", ["tests/test_cross_harness.py"]) is True


@pytest.mark.parametrize(
    "files",
    [
        ["pyproject.toml"],
        ["requirements-cross-ci.txt"],
        ["npm/client.py"],
        ["integrations/workbuddy/README.md"],
        ["scripts/prepare_runtime.py"],
        [".github/workflows/ci.yml"],
        [".github/workflows/cross-harness.yml"],
        [".github/workflows/codex-plugin.yml"],
        [".github/workflows/managed-bootstrap.yml"],
        [".github/workflows/dsh-native.yml"],
        [".github/workflows/launcher-candidate.yml"],
        [".github/scripts/ci_platform_scope.py"],
        [".github/actions/setup/action.yml"],
        [".github/workflows/unknown-workflow.yml"],
        [".github/unknown-file.yml"],
        ["runtime.json"],
        ["unknown/new-file"],
        [],
    ],
)
def test_native_or_unknown_changes_fail_closed(files):
    module = _load()
    assert module.classify("mcp", files) is True


@pytest.mark.parametrize(
    "files",
    [
        [".github/CODEOWNERS"],
        [".github/dependabot.yml"],
        [".github/ISSUE_TEMPLATE/bug.yml"],
        [".github/PULL_REQUEST_TEMPLATE.md"],
        [".github/workflows/codeql.yml"],
        [".github/workflows/dependency-review.yml"],
    ],
)
def test_non_native_github_metadata_does_not_need_native_platform(files):
    module = _load()
    assert module.classify("mcp", files) is False


def test_main_cli_fails_closed_when_git_diff_is_unavailable(tmp_path, capsys):
    module = _load()
    assert (
        module.main(
            [
                "--profile",
                "mcp",
                "--repo",
                str(tmp_path),
                "--base",
                "bad",
                "--head",
                "bad",
            ]
        )
        == 0
    )
    assert capsys.readouterr().out.strip() == "true"


@pytest.mark.parametrize("width", [40, 64])
def test_object_id_preserves_leading_zeroes(width):
    module = _load()
    value = "0" * (width - 3) + "1af"
    assert module._canonical_object_id(value) == value


@pytest.mark.parametrize("value", ["bad", "g" * 40, "A" * 40, "a" * 41])
def test_object_id_requires_full_lowercase_hex(value):
    module = _load()
    with pytest.raises(ValueError, match="full lowercase Git object IDs"):
        module._canonical_object_id(value)


def test_git_diff_classifies_committed_paths(tmp_path, capsys):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True).strip()

    git("init")
    git("config", "user.email", "scope-test@example.com")
    git("config", "user.name", "Scope Test")
    git("commit", "--allow-empty", "-m", "baseline")
    base = git("rev-parse", "HEAD")
    (tmp_path / "README.md").write_text("updated\n", encoding="utf-8")
    git("add", "README.md")
    git("commit", "-m", "docs")
    head = git("rev-parse", "HEAD")
    module = _load()
    assert module._git_files(tmp_path, base, head) == ["README.md"]
    assert module.main(["--profile", "mcp", "--repo", str(tmp_path), "--base", base, "--head", head]) == 0
    assert capsys.readouterr().out.strip() == "false"


def test_changed_workflows_consult_the_trusted_scope_before_macos_jobs():
    import yaml

    cases = {
        "ci.yml": (
            "distribution",
            [
                "distribution-macos-py311-sdk2",
                "distribution-macos-py311-sdk1",
                "distribution-macos-py314-sdk1",
                "distribution-macos-py314-sdk2",
            ],
        ),
        "cross-harness.yml": (
            "integration",
            ["integration-macos", "cold-setup-macos", "public-launcher-macos"],
        ),
        "managed-bootstrap.yml": ("bootstrap", ["bootstrap-macos"]),
        "codex-plugin.yml": ("portable", ["portable-macos", "lifecycle-e2e-macos"]),
    }
    for filename, (generic_id, mac_ids) in cases.items():
        workflow = yaml.safe_load(
            (ROOT / ".github" / "workflows" / filename).read_text(encoding="utf-8")
        )
        jobs = workflow["jobs"]
        assert "scope" in jobs, filename
        generic = jobs[generic_id]
        assert "if" not in generic, filename
        scope_steps = jobs["scope"]["steps"]
        assert any(
            "ci_platform_scope.py" in step.get("run", "") for step in scope_steps
        ), filename
        for mac_id in mac_ids:
            mac = jobs[mac_id]
            assert "scope" in mac.get("needs", []), mac_id
            assert "needs.scope" in mac["if"], mac_id
            assert "strategy" not in mac, mac_id
            assert "macos-latest" in mac["name"], mac_id
            runner = "macos-26-intel" if mac_id == "bootstrap-macos" else "xcode-27"
            assert mac["runs-on"] == runner, mac_id
            if mac_id == "bootstrap-macos":
                assert any(
                    "process.arch !== 'x64'" in step.get("run", "") and "if" not in step
                    for step in mac["steps"]
                )
            assert "matrix." not in str(mac), mac_id
    ci_jobs = yaml.safe_load(
        (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    )["jobs"]
    assert "macos-latest" not in ci_jobs["distribution"]["strategy"]["matrix"]["os"]
    macros = {
        "distribution-macos-py311-sdk2": ("3.11", "2.x"),
        "distribution-macos-py311-sdk1": ("3.11", "1.x"),
        "distribution-macos-py314-sdk1": ("3.14", "1.x"),
        "distribution-macos-py314-sdk2": ("3.14", "2.x"),
    }
    for mac_id, (python, sdk) in macros.items():
        job = ci_jobs[mac_id]
        assert "always()" in job["if"], mac_id
        assert (
            job["name"] == f"Distribution (macos-latest, Python {python}, SDK {sdk})"
        ), mac_id
        assert job["steps"][0]["if"] == "needs.scope.result != 'success'", mac_id


def test_arm_matrix_keeps_display_and_artifact_context_while_selecting_xcode():
    """Keep the ARM assertion and do not relabel Linux or Windows jobs."""
    import yaml

    for name, job in (("dsh-native.yml", "native-contract"), ("launcher-candidate.yml", "qualify")):
        wf = yaml.safe_load((ROOT / ".github/workflows" / name).read_text(encoding="utf-8"))
        case = wf["jobs"][job]
        assert case["runs-on"] == "${{ matrix.runner || matrix.os }}"
        assert "matrix.os" in case["name"]
        rows = case["strategy"]["matrix"]["include"]
        assert [row["os"] for row in rows if "runner" in row] == ["macos-latest"]
        assert all(row.get("runner") == "xcode-27" for row in rows if row["os"] == "macos-latest")
        assert any(
            "Expected macOS arm64" in step.get("run", "")
            or "EXPECTED_ARCH" in step.get("env", {})
            for step in case["steps"]
        )


def test_macos_workflows_harden_concurrency_schedule_and_scope_gates():
    import yaml

    def load_workflow(filename):
        doc = yaml.safe_load(
            (ROOT / ".github" / "workflows" / filename).read_text(encoding="utf-8")
        )
        if "on" not in doc and True in doc:
            doc["on"] = doc.pop(True)
        return doc

    workflows = ("ci.yml", "cross-harness.yml", "codex-plugin.yml", "managed-bootstrap.yml")
    seen_crons = set()
    for filename in workflows:
        wf = load_workflow(filename)
        concurrency = wf["concurrency"]
        assert "${{ github.event_name }}" in concurrency["group"], filename
        assert (
            concurrency["cancel-in-progress"]
            == "${{ github.event_name == 'pull_request' }}"
        ), filename

        schedules = wf["on"].get("schedule")
        assert isinstance(schedules, list) and len(schedules) == 1, filename
        cron = schedules[0]["cron"]
        assert cron not in seen_crons, f"duplicate schedule cron {cron!r} in {filename}"
        seen_crons.add(cron)

        scope_job = wf["jobs"]["scope"]
        classify_step = next(
            step for step in scope_job["steps"] if step.get("id") == "classify"
        )
        run = classify_step["run"]
        if filename != "managed-bootstrap.yml":
            assert '"$EVENT_NAME" = "schedule"' in run, filename
            assert "full=true" in run, filename
        assert "native=true" in run, filename

    expected_success_gates = {
        "codex-plugin.yml": ("lifecycle-e2e-macos", "archive-parity"),
        "cross-harness.yml": ("cold-setup-macos", "public-launcher-macos"),
        "managed-bootstrap.yml": ("bootstrap-macos",),
    }
    for filename, job_ids in expected_success_gates.items():
        jobs = load_workflow(filename)["jobs"]
        for job_id in job_ids:
            expr = jobs[job_id]["if"]
            assert "needs.scope.result == 'success'" in expr, (filename, job_id, expr)

    ci_jobs = load_workflow("ci.yml")["jobs"]
    for mac_id, (python, sdk) in {
        "distribution-macos-py311-sdk2": ("3.11", "2.x"),
        "distribution-macos-py311-sdk1": ("3.11", "1.x"),
        "distribution-macos-py314-sdk1": ("3.14", "1.x"),
        "distribution-macos-py314-sdk2": ("3.14", "2.x"),
    }.items():
        job = ci_jobs[mac_id]
        assert job["name"] == f"Distribution (macos-latest, Python {python}, SDK {sdk})"
        assert job["if"].startswith("${{ always() && (needs.scope.result != 'success' || "), mac_id
        assert job["steps"][0]["if"] == "needs.scope.result != 'success'", mac_id

