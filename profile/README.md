# SVOD | СВОД

**An open-source microkernel platform for building modular Rust applications.**

SVOD gives a product a common runtime and a set of reusable capabilities without forcing its business logic into a single framework. Define the product's domain, data schema, and access model; choose the platform plugins it needs; then run the resulting application through a shared host.

It is a foundation for applications, not a finished application or an operating-system kernel.

## One Rust dependency

The [svod-platform](https://github.com/svod-platform/svod-platform) facade exposes the platform under the Rust library name `svod`. Select the components your product needs with additive Cargo features. The underlying crates and plugin contracts remain independently versioned.

```toml
[dependencies]
svod = { package = "svod-platform", version = "0.1", features = ["host", "auth", "platform-api"] }
```

This is the intended registry interface: the initial crates.io publications are pending. For now, follow the facade's [source checkout guide](https://github.com/svod-platform/svod-platform/blob/main/docs/guide.md#source-development). A Cargo feature exposes a component; the product still explicitly registers runtime plugins and supplies their configuration.

## How it works

```mermaid
flowchart TD
    P["Product<br/>Domain, schema, roles, plugin selection"]
    H["SVOD Host<br/>HTTP, startup, migrations"]
    K["SVOD Kernel<br/>Contracts, registry, plugin lifecycle"]
    S["Static plugins<br/>Compiled into the product"]
    D["Dynamic plugin host<br/>Packages, queries, commands"]
    X["External plugin process<br/>Rust SDK / gRPC v3"]
    P --> H
    P --> S
    H --> K
    H --> S
    S --> K
    H --> D
    D --> K
    D <-->|"Unix sockets"| X
```

- **Kernel:** shared types and service contracts, a registry, and plugin lifecycle management.
- **Host:** an Axum-based HTTP runtime that assembles the application, routes, middleware, and migrations.
- **Product:** supplies its own object schema, roles, business logic, and plugin list.
- **Static plugins:** provide reusable capabilities as Rust crates linked into the product. A plugin manifest declares dependencies and compatibility requirements, which are checked at startup.
- **Dynamic plugins:** run as separate trusted processes and communicate through a versioned gRPC protocol. The host checks declared capabilities and access permissions; process separation is not a general-purpose sandbox.

Products can use only the modules they need. The same kernel contracts allow plugins to be reused across different applications.

## Explore the platform

### Core components

| Repository | What it provides |
| --- | --- |
| [svod-kernel](https://github.com/svod-platform/svod-kernel) | Contracts, service registry, domain types, plugin lifecycle |
| [svod-host](https://github.com/svod-platform/svod-host) | HTTP runtime, routing, security layers, startup and migrations |
| [svod-tracing](https://github.com/svod-platform/svod-tracing) | Shared trace context across services and plugin processes |

### Authentication and access

| Repository | What it provides |
| --- | --- |
| [svod-plugin-auth](https://github.com/svod-platform/svod-plugin-auth) | Authentication, sessions, OIDC, API tokens |
| [svod-plugin-rbac](https://github.com/svod-platform/svod-plugin-rbac) | Roles, groups and permission grants |
| [svod-plugin-audit](https://github.com/svod-platform/svod-plugin-audit) | Configurable request auditing |

### Infrastructure and persistence

| Repository | What it provides |
| --- | --- |
| [svod-plugin-cache-redis](https://github.com/svod-platform/svod-plugin-cache-redis) | Redis caching, shared quotas and limits |
| [svod-plugin-files-s3](https://github.com/svod-platform/svod-plugin-files-s3) | S3-compatible object storage |
| [svod-plugin-jobs-pg](https://github.com/svod-platform/svod-plugin-jobs-pg) | PostgreSQL-backed durable job queue |
| [svod-plugin-scheduler](https://github.com/svod-platform/svod-plugin-scheduler) | Periodic task scheduling |
| [svod-plugin-settings](https://github.com/svod-platform/svod-plugin-settings) | Application settings and runtime configuration |
| [svod-plugin-observability](https://github.com/svod-platform/svod-plugin-observability) | Service diagnostics and observability |

### Events and notifications

| Repository | What it provides |
| --- | --- |
| [svod-plugin-eventbus](https://github.com/svod-platform/svod-plugin-eventbus) | Event publication and delivery |
| [svod-plugin-event-notifications](https://github.com/svod-platform/svod-plugin-event-notifications) | Subscriptions and event notification rules |
| [svod-plugin-notifications](https://github.com/svod-platform/svod-plugin-notifications) | Personal notifications and delivery channels |
| [svod-plugin-sse](https://github.com/svod-platform/svod-plugin-sse) | Real-time server-sent events |

### Data and application APIs

| Repository | What it provides |
| --- | --- |
| [svod-plugin-graphql](https://github.com/svod-platform/svod-plugin-graphql) | Dynamic GraphQL API over the query registry |
| [svod-plugin-history](https://github.com/svod-platform/svod-plugin-history) | Historical data, snapshots and scheduled observations |
| [svod-plugin-catalog](https://github.com/svod-platform/svod-plugin-catalog) | Objects, versions, artifacts and lifecycle management |
| [svod-plugin-platform-api](https://github.com/svod-platform/svod-plugin-platform-api) | Shared application API and configuration endpoints |
| [svod-plugin-i18n](https://github.com/svod-platform/svod-plugin-i18n) | Message catalogs and localization |

### Dynamic plugins and developer tools

| Repository | What it provides |
| --- | --- |
| [svod-plugin-host](https://github.com/svod-platform/svod-plugin-host) | Dynamic packages, process lifecycle, query registry and host services |
| [svod-plugin-host-ui](https://github.com/svod-platform/svod-plugin-host-ui) | Embedded plugin user interfaces and scoped host bridge |
| [svod-plugin-sdk](https://github.com/svod-platform/svod-plugin-sdk) | Rust SDK for dynamic plugins |
| [svod-plugin-protocol](https://github.com/svod-platform/svod-plugin-protocol) | Versioned gRPC contract between host and plugins |
| [svod-plugin-sdk-codegen](https://github.com/svod-platform/svod-plugin-sdk-codegen) | OpenAPI client generation and transport types |

## Getting started

Use a current stable Rust toolchain that supports edition 2024. The repositories use sibling-directory Cargo dependencies; keep compatible revisions together. On Debian/Ubuntu, install the PostgreSQL client development library even if you are only testing the kernel.

```sh
sudo apt-get update
sudo apt-get install -y build-essential pkg-config libpq-dev
```

```sh
mkdir svod-workspace
cd svod-workspace
git clone https://github.com/svod-platform/svod-tracing.git
git clone https://github.com/svod-platform/svod-kernel.git
cargo test --manifest-path svod-kernel/Cargo.toml
```

The kernel unit tests do not require a running database. Next, exercise a real product and plugin through the HTTP host in memory:

```sh
git clone https://github.com/svod-platform/svod-host.git
cargo test --manifest-path svod-host/Cargo.toml --test startup compatible_plugin_starts_in_memory
```

This test builds the router and checks its readiness endpoint without starting PostgreSQL or Redis. To build your own application, implement the [Product contract](https://github.com/svod-platform/svod-kernel/blob/main/src/product.rs) and select the plugins you need.

See the [workspace setup and dependency map](https://github.com/svod-platform/.github/blob/main/docs/workspace.md) to prepare a complete checkout, distinguish build dependencies from runtime services, and choose compatible revisions.

**Where to go next:**

- [Understand the kernel and plugin contracts](https://github.com/svod-platform/svod-kernel)
- [Integrate or migrate a product](https://github.com/svod-platform/svod-kernel/blob/main/SERVICE-MIGRATION.md)
- [Build a dynamic plugin with Rust](https://github.com/svod-platform/svod-plugin-sdk)
- [Explore the gRPC v3 protocol](https://github.com/svod-platform/svod-plugin-protocol)

## Releases

All components and the facade have independent version-tag release workflows. The [release guide and dependency planner](https://github.com/svod-platform/.github/tree/main/release) describe publishing prerequisites, selected dependent releases, manual first-time registration and Trusted Publishing. The initial crates.io registration has not yet been completed.

## Contributing

Issues and pull requests are welcome in the relevant module repository. When changing shared contracts or the plugin protocol, coordinate compatible changes across the affected crates.

## License

The public SVOD components are available under the [Apache License 2.0](https://github.com/svod-platform/svod-kernel/blob/main/LICENSE).

Developed by the SVOD contributors. Applications built on the platform may optionally include **Powered by SVOD**.
