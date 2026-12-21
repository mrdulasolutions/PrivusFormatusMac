# Implementation plan and risks

1. Inspect the host and dependency APIs, lock the ARM runtime and prepare a single approved Qwen pack outside the app. Prove Metal device access.
2. Build a bounded purchase-order task. Test grouped allocation, teacher grounding, rendered messages, missing fields and exact JSON evaluation. Run MLX LM on fictional data, reload and compare adapters before adding other tasks.
3. Add private SQLite snapshots, lexical search, a durable job journal, audit, export and pipe protocol. Test stop, restart, input rejection and corrupted artifacts.
4. Connect the four SwiftUI destinations. Build a relocatable app with notices, inventory and integrity checks. Exercise the bundled path and compare with development.
5. Require disconnected clean-host testing, external traffic observation, accessibility checks, distribution trust and independent benchmarks before release. Add connector families and authenticated interoperability behind these gates.

## Risk register

| Risk | Mitigation and release test |
|---|---|
| Small teacher changes facts | Only supply structured fields. Verify each proposal independently and reject contradictions. Measure attrition. |
| Label leakage or tiny tests | Split on part before generation. Separate diagnostic and locked formats. Report sample counts, uncertainty and regressions. Require fresh business tests. |
| Resource pressure or crash | One heavy job, bounded context and rounds, preflight, journal, restart at safe boundaries. Measure peak memory. |
| Untrusted files or accidental disclosure | Flat signed packs, narrow parsers, restricted paths, private workspace, denied network, host controls. Test malicious input. |
| Runtime portability and signing | Check actual Mach-O targets and bundled imports, test relocation, keep Developer ID and clean Mac verification as independent release gates. |
