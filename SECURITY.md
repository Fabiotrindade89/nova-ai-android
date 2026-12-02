# Security policy

## Reporting a vulnerability

Use GitHub private vulnerability reporting if enabled on this repository. If it is unavailable, open an issue asking for a private reporting channel without including vulnerability details or sensitive information.

Include affected version, impact, minimal reproduction steps and suggested mitigation where possible. Use synthetic data. Never post credentials, signing keys, private conversations or personal information.

## Release and trust boundaries

The current public release is NOVA AI 1.1.3 (build 22), including a signed APK and source bundle. Use the [official release](https://github.com/Fabiotrindade89/nova-ai-android/releases/tag/v1.1.3) and verify the checksum using the [installation guide](docs/INSTALL.md). The release documents physical-device checks; independent byte-for-byte reproduction of the signed APK is not claimed. See [build provenance](docs/BUILD_PROVENANCE.md). Local inference and optional online inference have different privacy properties: online requests may transmit content to the selected provider. Review provider policies before sending sensitive information.

No response-time guarantee or ongoing support commitment is implied.
