"""Acceptance must reject successful calls that touched or returned wrong records."""

import copy
import json
import os
import subprocess

import pytest
from test_release_guards import load_script


def event(tool, arguments, payload):
    return {
        "server": "qdrant-memory",
        "tool": "qdrant_memory_" + tool,
        "arguments": arguments,
        "status": "completed",
        "result": {
            "content": [{"type": "text", "text": json.dumps(payload)}],
            "isError": False,
        },
    }


@pytest.mark.parametrize("missing", [False, True])
def test_case_reads_events_and_isolates_client(tmp_path, monkeypatch, missing):
    """Validate tool event matching and the isolated Codex case configuration."""
    acceptance = load_script("codex_account_acceptance")
    args = {"text": "approved"}

    def cli(argv, *_args, **_kwargs):
        assert "--ignore-user-config" in argv
        assert "--ephemeral" in argv
        assert "memories.use_memories=false" in argv
        assert "features.shell_tool=false" in argv
        assert "skills.include_instructions=false" in argv
        assert "mcp_optional_startup_grace_ms=0" in argv
        assert "marketplaces.cnkang.source=" + json.dumps(str(tmp_path)) in argv
        assert sum('.approval_mode="approve"' in value for value in argv) == 4
        item = (
            {"type": "agent_message", "text": "claimed success"}
            if missing
            else {
                "type": "mcp_tool_call",
                **event("add", args, {"id": "target", "action": "ADD"}),
            }
        )
        return (
            "non-JSON startup message\n"
            + json.dumps({"type": "item.completed", "item": item}),
            "",
        )

    monkeypatch.setattr(acceptance, "command", cli)
    if missing:
        with pytest.raises(RuntimeError, match="Required MCP call missing"):
            acceptance.case(
                "synthetic",
                "qdrant_memory_add",
                {},
                tmp_path,
                [],
                marketplace_root=tmp_path,
                expected_arguments=args,
            )
    else:
        assert (
            acceptance.case(
                "synthetic",
                "qdrant_memory_add",
                {},
                tmp_path,
                [],
                marketplace_root=tmp_path,
                expected_arguments=args,
            )["record_id"]
            == "target"
        )


@pytest.mark.parametrize(
    "change",
    [
        {},
        {"sha": "main"},
        {"sha": "a" * 7},
        {"sha": "0" * 40},
        {"ref": "main"},
        {"url": "https://github.com/another/repo.git"},
        {"path": "./plugins/another"},
    ],
)
def test_candidate_catalog_accepts_only_the_immutable_canonical_pin(
    tmp_path, monkeypatch, change
):
    acceptance = load_script("codex_account_acceptance")
    root = acceptance.ROOT
    path = tmp_path / acceptance.CATALOG_PATH
    path.parent.mkdir(parents=True)
    catalog = json.loads((root / acceptance.CATALOG_PATH).read_bytes())
    catalog["plugins"][0]["source"].update(change)
    path.write_text(json.dumps(catalog), encoding="utf-8")
    original = path.read_bytes()
    monkeypatch.setattr(acceptance, "ROOT", tmp_path)
    if change:
        with pytest.raises(RuntimeError, match="immutable canonical SHA"):
            acceptance.candidate_catalog()
    else:
        derived, staged = acceptance.candidate_catalog()
        assert staged and derived["plugins"][0]["source"] == acceptance.LOCAL_SOURCE
    assert path.read_bytes() == original


def test_staging_marketplace_uses_candidate_bytes_and_leaves_the_public_pin(tmp_path):
    acceptance = load_script("codex_account_acceptance")
    public = (acceptance.ROOT / acceptance.CATALOG_PATH).read_bytes()
    market = acceptance.prepare_source_marketplace(tmp_path)
    assert market.parent == tmp_path
    target = market / acceptance.PLUGIN_DIR / "release.json"
    assert json.loads(target.read_bytes())["plugin_version"] == "0.1.5"
    assert target.read_bytes() == (
        acceptance.ROOT / acceptance.PLUGIN_DIR / "release.json"
    ).read_bytes()
    assert (acceptance.ROOT / acceptance.CATALOG_PATH).read_bytes() == public


@pytest.mark.parametrize("variant", ["expected", "old-version", "stale-pins", "wrong-source"])
def test_cloud_rejects_a_stable_or_wrong_installed_plugin(tmp_path, variant):
    acceptance = load_script("codex_account_acceptance")
    market = acceptance.prepare_source_marketplace(tmp_path)
    manifest = market / acceptance.PLUGIN_DIR / "release.json"
    raw = manifest.read_bytes()
    expected = json.loads(raw)
    home = tmp_path / "cloud"
    root = home / "plugins/cache/cnkang/qdrant-memory" / expected["plugin_version"]
    root.mkdir(parents=True)
    data = {**expected}
    installed = {"version": expected["plugin_version"], "installedPath": str(root)}
    if variant == "old-version":
        installed["version"] = "0.1.4"
    if variant == "stale-pins":
        manifest.write_text(json.dumps({**data, "mcp_distribution_version": "0.3.7"}))
    if variant == "wrong-source":
        data["skill_commit"] = "a" * 40
    (root / "release.json").write_bytes(raw if data == expected else json.dumps(data).encode())
    if variant == "expected":
        assert acceptance.verify_cloud_plugin_install(installed, market, home) == "0.1.5"
    else:
        with pytest.raises(RuntimeError, match="candidate"):
            acceptance.verify_cloud_plugin_install(installed, market, home)


@pytest.mark.parametrize("variant", ["exact-sha", "same-version-old-sha", "dirty-source"])
def test_cloud_zip_requires_the_checked_out_commit_even_with_matching_pins(tmp_path, variant):
    import zipfile

    acceptance = load_script("codex_account_acceptance")
    plugin = acceptance.ROOT / acceptance.PLUGIN_DIR
    release = json.loads((plugin / "release.json").read_bytes())
    sha = subprocess.check_output(
        ["git", "rev-parse", "--verify", "HEAD^{commit}"], cwd=acceptance.ROOT, text=True
    ).strip()
    if variant == "same-version-old-sha":
        # Use the earlier published-on-PR candidate SHA without requiring its
        # Git objects to exist in this (possibly shallow) checkout.
        sha = "a0d56cb8c5c4b3524166400e7689c0441f81049a"
    # The simulated ZIP keeps all current versions and pins; only its commit
    # or clean-build indicator changes. Validate metadata from the real ZIP path.
    release.update(plugin_source_commit=sha, source_dirty=variant == "dirty-source")
    archive_path = tmp_path / "candidate.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        for member in ("plugin.json", ".codex-plugin/plugin.json", "mcp.json", "launcher.mjs"):
            archive.write(plugin / member, "qdrant-memory/" + member)
        archive.writestr("qdrant-memory/release.json", json.dumps(release))
    market = acceptance.prepare_zip_marketplace(archive_path, tmp_path)
    home = tmp_path / "home"
    version = release["plugin_version"]
    install = home / "plugins/cache/cnkang/qdrant-memory" / version
    install.mkdir(parents=True)
    (install / "release.json").write_bytes(
        (market / acceptance.PLUGIN_DIR / "release.json").read_bytes()
    )
    installed = {"version": version, "installedPath": str(install)}
    if variant == "exact-sha":
        assert acceptance.verify_cloud_plugin_install(
            installed, market, home, from_zip=True
        ) == version
    else:
        with pytest.raises(RuntimeError, match="checked-out candidate"):
            acceptance.verify_cloud_plugin_install(installed, market, home, from_zip=True)


def test_prepare_zip_marketplace_extracts_exact_package_and_rejects_traversal(
    tmp_path,
):
    """Extract only the intended plugin files from a safe ZIP archive."""
    import zipfile

    acceptance = load_script("codex_account_acceptance")
    archive_path = tmp_path / "plugin.zip"
    members = {
        "qdrant-memory/plugin.json": '{"name":"qdrant-memory"}',
        "qdrant-memory/.codex-plugin/plugin.json": "{}",
        "qdrant-memory/mcp.json": "{}",
        "qdrant-memory/launcher.mjs": "export {};\n",
        "qdrant-memory/release.json": "{}",
    }
    with zipfile.ZipFile(archive_path, "w") as archive:
        for name, content in members.items():
            archive.writestr(name, content)

    marketplace_root = acceptance.prepare_zip_marketplace(
        archive_path, tmp_path / "work"
    )
    plugin_root = marketplace_root / "plugins/qdrant-memory"
    for name, content in members.items():
        relative = name.removeprefix("qdrant-memory/")
        assert (plugin_root / relative).read_text(encoding="utf-8") == content
    catalog = json.loads(
        (marketplace_root / ".agents/plugins/marketplace.json").read_text(
            encoding="utf-8"
        )
    )
    assert catalog["name"] == "cnkang"
    assert catalog["plugins"][0]["source"]["path"] == "./plugins/qdrant-memory"

    unsafe_path = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(unsafe_path, "w") as archive:
        archive.writestr("qdrant-memory/../outside.txt", "outside")
    with pytest.raises(RuntimeError, match="unsafe path"):
        acceptance.prepare_zip_marketplace(unsafe_path, tmp_path / "unsafe-work")


def test_command_redacts_external_errors(tmp_path, monkeypatch):
    from types import SimpleNamespace

    acceptance = load_script("codex_account_acceptance")
    monkeypatch.setattr(
        acceptance.subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(
            returncode=1, stderr="remote error synthetic-secret", stdout=""
        ),
    )
    with pytest.raises(RuntimeError) as error:
        acceptance.command(
            ["codex"], {"SOAK_LLM_API_KEY": "synthetic-secret"}, tmp_path
        )
    assert "synthetic-secret" not in str(error.value)
    assert "[REDACTED]" in str(error.value)


def test_command_redacts_readiness_diagnostics_before_printing(
    tmp_path, monkeypatch, capsys
):
    from types import SimpleNamespace

    acceptance = load_script("codex_account_acceptance")
    secret = "synthetic-cloud-key"
    monkeypatch.setattr(
        acceptance.subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(
            returncode=0,
            stderr=f"Qdrant Memory is not ready. provider detail: {secret}",
            stdout="ready",
        ),
    )

    assert acceptance.command(
        ["codex"], {"SOAK_LLM_API_KEY": secret}, tmp_path
    ) == "ready"
    diagnostic = capsys.readouterr().err
    assert secret not in diagnostic
    assert "Qdrant Memory is not ready." in diagnostic
    assert "[REDACTED]" in diagnostic


def test_redact_removes_common_credential_patterns_without_environment_values():
    acceptance = load_script("codex_account_acceptance")
    diagnostic = acceptance.redact(
        "Authorization: Bearer bearer-sentinel; "
        "api_key=query-sentinel https://user:password-sentinel@example.invalid/",
        {},
    )

    assert "bearer-sentinel" not in diagnostic
    assert "query-sentinel" not in diagnostic
    assert "user:password-sentinel" not in diagnostic


def test_cloud_provider_rejects_unapproved_routing(tmp_path):
    acceptance = load_script("codex_account_acceptance")
    env = {
        "SOAK_LLM_BASE_URL": "https://ollama.com/v1",
        "SOAK_LLM_MODEL": "synthetic-model",
        "SOAK_LLM_API_KEY": "synthetic-key",
    }
    provider = acceptance.cloud_provider(env, tmp_path)
    assert env["CODEX_HOME"] == str(tmp_path / "codex-home")
    assert (tmp_path / "codex-home").is_dir()
    if os.name == "posix":
        assert (tmp_path / "codex-home").stat().st_mode & 0o777 == 0o700
    assert 'model_provider="soak-ollama"' in provider
    for invalid in (
        {},
        {**env, "SOAK_LLM_BASE_URL": "https://other.invalid"},
        {**env, "SOAK_LLM_MODEL": "gpt-fixture"},
    ):
        with pytest.raises(ValueError):
            acceptance.cloud_provider(invalid, tmp_path)


@pytest.mark.parametrize("still_installed", [True, False])
def test_failed_plugin_cleanup_preserves_its_marketplace(
    tmp_path, monkeypatch, still_installed
):
    from types import SimpleNamespace

    acceptance = load_script("codex_account_acceptance")
    calls = []

    def remove(argv, **_):
        calls.append(argv)
        return SimpleNamespace(returncode=1 if "marketplace" not in argv else 0)

    installed = [{"pluginId": acceptance.PLUGIN_ID}] if still_installed else []
    monkeypatch.setattr(acceptance.subprocess, "run", remove)
    monkeypatch.setattr(
        acceptance, "command", lambda *_: json.dumps({"installed": installed})
    )
    if still_installed:
        with pytest.raises(RuntimeError, match="marketplace preserved"):
            acceptance.cleanup({}, tmp_path, True)
        assert calls == [["codex", "plugin", "remove", acceptance.PLUGIN_ID]]
    else:
        acceptance.cleanup({}, tmp_path, True)
        assert calls[-1] == ["codex", "plugin", "marketplace", "remove", "cnkang"]


def test_search_requires_expected_id_text_and_scope():
    acceptance = load_script("codex_account_acceptance")
    expected = {"id": "target", "text": "approved", "user_id": "u", "agent_id": "a"}
    args = {"query": "approved"}
    call = event("search", args, {"memories": [expected]})
    assert (
        acceptance.validate_calls([call], "qdrant_memory_search", args, expected)[
            "record_id"
        ]
        == "target"
    )
    for key in expected:
        wrong = {**expected, key: "wrong"}
        rows_to_reject = [[], [wrong], [expected, expected]]
        if key in {"user_id", "agent_id"}:
            rows_to_reject.append([expected, wrong])
        for rows in rows_to_reject:
            wrong_call = event("search", args, {"memories": rows})
            with pytest.raises(RuntimeError, match="expected scoped record"):
                acceptance.validate_calls(
                    [wrong_call],
                    "qdrant_memory_search",
                    args,
                    expected,
                )


@pytest.mark.parametrize(
    "tool,action,args",
    [
        ("add", "ADD", {"text": "approved"}),
        ("update", "UPDATE", {"id": "target", "text": "approved"}),
        ("delete", "DELETE", {"id": "target"}),
    ],
)
def test_mutation_checks_arguments_server_action_and_id(tool, action, args):
    acceptance = load_script("codex_account_acceptance")
    call = event(tool, args, {"id": "target", "action": action})
    assert (
        acceptance.validate_calls([call], "qdrant_memory_" + tool, args)["status"]
        == "CALL_VERIFIED"
    )
    bad = []
    for field, value in (
        ("server", "other"),
        ("status", "failed"),
        ("arguments", {**args, "id": "unapproved"}),
        ("tool", "prefix_qdrant_memory_" + tool),
    ):
        wrong = copy.deepcopy(call)
        wrong[field] = value
        bad.append([wrong])
    bad.append([call, call])
    bad.append(
        [
            call,
            event(
                "delete" if tool != "delete" else "update",
                {},
                {"id": "neighbor", "action": "DELETE"},
            ),
        ]
    )
    bad.append([event(tool, args, {"id": "target", "action": "SKIP"})])
    search = event("search", {"query": "approved"}, {"memories": []})
    bad.extend([[search, call], [call, search]])
    if tool != "add":
        bad.append([event(tool, args, {"id": "neighbor", "action": action})])
    for calls in bad:
        with pytest.raises(RuntimeError):
            acceptance.validate_calls(calls, "qdrant_memory_" + tool, args)


def test_argument_mismatch_diagnostic_names_fields_without_values():
    acceptance = load_script("codex_account_acceptance")
    expected = {"text": "approved private synthetic fact"}
    observed = {
        "text": "observed private synthetic fact",
        "extra": "unapproved private value",
    }
    call = event("add", observed, {"id": "target", "action": "ADD"})

    with pytest.raises(RuntimeError) as error:
        acceptance.validate_calls([call], "qdrant_memory_add", expected)

    message = str(error.value)
    assert "MCP operation arguments differ" in message
    details = json.loads(message.split(": ", 1)[1])
    assert details == {
        "tool": "qdrant_memory_add",
        "missing_fields": [],
        "unexpected_fields": ["extra"],
        "value_mismatch_fields": ["text"],
        "type_mismatch_fields": [],
    }
    assert "approved private synthetic fact" not in message
    assert "observed private synthetic fact" not in message
    assert "unapproved private value" not in message


def test_unexpected_call_diagnostic_names_operation_without_arguments():
    acceptance = load_script("codex_account_acceptance")
    call = event("add", {"text": "approved"}, {"id": "target", "action": "ADD"})
    extra = event("search", {"query": "secret query"}, {"memories": []})
    with pytest.raises(RuntimeError) as error:
        acceptance.validate_calls(
            [extra, call], "qdrant_memory_add", {"text": "approved"}
        )
    message = str(error.value)
    assert "qdrant_memory_search" in message
    assert "secret query" not in message


def test_missing_call_diagnostic_reports_client_error_and_redacts_stderr(
    tmp_path, monkeypatch
):
    acceptance = load_script("codex_account_acceptance")
    env = {"SOAK_LLM_API_KEY": "super-secret"}

    def cli(argv, *_args, **_kwargs):
        events = [
            {
                "type": "item.completed",
                "item": {"type": "error", "message": "MCP startup failed"},
            },
            {"type": "error", "message": "client super-secret failed"},
            {
                "type": "item.completed",
                "item": {"type": "agent_message", "text": "tool unavailable"},
            },
        ]
        return "\n".join(json.dumps(event) for event in events), "stderr super-secret"

    monkeypatch.setattr(acceptance, "command", cli)
    with pytest.raises(RuntimeError) as error:
        acceptance.case(
            "synthetic",
            "qdrant_memory_add",
            env,
            tmp_path,
            [],
            expected_arguments={"text": "approved"},
        )
    message = str(error.value)
    assert "MCP startup failed" in message
    assert "client [REDACTED] failed" in message
    assert "tool unavailable" in message
    assert "stderr" in message
    assert "super-secret" not in message
    assert "[REDACTED]" in message


@pytest.mark.parametrize(
    "bad_result",
    [
        {"isError": True},
        {"is_error": True},
        {"content": []},
        {"content": [{"type": "text", "text": '{"error": "not performed"}'}]},
    ],
)
def test_nominally_completed_call_with_invalid_result_fails(bad_result):
    acceptance = load_script("codex_account_acceptance")
    call = event("add", {"text": "approved"}, {"id": "target", "action": "ADD"})
    call["result"] = bad_result
    with pytest.raises(RuntimeError):
        acceptance.validate_calls([call], "qdrant_memory_add", {"text": "approved"})


def test_stored_state_rejects_noop_wrong_target_and_neighbor_corruption():
    acceptance = load_script("codex_account_acceptance")
    before = {
        "target": {"text": "old", "updated_at": "old"},
        "neighbor": {"text": "control", "updated_at": "stable"},
    }
    updated = {**before, "target": {"text": "new", "updated_at": "new"}}
    acceptance.verify_transition(before, updated, "target", "new", action="UPDATE")
    deleted = {"neighbor": before["neighbor"]}
    acceptance.verify_transition(updated, deleted, "target", None, action="DELETE")
    wrong_states = [
        before,
        {"target": updated["target"]},
        {**updated, "neighbor": {"text": "corrupted"}},
        {**updated, "unexpected": {"text": "extra"}},
    ]
    for after in wrong_states:
        with pytest.raises(RuntimeError):
            acceptance.verify_transition(
                before, after, "target", "new", action="UPDATE"
            )
    for after in (
        updated,
        {},
        {"target": updated["target"]},
        {"neighbor": {"text": "corrupted"}},
    ):
        with pytest.raises(RuntimeError):
            acceptance.verify_transition(
                updated, after, "target", None, action="DELETE"
            )


def test_inventory_requires_complete_fixed_scope_snapshot(monkeypatch):
    from pathlib import Path

    acceptance = load_script("codex_account_acceptance")
    row = {
        "point_id": "id",
        "text": "approved",
        "user_id": "codex-fixture",
        "agent_id": "codex-fixture",
    }
    result = {"memories": [row], "count": {"truncated": False, "total": 1}}
    monkeypatch.setattr(acceptance, "command", lambda *_: json.dumps(result))
    assert acceptance.inventory(Path("runtime"), Path("profile"), {}, Path("work")) == {
        "id": row
    }
    for changed in (
        {**result, "count": {"truncated": True, "total": 2}},
        {**result, "count": {"truncated": False, "total": 2}},
        {**result, "memories": [{**row, "agent_id": "other"}]},
    ):
        monkeypatch.setattr(
            acceptance, "command", lambda *_, value=changed: json.dumps(value)
        )
        with pytest.raises(RuntimeError):
            acceptance.inventory(Path("runtime"), Path("profile"), {}, Path("work"))


@pytest.mark.parametrize(
    "fault",
    [
        None,
        "update_noop",
        "update_neighbor",
        "delete_neighbor",
        "preview_counts",
        "preview_write",
        "preview_embeddings",
        "import_counts",
        "native_text",
        "native_v2_missing",
        "native_v2_duplicate",
        "handoff_count",
        "post_uninstall_count",
        "handoff_adoption",
        "handoff_substitution",
        "handoff_duplicate",
        "post_uninstall_text",
    ],
)
def test_run_only_passes_after_stored_state_checks(tmp_path, monkeypatch, fault):
    """Nominal tool success cannot hide a no-op or damage to another record."""
    from pathlib import Path
    from types import SimpleNamespace

    acceptance = load_script("codex_account_acceptance")
    state = {}
    verification_calls = 0
    servers = []
    create_server = acceptance.ThreadingHTTPServer

    def track_server(*args):
        server = create_server(*args)
        servers.append(server)
        return server

    monkeypatch.setattr(acceptance, "ThreadingHTTPServer", track_server)
    monkeypatch.setenv("QDRANT_MEMORY_CODEX_ROOT", "relative-operator-root")
    monkeypatch.setenv("QDRANT_MEMORY_CODEX_OWNER_URL", "http://existing-owner.invalid")
    monkeypatch.setenv("QDRANT_MEMORY_SHARED_TOKEN", "synthetic-test-token")

    def row(identifier, text):
        return {
            "point_id": identifier,
            "text": text,
            "user_id": "codex-fixture",
            "agent_id": "codex-fixture",
        }

    def cli(argv, env, *_):
        nonlocal verification_calls
        assert "QDRANT_MEMORY_CODEX_OWNER_URL" not in env
        assert "QDRANT_MEMORY_SHARED_TOKEN" not in env
        assert "QDRANT_MEMORY_CODEX_ROOT" not in env
        if argv[0] == "codex":
            return '{"installed": []}'
        if "list" in argv:
            return json.dumps(
                {
                    "memories": list(state.values()),
                    "count": {"total": len(state), "truncated": False},
                }
            )
        if "migrate" in argv:
            if "--dry-run" in argv:
                if fault == "preview_write":
                    state["unapproved"] = row("unapproved", "unexpected preview write")
                if fault == "preview_embeddings":
                    servers[0].embedding_requests += 1
                return json.dumps(
                    {"planned": 0 if fault == "preview_counts" else 2, "skipped": 0}
                )
            state["control"] = row(
                "control",
                "wrong fixture text"
                if fault == "native_text"
                else "# Fixture\nPrefer green notebooks.",
            )
            if fault != "native_v2_missing":
                state["control_v2"] = row(
                    "control_v2",
                    "# Fixture\nPrefer green notebooks."
                    if fault == "native_v2_duplicate"
                    else "# Fixture\nPrefer amber notebooks.",
                )
            return json.dumps(
                {
                    "ok": True,
                    "migration": {"processed": 0 if fault == "import_counts" else 2},
                }
            )
        if "export" in argv:
            output = Path(argv[argv.index("--output") + 1])
            output.mkdir()
            records = [
                {
                    "id": key,
                    "memory": value["text"],
                    "user_id": value["user_id"],
                    "agent_id": value["agent_id"],
                }
                for key, value in state.items()
            ]
            if fault == "handoff_substitution":
                records[0]["memory"] = "substituted fact"
            if fault == "handoff_duplicate":
                records[1] = records[0]
            (output / "handoff.json").write_text(
                json.dumps({"memories": records}), encoding="utf-8"
            )
        if "verify" in argv:
            verification_calls += 1
            if fault == "post_uninstall_text" and verification_calls == 2:
                output = Path(argv[argv.index("--output") + 1]) / "handoff.json"
                document = json.loads(output.read_text(encoding="utf-8"))
                document["memories"][0]["memory"] = "substituted after uninstall"
                output.write_text(json.dumps(document), encoding="utf-8")
            count = (
                1
                if fault == "handoff_count"
                or (fault == "post_uninstall_count" and verification_calls == 2)
                else 3
            )
            return json.dumps(
                {
                    "ok": True,
                    "count": count,
                    "native_verified": fault == "handoff_adoption",
                }
            )
        return "{}"

    def model(_prompt, tool, *_args, expected_arguments, **_kwargs):
        if tool == "qdrant_memory_add":
            state["target"] = row("target", expected_arguments["text"])
        elif tool == "qdrant_memory_update":
            if fault != "update_noop":
                state["target"] = row("target", expected_arguments["text"])
            if fault == "update_neighbor":
                state["control"] = row("control", "unapproved modification")
        elif tool == "qdrant_memory_delete":
            del state["control" if fault == "delete_neighbor" else "target"]
        return {"record_id": "target", "status": "CALL_VERIFIED"}

    monkeypatch.setattr(
        acceptance, "prepare_source_marketplace", lambda _: acceptance.ROOT
    )
    monkeypatch.setattr(acceptance, "command", cli)
    monkeypatch.setattr(acceptance, "case", model)
    # Never invoke the production cleanup against the developer's installation.
    monkeypatch.setattr(
        acceptance.subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=0)
    )
    args = SimpleNamespace(
        mode="subscription",
        runtime=tmp_path / "runtime",
        workdir=tmp_path / "work",
        cpu_cache=None,
    )
    if fault:
        with pytest.raises(RuntimeError):
            acceptance.run(args)
    else:
        result = acceptance.run(args)
        assert result["status"] == "PASS"
        assert result["installation_source"] == "repository"
        assert result["stored_state_verified"]
        assert all(case["status"] == "PASS" for case in result["cases"])
        assert state == {
            "control": row("control", "# Fixture\nPrefer green notebooks."),
            "control_v2": row("control_v2", "# Fixture\nPrefer amber notebooks."),
        }


@pytest.mark.parametrize(
    "failure",
    [
        "existing",
        "server",
        "setup",
        "foreign_marketplace",
        "setup_existing_marketplace",
    ],
)
def test_subscription_install_guard_and_cleanup(tmp_path, monkeypatch, failure):
    from types import SimpleNamespace

    acceptance = load_script("codex_account_acceptance")
    calls, cleanup = [], []

    def cli(argv, *_):
        calls.append(argv)
        if argv[:3] == ["codex", "plugin", "list"]:
            installed = (
                [{"pluginId": "qdrant-memory@cnkang"}] if failure == "existing" else []
            )
            return json.dumps({"installed": installed})
        if argv[:4] == ["codex", "plugin", "marketplace", "list"]:
            entries = []
            if failure in {"foreign_marketplace", "setup_existing_marketplace"}:
                root = (
                    tmp_path / "foreign"
                    if failure == "foreign_marketplace"
                    else acceptance.ROOT
                )
                entries = [{"name": "cnkang", "root": str(root)}]
            return json.dumps({"marketplaces": entries})
        if "setup" in argv:
            raise RuntimeError("synthetic setup failure")
        return "{}"

    def broken_server(*_):
        raise RuntimeError("synthetic server failure")

    monkeypatch.setattr(
        acceptance, "prepare_source_marketplace", lambda _: acceptance.ROOT
    )
    monkeypatch.setattr(acceptance, "command", cli)

    def remove(argv, **_):
        cleanup.append(argv)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(acceptance.subprocess, "run", remove)
    if failure == "server":
        monkeypatch.setattr(acceptance, "ThreadingHTTPServer", broken_server)
    args = SimpleNamespace(
        mode="subscription",
        runtime=tmp_path / "runtime",
        workdir=tmp_path / "work",
        cpu_cache=None,
    )
    with pytest.raises(RuntimeError):
        acceptance.run(args)
    if failure in {"existing", "server", "foreign_marketplace"}:
        assert len(calls) == (1 if failure == "existing" else 2)
        assert cleanup == []
    else:
        assert [
            "codex",
            "plugin",
            "add",
            "qdrant-memory@cnkang",
            "--json",
        ] in calls
        expected = [["codex", "plugin", "remove", "qdrant-memory@cnkang"]]
        if failure == "setup":
            expected.append(["codex", "plugin", "marketplace", "remove", "cnkang"])
        else:
            assert not any(
                argv[:4] == ["codex", "plugin", "marketplace", "add"] for argv in calls
            )
        assert cleanup == expected
