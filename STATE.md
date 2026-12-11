# ZaSnake — Canonical Project State

**Updated:** 2026-12-11 (Asia/Dubai)  
**Source of truth:** this file on `main` only. Evidence: GitHub repository/PR/Actions checked on this date; Cloud Run responses below are **historical user-provided logs**, not a live recheck.

## Branches and last confirmed functional commits
- **Stable branch:** `main` — v4 baseline, real-money checkout excluded. Last confirmed **functional** commit on main: `485994daf3f1181a0034430dab3b4f80150cda04` (2026-11-16; Android CI SDK fix). Later documentation-only commits do not change this identifier.
- **Active development branch:** `feature/activate-iap-v5`, head / latest confirmed functional commit `ef2cc01914c9aafe52d32c068b1c4ec0ce57c7bd` (2026-11-20; remove unused Google-settings wallet pause code). **PR #36 is open and Draft, not merged.**

## Verified work completed
- `main`: v4 Android verification workflow; latest checked workflow run **43950955046** passed (Android debug tests, unsigned v4 AAB and release-manifest checks).
- v5 **development branch only**: versionCode 5, opt-in Billing permission/integration, gateway routing and server-owned paid wallet/cosmetics code; local/free coins are kept separate. PR code/metadata inspected, not production-verified.
- v5 GitHub Actions run **44797806935** passed: Android compile/unit tests, unsigned release AAB/R8, internal billing-enabled compile, backend and gateway unit tests. This is CI evidence **only**.
- User's **2026-11-20** Cloud Shell logs showed `POST /session` HTTP **200** from both `zasnake-billing-gateway-staging` and `zasnake-billing-staging`. Response bodies, checkout authorization and current service flags were **not** verified.

## Latest stopping point / next step
- **Stopped:** PR #36 remains Draft after successful CI and staging `/session` reachability; real device checkout readiness, age-based eligibility, Play product availability and paid entitlement flow remain unverified.
- **Next:** inspect actual `/session` eligibility response, account/age refresh, billing product loading and disabled purchase-button state using an eligible signed-in **Play license tester** on a signed internal-testing build; then validate server-authoritative grant/spend, refund/recovery and security end-to-end **before** requesting any activation or v5 release.

## Decisions and open questions
- Do **not** merge PR #36, publish a new Play release, enable real charges, expose Cloud Run services or enable payment/spending flags without explicit approval and verified end-to-end tests.
- Preserve child age-gating, separate local/free vs server-paid ownership, private IAM and fail-closed billing/RTDN. The PR describes `GATEWAY_ENABLED=false`, `ATOMIC_BILLING_ENABLED=false` and paid-spend flags disabled; **current Cloud Run flag values have not been rechecked**.
- **Open:** Does editing birth year refresh server eligibility and ads appropriately? Is account switching/sign-out handled safely? Are Play products/license testers, Firebase App Check, API permissions, legacy ownership reconciliation and refunds fully configured and tested?

## Blockers / tests / deployment
- Blockers: signed-device purchase and recovery/refund tests, live product and security configuration, wallet ownership reconciliation, and verification of current Cloud Run/Play Console state. No evidence v5 has been published or a real purchase completed.
- GitHub Actions checks above **passed**; no new tests were run by this documentation task. The repo's `android-verify.yml` triggers CI on pushes to `main` and PRs; it does **not** deploy. External Google Cloud build/deployment triggers were **not accessible for verification**: a docs-only `main` push should not be assumed free of external side effects.
