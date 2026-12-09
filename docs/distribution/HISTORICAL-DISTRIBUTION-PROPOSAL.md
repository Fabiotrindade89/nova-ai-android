# Proposal for regularizing the historical 1.1.3 distribution (for legal evaluation)

Status: PROPOSAL, not applied. Prepared by an engineering agent; not legal advice. Nothing here modifies, re-signs or re-publishes the published APK; its SHA-256 `16f2d400…c2c8de` stays as it is.

## Finding
The published APK ships the CPython runtime including HACL*-derived `_md5`, `_sha1`, `_sha2`, `_sha3`, `_blake2` and `_hmac`. HACL* is MIT-licensed and requires its copyright and permission notice to accompany copies. The APK's 35 notice files, and the distribution ZIP's identical set, lack that text. The earlier reconciliation passed because it searched a corpus that included the index file, which names HACL. `tools/check_notices.py` run on the published APK reports exactly this one failure.

## Additional findings (Phase C)
The same checker also reports the missing KaRaMeL attribution (`KARAMEL-KRMLLIB-NOTICE.txt`) and a Tabler notice whose wording differs from upstream ("NEGLIGENCE" instead of "TORT"). Treat them together with HACL in the options below.

## Options
1. **Corrective notice, no binary change.** Add `HACL-STAR-MIT.txt` as a separate asset to the v1.1.3 release page and repository, plus a note in the release text. Fast, free, leaves the historical hash untouched; the installed copies would still lack the file inside the APK.
2. **Next build carries it.** Include the notice in the next signed build (this PR already stages it) and say so in its changelog. Requires a new release and signature: owner decision, not part of this task.
3. **Both** (recommended for evaluation): 1 now, 2 with the next release.
4. Withdraw or supersede the 1.1.3 release: heaviest; only if counsel considers 1 and 2 insufficient.

## Questions for counsel
- Is a corrective notice published alongside the release sufficient for copies already distributed?
- Does referencing third-party sources by version/URL (see CORRESPONDING-SOURCE.md) satisfy the source-offer terms per component?
- Are the "Referenced" rows acceptable without re-derivation, or must they be verified first?
- Is the HOLD to be kept until option 2 ships?

## Out of scope here
Changing the project license, publishing binaries, signing, lifting the HOLD.
