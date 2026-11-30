# Security policy

## Reporting a vulnerability

Use GitHub private vulnerability reporting if enabled on this repository. If it is unavailable, open an issue asking for a private reporting channel without including vulnerability details or sensitive information.

Include affected version, impact, minimal reproduction steps and suggested mitigation where possible. Use synthetic data. Never post credentials, signing keys, private conversations or personal information.

## Release and trust boundaries

The public source release is NOVA AI 1.1.3. No independently rebuilt Android binary has been verified as part of the public release audit. See [build provenance](docs/BUILD_PROVENANCE.md). Local inference and optional online inference have different privacy properties: online requests may transmit content to the selected provider. Review provider policies before sending sensitive information.

No response-time guarantee or ongoing support commitment is implied.
