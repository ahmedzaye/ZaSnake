# ZaSnake — Canonical Project State

**Updated:** 2026-12-11 (Asia/Dubai). **Sole authoritative copy:** `main:STATE.md`. Sources: inspected GitHub branch/source/CI/PR; Cloud Run logs from user dated 2026-11-20 are historical, not a live recheck.

## Branches / commits
- **Stable:** `main` (v4 without real-money purchases). Last confirmed *functional* commit: `485994daf3f1181a0034430dab3b4f80150cda04`; later commits modify docs only.
- **Development:** `feature/activate-iap-v5`; latest functional commit `ef2cc01914c9aafe52d32c068b1c4ec0ce57c7bd`. PR [#36](https://github.com/ahmedzaye/ZaSnake/pull/36): **open, Draft, 59 commits, 27 changed files, not merged**. Latest PR query returned `mergeable=true`; user reports `mergeable_state=clean`. Two main-only commits add `AGENTS.md`/`STATE.md`; no conflicting paths observed in comparison; rebase not needed for the documented diagnosis.

## Verified / completed
- On main, v4 CI run `43950955046` passed Android debug tests, unsigned release bundle and manifest checks.
- On v5 branch, CI run `44797806935` passed Android compilation/unit tests, unsigned v5 bundle, billing-enabled **compile only**, and backend/gateway unit tests. **No signed/uploaded billing-enabled build or device purchase verified.**
- v5 branch has opt-in Billing code, authenticated paid-wallet/cosmetic flows and gateway routes; free/local ownership kept separate. `POST /session` returned HTTP 200 in the user's 2026-11-20 staging logs, but this did not verify eligibility or checkout.

## Confirmed diagnosis: disabled Buy button (source reviewed 2026-12-11)
- `billing/CoinPriceCatalog.kt:303-310`: `canBuy(productId)` gates purchase on nine prerequisites: `!closed`, `stagingEnabled`, `client.isReady`, `sessionValid`, non-null `accountHash`, `checkoutReady`, `legacyOwnershipReady`, `!processing`, and nonempty Play offer token. `StyleLabScreen.kt:462-471` enables Buy only if `canBuy()` is true.
- **Initial block:** `stagingEnabled` requires `BILLING_INTEGRATION_ENABLED`; `app/build.gradle.kts` defaults `billingIntegrationEnabled=false`. `.github/workflows/android-verify.yml` builds unsigned `:app:bundleRelease` **without** that property; its `-PbillingIntegrationEnabled=true` step runs only `:app:compileReleaseKotlin` (no packaging/signing/upload).
- `main:app/src/release/AndroidManifest.xml` removes `com.android.vending.BILLING` for v4. `MainActivity.kt:117-123` constructs `CoinPriceCatalog` only for ADULT and (DEBUG or enabled Billing flag): in a standard v4 release, catalog is null and purchase UI cannot activate. Changing birth year to 1997 affects the age band, **not** the compiled flag.
- **Second block after enabled build:** `backend/main.py:35-43` defaults `CHECKOUT_VERIFIED_ENABLED`, `ATOMIC_BILLING_ENABLED`, `PAID_SPENDING_ENABLED`, and `LEGACY_OWNERSHIP_RECONCILED` to false (fail-closed). User reports `/checkout-ready` 503 and gateway `gateway_disabled`; **actual current deployed env flags/responses remain unverified**. Enabling Android Billing alone is not expected to unlock checkout.
- In Debug, `SettingsScreen.kt:302-350` has a **Test game server authentication** button; failure there indicates an issue before gateway access.

## Stopped / next action
- **Stopped:** source-level root cause documented; no functional code changed, no new signed AAB, upload, deployment or live purchase performed in this documentation step.
- **Next (requested, not executed):** add diagnostic `canBuy()` logging on the development branch, then build a **billing-enabled v5 internal release** with `-PbillingIntegrationEnabled=true` and the PGS web client ID, verify versionCode 5 + merged release manifest + flag, sign using the **same existing Play upload key**, and upload to **Internal testing only** after explicit execution approval. Use an eligible Play license tester; leave server fail-closed flags unchanged until controls are verified.
- **Requested diagnostic log — NOT added yet:** `Log.i("ZaBilling", "closed=$closed staging=$stagingEnabled ready=${client.isReady} session=$sessionValid hash=${accountHash != null} checkout=$checkoutReady legacy=$legacyOwnershipReady processing=$processing offer=${productDetails.keys}")`.

## Decisions, blockers, tests, deployment
- Keep PR #36 unmerged/Draft, no public Play release or real-money activation without approval and successful signed-device E2E. Maintain age gating, strict child-directed policies, private Cloud Run IAM, Firebase App Check, server-authoritative funds, legacy ownership and refund/RTDN reconciliation.
- **Open:** test auth, PGS/license tester, Play product discovery, session/checkout readiness, legacy ownership, paid grant/spend, refund/recovery, account-switch safety, App Check and current Cloud Run flags. After the internal build the button may remain disabled due to server kill switches; logging will identify failed conditions.
- GitHub CI passed as above; **no new tests run** during state update. GitHub workflow on `main` performs builds/tests only; external deployment triggers unverified. **No code merge, signing, Play upload, production deployment or migration performed.**
