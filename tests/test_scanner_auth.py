import pytest

from app.scanner_auth import (
    ScannerAuthConfigurationError,
    create_scanner_session,
    verify_scanner_owner_password,
    verify_scanner_session,
)


SECRET = "test-only-session-secret-with-more-than-32-chars"


def test_signed_session_round_trip_and_expiry():
    token = create_scanner_session(secret=SECRET, now=1_000, ttl_seconds=60)
    assert verify_scanner_session(token, secret=SECRET, now=1_001)
    assert verify_scanner_session(token, secret=SECRET, now=1_059)
    assert not verify_scanner_session(token, secret=SECRET, now=1_060)


def test_session_rejects_tampering_and_wrong_secret():
    token = create_scanner_session(secret=SECRET, now=1_000)
    encoded, signature = token.split(".")
    replacement = ("A" if signature[0] != "A" else "B") + signature[1:]
    assert not verify_scanner_session(encoded + "." + replacement, secret=SECRET, now=1_001)
    assert not verify_scanner_session(token, secret="a-different-secret-that-is-long-enough", now=1_001)


@pytest.mark.parametrize("token", [None, "", "no-separator", "a.b.c", "%%% .%%%"])
def test_session_rejects_malformed_tokens(token):
    assert not verify_scanner_session(token, secret=SECRET, now=1_001)


def test_session_rejects_future_issued_token():
    token = create_scanner_session(secret=SECRET, now=2_000)
    assert not verify_scanner_session(token, secret=SECRET, now=1_999)


def test_session_rejects_weak_secret_configuration():
    with pytest.raises(ScannerAuthConfigurationError):
        create_scanner_session(secret="too-short", now=1_000)
    assert not verify_scanner_session("anything", secret="too-short", now=1_001)


def test_session_lifetime_is_bounded():
    with pytest.raises(ValueError):
        create_scanner_session(secret=SECRET, now=1_000, ttl_seconds=0)
    with pytest.raises(ValueError):
        create_scanner_session(secret=SECRET, now=1_000, ttl_seconds=8 * 60 * 60 + 1)


def test_owner_password_is_fail_closed_and_constant_time_comparable(monkeypatch):
    monkeypatch.delenv("SCANNER_OWNER_PASSWORD", raising=False)
    assert not verify_scanner_owner_password("anything")
    monkeypatch.setenv("SCANNER_OWNER_PASSWORD", "owner-password-long-enough")
    assert verify_scanner_owner_password("owner-password-long-enough")
    assert not verify_scanner_owner_password("wrong-password")
    monkeypatch.setenv("SCANNER_OWNER_PASSWORD", "short")
    assert not verify_scanner_owner_password("short")
