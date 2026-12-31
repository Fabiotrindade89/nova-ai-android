# NOVA AI 1.1.3 (build 22) — distribution correction notice

> **Binary distribution remains suspended.** See the [31 December source supplement](SOURCE-SUPPLEMENT.md) and [issue #9](https://github.com/Fabiotrindade89/nova-ai-android/issues/9).

Date: 2026-12-09. Applies to the historical public APK with SHA-256 `16f2d4002326241e057267b97849458a2b23baddc046d3b87fc29604dcb2c8de` and its distribution ZIP with SHA-256 `e1413c64a33dcc072de435b26c8cd09c10bd59a90f64ae129963b1bf0503fb73`. This is a supplemental notice; historical bytes, tag and signatures have not been changed. It is not a new binary release, a recommendation to download the historical APK, or a legal opinion.

## Corrected third-party notices

The historical distribution omitted HACL* and KaRaMeL krmllib attribution/license notices and contained an incorrect phrase in the Tabler Icons MIT notice. The corrected notices are available at the independently reviewed candidate source commit:

- [HACL-STAR-MIT.txt](https://github.com/Fabiotrindade89/nova-ai-android/blob/874e1b2656afed47b9584b496f87d66bccf0611e/docs/distribution/third-party-notices/HACL-STAR-MIT.txt)
- [KARAMEL-KRMLLIB-NOTICE.txt](https://github.com/Fabiotrindade89/nova-ai-android/blob/874e1b2656afed47b9584b496f87d66bccf0611e/docs/distribution/third-party-notices/KARAMEL-KRMLLIB-NOTICE.txt)
- [TABLER-ICONS.txt](https://github.com/Fabiotrindade89/nova-ai-android/blob/874e1b2656afed47b9584b496f87d66bccf0611e/docs/distribution/third-party-notices/TABLER-ICONS.txt)
- [MIMALLOC-2.1.2-LICENSE.txt](https://github.com/Fabiotrindade89/nova-ai-android/blob/874e1b2656afed47b9584b496f87d66bccf0611e/docs/distribution/third-party-notices/MIMALLOC-2.1.2-LICENSE.txt) (the reconciled upstream license is unchanged; CPython bundled source headers have additional years/wording).

The krml attribution is retained verbatim together with the Apache 2.0 text; the notice also references the MIT text. The interpretation of the dual-license wording is not certified here. The exact original Tabler icon release is not known. These corrections are already contained in the retained, technically accepted unsigned candidate. Publishing this supplemental notice does not establish that historical copies have been legally cured.

## Source access

Historical source: [exact release commit](https://github.com/Fabiotrindade89/nova-ai-android/tree/8552f0ab12802811fe3d3c503c9d44c9c39005ce). Candidate source: [exact candidate commit](https://github.com/Fabiotrindade89/nova-ai-android/tree/874e1b2656afed47b9584b496f87d66bccf0611e). See the [technical source inventory](https://github.com/Fabiotrindade89/nova-ai-android/blob/874e1b2656afed47b9584b496f87d66bccf0611e/docs/distribution/CORRESPONDING-SOURCE.md) for precise dependency versions and remaining limitations. In particular:
- [llama.cpp pinned revision](https://github.com/ggml-org/llama.cpp/tree/9048bad8d6e3a0f9f1726e238e451181c7e02613)
- [Chaquopy pinned revision](https://github.com/chaquo/chaquopy/tree/1f63c93d8beaf7062fbe51888ab9235475df3bb8)
- [CPython v3.14.8](https://github.com/python/cpython/tree/v3.14.8)
- [certifi 2026.10.23 source distribution](https://pypi.org/project/certifi/2026.10.23/#files)

GPLv3 sections 1 and 6(d) and MPL 2.0 section 3.2 require appropriate source availability. References alone are not proof that all corresponding source is available or complete. Exact source availability, patches and the remaining legal questions must be resolved before further binary distribution.

## Compatibility and status

Static 16 KiB alignment has been checked; native ARM64 operation with 16 KiB pages has not been demonstrated. The retained candidate has independent technical acceptance only for the tested Android 13 ARM64 4 KiB scenario. Native 16 KiB validation is deferred; no Play Store or general compatibility claim is authorized on that basis. Local inference was observed without an API key and without external peers in sampled sockets, not under enforced total network isolation.

Further binary distribution and release promotion remain on HOLD (issue #9). This notice does not authorize signing, publication or closure of that issue. For source or notice access problems, report them on [issue #9](https://github.com/Fabiotrindade89/nova-ai-android/issues/9).
