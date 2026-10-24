import importlib

import pytest
from jose import jwt
from pydantic import ValidationError

from app.core.config import Settings, get_settings

STRONG = "x" * 48
OLD_DEFAULT = "your-secret-key-change-this-in-production"


def test_prod_rejects_default_secret():
    with pytest.raises(ValidationError):
        Settings(env="prod", secret_key=OLD_DEFAULT, _env_file=None)


def test_prod_rejects_short_secret():
    with pytest.raises(ValidationError):
        Settings(env="prod", secret_key="short-but-unique", _env_file=None)


def test_prod_accepts_strong_secret():
    assert Settings(env="prod", secret_key=STRONG, _env_file=None).secret_key == STRONG


def test_dev_allows_default_secret():
    assert Settings(env="dev", secret_key=OLD_DEFAULT, _env_file=None).env == "dev"


def test_cors_origins_parsed_from_comma_list():
    s = Settings(cors_origins="https://a.example, https://b.example,", _env_file=None)
    assert s.cors_origins_list == ["https://a.example", "https://b.example"]


def test_jwt_secret_comes_from_env_and_old_default_tokens_are_rejected(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", STRONG)
    get_settings.cache_clear()
    import app.core.security as auth
    auth = importlib.reload(auth)
    try:
        assert auth.SECRET_KEY == STRONG
        forged = jwt.encode({"sub": "victim", "type": "access"}, OLD_DEFAULT, algorithm="HS256")
        assert auth.verify_token_type(forged, "access") is None
    finally:
        monkeypatch.delenv("SECRET_KEY")
        get_settings.cache_clear()
        importlib.reload(auth)


def test_startup_error_does_not_leak_secrets():
    with pytest.raises(ValidationError) as exc:
        Settings(env="prod", secret_key=OLD_DEFAULT, db_password="hunter2-db-pass", _env_file=None)
    assert "hunter2-db-pass" not in str(exc.value)
    assert OLD_DEFAULT not in str(exc.value)
