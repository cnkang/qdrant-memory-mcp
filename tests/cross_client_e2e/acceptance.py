"""Explicit DSH/MCP acceptance against a TLS Owner and Docker Qdrant.

The default model and embeddings are deterministic. The protected Cloud
workflow selects the real Ollama Cloud model for DSH while retaining
deterministic embeddings. This does not establish Hermes or Codex Host
acceptance. The Runtime must be installed from the reviewed wheel.
"""

import asyncio
import hashlib
import importlib.util
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import threading
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
FACT = 'Synthetic Project Iris uses SQLite WAL.'
CAPTURE_FACT = 'Synthetic Project Iris requires encrypted daily backups.'
_CHILD_OS_ENV_KEYS = ('PATH', 'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP', 'TMPDIR', 'HOME', 'XDG_DATA_HOME')
_MODEL_ENV_KEYS = ('QM_DSH_CLOUD', 'SOAK_LLM_BASE_URL', 'SOAK_LLM_MODEL', 'SOAK_LLM_API_KEY')


def _minimal_child_environment(source):
    """Keep host subprocesses away from unrelated runner credentials."""
    return {key: source[key] for key in _CHILD_OS_ENV_KEYS if key in source}


def _dsh_agent_environment(source, values):
    """Pass only host settings and the model credentials needed by DSH."""
    env = _minimal_child_environment(source)
    env.update({key: source[key] for key in _MODEL_ENV_KEYS if key in source})
    env.update(values)
    return env


def _pi_owner_environment(source, *, endpoint, ca_file, runtime_python, private_token,
                          recall_token, expected_fact, expected_id):
    """The Pi Owner check uses its synthetic grant, never the cloud model key."""
    env = _minimal_child_environment(source)
    env.update({
        'QM_REAL_OWNER': '1',
        'QDRANT_MEMORY_OWNER_URL': endpoint,
        'QDRANT_MEMORY_CA_FILE': str(ca_file),
        'QDRANT_MEMORY_RUNTIME_PYTHON': runtime_python,
        'QDRANT_MEMORY_REMOTE_TOKEN': private_token,
        'QDRANT_MEMORY_RECALL_TOKEN': recall_token,
        'QM_PI_EXPECTED_FACT': expected_fact,
        'QM_PI_EXPECTED_ID': expected_id,
        'QM_PI_QUERY': 'Synthetic Project Iris backup policy?',
    })
    return env


def _redact_diagnostics(text, secrets):
    for secret in secrets:
        if secret:
            text = text.replace(secret, '[REDACTED]')
    text = re.sub(r'(?i)(authorization\s*[:=]\s*bearer\s+)\S+', r'\1[REDACTED]', text)
    text = re.sub(
        r'(?i)((?:api[_ -]?key|access[_ -]?token|refresh[_ -]?token|token|secret|password|passwd|credential|cookie)\s*[:=]\s*)\S+',
        r'\1[REDACTED]',
        text,
    )
    text = re.sub(r'(?i)(https?://)[^/\s@]+@', r'\1[REDACTED]@', text)
    return text


def _normalize_fixture_fact(text: str) -> str:
    """Normalize the fixture label and one documented PITR expansion."""
    normalized = text.removeprefix('Synthetic ')
    normalized = re.sub(
        r'\b(?:point-in-time recovery\s*\(PITR\)|PITR\s*\(point-in-time recovery\))',
        'PITR', normalized, flags=re.IGNORECASE,
    )
    return normalized.casefold()


def test_dsh_capture_and_mcp_recall_with_scoped_https_owner(tmp_path, monkeypatch):
    import uvicorn
    from qdrant_client import QdrantClient
    from qdrant_memory.owner_lifecycle import OwnerLifecycle
    from qdrant_memory.ownership import WriterLease
    from qdrant_memory.remote_client import RemoteRequestNotSent, call_remote, control_event, remote_error, send_event
    from qdrant_memory.remote_gateway import create_gateway
    from qdrant_memory.shared_service import SharedOwner

    runtime_root = Path(os.environ['QDRANT_OWNER_RUNTIME_ROOT'])
    spec = importlib.util.spec_from_file_location('runtime_fixture', runtime_root / 'tests/helpers.py')
    helpers = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helpers)
    monkeypatch.setenv('HOME', str(tmp_path))
    monkeypatch.setenv('XDG_DATA_HOME', str(tmp_path / 'data'))
    token = {name: hashlib.sha256(('synthetic-dsh-e2e-' + name).encode()).hexdigest()
             for name in ('dsh', 'mcp', 'private', 'read')}
    grants = [{
        'token_sha256': hashlib.sha256(value.encode()).hexdigest(),
        'principal': name, 'owner_id': 'synthetic-alice', 'logical_agent_id': name,
        'device_id': name, 'space_id': 'private' if name == 'private' else 'iris',
        'visibility': 'private' if name == 'private' else 'project',
        'permission': 'read' if name == 'read' else 'write',
        **({'capture_rule_id': 'synthetic-approved-iris'} if name == 'dsh' else {}),
    } for name, value in token.items()]
    url = os.environ['QDRANT_E2E_URL']
    collection = 'dsh_e2e_' + uuid.uuid4().hex
    cfg = helpers.config(qdrant={'mode': 'server', 'url': url, 'collection': collection})
    client = QdrantClient(url=url)
    deadline = time.monotonic() + 30
    while True:
        try:
            client.get_collections()
            break
        except Exception:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.2)
    lease = WriterLease.for_config(tmp_path, cfg)
    rt = helpers.runtime(tmp_path, client=client, cfg=cfg)
    owner = SharedOwner(rt, grants)
    lifecycle = OwnerLifecycle(owner)
    server = thread = None
    try:
        # Certificate generation stays inside the cleanup scope: a failure
        # above must still drop the shared client below.
        cert, key = tmp_path / 'ca.pem', tmp_path / 'key.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
                        '-subj', '/CN=127.0.0.1', '-addext', 'subjectAltName=IP:127.0.0.1',
                        '-keyout', str(key), '-out', str(cert)], check=True, capture_output=True,
                       env=_minimal_child_environment(os.environ))
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            sock.listen(64)
            port = sock.getsockname()[1]
            app = create_gateway(owner, allowed_hosts=[f'127.0.0.1:{port}'], lifecycle=lifecycle)
            server = uvicorn.Server(uvicorn.Config(app, ssl_certfile=str(cert), ssl_keyfile=str(key),
                                    proxy_headers=False, access_log=False, log_level='critical'))
            thread = threading.Thread(target=server.run, kwargs={'sockets': [sock.dup()]})
            thread.start()
            deadline = time.monotonic() + 10
            while not server.started and time.monotonic() < deadline:
                time.sleep(0.01)
            assert server.started, 'TLS Owner health/startup failed'
            endpoint = f'https://127.0.0.1:{port}/mcp'

            async def call(who, tool, arguments):
                return await call_remote(endpoint, token[who], tool, arguments, ca_file=str(cert))

            seed = asyncio.run(call('mcp', 'qdrant_memory_add', {'text': FACT, 'request_id': 'seed-iris'}))
            env = _dsh_agent_environment(os.environ, {
                'QM_DSH_REAL_OWNER': '1', 'QM_DSH_SEED_ID': seed['id'],
                'QM_DSH_CAPTURE_FACT': CAPTURE_FACT,
                'QDRANT_MEMORY_DSH_OWNER_URL': endpoint,
                'QDRANT_MEMORY_DSH_OWNER_TOKEN': token['dsh'],
                'QDRANT_MEMORY_RUNTIME_PYTHON': sys.executable,
                'QDRANT_MEMORY_RUNTIME_CA_FILE': str(cert),
            })
            started = time.monotonic()
            result = subprocess.run(['node', '--test', '--test-name-pattern=real AgentLoop injects',
                                     'tests/dsh_native_e2e/agent-loop.test.mjs'], cwd=ROOT, env=env,
                                    capture_output=True, text=True, timeout=240)
            cloud_key = os.environ.get('SOAK_LLM_API_KEY')
            diagnostics = _redact_diagnostics(result.stdout + result.stderr, [cloud_key, *token.values()])
            assert result.returncode == 0, diagnostics
            dsh_seconds = time.monotonic() - started
            model_metrics = {}
            for line in result.stdout.splitlines():
                candidate = line.removeprefix('# ')
                if candidate.startswith('{'):
                    metrics = json.loads(candidate)
                    if 'owner_child_request_latency_ms' in metrics:
                        model_metrics = metrics
                        print(json.dumps({'dsh_metrics': metrics}))
            rows = asyncio.run(call('mcp', 'qdrant_memory_search', {'query': 'Iris'}))['memories']
            captured = [r for r in rows if r['created_by_device'] == 'dsh']
            assert len(captured) == 1, captured
            captured_fact = captured[0]['text']
            assert _normalize_fixture_fact(captured_fact) == _normalize_fixture_fact(CAPTURE_FACT)
            assert captured[0]['id'] != seed['id']
            assert client.retrieve(collection, [captured[0]['id']])[0].payload['text'] == captured_fact
            pi_env = _pi_owner_environment(
                os.environ, endpoint=endpoint, ca_file=cert, runtime_python=sys.executable,
                private_token=token['private'], recall_token=token['read'],
                expected_fact=captured_fact, expected_id=captured[0]['id'],
            )
            for _ in range(2):
                pi = subprocess.run(['node', '--test', 'tests/test_pi_owner_host.mjs'],
                                    cwd=ROOT, env=pi_env, capture_output=True, text=True, timeout=60)
                pi_diagnostics = _redact_diagnostics(pi.stdout + pi.stderr, token.values())
                assert pi.returncode == 0, pi_diagnostics
            private_rows = asyncio.run(call('private', 'qdrant_memory_search', {'query': 'Iris'}))['memories']
            assert captured[0]['id'] not in {row['id'] for row in private_rows}
            assert seed['id'] not in {row['id'] for row in private_rows}
            event = {'event_id': 'synthetic-explicit-owner-contract', 'session_id': 'synthetic-contract',
                     'kind': 'turn_completed', 'candidate_schema': 'qdrant-memory/extraction-v1',
                     'candidates': []}
            receipt = asyncio.run(send_event(endpoint, token['dsh'], event, ca_file=str(cert)))
            assert receipt['status'] == 'COMMITTED'
            assert asyncio.run(send_event(endpoint, token['dsh'], event, ca_file=str(cert))) == receipt
            for action in ('status', 'retry'):
                result = asyncio.run(control_event(endpoint, token['dsh'], event['event_id'], action, ca_file=str(cert)))
                assert result['status'] == 'COMMITTED'
            for operation in (
                lambda: call_remote(endpoint, 'invalid-synthetic-token-' * 3, 'qdrant_memory_search', {'query': 'Iris'}, ca_file=str(cert)),
                lambda: send_event(endpoint, 'invalid-synthetic-token-' * 3, event, ca_file=str(cert)),
                *(lambda action=action: control_event(endpoint, 'invalid-synthetic-token-' * 3, event['event_id'], action, ca_file=str(cert))
                  for action in ('status', 'retry')),
            ):
                try:
                    rejected = asyncio.run(operation())
                except Exception as exc:
                    assert remote_error(exc)['reason'] == 'authentication_rejected'
                else:
                    assert rejected.get('error', {}).get('reason') == 'authentication_rejected'
            # Shared MCP write authorization: the tool result carries the
            # Owner's PermissionError, and no transport exception is
            # involved. Never ship a bare identity-bound argument.
            read_denied = asyncio.run(call('read', 'qdrant_memory_delete', {
                'id': captured[0]['id'], 'request_id': 'denied', 'expected_version': '0'}))
            assert read_denied.get('error', {}).get('type') == 'PermissionError', read_denied
            for field in ('user_id', 'agent_id', 'scope'):
                try:
                    forged = asyncio.run(call('mcp', 'qdrant_memory_search', {'query': 'Iris', field: 'forged'}))
                except RemoteRequestNotSent as exc:
                    assert 'Unexpected memory tool arguments' in str(exc), exc
                else:
                    raise AssertionError(f'forged {field} argument reached the Owner: {forged}') from None

            async def assert_owner_rejects_forged_identity():
                import httpx
                import ssl

                headers = {
                    'Authorization': f"Bearer {token['mcp']}",
                    'Accept': 'application/json, text/event-stream',
                }
                async with httpx.AsyncClient(
                    verify=ssl.create_default_context(cafile=str(cert)),
                    trust_env=False, follow_redirects=False, timeout=10,
                ) as direct:
                    initialized = await direct.post(endpoint, headers=headers, json={
                        'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                        'params': {
                            'protocolVersion': '2025-11-25', 'capabilities': {},
                            'clientInfo': {'name': 'identity-isolation-acceptance', 'version': '1'},
                        },
                    })
                    assert initialized.status_code == 200, initialized.text
                    session_id = initialized.headers.get('mcp-session-id')
                    if session_id:
                        headers['Mcp-Session-Id'] = session_id

                    def decode(response):
                        if 'text/event-stream' in response.headers.get('content-type', ''):
                            data = [line[6:] for line in response.text.splitlines() if line.startswith('data: ')]
                            assert data, response.text
                            return json.loads(data[-1])
                        return response.json()

                    for request_id, field in enumerate(('user_id', 'agent_id', 'scope'), start=2):
                        response = await direct.post(endpoint, headers=headers, json={
                            'jsonrpc': '2.0', 'id': request_id, 'method': 'tools/call',
                            'params': {
                                'name': 'qdrant_memory_search',
                                'arguments': {'query': 'Iris', field: 'forged'},
                            },
                        })
                        assert response.status_code == 200, response.text
                        payload = decode(response)
                        result = payload.get('result', {})
                        # Direct HTTPS requests receive the Owner's error envelope,
                        # not the local client's RemoteRequestNotSent diagnostic.
                        assert payload.get('error') or result.get('isError') is True, payload

            asyncio.run(assert_owner_rejects_forged_identity())
            cross_denied = asyncio.run(call('private', 'qdrant_memory_delete', {
                'id': captured[0]['id'], 'request_id': 'cross-private', 'expected_version': '0'}))
            assert cross_denied.get('error', {}).get('type') == 'PermissionError', cross_denied
            # The same owner accepts the delete when the client is authorized,
            # so the denial above reflects permission, not a broken tool.
            permitted = asyncio.run(call('mcp', 'qdrant_memory_delete', {
                'id': seed['id'], 'request_id': 'authorized-delete',
                'expected_version': seed['version']}))
            assert permitted.get('action') == 'DELETE', permitted
            # Persisted Owner receipts and Qdrant IDs, not the assistant's prose.
            assert rt.ledger.db.execute('SELECT COUNT(*) FROM owner_events_v1').fetchone()[0] >= 1
            packed = subprocess.run([sys.executable, 'scripts/pack_dsh_bundle.py', '--output-dir', str(tmp_path / 'packed')],
                                    cwd=ROOT, env=_minimal_child_environment(os.environ),
                                    capture_output=True, text=True, check=True, timeout=120)
            archive = json.loads(packed.stdout)['archive']
            install_env = _minimal_child_environment(os.environ)
            install_env.update(HOME=str(tmp_path), DSH_HOME=str(tmp_path / 'packed-home'))
            cli = ROOT / '.github/ci-deps/dsh-native/node_modules/@deepseek-ai/dsh/lib/bin.js'
            dsh_package = json.loads((cli.parents[1] / 'package.json').read_text(encoding='utf-8'))
            dsh_version = dsh_package['version']
            expected_dsh = json.loads((ROOT / 'integrations/dsh/bundle/package.json').read_text(encoding='utf-8'))
            assert dsh_package['name'] == '@deepseek-ai/dsh'
            supported_engines = expected_dsh['engines']['dsh'].split(' || ')
            assert all(re.fullmatch(r'\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?', v) for v in supported_engines)
            assert dsh_version in supported_engines, dsh_version
            installed = subprocess.run(['node', str(cli), 'plugin', '--profile', 'packed-native', 'add', archive],
                                       cwd=ROOT, env=install_env, capture_output=True, text=True, timeout=300)
            assert installed.returncode == 0, installed.stdout + installed.stderr
            packed_fact = 'Synthetic Project Iris uses PostgreSQL PITR.'
            packed_env = {**env,
                          'QM_DSH_BUNDLE_PROFILE': str(tmp_path / 'packed-home/profiles/packed-native'),
                          'QM_DSH_CAPTURE_FACT': packed_fact, 'NODE_EXTRA_CA_CERTS': str(cert)}
            # Package install sees no Owner/Cloud credentials; only the isolated
            # Host process receives the explicitly provisioned synthetic grant
            # and the model credential required for this cloud acceptance.
            combined = subprocess.run(['node', '--test', '--test-name-pattern=packed Bundle runs',
                                      'tests/dsh_native_e2e/agent-loop.test.mjs'], cwd=ROOT, env=packed_env,
                                     capture_output=True, text=True, timeout=240)
            diagnostics = _redact_diagnostics(combined.stdout + combined.stderr, [cloud_key, *token.values()])
            assert combined.returncode == 0, diagnostics
            bundle_metrics = {}
            for line in combined.stdout.splitlines():
                candidate = line.removeprefix('# ')
                if candidate.startswith('{'):
                    metrics = json.loads(candidate)
                    if 'bundle_model_calls' in metrics:
                        bundle_metrics = metrics
            combined_rows = asyncio.run(call('mcp', 'qdrant_memory_search', {'query': 'Iris'}))['memories']
            packed_rows = [row for row in combined_rows
                           if row.get('created_by_device') == 'dsh'
                           and _normalize_fixture_fact(row['text']) == _normalize_fixture_fact(packed_fact)]
            assert len(packed_rows) == 1
            packed_capture_fact = packed_rows[0]['text']
            assert client.retrieve(collection, [packed_rows[0]['id']])[0].payload['text'] == packed_capture_fact
            report = {'model': os.environ['SOAK_LLM_MODEL'] if os.environ.get('QM_DSH_CLOUD') == '1' else 'deterministic',
                      'embedding': 'deterministic-3d',
                      'dsh_process_seconds': round(dsh_seconds, 3),
                      'runtime_version': version('hermes-plugin-qdrant-memory'), 'dsh_version': dsh_version,
                      'qdrant_client_version': version('qdrant-client'),
                      'commit_sha': os.environ.get('GITHUB_SHA', 'local checkout'),
                      'model_metrics': model_metrics,
                      'bundle_model_metrics': bundle_metrics,
                      'model_calls': model_metrics.get('model_calls', 0) + bundle_metrics.get('bundle_model_calls', 0),
                      'packed_unified_bundle': 'PASS',
                      'scope': 'synthetic-alice/project/iris', 'memory_id': captured[0]['id'],
                      'directions': {'DSH->MCP': 'PASS', 'MCP->DSH': 'PASS',
                                     'Hermes->DSH': 'NOT RUN', 'DSH->Pi': 'PASS (two fresh processes)', 'Codex->DSH': 'NOT RUN'}}
            print(json.dumps(report))
            if os.environ.get('QDRANT_DSH_EVIDENCE'):
                Path(os.environ['QDRANT_DSH_EVIDENCE']).write_text(json.dumps(report, indent=2) + '\n')
    finally:
        if server:
            server.should_exit = True
        if thread:
            thread.join(timeout=10)
            assert not thread.is_alive()
        client.delete_collection(collection)
        rt.ledger.close()
        rt.store.close()
        lease.close()
