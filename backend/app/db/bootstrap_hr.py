"""Create the first HR manager account using one-time environment credentials."""

import os
from datetime import timedelta

from pydantic import TypeAdapter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password, utc_now, validate_password_strength
from app.db.seed import ensure_rbac_catalog
from app.db.session import SessionLocal
from app.models.auth import PasswordHistory, User, UserOrganizationMembership
from app.models.organization import Organization
from app.models.rbac import UserRole
from app.schemas.common import EnterpriseEmail
from app.services.audit_service import record_audit_log


def bootstrap_hr_account(
    db: Session,
    *,
    organization_code: str,
    email: str,
    password: str,
) -> User:
    email_norm = TypeAdapter(EnterpriseEmail).validate_python(email)
    password_error = validate_password_strength(password)
    if password_error:
        raise ValueError(password_error)

    organization = db.scalar(
        select(Organization).where(
            Organization.code == organization_code.strip().upper(),
            Organization.is_deleted.is_(False),
            Organization.status == "active",
        )
    )
    if not organization:
        raise ValueError("An active organization with that code was not found.")
    if db.scalar(select(User.id).where(User.email == email_norm)):
        raise ValueError("A user with that email already exists.")

    roles_by_code = ensure_rbac_catalog(db)
    hr_role = roles_by_code.get("hr_manager")
    if not hr_role:
        raise RuntimeError("The HR manager role is not available in the RBAC catalog.")

    active_hr = db.scalar(
        select(User.id)
        .join(UserRole, UserRole.user_id == User.id)
        .where(
            UserRole.role_id == hr_role.id,
            UserRole.organization_id == organization.id,
            User.status == "active",
            User.is_deleted.is_(False),
        )
    )
    if active_hr:
        raise ValueError("An active HR manager already exists; use the authorized user workflow.")

    now = utc_now()
    password_hash = hash_password(password)
    expiry_days = int((organization.security_policy or {}).get("password_expiry_days", 90))
    user = User(
        primary_organization_id=organization.id,
        email=email_norm,
        first_name="HR",
        last_name="Administrator",
        display_name="HR Administrator",
        password_hash=password_hash,
        password_changed_at=now,
        password_expires_at=now + timedelta(days=expiry_days),
        must_change_password=True,
    )
    db.add(user)
    db.flush()
    db.add(PasswordHistory(user_id=user.id, password_hash=password_hash))
    db.add(
        UserOrganizationMembership(
            user_id=user.id,
            organization_id=organization.id,
            is_default=True,
            status="active",
        )
    )
    db.add(
        UserRole(
            user_id=user.id,
            role_id=hr_role.id,
            organization_id=organization.id,
            scope_type="organization",
        )
    )
    record_audit_log(
        db,
        organization_id=organization.id,
        actor_user_id=user.id,
        actor_email=email_norm,
        event_type="BOOTSTRAP_HR_ACCOUNT_CREATED",
        module="settings",
        resource_type="user",
        resource_id=str(user.id),
        action="bootstrap",
        after_state={"email": email_norm, "role": hr_role.code},
    )
    db.commit()
    db.refresh(user)
    return user


def main() -> None:
    organization_code = os.environ.get("BOOTSTRAP_HR_ORGANIZATION_CODE", "")
    email = os.environ.get("BOOTSTRAP_HR_EMAIL", "")
    password = os.environ.get("BOOTSTRAP_HR_PASSWORD", "")
    if not organization_code or not email or not password:
        raise SystemExit(
            "Set BOOTSTRAP_HR_ORGANIZATION_CODE, BOOTSTRAP_HR_EMAIL, and "
            "BOOTSTRAP_HR_PASSWORD before running this one-time command."
        )

    with SessionLocal() as db:
        user = bootstrap_hr_account(
            db,
            organization_code=organization_code,
            email=email,
            password=password,
        )
    print(
        f"Created the first HR manager account for {organization_code.strip().upper()} "
        f"({user.email}). Remove the bootstrap environment variables now."
    )


if __name__ == "__main__":
    main()
