# NOVA 1.0.9 — Intelligence Router & Owner Knowledge

Date: 2026-11-12. Owner-approved personal Android app. Source branch:
`release/nova-android-1.0.9-router-knowledge`.

## Release scope

The original `server.py` and canonical Termux edition are byte-for-byte
unchanged. Android-only module `nova_android_intelligence.py` has three
pure/local capabilities:

1. **Offline freshness signals.** Rules mark changeable subjects (e.g. football
   titles, political offices, prices, current technology) *only* when the
   request explicitly disables research. They do not query the Internet,
   infer exact up-to-date values or change the user's research setting.
   Instructions to the model say to state relevant uncertainty briefly.
   A visible note in the chat makes this verifiable on-device. A warning
   is not fact checking.
2. **Free router V1.** Entirely deterministic. Off by default, and enabled
   only with a checkbox while `free_auto` is selected. May choose Nemotron
   (code), Gemma (short facts), or `openrouter/free` (general). No paid
   routes, no background calls, no hidden retries, and the selected actual
   free route is reported in the chat metadata. Manual model selection and
   paid approval remain unchanged. Routing may worsen some tasks, so the
   user can switch it off; availability is not guaranteed.
3. **Owner Knowledge V1.** A max-100-row SQLite table of *user-approved
   statements*, with topic, note, optional HTTPS source URL, approval date and
   flag for future re-verification. User must explicitly confirm before
   adding/deleting. The note is marked as not independently verified; the
   system retrieves up to two topic-relevant notes (never the full table)
   when preparing an inference. There is no model fine-tuning, automatic
   approval, online lookup, or inference request just to save/edit a note.
   This database is included in the existing SQLite consistent export.

## Privacy and costs

- Fresh-install Web search is **OFF by default**, with an opt-in checkbox
  and locally persisted preference. Search stays off after restarting if
  the user previously turned it off. No automatic fallback to browsing.
- Paid models stay explicit per request. USD 8/month and USD 0.15/request
  local *estimated* guards remain unchanged. These are NOT financial limits.
  The owner's real OpenRouter key cap ($10) and disabled auto top-up should
  remain set on the provider website. No paid requests are made in CI.
- One model is called per chat message. There is no multi-model voting or
  orchestrated ensemble yet. The router itself is rule-based, local and
  makes **zero API calls**.
- The user-selected model may send the limited relevant approved notes to
  a remote provider when they ask a chat question. Do not save passwords,
  personal secrets or unlicensed training data in notes.
- The application has no access to NEXUS/FM26 directories or automatic
  integration with those projects.

## Training our own model: gated roadmap

**Not part of 1.0.9**. Model APIs cannot be merged by adding their weights,
and providers' terms may restrict output reuse for distillation. A mobile
assistant using multiple APIs is not the same as a trained local model.

Next lab stages, to be approved separately:
1. Identify one openly licensed <=4B-parameter model with explicitly
   allowed local inference and training usage. Record its source/license/hash.
2. Download to isolated storage after checking free space, not in the APK.
   No automatic device downloads or model weights in CI.
3. On OPPO benchmark 20 fixed tasks: output quality, cold/warm launch,
   peak RSS/RAM, first-token time, tokens/sec, overheating/throttling,
   battery drain, external Internet disabled. Validate no access to
   NEXUS/FM26. Never claim benchmark results without actually measuring.
4. Compare against the 1.0.9 free router for 1 week on *user-approved*
   prompts; no recording passwords, financial keys or private chats
   without explicit consent.
5. Train with LoRA/QLoRA only if gains justify GPU cost, data provenance
   is documented, and license terms permit it. Training cannot be carried
   out realistically on the OPPO at the scale of cloud LLMs.

## Release and acceptance gates

- Offline Python regression + Android-only API security tests.
- Package `pt.novaai.oppo.stable`, `versionCode=12`,
  `versionName=1.0.9`. No new Android permissions.
- Sign only with the original NOVA release certificate; verify Android
  v2/v3 and matching SHA-256 signing certificate.
- Install over 1.0.8 **without uninstalling**, preserving Keystore,
  messages and SQLite.
- Test: browser OFF persists; mutable football question emits warning;
  opt-in router selects a free model only; a paid model still asks
  for per-request consent; owner-approved note can be created/read/deleted
  without a provider call; backing up SQLite includes note table.
- The physical OPPO visual/functional tests remain unverified until the
  owner runs the signed APK.
