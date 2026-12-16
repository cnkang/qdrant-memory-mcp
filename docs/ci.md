# GitHub checks and dependency maintenance

Distribution CI tests the released Runtime version in fresh wheel and sdist environments.
It rejects skipped acceptance tests.
The separate `owner-lifecycle` job runs the Hermes-to-Pi lifecycle handoff test.
This job installs fixed Runtime, Hermes, and Pi versions.
It also rejects skipped tests.

On pull requests, the Copilot configuration and protocol regression runs against the
candidate wheel built by Distribution CI, with the deterministic embedding fixture
and a disposable embedded profile. It checks the native Copilot example against
`server.json`, then exercises MCP initialize, tool discovery, CRUD and restart
persistence through the SDK. It does not use Copilot credentials or claim a live
Copilot session. The release workflow's `Verify publicly installed package and
uvx protocol` step runs after PyPI publication and installs the exact release
version from PyPI; PR candidates do not need to exist on PyPI.

Distribution CI does not select `tests/test_native_pi_handoff.py`.
The test needs a Hermes host checkout and a Pi workspace.
The `owner-lifecycle` job supplies both inputs.
That job checks out Runtime `cc5cac025f5d18afb5c698b2b5db444e30fc240e`, the public 0.7.1 release source, which provides `remote-call` and `remote-event`.
Both jobs reject skipped tests.

- Distribution CI builds metadata-only artifacts.
  It tests installed MCP behavior on Linux, macOS, and Windows.
  Tests cover Python 3.11, 3.14 and Linux Python 3.15 with MCP Python SDK 1.x and 2.x.
  Publication also tests both SDK versions against wheel and sdist installations with the public Runtime release.
  The protected branch requires all 12 operating system, Python, and SDK combinations.
- On pushes to `main` and manual dispatch, the `Runtime candidate integration`
  jobs build the pinned commit in `runtime-candidate.json`. Pull requests never
  build that external source. Each job installs the reviewed local wheel by
  explicit path and verifies its SHA-256, since PyPI can carry the same version.
  The private profile tests the minimum pair (`httpx2==2.18.1`, `mcp==2.3.0`)
  and latest compatible pair (`httpx2>=2.18.1,<3`, `mcp>=2.3,<3`) separately.
  The modern stdio suite uses `python -I -m qdrant_memory.modern_mcp` with a
  disposable home. It covers protocol negotiation, scoped CRUD, restart,
  stdout and write recovery. Native Runtime metadata must retain HTTPX and
  SDK 1.x/2.x support. This is not a release or a security-scan exemption.
- The managed launcher keeps its published Runtime 0.7.3 locks, wheel hashes and
  `integrations/managed/tools.json` unchanged. Runtime `main` has a schema
  description difference in the search tool added after 0.7.3, so the candidate
  managed bridge fails its strict catalogue comparison until that file is
  resynchronised. Do that and regenerate immutable Runtime locks only when the
  next Runtime release is published; do not alter launcher `0.1.0-rc.15`
  metadata in place.
- Cross-harness integration runs the official DSH client with a temporary profile.
  It installs the packed Bundle through the real `dsh plugin` command.
  It runs the exact public `npx` launcher commands on Linux, macOS, and Windows.
  Tests cover the initial handshake, preparation, memory operations, and persistence.
- DSH native adapter runs the pinned `0.3.0-rc.2` native fixtures, installs and
  composes the plugin in a disposable profile, asserts the three default-off
  switches, removes it, and prints the pack file list on Linux, macOS, and Windows.
  It runs on every `main` push and is required by the tag release gate.
- DSH cross-client acceptance drives the real DSH AgentLoop and MCP surface
  against the TLS Owner and a disposable fixed-version Qdrant container on
  pull requests, pushes to `main` and `codex/**`, and manual dispatches. It
  requires executed, never skipped, acceptance tests and
  is required by the tag release gate. Workflow dispatches run in an isolated
  concurrency group, so a manual rerun cannot cancel the gated push run.
- Repository quality runs Ruff on release scripts and tests.
  It runs actionlint on every workflow, including shell steps.
  CI verifies the SHA256 digest of the actionlint archive.
  The same job runs zizmor 1.32.0, pinned to an exact version, and fails on any
  workflow finding.
  Five file-scoped exceptions cover pinned global CLIs and the `next` resolution
  probe; no rule is disabled globally.
  The job also runs gitleaks 8.30.1 over the commits that the event introduced,
  with redacted output and no artifact.
- CodeQL analyzes Python and GitHub Actions with `security-extended` queries
  on PRs, main pushes and every Monday. The paired init/analyze actions use the
  same immutable commit.
- Dependency review blocks PRs that introduce high or critical dependency
  vulnerabilities.
  It also rejects AGPL-3.0, GPL-2.0, GPL-3.0 and SSPL-1.0 dependencies.
  It uses read-only access and does not post PR comments.
- Dependabot checks pip manifests and GitHub Actions each Monday at 09:00
  Asia/Singapore, grouping updates by ecosystem.
  A seven-day cooldown keeps a just-published release out of the build.
  Updates remain reviewed PRs.
  There is no automatic merge or publication.
- OpenSSF Scorecard publishes a governance score on `main` pushes, weekly, and
  dispatches targeting `main`. The job's `GITHUB_TOKEN` is read-only
  (`contents: read`, `actions: read`); `id-token: write` separately allows it
  to request an OIDC token for publication.
  It never gates a pull request and creates no long-lived token.

Actions use immutable commit pins. Dependabot updates both occurrences of the
CodeQL action together. The repository enables Dependabot security updates, secret scanning,
and push protection. These checks require no additional service token.

## DSH dependency security and update channels

The reproducible cross-harness gate pins official DSH packages at
`0.3.0-rc.2`, the only supported DSH version. A temporary test-only override pins MCP Client to `2.3.0`, with Core `2.3.0`.
It fixes [cross-origin redirect leakage](https://github.com/advisories/GHSA-6prh-2h8m-c8cw).
The earlier [OAuth fix](https://github.com/advisories/GHSA-6qxp-vccf-f47h) remains included.
Remove the override after an upstream DSH update uses a fixed client, then rerun the actual client acceptance.
The lockfile test rejects affected versions, including nested copies.

The redirect advisory affects HTTP and OAuth. This repository's DSH acceptance uses unaffected stdio.
GitHub closes the alert only after the corrected lockfile reaches the default branch and is evaluated.
A feature branch push alone does not close it.

The separate `DSH next compatibility` workflow resolves the three official
packages from `next` weekly, manually, and when relevant integration sources
change. It runs the same acceptance tests for the real client, CLI, and Bundle.
It rejects skipped tests and high or critical advisories.
It retains the resolved dependency tree, generated lockfile, and audit report.
When `next` equals the Bundle's exact `engines.dsh` pin, the probe installs,
composes, rolls back and removes the Bundle. For any other `next` it requires
DSH's fail-closed rejection, so a green probe on a newer `next` proves only a
safe rejection, not installability. Release checks still use exact package versions.

To adopt a tested `next` version, update all three version pins.
Update the committed lockfile.
Keep `npm ci` in release checks.
Do not use floating package versions for these checks.
The upstream packages do not synchronize their npm `latest` tags.

The `next` probe retains the test-only overrides.
Inspect its resolved tree before removing an override.

A second test-only override selects `fflate 0.8.3` for `@deepseek-ai/libreoffice-kit`.
It fixes the [malformed ZIP64 parser advisory](https://github.com/advisories/GHSA-px8p-9vwx-vf98).
Additional test-only overrides pin `cross-spawn 7.1.2` and `ws 8.23.1` for
[Windows batch injection](https://github.com/advisories/GHSA-ghv9-86vm-4v8m) and
[WebSocket pong exhaustion](https://github.com/advisories/GHSA-37g9-w4hg-h9qr).
The three official DSH packages stay at `0.3.0-rc.2`.
Remove these overrides after upstream packages resolve fixed transitive copies.
Then repeat the clean installation, audit, and actual DSH acceptance tests.
Do not use `npm audit fix --force`.

The clean installation and `npm audit` on 2026-12-02 (UTC+8) reported zero vulnerabilities.
The lockfile test rejects affected parser copies, including nested copies.
Acceptance tests resolve the parser through the Office package.
They verify a ZIP roundtrip and reject a malformed ZIP64 archive within a fixed timeout.
These npm dependencies serve development tests only.
Python artifacts and the configuration-only Bundle do not include them.

The Runtime dependency uses the exact version `0.7.1`.
For a Runtime update, also update compatibility expectations and the preparation fixture.
A dependency-only PR cannot bypass distribution metadata and protocol checks.
This repository scans distribution scripts and workflows.
The upstream Runtime repository scans Runtime business code.

Publication requires a tag, the existing protected environments, and explicit confirmation.
The build job first verifies that `Distribution CI`, `Cross-harness integration`,
`DSH native adapter`, `DSH cross-client acceptance`, `Repository quality` and `CodeQL`
each produced a successful push-to-`main` run for the exact tagged commit.
A failed, cancelled, skipped or missing run blocks the build before any
distribution exists.
The job attests newly built `dist/*` with GitHub artifact attestations, in
addition to the provenance that PyPI Trusted Publishing records. When it reuses
already-published PyPI bytes, it skips attestation so those downloaded files
are not described as build outputs of that run.
Release workflows read no Actions cache.
New checks do not trigger a release.
The trust boundaries, the findings and the 30-day run baseline are in
[CI security audit](ci-security-audit.md).
Free-tier limits and the dashboard settings that only the maintainer can confirm
are in [CI free-tier policy](ci-free-tier-policy.md).


## Linux-first native platform qualification

`ci.yml`, `cross-harness.yml`, `codex-plugin.yml` and `managed-bootstrap.yml`
now evaluate a Linux `scope` job before scheduling macOS jobs. The policy is
read from the trusted pull-request base commit
(`.github/scripts/ci_platform_scope.py`); unavailable diffs fail closed.
Ordinary/documentation changes skip macOS matrix entries, native-sensitive
changes run a small representative native subset, and `main` pushes plus
`workflow_dispatch` with `full_native_qualification=true` run the complete
existing matrix; the cross-harness cold-setup acceptance also requires
`cold_setup=true` on manual dispatch (otherwise only those cold-setup jobs
skip). Feature-branch pushes no longer duplicate the pull-request lane
(`push` is `main` only).

The current `protect-main` ruleset still lists the twelve original
Distribution OS/Python/SDK contexts. All twelve names remain in `ci.yml`
(Linux/Windows always run; macOS entries honor policy). Because a skipped
required check is reported as skipped rather than failed, Distribution has an
explicit fail-closed first step when `scope` did not succeed, so a scope error
cannot silently turn a required distribution context green. Adding the new
Linux Python 3.15 distribution contexts to the ruleset is a maintainer action
after reviewing a green run; this change does not edit rulesets or branch
protection. `main` pushes continue to run the full matrix for exact-commit
release-gate evidence. See [Python 3.15 qualification](python-315.md).
