# Independent SVOD crate releases

The public SVOD components use their own semantic versions. A release of one library does not automatically bump all the other libraries. The `svod-platform` facade is a separate crate and repository; its Rust library is named `svod`. The package name `svod` on crates.io belongs to another project.

## Files and release policy

- [svod_release.py](svod_release.py): read-only dependency/release planner and release-stage preparation.
- [release.yml.in](release.yml.in): canonical per-crate Actions workflow.
- [generate_workflows.py](generate_workflows.py): renders the workflow and copies its helper into a separate output directory.
- [test_svod_release.py](test_svod_release.py): credential-free planner, version, tag and archive tests.

Each repository receives `.github/workflows/release.yml` and `.github/scripts/svod_release.py`. The GraphQL repository also receives `.github/workflows/release-relational.yml` for its nested `relational/Cargo.toml`. Its independent tags are `relational-v<version>`; the GraphQL plugin still uses ordinary `v<version>`.

A push to `main` does **not** release anything. Push an exact version tag on a reviewed commit in main only when ready to publish a new version. A manual Actions dispatch requires the exact manifest version and only runs package verification/dry-run, never authentication or upload. Stable `x.y.z` versions are supported; prereleases and unknown requirements fail closed. Existing versions are not overwritten or unyanked.

## See which crates are affected

Use Python 3.12+ and compatible public source checkouts in adjacent directories, for example:

```text
svod-checkouts/
  svod-kernel/
  svod-host/
  svod-plugin-graphql/
    relational/
  ...
  svod-platform/
```

From this tooling directory, run:

```sh
python3 svod_release.py plan --root ../svod-checkouts --changed svod-kernel
python3 svod_release.py plan --root ../svod-checkouts --changed svod-kernel svod-host
python3 svod_release.py plan --root ../svod-checkouts --changed all
```

The planner uses each Cargo manifest's dependency name and version requirements, including optional and target-specific dependencies, build dependencies and versioned dev dependencies. Cargo omits versionless dev dependencies when it packages. Unsupported dependency layouts stop planning rather than being guessed.

It consults the [public sparse registry index](https://crates.io/data-access), excludes yanked/unavailable versions from candidate selection, checks local path version compatibility, and reports:

- `review_and_test_downstream`: transitive consumers to test; not an instruction to release all of them.
- `local_requirement_mismatches`: incompatible local dependency version/range combinations requiring a deliberate integration decision.
- `additional_prerequisites`: missing compatible registry dependencies to publish first.
- `possible_release_layers`: dependency-first groups, not permission to publish.
- `blocked`: incompatible, already-published, disabled or circular prerequisites.

Example: `svod-kernel` 0.4.0 to 0.4.1 is compatible with consumers declaring `version = "0.4"`. They can resolve the new version without their own publication, but still need integration tests. A 0.5.0 release does not satisfy those constraints; keep consumers using 0.4 while migrating them separately. Only bump consumers whose implementation/contract or required dependency range actually changes. Inspect API changes and feature compatibility: version arithmetic alone does not establish semantic compatibility. No tool rewrites any version.

## First publication (bootstrap)

**Prepared, not yet published:** an index check found no existing entries for the 28 intended package names. Check again immediately before each release; the names are not reserved until actual publication.

The [crates.io Trusted Publishing guide](https://crates.io/docs/trusted-publishing) requires a first API-token publication before registering a trusted workflow. Therefore a tag job refuses to publish a crate that has no existing version. Bootstrap is an explicitly authorized release by an owner, not an automatic CI fallback.

Initial dependency-first sequence discovered from the current Cargo manifests:

| Layer | Package names |
|---|---|
| 1 | svod-tracing, svod-plugin-protocol, svod-plugin-sdk-codegen, svod-relational |
| 2 | svod-kernel, svod-plugin-sdk |
| 3 | svod-host, svod-plugin-audit, svod-plugin-auth, svod-plugin-cache-redis, svod-plugin-catalog, svod-plugin-files-s3, svod-plugin-jobs-pg, svod-plugin-notifications, svod-plugin-observability, svod-plugin-platform-api, svod-plugin-rbac, svod-plugin-settings |
| 4 | svod-plugin-eventbus, svod-plugin-host, svod-plugin-scheduler, svod-plugin-sse |
| 5 | svod-plugin-event-notifications, svod-plugin-graphql, svod-plugin-history, svod-plugin-host-ui, svod-plugin-i18n |
| 6 | svod-platform |

Order within a layer is independent. A compatible new registry publication may reduce later prerequisites, so rerun the planner rather than mechanically releasing all layers. Codegen's runtime library and the other currently public modules must be opted in to publication in their reviewed manifests before bootstrap. A private package is never an implicit prerequisite to publish. The nested relational crate is built and published first at its own version.

Crates.io [limits new crate publications](https://crates.io/docs/rate-limits): a burst of five per account, then one per ten minutes. Do not retry in a tight loop or use alternate accounts to evade limits. Budget roughly four hours for all 28 even with green builds; honor the registry's actual retry time.

For each eligible first version:

1. Review the crate's public source, license/NOTICE, package file list and all-feature build/test results. Ensure the name is still available and the intended owner is authorized. Use a clean, trusted checkout of the exact reviewed commit.
2. Run the workflow manually with the manifest version, or make a local credential-free stage and dry run as shown below. Ensure the native build prerequisites (Rust 1.101.0, libpq development files, pkg-config, OpenSSL development files, protobuf compiler, Clang, CMake) are installed on the trusted release computer.
3. Only after the package passes, create a short-lived [scoped crates.io API token](https://crates.io/settings/tokens/new) with `publish-new` only and the exact crate-name scope(s) needed. Do not add `publish-update`, yank, owner-change, or Trusted Publishing configuration scope for an upload-only token. Configure trusted publishers in the authenticated crates.io UI separately.
4. Use the local Cargo credential mechanism (for example interactive `cargo login` on the owner's trusted computer), **never paste the token into chat, a GitHub Actions secret, a command-line argument, source code, or a log**. Perform the explicitly authorized first upload; use the verified stage and the same manifest/package selection.
5. Confirm the new version and checksum in the public index. Revoke the bootstrap token and clear the local credential when done. Do not create the next version if upload or integrity is ambiguous.
6. Set up Trusted Publishing for the crate as described below, independently of other repositories.

A local credential-free preparation example for the first tracing crate (adjust paths and exact version for other crates):

```sh
# Start from the clean public svod-tracing checkout, reviewed main commit.
python3 /path/to/release/svod_release.py prepare --repo . \
  --manifest Cargo.toml --expected 0.1.0 --event workflow_dispatch \
  --ref refs/heads/main --stage /tmp/svod-tracing-bootstrap/repo

cd /tmp/svod-tracing-bootstrap/repo
export CARGO_TARGET_DIR=/tmp/svod-tracing-bootstrap/target
cargo +1.101.0 publish --dry-run --manifest-path Cargo.toml \
  -p svod-tracing --registry crates-io --all-features
cargo +1.101.0 package --manifest-path Cargo.toml \
  -p svod-tracing --registry crates-io --all-features
cargo +1.101.0 test --manifest-path "$CARGO_TARGET_DIR/package/svod-tracing-0.1.0/Cargo.toml" --all-features
sha256sum "$CARGO_TARGET_DIR/package/svod-tracing-0.1.0.crate"
```

For a specifically authorized first upload, after these checks and local credential setup, the owner runs the same `cargo publish` command without `--dry-run` and with `--no-verify` to avoid executing crate build scripts while authenticated. That option is safe only when the corresponding source has already passed the credential-free build and tests. Verify the public index using the recorded digest:

```sh
python3 /path/to/release/svod_release.py verify-published svod-tracing 0.1.0 '<recorded-sha256>'
```

The helper and generator do not upload, read credentials, create tokens, configure ownership, create tags or push any repositories.

## Configure Trusted Publishing after first release

In **each** published crate's crates.io Settings → Trusted Publishing, add a GitHub publisher with these exact values:

| Field | Ordinary component / facade | Relational |
|---|---|---|
| Repository owner | `svod-platform` | `svod-platform` |
| Repository | e.g. `svod-kernel` | `svod-plugin-graphql` |
| Workflow filename | `release.yml` | `release-relational.yml` |
| Environment | `release` | `release` |

The `release` GitHub environment has been created in all 27 public component/facade repositories, with deployments restricted to release tags (`v*`, and also `relational-v*` in GraphQL). Keep tag creation and main branch review protected as appropriate, and configure required reviewers if desired. The workflow's repository guard prevents fork releases. Use GitHub-hosted Ubuntu runners, not private or self-hosted runners. Confirm the first OIDC-backed release before enabling crates.io's optional Trusted Publishing-only setting for future releases.

Then update and commit the crate's own version and push its corresponding approved tag, for example:

```sh
git tag -a v0.4.1 -m "svod-kernel 0.4.1"
git push origin refs/tags/v0.4.1
```

This example assumes the kernel's reviewed main commit actually declares version 0.4.1. A mismatched version/tag or unreviewed tag commit is rejected. Manual dispatch never publishes.

## Why source checkouts can remain path-based

Cargo officially supports [local path + version dependencies](https://doc.rust-lang.org/cargo/reference/specifying-dependencies.html): the local path is used in development, but the normalised registry package omits it and uses the version constraint. That preserves the existing product layout.

The release job does not clone changing sibling main branches. The helper validates the source checkout and exact tag, exports only committed files with `git archive` into an isolated stage, and obtains any external SVOD sibling package from crates.io using the latest compatible non-yanked stable version and the SHA-256 checksum in the sparse index. Archive extraction rejects links, traversal and oversized data. For GraphQL the contained relational package must have a matching **already published exact version**.

Cargo is free to resolve a new registry lockfile inside the disposable stage. It never rewrites the original tagged checkout, and the published package uses normalised registry dependencies. No broad `--allow-dirty` is necessary. A git archive does not carry Cargo's automatic `.cargo_vcs_info.json`; the release commit and checksum are logged by Actions. The preflight stage verifies the package and all-feature tests with no OIDC permission or token. The publish job has `id-token: write` only after that job succeeds, and builds no crate code: it reconstructs the package with `--no-verify` and checks the exact package checksum before requesting the temporary token. The auth action supplies the token solely to the publish step and revokes it at job end.

Because Cargo repackages during its publish command, this is a pre-upload reproducibility gate, not a guarantee of byte identity of the eventual upload. The workflow checks the actual published registry checksum afterward. If the second package differs, the publish job fails without requesting credentials. If publication times out or the registry checksum differs, inspect the registry state and do not retry blindly.

## Update the generated files

Keep the template/helper under this public directory. Generate a reviewable tree, do not overwrite existing checkouts automatically:

```sh
python3 -m unittest -v test_svod_release.py
python3 generate_workflows.py --root ../svod-checkouts --output /tmp/svod-workflows
find /tmp/svod-workflows -path '*/.github/workflows/*.yml' -print0 | xargs -0 actionlint
```

Copy each generated workflow and helper to its public repository in a reviewed change. Do not copy the temporary output into any private repository. Do not include an old reusable private release workflow. The exact trusted-publisher workflow file names must not change without updating registry configuration.

Action pins were verified against their official repositories: `actions/checkout` v6.1.0 at `d23441a48e516b6c34aea4fa41551a30e30af803`, and `rust-lang/crates-io-auth-action` v1.0.6 at `3268eb413133e2960fa4ae0e963ca76380c54cd9`. Rust 1.101.0 is pinned to keep verify/publish consistent; update deliberately and rerun package checks. No CI token is stored for normal releases.

Further reading: [cargo package](https://doc.rust-lang.org/cargo/commands/cargo-package.html), [cargo publish](https://doc.rust-lang.org/cargo/commands/cargo-publish.html), [Trusted Publishing action](https://github.com/rust-lang/crates-io-auth-action), [scoped API tokens](https://blog.rust-lang.org/2023/06/23/improved-api-tokens-for-crates-io.html).
