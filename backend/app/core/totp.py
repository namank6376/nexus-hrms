import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote


def generate_totp_secret(num_bytes: int = 20) -> str:
    """Generate a Base32-encoded TOTP secret compliant with RFC 6238."""
    raw = secrets.token_bytes(num_bytes)
    return base64.b32encode(raw).decode("ascii").rstrip("=")


def _totp_at(secret: str, counter: int, digits: int = 6) -> str:
    padded = secret.upper() + "=" * ((8 - len(secret) % 8) % 8)
    key = base64.b32decode(padded, casefold=True)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{code_int % (10**digits):0{digits}d}"


def current_totp_code(secret: str, interval: int = 30, digits: int = 6, now: float | None = None) -> str:
    """Compute the current TOTP code for the given Base32 secret."""
    ts = int(now if now is not None else time.time())
    return _totp_at(secret, ts // interval, digits=digits)


def verify_totp_code(
    secret: str,
    code: str,
    interval: int = 30,
    digits: int = 6,
    valid_window: int = 1,
    now: float | None = None,
) -> bool:
    """Verify a 6-digit TOTP code allowing +-valid_window time drift."""
    cleaned = "".join(ch for ch in code.strip() if ch.isdigit())
    if len(cleaned) != digits:
        return False
    ts = int(now if now is not None else time.time())
    base_counter = ts // interval
    for drift in range(-valid_window, valid_window + 1):
        expected = _totp_at(secret, base_counter + drift, digits=digits)
        if hmac.compare_digest(expected, cleaned):
            return True
    return False


def build_provisioning_uri(secret: str, account_name: str, issuer: str = "NEXUS HRMS") -> str:
    """Build an otpauth:// provisioning URI compatible with Authenticator apps."""
    label = quote(f"{issuer}:{account_name}")
    issuer_param = quote(issuer)
    return f"otpauth://totp/{label}?secret={secret}&issuer={issuer_param}&algorithm=SHA1&digits=6&period=30"
