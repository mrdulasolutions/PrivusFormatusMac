# Verification protocol

## Repeatable developer checks

The build and verification commands are in [the setup guide](offline-installation.md). The [test log](evidence/v2/tests.txt) includes Python unittest and Swift Testing. SwiftPM also prints an empty XCTest suite. Count only the Swift Testing summary. Python unit tests include a deterministic fake teacher for renderer and rejection tests only. There is no fake training implementation.

- scripts/test-offline checks kernel network denial against loopback and a documentation-reserved IPv4 address. It runs Python tests under the deny profile. Supplying the packaged app also checks the Swift pipe handshake. The worker's Python audit hook separately rejects name resolution.
- scripts/benchmark-local imports the signed pack, records snapshots and creates the mixed-width model. It closes and reopens the SQLite connection and uses fresh model sessions to chat, copy, verify and compare an export. Inspect both scores, counts, metrics and hashes. Exit success means the experiment completed. The decision may still be Experimental.
- scripts/test-recovery uses an isolated temporary HOME, the real private pipe protocol, verification.csv and the compact policy. It pauses during generation, resumes, kills its trainer after a progress event, recovers from a new process, verifies the dataset receipt timestamp, retrains, checks export reload and cancels a second job. Its official training decision is separate from whether process recovery works.
- scripts/assure-community is a developer-only regression comparison requiring the reviewed adjacent Core API 1 checkout. Pass the absolute benchmark workspace and bare job UUID from the export. It checks original verification.csv or mixed-orders.csv fingerprints, loads a finished job read-only and compares all four inference routes. Prior exposure makes this a regression suite. It cannot establish fresh acceptance accuracy.
- For packaging, verify release.json and the ZIP using the independently pinned development key, expand via ditto -x -k into a new directory and run codesign --verify --deep --strict against the app there. Repeat offline and hardware tests from that copy. For negative checks use disposable copies. Change a manifest byte or weight and require rejection. Never patch a trusted installation.

## Remaining clean-host acceptance

1. Inspect trusted release artifacts on a separate station. Use a fresh supported Mac with no Xcode, user Python, package managers or model cache. Record system version, RAM, GPU, disk and power. Disable external paths under managed policy and independently monitor all network interfaces and relevant processes. Repeat with physically disconnected networking.
2. Launch without login. Verify Offline, tab order, keyboard shortcuts, dark appearance, increased contrast, reduced motion, VoiceOver, resizing, focus and permission prompts. Try unsupported files, drag/drop, no pack, a bad hash, a denied export location and low space. Check plain-language recovery.
3. Follow the README quick start. Verify exact labels against a fresh independently maintained business dataset. Include incomplete inputs, changed layouts and unexpected units. Inspect the event history, adapter bytes and example provenance. Check both acceptance gates, warning labels, preview opt-in and preservation of older versions.
4. Pause, relaunch and resume. Cancel another job. Confirm no orphan lock, unauthorized tool effect or outbound traffic. Verify the local citation, adapter reload and the manifest from a second installation. Remove derived versions, then snapshots. Verify retention and residual backup behavior independently.

Track progress in [implementation status](implementation-status.md). No desktop acceptance or disconnected installation is inferred from worker tests.
