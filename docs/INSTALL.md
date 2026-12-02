# Install NOVA AI on Android / Instalar no Android

## Official release

- Version: 1.1.3 (build 22), released 2026-11-30.
- Device requirements: Android 8.0+ (API 26), ARM64 (arm64-v8a).
- APK: approximately 30 MB; downloaded local models require additional storage and RAM.
- Public package: `pt.novaai.oppo.publicrelease`.

[Download APK](https://github.com/Fabiotrindade89/nova-ai-android/releases/download/v1.1.3/NOVA-AI-1.1.3-v22-public.apk) · [Release, source bundle and checksums](https://github.com/Fabiotrindade89/nova-ai-android/releases/tag/v1.1.3)

## Installation / Instalação

1. Open the official release page and download the APK (not the source ZIP).
2. Verify the SHA-256 if possible using the value below.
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

If the hash differs, do not install the file. The release page also records the distribution certificate fingerprint.

## Support and compatibility

The release was validated on one physical OPPO CPH2251, Android 13. Other devices may fail or perform differently. There is no guaranteed minimum RAM for all GGUF models. Choose a model suited to available device memory and storage.

For issues, provide device model, Android version, NOVA version, selected local model if relevant, and reproducible steps using synthetic data. Report through [GitHub Issues](https://github.com/Fabiotrindade89/nova-ai-android/issues), or follow the [security policy](../SECURITY.md) for vulnerabilities.

## Português

Descarrega a APK oficial, verifica a compatibilidade ARM64 e Android 8+, confirma o hash quando possível e instala através do gestor de ficheiros. A aplicação não inclui modelos GGUF: tens de obter um modelo compatível separadamente. A utilização online é facultativa e pode ter custos. Não partilhes chaves, conversas privadas ou dados pessoais ao reportar problemas.
