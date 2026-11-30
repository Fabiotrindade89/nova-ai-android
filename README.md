# NOVA AI

A personal AI assistant for Android, exploring local language-model inference on smartphones alongside optional online inference.

## What you can do

- Explore on-device language-model inference with llama.cpp and compatible models.
- Choose optional online inference when connectivity and provider access are available.
- Use the Android interface without Termux during normal operation.

Model speed, memory usage and answer quality depend on the device and model. Offline inference is not a guarantee of accuracy; online requests may send content to the selected provider.

## Project goals

- Run compatible local models without an internet connection.
- Keep online inference optional and user-configurable.
- Provide a simple Android interface without requiring Termux during normal use.
- Make privacy, resource limits and model compatibility explicit.

## Release status

A working personal prototype exists. This repository now publishes the audited source of **NOVA AI 1.1.3** (versionCode 22) under the **GNU GPL v3** (see `LICENSE` and `NOTICE.md`). No APKs, signing keys, models, databases or backups are included; you must build and sign the app yourself. Provenance and the pinned llama.cpp revision are in `docs/BUILD_PROVENANCE.md`. Earlier project documentation is in `docs/`; the original source-branch README is `docs/upstream/NOVA_SOURCE_BRANCH_README.md`.

## Getting started

Clone the public source repository:

```sh
git clone https://github.com/Fabiotrindade89/nova-ai-android.git
cd nova-ai-android
```

For Android build prerequisites, the pinned native dependency and signing requirements, see [Build provenance](docs/BUILD_PROVENANCE.md). A complete independently verified build procedure and downloadable APK are not yet available.

### Tests

```sh
NOVA_OFFLINE=1 python3 evaluations/run_tests.py   # 393 tests, offline, no provider calls
NOVA_OFFLINE=1 python3 evaluations/test_installed_smoke.py
```

The Android build (`android-prototype/`, Gradle + Chaquopy + NDK) was not rebuilt as part of this release audit.

## Community

Read the [contribution guide](CONTRIBUTING.md) and [security policy](SECURITY.md) before submitting changes or reporting vulnerabilities.

Questions and suggestions are welcome through [GitHub Issues](https://github.com/Fabiotrindade89/nova-ai-android/issues). Please do not include credentials or personal data. Contributions are accepted under the same GPL v3 license.

NOVA AI is an independent project, not an official product of any model provider.

## Português

Assistente pessoal de inteligência artificial para Android, com inferência local e opção de utilização online. O código-fonte auditado da versão 1.1.3 está disponível sob GPL v3. A compilação Android não foi repetida nesta auditoria; não são disponibilizadas APKs nem modelos neste repositório. Sugestões são bem-vindas através das Issues.
