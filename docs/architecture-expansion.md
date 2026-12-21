# ADR 001 · Community engine and private management

## Audit and migration plan · 2026-12-21

The original Mac application continues in mrdulasolutions/PrivusFormatusMac. Its Community release operates independently. The optional assurance command uses the adjacent mrdulasolutions/PrivusFormatusCore package.

1. Introduce PrivusFormatusCore beside the checkout. Start with backend contracts, assurance and an opt-in enterprise message boundary. A developer command adapts the current MLX session and grading functions. Leave production IPC, SQLite, training, source formats and the SwiftUI build untouched.
2. Compare all four routes with new synthetic orders and a frozen read-only reference. Preserve failures. After parity tests move grouping, validation, planning and workflow into Core by dependency injection. Replace the fcntl lock, Metal checks, pack paths and Keychain with platform adapters. Bundle a reviewed Core revision inside each release before enabling the new path in production. Retain standalone offline operation and the existing rollback bundle.
3. After review, pin actual approved child commits under the private PrivusEnterprise parent. Make enrollment optional and client initiated. Start with offline policy validation, then identity, mutually authenticated sync, inventory and signed model distribution. Verify two isolated devices before scaling.
4. Windows and Linux start as unsupported adapter contracts. Gate each on native install, credentials, accelerator detection, training, validation, export and offline tests.

## Local integration

From the Mac root run `scripts/assure-community ABSOLUTE_WORKSPACE JOB_ID` against a completed fictional verification job, with the trusted Core checkout beside this repository. It emits aggregate evaluation JSON to stdout. The command leaves the original job decision unchanged. Never upload a workspace, model, pack, audit log or prompt. Apache-2.0 applies only to Community code the owner can license. Proprietary governance and all server implementations stay outside Community.

## Release boundary

Review each tracked path and its history. Exclude caches, staging, exports, third-party weights, credentials and customer materials. Reconcile attribution for every locked dependency and review the model license separately. Fail the release on unreviewed source or unpublished gitlinks. Do not enable network features in the default UI.
