# Development dependency security updates

Checked on 2026-12-30: development commit `930c004` contains the changes
described here. It does not change a published release or its pins.

## Updated development and CI locks

The CI requirements, the project `uv.lock`, and the Desktop-only prototype
`runtime-locks/` use `grpcio==1.86.1`, which fixes
[GHSA-7cp4-9h55-9589](https://github.com/grpc/grpc/security/advisories/GHSA-7cp4-9h55-9589).
The CI requirements, `uv.lock`, the unpublished `runtime-locks/` prototype, and
the private modern MCP test profile also use HTTPX2 2.18.2. The dependency locks
listed here pin HTTPCore2 2.18.2 alongside it. HTTPX2 2.18.2 fixes
[GHSA-wwwj-544w-g5v6](https://github.com/pydantic/httpx2/security/advisories/GHSA-wwwj-544w-g5v6)
and [GHSA-h5wf-h55x-73m2](https://github.com/pydantic/httpx2/security/advisories/GHSA-h5wf-h55x-73m2).
Use `httpx2>=2.18.2,<3` in a dedicated environment for the isolated modern MCP
server. Published Runtime versions accept HTTPX2 2.18.1, so install the fixed
version explicitly.

## Published launcher limitation

The published launcher `@cnkang/qdrant-memory-launcher@0.1.0-rc.16` is
immutable. Its checked-in files in `integrations/managed/` remain identical to
that release so `scripts/verify_published_launcher.py` continues to verify the
published payload.

That launcher's `requirements.lock` still contains:

- `grpcio==1.84.0`, affected by GHSA-7cp4-9h55-9589;
- `httpx2==2.18.1` and `httpcore2==2.18.1`, with HTTPX2 affected by
  GHSA-wwwj-544w-g5v6 and GHSA-h5wf-h55x-73m2.

Users of this published launcher remain exposed to these affected versions
until a maintainer approves and publishes a new launcher release. The next
launcher release should use `grpcio==1.86.1`, `httpx2==2.18.2`, and
`httpcore2==2.18.2`, with regenerated hashes.

`tests/test_grpc_security.py` permits only these exact versions in this exact
launcher version and lock file, identified by its SHA-256. Every other checked
lock must use fixed versions. This limitation is not a security waiver.

## Pinned Skill snapshot

The Skill files under `plugins/qdrant-memory/skills/qdrant-memory/` remain
identical to Skill 0.4.10 at commit
`85f50ff8a880538031f27cab42c9976f571f9b2b`, pinned in
`plugins/qdrant-memory/release.json`. Those pinned references describe the
published Runtime requirement, `httpx2>=2.18.1,<3`.
Update those copies only together with a maintainer-approved Skill snapshot.
