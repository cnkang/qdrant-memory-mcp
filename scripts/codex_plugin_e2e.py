"""Credential-free real Codex CLI end-to-end for the Qdrant Memory plugin.

Runs the actual installed Codex CLI against an isolated CODEX_HOME:

1. Repository-marketplace install with effective ``codex mcp get --json``
   configuration evidence (this inspects config and does not launch the server).
2. Exact rebuilt ZIP install and app-server subprocess environment probe.
3. Pinned Runtime installation into a private virtual environment from the
   plugin's own ``requirements.txt`` (never installed by the launcher).
4. Launcher ``doctor`` plus the full four-tool MCP lifecycle through the real
   Node launcher and the real Python Runtime MCP server: add, duplicate-add
   idempotency, exact-ID update, exact-ID delete, fresh-session persistence,
   hard-interruption (SIGKILL) recovery, scope isolation and post-uninstall
   data retention served by the Runtime binary directly.

Embeddings use a deterministic local HTTP fixture. No credentials are read,
created, or transmitted, and no Codex subscription is required because no model
conversation is involved. This lane complements the protected model-driven
``codex_account_acceptance.py``; it never substitutes for its evidence status.
"""

import argparse
import asyncio
import hashlib
import importlib.util
import json
import os
import queue
import re
import shlex
import shutil
import signal
import subprocess
import threading
import time
from contextlib import asynccontextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ID = "qdrant-memory@cnkang"
ENV_VAR_NAMES = (
    "QDRANT_MEMORY_CODEX_ROOT",
    "QDRANT_MEMORY_CODEX_PROFILE",
    "QDRANT_MEMORY_CODEX_EXECUTABLE",
    "QDRANT_MEMORY_CODEX_PYTHON",
    "QDRANT_MEMORY_CODEX_OWNER_URL",
    "QDRANT_MEMORY_SHARED_TOKEN",
    "QDRANT_API_KEY",
    "EMBEDDING_API_KEY",
)

_secret_env = {
    name: value
    for name, value in os.environ.items()
    if any(word in name.lower() for word in ("token", "key", "secret"))
}


def _is_sensitive_environment_name(name):
    return any(
        word in name.lower()
        for word in (
            "token",
            "key",
            "secret",
            "password",
            "passwd",
            "credential",
            "auth",
            "cookie",
        )
    )


def _without_sensitive_environment(env):
    """Keep credentials out of local CLI acceptance subprocesses."""
    return {
        name: value
        for name, value in env.items()
        if not _is_sensitive_environment_name(name)
    }


def redact(text, env=None):
    """Strip accidental secret material from diagnostics before printing."""
    candidates = dict(_secret_env)
    if env is not None:
        candidates.update(
            (name, value)
            for name, value in env.items()
            if _is_sensitive_environment_name(name)
        )
    for value in candidates.values():
        if value:
            text = text.replace(value, "[REDACTED]")
    text = re.sub(
        r"(?i)(authorization\s*[:=]\s*(?:bearer|basic)\s+)\S+",
        r"\1[REDACTED]",
        text,
    )
    text = re.sub(
        r"(?i)((?:api[_ -]?key|access[_ -]?token|refresh[_ -]?token|token|secret|password|passwd|credential|cookie)\s*[:=]\s*)\S+",
        r"\1[REDACTED]",
        text,
    )
    text = re.sub(r"(?i)(https?://)[^/\s@]+@", r"\1[REDACTED]@", text)
    return text


def load_script(name):
    """Load a repository script module for reuse without installation."""
    spec = importlib.util.spec_from_file_location(
        name, ROOT / "scripts" / (name + ".py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


package = load_script("build_codex_plugin")
acceptance = load_script("codex_account_acceptance")


def run(argv, env, cwd, *, ok=True, timeout=240):
    """Run a command and return its stdout; raise with a redacted diagnostic."""
    completed = subprocess.run(
        argv,
        env=_without_sensitive_environment(env),
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if (completed.returncode == 0) != ok:
        raise RuntimeError(
            f"{Path(argv[0]).name} exited {completed.returncode}: "
            + redact(completed.stderr[-1200:], env)
        )
    return completed.stdout


def codex(argv, env, workdir, *, ok=True):
    """Run the real installed Codex CLI in the isolated home."""
    return run(["codex", *argv], env, workdir, ok=ok)


class Evidence:
    """Collect executed steps with their actual outcomes."""

    def __init__(self):
        self.steps = []

    def step(self, name, **details):
        self.steps.append({"step": name, **details})
        return self.steps[-1]

    def status(self):
        """Reaching a completed report means every assert in the lane passed."""
        return 0


def bin_dir(venv):
    """Virtual environment executable directory for this host."""
    return venv / ("Scripts" if os.name == "nt" else "bin")


def launcher_env(profile, runtime_exe):
    """Host environment for the installed plugin launcher (explicit path overrides)."""
    env = _without_sensitive_environment(os.environ)
    for name in (
        "QDRANT_MEMORY_CODEX_ROOT",
        "QDRANT_MEMORY_CODEX_PROFILE",
        "QDRANT_MEMORY_CODEX_EXECUTABLE",
        "QDRANT_MEMORY_CODEX_PYTHON",
        "QDRANT_MEMORY_CODEX_OWNER_URL",
        "QDRANT_MEMORY_SHARED_TOKEN",
    ):
        env.pop(name, None)
    env["QDRANT_MEMORY_CODEX_PROFILE"] = str(profile)
    env["QDRANT_MEMORY_CODEX_EXECUTABLE"] = str(runtime_exe)
    return env


def install_runtime_venv(work, requirements):
    """Create the private runtime venv from the plugin's own pinned requirements."""
    venv = work / "runtime-venv"
    run(["uv", "venv", "--python", "3.11", str(venv)], os.environ, work, timeout=300)
    run(
        [
            "uv",
            "pip",
            "install",
            "--python",
            str(bin_dir(venv) / "python"),
            "-r",
            str(requirements.resolve()),
        ],
        os.environ,
        work,
        timeout=600,
    )
    exe_name = "qdrant-memory.exe" if os.name == "nt" else "qdrant-memory"
    runtime = bin_dir(venv) / exe_name
    if not runtime.is_file():
        raise RuntimeError("Runtime console script is missing after installation")
    return venv, runtime


def assert_env_forwarding_visible(env, workdir):
    """Check the effective Codex MCP config for the exact env-name allowlist."""
    server_get = codex(["mcp", "get", "qdrant-memory", "--json"], env, workdir)
    try:
        config = json.loads(server_get)
    except (TypeError, json.JSONDecodeError) as exc:
        raise AssertionError("codex mcp get --json did not return valid JSON") from exc
    transport = config.get("transport") if isinstance(config, dict) else None
    declared = transport.get("env_vars") if isinstance(transport, dict) else None
    visible = declared if isinstance(declared, list) else []
    string_names = all(isinstance(name, str) for name in visible)
    return {
        "visible": [name for name in visible if isinstance(name, str)],
        "all_present": (
            string_names
            and len(visible) == len(ENV_VAR_NAMES)
            and set(visible) == set(ENV_VAR_NAMES)
        ),
    }


def _forwarding_probe(work, launcher):
    """Build a private Node shim for the installed plugin only."""
    probe = work / "forwarding"
    probe.mkdir(mode=0o700)
    marker = probe / "verified"
    node = probe / "node"
    values = {key: f"synthetic-{i}" for i, key in enumerate(ENV_VAR_NAMES)}
    checks = "".join(
        f'  [ "${key}" = "{value}" ] || exit 1\n' for key, value in values.items()
    )
    # Match only the installed server. Delegate the CLI's own Node invocation.
    # Stop here so a synthetic Owner URL can never reach the real backend.
    node.write_text(
        "#!/bin/sh\n"
        f'if [ "$1" = {shlex.quote(str(launcher))} ] && [ "$2" = mcp ]; then\n'
        + checks
        + '  [ -z "${QDM_UNLISTED+x}" ] || exit 1\n'
        + f"  touch {shlex.quote(str(marker))}\n  exit 0\nfi\n"
        + f'exec {shlex.quote(shutil.which("node"))} "$@"\n',
        encoding="utf-8",
    )
    node.chmod(0o700)
    return marker, values


def assert_host_forwarding(work, codex_home, launcher):
    """Observe the exact ZIP launch at the POSIX Node process boundary."""
    marker, values = _forwarding_probe(work, launcher)
    env = {
        "HOME": str(work),
        "CODEX_HOME": str(codex_home),
        "PATH": str(marker.parent) + os.pathsep + os.environ["PATH"],
        "QDM_UNLISTED": "negative-control",
        **values,
    }
    messages = [
        {"id": 1, "method": "initialize",
         "params": {"clientInfo": {"name": "forwarding", "version": "1"}}},
        {"method": "initialized"},
        {"id": 2, "method": "mcpServerStatus/list", "params": {}},
    ]
    with subprocess.Popen(
        ["codex", "app-server"], cwd=work, env=env, stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True,
        start_new_session=True,
    ) as process:
        try:
            process.stdin.write("".join(json.dumps(m) + "\n" for m in messages))
            process.stdin.flush()
            deadline = time.monotonic() + 30
            while not marker.exists():
                if process.poll() is not None or time.monotonic() >= deadline:
                    raise AssertionError("Codex MCP subprocess forwarding unverified")
                time.sleep(0.1)
        finally:
            terminate_tree(process)
            process.wait(timeout=10)


def _resolve_within(root, candidate, label):
    """Resolve a path and require it to remain inside a trusted test root."""
    root = Path(root).resolve(strict=True)
    candidate = Path(candidate)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve(strict=True)
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise RuntimeError(f"{label} is outside the isolated Codex home") from exc
    if resolved == root:
        raise RuntimeError(f"{label} must name a file inside the isolated Codex home")
    return resolved


def install_plugin(env, workdir, marketplace_root, codex_home):
    """Install the plugin from the given marketplace and verify its package."""
    codex(
        ["plugin", "marketplace", "add", str(marketplace_root), "--json"], env, workdir
    )
    installed = json.loads(codex(["plugin", "add", PLUGIN_ID, "--json"], env, workdir))
    cache = _resolve_within(
        codex_home, installed["installedPath"], "Installed plugin path"
    )
    assert (cache / "skills/setup/SKILL.md").is_file(), "Setup skill missing"
    assert (cache / ".codex-plugin/plugin.json").is_file(), "Codex overlay missing"
    portable = json.loads((cache / "plugin.json").read_text(encoding="utf-8"))
    assert portable.get("extensions", {}).get("com.openai") is None, (
        "Root OpenAI extension overrides the compatibility overlay"
    )
    overlay = json.loads(
        (cache / ".codex-plugin/plugin.json").read_text(encoding="utf-8")
    )
    openai = overlay.get("extensions", {}).get("com.openai", {})
    assert openai.get("onboardingSkill") == "./skills/setup/SKILL.md", (
        "Overlay onboarding skill mismatch"
    )
    assert openai.get("interface", {}).get("displayName") == "Qdrant Memory for Codex"
    portable_servers = json.loads(
        (cache / "mcp.json").read_text(encoding="utf-8")
    )["mcpServers"]
    overlay_servers = overlay.get("mcpServers", {})
    for name, portable_server in portable_servers.items():
        codex_server = overlay_servers.get(name, {})
        assert {
            key: codex_server.get(key) for key in portable_server
        } == portable_server, f"Codex overlay server differs from portable MCP config: {name}"
    env_vars = overlay_servers.get("qdrant-memory", {}).get("env_vars", [])
    assert (
        isinstance(env_vars, list)
        and all(isinstance(name, str) for name in env_vars)
        and len(env_vars) == len(ENV_VAR_NAMES)
        and set(env_vars) == set(ENV_VAR_NAMES)
    ), "Codex overlay env_vars allowlist mismatch"
    listing = json.loads(codex(["plugin", "list", "--json"], env, workdir))
    entry = next(p for p in listing["installed"] if p["pluginId"] == PLUGIN_ID)
    assert entry["enabled"], "Install reported the plugin disabled"
    env_names = assert_env_forwarding_visible(env, workdir)
    return {
        "version": installed["version"],
        "path": str(cache),
        "env_forwarding": env_names,
    }


def setup_profile_args(runtime, profile, port, user, agent):
    """Fresh isolated profile setup, matching the protected acceptance provider."""
    return [
        str(runtime),
        "setup",
        "--profile",
        str(profile),
        "--agent-id",
        agent,
        "--user-id",
        user,
        "--embedding-provider",
        "ollama",
        "--model",
        "synthetic-fixture",
        "--dimensions",
        "3",
        "--base-url",
        f"http://127.0.0.1:{port}",
    ]


def decode_tool(result):
    """Decode the Runtime's JSON tool result payload."""
    payload = result.model_dump(by_alias=True)
    assert not payload["isError"], payload
    return json.loads(payload["content"][0]["text"])


def inventory(runtime, profile, user, agent):
    """Actual stored records in the profile scope via the Runtime CLI."""
    result = json.loads(
        run(
            [
                str(runtime),
                "--home",
                str(profile),
                "list",
                "--user",
                user,
                "--agent",
                agent,
                "--limit",
                "100",
            ],
            os.environ,
            ROOT,
        )
    )
    assert not result["count"]["truncated"]
    return {row["point_id"]: row for row in result["memories"]}


@asynccontextmanager
async def launcher_mcp(launcher_path, env):
    """One MCP client session against the installed real launcher."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command="node", args=[str(launcher_path), "mcp"], env=env
    )
    async with (
        stdio_client(params) as (reader, writer),
        ClientSession(reader, writer) as session,
    ):
        await session.initialize()
        yield session


FACT_A = "Codex E2E synthetic fact: needs more espresso."
FACT_B = "Codex E2E control fact: likes round mugs."


async def four_tool_lifecycle(launcher_path, env, evidence):
    """add / duplicate-add / update / delete through the real launcher."""
    async with launcher_mcp(launcher_path, env) as session:
        tools = await session.list_tools()
        evidence.step("tools_listed", tools=sorted(t.name for t in tools.tools))
        add = decode_tool(
            await session.call_tool("qdrant_memory_add", {"text": FACT_A})
        )
        fact_a_id = add["id"]
        duplicate = decode_tool(
            await session.call_tool("qdrant_memory_add", {"text": FACT_A})
        )
        assert duplicate.get("id") == fact_a_id, "duplicate add changed the record ID"
        added_b = decode_tool(
            await session.call_tool("qdrant_memory_add", {"text": FACT_B})
        )
        fact_b_id = added_b["id"]
        updated = decode_tool(
            await session.call_tool(
                "qdrant_memory_update",
                {"id": fact_a_id, "text": "Codex E2E updated fact."},
            )
        )
        assert updated["id"] == fact_a_id, updated
        deleted = decode_tool(
            await session.call_tool("qdrant_memory_delete", {"id": fact_a_id})
        )
        assert deleted["id"] == fact_a_id, deleted
        evidence.step(
            "tools_verified",
            duplicate_add_idempotent=True,
            update=fact_a_id,
            delete=fact_a_id,
        )
    return fact_b_id


async def fresh_session_persistence(launcher_path, env, fact_b_id, evidence):
    """A new client process must still find previously stored records."""
    async with launcher_mcp(launcher_path, env) as session:
        search = decode_tool(
            await session.call_tool("qdrant_memory_search", {"query": FACT_B})
        )
        rows = {row["id"]: row["text"] for row in search["memories"]}
        assert rows.get(fact_b_id) == FACT_B, rows
    evidence.step("fresh_session_persistence", id=fact_b_id)
    return fact_b_id


def readline_with_deadline(stream, timeout):
    """Read one line, failing instead of blocking when the child stalls."""
    lines = queue.Queue(maxsize=1)

    def read():
        try:
            lines.put(stream.readline())
        except Exception as error:  # pragma: no cover - transport failure
            lines.put(error)

    thread = threading.Thread(target=read, daemon=True)
    thread.start()
    try:
        value = lines.get(timeout=timeout)
    except queue.Empty as error:
        raise RuntimeError(f"no response within {timeout}s") from error
    if isinstance(value, Exception):
        raise value
    return value


def terminate_tree(process):
    """Kill the launcher and the Runtime child it spawned."""
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(process.pid)],
            capture_output=True,
            check=False,
        )
    else:
        try:
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass  # the child exited between the probe and the kill


def hard_kill_probe(launcher_path, env):
    """Initialize over raw stdio, then kill the launcher and its Runtime child.

    Windows terminates the process tree with taskkill; POSIX starts a new
    session and sends SIGKILL to the whole group, so the Runtime cannot keep
    the writer lease after the probe.
    """
    process = subprocess.Popen(
        ["node", str(launcher_path), "mcp"],
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=os.name != "nt",
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
    )
    initialize = (
        json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "codex-e2e-interrupt", "version": "0"},
                },
            }
        )
        + "\n"
    )
    process.stdin.write(initialize.encode())
    process.stdin.flush()
    try:
        response = readline_with_deadline(process.stdout, timeout=30)
        assert response.startswith(b'{"jsonrpc"'), response[:200]
    except Exception:
        terminate_tree(process)
        process.wait(timeout=30)
        raise
    terminate_tree(process)
    return process.wait(timeout=30)


def recover_after_kill(launcher_path, env, fact_b_id, evidence, deadline=30):
    """Retry the replacement session until the killed Runtime releases its lease."""
    end = time.monotonic() + deadline
    last_error = None
    while time.monotonic() < end:
        remaining = max(0.1, end - time.monotonic())
        try:
            asyncio.run(
                asyncio.wait_for(
                    fresh_session_persistence(launcher_path, env, fact_b_id, evidence),
                    timeout=min(10, remaining),
                )
            )
            return
        except AssertionError:
            raise  # the record is gone; retrying cannot fix data loss
        except Exception as error:  # the lease can outlive the process briefly
            last_error = error
            time.sleep(1)
    raise RuntimeError(
        f"a replacement session did not recover within {deadline}s: {last_error}"
    ) from last_error


def fetch_skills_snapshot(work):
    """Materialize the pinned cnkang/skills checkout for archive building."""
    commit = json.loads((ROOT / "plugins/qdrant-memory/release.json").read_text())[
        "skill_commit"
    ]
    target = work / "skills"
    run(["git", "init", str(target)], os.environ, work)
    run(
        [
            "git",
            "-C",
            str(target),
            "remote",
            "add",
            "origin",
            "https://github.com/cnkang/skills.git",
        ],
        os.environ,
        work,
    )
    run(
        ["git", "-C", str(target), "fetch", "--depth", "1", "origin", commit],
        os.environ,
        work,
        timeout=300,
    )
    run(["git", "-C", str(target), "checkout", "FETCH_HEAD"], os.environ, work)
    return target


class FixtureHandler(BaseHTTPRequestHandler):
    """Deterministic 3-dimensional vector fixture (same contract as acceptance)."""

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        vectors = [
            [v / 255 + 0.01 for v in hashlib.sha256(text.encode()).digest()[:3]]
            for text in body["input"]
        ]
        payload = json.dumps({"embeddings": vectors}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_args):
        """Keep fixture request logs out of the acceptance output."""


class embeddings_fixture(threading.Thread):
    """Lifecycle holder for the local HTTP fixture server."""

    def __enter__(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_port
        return self

    def __exit__(self, *_exc):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        return False


def main():
    """Execute the credential-free end-to-end and print a JSON report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--skill-repo", type=Path)
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args()

    if shutil.which("codex") is None:
        raise RuntimeError("Codex CLI is not installed on PATH")
    if shutil.which("uv") is None:
        raise RuntimeError("uv is not installed on PATH")
    if shutil.which("node") is None:
        raise RuntimeError("node is not installed on PATH")
    evidence = Evidence()
    work = args.work_dir.expanduser().resolve()
    work.mkdir(mode=0o700, parents=True, exist_ok=False)
    try:
        execute(work, evidence, args)
    finally:
        print(
            json.dumps(
                {"work": str(work), "steps": evidence.steps}, indent=2, sort_keys=True
            )
        )
        if not args.keep:
            shutil.rmtree(work, ignore_errors=True)
    return evidence.status()


def execute(work, evidence, args):
    """Run the whole scenario; record every executed step."""
    release = json.loads((ROOT / "plugins/qdrant-memory/release.json").read_text())
    env = {k: v for k, v in os.environ.items() if k not in _secret_env}
    for name in (
        "QDRANT_MEMORY_CODEX_ROOT",
        "QDRANT_MEMORY_CODEX_PROFILE",
        "QDRANT_MEMORY_CODEX_EXECUTABLE",
        "QDRANT_MEMORY_CODEX_PYTHON",
        "QDRANT_MEMORY_CODEX_OWNER_URL",
        "QDRANT_MEMORY_SHARED_TOKEN",
    ):
        env.pop(name, None)
    codex_home = work / "codex-home"
    env["CODEX_HOME"] = str(codex_home)
    codex_home.mkdir(mode=0o700)

    # A. Repository marketplace: install, inspect, disable-proof, remove.
    repo = install_plugin(
        env, work, acceptance.prepare_source_marketplace(work), codex_home
    )
    assert repo["version"] == release["plugin_version"], repo
    assert repo["env_forwarding"]["all_present"], repo["env_forwarding"]
    evidence.step(
        "repository_marketplace_install",
        version=repo["version"],
        env_forwarding_all_present=True,
    )
    codex(["plugin", "remove", PLUGIN_ID], env, work)
    codex(["plugin", "marketplace", "remove", "cnkang"], env, work)
    evidence.step("repository_marketplace_cleanup")

    # B. Exact rebuilt ZIP through a materialized ZIP marketplace.
    skills_repo = args.skill_repo or fetch_skills_snapshot(work)
    built = package.build(work / "plugin.zip", skills_repo)
    evidence.step(
        "zip_built",
        sha256=built["sha256"],
        files=built["files"],
        source_dirty=built["source_dirty"],
    )
    zip_marketplace = acceptance.prepare_zip_marketplace(
        (work / "plugin.zip").resolve(), work
    )
    zip_install = install_plugin(env, work, zip_marketplace, codex_home)
    assert zip_install["version"] == release["plugin_version"], zip_install
    assert zip_install["env_forwarding"]["all_present"], zip_install["env_forwarding"]
    evidence.step("zip_marketplace_install", version=zip_install["version"])
    installed = Path(zip_install["path"])
    launcher = installed / "launcher.mjs"
    assert_host_forwarding(work, codex_home, launcher)
    evidence.step("host_subprocess_forwarding", names=list(ENV_VAR_NAMES), excluded=True)

    # C. Runtime venv from the installed plugin's pinned requirements.
    _, runtime = install_runtime_venv(work, installed / "requirements.txt")
    evidence.step("runtime_venv_installed", runtime=str(runtime))

    # D. Launcher doctor with an explicitly resolved private environment.
    profile = work / "profile"
    other = work / "profile-other"
    with embeddings_fixture() as fixture:
        run(
            setup_profile_args(
                runtime, profile, fixture.port, "codex-fixture", "codex-fixture"
            ),
            os.environ,
            work,
        )
        run(
            setup_profile_args(
                runtime, other, fixture.port, "codex-other", "codex-other"
            ),
            os.environ,
            work,
        )
        evidence.step("profiles_initialized", profiles=2, embedding="synthetic-fixture")

        run(["node", str(launcher), "doctor"], launcher_env(profile, runtime), work)
        evidence.step("launch_doctor", mode="doctor", exit=0)

        scoped = launcher_env(profile, runtime)
        fact_b_id = asyncio.run(four_tool_lifecycle(launcher, scoped, evidence))
        asyncio.run(fresh_session_persistence(launcher, scoped, fact_b_id, evidence))

        interrupted = hard_kill_probe(launcher, scoped)
        if os.name == "nt":
            assert interrupted == 1, interrupted
        else:
            assert interrupted == -9 or interrupted == 137, interrupted
        recover_after_kill(launcher, scoped, fact_b_id, evidence)
        evidence.step("sigkill_recovered", killed_exit=interrupted)

        leakage = asyncio.run(
            _other_profile_probe(launcher, launcher_env(other, runtime), fact_b_id)
        )
        assert not leakage, leakage
        evidence.step("scope_isolated", leak=0)

        before = inventory(runtime, profile, "codex-fixture", "codex-fixture")
        assert set(before) == {fact_b_id}, before

        # F. Disable, uninstall; data must survive outside the plugin.
        config = _resolve_within(codex_home, "config.toml", "Codex config path")
        content = config.read_text()
        config.write_text(content.replace("enabled = true", "enabled = false"))
        listing = json.loads(codex(["plugin", "list", "--json"], env, work))
        assert not next(p for p in listing["installed"] if p["pluginId"] == PLUGIN_ID)[
            "enabled"
        ], "Disable did not persist"
        evidence.step("disabled_via_config")
        codex(["plugin", "remove", PLUGIN_ID], env, work)
        assert not installed.exists(), "Uninstall retained the plugin cache"
        evidence.step("uninstalled")
        codex(["plugin", "marketplace", "remove", "cnkang"], env, work)
        after = inventory(runtime, profile, "codex-fixture", "codex-fixture")
        assert after == before, (before, after)
        # The embedding fixture stays up: the Runtime validates its embedding
        # provider at startup even for a plain re-read.
        served = asyncio.run(_runtime_direct_read(runtime, profile, fact_b_id))
        assert served == 1, served
        evidence.step("uninstall_preserved_record", served_directly=served)
        return 0


async def _other_profile_probe(launcher_path, env, fact_b_id):
    """Records from another profile must not leak into this profile's search."""
    async with launcher_mcp(launcher_path, env) as session:
        search = decode_tool(
            await session.call_tool("qdrant_memory_search", {"query": FACT_B})
        )
        return [row for row in search["memories"] if row["id"] == fact_b_id]


async def _runtime_direct_read(runtime_exe, profile, fact_b_id):
    """After removal only the Runtime binary remains; it must still serve data."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=str(runtime_exe),
        args=["--home", str(profile), "mcp"],
        env={k: v for k, v in os.environ.items() if k not in _secret_env},
    )
    async with (
        stdio_client(params) as (reader, writer),
        ClientSession(reader, writer) as session,
    ):
        await session.initialize()
        result = decode_tool(
            await session.call_tool("qdrant_memory_search", {"query": FACT_B})
        )
        return len([r for r in result["memories"] if r["id"] == fact_b_id])


if __name__ == "__main__":
    raise SystemExit(main())
