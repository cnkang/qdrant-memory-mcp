"""Keep manual upstream-version probes bounded and reproducible."""

import base64
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def _workflow(name):
    return yaml.load(
        (ROOT / ".github/workflows" / name).read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )


def _assert_codex_archive(package, version):
    assert package["version"] == version
    assert package["resolved"] == (
        f"https://registry.npmjs.org/@openai/codex/-/codex-{version}.tgz"
    )
    algorithm, digest = package["integrity"].split("-", 1)
    assert algorithm == "sha512"
    assert len(base64.b64decode(digest, validate=True)) == 64


def test_codex_cli_probe_accepts_only_hash_locked_stable_versions():
    workflow = _workflow("codex-plugin.yml")
    version_input = workflow["on"]["workflow_dispatch"]["inputs"]["codex_cli_version"]
    assert version_input["default"] == "0.178.0"
    assert version_input["required"] == "false"
    assert version_input["type"] == "choice"
    assert version_input["options"] == [
        "0.178.0",
        "0.177.4",
        "0.170.0",
        "0.167.2",
        "0.165.0",
    ]
    for version in version_input["options"]:
        lock_dir = ROOT / ".github" / "codex-cli-locks" / version
        manifest = json.loads((lock_dir / "package.json").read_text(encoding="utf-8"))
        lock = json.loads((lock_dir / "package-lock.json").read_text(encoding="utf-8"))
        assert manifest["dependencies"]["@openai/codex"] == version
        packages = lock["packages"]
        cli = packages["node_modules/@openai/codex"]
        _assert_codex_archive(cli, version)
        # A lock generated in an existing node_modules can silently lose other runners.
        for platform in ("darwin", "linux", "win32"):
            for arch in ("arm64", "x64"):
                suffix = f"{platform}-{arch}"
                key = f"@openai/codex-{suffix}"
                assert cli["optionalDependencies"][key] == (
                    f"npm:@openai/codex@{version}-{suffix}"
                )
                binary = packages[f"node_modules/{key}"]
                _assert_codex_archive(binary, f"{version}-{suffix}")
                assert binary["os"] == [platform]
                assert binary["cpu"] == [arch]
    for job_name in (
        "portable",
        "portable-macos",
        "lifecycle-e2e",
        "lifecycle-e2e-macos",
    ):
        step = next(
            step
            for step in workflow["jobs"][job_name]["steps"]
            if step.get("name") == "Install fixed hash-locked Codex CLI version"
        )
        assert step["env"]["CODEX_CLI_VERSION"] == "0.178.0"
        assert ".github/codex-cli-locks/${CODEX_CLI_VERSION}" in step["run"]
        assert 'cd "$install_dir" && npm ci' in step["run"]
        assert "package-lock.json" in step["run"]
        assert "--ignore-scripts" in step["run"]
        assert "node_modules/.bin" in step["run"]

    compatibility = workflow["jobs"]["compatibility-probe"]
    assert compatibility["if"] == (
        "${{ github.event_name == 'workflow_dispatch' && "
        "(inputs.node_version != '22' || inputs.python_version != '3.11' || "
        "inputs.codex_cli_version != '0.178.0') }}"
    )
    selected = next(
        step
        for step in compatibility["steps"]
        if step.get("name") == "Install selected hash-locked Codex CLI version"
    )
    assert (
        compatibility["env"]["CODEX_CLI_VERSION"]
        == "${{ inputs.codex_cli_version || '0.178.0' }}"
    )
    assert ".github/codex-cli-locks/${CODEX_CLI_VERSION}" in selected["run"]
    assert 'cd "$install_dir" && npm ci' in selected["run"]
    assert "package-lock.json" in selected["run"]
    assert "--ignore-scripts" in selected["run"]


def test_codex_toolchain_versions_are_optional_and_have_validated_defaults():
    workflow = _workflow("codex-plugin.yml")
    inputs = workflow["on"]["workflow_dispatch"]["inputs"]
    assert inputs["node_version"]["default"] == "22"
    assert inputs["node_version"]["required"] == "false"
    assert inputs["node_version"]["type"] == "choice"
    assert inputs["node_version"]["options"] == ["22", "24"]
    assert inputs["python_version"]["default"] == "3.11"
    assert inputs["python_version"]["required"] == "false"
    assert inputs["python_version"]["type"] == "choice"
    assert inputs["python_version"]["options"] == ["3.11", "3.14"]
    for job_name in (
        "portable",
        "portable-macos",
        "merged-package",
        "lifecycle-e2e",
        "lifecycle-e2e-macos",
    ):
        steps = workflow["jobs"][job_name]["steps"]
        node_setup = next(
            step
            for step in steps
            if step.get("uses", "").startswith("actions/setup-node@")
        )
        python_setup = next(
            step
            for step in steps
            if step.get("uses", "").startswith("actions/setup-python@")
        )
        assert node_setup["with"]["node-version"] == "22"
        assert python_setup["with"]["python-version"] == "3.11"
        assert "inputs." not in json.dumps(workflow["jobs"][job_name])

    compatibility = workflow["jobs"]["compatibility-probe"]
    assert compatibility["name"] == "Optional manual toolchain compatibility probe"
    assert compatibility["env"] == {
        "CODEX_PLUGIN_NODE_VERSION": "${{ inputs.node_version || '22' }}",
        "CODEX_PLUGIN_PYTHON_VERSION": "${{ inputs.python_version || '3.11' }}",
        "CODEX_CLI_VERSION": "${{ inputs.codex_cli_version || '0.178.0' }}",
    }
    validation = next(
        step
        for step in compatibility["steps"]
        if step.get("name") == "Validate selected compatibility versions"
    )
    assert "22|24" in validation["run"]
    assert "3.11|3.14" in validation["run"]
    allowed = "|".join(inputs["codex_cli_version"]["options"])
    assert f"{allowed}) ;;" in {line.strip() for line in validation["run"].splitlines()}
    node_setup = next(
        step
        for step in compatibility["steps"]
        if step.get("uses", "").startswith("actions/setup-node@")
    )
    python_setup = next(
        step
        for step in compatibility["steps"]
        if step.get("uses", "").startswith("actions/setup-python@")
    )
    assert node_setup["with"]["node-version"] == "${{ env.CODEX_PLUGIN_NODE_VERSION }}"
    assert (
        python_setup["with"]["python-version"]
        == "${{ env.CODEX_PLUGIN_PYTHON_VERSION }}"
    )
    uv_setup = next(
        step
        for step in compatibility["steps"]
        if step.get("name") == "Install pinned uv for compatibility E2E"
    )
    e2e = next(
        step
        for step in compatibility["steps"]
        if step.get("name")
        == "Run the credential-free real CLI compatibility end-to-end"
    )
    uv_install = (
        "python -m pip install --require-hashes --only-binary=:all: "
        "-r .github/requirements-uv-ci.txt"
    )
    assert uv_install in uv_setup["run"]
    assert uv_setup["run"].index(uv_install) < uv_setup["run"].index("uv --version")
    assert compatibility["steps"].index(uv_setup) < compatibility["steps"].index(e2e)


def test_codex_e2e_lanes_install_uv_from_its_hash_lock():
    """Both real-CLI lanes install the same hash-locked uv release."""
    source = (ROOT / ".github/requirements-uv-ci.in").read_text(encoding="utf-8")
    lock = (ROOT / ".github/requirements-uv-ci.txt").read_text(encoding="utf-8")
    pins = [line for line in source.splitlines() if line and not line.startswith("#")]
    assert pins == ["uv==0.13.6"]
    assert "uv==0.13.6 \\\n    --hash=sha256:" in lock
    workflow = _workflow("codex-plugin.yml")
    for job_name in ("lifecycle-e2e", "lifecycle-e2e-macos", "compatibility-probe"):
        runs = [step.get("run", "") for step in workflow["jobs"][job_name]["steps"]]
        uv_runs = [run for run in runs if "uv==" in run or "requirements-uv-ci" in run]
        assert uv_runs, job_name
        assert all(
            "--require-hashes" in run and "-r .github/requirements-uv-ci.txt" in run
            for run in uv_runs
        ), job_name
        assert not any("uv==" in run for run in uv_runs), job_name


def test_dsh_compatibility_probe_resolves_selected_host_into_its_lock():
    workflow = _workflow("dsh-next.yml")
    version_inputs = workflow["on"]["workflow_dispatch"]["inputs"]
    step = next(
        step
        for step in workflow["jobs"]["next"]["steps"]
        if step.get("name")
        == "Resolve the selected official DSH packages into the runner lock"
    )

    for input_name, env_name in (
        ("dsh_version", "DSH_VERSION"),
        ("dsh_mcp_client_version", "DSH_MCP_CLIENT_VERSION"),
        ("dsh_skill_filesystem_version", "DSH_SKILL_FILESYSTEM_VERSION"),
    ):
        version_input = version_inputs[input_name]
        assert version_input["default"] == "next"
        assert version_input["required"] == "false"
        assert version_input["type"] == "string"
        assert step["env"][env_name] == (
            "${{ github.event.inputs." + input_name + " || 'next' }}"
        )

    run_script = step["run"]
    assert (
        'for version in "$DSH_VERSION" "$DSH_MCP_CLIENT_VERSION" '
        '"$DSH_SKILL_FILESYSTEM_VERSION";' in run_script
    )
    assert "next|latest" in run_script
    assert "published semver" in run_script
    assert (
        'DSH_VERSION="$(npm view "@deepseek-ai/dsh@${DSH_VERSION}" version)"'
        in run_script
    )
    assert (
        'npm view "@deepseek-ai/dsh@${DSH_VERSION}" dependencies --json' in run_script
    )
    assert (
        'DSH_MCP_CLIENT_VERSION="$(resolve_host_dependency '
        + "'@deepseek-ai/dsh-mcp-client')\""
    ) in run_script
    assert (
        'DSH_SKILL_FILESYSTEM_VERSION="$(resolve_host_dependency '
        + "'@deepseek-ai/dsh-skill-filesystem')\""
    ) in run_script
    for package_name, env_name in (
        ("dsh", "DSH_VERSION"),
        ("dsh-mcp-client", "DSH_MCP_CLIENT_VERSION"),
        ("dsh-skill-filesystem", "DSH_SKILL_FILESYSTEM_VERSION"),
    ):
        assert ("@deepseek-ai/" + package_name + "@${" + env_name + "}") in run_script
    assert "npm install --package-lock-only" in run_script


def test_protected_cloud_acceptance_keeps_a_fixed_codex_cli_version():
    workflow = _workflow("codex-plugin-cloud.yml")
    assert "workflow_dispatch" in workflow["on"]
    assert workflow["jobs"]["cloud"]["environment"] == "soak-cloud"
    install = next(
        step
        for step in workflow["jobs"]["cloud"]["steps"]
        if step.get("name") == "Install the declared Runtime and pinned Codex"
    )
    assert install["env"]["CODEX_CLI_VERSION"] == "0.178.0"
    node_setup = next(
        step
        for step in workflow["jobs"]["cloud"]["steps"]
        if step.get("uses", "").startswith("actions/setup-node@")
    )
    python_setup = next(
        step
        for step in workflow["jobs"]["cloud"]["steps"]
        if step.get("uses", "").startswith("actions/setup-python@")
    )
    assert node_setup["with"]["node-version"] == "22"
    assert python_setup["with"]["python-version"] == "3.11"
    assert 'cd "$install_dir" && npm ci' in install["run"]
    assert "package-lock.json" in install["run"]
    assert "--ignore-scripts" in install["run"]
    assert "--index-url https://pypi.org/simple" in install["run"]
    assert 'release["mcp_distribution_version"]' in install["run"]
    assert 'release["runtime_version"]' in install["run"]
    assert 'distribution.read_text("direct_url.json") is not None' in install["run"]
    assert 'source["vcs_info"]["commit_id"]' not in install["run"]


def test_codex_plugin_published_pin_replaces_the_source_candidate():
    workflow = _workflow("codex-plugin.yml")
    install_steps = [
        step
        for job in workflow["jobs"].values()
        for step in job["steps"]
        if step.get("name")
        == "Install the published MCP pin used by the current portable plugin"
    ]

    manifest = ROOT / "plugins/qdrant-memory/release.json"
    release = json.loads(manifest.read_text(encoding="utf-8"))
    expected_pin = "qdrant-memory-mcp==" + release["mcp_distribution_version"]
    assert len(install_steps) == 4
    for step in install_steps:
        commands = [line.strip() for line in step["run"].splitlines()]
        uninstall = "python -m pip uninstall -y qdrant-memory-mcp"
        published_install = f"python -m pip install --only-binary=:all: --no-deps {expected_pin}"
        assert uninstall in commands
        assert published_install in commands
        assert commands.index(uninstall) < commands.index(published_install)
