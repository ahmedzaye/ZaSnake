"""Unit tests of the opt-in tester-only exception (no live Google calls)."""
import hashlib
import unittest

from tester_checkout import tester_allowed, tester_window_open


class TesterCheckoutTests(unittest.TestCase):
    def setUp(self):
        self.now = 1_800_000_000
        self.config = {
            "TESTER_CHECKOUT_ENABLED": "true",
            "TESTER_PGS_PLAYER_SHA256": hashlib.sha256(b"test-player").hexdigest(),
            "TESTER_CHECKOUT_START_UTC": str(self.now - 300),
            "TESTER_CHECKOUT_END_UTC": str(self.now + 3600),
        }

    def test_only_verified_player_id_matches(self):
        self.assertTrue(tester_allowed("test-player", environ=self.config, now=self.now))
        for player in ("different-player", "test-player@domain.com", "", None, "x" * 257):
            with self.subTest(player=player):
                self.assertFalse(tester_allowed(player, environ=self.config, now=self.now))

    def test_defaults_fail_closed(self):
        self.assertFalse(tester_window_open(environ={}, now=self.now))
        self.assertFalse(tester_allowed("test-player", environ={}, now=self.now))
        for setting in self.config:
            cfg = dict(self.config)
            del cfg[setting]
            with self.subTest(missing=setting):
                self.assertFalse(tester_allowed("test-player", environ=cfg, now=self.now))

    def test_bounded_window_and_emergency_kill(self):
        self.assertFalse(tester_allowed("test-player", environ=self.config,
                                        now=self.now - 301))
        self.assertFalse(tester_allowed("test-player", environ=self.config,
                                        now=self.now + 3600))
        self.config["TESTER_CHECKOUT_ENABLED"] = "false"
        self.assertFalse(tester_allowed("test-player", environ=self.config, now=self.now))

    def test_rejects_bad_configurations(self):
        cases = (
            ("TESTER_PGS_PLAYER_SHA256", "test-player"),
            ("TESTER_PGS_PLAYER_SHA256", "A" * 64),
            ("TESTER_PGS_PLAYER_SHA256", "0" * 64 + " "),
            ("TESTER_CHECKOUT_START_UTC", "notanumber"),
            ("TESTER_CHECKOUT_START_UTC", "0"),
            ("TESTER_CHECKOUT_END_UTC", "99999999999999999999999"),
            ("TESTER_CHECKOUT_END_UTC", str(self.now + 6 * 3600)),
            ("TESTER_CHECKOUT_END_UTC", str(self.now - 300)),
            ("TESTER_CHECKOUT_ENABLED", "TRUE"),
        )
        for key, value in cases:
            cfg = dict(self.config)
            cfg[key] = value
            with self.subTest(key=key, value=value):
                self.assertFalse(tester_allowed("test-player", environ=cfg, now=self.now))

    def test_boolean_now_not_accepted(self):
        self.assertFalse(tester_allowed("test-player", environ=self.config, now=True))


if __name__ == "__main__":
    unittest.main()
