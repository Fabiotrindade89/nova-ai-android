# Changelog / Histórico de versões

This log records public releases, not every internal experiment. / Este histórico regista versões públicas, não todas as experiências internas.

## 1.1.3 (build 22) — 2026-11-30

[Official release, APK, source bundle and checksums](https://github.com/Fabiotrindade89/nova-ai-android/releases/tag/v1.1.3)

- First public Android binary distribution of the existing 1.1.3 application.
- Dedicated public package ID and distribution certificate, separate from the personal installation.
- Local GGUF chat using llama.cpp and optional online inference through OpenRouter.
- Android 8.0+ / ARM64 packaging, with static 16 KiB alignment checks and verified v2/v3 signatures.
- Release notes record physical-device validation of installation, cold start, UI, settings, offline chat and persistence after restart.
- Included corresponding source distribution bundle and third-party notices.

Known limitations: online zero-cost usage was not independently verified; physical 16 KiB hardware and a broad device matrix were not tested.

## Documentation — 2026-12-02

Updated public onboarding, installation instructions, development roadmap, source provenance and security guidance to reflect the existing release. Documentation only; no new APK or version number.

Earlier engineering snapshots are retained in [docs](docs/), but are not presented as public binary releases.
