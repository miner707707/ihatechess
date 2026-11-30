"""Pro licence tokens: ``base64url(json payload).base64url(Ed25519 signature)``, checked offline.

Only the holder of the private key (the developer, later the payment backend) can issue a licence; the app
ships the public key and verifies the signature and expiry. Never commit the private key.
"""

from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


@dataclass(frozen=True)
class Licence:
    id: str
    plan: str  # "pro"
    expires: int  # unix seconds; the backend re-issues on each renewal
    issued: int


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def issue(private_key: Ed25519PrivateKey, licence_id: str, plan: str, expires: int, issued: int) -> str:
    body = _b64(json.dumps({"id": licence_id, "plan": plan, "exp": expires, "iat": issued},
                           separators=(",", ":"), sort_keys=True).encode())
    return f"{body}.{_b64(private_key.sign(body.encode()))}"


def verify(token: str, public_key: bytes, now: float) -> Licence | None:
    """The licence if ``token`` is signed by ``public_key`` and not expired; otherwise None."""
    try:
        body, sig = token.strip().split(".")
        Ed25519PublicKey.from_public_bytes(public_key).verify(_unb64(sig), body.encode())
        data = json.loads(_unb64(body))
        lic = Licence(str(data["id"]), str(data["plan"]), int(data["exp"]), int(data["iat"]))
    except (ValueError, KeyError, TypeError, InvalidSignature, binascii.Error):
        return None
    return lic if lic.expires > now else None
