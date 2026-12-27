# Release policy

The checked-in release line is in `VERSION` (`0.1`) and the source package version is
declared in `pyproject.toml` (`0.1.0`). Patch versions are allocated on merge to
`main`; pull requests change only major or minor. Apache-2.0 LICENSE and NOTICE ship
with the source and runtime container. Historical tags and qualification records
remain intact; they do not require every subsequent development checkout to reproduce
an old archive.

## Validation and distribution

Package CI validates source, installed wheel and rebuilt source archive with
mocked HTTP. Development needs no previous stable release. A selected candidate
must match its declared build; never fabricate baseline identities or hashes.

Each merge to `main` allocates git tag `vMAJOR.MINOR.(N+1)` for the checked-in
release line, builds the CLI runtime image, and publishes `:vX.Y.Z` and `:latest`
to GHCR and the shared Azure release registry in one workflow run. PR checks are
read-only. All jobs use GitHub-hosted Ubuntu. Keys are runtime environment
configuration, never baked into the image. No package bundles, Actions uploads or
test-release tags are published. Temporary package builds are discarded after
validation.

Integration/e2e stays in scheduled CI; failed nightly runs become new issues rather
than preventing completion of implemented PRs.

## Production and permissions

Production promotion and package-version line changes require explicit authorization
for their specific targets. Preserve historical release records. Do not add human
approval gates, required reviewers or branch protections unless explicitly requested;
use automated checks and advisory review.

Public-source checks scan a disposable exact-tree single-commit copy. They do not
rewrite remote history, publish a snapshot or change repository visibility. Private
hosted-network and business details belong in the private operator docs.

The publisher and mirror use the Git version tag directly. A retry keeps a
published version and updates latest only for the current main revision.
Missing or differing image digests do not prevent publication.
