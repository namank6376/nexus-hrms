import base64
import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken
from jose import JWTError, jwt

from app.core.config import settings

_password_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)


def utc_now() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    if not plain_password or not password_hash:
        return False
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    """Check whether an existing password hash needs upgrading."""
    try:
        return _password_hasher.check_needs_rehash(password_hash)
    except Exception:
        return False


def validate_password_strength(password: str) -> Optional[str]:
    """Validate enterprise password complexity rules; returns error message or None."""
    if len(password) < 10:
        return "Password must be at least 10 characters long."
    if not any(c.isupper() for c in password):
        return "Password must contain at least one uppercase letter."
    if not any(c.islower() for c in password):
        return "Password must contain at least one lowercase letter."
    if not any(c.isdigit() for c in password):
        return "Password must contain at least one numeric digit."
    if not any(not c.isalnum() for c in password):
        return "Password must contain at least one special character."
    return None


def hash_token(raw_token: str) -> str:
    """One-way SHA-256 hash for OTPs, reset tokens, and backup codes."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def verify_hashed_token(raw_token: str, token_hash: str) -> bool:
    """Constant-time verification of a hashed token or OTP."""
    return hmac.compare_digest(hash_token(raw_token), token_hash)


def _derive_fernet() -> Fernet:
    digest = hashlib.sha256(settings.MFA_ENCRYPTION_KEY.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(plaintext: str) -> str:
    """Encrypt sensitive fields such as TOTP shared secrets at rest."""
    return _derive_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str) -> str:
    """Decrypt sensitive secrets stored at rest."""
    try:
        return _derive_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt protected secret.") from exc


def generate_secure_otp(digits: int = 6) -> str:
    """Generate a cryptographically random numeric OTP."""
    upper = 10**digits
    return f"{secrets.randbelow(upper):0{digits}d}"


def generate_backup_codes(count: int = 8) -> list[str]:
    """Generate human-readable one-time MFA recovery codes."""
    codes = []
    for _ in range(count):
        raw = secrets.token_hex(4).upper()
        codes.append(f"{raw[:4]}-{raw[4:]}")
    return codes


def create_jwt_token(
    *,
    subject: str,
    token_type: str,
    expires_delta: timedelta,
    organization_id: Optional[str] = None,
    session_id: Optional[str] = None,
    family_id: Optional[str] = None,
    jti: Optional[str] = None,
    extra_claims: Optional[Dict[str, Any]] = None,
) -> tuple[str, str, datetime]:
    """Create a signed JWT token and return (encoded_jwt, jti, expires_at)."""
    now = utc_now()
    expires_at = now + expires_delta
    token_jti = jti or str(uuid.uuid4())
    payload: Dict[str, Any] = {
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
        "sub": subject,
        "type": token_type,
        "jti": token_jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    if organization_id:
        payload["org_id"] = organization_id
    if session_id:
        payload["sid"] = session_id
    if family_id:
        payload["fid"] = family_id
    if extra_claims:
        payload.update(extra_claims)

    encoded = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return encoded, token_jti, expires_at


def decode_jwt_token(token: str, expected_type: Optional[str] = None) -> Dict[str, Any]:
    """Decode and validate a JWT token, enforcing issuer, audience, expiry, and type."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            audience=settings.JWT_AUDIENCE,
            issuer=settings.JWT_ISSUER,
        )
    except JWTError as exc:
        raise ValueError("Invalid or expired authentication token.") from exc

    if expected_type and payload.get("type") != expected_type:
        raise ValueError(f"Unexpected token type; expected {expected_type}.")
    return payload
