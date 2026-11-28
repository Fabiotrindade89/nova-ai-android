# NOVA Android 1.0.11 — Happy-path debt audit

## Scope

Audit requested for screens that assume instant responses, successful requests,
non-empty collections, short strings and wide viewports. This release modifies
the **Android-only** HTML adapter, a small native Android startup flow and
associated tests. The canonical Termux `index.html`, `server.py`, provider
pricing, model routing, SQLite user data and Android package identity are
unchanged.

The design is **not redesigned**. The existing NOVA Vercel-inspired dark/paper
tokens, typography, spacing, primary controls and layout hierarchy are retained.

## Per-file before / after

| File / component | Before: happy-path debt | After: degraded states |
| --- | --- | --- |
| `android-prototype/tools/resilience_ui.py` — initial chat | Chat history loading appeared only as an obscure menu status; a failed first GET left the welcome screen and blank memories with no visible recovery in chat | Inline live loading label, explicit error, manual retry **only for history GET**, and deduplication of saved message IDs on retry |
| same — send | Slow remote inference only said “A preparar a resposta…” indefinitely | After eight seconds, indicates provider delay and **no automatic retry**; preserves original uncertain-outcome and explicit paid consent behavior |
| same — files | Empty list looked blank; GET failure could leave an unlabelled panel; delete could be double-tapped | Explicit empty/loading/error text, previous records retained on refresh failure, request-epoch guard, disable/delete-in-progress control |
| same — memory | Empty list looked broken; storage failure surfaced via transient alert; saved draft could be overlooked | Empty/list loading states, inline failure, unchanged text on save error, guarded save/delete actions, initial server failure reflected in drawer |
| same — learning and quality | Empty topics, proposed corrections, saved research and rules had blank containers; late responses could replace newer data | Four distinct empty states, visible pending/failure, and request ordering guard for refreshes |
| same — model advisor | Empty model catalogue was a silent blank; failed update could leave stale cards | Clear empty catalogue and error-with-retry guidance; old recommendation cleared on failure; existing selection rules preserved |
| same — usage | Panel could remain “Não consultado” while network work was pending or after a failed first fetch | Visible loading/failed/refresh-available labels; last successful values retained on errors |
| same — lab | Empty/error cases existed, but the project list was empty while GET was pending and repeated refreshes could race | Pending label and disabled refresh; stale project fetch discarded before rendering |
| same — owner knowledge | Existing empty case worked, but pending fetch was invisible and save/delete could be reissued during a slow request | Pending label, guarded save/delete, field retention with explicit error, no background model calls |
| same — shared entries and layout | Repeated rapid taps could queue duplicate actions; long strings in drawer rows, metadata, model details and source text could clip on narrow screens | Serializes entry actions; min-width/overflow-wrap/scroll containment, one-column tools on narrow widths, reduced max-height constraints |
| `android-prototype/tools/patch_html.py` | No systematic loading/error/layout resilience layer | Invokes `adapt_resilience` **after** existing Android-only Vercel and paid-consent transformations; fail-closed anchor count validation |
| `android-prototype/app/src/main/java/pt/novaai/oppo/prototype/MainActivity.java` | The phone could show a blank native WebView while Python started; fatal startup only showed a temporary Toast | Temporary NOVA-branded monochrome startup state; local loading failures produce a persistent retry/cancel dialog; existing data and WebView host remain |
| `android-prototype/app/build.gradle` | Version 1.0.10 / code 13 | Version **1.0.11 / code 14**, same `pt.novaai.oppo.stable` identity |
| `android-prototype/app/src/main/python/integrated_bootstrap.py` | Version 1.0.10 diagnostics | Version 1.0.11 diagnostics; routing, Keystore and security gates unchanged |
| `tests/test_android_ui_resilience.py` | No explicit regression contract for these visual/degraded states | Tests expected state labels, controls, async guards, narrow text CSS, paid-consent preservation, startup retry and fail-closed anchor drift |
| `tests/test_android_integrated_v04.py`, `tests/test_android_ui_adapter.py` | Asserted the old release metadata | Updated to the new version/code without weakening prior functionality checks |
| `.github/workflows/android-111-ui-resilience.yml` | Prior pipeline did not include dedicated UI-resilience tests | Runs offline regression, Android security+UI tests, code staging, APK badging/permissions/zip integrity |
| `.github/workflows/android-111-deliver-signed.yml` | No release signing job for 1.0.11 | Uses exactly the validated CI unsigned artifact and ORIGINAL owner signing certificate; verifies Android v2/v3 certificate match |

## Verification and safeguards

- Workflow for unsigned build: https://github.com/Fabiotrindade89/nova-ai-oppo-private/actions/runs/43248480848
- General regression: 350 executed, **331 passed**, 19 skipped, zero failures.
- Android isolated security/UI suite: **43 tests passed**.
- Gradle `assembleRelease`: success.
- `applicationId=pt.novaai.oppo.stable`, `versionCode=14`, `versionName=1.0.11`.
- Actual embedded HTML scripts: four scripts, each passed `node --check` in local inspection of a previous 1.0.11 candidate. No theme changes since that candidate.
- Local headless Chromium smoke using stubbed network and localStorage:
  - initial GET delayed → inline loading, no JavaScript error;
  - initial GET fails → explicit retry, memory drawer error, later recovery without retrying model;
  - empty files/memory/learning/advisor/lab/knowledge → explicit empty messages;
  - memory POST failure → inline status, editor retains text;
  - usage GET failure → failed state and manual refresh hint;
  - four viewport tests: 280×640, 320×700, 360×780 and 800×400;
  - no horizontal document or panel overflow in measured viewports with long synthetic text.
- No real provider calls, paid requests, network search or data mutations during tests.
- The Android physical device, keyboard/IME effects, accessibility screenreader and full production-provider variability **cannot be certified by CI**. These require OPPO acceptance; do not represent browser mocks as tests on the phone.

## Manual OPPO release acceptance

1. Install the signed APK **over** the existing release; do not uninstall or clear data.
2. Confirm OpenRouter credentials, chats, saved memories and approved knowledge persist.
3. In airplane mode (or simulated unavailable network) open file/memory/learning/usage panels; verify clear errors and manual recovery.
4. With research disabled, type and cancel a large message; ensure it is not sent.
5. Open files, advisor, knowledge and tools on portrait and landscape; use very long strings and verify no lateral clipping.
6. If the application starts slowly, verify the initial monochrome NOVA loading view; verify retry only on an actual startup error.
7. Confirm free remains default and no paid model is ever sent without explicit confirmation.

**Limitations:** deterministic UI and stubbed-browser tests cannot guarantee every
possible OEM Android WebView failure; any remaining device-specific layout bug
requires a reproduction screenshot/steps. The production key/keystore and user
records were not used or exposed.
