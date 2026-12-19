from uuid import uuid4

import jwt
import pytest

from src.auth import utils
from src.auth.config import auth_settings


def test_password_hash_verifies_only_the_original() -> None:
    password_hash = utils.hash_password("contraseña-segura")

    assert "contraseña-segura" not in password_hash
    assert utils.verify_password(password_hash, "contraseña-segura")
    assert not utils.verify_password(password_hash, "otra-contraseña")


def test_session_token_identifies_the_user() -> None:
    user_id = uuid4()

    assert utils.read_session_token(utils.create_session_token(user_id)) == user_id


def test_expired_session_token_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_settings, "SESSION_DAYS", -1)

    assert utils.read_session_token(utils.create_session_token(uuid4())) is None


@pytest.mark.parametrize(
    "token",
    [
        "no-es-un-jwt",
        jwt.encode({"sub": str(uuid4()), "exp": 9999999999}, "x" * 32, algorithm="HS256"),
        jwt.encode({"sub": str(uuid4()), "exp": 9999999999}, None, algorithm="none"),
    ],
    ids=["ilegible", "otra-clave", "sin-firma"],
)
def test_forged_session_token_is_rejected(token: str) -> None:
    assert utils.read_session_token(token) is None
