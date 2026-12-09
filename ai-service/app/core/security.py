import hashlib
import hmac
import time

from app.core.config import settings

TIMESTAMP_TOLERANCE_SEC = 300


def sign(timestamp: str, body: bytes, secret: str | None = None) -> str:
    """X-Sign = HMAC-SHA256(timestamp + "\\n" + raw_body, secret)。"""
    key = (secret or settings.internal_sign_secret).encode("utf-8")
    payload = timestamp.encode("utf-8") + b"\n" + body
    return hmac.new(key, payload, hashlib.sha256).hexdigest()


def verify(timestamp: str, body: bytes, signature: str, secret: str | None = None) -> bool:
    if not timestamp or not signature:
        return False
    try:
        ts = int(timestamp)
    except ValueError:
        return False
    if abs(int(time.time()) - ts) > TIMESTAMP_TOLERANCE_SEC:
        return False
    return hmac.compare_digest(sign(timestamp, body, secret), signature)
