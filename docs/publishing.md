# Publication checklist

[English](publishing.md) | [简体中文](publishing.zh-CN.md)

## MCP 0.4.0 published release

MCP 0.4.0 was published on 2026-12-18 to
[GitHub](https://github.com/cnkang/qdrant-memory-mcp/releases/tag/v0.4.0),
[PyPI](https://pypi.org/project/qdrant-memory-mcp/0.4.0/) and the
[MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.cnkang%2Fqdrant-memory/versions/0.4.0).
MCP 0.4.0 is a Python/Registry release, independent of the npm launcher,
Bundle, WorkBuddy and Codex releases. The [release notes](releases/0.4.0.md)
record the exact public Runtime 0.8.0 and isolated setup. Verify both Runtime
hashes against `runtime-source.json` and the
[attested Runtime publishing run](https://github.com/cnkang/hermes-plugin-qdrant-memory/actions/runs/50064788562).

### MCP 0.4.0 one-time HTTPX decision

On 2026-12-18 the maintainer separately approved a one-time exception for
[SNYK-PYTHON-HTTPX-23352778](https://security.snyk.io/vuln/SNYK-PYTHON-HTTPX-23352778)
for `qdrant-memory-mcp==0.4.0`, with the exact Runtime 0.8.0 pin. It covers only
the existing HTTPX dependency paths described below. This authorization is
independent of Runtime 0.8.0's own release decision and does not carry to later
versions or other products. No scan, threshold, required review, or publishing
protection is changed.

The MCP distribution declares no HTTPX dependency of its own. The exact
Runtime pin changes from 0.7.3 to 0.8.0; both Runtime releases already require
standard HTTPX directly and through Qdrant Client. The already supported MCP
Python SDK 1.30.0 also requires standard HTTPX; SDK 2.3.0 selects HTTPX2 but
does not remove the Runtime paths. Runtime 0.8.0 adds guarded
Qdrant REST responses and retains protections for its own HTTP callers.
Do not describe this as dependency remediation: Qdrant REST still uses
standard HTTPX and has no general size cap for uncompressed responses.
The exception accepts this residual risk for this release only. A new finding
or change to the dependency paths requires separate review.

After all required push-to-main checks pass on the exact commit and the existing
environment approvals are satisfied, the protected `v0.4.0` workflow publishes to PyPI, verifies the installed
package and then publishes the Registry entry. Confirm both public artifacts and
Registry metadata before announcing availability. Python version tags no longer
trigger new WorkBuddy drafts; use its existing `workbuddy-v*` tag flow. Historical
WorkBuddy retries on a release tag are unchanged.

## Historical 0.3.1 checklist

No publishing tag or workflow dispatch is executed before the operator gives
explicit confirmation for the Runtime/PyPI/Registry publication.

Prepare versioned package/Registry metadata, README examples and release notes
in the release PR before building. `verify_metadata.py` requires the README's
install pin to match the distribution version, and PyPI artifacts are immutable.
An example identifies the intended release. It does not prove public availability.
Verify the exact public version before using its installation command. Announce
the release as available only after the checks below confirm both public endpoints.

1. Verify the existing public Runtime 0.6.0 release and exact dependency.
   Do not recreate its tag or publish it again for this distribution.
2. Recheck existing PyPI Trusted Publishers (PyPI account step):
   - `hermes-plugin-qdrant-memory`: owner `cnkang`, repository
     `hermes-plugin-qdrant-memory`, workflow `publish.yml`, environment `pypi`.
   - `qdrant-memory-mcp`: owner `cnkang`, repository `qdrant-memory-mcp`,
     workflow `publish.yml`, environment `pypi`.
3. Approve protected GitHub environments when prompted. A version tag must point
   to a main-branch commit and match package metadata. Releases cannot overwrite
   an existing version. Reuse the verified public Runtime 0.6.0 artifacts.
4. Run distribution acceptance in public dependency mode. Build/test wheel and
   sdist from a new environment using only the exact Runtime PyPI release.
5. Create distribution tag v0.3.1 after confirmation. Its workflow builds and
   tests before protected PyPI publication, verifies public metadata, validates
   with the official publisher, then uses `github-oidc` for Registry publication.
6. Verify PyPI ownership marker and the public Registry entry
   `io.github.cnkang/qdrant-memory` version 0.3.1. Publish the release announcement
   only after the public endpoints and public-install acceptance confirm the release.

The distribution workflow has a tag-only manual `registry_only` retry mode.
It downloads and verifies already-published PyPI artifacts and tests them,
then reruns Registry validation/publication. No PyPI upload occurs. Normal retries
also reuse a verified existing PyPI version. A mismatching package dependency,
entrypoint, ownership marker or Registry payload fails closed.

Publishing requires protected GitHub environments with required reviewers
and tag-only `v*` deployment policies: Runtime `pypi`, distribution `pypi`
and `mcp-registry`. Verify these controls before publication. Do not bypass them.
Both projects have published versions. Recheck the existing Trusted Publishers
and required reviewers. Do not create duplicate publishers.

## Coordinated 0.3.1 adapter release

The release set is Runtime 0.6.0, Python MCP 0.3.1, canonical Skill 0.4.0,
managed launcher 0.1.0-rc.8, WorkBuddy connector 0.2.5 and DSH bundle 0.1.6.
These versions are independent. Check each public endpoint before describing a
candidate as published.

1. Verify the already-published Runtime 0.6.0 and its exact dependency. Do not
   recreate its tag or publish the same version again.
2. Verify `qdrant-memory` Skill 0.4.0 in the published `skills-20261105.1`
   snapshot. This MCP release does not change Skill source, so it does not need
   another Skills snapshot. Publish a separate snapshot only when that source
   changes, and pin its actual commit in connector and Codex release metadata.
   The separate Codex 0.1.3 candidate pins merged Skills main commit
   `8f6e5280559f7f1d5e04781c6910b8c33b5f2dae`, which includes Skills PRs #56,
   #57, and #58; this is not a published Skills snapshot and must not be
   described as released.
3. Verify launcher 0.1.0-rc.8 on npm against the SHA-512 in
   `launcher-source.json`. Its public Linux, macOS and Windows acceptance passed
   in [Cross-harness run 41994236149](https://github.com/cnkang/qdrant-memory-mcp/actions/runs/41994236149).
   Do not republish this immutable npm version.
4. After the MCP 0.3.1 release PR is merged and its checks pass, create tag
   `v0.3.1`. Its workflow builds and tests the distribution, then publishes to
   protected PyPI and MCP Registry environments. The release tag must include
   the corrected launcher integrity pin. Keep the older `v0.3.0` tag immutable;
   its stale pin failed the public WorkBuddy release gate.
5. Verify MCP 0.3.1 on PyPI and the official MCP Registry. Complete Python
   publication before the final npm package publication.
6. The `v0.3.1` tag starts WorkBuddy draft asset preparation. Confirm its build
   and attachments succeed before treating connector 0.2.5 as ready. Use
   `workflow_dispatch` only for an intentional rerun after inspecting the first
   run.
7. From merged main, create `dsh-bundle-v0.1.6` and wait for its pack and tests
   to attach the tarball and checksum to a Draft Release. Publish
   `@cnkang/qdrant-memory-dsh-bundle` last, with its own npm web authorization.
   Verify the public version and integrity before announcing it.
8. Release the repository-backed Codex Marketplace plugin independently from
   PyPI, MCP Registry and npm. Candidate 0.1.3 pins MCP 0.3.1, Runtime 0.6.0
   and the draft Skill 0.4.1 snapshot. Keep that complete pinned Skill tree in
   the repository marketplace directory; the builder rejects snapshot drift.
   Merge its reviewed PR, rebuild the source
   ZIP from that exact `main`, then run protected cloud acceptance against both
   the repository-backed marketplace source and that exact ZIP. Retain it as
   release evidence only when both acceptances report `PASS` and the result's
   `plugin_archive_sha256` matches the ZIP. The
   `codex-ollama-synthetic-result` artifact contains `codex-plugin-result.json`
   with both acceptance results and the archive SHA-256; the separate
   `codex-plugin-verified-source-<sha>` artifact contains the ZIP and
   `codex-plugin-build.json`. The ZIP is uploaded even when acceptance fails,
   so require the matching `PASS` result before using it for any archive-based
   submission, and submit that same ZIP. Do not rebuild after acceptance.
   Rebuild and rerun acceptance after changes under `plugins/qdrant-memory`,
   `scripts/build_codex_plugin.py`, or `docs/codex-plugin-verification.md`.
   The public GitHub repository is the `cnkang` Codex source marketplace.
   OpenAI public-directory submission is separate and is not implied by this
   release.

## Current adapter publications

As of 2026-12-27:

| Component | Published version | Dependencies |
| --- | --- | --- |
| Managed Launcher | npm `0.1.0-rc.18` (`latest` and `next`) | Runtime 0.8.1, `grpcio==1.86.1` |
| DSH Bundle | npm and GitHub prerelease `0.2.0-rc.10` | Launcher `0.1.0-rc.18`, Runtime 0.8.1 |
| WorkBuddy connector | GitHub `workbuddy-v0.2.7` | Launcher `0.1.0-rc.16`, Runtime 0.8.0, Skill 0.4.10 |
| Codex plugin | `cnkang` Marketplace 0.1.5 | MCP 0.4.0, Runtime 0.8.0, Skill 0.4.10 |

WorkBuddy 0.2.8 remains an unpublished draft. After a maintainer-approved
publication, verify the public artifacts and then update the documentation
status in `release-channels.json` and both languages of the affected guides.
Run `python scripts/check_release_pins.py`. Updating documentation status does
not change installation pins.

## Managed Launcher 0.1.0-rc.16

The following records describe the state when Launcher rc.16 was published.

[npm rc.16](https://www.npmjs.com/package/@cnkang/qdrant-memory-launcher/v/0.1.0-rc.16)
pins public Runtime 0.8.0. It was published to `next`; `latest` was then rc.15.
The WorkBuddy 0.2.7 connector, published afterwards, selects the
[immutable rc.16 receipt](../launcher-releases/0.1.0-rc.16.json) explicitly.
The earlier WorkBuddy 0.2.6 ZIP selects rc.10. DSH Bundle rc.7 used rc.15, and
the existing default release preflight still keeps rc.15 in
`launcher-source.json`.

The [three-platform qualification](https://github.com/cnkang/qdrant-memory-mcp/actions/runs/50261320059)
tested source `cd5f33a38176ce6d3b43769c5817b35bd3ac2a0d` on Linux, macOS and
Windows with the exact same package. The
[public tarball](https://registry.npmjs.org/@cnkang/qdrant-memory-launcher/-/qdrant-memory-launcher-0.1.0-rc.16.tgz)
is 68,634 bytes, SHA-256
`2e1074dd3def5431d7a874c43cef1da12185d0e85f58c719341ce39c582402b8`.
Its SHA-512 matches the receipt. An anonymous clean npm install and a DSH
bridge handshake, four-tool listing and rejection before prepare passed on
macOS. The public smoke did not provision a backend or exercise WorkBuddy GUI.

On 2026-12-18 the maintainer approved the above exact tarball for one publication,
accepting the residual risk under
[SNYK-PYTHON-HTTPX-23352778](https://security.snyk.io/vuln/SNYK-PYTHON-HTTPX-23352778)
from standard HTTPX 0.28.1 through Runtime directly, Qdrant Client, and FastEmbed's
Hugging Face Hub dependency. Runtime 0.8.0 mitigates affected behavior on its
guarded HTTP routes. The default local embedding loads a verified model
locally without the Hub fetch path; its explicit model downloader checks
encoding, size, deadline and the pinned digest. Standard HTTPX remains
installed and the locked HTTPX2 2.18.1 is separate. This approval does not
modify scans or extend to later Launcher versions or other packages.

## Adapter attachments

The [WorkBuddy adapter](../integrations/workbuddy/README.md) adds a separate
tag-triggered read-only build and Draft Release attachment job. The tag build
refuses to prepare assets while the pinned launcher version is not public on
the npm registry with matching integrity. Its ZIP and checksum record
independent Connector, MCP, Runtime, launcher-integrity and immutable Skill
versions.

The [DSH bundle](../integrations/dsh/bundle/README.md) has its own
`dsh-bundle-v*` tag flow in `dsh-bundle-release.yml`. It stages the
Native module with the Bundle, checks the payload against the reviewed source,
prepares the tarball checksum and attaches both files to a Draft Release.
That workflow **does not publish to npm**.

Do not announce or reuse npm Bundle `0.2.0-rc.6`. The public tarball
(SHA-256 `96a17cda9af31b3204a71e4587cdbfddaa7b1d1bd384ba86009e8bebbb641cea`)
omits `package/native/index.js`, required even in Legacy mode. Packing just
the source directory reproduces the omission: the file lives in a sibling
directory. This does not establish which command the publisher ran.

For a newly authorized version of `@cnkang/qdrant-memory-dsh-bundle`:

1. Use the reviewed Draft tarball from the exact source commit. The
   `prepack` guard stops accidental directory packing, but `--ignore-scripts`
   bypasses it. Only the canonical Python packer uses that flag **after**
   staging all six files. Never publish from a directory or repack the tarball.
2. On the exact checkout, verify the tarball against the approved Draft
   checksum (not a hash supplied by the download under test). In a trusted
   staging directory, redirect the regular file directly. The verifier takes
   no filename argument and rejects pipes and terminals. Repacking with
   another toolchain can change gzip bytes even if the payload is unchanged:

   ```sh
   test -f "$TGZ" && test ! -L "$TGZ" &&
     python scripts/pack_dsh_bundle.py --verify-archive "$APPROVED_SHA256" < "$TGZ"
   ```

3. npm publication requires separate maintainer authorization for those exact
   bytes. Before recommending installation or promoting tags, fetch the new
   pinned version from the public registry, verify its `dist.integrity`, then
   repeat the check above on that download using the **same** approved SHA-256.
   Smoke-test module loading from the downloaded archive in isolation with
   the pinned Host dependencies. Stop on any mismatch or startup failure.
   A local source build or a matching registry integrity alone is insufficient.

Keep the existing protected PyPI/Registry environments, OIDC gates and public
acceptance unchanged. The adapter workflows do not upload PyPI or Registry
entries. No existing release is retrofitted. Wait for publication and adapter
preparation workflows before manually publishing the corresponding Draft.
Immutable releases require attachments before publication. Per-tag concurrency
serializes attachment runs, and existing publish.yml never writes Releases.

Reruns reuse matching bytes. Conflicting assets or a published release missing
assets fail closed. Preserve tags/assets and use a new approved release rather
than clobbering assets, moving tags or reuploading a PyPI version. Draft creation
and attachment preparation never replace the maintainer's publication decision.

The tag's WorkBuddy build tests the installed candidate, allowing Draft attachment
preparation before PyPI approval. It does not require an unpublished version to
already exist on PyPI. The protected publisher still requires public uvx
acceptance after publication. Preview requires public uvx when the exact version
is available. Otherwise it explicitly records that acceptance as NOT VERIFIED.

Official references checked on 2026-10-13:

- [Publishing quickstart](https://github.com/modelcontextprotocol/registry/blob/main/docs/modelcontextprotocol-io/quickstart.mdx)
- [Package types](https://github.com/modelcontextprotocol/registry/blob/main/docs/modelcontextprotocol-io/package-types.mdx)
- [server.json](https://github.com/modelcontextprotocol/registry/blob/main/docs/reference/server-json/generic-server-json.md)
- [Official requirements](https://github.com/modelcontextprotocol/registry/blob/main/docs/reference/server-json/official-registry-requirements.md)
- [GitHub Actions/OIDC](https://github.com/modelcontextprotocol/registry/blob/main/docs/modelcontextprotocol-io/github-actions.mdx)

The current schema is 2025-12-11. PyPI ownership verification checks the package
description for `mcp-name: io.github.cnkang/qdrant-memory`. The CLI name matches
the PyPI identifier so uvx can run it directly. `mcp` remains a required positional
package argument and optional `--home` precedes it. Profile configuration carries
model/dimensions/scope, so environment declarations alone cannot initialize a
server. Secrets have no defaults or committed values.

Official publisher release v1.8.1 lists `validate` in help but reports
`Unknown command: validate`. Build the official CLI at fixed source commit
`11b7b0e274d518b6f449c5ee3518a6151d9848b9` instead. Do not accept the old
binary's misleading zero exit status as validation. The official validator uses
the Registry validation endpoint. Local vendored schema validation complements it.
