# Architecture and decisions

## ADR 1 • One Mac, private pipes

A SwiftPM executable owns a single SwiftUI window. The app calls a bundled, isolated CPython executable via Foundation Process and pipes inside a macOS deny-network profile. There is no HTTP listener, agent protocol or service account. This is an engineering build for a single trusted macOS user. Each request gets a fresh process. That bounds the lifetime of Python, loaders and Metal allocations and permits concurrent read-only polling and job controls. Startup overhead is acceptable for this small model. The app itself has no network client. Worker containment and its limits are described in [the threat model](threat-model.md).

The deployment floor is **macOS 27.0 arm64** for these artifacts. Swift tools 6.0 package syntax, Swift 6.4.2 and Xcode 27.2 built the executable. Installed MLX and mlx-metal 0.33.0 wheels both have the macosx_27_0_arm64 tag. Earlier OS versions require a separate dependency resolution, build and test pass. Read the [Swift documentation](https://www.swift.org/documentation/), [MLX installation notes](https://ml-explore.github.io/mlx/build/html/install.html) and [published MLX wheels](https://pypi.org/project/mlx/0.33.0/).

## ADR 2 • Narrow verified learning task

Knowledge reads authorized files, hashes extension plus original bytes and stores normalized records in FTS5. The planning code maps part and quantity JSON objectives to one validated extraction profile. Only the structured CSV fields feed the teacher. Text documents provide source context for search and do not change the extraction rules. Other supported objectives use excerpt search. Training-required jobs fail if unsupported.

Factory uses a single reviewed [Qwen pack](model-pack-format.md) for sequential teacher and student roles. A deterministic split hashes distinct part IDs before generation. First 12 groups go to final acceptance, next six to diagnostics, next six to validation and the rest to training. The teacher proposes short order lines, never ground truth. A closed vocabulary, exact quantity and part checks, deduplication and a minimum accepted count constrain generation. Deterministic training-only layouts and incomplete requests provide extra coverage. The negative examples omit a single field. Rejected teacher content is discarded. Each accepted example records source row, snapshot ID, group, role messages, label and generator. Renderer files contain only messages.

MLX LM 0.32.2 uses its shipped load_dataset and train_model interfaces with prompt masking and the approved tokenizer template. The direct trainer exposes a metrics callback. The higher-level run function in this version replaces its callback with a reporting integration. No reporting service is configured. See [MLX LM](https://pypi.org/project/mlx-lm/0.32.2/) and the [upstream LoRA guide](https://github.com/ml-explore/mlx-lm/blob/main/mlx_lm/LORA.md). The installed version and lock take precedence over the moving guide.

Student defaults are BF16 base, rank 8, scale 20, dropout 0, final 12 layers, Adam, learning rate 0.00003, batch 4, 192 token context, 90 steps, seed 7. Optional compact mode applies MLX LM affine 4-bit group-64 quantization in memory to the verified base on each student load. Teachers stay BF16. Sequential sessions release Python references and clear MLX cache. The CLI and app use the same engine.

Assurance compares greedy outputs against labels derived from held-out CSV rows. It rejects additional fields, duplicate keys, numeric coercion and commentary. Only diagnostic failures steer one optional corrective round from the base. Both candidates remain on disk. A diagnostic tie favors more correct abstentions, then the earlier round. Final selection precedes candidate acceptance evaluation. Version 0.2 also requires a second frozen synthetic-transfer-v1 suite with four complete-order layouts, mixed digit widths and independent missing-field probes. It avoids identifiers and quantities from the selected data. Source-based and transfer scoring are separate. Baseline and selected candidate use identical prompts and precision, with no retrieval. Qualification requires 15/16, four correct abstentions and no newly failed case in **each** suite, plus integrity checks. Intervals are nominal Wilson 95% estimates. Cases share templates and some part IDs, so independence is imperfect. This limited gate cannot establish general accuracy.

Runtime loads the exact verified base plus the selected adapter. No tools or external effects are available. Search ranks quoted terms via SQLite FTS5, filters by selected snapshot IDs and returns up to three verbatim excerpts with record locations. Search has no measured QA score.

## ADR 3 • Journal and recovery

SQLite uses WAL, user_version 1, create-if-missing checkpoint migration, private workspace permissions and a process-scoped flock. A newer unknown schema fails closed. Snapshot IDs are SHA-256, job and model version IDs are UUIDs, row numbers and snapshot IDs identify evidence, and audit sequence plus Unix seconds order events. Policy is read per request. The plan pins source IDs, worker hashes, dependency versions and budgets. Stage receipts bind immutable dataset and adapter hashes to jobs. The evaluation report is itself hashed in SQLite. Queries check report and adapter integrity. Files are staged with atomic rename. State and audit updates share transactions. Containers for future scenario profiles, per-user ACLs and independent deployment records have no implementation yet.

Queued → Running → Indexed, Experimental, Qualified or Failed. Running may enter Pausing → Paused → Running or Cancelling → Cancelled. A new lock holder recovers a stale running job to Paused. In-progress generation rechecks saved proposals. Completed stages use checked receipts. A partially trained round starts again from the base and seed. There is no optimizer-state restoration. Pause and cancel are cooperative at model and progress boundaries. The 30-minute default includes paused time. A hard worker crash may need Refresh. Explicitly deleting a job frees its artifacts. Separate exports survive deletion.

## Pipe protocol v1

One UTF-8 JSON request line up to 65,536 bytes per process. One JSON response containing version and result or error with code blocked or worker. The initial recover operation tests readiness, then state polls the persistent journal. Each call reconnects. A version mismatch fails. No automatic replay of mutating requests. Worker alarms bound normal requests to 120 seconds and jobs to policy. Native stalls can delay Python signal handling.

| Method | Input and behavior |
|---|---|
| state, recover | Current jobs, newest events first, snapshots, pack presence, free bytes. Recovery requires the workspace lock. |
| add, install | Local paths array for sources or path for one pack folder. |
| create | text, mode auto or train, sources array of snapshot IDs. Runs synchronously in its own worker. |
| pause, cancel, resume | Job id. Controls can run while another worker trains. |
| examples, chat | Job id. Chat also takes text and requires preview true for experimental versions. |
| export | Job id and approved parent path. Creates a fresh subfolder. |
| remove, delete | Source ID or job ID respectively. Reverse dependencies block source removal. |
