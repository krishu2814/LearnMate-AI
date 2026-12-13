import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_production_rejects_default_secret_key():
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(
            ENVIRONMENT="production",
            CORS_ORIGINS=["https://app.learnmate.ai"],
        )


def test_production_rejects_short_secret_key():
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(
            ENVIRONMENT="production",
            SECRET_KEY="too_short_secret",
            CORS_ORIGINS=["https://app.learnmate.ai"],
        )


def test_production_rejects_wildcard_cors():
    with pytest.raises(ValidationError, match="CORS_ORIGINS"):
        Settings(
            ENVIRONMENT="production",
            SECRET_KEY="a" * 32,
            CORS_ORIGINS=["*"],
        )


def test_production_accepts_hardened_settings():
    cfg = Settings(
        ENVIRONMENT="production",
        SECRET_KEY="a" * 32,
        CORS_ORIGINS=["https://app.learnmate.ai"],
    )
    assert cfg.ENVIRONMENT == "production"
    assert cfg.CORS_ORIGINS == ["https://app.learnmate.ai"]
