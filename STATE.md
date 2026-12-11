# ZaSnake — Canonical Project State

**Updated:** 2026-12-11 (Asia/Dubai). **Authoritative copy:** `main:STATE.md`. Evidence: GitHub code/CI and user-provided local PowerShell and Debug screenshots; no live Play Console or Cloud Run access.

## Branches and releases
- **Stable:** `main`, v4 without real-money purchases; last functional commit `485994daf3f1181a0034430dab3b4f80150cda04`. Later main commits are documentation-only.
- **Development:** `feature/activate-iap-v5`, code head `971e004c33e050bebd84afc4a938245443a1f3f4` (adds diagnostic `ZaBilling` log in `CoinPriceCatalog.canBuy()` only). PR [#36](https://github.com/ahmedzaye/ZaSnake/pull/36) remains Draft/unmerged as last inspected; no release merge.
- Previous CI v5 run `44797806935` passed debug/unsigned and billing-enabled compile plus backend/gateway unit tests; it does **not** prove a signed or functional purchase.

## Verified locally on 2026-12-11
- User synced Android Studio working tree to the v5 branch at `971e004`; local `gradle.properties` change was preserved in `git stash`. Debug Settings **Test game server authentication** returned `Success: received a server auth code`; **backend exchange not tested**.
- Windows 11 PowerShell: custom `.\gradlew.bat` launched **Gradle 8.13 / JBR 21.0.10**. Quoted `-PbillingIntegrationEnabled=true` was used for `:app:bundleRelease`; **BUILD SUCCESSFUL in 5m 1s**, 51 tasks (23 executed, 28 up-to-date). Kotlin warnings did not fail build. The first attempted unquoted explicit OAuth argument failed the Gradle Web OAuth check, but the later build succeeded using the repository default Web Client ID.
- Generated `app/build/generated/source/buildConfig/release/com/ahmedzayed/zasnake/BuildConfig.java` showed `BILLING_INTEGRATION_ENABLED = true`, expected PGS Web Client ID and staging `BILLING_BASE_URL`.
- Output `app/build/outputs/bundle/release/app-release.aab` existed: **9,454,901 bytes**, PowerShell LastWriteTime **2026-12-11 22:26:01**. **AAB embedded manifest/signature not yet inspected**.
- **Merged release Manifest verified with a fresh self-contained PowerShell XML test:** package `com.zayedart.zasnake`, `versionCode=5`, permission `com.android.vending.BILLING` present. Explicit PASS messages followed assertions for package/version, Billing permission, and absence of these **four** advertising permissions: `com.google.android.gms.permission.AD_ID`, `android.permission.ACCESS_ADSERVICES_AD_ID`, `android.permission.ACCESS_ADSERVICES_ATTRIBUTION`, `android.permission.ACCESS_ADSERVICES_TOPICS`. This check is for the merged intermediate Manifest only, **not** a blanket privacy compliance audit.
- Previous isolated `Billing permission missing` message came from an incomplete/new PowerShell session with no recomputed `$permissions`, followed by a manually printed PASS. **Superseded by the successful independent XML check above.**

## Root cause and safeguards
- `CoinPriceCatalog.canBuy()` requires an adult session, compile-time Billing opt-in, ready Play Billing client, valid account/session, checkout and legacy-ownership readiness, available Play offer, and no processing. The `ZaBilling` diagnostic log was committed, **not yet tested against device purchase flow**.
- Normal v5 Release builds default `billingIntegrationEnabled=false`; explicit opt-in works for local bundle creation. Backend flags `CHECKOUT_VERIFIED_ENABLED`, `ATOMIC_BILLING_ENABLED`, `PAID_SPENDING_ENABLED`, `LEGACY_OWNERSHIP_RECONCILED` default false; **deployed values unverified**. Age editing alone does not enable checkout.
- Maintain child-safe age gating, private Cloud Run/App Check, server-authoritative funds, separate local vs paid ownership, RTDN/refund recovery. Four backend switches **not changed**; later, only after prerequisites/approval, verify and enable **one at a time** with rollback and independent checks.

## Stopped / next action
- **Stopped:** local v5 billing-enabled bundle built; BuildConfig and merged Manifest checks passed; **AAB contents not yet independently checked, unsigned status/signing key not verified, no signing, Play upload or real purchase**.
- **Next:** open **Android Studio → Build → Analyze APK** and load `app/build/outputs/bundle/release/app-release.aab`. Inspect its actual base-module manifest for package, versionCode 5 and Billing permission; optionally capture SHA-256 of artifact. Before signing or uploading, confirm original Play **upload key/certificate**, Play Console versionCode 5 availability, tester present in **License testing** *and* separately opted into **Internal testing**. Use Internal Testing only, with no public release.
- **Still open:** backend PGS code exchange, checkout/legacy readiness and live deployed flags; Play product availability, account switching, verified paid grant/spend, refunds/RTDN, App Check and license-tester E2E. Previous user Cloud Run logs from 2026-11-20 are historical.
- **Deployment/tests:** prior GitHub CI passed; local Gradle release build and static checks above verified by user output. **No new code edits, Cloud Run deployment, Play upload, signing, migration or server flag changes** during this status update.
