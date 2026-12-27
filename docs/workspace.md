# Working with the SVOD repositories

SVOD is composed of Rust libraries, not a single executable that can be installed from this organization. The optional [svod-platform facade](https://github.com/svod-platform/svod-platform) re-exports these libraries behind one feature-selectable dependency. Its registry installation is pending initial publication. A product crate implements the domain and selects the platform components, then starts the HTTP host. Dynamic plugins additionally have a separate executable and protocol.

## Prerequisites

- A current stable Rust toolchain supporting edition 2024, Cargo, Git and a native linker. The crates do not declare a shared minimum Rust version; use compatible dependency revisions.
- On Debian or Ubuntu, install `build-essential`, `pkg-config` and `libpq-dev` for the PostgreSQL-dependent crates, including the kernel. Install `protobuf-compiler` for the protocol and crates that depend on it. Other systems need the equivalent libraries and compiler tools.
- PostgreSQL, Redis, and S3-compatible storage are runtime services only for the modules and modes that require them. Installing libpq does not start a database. Read each module’s configuration and test instructions before connecting it to a service.

```sh
sudo apt-get update
sudo apt-get install -y build-essential pkg-config libpq-dev protobuf-compiler
```

## Checkout layout

The manifests use relative Cargo `path` dependencies. Put the repositories directly beside each other, not nested inside the kernel directory. For a minimal host checkout:

```text
svod-workspace/
  svod-tracing/
  svod-kernel/
  svod-host/
  my-product/
    Cargo.toml
    src/
```

Clone only required repositories (include transitive dependencies), or create a full public checkout with the following shell commands:

```sh
mkdir svod-workspace
cd svod-workspace
for repo in \
  svod-tracing \
  svod-kernel \
  svod-host \
  svod-plugin-audit \
  svod-plugin-auth \
  svod-plugin-cache-redis \
  svod-plugin-catalog \
  svod-plugin-event-notifications \
  svod-plugin-eventbus \
  svod-plugin-files-s3 \
  svod-plugin-graphql \
  svod-plugin-history \
  svod-plugin-host \
  svod-plugin-host-ui \
  svod-plugin-i18n \
  svod-plugin-jobs-pg \
  svod-plugin-notifications \
  svod-plugin-observability \
  svod-plugin-platform-api \
  svod-plugin-protocol \
  svod-plugin-rbac \
  svod-plugin-scheduler \
  svod-plugin-sdk \
  svod-plugin-sdk-codegen \
  svod-plugin-settings \
  svod-plugin-sse \
  svod-platform; do
  git clone "https://github.com/svod-platform/$repo.git" || exit 1
done
```

This checks out the public default branches, not a version-pinned release bundle. Check compatibility constraints in the manifests and plugin manifests; for reproducible product builds, select and record a tested commit for every sibling dependency, and commit your product’s Cargo.lock. A Cargo package version is not a guarantee of a corresponding Git tag or registry publication.

## Dependency map

The following lists direct sibling **Cargo path dependencies**, including build and dev dependencies, from the public manifests. It does not list every runtime plugin/port requirement; optional Cargo features, plugin manifests, or local subcrates can impose additional requirements. Package versions below describe the source snapshot, not an independently published release set.

| Crate | Cargo version | Direct sibling dependencies |
| --- | --- | --- |
| [svod-tracing](https://github.com/svod-platform/svod-tracing) | 0.1.0 | None |
| [svod-kernel](https://github.com/svod-platform/svod-kernel) | 0.4.0 | `svod-tracing` |
| [svod-host](https://github.com/svod-platform/svod-host) | 0.4.0 | `svod-kernel` |
| [svod-plugin-audit](https://github.com/svod-platform/svod-plugin-audit) | 0.1.0 | `svod-kernel` |
| [svod-plugin-auth](https://github.com/svod-platform/svod-plugin-auth) | 0.5.0 | `svod-kernel` |
| [svod-plugin-cache-redis](https://github.com/svod-platform/svod-plugin-cache-redis) | 0.3.0 | `svod-kernel` |
| [svod-plugin-catalog](https://github.com/svod-platform/svod-plugin-catalog) | 0.5.0 | `svod-kernel` |
| [svod-plugin-event-notifications](https://github.com/svod-platform/svod-plugin-event-notifications) | 0.1.0 | `svod-kernel`, `svod-plugin-auth`, `svod-plugin-eventbus`, `svod-plugin-notifications`, `svod-plugin-rbac` |
| [svod-plugin-eventbus](https://github.com/svod-platform/svod-plugin-eventbus) | 0.4.0 | `svod-kernel`, `svod-plugin-cache-redis`, `svod-plugin-jobs-pg` |
| [svod-plugin-files-s3](https://github.com/svod-platform/svod-plugin-files-s3) | 0.4.0 | `svod-kernel` |
| [svod-plugin-graphql](https://github.com/svod-platform/svod-plugin-graphql) | 0.1.0 | `svod-kernel`, `svod-plugin-host`, `svod-plugin-rbac` |
| [svod-plugin-history](https://github.com/svod-platform/svod-plugin-history) | 0.1.0 | `svod-kernel`, `svod-plugin-host`, `svod-plugin-rbac` |
| [svod-plugin-host](https://github.com/svod-platform/svod-plugin-host) | 0.1.0 | `svod-kernel`, `svod-plugin-auth`, `svod-plugin-notifications`, `svod-plugin-protocol`, `svod-plugin-rbac`, `svod-plugin-sdk` |
| [svod-plugin-host-ui](https://github.com/svod-platform/svod-plugin-host-ui) | 0.1.0 | `svod-kernel`, `svod-plugin-host`, `svod-plugin-rbac` |
| [svod-plugin-i18n](https://github.com/svod-platform/svod-plugin-i18n) | 0.4.0 | `svod-kernel`, `svod-plugin-host` |
| [svod-plugin-jobs-pg](https://github.com/svod-platform/svod-plugin-jobs-pg) | 0.3.0 | `svod-kernel` |
| [svod-plugin-notifications](https://github.com/svod-platform/svod-plugin-notifications) | 0.4.0 | `svod-kernel` |
| [svod-plugin-observability](https://github.com/svod-platform/svod-plugin-observability) | 0.1.0 | `svod-kernel` |
| [svod-plugin-platform-api](https://github.com/svod-platform/svod-plugin-platform-api) | 0.4.0 | `svod-kernel` |
| [svod-plugin-protocol](https://github.com/svod-platform/svod-plugin-protocol) | 0.2.0 | None |
| [svod-plugin-rbac](https://github.com/svod-platform/svod-plugin-rbac) | 0.1.0 | `svod-kernel` |
| [svod-plugin-scheduler](https://github.com/svod-platform/svod-plugin-scheduler) | 0.1.0 | `svod-kernel`, `svod-plugin-jobs-pg` |
| [svod-plugin-sdk](https://github.com/svod-platform/svod-plugin-sdk) | 0.2.0 | `svod-plugin-protocol`, `svod-tracing` |
| [svod-plugin-sdk-codegen](https://github.com/svod-platform/svod-plugin-sdk-codegen) | 0.1.0 | None |
| [svod-plugin-settings](https://github.com/svod-platform/svod-plugin-settings) | 0.4.0 | `svod-kernel` |
| [svod-plugin-sse](https://github.com/svod-platform/svod-plugin-sse) | 0.1.0 | `svod-kernel`, `svod-plugin-auth`, `svod-plugin-rbac` |

The facade package `svod-platform` (version 0.1.0) declares all 26 component crates as optional sibling dependencies. Cargo must resolve their manifests in a local source checkout even when only some features are enabled for compilation. See its [feature matrix](https://github.com/svod-platform/svod-platform/blob/main/docs/guide.md). The GraphQL repository also contains `svod-relational`, a separately packaged internal crate with its own version and release tag. See [independent releases](../release/README.md) for registry publication order.

## Smoke tests

From the parent workspace:

```sh
cargo test --manifest-path svod-kernel/Cargo.toml
cargo test --manifest-path svod-host/Cargo.toml --test startup compatible_plugin_starts_in_memory
```

The host integration test builds a product with a static plugin and checks `/readyz` (HTTP 200 and a ready response). It uses the in-memory mode and does not listen on a network port. PostgreSQL-backed integration tests are separate; see the host documentation. The repository CI workflows are also useful examples of build prerequisites and test setup.

## Develop a product or plugin

- For product architecture, start with the [kernel](https://github.com/svod-platform/svod-kernel) and [host](https://github.com/svod-platform/svod-host).
- For a static plugin, read the kernel's `Plugin` and `PluginManifest` contracts and choose a public plugin as a reference.
- For a dynamic process plugin, start with the [Rust SDK](https://github.com/svod-platform/svod-plugin-sdk), then read the [protocol](https://github.com/svod-platform/svod-plugin-protocol) and [dynamic plugin host](https://github.com/svod-platform/svod-plugin-host).
- For application features, choose components from the [platform overview](https://github.com/svod-platform).

Do not use production credentials or enable demo data in deployed environments. The product owns its configuration, access policies, service accounts, and deployment. Plugin process separation alone is not a security sandbox.
