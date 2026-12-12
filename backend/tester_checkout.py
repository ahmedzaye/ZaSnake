"""Fail-closed, short-lived single-player checkout exception for staging E2E.

This cannot authorize a Google account email. Only the Play Games player ID,
obtained by the backend from Google's authenticated API, may be matched.
No purchase tokens, user IDs, or environment contents are logged here.
"""
import hashlib
import hmac
import os
import re
import time

MAX_WINDOW_SECONDS = 4 * 60 * 60
_HASH = re.compile(r"[0-9a-f]{64}\Z")
_EPOCH = re.compile(r"[0-9]{10}\Z")


def tester_window_open(*, environ=None, now=None):
    """True only during an explicitly bounded UTC window with valid identity."""
    cfg = os.environ if environ is None else environ
    if cfg.get("TESTER_CHECKOUT_ENABLED") != "true":
        return False
    digest = cfg.get("TESTER_PGS_PLAYER_SHA256", "")
    start_raw = cfg.get("TESTER_CHECKOUT_START_UTC", "")
    end_raw = cfg.get("TESTER_CHECKOUT_END_UTC", "")
    if (not isinstance(digest, str) or not _HASH.fullmatch(digest)
            or not isinstance(start_raw, str) or not _EPOCH.fullmatch(start_raw)
            or not isinstance(end_raw, str) or not _EPOCH.fullmatch(end_raw)):
        return False
    start, end = int(start_raw), int(end_raw)
    if not 0 < end - start <= MAX_WINDOW_SECONDS:
        return False
    current = time.time() if now is None else now
    return type(current) in (int, float) and start <= current < end


def tester_allowed(player_id, *, environ=None, now=None):
    """Compare server-verified PGS identity to one configured player digest."""
    if not isinstance(player_id, str) or not (1 <= len(player_id) <= 256):
        return False
    cfg = os.environ if environ is None else environ
    if not tester_window_open(environ=cfg, now=now):
        return False
    candidate = hashlib.sha256(player_id.encode("utf-8")).hexdigest()
    return hmac.compare_digest(candidate, cfg["TESTER_PGS_PLAYER_SHA256"])
