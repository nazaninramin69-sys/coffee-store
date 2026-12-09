"""Development gateway and boundary for a future Iranian PSP adapter.

No network calls, real charges or merchant credentials are used by MockGateway.
A real PSP must verify via its authenticated server API, never a browser result.
"""
import hashlib
import hmac
import secrets
from typing import Protocol

from app.core.config import Settings
from app.services.cart import CartError


class PaymentGateway(Protocol):
    def create(self, order_id: int, amount_toman: int) -> str: ...
    def verify(self, authority: str, amount_toman: int, outcome: str, proof: str) -> bool: ...
    def refund(self, authority: str, amount_toman: int) -> str: ...


class MockGateway:
    def __init__(self, secret: str):
        self.secret = secret.encode()

    def create(self, order_id: int, amount_toman: int) -> str:
        return "mock_" + secrets.token_urlsafe(32)

    def refund(self, authority: str, amount_toman: int) -> str:
        # Pure, deterministic simulation; no external side effects or money movement.
        digest = hmac.new(self.secret, f"coffee-refund-v1:{authority}:{amount_toman}".encode(), hashlib.sha256).hexdigest()
        return "mock-refund:" + digest

    def sign(self, authority: str, amount_toman: int, outcome: str) -> str:
        return hmac.new(self.secret, f"coffee-mock-v1:{authority}:{amount_toman}:{outcome}".encode(), hashlib.sha256).hexdigest()

    def verify(self, authority: str, amount_toman: int, outcome: str, proof: str) -> bool:
        return hmac.compare_digest(self.sign(authority, amount_toman, outcome), proof)


def get_gateway(settings: Settings) -> MockGateway:
    if (settings.payment_provider != "mock" or settings.app_env.lower() not in {"development", "test"}
            or not settings.payment_mock_secret or len(settings.payment_mock_secret) < 32
            or settings.payment_mock_secret.startswith("replace-with")):
        raise CartError("Payment gateway is not configured", 503)
    return MockGateway(settings.payment_mock_secret)
