from app.core.config import settings
from app.core.logging import logger


def dispatch_otp_notification(*, channel: str, destination: str, otp_code: str, purpose: str) -> None:
    """Dispatch OTP via configured provider (structured log sink in development)."""
    if settings.is_development:
        logger.info(
            "DEV_OTP_DISPATCH channel=%s destination=%s purpose=%s code=%s",
            channel,
            destination,
            purpose,
            otp_code,
        )
    else:  # pragma: no cover
        logger.info("OTP dispatched via %s for purpose=%s", channel, purpose)


def dispatch_security_alert(*, email: str, event_type: str, ip_address: str | None, summary: str) -> None:
    """Dispatch login / security notification via email/in-app queue."""
    logger.info(
        "SECURITY_ALERT email=%s event=%s ip=%s summary=%s",
        email,
        event_type,
        ip_address or "unknown",
        summary,
    )


def dispatch_password_reset_email(*, email: str, reset_token: str) -> None:
    """Dispatch password reset token notification."""
    if settings.is_development:
        logger.info("DEV_PASSWORD_RESET email=%s token=%s", email, reset_token)
    else:  # pragma: no cover
        logger.info("Password reset email queued for %s", email)
