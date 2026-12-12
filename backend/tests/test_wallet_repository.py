"""Schema/guard tests only; live Firestore integration must be tested separately."""
import unittest
from unittest.mock import patch
from wallet_rules import WalletError, WalletState
from wallet_repository import (
    _player_key, _state_from_document, _doc_for, _apply_impl, MAX_EVENTS_PER_WALLET,
    PREMIUM_ITEM_PRICES, credit_verified_purchase, spend_verified_item,
    revoke_purchase,
)


class _Snapshot:
    def __init__(self, value):
        self.value = value
        self.exists = value is not None

    def to_dict(self):
        return self.value


class _Reference:
    def __init__(self, db, collection, document):
        self.db, self.collection, self.document = db, collection, document

    def get(self, transaction=None):
        return _Snapshot(self.db.rows.get((self.collection, self.document)))


class _Collection:
    def __init__(self, db, name):
        self.db, self.name = db, name

    def document(self, name):
        return _Reference(self.db, self.name, name)


class _Transaction:
    def set(self, reference, value):
        reference.db.rows[(reference.collection, reference.document)] = value


class _Database:
    def __init__(self):
        self.rows = {}

    def collection(self, name):
        return _Collection(self, name)

    def transaction(self):
        return _Transaction()


def _apply_without_firestore_sdk(transaction, wallet_ref, change, verify=None):
    return _apply_impl(transaction, wallet_ref, change, verify)


class WalletRepositoryTests(unittest.TestCase):
    def test_player_scoped_key(self):
        a = _player_key("player-one")
        self.assertEqual(len(a), 64)
        self.assertNotEqual(a, _player_key("player-two"))
        self.assertEqual(a, _player_key("player-one"))

    def test_reject_invalid_players(self):
        for p in ("", None, "x" * 257):
            with self.subTest(p=p), self.assertRaises(WalletError):
                _player_key(p)

    def test_schema_balance_and_revocation(self):
        receipt = {"grants": {"p": 1000}, "spends": {"item:skin_egypt": 180},
                   "revoked": {"p": 1000}}
        state = _state_from_document(receipt)
        self.assertEqual(state.balance, -180)
        document = _doc_for(state)
        self.assertEqual(document["schemaVersion"], 1)
        self.assertEqual(document["grants"]["p"], 1000)

    def test_reject_malformed_documents(self):
        invalid = [
            {"grants": []},
            {"grants": {"p": -1000}},
            {"grants": {"p": 1.5}},
            {"grants": {"p": True}},
            {"grants": {"p": 1001}},
            {"grants": {"p": 1000}, "revoked": {"unknown": 100}},
            {"grants": {"p": 1000}, "revoked": {"p": 1001}},
            {"grants": {str(i): 1000 for i in range(MAX_EVENTS_PER_WALLET + 1)}},
        ]
        for doc in invalid:
            with self.subTest(doc=str(doc)[:40]), self.assertRaises(WalletError):
                _state_from_document(doc)

    def test_untrusted_amounts_rejected_early(self):
        with self.assertRaises(WalletError):
            credit_verified_purchase(None, "player", "invalid", 1000)
        with self.assertRaises(WalletError):
            revoke_purchase(None, "player", "not-a-digest", 1000)
        with self.assertRaises(WalletError):
            spend_verified_item(None, "player", "unknown_product")

    def test_server_catalog(self):
        self.assertEqual(PREMIUM_ITEM_PRICES["skin_egypt"], 180)
        self.assertEqual(PREMIUM_ITEM_PRICES["body_crystal"], 350)

    @patch("wallet_repository._apply", side_effect=_apply_without_firestore_sdk)
    def test_credit_requires_committed_verified_purchase(self, _mock_apply):
        db = _Database()
        digest = "a" * 64
        with self.assertRaisesRegex(WalletError, "purchase_not_verified"):
            credit_verified_purchase(db, "player", digest, 1000)
        self.assertNotIn(("paid_wallets_v1", _player_key("player")), db.rows)
        record = {
            "playerId": "player", "accountId": _player_key("player"),
            "productId": "zasnake_coins_1000", "coins": 1000,
            "status": "reserved", "walletCreditedAt": None,
        }
        db.rows[("purchases", digest)] = record
        with self.assertRaisesRegex(WalletError, "purchase_not_verified"):
            credit_verified_purchase(db, "player", digest, 1000)
        record.update(status="consumed", walletCreditedAt="committed")
        record["playerId"] = "another-player"
        with self.assertRaisesRegex(WalletError, "purchase_not_verified"):
            credit_verified_purchase(db, "player", digest, 1000)
        record["playerId"] = "player"
        credited = credit_verified_purchase(db, "player", digest, 1000)
        self.assertEqual(credited.balance, 1000)
        self.assertEqual(db.rows[("paid_wallets_v1", _player_key("player"))]["grants"],
                         {digest: 1000})

    @patch("wallet_repository._apply", side_effect=_apply_without_firestore_sdk)
    def test_spend_requires_verified_ledger_for_every_grant(self, _mock_apply):
        db = _Database()
        digest = "a" * 64
        db.rows[("paid_wallets_v1", _player_key("player"))] = {
            "grants": {digest: 1000}, "spends": {}, "revoked": {},
        }
        with self.assertRaisesRegex(WalletError, "purchase_not_verified"):
            spend_verified_item(db, "player", "skin_egypt")
        db.rows[("purchases", digest)] = {
            "playerId": "player", "accountId": _player_key("player"),
            "productId": "zasnake_coins_1000", "coins": 1000,
            "status": "consumed", "walletCreditedAt": "committed",
        }
        wallet = db.rows[("paid_wallets_v1", _player_key("player"))]
        wallet["grants"]["b" * 64] = 1000
        with self.assertRaisesRegex(WalletError, "purchase_not_verified"):
            spend_verified_item(db, "player", "skin_egypt")
        del wallet["grants"]["b" * 64]
        spent = spend_verified_item(db, "player", "skin_egypt")
        self.assertEqual(spent.balance, 820)
        self.assertEqual(db.rows[("paid_wallets_v1", _player_key("player"))]["spends"],
                         {"item:skin_egypt": 180})


if __name__ == "__main__":
    unittest.main()
