# Qualify a Launcher candidate before npm publication

[Qualify unpublished Launcher candidate](../.github/workflows/launcher-candidate.yml)
produces **prepublication evidence only**. It does not publish, approve a
security exception, update the public Launcher pin, or satisfy a public
release gate.

1. Review the candidate changes and push the prerelease commit to a branch in
   this repository. Base it on the current default branch so the packer can
   confirm that ancestry. Use the full, immutable commit SHA as the input.
2. Dispatch the workflow from the default branch. The builder copies only the
   reviewed Launcher paths from the exact Git tree, without checking out or
   running candidate code. It packs once and records the source SHA, package
   version, tarball SHA-256, size and npm SRI in `candidate.json`.
3. Require all three hosted-runner jobs to pass. They verify the same tarball
   against the build's digests before npm installation and exercise the
   managed DSH and WorkBuddy commands with disposable profiles. They do not
   validate either application UI or the published DSH Bundle.

Use the tarball from that run for any later maintainer-authorized npm
publication. Never repack it for publication; gzip bytes may differ across
toolchains. The existing security requirements and npm authorization still
apply. Only after the package is public and downloadable should the published
pin change and the existing public npm verification run against it.
