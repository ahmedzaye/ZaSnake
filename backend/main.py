"""Za Snake billing staging server; requires Cloud Run/Firestore/Play API credentials.

NOT production ready until voided-purchase/RTDN reconciliation, abuse limits and
end-to-end tests are implemented. Never put a service account key or OAuth secret
in the Android app, repository, or logs.
"""
import hashlib
import os
import secrets
import time
from urllib.parse import quote

import google.auth
from google.auth.transport.requests import AuthorizedSession
from google.cloud import firestore
from flask import Flask, jsonify, request
import requests

from purchase_validation import validate_product_purchase_v2, PurchaseValidationError
from atomic_wallet_settlement import finalize_consumed_purchase, current_net_grants
from paid_item_entitlements import purchase_paid_item_staging, paid_item_wallet_snapshot_staging
from legacy_ownership import register_legacy_veto, legacy_registered
from wallet_repository import PREMIUM_ITEM_PRICES
from wallet_rules import WalletError
from tester_checkout import tester_allowed, tester_window_open

app = Flask(__name__)
db = firestore.Client()
PACKAGE = "com.zayedart.zasnake"
PRODUCTS = {"zasnake_coins_1000": 1000, "zasnake_coins_2000": 2000,
            "zasnake_coins_4000": 4000}
SCOPES = ["https://www.googleapis.com/auth/androidpublisher"]

# Explicitly off by default. Enabling requires refund reconciliation, server
# authoritative spending, account migration, load tests and abuse controls.
ATOMIC_BILLING_ENABLED = os.environ.get("ATOMIC_BILLING_ENABLED", "false").lower() == "true"
# Independent checkout permission. Operators enable this only after Play API
# permissions, App Check, claim/consume and refund reconciliation pass E2E.
# Existing purchased tokens can still be claimed if checkout is paused.
CHECKOUT_VERIFIED_ENABLED = os.environ.get("CHECKOUT_VERIFIED_ENABLED", "false").lower() == "true"
# Additional independent kill switches. Never enable until legacy ownership is
# reconciled and refund/RTDN recovery plus abuse controls are operational.
PAID_SPENDING_ENABLED = os.environ.get("PAID_SPENDING_ENABLED", "false").lower() == "true"
LEGACY_OWNERSHIP_RECONCILED = os.environ.get("LEGACY_OWNERSHIP_RECONCILED", "false").lower() == "true"


def paid_spending_ready():
    return (ATOMIC_BILLING_ENABLED and PAID_SPENDING_ENABLED
            and LEGACY_OWNERSHIP_RECONCILED)


def _tester_only_window_open():
    """A separate time-limited test exception; never infer global reconciliation."""
    return (not (ATOMIC_BILLING_ENABLED or CHECKOUT_VERIFIED_ENABLED
                 or PAID_SPENDING_ENABLED or LEGACY_OWNERSHIP_RECONCILED)
            and tester_window_open())


def _paid_gate_open(globally_ready):
    # Preserve the original fail-fast behavior when no tester window is open.
    return globally_ready or _tester_only_window_open()


def _player_paid_gate_open(globally_ready, player_id):
    # Play Games player_id comes from the verified server-side OAuth exchange.
    return globally_ready or (_tester_only_window_open() and
                              tester_allowed(player_id))


def failure(code, status):
    return jsonify({"error": code}), status


def play_session():
    credentials, _ = google.auth.default(scopes=SCOPES)
    return AuthorizedSession(credentials)


def product_v2_url(token):
    return ("https://androidpublisher.googleapis.com/androidpublisher/v3/applications/"
            + quote(PACKAGE, safe="") + "/purchases/productsv2/tokens/"
            + quote(token, safe=""))


def consume_url(product, token):
    return ("https://androidpublisher.googleapis.com/androidpublisher/v3/applications/"
            + quote(PACKAGE, safe="") + "/purchases/products/"
            + quote(product, safe="") + "/tokens/" + quote(token, safe="") + ":consume")


def session_player():
    value = request.headers.get("Authorization", "")
    if not value.startswith("Bearer "):
        return None
    bearer = value[len("Bearer "):]
    if len(bearer) < 32 or len(bearer) > 256:
        return None
    digest = hashlib.sha256(bearer.encode("utf-8")).hexdigest()
    snapshot = db.collection("sessions").document(digest).get()
    if not snapshot.exists:
        return None
    info = snapshot.to_dict() or {}
    if info.get("expiresAt", 0) <= time.time():
        return None
    player_id = info.get("playerId")
    return player_id if isinstance(player_id, str) and player_id else None


@app.post("/session")
def create_session():
    payload = request.get_json(silent=True) or {}
    code = payload.get("serverAuthCode", "") if isinstance(payload, dict) else ""
    if not isinstance(code, str) or not (12 <= len(code) <= 4096):
        return failure("invalid_code", 400)
    client_id = os.environ["PGS_WEB_CLIENT_ID"]
    client_secret = os.environ["PGS_WEB_CLIENT_SECRET"]
    try:
        response = requests.post("https://oauth2.googleapis.com/token", data={
            "code": code, "client_id": client_id, "client_secret": client_secret,
            "grant_type": "authorization_code", "redirect_uri": "",
        }, timeout=12)
        response.raise_for_status()
        access_token = response.json()["access_token"]
        player_response = requests.get("https://games.googleapis.com/games/v1/players/me",
            headers={"Authorization": "Bearer " + access_token}, timeout=12)
        player_response.raise_for_status()
        player_id = player_response.json()["playerId"]
    except (requests.RequestException, KeyError, ValueError, TypeError):
        return failure("games_auth_failed", 401)
    if not isinstance(player_id, str) or not player_id:
        return failure("invalid_player", 401)
    random_token = secrets.token_urlsafe(48)
    token_digest = hashlib.sha256(random_token.encode("utf-8")).hexdigest()
    db.collection("sessions").document(token_digest).set({
        "playerId": player_id, "expiresAt": int(time.time()) + 3600,
        "createdAt": firestore.SERVER_TIMESTAMP,
    })
    return jsonify({"sessionToken": random_token,
                    "obfuscatedAccountId": hashlib.sha256(player_id.encode("utf-8")).hexdigest(),
                    "expiresInSeconds": 3600})


@app.get("/checkout-ready")
def checkout_ready():
    """Fail closed until Play verification and the checkout operator switch pass.

    Wallet spending has a separate kill switch. Checkout is enabled only after
    Play API credentials, App Check, claim/consume and refund monitoring work.
    """
    # Never accept a cash purchase while the cosmetic wallet is unusable.
    # Existing purchases can still be claimed during an emergency spending pause.
    globally_ready = CHECKOUT_VERIFIED_ENABLED and paid_spending_ready()
    if not _paid_gate_open(globally_ready):
        return failure("billing_disabled", 503)
    player_id = session_player()
    if not player_id:
        return failure("not_authenticated", 401)
    if not _player_paid_gate_open(globally_ready, player_id):
        return failure("billing_disabled", 503)
    try:
        if not legacy_registered(db, player_id):
            return failure("legacy_sync_required", 409)
    except Exception:
        return failure("legacy_ownership_unavailable", 503)
    return jsonify({"checkoutReady": True})


@app.get("/grants")
def grants():
    if not _paid_gate_open(ATOMIC_BILLING_ENABLED):
        return failure("billing_disabled", 503)
    player_id = session_player()
    if not player_id:
        return failure("not_authenticated", 401)
    if not _player_paid_gate_open(ATOMIC_BILLING_ENABLED, player_id):
        return failure("billing_disabled", 503)
    # Wallet is server-stored. No grants are accepted from local/cloud saves.
    try:
        values = current_net_grants(db, player_id)
    except Exception:
        return failure("purchase_ledger_unavailable", 503)
    return jsonify({"grants": values})


@firestore.transactional
def reserve_once(transaction, ref, player_id, product_id, coins, account_id):
    snapshot = ref.get(transaction=transaction)
    if snapshot.exists:
        row = snapshot.to_dict() or {}
        if (row.get("playerId") != player_id or row.get("productId") != product_id
                or row.get("coins") != coins or row.get("accountId") != account_id):
            return "ownership_conflict"
        return row.get("status", "reserved")
    transaction.create(ref, {"playerId": player_id, "productId": product_id,
        "coins": coins, "accountId": account_id, "status": "reserved",
        "createdAt": firestore.SERVER_TIMESTAMP})
    return "reserved"


@app.post("/claim")
def claim():
    if not _paid_gate_open(ATOMIC_BILLING_ENABLED):
        return failure("billing_disabled", 503)
    player_id = session_player()
    if not player_id:
        return failure("not_authenticated", 401)
    if not _player_paid_gate_open(ATOMIC_BILLING_ENABLED, player_id):
        return failure("billing_disabled", 503)
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return failure("invalid_purchase", 400)
    product_id, token = payload.get("productId"), payload.get("purchaseToken")
    if product_id not in PRODUCTS or not isinstance(token, str) or not (8 <= len(token) <= 4096):
        return failure("invalid_purchase", 400)
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    reference = db.collection("purchases").document(digest)
    account_id = hashlib.sha256(player_id.encode("utf-8")).hexdigest()

    # Existing tokens MUST be re-verified with Google Play; never return credit
    # just because a Firestore record says consumed. Repeated refunds can occur.
    try:
        existing = reference.get()
    except Exception:
        return failure("purchase_ledger_unavailable", 503)
    if existing.exists:
        row = existing.to_dict() or {}
        if (row.get("playerId") != player_id or row.get("productId") != product_id
                or row.get("accountId") != account_id):
            return failure("ownership_conflict", 409)
        if row.get("status") not in ("reserved", "consumed") or row.get("revokedCoins", 0):
            return failure("not_entitled", 409)

    try:
        session = play_session()
        resp = session.get(product_v2_url(token), timeout=12)
        resp.raise_for_status()
        receipt = resp.json()
    except (requests.RequestException, ValueError, TypeError):
        return failure("play_verification_unavailable", 503)
    try:
        consumption_state = validate_product_purchase_v2(receipt, product_id, account_id)
    except PurchaseValidationError:
        return failure("purchase_not_verified_or_pending", 409)

    # Never create a new entitlement for a token that was consumed by someone else.
    if consumption_state == "CONSUMPTION_STATE_CONSUMED" and not existing.exists:
        return failure("unrecognized_consumed_token", 409)

    try:
        status = reserve_once(db.transaction(), reference, player_id,
                              product_id, PRODUCTS[product_id], account_id)
    except Exception:
        return failure("purchase_ledger_unavailable", 503)
    if status == "ownership_conflict":
        return failure("ownership_conflict", 409)
    if status not in ("reserved", "consumed"):
        return failure("not_entitled", 409)
    # A previously finalized purchase reporting unconsumed is inconsistent.
    if status == "consumed" and consumption_state != "CONSUMPTION_STATE_CONSUMED":
        return failure("inconsistent_purchase_state", 409)
    if consumption_state == "CONSUMPTION_STATE_YET_TO_BE_CONSUMED":
        try:
            response = session.post(consume_url(product_id, token), timeout=12)
            response.raise_for_status()
        except requests.RequestException:
            # Network ambiguity: retry must verify Google Play again. If Play
            # consumed already, the Firestore reservation is recoverable.
            return failure("consume_pending_retry", 503)
    try:
        # The purchase document status and wallet credit are committed together.
        # Never perform Google Play HTTP calls inside the Firestore transaction.
        granted = finalize_consumed_purchase(db, digest, player_id, product_id, account_id)
    except WalletError:
        return failure("not_entitled", 409)
    except Exception:
        return failure("purchase_ledger_unavailable", 503)
    return jsonify({"grants": granted})



@app.post("/legacy-ownership")
def register_legacy_ownership():
    """Authenticated, additive spend veto; reports cannot grant paid items."""
    player_id = session_player()
    if not player_id:
        return failure("not_authenticated", 401)
    if not request.is_json:
        return failure("json_required", 415)
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or set(payload) != {"ownedItemIds"}:
        return failure("invalid_legacy_ownership", 400)
    try:
        result = register_legacy_veto(db, player_id, payload["ownedItemIds"])
    except WalletError:
        return failure("invalid_legacy_ownership", 400)
    except Exception:
        return failure("legacy_ownership_unavailable", 503)
    return jsonify(result)


@app.get("/paid-wallet")
def paid_wallet():
    """Authenticated read of *paid-only* wallet, NOT the local earned coin balance.

    No mobile Gateway route exists yet. This endpoint is closed unless all
    explicit readiness flags are present.
    """
    global_spending = paid_spending_ready()
    if not _paid_gate_open(global_spending):
        return failure("paid_spending_disabled", 503)
    player_id = session_player()
    if not player_id:
        return failure("not_authenticated", 401)
    if not _player_paid_gate_open(global_spending, player_id):
        return failure("paid_spending_disabled", 503)
    try:
        snapshot = paid_item_wallet_snapshot_staging(db, player_id)
    except (WalletError, Exception):
        return failure("paid_wallet_unavailable", 503)
    return jsonify(snapshot)


@app.post("/paid-wallet/items")
def purchase_paid_wallet_item():
    """Atomic, idempotent paid-only item spend. Never trust client prices/IDs.

    A migration decision is required before enabling: the backend cannot know
    what a player already bought with local/free coins on previous devices.
    """
    global_spending = paid_spending_ready()
    if not _paid_gate_open(global_spending):
        return failure("paid_spending_disabled", 503)
    player_id = session_player()
    if not player_id:
        return failure("not_authenticated", 401)
    if not _player_paid_gate_open(global_spending, player_id):
        return failure("paid_spending_disabled", 503)
    if not request.is_json:
        return failure("json_required", 415)
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or set(payload) != {"itemId"}:
        return failure("invalid_paid_item", 400)
    item_id = payload["itemId"]
    if not isinstance(item_id, str) or item_id not in PREMIUM_ITEM_PRICES:
        return failure("unknown_paid_item", 400)
    try:
        result = purchase_paid_item_staging(db, player_id, item_id)
    except WalletError as error:
        if str(error) == "already_owned_legacy":
            return failure("already_owned_legacy", 409)
        if str(error) == "legacy_sync_required":
            return failure("legacy_sync_required", 409)
        if str(error) == "insufficient_funds":
            return failure("insufficient_paid_balance", 409)
        return failure("paid_item_unavailable", 409)
    except Exception:
        return failure("paid_wallet_unavailable", 503)
    return jsonify(result)


@app.get("/health")
def health():
    return jsonify({"ok": True, "stage": "staging"})


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", "8080")), host="0.0.0.0")
