# Contributing to NOVA AI

Contributions to documentation, offline tests and reproducible Android builds are welcome.

1. Search existing issues before opening a new one.
2. Describe the problem, expected behavior, Android version and reproduction steps. Use synthetic data.
3. Fork the repository and create a focused branch. Keep unrelated changes separate.
4. Run the offline checks from the repository root:

```sh
NOVA_OFFLINE=1 python3 evaluations/run_tests.py
NOVA_OFFLINE=1 python3 evaluations/test_installed_smoke.py
```

5. Open a pull request describing the change, test results and remaining limitations. Do not claim device or build validation unless performed.

Never commit API keys, signing keys, models, personal conversations, databases or backups. Report security issues as described in [SECURITY.md](SECURITY.md). Contributions are accepted under the repository's existing GPL v3 license.
