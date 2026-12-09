import pytest

from app.core.config import Settings
from app.services.sms import SmsDeliveryError, get_sms_sender


def test_console_sms_sender_is_development_only():
    settings = Settings(
        app_env="development",
        sms_provider="console",
        jwt_secret_key="test-secret-key-for-coffee-store-auth-123456",
    )
    sender = get_sms_sender(settings)
    assert sender.__class__.__name__ == "DevelopmentConsoleSmsSender"


def test_console_sms_sender_is_rejected_in_production():
    settings = Settings(
        app_env="production",
        sms_provider="console",
        jwt_secret_key="test-secret-key-for-coffee-store-auth-123456",
    )
    with pytest.raises(SmsDeliveryError):
        get_sms_sender(settings)
