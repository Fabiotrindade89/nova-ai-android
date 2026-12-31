# NOVA AI 1.1.3 — inventory and notice review

**Status: component-to-notice map in `../notice-requirements.json`, enforced by `tools/check_notices.py` and `tests/test_third_party_notices.py`. Not a legal review.** The distribution build packs these notices and verifies the exact notices supplied by the installed Android NDK.

| Scope | Component and evidence | License / notice |
| --- | --- | --- |
| App | NOVA AI and tracked sources | GPL v3 and project notice supplied. |
| WebView UI | Tabler Icons embedded in HTML | MIT, notice from the public tree. |
| Application native | llama.cpp and ggml revision `9048bad8d6e3a0f9f1726e238e451181c7e02613` | MIT, extracted from checksum-verified vendor archive. The nlohmann JSON notice is included from the same archive. Verify vendored components linked by the public build. |
| C++ runtime | NDK r27c `libc++_shared.so` | NDK NOTICE and NOTICE.toolchain from the official exact package, retrieved by HTTP ranges and ZIP CRC. The reference and official library have identical ELF Build ID `b04675a35ad96f8a9dcaa073e3bd31d4536f00ad`. The archived and SDK ELF hashes differ. |
| Android Python runtime | Chaquopy 17.2.0 tag `1f63c93d8beaf7062fbe51888ab9235475df3bb8` | MIT. Use tagged sources including the runtime build recipes and patches. |
| Android Python runtime | CPython 3.14.8 | PSF v2 and historical terms with incorporated notices from the exact CPython tag. Confirm license coverage for the final stdlib set and C extension modules. |
| CPython Android dependencies | bzip2 1.0.8, libffi 3.4.4, OpenSSL 3.5.9, SQLite 3.53.4, XZ/liblzma 5.4.6 | Matching versions in the CPython Android dependency recipe. Upstream bzip2 and libffi license texts, Apache 2.0 for OpenSSL, SQLite public-domain statement, XZ notice identifying liblzma as public domain. |
| CPython bundled code | Expat 2.8.5, libmpdec 2.5.1 (versions read from the CPython v3.14.8 tag), mimalloc 2.1.2 and other stdlib code | Expat COPYING and CPython 3.14.8 incorporated notices, with the referenced mimalloc MIT license. |
| CPython bundled code | HACL* (hacl-star revision `8ba599b2f6c9701b3dc961db895b0856a2210f76`) in the `_md5`, `_sha1`, `_sha2`, `_sha3`, `_blake2` and `_hmac` modules | MIT, copyright INRIA, CMU and Microsoft Corporation (2016-2022) and HACL* Contributors (2022-2023). Full text in `HACL-STAR-MIT.txt`. The CPython incorporated-notices file does **not** carry it; it was missing from the 1.1.3 distribution and is added from 1.1.3 follow-up builds on. |
| CPython bundled code | KaRaMeL `krmllib` headers (INRIA and Microsoft Corporation) compiled into the HACL* modules | Apache 2.0 and MIT dual notice in the headers; attribution and Apache text in `KARAMEL-KRMLLIB-NOTICE.txt`, MIT text in `HACL-STAR-MIT.txt`. Interpretation remains open (see CORRESPONDING-SOURCE.md). |
| CPython extensions | Zstandard 1.5.7 in `_zstd` | BSD text for the corresponding upstream release and CPython's separate binding attribution. |
| Runtime TLS trust | certifi 2026.10.23 | MPL 2.0. Archived trust bundle matches the Chaquopy 17.2.0 tag byte for byte. Preserve notice and access to its corresponding covered sources. |
| Python app requirements | pypdf 6.21.4 | BSD-3-Clause, present in APK and extracted for the review. |
| Bootstrap | pyelftools 0.26, including Construct; setuptools/pkg_resources 68.2.2 | pyelftools public-domain text and setuptools MIT text from the runtime. The separate Construct notice is included from the pinned pyelftools upstream tag. |
| Bootstrap vendor | packaging 23.1, platformdirs 2.6.2, typing_extensions 4.4.0, jaraco.text 3.7.0, jaraco.context 4.3.0, jaraco.functools 3.6.0, importlib_resources 5.10.2, more-itertools 9.1.0, zipp 3.7.0 | Individual upstream wheel notices; versions from the vendor metadata, in-tree source, or source-to-wheel comparison. See the evidence directory. |
| Build and test tools | Gradle, AGP, Java 17, Android SDK and NDK tools, CMake, Pillow, DejaVu/Liberation font, ReportLab, Poppler | Toolchain or host-test dependencies. The APK includes generated PNGs, Android-linked outputs and the runtime components listed above. Keep build-tool provenance and check redistributed portions if these tools are themselves bundled. |
| Optional user inputs and host integrations | User GGUF weights, provider accounts and optional Termux search dependencies | They are outside the archived APK payload. Check separate terms when distributing them. |

## GPL v3 and distribution

Record the exact commit and license of the released variant. Preserve copyright, license and warranty text. Review GPL v3 section 5(d) for applicable interactive notices. Offer the complete Corresponding Source under sections 1 and 6 with equivalent free access next to the object-code download. Include the staging scripts, build and installation scripts, patches and required source for linked or bundled dependencies as applicable. Pin upstream source or archive it where availability, exact revisions or local patches are uncertain. The engine fingerprints and HTML comparison identify selected components of the archived binary.

For Installation Information, apply the conditions in section 6 for a User Product transaction. Document how recipients can build, sign with their own key and install their modified version, and confirm what the actual channel requires. Android signature continuity for updates on an existing package is a separate platform constraint.

Before approving the notice set, reconcile every native link input, Android metadata and Java/Dex component, asset, transitive Python package and stdlib C extension against the successful build and record full source references and component-specific placement obligations. The archived binary provides evidence for this inventory. The independent binary has yet to be produced.

[GPL v3 text](https://www.gnu.org/licenses/gpl-3.0.en.html) · [CPython Android dependency recipe](https://github.com/python/cpython/blob/v3.14.8/Android/android.py) · [Chaquopy 17.2.0](https://github.com/chaquo/chaquopy/tree/17.2.0)

## Supplemental attribution and source access · 2026-12-31

The mimalloc license remains intact. CPython 3.14.8 also carries this header
in Objects/mimalloc/prim/unix/prim.c (modified by the Chaquopy mimalloc.patch):

    Copyright (c) 2018-2023, Microsoft Research, Daan Leijen

See MIMALLOC-2.1.2-LICENSE.txt for MIT terms. The upstream patch is listed in
SOURCE-INDEX.md §6. The seven KaRaMeL header notices are reproduced in
KARAMEL-KRMLLIB-NOTICE.txt without electing one set of terms.

The unmodified certifi trust bundle is available as certifi/cacert.pem in
[certifi 2026.10.23 source](https://github.com/Fabiotrindade89/nova-ai-android/releases/download/v1.1.3-source/certifi-2026.10.23.tar.gz).
SHA-256 of archive a9895e6e2758b371e0545e321a3a8fd1fcfd9829ada8824a936dfb16aaaf36cd.
See CERTIFI-2026.10.23.txt and https://www.mozilla.org/MPL/2.0/.
This source link covers that component only.

Android NDK r27c links compiler-rt builtins and libunwind into libnova_local.so.
See LLVM-COMPILER-RT.txt for the upstream LLVM terms including exceptions,
and NDK-r27c-NOTICE and NDK-r27c-NOTICE.toolchain for the NDK notices.
The source supplement is docs/distribution/sources/compiler-rt.tar.gz in
the accompanying source tree. It is separate from the historical release.
