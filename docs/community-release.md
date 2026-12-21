# Mac Community pre-release

PrivusFormatusMac 0.2 is a source-only developer release. The adjacent Core API 1 checkout is required only by the assurance developer command. No production client registration, credential handling or networking has been added. Existing standalone builds continue to use their own local engine.

## Source and dependency review

Owned Community components use Apache-2.0. The owner confirmed the source review and Apache-2.0 rights for this release. Preserve the notices of each library and model. Exact platform dependencies are in engine/uv.lock and the packaged inventory. MLX 0.33.0, MLX LM 0.32.2 and arm64 CPython 3.12.15 target this macOS 27 build. Qwen2.5 0.5B Instruct is a separate imported pack, with revision and license pinned in engine/formatus/approved.json. Neither the pack nor derived weights belong in public Git history. Review new source and licenses before each publication. Binary distribution requires separate review.

## 0.2 update

The revised adapter passed both 16-case fixture suites. The [regression rerun](evidence/v2/regression.json) on the previously seen challenge scored 16/16 for the adapter and 15/16 with retrieval. The latter failed the abstention gate. See [implementation status](implementation-status.md) for limits and hardware evidence.

## Historical 0.1 four-route check · 2026-12-21

Apple M4 Pro, developer shell, real local MLX inference under a network-deny profile. The command in architecture-expansion.md read a completed fictional Northwind job in SQLite immutable mode. Its LoRA adapter SHA-256 was 433586e305e498430e0688dbcfcf695745eba85a48dc2c28ce52635d32616cc1. It performed no new training. The original evaluation had passed 16/16 on its own suite. A new suite used unseen four-digit part IDs, three-digit quantities, alternate wording and a 12 complete / 4 incomplete split. Retrieval used SQLite FTS5 over handbook lines only. Each matched route received the same evidence. This is a small stress test, with no claim of statistical independence across templates.

| Route | Diagnostics | Held out | Missing-field errors | Gate |
|---|---:|---:|---:|---|
| Base | 2/8 | 4/16 | 0 | Failed |
| Base plus retrieval | 2/8 | 4/16 | 0 | Failed |
| LoRA | 8/8 | 4/16 | 0 | Failed |
| LoRA plus retrieval | 8/8 | 2/16 | 2 | Failed |

Training was required. Diagnostics selected LoRA on a tie. The application’s earlier decision remains in its original journal. The new runner recommends no deployment. The new data varies several factors together, so it cannot isolate the cause. Build separate diagnostic families for numeric width and phrasing, improve coverage, then lock another independent suite. Keep this result in the regression record. Do not feed its prompts into training.

Run `scripts/assure-community "$WORKSPACE" "$JOB_ID"` with the absolute workspace and job ID from a completed fictional benchmark. Close the job first. The runner rejects a live WAL, mismatched inputs, incorrect pack, modified adapter or altered report.
