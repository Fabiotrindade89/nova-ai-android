# Install NOVA AI on Android / Instalar no Android

## Historical release — binary distribution on HOLD

- Version: 1.1.3 (build 22), released 2026-11-30.
- Device requirements: Android 8.0+ (API 26), ARM64 (arm64-v8a).
- APK: approximately 30 MB; downloaded local models require additional storage and RAM.
- Public package: `pt.novaai.oppo.publicrelease`.

The historical release was moved to draft on 10 December 2026. Do not seek or redistribute copies from other sources. [Release assurance status](https://github.com/Fabiotrindade89/nova-ai-android/issues/9) · [Historical source and correction notice](distribution/2026-12-09-CORRECTION-NOTICE.md)

## Historical installation procedure / Procedimento histórico de instalação

This procedure is retained for documentation, not as a recommendation to obtain or install the withdrawn APK.

1. Review the current release assurance status and correction notice.
2. For a previously obtained copy, verify the SHA-256 using the value below; a matching hash does not establish legal compliance or approval for distribution.
3. Open the APK through your Android file manager. Android may ask permission for that specific app to install unknown apps. Only allow installation from a trusted source; keep system protections enabled and remove that permission afterwards.
4. Launch NOVA AI. Use its local model controls to select a compatible GGUF model stored on the device. Models are not bundled and must be obtained separately from a trusted source with an appropriate license.
5. For offline use, test with connectivity disabled after model setup. Online inference is optional and may involve provider fees and data transmission.

The separate public package and distribution signing key are intentional. Existing personal installations are not automatically upgraded or migrated by this APK.

## Verify the download / Verificar a descarga

Expected APK SHA-256:

```text
16f2d4002326241e057267b97849458a2b23baddc046d3b87fc29604dcb2c8de
```

Linux/macOS (in the download directory):

```sh
# Linux
sha256sum NOVA-AI-1.1.3-v22-public.apk
# macOS
shasum -a 256 NOVA-AI-1.1.3-v22-public.apk
```

Windows PowerShell:

```powershell
Get-FileHash .\NOVA-AI-1.1.3-v22-public.apk -Algorithm SHA256
```

If the hash differs, do not install the file. The historical distribution certificate SHA-256 fingerprint is `285820b818eec504aad17ee9b8d72b9e60d745e6390acd1291e6e0316741167c`.

## Support and compatibility

The release was validated on one physical OPPO CPH2251, Android 13. Other devices may fail or perform differently. There is no guaranteed minimum RAM for all GGUF models. Choose a model suited to available device memory and storage.

For issues, provide device model, Android version, NOVA version, selected local model if relevant, and reproducible steps using synthetic data. Report through [GitHub Issues](https://github.com/Fabiotrindade89/nova-ai-android/issues), or follow the [security policy](../SECURITY.md) for vulnerabilities.

## Português

A distribuição binária encontra-se suspensa. As instruções acima são históricas; não constituem uma recomendação para descarregar ou instalar a APK retirada. Consulta o aviso de correção e a issue #9. A aplicação não inclui modelos GGUF: tens de obter um modelo compatível separadamente. A utilização online é facultativa e pode ter custos. Não partilhes chaves, conversas privadas ou dados pessoais ao reportar problemas.
