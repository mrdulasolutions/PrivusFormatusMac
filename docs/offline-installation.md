# Offline staging and installation

This is a development build for testing on a controlled Mac. No software on the destination needs to contact an account or package server. **Distribution remains blocked** on publisher signing, notarization, license review, platform hardening and disconnected clean-host testing. Do not bypass Gatekeeper.

## Connected staging Mac

Use Apple Silicon, macOS 27, Xcode 27.2, and uv 0.13.5. Use a trusted copy of this repository. Inspect the lock, policy, release scripts and pack manifest before running. Only bootstrap and stage-pack require external dependency or model access.

```sh
scripts/bootstrap-dev
scripts/stage-pack
scripts/test-offline
scripts/build-offline-bundle
```

The build prints an absolute app path. The sibling release.json, release.sig, development.pub, inventory.json, approved.json, ZIP and SHA256SUMS stay in a fresh directory under dist. The pack is separate at .stage/base. The builder stages [uv-managed standalone CPython](https://docs.astral.sh/uv/concepts/python-versions/) 3.12.15, locked site packages, engine and sample files under Resources. It ad-hoc signs native libraries, Python and the app, runs deep strict verification and exercises the bundled worker under network denial. It emits a simple Python-package SBOM. The inventory is incomplete for embedded native/transitive libraries. Rebuilding is scripted, not guaranteed byte-identical.

Record the new public key over an independent trusted channel at build time. The ephemeral private key is discarded. A key next to an untrusted archive provides no independent provenance. The staging admin must verify the signature, hashes, build number and pack before handoff and again from the actual transfer media using a trusted verifier. For this development workflow, run the following on a verification station with the trusted build tools. Set STAGE to the output directory and PIN to the separately authenticated public key.

```sh
engine/.venv/bin/python -I scripts/seal.py verify "$STAGE" "$PIN"
engine/.venv/bin/python -I -B engine/entry.py verify "$PWD/.stage/base"
codesign --verify --deep --strict "$STAGE/Privus Formatus.app"
scripts/test-offline "$STAGE/Privus Formatus.app"
scripts/benchmark-local "$STAGE/Privus Formatus.app"
scripts/test-recovery "$STAGE/Privus Formatus.app"
```

Transfer only approved media. Scan under organizational policy. For an authorized local development test, extract the verified archive to an approved local application folder and place the verified flat pack on the local home volume. Open Settings and select Import pack. The worker pins the pack independently, stages and rechecks it. Retain license and manifest files. No Python, uv or Xcode setup is part of end-user operation. Bring model packs in separately from app updates.

## Policy

The optional policy.json lives directly under ~/Library/Application Support/Privus Formatus with the app closed. Use a private 0700 workspace. Example defaults follow. Replace empty arrays with canonical absolute directories on the approved home volume to narrow scope. Empty lists allow any supported location selected by the user within the built-in restrictions. Include bundled Samples if using that shortcut. Settings are trusted local configuration, editable by that user. They cannot turn on networking or tools. This is no substitute for managed enterprise policy.

```json
{"roots":[],"destinations":[],"allowExport":true,"maxSeconds":1800,"steps":90,"rounds":2,"compact":false}
```

Only positive budgets up to those ceilings are accepted. Compact selects an experimental 4-bit student. Changing plan settings can invalidate resume. Export requires an explicit parent directory. There are no services, publication, feedback training, synced policy, retention timer or automatic updates. A user can explicitly delete artifacts. See [data handling](threat-model.md).

## Production and updates

Before general distribution, move nested code into Apple-supported locations as necessary, audit Mach-O dependencies, establish a persistent offline release trust root and replace development signing. Sign nested code inside out and the outer app with a valid Developer ID, hardened runtime and timestamp. Submit the archive with notarytool from staging, review the result, staple the ticket to the app, validate it and rearchive before signing the final transfer manifest. Follow Apple's [bundle layout](https://developer.apple.com/documentation/bundleresources/placing-content-in-a-bundle), [packaging](https://developer.apple.com/documentation/xcode/packaging-mac-software-for-distribution) and [notarization](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution) guidance. No such distribution credentials or ticket were used here.

For updates, quiesce workers, retain an encrypted consistent backup, compare versions against the approved inventory and repeat verification manually. Reject rollback except by explicit administrator decision. Test migrations and restore the previous application with its matching backup if validation fails. The app has no updater.
