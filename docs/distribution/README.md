# NOVA AI 1.1.3 public distribution — build guide

> **Binary distribution remains suspended.** See the [31 December source supplement](SOURCE-SUPPLEMENT.md) and [issue #9](https://github.com/Fabiotrindade89/nova-ai-android/issues/9).

The public distribution uses package ID `pt.novaai.oppo.publicrelease`, version 1.1.3 (22), Android API 26+ and ARM64. This ID provides a separate installation and data directory. The release candidate restores the Android source for the existing 1.1.3 app and changes the packaging identity, native path metadata, 16 KiB alignment and notices.

The Android HTML generated during staging has SHA-256 `e18ef23fca7617dd08213bd282eebfd5a8833de468ac70678e8ed8d349581666`. The build checks that the APK includes the staged asset bytes, normalized bytecode from the 16 staged Python modules and the native source fingerprints.

## Build inputs

Use Linux x86-64, Java 17, Python 3.14.8, Gradle 8.11.1, Android API 35, Build Tools 35.0.0, NDK 27.2.12479018 and CMake 3.22.1. The [workflow](../../.github/workflows/android-independent.yml) records the exact download checks and commands. The public repository uses standard GitHub-hosted Ubuntu runners for this build.

Prepare the pinned llama.cpp sources with the revision and SHA-256 in [BUILD_PROVENANCE](../BUILD_PROVENANCE.md). For a manual build, run the following commands in a fresh checkout after installing the SDK and dependencies.

```sh
NOVA_OFFLINE=1 python3 evaluations/run_tests.py
python3 tools/android_public_stage.py
python3 tools/generate_nova_launcher_icon.py
gradle -p android-prototype :app:assembleRelease --no-daemon --max-workers=2
```

For a reproducible unsigned APK, run `export SOURCE_DATE_EPOCH="$(git log -1 --format=%ct)"` and `python3 tools/normalize_build_mtimes.py "$PWD" "$SOURCE_DATE_EPOCH"` after the staging and icon steps and before Gradle. The Gradle build sorts the keys of `assets/chaquopy/build.json`. The [reproducibility workflow](../../.github/workflows/android-reproducibility.yml) compares six builds on three runners. It proves reproducibility only for the same source commit and runner image, and does not make the already published 1.1.3 APK reproducible.

The workflow also checks the APK identity, native and ZIP alignment, assets and build metadata. The owner of the public distribution can sign a verified candidate offline using a dedicated key. Keep separate keys for the public and personal installations. Record the artifact hash, signing certificate and exact source revision with a future distribution.

## Corresponding Source and notices

The workflow stages the project GPL text, the [third-party notices](third-party-notices/THIRD-PARTY-NOTICES.md) and the two SHA-256-verified notices from the exact Android NDK. The review must reconcile the final contents and dependencies with those notices. Make equivalent, free access to the exact Corresponding Source and the applicable installation information available with any approved binary distribution.

The historical release was published on 30 November 2026 and moved to draft on 10 December 2026 to suspend further binary distribution. The [historical source tag](https://github.com/Fabiotrindade89/nova-ai-android/tree/v1.1.3) and [correction notice](2026-12-09-CORRECTION-NOTICE.md) remain public. The original assets are retained, not offered for download. Complete source availability and legal obligations remain under review in [issue #9](https://github.com/Fabiotrindade89/nova-ai-android/issues/9). The RC review instructions below are historical build and validation procedures, not an installation prerequisite.

For the RC review, the workflow uploads only an encrypted unsigned APK when the repository variable `NOVA_RC_FREE_ARTIFACT_STORAGE` is explicitly set to `true` after confirming the free storage allowance. The upload is capped at 50 MiB of input and retained for one day. The transport certificate here contains only a public key. Reviewers should compare the decrypted APK hash with the run log.
