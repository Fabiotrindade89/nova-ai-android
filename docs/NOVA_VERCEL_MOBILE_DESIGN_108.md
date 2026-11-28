# NOVA — Vercel-inspired mobile design (1.0.8)

## Objective
Apply the spatial discipline, monochrome contrast, compact controls, hairline
borders and carefully weighted typography of the [Vercel design reference on
Refero Styles](https://styles.refero.design/style/f24daf3a-d43f-4dec-85a9-8ac1d5148a03)
to the NOVA chat application **without** copying Vercel branding. NOVA keeps
its N mark, name, data flow, provider boundary and Android app identity.

## Visual foundations
- **Default theme: dark**, to preserve the OPPO owner's preferred NOVA
  appearance: background `#0a0a0a`, surface `#101010`, raised `#171717`,
  main text `#ededed` and fine borders `#333333`.
- **Optional 'paper' theme:** canvas `#fafafa`, surfaces `#ffffff`, main text
  `#171717`, secondary text `#4d4d4d`, borders `#e5e5e5`.
- **Typography:** prefer Geist Sans / Inter if already on the device, fall
  back to Android system sans; Geist Mono / standard monospace for small labels,
  source metadata and code. No font assets are redistributed or fetched.
- **Shapes:** buttons radius 6px, cards 6–8px, no gradients, glow or decorative
  shadows. Maintain 4px rhythm and 44px minimum mobile hit targets.
- **NOVA identity:** simple N launcher and welcome mark, never the Vercel
  triangle or wordmark.
- **Theme action:** `☰ → Tema: escuro / papel claro`. Client-side preference
  in WebView localStorage only. No new API, network or permissions.
- **Existing core flows remain:** chat, model selection, assistant output,
  accordion sources/verification, tools panel, files, memory and diagnostics.

## Boundaries & safety
- Android-only HTML adapter. The browser/Termux canonical HTML stays unchanged.
- Works with existing authenticated localhost server, no JS bridge.
- No remote CSS, font request or UI tracking.
- OpenRouter keys remain in Android Keystore.
- Three optional paid models from 1.0.8 remain guarded by explicit per-message
  consent and conservative local estimates; free remains the default.
- Paid cap values are **estimates**, not a billing guarantee: enforce a provider
  key limit and disable auto-topup.

## Validation
- Offline unit and Android WebView integration tests via GitHub Actions.
- Use actual unsigned APK's embedded assets/index.html for Chromium mobile
  screenshots in both theme modes, including portrait keyboard-fit checks.
- Package identity `pt.novaai.oppo.stable`, versionCode 11, versionName 1.0.8.
- Do **not** distribute unsigned APK as an update.
- Final installation requires matching original owner signing certificate
  and Android v2/v3 verification, followed by OPPO UI testing.
