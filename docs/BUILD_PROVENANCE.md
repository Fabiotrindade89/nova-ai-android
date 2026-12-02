# Proveniência — NOVA AI 1.1.3 (versionCode 22)

- Fonte: branch `qa/nova-113-oppo`, commit `ee0d5ea1509a9a97df26362995a1f05620508217`
  (histórico privado não publicado; este repositório contém uma cópia independente).
- Baseline pessoal histórica: `applicationId pt.novaai.oppo.stable`, `versionName 1.1.3`, `versionCode 22`.
- Distribuição pública: `applicationId pt.novaai.oppo.publicrelease`, `versionName 1.1.3`, `versionCode 22`; instalação e certificado separados da versão pessoal.
- Correspondência histórica com a APK pessoal instalada (verificada em 2026-11-28): `versionCode` 22 e os seis
  SHA-256 de `android-prototype/native/{engine.cpp,engine.h,jni.cpp,diagnostics.cpp,
  diagnostics.h,chat_output.h}` coincidem com a cadeia `nova_engine_source_id()` embutida
  em `libnova_local.so`. O código Python da APK está compilado (.pyc) e não foi comparado byte a byte.
- llama.cpp: `https://codeload.github.com/ggml-org/llama.cpp/tar.gz/9048bad8d6e3a0f9f1726e238e451181c7e02613`,
  SHA-256 do tarball `9b921c154548263544e385b28b085685a395b44cfce6f4850df73f27a16dfe73`.
  Extrair com `--strip-components=1` para `android-prototype/vendor/llama.cpp`.
- Dependências de build: Android Gradle Plugin 8.9.2, Chaquopy 17.2.0 (Python 3.14),
  NDK 27.2.12479018, CMake 3.22.1, pypdf 6.21.4.
- Omitido desta publicação: workflows de CI que manipulavam chaves de assinatura e
  artefactos privados, ferramentas de agente de desenvolvimento, sonda QA de dispositivo.
  Mantidos `offline.yml` e `android-integrated-beta-v04.yml`; a distribuição pública acrescentou `android-independent.yml`, sem disponibilizar chaves privadas de assinatura.
- Uma compilação própria exige a chave do respetivo compilador para assinar a APK; nenhuma chave privada é fornecida.

## Distribuição pública — 30/11/2026

- [Release v1.1.3](https://github.com/Fabiotrindade89/nova-ai-android/releases/tag/v1.1.3): APK assinada e pacote de fontes de distribuição.
- [Configuração Android](../android-prototype/app/build.gradle): confirma o identificador público, ARM64, minSdk 26 e código 22.
- [Guia de compilação](distribution/README.md) e [workflow independente](../.github/workflows/android-independent.yml): preparação, build e verificações.
- SHA-256 oficial da APK: `16f2d4002326241e057267b97849458a2b23baddc046d3b87fc29604dcb2c8de`.
- SHA-256 do ZIP de distribuição: `e1413c64a33dcc072de435b26c8cd09c10bd59a90f64ae129963b1bf0503fb73`.
- A release documenta validação física no OPPO Android 13 e alinhamento de 16 KiB verificado estaticamente. Não constitui prova de reprodução byte a byte da APK pública por terceiros.
