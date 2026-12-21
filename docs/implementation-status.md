# Implementation status • 0.2.0 • December 21, 2026

**Development build.** A real MLX adapter passed two small fixture suites. Production release, the full native acceptance demonstration and broader business capability remain unverified. No milestone is declared fully complete.

## Local delivery

The source repository excludes the app, ZIP, model pack, binary signatures and exported adapters. Follow the [local build instructions](offline-installation.md) to generate a new development bundle in dist. Earlier 0.1 builds are historical experiments. Do not deploy those versions.

The [signed development manifest](evidence/v2/release.json) covers the ZIP, pack descriptor and package inventory. Its independently recorded development public key is 3e78199ebd920b6e9e44d680c16f223ca17df1f9f611ba14573565b14585ca9f. Authenticate this record before trusting it. Ad-hoc code signatures and test keys have no verified publisher identity.

## Measured results

Hardware was Apple M4 Pro, 24 GiB unified memory, macOS 27.2.1 build 26B131. Tools were Swift 6.4.2, Xcode 27.2, uv 0.13.5 and standalone CPython 3.12.15. The [locked runtime](../engine/uv.lock) includes MLX and mlx-metal 0.33.0, MLX LM 0.32.2, transformers 5.27.1, psutil 7.2.2 and cryptography 49.0.0. See [inventory](evidence/v2/inventory.json) for additional packages. All runs used the same signed original Qwen2.5 0.5B Instruct pack. No paid provider or live client data was used.

| Experiment | Base | Selected adapter | Decision |
|---|---:|---:|---|
| [First pilot](evidence/initial.json), orders.csv, batch one, higher learning rate | 4/16 | 4/16 | Failed. Malformed responses. Diagnostics 0/8 then 2/8. |
| First attempt with acceptance.csv | Baseline run | No adapter | Insufficient teacher acceptance. Added a bounded third phrasing attempt. |
| [Second pilot](evidence/intermediate.json), batch four and smaller updates | 4/16 | 12/16 | Failed all four missing-field cases. |
| [0.1 verification.csv, relocated worker](evidence/relocated.json) | 4/16 | 16/16 | Original single fixture passed. Earlier packaged and development runs used the same test. |
| [0.1 supplemental challenge](evidence/extra.json) | 4/16 | 4/16 | Failed on different widths and forms. With retrieval the adapter scored 2/16. No deployment. |
| [0.2 mixed-orders.csv](evidence/v2/report.json), source holdout | 4/16 | 16/16 | All four abstentions correct. |
| 0.2 separate synthetic-transfer-v1 | 2/16 | 16/16 | All four abstentions correct. Both gates passed. |
| [0.2 Community regression rerun](evidence/v2/regression.json) | 4/16 | 16/16 | Previously seen suite. Adapter plus retrieval scored 15/16 with one abstention regression and failed. |
| [0.2 compact recovery](evidence/v2/compact.json), verification.csv | 1/16 and 2/16 | 9/16 and 10/16 | Experimental on both suites. Different training data and precision prevent causal comparison. |

The v0.2 run used 112 fictional rows. Of 88 training groups the teacher supplied 76 accepted proposals per round. Invalid proposals counted 45 then 64 across attempts. The 168-example first round scored 6/8 on diagnostics. Correction added alternate structured layouts, with 256 examples and 8/8 on diagnostics. Each round ran 90 optimizer steps. The selected second round trained 5,924 supervised tokens in 11.924 seconds. Final reported training loss was 0.0000813. The ML workflow took 63.361 seconds excluding import, export and startup, with 2.04 GB peak MLX memory, excluding non-MLX process and system allocations. The [export](evidence/v2/manifest.json) is an 8.8 MB adapter plus config, report and license. Its adapter SHA-256 is 25cca47dd33faafe3b3b9b459b45949340ca0843bc69fdfd5a4a8199da4ef6ef. The smoke probe extracted CK-620 and 27. Pre-export and reloaded output matched. All four export payload hashes were checked after copying.

A 16/16 result has a nominal 95% Wilson interval of roughly 81–100%. Template correlation limits inference. Repeated evaluations, earlier failure analysis and changed sample composition mean these results do not measure unseen business performance. The old challenge was used as regression evidence only. Reported scores are deterministic JSON comparisons, with no judge model.

## Test and delivery matrix

| Capability | State | Limits or next gate |
|---|---|---|
| SwiftUI window, four destinations, sample shortcut, picker and drop, charts-free progress, source selection, library, chat and controls | Release compiled. Swift handshake verified. | Computer Use was not approved for this app. No rendered desktop, VoiceOver, drag/drop, actual clicks, keyboard, appearance or full relaunch test. |
| Worker, journal, IPC and events | Tested via commands and packaged Swift handshake | Single-user, single workspace. No long-lived gateway. |
| Local import, new snapshots, FTS5 source filtering and citations | Implemented. TXT, CSV, JSONL and negative cases tested. | Limited parser coverage. Markdown and JSON happy paths still need dedicated tests. See [matrix](connector-sdk.md). |
| Teacher, deterministic curation, split, masked trainer, held-out evaluation, recovery and correction | Real hardware tests | One profile and one approved model revision. No general planner, separate teacher pack, embeddings, calibrated judge or task-specific tool execution. |
| Model management | Version list, preview, delete, manual selection and export implemented | No publishing, deployment rollback pointer, merge, feedback capture or streaming. No automatic deployment. |
| Budget and hardware | Measured on 24 GiB M4 Pro. Preflight plus one worker lock. | Minimum 16 GiB, 3 GiB available, 5 GiB free are policy estimates. No measured 16/32 GiB tiers, larger model support or reliable ETA. Thermal and pressure UI untested. |
| Crash, pause, cancellation | [Real compact recovery test](evidence/v2/recovery.txt) on extracted v0.2 app | Reruns interrupted training. First test harness raced with prior job during cancellation. Corrected by waiting for a different ID and reran successfully. |
| Storage and policy | Private workspace, restricted paths, job/delete/query/export audit, user-configurable limits | No tamper-resistant audit, managed policy enforcement, key mediation, role separation, automated retention or backup. |
| Offline policy | Kernel denied loopback and documentation IPv4 probes. Python-level denial tested. Both packaged training flows ran under deny rules. | Host remained connected for staging. No packet trace, physical isolation proof or clean second Mac. |
| Packaging and installation | ARM executable and embedded Python tree, ad-hoc codesign verification, ZIP extraction, model signature and release signature checks | No Developer ID, notarization, enterprise signature trust, complete third-party clearance or developer-tool-free installation test. |
| Connectors and protocols | Generic local files only. Optional Community developer comparison. | PDF/OCR, databases, proprietary documents, MCP, A2A, LAN and cloud integrations still planned. |

## Commands and evidence

- scripts/build-offline-bundle compiled 0.2.0 and verified its ad-hoc signature and signed transfer manifest. ZIP SHA-256 was 0c596c3c159c92ad4ead748b7fd9f7fdb22cce6ef2b959f77ca63a4df74df0ce.
- scripts/test-offline with the extracted app passed [23 Python and 4 Swift tests](evidence/v2/tests.txt). The test run included real kernel denial and a read-only handshake. Fast tests use a fake teacher only for isolated curation tests.
- scripts/benchmark-local with the packaged app ran BF16 training, evaluation, persisted reload, chat and export. scripts/test-recovery with the relocated app ran 4-bit student training and fault injection.
- scripts/assure-community with the adjacent Core checkout compared base, retrieval, trained and hybrid routes. This optional comparison never publishes a version.
- An offline dependency re-resolution during version bump lacked cached index entries. The application version was changed in the lock without changing dependencies. uv lock --check --offline --python 3.12.15 passed. A clean staging bootstrap requires connectivity or a separately prepared dependency cache.

See [testing](testing.md) for outstanding acceptance and [threat model](threat-model.md) for required operational controls.
