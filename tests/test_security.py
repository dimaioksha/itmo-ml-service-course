from datetime import timedelta

import pytest

from app.core import security


def test_password_hash_roundtrip() -> None:
    hashed = security.hash_password("hunter2-password")
    assert hashed != "hunter2-password"
    assert security.verify_password("hunter2-password", hashed)
    assert not security.verify_password("wrong-password", hashed)


def test_access_token_contains_role_and_subject() -> None:
    token = security.create_access_token(subject="user-id-123", role="admin")
    payload = security.decode_token(token)
    assert payload["sub"] == "user-id-123"
    assert payload["role"] == "admin"
    assert payload["type"] == "access"


def test_refresh_token_type() -> None:
    token = security.create_refresh_token(subject="user-id-456")
    payload = security.decode_token(token)
    assert payload["type"] == "refresh"
    assert payload["sub"] == "user-id-456"


def test_invalid_token_raises() -> None:
    with pytest.raises(ValueError):
        security.decode_token("not-a-real-jwt")
