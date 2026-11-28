# Proveniência — NOVA AI 1.1.3 (versionCode 22)

- Fonte: branch `qa/nova-113-oppo`, commit `ee0d5ea1509a9a97df26362995a1f05620508217`
  (histórico privado não publicado; este repositório contém uma cópia independente).
- `applicationId pt.novaai.oppo.stable`, `versionName 1.1.3`, `versionCode 22`.
- Correspondência com a APK instalada (verificada em 2026-11-28): `versionCode` 22 e os seis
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
  Mantidos apenas `offline.yml` e `android-integrated-beta-v04.yml` (sem assinatura; este último é lido por um teste).
- A assinatura da APK exige uma chave do próprio compilador; nenhuma é fornecida.
