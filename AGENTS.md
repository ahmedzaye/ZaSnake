# ZaSnake — Agent Instructions

Scope: entire repository. The **only canonical project-status document** is `STATE.md` at the root of `main`; branches must not maintain independent copies.

## Mandatory workflow
1. **Before every task, regardless of checkout branch:** fetch/read the current `main:STATE.md` (for example, `git fetch origin main && git show origin/main:STATE.md`). Also read `main:AGENTS.md` for these rules. If unavailable, report that limitation; never reconstruct or silently assume project state from chat history.
2. Start with exactly two short lines to the user: **where work stopped** and **the next step**. Wait for explicit authorization before writing or modifying functional code. Explicit documentation-only requests may be performed within their stated scope.
3. Requests to review, investigate, analyze, or diagnose are **read-only**: provide evidence and a proposed change, not a code edit.
4. Make functional changes only on the currently approved development branch (currently identified by `main:STATE.md`). Do not merge, deploy, publish, create a Play release, or push functional code to `main` without the user's explicit approval. The generic `git push origin main` snippet in `README.md` is not a development authorization.
5. At the end of actual work, update **only `main:STATE.md`** with verified results, latest confirmed functional commit, branch, stopping point, next step, decisions, blockers, tests, and deployment state. Remove obsolete completed tasks; distinguish observed evidence from unknown live configuration. Never create or maintain separate branch-specific STATE files.
6. When merging or syncing, preserve the **newest canonical `main:STATE.md`**; do not overwrite it with a stale feature-branch snapshot. Reconcile and update documented facts after the merge only if verified.
7. Documentation-only updates to `main` (including `STATE.md` / `AGENTS.md`) are permitted without merging feature code. Before any `main` push, inspect GitHub workflows and known external deployment triggers; do not presume a docs-only push cannot activate CI or external deployment. Surface unverified triggers.
8. Do not claim a fix, test, migration, purchase, release, or deployment succeeded without evidence from the actual run/environment. Report commands, commit IDs, outputs or run URLs when applicable; otherwise say **not verified**.
9. After every change, report which files changed, what was actually done, what remains open, and whether code, infrastructure, release, or deployment was affected.

## Technical and safety constraints
- Android: Kotlin / Jetpack Compose; application ID `com.zayedart.zasnake`; JDK 17, Android SDK 36 and Gradle 8.13 per `.github/workflows/android-verify.yml`. The wrapper JAR is not committed; CI uses installed `gradle`, not `./gradlew`.
- Backend and billing gateway: Python 3.12. Check `backend/tests` and `billing-gateway/tests`; run the Android/debug and unsigned-release CI checks relevant to any change. Passing unit tests does **not** demonstrate live Google Play purchases or device behavior.
- Google Play Billing v5 work is opt-in / disabled in normal builds. Keep real-money features gated until signed internal license-tester end-to-end checks, Play product configuration, authenticated gateway and Firebase App Check, server-authoritative wallet accounting, and refund/recovery have been verified and approved.
- Preserve the age gate, child-directed privacy/ad restrictions, and separation of local/free currency from server-owned paid balances/items. Never infer eligibility from merely editing a date of birth or from a `POST /session` HTTP 200.
- Keep Cloud Run endpoints private and sensitive flags disabled unless explicitly approved and independently verified; never expose credentials, raw purchase tokens, personal data, or Google OAuth secrets in code, logs, commits, or reports.
- Follow existing project docs and production-safety runbooks for RTDN, Voided Purchases, emulator-only tests, private IAM and fail-closed behavior; do not equate staging or emulator coverage with production readiness.
