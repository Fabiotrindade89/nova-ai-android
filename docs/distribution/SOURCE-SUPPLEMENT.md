# Source and notice supplement • 31 December 2026

**Distribution remains suspended.** This adds material to the source tree only.
The [historical release](https://github.com/Fabiotrindade89/nova-ai-android/releases/tag/v1.1.3-source)
and the withdrawn APK have not been replaced. Keep the application under GPLv3.

## Technical changes

The 1.1.3 (22) reconstruction at 8552f0ab and local 1.1.4 (23) candidate
at b7a80257 used NDK 27.2.12479018 for libnova_local.so. Link maps from
both reconstructions identified five members of libclang_rt.builtins-aarch64-android.a
and five libunwind members. Re-linking with a map and stripping reproduced
the packaged native library in each local build. The original signed APK
was unavailable for a fresh comparison.

The historical source index excludes compiler-rt. The unmodified
[compiler-rt archive](sources/compiler-rt.tar.gz) comes from the Android
[LLVM tree](https://android.googlesource.com/toolchain/llvm-project/+/d8003a456d14a3deb8054cdaa529ffbf02d9b262/compiler-rt/).
The reference source revision is d8003a456d14a3deb8054cdaa529ffbf02d9b262.
The archive includes build files, lib/builtins/cpu_model/aarch64.c and
lib/builtins/aarch64/lse.S for aarch64.c.o and outline_atomic_ldadd{4,8}_{1,4}.S.o.
The [license](third-party-notices/LLVM-COMPILER-RT.txt) is copied verbatim.
Keep the NDK notices and the libunwind sources and Android patches listed in
the historical SOURCE-INDEX.md sections 5–7. From the repository root run

```sh
echo '798fbc354945b2e2272df64bd1d840dc1462b54477ed317174ed51fd8cd8648d  docs/distribution/sources/compiler-rt.tar.gz' | sha256sum -c -
python -m unittest discover -s tests -p test_third_party_notices.py
```

The archive stays outside APK assets. The existing staging script copies
the license and [notice index](third-party-notices/THIRD-PARTY-NOTICES.md).
The index adds the mimalloc source header and direct certifi source access.
Keep both KaRaMeL texts pending interpretation. The HACL* and Tabler
corrections for prior recipients remain in the [correction notice](2026-12-09-CORRECTION-NOTICE.md).

## Outstanding decisions for issue #9

* Engineering still needs to reproduce the upstream runtime recipes and NDK
  patch chain, reconcile the original signed artifact if recovered, and
  verify the final release package against its own source and notices.
* The release owner should preserve the existing source access, review the
  supplemental files for separate publication, correct stale download pages
  and record how prior recipients and mirrors receive the correction.
* Obtain legal review of source scope, LLVM exceptions, KaRaMeL wording,
  prior distributions and any necessary remediation. This supplement does
  not establish compliance or authorize signing, publication or closure.
