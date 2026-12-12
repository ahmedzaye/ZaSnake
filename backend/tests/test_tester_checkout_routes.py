"""HTTP gate regression tests; no Google Play, IAM, or Firestore network calls."""
import hashlib
import importlib
import os
import time
import unittest
from unittest.mock import MagicMock, patch


class TesterRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch("google.cloud.firestore.Client", return_value=MagicMock()):
            cls.server = importlib.import_module("main")
        cls.client = cls.server.app.test_client()

    def setUp(self):
        self.original = (
            self.server.ATOMIC_BILLING_ENABLED,
            self.server.CHECKOUT_VERIFIED_ENABLED,
            self.server.PAID_SPENDING_ENABLED,
            self.server.LEGACY_OWNERSHIP_RECONCILED,
        )
        self.server.ATOMIC_BILLING_ENABLED = False
        self.server.CHECKOUT_VERIFIED_ENABLED = False
        self.server.PAID_SPENDING_ENABLED = False
        self.server.LEGACY_OWNERSHIP_RECONCILED = False
        now = int(time.time())
        self.config = patch.dict(os.environ, {
            "TESTER_CHECKOUT_ENABLED": "true",
            "TESTER_PGS_PLAYER_SHA256": hashlib.sha256(b"approved-player").hexdigest(),
            "TESTER_CHECKOUT_START_UTC": str(now - 60),
            "TESTER_CHECKOUT_END_UTC": str(now + 900),
        })
        self.config.start()

    def tearDown(self):
        self.config.stop()
        (self.server.ATOMIC_BILLING_ENABLED,
         self.server.CHECKOUT_VERIFIED_ENABLED,
         self.server.PAID_SPENDING_ENABLED,
         self.server.LEGACY_OWNERSHIP_RECONCILED) = self.original

    def test_checkout_ready_requires_only_approved_authenticated_player_and_legacy(self):
        with (patch.object(self.server, "session_player", return_value="approved-player"),
              patch.object(self.server, "legacy_registered", return_value=True)):
            self.assertEqual(self.client.get("/checkout-ready").get_json(),
                             {"checkoutReady": True})
        with (patch.object(self.server, "session_player", return_value="another-player"),
              patch.object(self.server, "legacy_registered") as legacy):
            self.assertEqual(self.client.get("/checkout-ready").status_code, 503)
        legacy.assert_not_called()
        with patch.object(self.server, "session_player", return_value=None):
            self.assertEqual(self.client.get("/checkout-ready").status_code, 401)
        with (patch.object(self.server, "session_player", return_value="approved-player"),
              patch.object(self.server, "legacy_registered", return_value=False)):
            self.assertEqual(self.client.get("/checkout-ready").status_code, 409)

    def test_tester_may_read_only_own_grants_and_wallet(self):
        with (patch.object(self.server, "session_player", return_value="approved-player"),
              patch.object(self.server, "current_net_grants", return_value={}) as grants,
              patch.object(self.server, "paid_item_wallet_snapshot_staging",
                           return_value={"spendablePaidCoins": 0,
                                         "ownedPaidItemIds": []}) as wallet):
            self.assertEqual(self.client.get("/grants").status_code, 200)
            self.assertEqual(self.client.get("/paid-wallet").status_code, 200)
        grants.assert_called_once()
        wallet.assert_called_once()
        with (patch.object(self.server, "session_player", return_value="another-player"),
              patch.object(self.server, "current_net_grants") as grants,
              patch.object(self.server, "paid_item_wallet_snapshot_staging") as wallet):
            self.assertEqual(self.client.get("/grants").status_code, 503)
            self.assertEqual(self.client.get("/paid-wallet").status_code, 503)
        grants.assert_not_called()
        wallet.assert_not_called()

    def test_claim_and_spend_reject_other_player_before_side_effects(self):
        with (patch.object(self.server, "session_player", return_value="another-player"),
              patch.object(self.server, "play_session") as play,
              patch.object(self.server, "purchase_paid_item_staging") as spend):
            self.assertEqual(self.client.post("/claim", json={
                "productId": "zasnake_coins_1000", "purchaseToken": "never-accept"
            }).status_code, 503)
            self.assertEqual(self.client.post("/paid-wallet/items", json={
                "itemId": "theme_ocean"
            }).status_code, 503)
        play.assert_not_called()
        spend.assert_not_called()

    def test_claim_and_spend_reach_validation_for_approved_player(self):
        with (patch.object(self.server, "session_player", return_value="approved-player"),
              patch.object(self.server, "play_session") as play,
              patch.object(self.server, "purchase_paid_item_staging") as spend):
            self.assertEqual(self.client.post("/claim", json={
                "productId": "invalid", "purchaseToken": "testtoken"
            }).status_code, 400)
            self.assertEqual(self.client.post("/paid-wallet/items", json={
                "itemId": "invalid"
            }).status_code, 400)
        play.assert_not_called()
        spend.assert_not_called()

    def test_tester_claim_verifies_consumes_and_credits_only_google_owned_purchase(self):
        import hashlib
        account_hash = hashlib.sha256(b"approved-player").hexdigest()
        purchase_digest = "c" * 64
        valid_receipt = {
            "purchaseStateContext": {"purchaseState": "PURCHASED"},
            "obfuscatedExternalAccountId": account_hash,
            "productLineItem": [{
                "productId": "zasnake_coins_1000",
                "productOfferDetails": {
                    "quantity": 1,
                    "refundableQuantity": 1,
                    "consumptionState": "CONSUMPTION_STATE_YET_TO_BE_CONSUMED"
                }
            }]
        }
        play = MagicMock()
        play.get.return_value.json.return_value = valid_receipt
        db = MagicMock()
        db.collection.return_value.document.return_value.get.return_value.exists = False
        with (patch.object(self.server, "session_player", return_value="approved-player"),
              patch.object(self.server, "play_session", return_value=play),
              patch.object(self.server, "db", db),
              patch.object(self.server, "reserve_once", return_value="reserved") as reserve,
              patch.object(self.server, "finalize_consumed_purchase",
                           return_value={purchase_digest: 1000}) as finalize):
            response = self.client.post("/claim", json={
                "productId": "zasnake_coins_1000", "purchaseToken": "sample-token"
            })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["grants"], {purchase_digest: 1000})
        play.get.assert_called_once()
        play.post.assert_called_once()  # Google Play consume endpoint
        reserve.assert_called_once()
        finalize.assert_called_once()  # authoritative wallet write

        # Replayed token from another PGS identity must fail ownership binding.
        valid_receipt["obfuscatedExternalAccountId"] = hashlib.sha256(
            b"other-player").hexdigest()
        play.reset_mock()
        with (patch.object(self.server, "session_player", return_value="approved-player"),
              patch.object(self.server, "play_session", return_value=play),
              patch.object(self.server, "db", db),
              patch.object(self.server, "reserve_once") as reserve,
              patch.object(self.server, "finalize_consumed_purchase") as finalize):
            response = self.client.post("/claim", json={
                "productId": "zasnake_coins_1000", "purchaseToken": "sample-token"
            })
        self.assertEqual(response.status_code, 409)
        reserve.assert_not_called()
        finalize.assert_not_called()
        play.post.assert_not_called()

    def test_partial_global_flag_configuration_does_not_enable_tester_bypass(self):
        self.server.PAID_SPENDING_ENABLED = True
        with patch.object(self.server, "session_player") as session:
            self.assertEqual(self.client.get("/checkout-ready").status_code, 503)
            self.assertEqual(self.client.get("/grants").status_code, 503)
        session.assert_not_called()

    def test_kill_switch_closes_all_tester_paid_routes(self):
        os.environ["TESTER_CHECKOUT_ENABLED"] = "false"
        with patch.object(self.server, "session_player") as session:
            paths = [
                ("get", "/checkout-ready", None),
                ("get", "/grants", None),
                ("get", "/paid-wallet", None),
                ("post", "/claim", {"productId": "zasnake_coins_1000", "purchaseToken": "x"}),
                ("post", "/paid-wallet/items", {"itemId": "theme_ocean"}),
            ]
            for method, endpoint, data in paths:
                with self.subTest(path=endpoint):
                    result = (self.client.get(endpoint) if method == "get"
                              else self.client.post(endpoint, json=data))
                    self.assertEqual(result.status_code, 503)
        session.assert_not_called()


if __name__ == "__main__":
    unittest.main()
