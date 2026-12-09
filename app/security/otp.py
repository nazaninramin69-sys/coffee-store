import hashlib
import hmac
import secrets

from app.core.config import Settings


def _otp_secret(settings: Settings) -> bytes:
    secret = settings.otp_secret_key
    if not secret or secret.startswith("replace-with"):
        secret = settings.jwt_secret_key
    if not secret or len(secret) < 32 or secret.startswith("replace-with"):
        raise RuntimeError(
            "OTP_SECRET_KEY (or JWT_SECRET_KEY fallback) must contain at least 32 characters"
        )
    return secret.encode("utf-8")


def generate_otp(length: int = 6) -> str:
    if length < 6 or length > 8:
        raise ValueError("OTP length must be between 6 and 8")
    return f"{secrets.randbelow(10 ** length):0{length}d}"


def hash_otp(phone: str, purpose: str, code: str, settings: Settings) -> str:
    message = f"{phone}:{purpose}:{code}".encode("utf-8")
    return hmac.new(_otp_secret(settings), message, hashlib.sha256).hexdigest()


def verify_otp_hash(phone: str, purpose: str, code: str, expected_hash: str, settings: Settings) -> bool:
    actual = hash_otp(phone, purpose, code, settings)
    return hmac.compare_digest(actual, expected_hash)
