import time

from app.security import (
    DUMMY_HASH,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

SECRET = "x" * 40


def test_password_round_trip():
    stored = hash_password("correct horse battery")
    assert stored.startswith("scrypt$")
    assert "correct horse" not in stored
    assert verify_password("correct horse battery", stored)
    assert not verify_password("wrong password", stored)


def test_same_password_gets_different_hashes():
    assert hash_password("same-password") != hash_password("same-password")


def test_malformed_stored_hash_is_rejected_not_crashing():
    for bad in ["", "plain", "bcrypt$a$b", "scrypt$%%%$%%%", "a$b"]:
        assert verify_password("x", bad) is False


def test_dummy_hash_never_matches_real_input():
    assert verify_password("anything", DUMMY_HASH) is False


def test_token_round_trip():
    token = create_access_token(42, secret=SECRET)
    assert decode_access_token(token, secret=SECRET) == 42


def test_token_with_wrong_secret_or_garbage_is_rejected():
    token = create_access_token(42, secret=SECRET)
    assert decode_access_token(token, secret="y" * 40) is None
    assert decode_access_token("not.a.token", secret=SECRET) is None
    assert decode_access_token("", secret=SECRET) is None


def test_expired_token_is_rejected():
    token = create_access_token(42, secret=SECRET, minutes=-1)
    assert decode_access_token(token, secret=SECRET) is None
