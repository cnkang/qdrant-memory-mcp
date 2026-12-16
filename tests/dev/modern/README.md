# Isolated stdio candidate (development only)

The released Runtime does not provide this entry point. This private, empty
project supplies the higher dependency floors for **one disposable environment**.
It does not change the Hermes plugin, the published MCP installer, managed
launchers or Registry. Do not install this profile into a Hermes environment.

From the MCP repository root, use a **reviewed local Runtime wheel** built from
a recorded commit with `qdrant_memory.modern_mcp` and the version expected by
the MCP source pin. If either requirement is missing, stop. Use the wheel path
directly, not `--find-links`: PyPI can have a different wheel of the same version.

```sh
# Set DIST_TEST_MODERN_RUNTIME_WHEEL to the absolute path of that wheel.
: "${DIST_TEST_MODERN_RUNTIME_WHEEL:?reviewed Runtime wheel required}"
export DIST_TEST_MODERN_RUNTIME_WHEEL
envdir="$(mktemp -d)"
python3.11 -m venv "$envdir/venv"
py="$envdir/venv/bin/python"
"$py" -m pip install . 'tests/dev/modern[modern]' "$DIST_TEST_MODERN_RUNTIME_WHEEL" 'pytest>=8,<10'
"$py" -m pip check
"$py" -m pytest -q tests/dev/modern_acceptance.py
```

The explicit test verifies pip's installed wheel SHA-256 against the supplied
file, then uses the sandbox's synthetic embedding server and disposable profile.
The harness launches the venv Python with
`-I -m qdrant_memory.modern_mcp --home <disposable-profile> mcp`.
The ordinary launcher still initializes the profile and runs operator retry.
A bare console script would not set Python's isolated mode. No production
profile, automatic fallback or user-facing launcher is involved.

This tests SDK 2.x stdio interoperability, not host certification or removal of
legacy HTTPX from the dependency graph. Keep the existing release gates.
