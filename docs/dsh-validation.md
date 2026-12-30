# Cross-harness validation

Validation is separated into protocol tests, real dependency/model preparation,
and actual desktop conversations. No synthetic model fixture is described as a
real model/GUI acceptance result.

## DSH support (2026-12-27)

The [published Bundle 0.2.0-rc.10](https://github.com/cnkang/qdrant-memory-mcp/releases/tag/dsh-bundle-v0.2.0-rc.10)
supports DSH `0.3.0-rc.3` and `0.3.0-rc.4`, with Launcher `0.1.0-rc.18` and
Runtime `0.8.1`. Both host versions passed isolated installation, storage-mode,
rollback and removal checks. Protected Cloud and Desktop GUI verification remain
pending. DSH `0.3.0-rc.5`, `0.4.0-rc.1` and `0.4.0-alpha.3` are outside
`0.2.0-rc.10`'s declared range. Unpublished source candidate `0.2.0-rc.11`
adds exact `0.4.0-rc.1` only; as of 2026-12-30, live npm `@deepseek-ai/dsh`
`latest`/`next` (`0.4.0-rc.2`) and `alpha` (`0.4.1-alpha.1`) remain outside
both declared ranges. The dated records below retain their original results.

Earlier baseline checks: 94 Python distribution tests, 22 Node tests and two explicit
official DSH integration tests passed. WorkBuddy's deterministic connector build,
wheel/sdist build, metadata checks, Ruff and workflow lint also passed.

<a id="dsh-support-policy-2026-12-15"></a>

## DSH support policy (2026-12-16)
Neither the npm `latest` nor `next` tag defines support. The
[published Bundle 0.2.0-rc.8](https://github.com/cnkang/qdrant-memory-mcp/releases/tag/dsh-bundle-v0.2.0-rc.8)
supports **DSH `0.3.0-rc.3` and `0.3.0-rc.4`**. Its published status does
not clear the [known dependency risks](dsh-native/release-readiness.md).
A newer DSH version is added only after it
passes the real host contract tests below; a version string or allowlist is
not evidence. DSH 0.2.x (including `0.2.2-rc.5`) and the superseded
`0.3.0-rc.1` and `0.3.0-rc.2` are not supported.
Local rc.3 acceptance on macOS arm64, Node 24.22.3, with the official
packages from the exact test locks:
- 49 Native lifecycle contract fixtures and 19 real AgentLoop, Provider and
  durable Session tests (`tests/dsh_native_e2e/agent-loop.test.mjs`).
- `validate:host`: install, compose with the three default-off switches, and
  remove in a disposable DSH profile.
- `tests/dsh_acceptance.py`: official MCP client lifecycle, Office ZIP checks,
  overlay composition, and the official `dsh plugin add` of the packed Bundle,
  its composed config, rollback and removal. All five passed with pnpm
  11.28.5 and again with 12.14.0.
- `tests/cross_client_e2e/acceptance.py`: installed Bundle, real DSH AgentLoop,
  HTTPS Owner, Python Runtime 0.7.3, Qdrant Client and Docker Qdrant 1.20.0.
  The packed test checked that the four MCP tool names were registered,
  exercised Native capture through AgentLoop, and called the Native Runtime
  bridge directly for recall. The separate Python MCP client connected
  directly to the HTTPS Owner endpoint, not through the Bundle. DSH ↔ MCP,
  DSH → Pi in two fresh processes, and principal isolation passed. The
  packaged launcher path was not tested. Model and embedding responses were
  deterministic fixtures; this is not GUI, cloud-model, registry or security
  acceptance.
Fail-closed behavior on other hosts:
- `engines.dsh` is the exact version `0.3.0-rc.3`. The official DSH plugin
  manager refuses `dsh plugin add` on any other version ("installation
  rejected: ... is incompatible with dsh <version>: requirements
  {"engines.dsh":"0.3.0-rc.3"}") and leaves the profile unchanged. If the host
  changes after installation, DSH skips the Bundle at startup with the same
  message. Verified on the previous DSH `0.3.0-rc.2` host. DSH lets
  a user grant an exact-version exemption with `dsh plugin allow-version`; that
  is an explicit risk acceptance and is not a supported configuration.
- The overlay setup checks `dsh --version` and stops before any change on any
  other version.
- The floating `next` probe installs the Bundle when `next` equals the pin and
  otherwise requires the fail-closed rejection, so a green probe on a newer
  `next` means "rejected safely", not "supported".
<a id="dsh-030-rc4-qualification"></a>

## DSH rc.4 compatibility in published Bundles

The published Bundle `0.2.0-rc.10` enables exactly DSH `0.3.0-rc.3` or
`0.3.0-rc.4`, without enabling untested later prereleases. The earlier published npm
Bundle `0.2.0-rc.8` supports those same two host versions. The earlier
published `0.2.0-rc.7` archive continues to require exactly rc.3; this is not
a recommendation to override its engine requirement. The fixed packed-Host
tests run on both versions from committed, CI-only npm locks. The rc.4 lock
uses the same official CLI tarball with fixture-only overrides, including MCP
Server 2.3.0 and tar 8.1.8. The separate floating probe does not use this lock
and still reports upstream advisories. Neither fixture changes the Bundle's
shipped dependency pins, the Launcher version, or a user's DSH installation.

## DSH 0.3.0-rc.4 qualification (2026-12-18)

Historical probe: this initial rc.4 check failed. Later rc.4 qualification
allowed Bundles rc.8 and rc.10 to support rc.4; see the current support section above.

**Not supported at the time of this probe.** The official npm `next` moved to `0.3.0-rc.4` for DSH and
its named MCP Client and filesystem Skill provider. The
[GitHub probe](https://github.com/cnkang/qdrant-memory-mcp/actions/runs/50076689868/job/154386164120)
stopped at npm audit before host acceptance. Six high-severity package
findings include affected parent packages. The two underlying paths in that
run's resolved lock were:

- `dsh-cua-mcp` → `@modelcontextprotocol/server` `2.2.0`.
- `dsh-base` → `dsh-upstream-skills` → `tar` `7.5.24`.

A Linux x64 replay (Node `24.24.0`) used this exact lock (SHA-256
`853c75077e1d790f2da04de22d87b7f17c6eecd2afd5a8509342abc57070f117`),
`npm ci --ignore-scripts`, and MCP source commit
`5e76ed098ed99b2e5206c413b65c61e57a792653`, with no new dependency overrides.
It ran with synthetic data, no access to user profiles or credentials, and no
external network. The real DSH CLI composed the public MCP 0.3.7 overlay as one
stdio route. These source-level test results are separate from its audit:

- `node --test integrations/dsh/native/test/native.test.js`: 49 passed.
- `node --test tests/dsh_native_e2e/agent-loop.test.mjs`: 19 passed.
- `node --test tests/test_dsh_bundle_modes.mjs`: 12 passed.
- Three real DSH Client and overlay tests passed with public MCP 0.3.7 /
  Runtime 0.7.3, including four-tool CRUD and fresh-process persistence.
- DSH rc.4 rejected the unpacked, hash-verified public Bundle rc.7 in the
  official Plugin Manager before installation. The synthetic profile manifest
  and existing data did not change.

The replay did not certify an installable rc.4 Bundle, Cloud, or Desktop.
Keep the rc.3 production pins. A newer Host requires an acceptable published
installed dependency graph and fresh packed install, upgrade and rollback
acceptance. Do not suppress the floating probe failure or substitute the
isolated replay for the release gate.

### Attribute advisories to the affected release

The floating `DSH next compatibility` probe retains its findings and can reject
a preview Host. It is not an input to the [exact-main release gate](../scripts/check_release_gate.py).
The fixed supported-Host Native and cross-client workflows remain required.
The Python MCP distribution installs its Python Runtime, and the managed
Launcher provisions its own Python environment: neither installs DSH.

Compare the exact Host by itself, the Bundle's dependency graph without the
Host, and the resulting installed profile. For this rc.4 investigation, two
fresh metadata-only npm resolutions without overrides omitted `tar` and MCP
Server: the published rc.7 Bundle alone and an unshipped manifest selecting
the matching rc.4 companion packages only. Both resolved MCP **Client**
`2.2.0` through the Bundle's own `dsh-mcp-client` dependency. The Legacy route
also explicitly starts the pinned Launcher and inherits its dependency risks.
A test-workspace override is not evidence that either public graph is fixed.

Keep Host-only findings visible without holding an artifact whose shipped
graph and supported execution paths are unaffected. If the artifact brings a
dependency in or enables an affected route, assess it under that artifact's
security gate. When attribution is uncertain, hold the affected integration
until the installed-graph comparison and route checks resolve it. Qualify a
new supported Host separately; do not treat passing synthetic behavior or a
previous release's approval as approval for a different release.

## Historical records (not current support)
The sections below are dated records, not the current host policy.
## DSH 0.3 preview CI dependencies (2026-12-13)

The floating `next` probe resolved DSH 0.3.0-rc.1. Its upstream dependency
tree included MCP Server 2.2.0 and tar 7.5.24, producing six high-severity
audit entries (two affected dependencies, four dependent packages).
The isolated test harness overrides only those two paths for this exact
preview: MCP Server 2.3.0 and tar 8.1.8. The existing audit still fails
on unapproved advisories. These overrides do not patch a user's installed
DSH distribution or declare the preview supported.

On 2026-12-14 `next` moved to 0.3.0-rc.2 (`latest` stayed 0.3.0-rc.1). Its
`dsh-cua-mcp` still pins MCP Server 2.2.0 and its `dsh-upstream-skills` still
requires tar `^7.5.22`, so the probe again reported the same six high entries.
The same two overrides are added for exactly 0.3.0-rc.2; with them the
resolved graph audits with zero advisories. A later `next` fails the probe
again until it is reviewed.
On 2026-12-15 the rc.1 overrides were removed with rc.1 support; only the
rc.2 overrides remain.

## DSH dependency update (2026-10-17)

The official `next` release [0.2.1-rc.2](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.2.1-rc.2)
passed all three real local acceptance tests: MCP Client lifecycle/CRUD/restart,
CLI overlay preservation, and packed Bundle installation/composition/removal.
The CLI, MCP Client and filesystem Skill provider are pinned together at that
version. The original validation used the OAuth advisory fix `2.2.0`.
The Bundle peer range retains the old RC line and explicitly admits the new RC line.
The old range does not include the new npm prerelease line.

The Desktop GUI evidence below remains for 0.2.0-rc.2. This update does not claim
new GUI acceptance. The independent floating `next` CI probe complements the
committed exact-version release gate. See [dependency maintenance](ci.md).

The updated distribution suite passed 141 tests. Ruff, actionlint, clean npm
installation, wheel/sdist builds and strict metadata checks also passed locally.

## Native lifecycle adapter preview (2026-11-08)

At that time the public DSH release was [`0.2.2-rc.1`](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.2.2-rc.1),
published from tag commit `66491b05e3f05ad35bcdd4f6cd7ed26041d9e3db`. The
source checkout used for API verification is at merge commit
`fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159`. The npm `latest` and `next` tags
for `@deepseek-ai/dsh` both resolve to `0.2.2-rc.1`; its declared Node minimum
is `24.9.0`. The native adapter pins `@deepseek-ai/dsh-llm@0.2.2-rc.1`,
`@deepseek-ai/cordis@4.1.0`, and `@deepseek-ai/schemastery@3.19.0` exactly.

| Path | DSH line | Runtime requirement | Status |
| --- | --- | --- | --- |
| Published MCP Bundle and Python overlay | Existing exact tests remain on `0.2.1-rc.2` | Published MCP/Runtime interfaces | Supported path; unchanged |
| Native lifecycle adapter source | `0.2.2-rc.1`, Node `>=24.9.0` | Versioned `qdrant-memory/extraction-v1` Owner candidate events | Runtime 0.6.1 published; adapter npm package is private; real-host and GUI evidence remains unverified |
| DSH Core | Upstream release commit above | No changes | Not modified |

`integrations/dsh/package.json` and `cross-harness.yml` retain the legacy RC
lane. `integrations/dsh/native/package.json` and
[`dsh-native.yml`](../.github/workflows/dsh-native.yml) pin the current RC lane
and exercise Linux x64, macOS 15 arm64, and Windows x64. The native package's
unit fixtures validate event filtering, candidate bounds, default-off config,
fork and subagent exclusion, and untrusted-memory formatting. Those tests do
not use a live model, Owner, or GUI. Published Runtime support and
real-model/desktop acceptance remain unverified; the native package has not
been published.

As of 2026-11-08, local evidence is 25/25 native unit fixtures on Node
24.22.1, 22/22 Runtime Owner lifecycle tests, and 5/5 MCP cross-harness contract
tests. The exact Node 24.9.0/pnpm 11.28.5 profile install/config/remove result is
Linux x64 only; macOS 15 arm64 and Windows x64 ran Node 24 (latest 24.x), not
the exact patch floor. See
[run 42484265301](https://github.com/cnkang/qdrant-memory-mcp/actions/runs/42484265301).
The floating `next` probe and legacy cross-harness lane also passed. See the
bilingual [native validation report](dsh-native/validation.md) and
[中文验证报告](dsh-native/validation.zh-CN.md) for coverage limits and release
blockers. The native source is merged, but the npm package and Runtime 0.6.1
remain unpublished; the native preview is not release-ready.

## Local automated coverage (2026-12-02)

On 2026-12-02 the test lock used a temporary MCP Client `2.3.0` override for the cross-origin redirect fix.
Core also resolved to `2.3.0`. The three official DSH packages were then pinned
to `0.2.1-rc.2`; the current pin is in [DSH support policy](#dsh-support-policy-2026-12-16).
The override affects development tests. It does not add dependencies to the configuration-only Bundle.

A separate Office dependency override selects `fflate 0.8.3` for `@deepseek-ai/libreoffice-kit`.
The same harness also overrides `cross-spawn 7.1.2` and `ws 8.23.1` for transitive advisories.
Clean installation and `npm audit` reported zero vulnerabilities on 2026-12-02 (UTC+8).
The Office parser passed a ZIP roundtrip with Unicode text and binary data.
It also rejected a malformed ZIP64 archive within the test timeout.
See [dependency maintenance](ci.md) for the advisories and removal conditions.

| Layer | Verified behavior |
| --- | --- |
| Existing Python MCP | Four schemas, CRUD, fixed scope, WriterLease, redaction, restart/recovery and protocol-only stdout |
| Node bridge | Exact Runtime schema parity. Cold handshake while preparation is pending. No queued writes. Installed-Python CRUD/restart and writer exclusion |
| Provisioning | Verified bootstrap/archive, hash-locked Python dependencies/build tools, private paths, credential isolation and independent host profiles |
| Real CPU preparation | Fresh private Python and Runtime installation, verified CPU model, both host profiles, real inference, fresh-process save/search/update/delete |
| Public npm launcher | The exact connector command and the exact DSH command run through `npx` against the published `0.1.0-rc.1` package: cold handshake within the connector timeout, a clean unprepared probe (no downloads, no lock, no fake success), background preparation, refused-but-not-replayed writes, CRUD and fresh-process persistence on Linux, macOS and Windows. The pinned `0.1.0-rc.2` re-ran the same acceptance after its publication and passed on all three platforms (2026-10-16) |
| Launcher distribution | At the `0.1.0-rc.1` and `0.1.0-rc.2` releases, a clean `npm pack` of `integrations/managed/` reproduced the published tarball integrity, and the release workflow refuses unpublished pins |
| DSH 0.2.1-rc.2 official client | Real Cordis plugin activation/disposal, temporary probe, four tool registration/schema/rendering, error propagation, pre-cancelled request, child crash/reconnect and fresh-process persistence |
| DSH official CLI | Overlay composition preserves the selected user's patch and unrelated profile patch |
| DSH Bundle install | Real `dsh plugin` install of the packed Bundle tarball into a disposable profile. The layer composes and removes cleanly |
| DSH Skill provider | Canonical Skill discovery/loading by the actual filesystem provider |
| WorkBuddy packaging | Canonical Skill 0.2.6 at exact commit, deterministic ZIP/checksum and existing publication guards |
| Hermes native source | 431 passed, 6 skipped: native lifecycle/defaults/models, scope, ownership, ledger/recovery and standalone MCP. External-service/real-model skips remain separate gates |
| OpenCode 2.0.24 | Real isolated CLI registration, API connection and connected status |
| Pi 1.1.0 | Real isolated CLI four-tool discovery. 14 SDK Skill discovery/reference/read-loop tests use a scripted local model transport |

The first managed CPU run completed both-host acceptance in 276 seconds. The
hash-locked rerun, using a fresh program environment and retained verified model
cache, completed in 219 seconds. These macOS Apple Silicon measurements are
examples, not a startup-time promise for other networks/platforms.
The subsequent fresh-root run that interrupted/resumed installation completed in
268 seconds and passed both-host persistence.

DSH client tests use the official package and real stdio processes. A fixture
tool registry provides an observation seam. Those tests do not exercise the
whole AgentLoop or every permission policy. Pre-cancellation is tested.

Cancellation of a dispatched durable write can have an uncertain outcome. The
caller must check the exact operation and its ID before any repeat. Do not
repeat an uncertain write unless a repeat is safe for that operation. No write replay is added by the adapter.

The real cold-install CI also aborts preparation immediately before Runtime
installation, then resumes the same partial environment. A completion marker is
required before any MCP backend can execute. Interrupted preparation cannot be
mistaken for an installed Runtime.
The same CI test leaves truncated legacy installation metadata and stale temporary
files. It then verifies that preparation restores the exact dependency snapshot
and completes installation before backend startup. Unit tests also inject a partial
write followed by a disk-full error and verify that a later retry succeeds.

The earlier extension-contract inspection checked official DSH master
`86a402200d95fecef4529d969836f1fe13c6cb0d` and the published `next` packages
0.2.0-rc.2. At that inspection, master declared the 0.2.1 alpha line and no
stable GitHub Release was available. That inspection is historical. The dated updates
above record the package baseline at each date. Tests pin exact npm versions rather than moving master or
the unsynchronized npm `latest` tags.

## Desktop acceptance

WorkBuddy 5.8.2 connected a custom managed-launcher source entry, discovered all
four tools and created an isolated WorkBuddy profile automatically. Its actual
model saved and searched Chinese/English synthetic facts. A fresh conversation,
without the earlier transcript, retrieved the facts and used them to answer the
requested weekdays. Full WorkBuddy quit released the launcher process.

After relaunch, preparation was explicitly repaired/reconnected during a dependency
environment change. Actual GUI searches confirmed the same records and IDs.
Exact-ID update/delete and subsequent searches then passed. This is a
restart/recovery result, not an uninterrupted cold-install UX certification.

The GUI used an explicitly selected existing Node executable
and shared pre-provisioned program/model files. This is not marketplace ZIP
import, managed-Node provisioning or a clean-machine one-click certification.

DeepSeek Harness Desktop 0.2.0-rc.2 installed a local configuration-only Bundle
through its Plugin Manager and activated the official MCP client. The actual
model saved/searched two synthetic facts. A fresh session retrieved and used
them without the previous transcript. Exact-ID update preserved the first ID,
and exact-ID deletion removed the second from subsequent search. After a verified
full desktop exit, backend diagnostics could reopen storage successfully.

After relaunch, a new session loaded the canonical Skill through DSH's standard Skill
tool, recalled the updated record and continued to exclude the deleted ID.

The test used
the prepared CPU Runtime and a dedicated DSH profile. No DSH core changes were
needed. Remaining desktop lifecycle and platform cases are separate release gates.

Both temporary desktop connections were disabled after acceptance. Independent
CLI diagnostics and searches then reopened each profile and confirmed one
remaining synthetic record with the expected original ID and updated text. They
also confirmed normal ownership release. Private configuration, raw transcripts and test data
are excluded from Git and distribution archives.

## Continuous integration

[`cross-harness.yml`](../.github/workflows/cross-harness.yml) runs:

- Linux x64, Windows x64 and macOS Apple Silicon shared/WorkBuddy/DSH protocol tests.
- Exact npm DSH client/CLI/filesystem-provider packages from a lockfile.
- Real CPU preparation and both-host persistence on each native platform.
- Linux OpenCode/Pi CLI compatibility, shared/private scope and canonical Pi SDK Skill tests.

The integration jobs reject skipped or empty acceptance reports. Native cold
setup runs on push/PR. Manual dispatch can opt into it with `cold_setup`.
CI is reproducible evidence only after the exact commit's jobs finish. A queued
or pending workflow is not a passing result. Ordinary protocol tests use a
synthetic embedding HTTP fixture, with no cloud keys or user profiles.

## Remaining release gates

Launcher `0.1.0-rc.1` and the pinned `0.1.0-rc.2` (a Windows rename-retry
hardening for interrupted preparation) are public on npm. The release
workflow refuses unpublished pins. The Runtime wheel is public on PyPI. The
MCP distribution `v0.1.4` is published on PyPI and the MCP Registry, and its
GitHub Release carries the connector assets (2026-10-16). The DSH Bundle
0.1.1 is published on npm (2026-10-18), and its GitHub Release carries the
tagged tgz and checksum.

The remaining gates include marketplace review, import with managed Node in WorkBuddy, and a full restart on a clean machine.
They also include installer-crash recovery, dispatch-time cancellation, HMR/profile-switch cases, and production upgrade or rollback.
Cloud multi-writer sharing is not implemented. The published Runtime and
published DSH MCP paths do not automatically capture or prefetch conversation
turns. The separate native preview adds an opt-in source implementation, but it
is not usable with current published Runtime packages and is not release or
acceptance evidence.

Keep one active owner for embedded storage. Do not bypass locks or reuse Hermes
profiles implicitly. See [Hermes compatibility](hermes-compatibility.md),
[installation](dsh-integration.md) and [Python/Node decision](adr/0001-python-runtime-and-node-launcher.md).
