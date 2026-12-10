# NOVA AI

*A [Trinverge Labs](https://github.com/trinverge-labs) project.*

**Your AI assistant on Android — local first, online when you choose.**

NOVA AI is an independent, open-source Android project exploring how useful AI can run directly on a smartphone, without requiring a cloud subscription or a separate Termux session for normal app use.

[**Review NOVA AI 1.1.3 release status**](https://github.com/Fabiotrindade89/nova-ai-android/issues/9) · [Historical source and correction notice](docs/distribution/2026-12-09-CORRECTION-NOTICE.md) · [Roadmap](ROADMAP.md) · [Português](#português)

**Historical public release:** 1.1.3 (build 22), published 30 November 2026. Android 8.0+ (API 26), ARM64. APK: approximately 30 MB. Models are not bundled.

**Release assurance:** approved with caveats; further binary distribution and promotion remain on hold pending [issue #9](https://github.com/Fabiotrindade89/nova-ai-android/issues/9). The historical binary release was moved to draft on 10 December 2026; its source tag and correction notice remain available. No binary distribution is authorized.

## What you can do today

| Capability | Status |
| --- | --- |
| Local AI chat using compatible GGUF models and llama.cpp | Offline chat validated on a physical OPPO running Android 13 |
| Optional online AI through OpenRouter | Manually confirmed by the project owner; provider availability and pricing vary |
| Standalone Android app | Installation, cold start and interface validated on the same device |
| Persistent settings and local state | Persistence after restart validated on the same device |

NOVA is an early public release, not a fully validated replacement for every cloud assistant. Local performance and model compatibility depend on your phone, available memory, storage and model. No paid NOVA subscription is required; external providers may charge for their services.

## Distribution status

Binary downloads are suspended pending [release assurance issue #9](https://github.com/Fabiotrindade89/nova-ai-android/issues/9). For historical source and license information, consult the [source tag](https://github.com/Fabiotrindade89/nova-ai-android/tree/v1.1.3) and [correction notice](docs/distribution/2026-12-09-CORRECTION-NOTICE.md). The installation guide describes historical procedures, not a recommendation to obtain the withdrawn binary.

The public package is `pt.novaai.oppo.publicrelease`. It is separate from the original personal installation. Do not expect data or settings to migrate automatically.

## Privacy and limitations

- Local inference can operate without internet access after the model is available. Model downloads and online features may require connectivity.
- Online requests may transmit prompts and relevant context to the selected provider. Review its policies and pricing before sharing sensitive information.
- Free online models and quotas are provider-dependent; zero-cost usage was not independently verified.
- Offline answers can still be wrong. No accuracy, universal device compatibility or security guarantee is implied.
- 16 KiB page-size compatibility was checked statically, not on physical 16 KiB hardware.

## Development and evidence

- [Changelog](CHANGELOG.md) — public release history.
- [Roadmap](ROADMAP.md) — what is available, what remains unverified, and planned work.
- [Build provenance](docs/BUILD_PROVENANCE.md) and [distribution build guide](docs/distribution/README.md) — source, dependencies, packaging and signing.
- [GitHub Actions](https://github.com/Fabiotrindade89/nova-ai-android/actions) — automated checks; these are not a substitute for device testing.
- [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md) — how to help or report problems.

The source is available under [GNU GPL v3](LICENSE); see also [third-party notices](docs/distribution/third-party-notices/THIRD-PARTY-NOTICES.md). The historical source tag remains public; see the correction notice for source references and outstanding limitations. No private signing keys, personal data or model weights are distributed.

To run offline regression checks from a fresh source checkout:

```sh
NOVA_OFFLINE=1 python3 evaluations/run_tests.py
NOVA_OFFLINE=1 python3 evaluations/test_installed_smoke.py
```

For Android compilation, use the distribution build guide above. A self-built APK needs your own signing key; matching the official signed APK byte-for-byte is not claimed.

## Help shape NOVA

Review the source and documentation, or share reproducible observations from an existing installation. [Open an issue](https://github.com/Fabiotrindade89/nova-ai-android/issues) with your Android version, device model, NOVA version and reproducible steps. Use synthetic data; never share credentials or private conversations.

NOVA AI is an independent project, not affiliated with any model provider.

## Português

**NOVA AI — assistente de inteligência artificial para Android, com execução local e ligação online opcional.**

A versão pública 1.1.3 (build 22) foi lançada em 30 de novembro de 2026. Permite conversar com modelos GGUF compatíveis no próprio telemóvel e utilizar modelos online através da OpenRouter, se o utilizador optar por isso. Não exige uma subscrição NOVA nem uma sessão Termux separada durante a utilização normal.

[**Consultar estado da release**](https://github.com/Fabiotrindade89/nova-ai-android/issues/9) · [Código-fonte histórico e aviso de correção](docs/distribution/2026-12-09-CORRECTION-NOTICE.md) · [Instruções de instalação](docs/INSTALL.md) · [Histórico](CHANGELOG.md) · [Plano de desenvolvimento](ROADMAP.md)

**Estado:** aprovada com ressalvas. A promoção e nova distribuição de binários estão suspensas até decisão registada na issue #9. A release binária histórica foi convertida em rascunho em 10 de dezembro de 2026. A tag de código-fonte e o aviso de correção permanecem públicos.

Requisitos: Android 8 ou superior, ARM64 e espaço adicional para os modelos. A instalação, o arranque, a interface, as definições, a conversa offline e a persistência após reinício foram validados num OPPO com Android 13. A utilização online foi confirmada manualmente pelo proprietário; os custos e a disponibilidade dos fornecedores não são garantidos. O desempenho depende do equipamento e do modelo. Os pedidos online podem transmitir dados ao fornecedor escolhido.

O código é aberto sob GPL v3. A aplicação está numa fase pública inicial: feedback e relatos de incompatibilidades são bem-vindos nas [Issues](https://github.com/Fabiotrindade89/nova-ai-android/issues). Não envies dados pessoais nem chaves de acesso.
