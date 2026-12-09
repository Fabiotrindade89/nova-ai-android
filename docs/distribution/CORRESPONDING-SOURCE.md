# Corresponding Source reconciliation — NOVA AI 1.1.3 payload

Scope: the published APK `NOVA-AI-1.1.3-v22-public.apk` (SHA-256 `16f2d4002326241e057267b97849458a2b23baddc046d3b87fc29604dcb2c8de`). This document does not change that APK or its hash. "Verified" means read from the named source in the 2026-12-09 reconciliation; "Referenced" means taken from earlier project records and not re-derived. This is a technical inventory, not a legal opinion.

| Component | Version / revision | How it enters the APK | Source access | Status |
|---|---|---|---|---|
| NOVA AI (app, staging, build scripts) | commit `8552f0ab12802811fe3d3c503c9d44c9c39005ce` (tag `v1.1.3`) | built by `gradle :app:assembleRelease` | this repository; release source tarball | Verified 2026-12-04 (tarball == tag tree) |
| llama.cpp / ggml | `9048bad8d6e3a0f9f1726e238e451181c7e02613`, tarball SHA-256 `9b921c15…dfe73` | statically linked in `libnova_local.so` | pinned tarball in the distribution ZIP; upstream tag URL in BUILD_PROVENANCE.md | Verified (hash pinned in workflow) |
| nlohmann/json | from the llama.cpp tarball above | header-only, in `libnova_local.so` | same tarball | Referenced |
| Chaquopy runtime | 17.2.0, commit `1f63c93d8beaf7062fbe51888ab9235475df3bb8` | `libchaquopy_java.so`, bootstrap archives, Gradle plugin | https://github.com/chaquo/chaquopy (tagged tree contains runtime recipes and patches) | Referenced; its local patch set was not re-diffed |
| CPython | 3.14.8 | `libpython3.14.so`, stdlib archives, extension modules | https://github.com/python/cpython/tree/v3.14.8 | Verified (tag read) |
| HACL* | hacl-star `8ba599b2f6c9701b3dc961db895b0856a2210f76`, vendored by CPython in `Modules/_hacl/` | `_md5 _sha1 _sha2 _sha3 _blake2 _hmac` | CPython tag above (`Modules/_hacl/refresh.sh` records the revision); https://github.com/hacl-star/hacl-star | Verified; notice **was missing** in 1.1.3, see HISTORICAL-DISTRIBUTION-PROPOSAL.md |
| libmpdec | 2.5.1 | `_decimal` (bundled copy, no `--with-system-libmpdec` seen) | CPython tag, `Modules/_decimal/libmpdec` | Verified (`MPD_VERSION`) |
| Expat | 2.8.5 | `pyexpat`, `_elementtree` | CPython tag, `Modules/expat` | Verified (`XML_*_VERSION`) |
| bzip2, libffi, OpenSSL, SQLite, xz, zstd | 1.0.8-3, 3.4.4-3, 3.5.9-0, 3.53.4-0, 5.4.6-1, 1.5.7-2 (recipe build numbers) | prebuilt Android archives used by CPython's Android build | recipe: `Android/android.py` in the CPython tag; archives and sources: https://github.com/beeware/cpython-android-source-deps (release tags named as in the first column) | Verified (list read from `unpack_deps`); archive contents not re-downloaded here |
| mimalloc | 2.1.2 | CPython internal allocator | CPython tag, `Objects/mimalloc` | Referenced (version from earlier notice review) |
| certifi | 2026.10.23 | CA bundle (MPL-2.0) | PyPI sdist | Referenced |
| pypdf | 6.21.4 (BSD-3-Clause) | `requirements-common.imy` | PyPI sdist | Verified 2026-12-04 |
| Android NDK libc++ | r27c | `libc++_shared.so` | https://github.com/android/ndk/releases/tag/r27c | Referenced; notices hash-pinned in staging |

Local patches: NOVA applies none to CPython, HACL*, libmpdec or Expat. The only build-time modifications are in this repository (`tools/`, `android-prototype/`). Chaquopy's own patches live in its tagged source.

Access obligation: GPL v3 sections 1 and 6 need the Corresponding Source offered with each binary. The GitHub release for v1.1.3 carries the source tarball, the llama.cpp tarball and the build instructions in the distribution ZIP; third-party component sources are referenced by version above rather than mirrored. Whether referencing (instead of mirroring) satisfies the applicable terms for each component is a question for legal review.

Mechanical check: `python tools/check_notices.py <apk>`.
