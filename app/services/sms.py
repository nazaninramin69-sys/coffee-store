import logging
from typing import Protocol

from app.core.config import Settings


logger = logging.getLogger("coffee_store.sms")


class SmsDeliveryError(Exception):
    pass


class SmsSender(Protocol):
    def send(self, phone: str, message: str) -> None:
        ...


class DevelopmentConsoleSmsSender:
    """Development-only sender. Never enable console OTP delivery in production."""

    def send(self, phone: str, message: str) -> None:
        logger.warning("DEVELOPMENT SMS destination=%s message=%s", phone, message)


def get_sms_sender(settings: Settings) -> SmsSender:
    if settings.sms_provider == "console" and settings.app_env.lower() in {
        "development",
        "dev",
        "test",
    }:
        return DevelopmentConsoleSmsSender()
    raise SmsDeliveryError(
        "No production SMS adapter is configured. Select and implement an SMS provider."
    )


def send_sms(settings: Settings, phone: str, message: str) -> None:
    get_sms_sender(settings).send(phone, message)
