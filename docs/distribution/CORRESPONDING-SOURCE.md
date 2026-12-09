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

## Coverage of `tools/check_notices.py` (2026-12-09)

Verified by the tool (and by tests with negative controls):
- every `.so` in `lib/`, `bootstrap-native/` and the stdlib archive maps to a component in `notice-requirements.json`; each component's notice is in `assets/licenses/`, identical to the repository copy, and contains that component's own sentinel text (the index file never counts);
- generated notices: `GPL-3.0.txt` and `PROJECT-NOTICE.md` equal `LICENSE` and `NOTICE.md`; both NDK r27c notices (`NOTICE`, `NOTICE.toolchain`) are present with the SHA-256 pinned in `tools/android_public_stage.py`;
- embedded pure-Python packages: every vendored package under `pkg_resources/_vendor` and `java/_vendor`, `setuptools`, `pyelftools`/`construct`, `pypdf` and the CA bundle `cacert.pem` maps to its notice(s); a new unmapped vendored package fails the check.

Result on the published APK (unchanged): one failure, the missing `HACL-STAR-MIT.txt`; everything above passes.

Documented limitations (not verified):
- the tool checks presence and exact text of notices, not that a license is the legally correct one for the code, nor that component versions match the notice file names;
- pure-Python stdlib modules (`stdlib-common.imy`) are assumed to be covered by the CPython/PSF notice; code statically linked inside `libnova_local.so` and `libpython3.14.so` is not scanned for further bundled components (llama.cpp's own vendored code is taken from its single MIT notice);
- `classes.dex` (Chaquopy and NOVA classes) and `res/` are not inspected for third-party content;
- the `.so` name map is keyed on file names; a renamed library would need a map update (an unmapped name fails the check).

## Items registered for the final reconciliation of the candidate build (not resolved here)
Identified by the independent review; to be settled against the exact candidate APK and its sources, not assumed from this document:
1. **mimalloc** - confirm the notice shipped (`MIMALLOC-2.1.2-LICENSE.txt`) matches the version and copyright of the copy bundled in CPython 3.14.8 (`Objects/mimalloc`); the version is currently "Referenced", not re-derived.
2. **Tabler Icons** - confirm the notice (`TABLER-ICONS.txt`) against the icons actually embedded in `index.html` (version, copyright, scope).
3. **KaRaMeL attribution** - the HACL* sources in CPython are generated with KaRaMeL; an additional attribution was identified by the reviewer. Determine from the CPython/HACL* sources whether a separate notice text is required and add it with its exact text if so. The current `HACL-STAR-MIT.txt` covers only the MIT header carried by the HACL* files.
