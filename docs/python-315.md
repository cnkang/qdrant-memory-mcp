# Python 3.15 qualification

The published MCP 0.4.0 distribution is a metadata-only package pinned to the
public Runtime `hermes-plugin-qdrant-memory[mcp]==0.8.0`. Python 3.11 remains
the minimum supported version. The dated qualification below used MCP 0.3.7
and Runtime 0.7.3.

## Qualification evidence (2026-12-16)

- Baseline main: `052c4cf3951aa7fe9e3279454235dee9b29573dc`.
- Fresh macOS arm64 Python 3.15.3 environment installed editable
  `qdrant-memory-mcp==0.3.7[dev]`, which resolved Runtime `0.7.3` and
  `mcp 2.3.0`; `mcp 1.30.0` is also installable with the published Runtime
  pin.
- Distribution metadata build succeeded: `python -m build` produced
  `qdrant_memory_mcp-0.3.7-py3-none-any.whl` and `.tar.gz`;
  `twine check --strict dist/*` passed.
- On 3.15:
  - `tests/test_distribution.py` plus `tests/test_protocol.py`: **9 passed**.
  - `tests/test_protocol.py`, `tests/test_package_boundaries.py`,
    `tests/test_runtime_source.py`, `tests/test_release_versions.py`:
    **41 passed, 1 skipped** (the skip is the existing platform-specific
    non-UTF-8 ref fixture).
- MCP SDK 1.x and 2.x protocol paths were qualified through the Runtime on
  Python 3.15 (see Runtime `docs/python-315.md`); the distribution's
  metadata-only tests use the same public Runtime pin.

## CI changes

- `ci.yml` keeps all 12 existing required Python 3.11/3.14 × OS × SDK check
  names so the current `protect-main` ruleset remains valid. Python 3.15
  Linux × SDK 1.x/2.x jobs are added as include entries. Because the current
  ruleset does not list the new 3.15 contexts, an operator must add them to
  the ruleset (after reviewing a green run) to make them blocking; this
  change does **not** modify branch protection.
- macOS distribution matrix entries are policy-controlled by the trusted-base
  `.github/scripts/ci_platform_scope.py`: an ordinary or documentation PR
  skips the macOS matrix entries (reported as policy-skipped); a
  native-sensitive PR runs one representative Python 3.11 / SDK 2.x macOS
  install; a `workflow_dispatch` with `full_native_qualification=true` (plus
  `cold_setup=true` for the cross-harness cold-setup acceptance) or a `main`
  push runs the full existing native matrix. Linux and Windows generic
  matrices remain on Linux/Windows as before.
- `scope` is not a required context by itself, so the distribution job has a
  fail-closed first step: if `scope` did not succeed, every distribution job
  runs and fails instead of being skipped (a skipped required check must not
  silently satisfy protection). The `main` push full matrix continues to
  provide exact-commit release-gate evidence.

## Remaining blockers

- `[local]` embeddings on Python 3.15 wait for `onnxruntime` `cp315` wheels;
  the distribution's pinned Runtime does not disable or switch the optional
  local extra.
- Hermes Native Provider 3.15 acceptance waits for upstream
  `hermes-agent` to widen `requires-python = ">=3.11,<3.15"`.
- Python 3.15t is blocked by `grpcio` lacking `cp315t` wheels; no
  free-threaded support claim is made.
- Python 3.15 does not resolve the inherited HTTPX security release blocker.
