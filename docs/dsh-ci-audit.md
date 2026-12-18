# DSH CI dependency boundaries

| Check | Dependency root | Meaning of a failure |
| --- | --- | --- |
| Packed DSH Bundle | A clean npm install of the exact, packer-verified tgz, without the test workspace's overrides or lifecycle scripts | Blocks DSH Bundle draft asset preparation and must be addressed for that artifact. It is separate from Python PyPI, Registry and Skills publication. |
| Fixed DSH host | The existing pinned DSH native and cross-client runners | Blocks according to the existing exact-main release gate. This tests an advertised integration. |
| Floating DSH next | The resolved upstream prerelease and its test companions | Records an upstream qualification failure and does not move the supported DSH pin. This workflow is outside the core release gate. |

The two npm graphs produce separate lockfiles and raw audit reports. The next
probe adds a report linking every reported source to the exact affected package
versions and lock paths on each side. `probe_only` means the source appeared in
the floating graph and its affected versions do not appear in the audited
Bundle. `shared` means each graph independently reported the same advisory.
`bundle_only` means the issue appears only in the packed artifact's audit.
`unattributed` means an affected version exists in each graph but the audit
sources disagree. Broken inventories, mismatched counts or paths, and registry
or tool failures fail the check. Labels explain the evidence; none exempts an
advisory or turns a failed upstream probe into approved support.

The Bundle lane still reports lower-severity entries, and blocks High/Critical.
The floating security check keeps its existing audit and version policies.
If a complete audit proves that a High finding is exclusive to the floating
probe, that security check still fails, but the isolated smoke job can run
against the exact same lock on a fresh GitHub-hosted runner. The smoke job has
read-only permissions, no deployment environment or production credentials,
and uses a disposable test home and synthetic data. Critical, shared blocking
findings, Bundle High/Critical, unresolved provenance and operational failures
do not qualify for this path. A smoke PASS is never security or release evidence.

Use the same boundary for other hosts: a dependency resolved by an exact
wheel, app bundle, managed launcher or its documented install command belongs
to that product. Dependencies exclusively loaded by an independently installed
host belong to the host's test lane; they cannot promote that host version or
waive a finding in one of our artifacts. Resolve the report against the product
you are shipping: this npm check does not cover Python dependencies, already
installed host software, or the managed Launcher dependency stack. Those
retain their existing, independent acceptance and release rules.

