# Privus Formatus

**The personal AI factory.** Intelligence, formed in private.

M.R. Dula Solutions / Privus · Apple Silicon · macOS 27+ · Development build 0.2

This Apache-2.0 Community repository contains source and fictional test fixtures. Build locally using the instructions below. The optional four-route comparison uses [Privus Formatus Core](https://github.com/mrdulasolutions/PrivusFormatusCore) API 1. The standalone application works without an enterprise server.

This build can make a local MLX adapter that extracts one purchase-order part number and quantity as JSON. It also creates searchable assistants that quote selected records. It has no login, network connector or inference endpoint. The supported training objective is deliberately narrow. Treat every result as a draft and check it against the source.

## Three-step Quick Start

After [administrator setup](docs/offline-installation.md), import the approved Qwen folder once in **Settings → Import pack**.

1. **Connect your data.** In Create, select **Use sample orders** to load the fictional handbook and mixed-orders.csv, or attach authorized local files. For training, include a CSV with part_number and quantity columns, 48–128 distinct parts and one consistent quantity per part. Try AX-123 and 25. The model learns the extraction format from the CSV. The handbook is searchable in a separate search assistant.
2. **Describe your AI.** Use “Create an AI that extracts purchase-order part numbers and quantities into valid JSON.” Automatic recognizes this task. Select **Fine-tune a model** to block search-only results.
3. **Create.** Click **Create AI** or press ⌘ Return. Review actual phases and results in Models. Check both test suites before using a version. Try “Send 27 units of CK-620.” Expect a JSON object with part_number CK-620 and quantity 27. Incomplete requests should give an empty object. Experimental versions require explicit preview. Export includes an adapter that still needs the verified base pack.

For search, select the handbook, use “Find receiving instructions” in Automatic, then ask “Where is the Juniper dock?” Results are excerpts with exact record locations. Indexed means searchable. No model has been trained for this route.

## Developer verification

Run from this repository on the [supported staging Mac](docs/offline-installation.md). Only the first two commands are connected staging steps. The benchmark uses fictional data.

```sh
scripts/bootstrap-dev
scripts/stage-pack
scripts/test-offline
scripts/build-offline-bundle
```

Use the absolute path printed by the builder as APP. The bare SwiftPM binary intentionally requires the packaged runtime.

```sh
scripts/test-offline "$APP"
scripts/benchmark-local "$APP"
scripts/test-recovery "$APP"
```

The training benchmark emits its private output path, evaluation decision and an exported version. Preserve failed decisions. Each run uses a separate workspace. Run the recovery command only on disposable fixtures. It intentionally kills a trainer started by the test.

Read [measured results and open gates](docs/implementation-status.md), [test instructions](docs/testing.md), [architecture](docs/architecture.md), [connector support](docs/connector-sdk.md), [model format](docs/model-pack-format.md), [security](docs/threat-model.md) and [license decisions](LICENSE_OR_LICENSE_DECISION.md). The standalone app does not require an adjacent Core checkout. The optional [Community comparison](docs/community-release.md) does.
