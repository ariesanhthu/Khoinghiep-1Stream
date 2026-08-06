import base64
import hashlib
import hmac
import json
import time
from typing import Any

from cryptography.fernet import Fernet, InvalidToken


class SignedState:
    def __init__(self, secret: str, ttl_seconds: int = 600) -> None:
        if len(secret) < 32:
            raise ValueError("OAuth state secret must contain at least 32 characters")
        self._secret = secret.encode()
        self._ttl_seconds = ttl_seconds

    def dumps(self, payload: dict[str, Any]) -> str:
        body = {**payload, "exp": int(time.time()) + self._ttl_seconds}
        raw = json.dumps(body, separators=(",", ":"), sort_keys=True).encode()
        encoded = base64.urlsafe_b64encode(raw).rstrip(b"=")
        signature = hmac.new(self._secret, encoded, hashlib.sha256).digest()
        return (
            encoded.decode()
            + "."
            + base64.urlsafe_b64encode(signature).rstrip(b"=").decode()
        )

    def loads(self, value: str) -> dict[str, Any]:
        try:
            encoded, provided_signature = value.split(".", 1)
        except ValueError as exc:
            raise ValueError("Invalid OAuth state") from exc

        expected = hmac.new(self._secret, encoded.encode(), hashlib.sha256).digest()
        provided = _decode_b64(provided_signature)
        if not hmac.compare_digest(expected, provided):
            raise ValueError("Invalid OAuth state signature")

        try:
            payload = json.loads(_decode_b64(encoded))
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            raise ValueError("Invalid OAuth state payload") from exc
        if int(payload.get("exp", 0)) < int(time.time()):
            raise ValueError("OAuth state has expired")
        return payload


class TokenCipher:
    def __init__(self, key: str) -> None:
        try:
            self._fernet = Fernet(key.encode())
        except (ValueError, TypeError) as exc:
            raise ValueError(
                "FACEBOOK_GATEWAY_TOKEN_ENCRYPTION_KEY must be a valid Fernet key"
            ) from exc

    def encrypt(self, token: str) -> str:
        return self._fernet.encrypt(token.encode()).decode()

    def decrypt(self, encrypted_token: str) -> str:
        try:
            return self._fernet.decrypt(encrypted_token.encode()).decode()
        except InvalidToken as exc:
            raise ValueError("Stored Facebook token cannot be decrypted") from exc


def _decode_b64(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    try:
        return base64.urlsafe_b64decode(value + padding)
    except (ValueError, TypeError) as exc:
        raise ValueError("Invalid base64 data") from exc
