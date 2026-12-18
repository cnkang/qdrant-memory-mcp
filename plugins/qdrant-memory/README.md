# Qdrant Memory for Codex

**One Memory. Multiple Agents. No Lock-in.**

Use local durable Qdrant memory without surrendering ownership of your data.
Search, add, update and delete explicitly. Import approved Codex native semantic
memories and leave with readable, checksummed JSON/Markdown. Handoff is pending
until the native client actually adopts the facts; no unsupported native writes.

## Install from the GitHub-backed Codex marketplace

Marketplace: **Kang's plugins** (`cnkang`). Plugin: **Qdrant Memory for Codex**.

### Published catalog: plugin 0.1.4

The `cnkang` catalog currently installs **0.1.4**, which uses MCP **0.3.7**
and Runtime **0.7.3**. Registering a local checkout of the staged repository
also follows that catalog pin; it does not install 0.1.5.

```sh
codex plugin marketplace add cnkang/qdrant-memory-mcp --ref main
codex plugin add qdrant-memory@cnkang
codex plugin list
```

Confirm that 0.1.4 is installed. Run its **setup** skill or follow the
[pinned 0.1.4 guide](https://github.com/cnkang/qdrant-memory-mcp/blob/33ae09d4ad4c24b69720f86d59d5e4a2d0818f4c/plugins/qdrant-memory/README.md).
Do not use the candidate requirements below with the 0.1.4 launcher.

### Unpublished candidate: plugin 0.1.5

MCP **0.4.0** and Runtime **0.8.0** are available from public PyPI. The
candidate plugin **0.1.5** is not published in the catalog yet. It embeds
Skill 0.4.10 at immutable Git commit `85f50ff8a880538031f27cab42c9976f571f9b2b`,
not a standalone Skill release. Runtime limits first-party HTTP responses,
but standard HTTPX remains installed under the [0.1.5 risk exception](#httpx-risk-accepted-for-015-only).

To test 0.1.5, start a fresh shell in the root of a clean Git checkout of a
reviewed [PR #167](https://github.com/cnkang/qdrant-memory-mcp/pull/167) commit.
Use the same temporary candidate catalog as CI, not the repository root
catalog. The preview uses separate Codex, Runtime and profile directories:

```sh
preview="$(mktemp -d "$HOME/.qdrant-memory-codex-preview.XXXXXX")"
export CODEX_HOME="$preview/codex"
export QDRANT_MEMORY_CODEX_ROOT="$preview/qdrant"
unset QDRANT_MEMORY_CODEX_PROFILE QDRANT_MEMORY_CODEX_EXECUTABLE QDRANT_MEMORY_CODEX_PYTHON
unset QDRANT_MEMORY_CODEX_OWNER_URL QDRANT_MEMORY_SHARED_TOKEN
mkdir -m 700 "$CODEX_HOME"
market="$(python3 - "$preview" <<'PYCODE'
from pathlib import Path
import sys
from scripts.codex_account_acceptance import prepare_source_marketplace

print(prepare_source_marketplace(Path(sys.argv[1])))
PYCODE
)"
codex plugin marketplace add "$market"
installed="$(codex plugin add qdrant-memory@cnkang --json)" &&
  candidate_dir="$(printf '%s\n' "$installed" | python3 -c '
import json
import sys
plugin = json.load(sys.stdin)
if plugin.get("version") != "0.1.5":
    sys.exit("Expected candidate 0.1.5; stop before installing dependencies.")
print(plugin["installedPath"])
')" &&
  cd "$candidate_dir"
```

Proceed only after the version check passes. In the preview shell, run the
candidate's **setup** skill or the commands below after approving the download.
The requirements install the exact public packages without a Runtime source
build. Use Node 20+, uv and Python 3.11; the local CPU extra cannot yet be
installed on Python 3.15. `release.json` records the source pins, and
`VERIFICATION.md` is relative to the plugin ZIP root.

```sh
root="${QDRANT_MEMORY_CODEX_ROOT:?Complete the candidate installation above first}"
uv venv --python 3.11 "$root/runtime"
uv pip install --python "$root/runtime/bin/python" -r requirements.txt
"$root/runtime/bin/qdrant-memory" setup \
  --profile "$root/profile" --embedding-provider fastembed \
  --agent-id codex --model-cache-dir "$root/models"
node launcher.mjs doctor
```

After each plugin update, rerun the pinned `uv pip install` command above before
reconnecting. The launcher checks the installed MCP distribution version against
`release.json` and stops if it is stale; it never installs or upgrades packages
during launch.

Run these commands from this plugin directory; on Windows use the environment's
`Scripts/python.exe` and `Scripts/qdrant-memory.exe`. Approve approximately 252 MB
for the pinned model download. Cache verification is offline thereafter. CPU
inputs above 128 tokens are rejected explicitly. No model/service cloud fallback.
Native migration sections may require manual semantic shortening before import;
never alter the original Codex source to make a test pass.

For other providers select `--embedding-provider ollama` or `openai-compatible`
and supply explicit model, dimensions, base URL and key **environment variable
name** using Runtime's actual `setup --help`. Keep keys in the operator environment.
Run `doctor` and verify embeddings. Model changes need a new collection/profile,
resumable re-embedding, verification and approved client switch; retain the old one.
Large CPU sections fail rather than silently truncate.

Default paths are under `~/.qdrant-memory/codex`. Trusted host environment can
override `QDRANT_MEMORY_CODEX_ROOT`, `QDRANT_MEMORY_CODEX_PROFILE`,
`QDRANT_MEMORY_CODEX_EXECUTABLE`, and `QDRANT_MEMORY_CODEX_PYTHON` using
absolute paths. The Python interpreter defaults to the executable's
virtual environment. When setting `QDRANT_MEMORY_CODEX_PYTHON`, select the
interpreter for the environment that contains the `qdrant-memory` entrypoint;
mismatched paths are rejected. Set overrides in the actual Codex host
environment, then restart/reconnect the plugin.
For concurrent agents use the authorized Runtime Shared Owner via
`QDRANT_MEMORY_CODEX_OWNER_URL` and `QDRANT_MEMORY_SHARED_TOKEN`. This chooses
`shared-mcp` instead of opening private storage. Never point independent ledgers
at one live collection or change Hermes settings to make Codex work.

## Import, backup and exit

```sh
qdrant-memory codex --codex-home /canonical/approved-codex-home inspect
qdrant-memory --home /canonical/profile codex --codex-home /canonical/approved-codex-home migrate --dry-run
# Review source preview, hashes, skipped sections, target scope, then approve:
qdrant-memory --home /canonical/profile codex --codex-home /canonical/approved-codex-home migrate --confirm --verify
qdrant-memory --home /canonical/profile codex --codex-home /canonical/approved-codex-home migrate --confirm --resume --retry-failed --verify
qdrant-memory --home /canonical/profile codex export --output ./new-handoff --confirm
qdrant-memory codex verify --output ./new-handoff
```

Read-only v1/v2 imports retain source provenance and deterministic IDs. Code,
likely credentials, raw chats and supporting logs are excluded. Review sensitive
content manually; pattern detection is not a complete privacy classifier. Use
`--source-version v1` or `v2` to narrow sources. Unknown layouts are reported;
repeat `--heading 'Exact Topic'` to select source topics/categories, including
project-named headings, while retaining the profile's fixed destination scope.
Configuration flags do not establish effective per-client memory enablement.
Output paths must be inside the invocation directory. Existing bundles cannot
be overwritten. Handoff creation uses anchored directory descriptors on POSIX
and checked native handles with private ACLs on Windows. Unsupported filesystems
and Windows network/reparse paths are refused. Standard Runtime JSON export/import stays available for other
harnesses; new native adapters should use their documented interfaces.

To return to Codex native memory, verify the bundle, review facts, enable native
memory and ask the actual client to remember approved facts. Recheck in a new
chat. This may use that client's model processing path; approve private content
first. Native bulk import is not provided. Status remains HANDOFF_PENDING.
AGENTS.md is not native memory. Keep Qdrant until adoption is confirmed.

Disable the plugin in Codex settings, or remove its cache:

```sh
codex plugin remove qdrant-memory@cnkang
```

Uninstall never deletes Qdrant, native data, model cache or exports. Roll back by
reinstalling the previous exact plugin commit and selecting the retained profile;
do not reset the collection. JSON/Markdown remains readable without any plugin.

## HTTPX risk accepted for 0.1.5 only

The maintainer approved a one-time exception on 2026-12-18 for portable plugin
0.1.5 in the `cnkang` Git marketplace, using public MCP 0.4.0 and Runtime 0.8.0.
It covers [SNYK-PYTHON-HTTPX-23352778 / CVE-2026-142228](https://security.snyk.io/vuln/SNYK-PYTHON-HTTPX-23352778)
for standard HTTPX 0.29.0 as resolved in qualification. The [verification record](https://github.com/cnkang/qdrant-memory-mcp/blob/main/docs/codex-plugin-verification.md#portable-015-httpx-release-decision)
describes the dependency paths and what Runtime does and does not protect.
This is a release decision, not a patched dependency or a waived CI check.

## Release status and privacy

See the repository's `docs/codex-plugin-verification.md` for executed evidence
and remaining gates. Local processing is the default. Cloud Qdrant/embeddings
require explicit configuration and consent. No telemetry or automatic capture
is added. Report vulnerabilities privately through the repository security
contact, not in an issue containing private memory or credentials.

The `cnkang` Codex marketplace installs this plugin from this public GitHub
repository. The OpenAI public directory is a separate submission; this local
stdio package has not been submitted there.
