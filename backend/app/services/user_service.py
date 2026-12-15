import secrets
import uuid
from datetime import timedelta
from typing import List, Optional, Tuple

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.core.security import hash_password, hash_token, utc_now, validate_password_strength
from app.models.auth import PasswordHistory, PasswordResetToken, User, UserOrganizationMembership
from app.models.organization import Organization
from app.models.rbac import Role, UserRole
from app.schemas.user import (
    AdminPasswordRecoveryResponse,
    AssignUserRolesRequest,
    UserCreate,
    UserOut,
    UserRoleOut,
    UserUpdate,
)
from app.services.audit_service import record_audit_log
from app.services.session_service import revoke_all_user_sessions


def _serialize_user(user: User, org_id: uuid.UUID) -> UserOut:
    org_roles = [
        UserRoleOut(
            id=ur.id,
            role_id=ur.role_id,
            role_code=ur.role.code,
            role_name=ur.role.name,
            scope_type=ur.scope_type,
            scope_id=ur.scope_id,
            valid_from=ur.valid_from,
            valid_until=ur.valid_until,
        )
        for ur in user.user_roles
        if ur.organization_id == org_id and ur.role is not None
    ]
    return UserOut(
        id=user.id,
        primary_organization_id=user.primary_organization_id,
        employee_code=user.employee_code,
        email=user.email,
        phone_number=user.phone_number,
        first_name=user.first_name,
        last_name=user.last_name,
        display_name=user.display_name,
        status=user.status,
        failed_login_attempts=user.failed_login_attempts,
        locked_until=user.locked_until,
        mfa_enabled=user.mfa_enabled,
        must_change_password=user.must_change_password,
        default_location_id=user.default_location_id,
        default_department_id=user.default_department_id,
        last_login_at=user.last_login_at,
        last_login_ip=user.last_login_ip,
        is_super_admin=user.is_super_admin,
        roles=org_roles,
        created_at=user.created_at,
    )


def list_users_in_org(
    db: Session,
    *,
    organization_id: uuid.UUID,
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
    status: Optional[str] = None,
) -> Tuple[List[UserOut], int]:
    filters = [
        User.is_deleted.is_(False),
        User.id.in_(
            select(UserOrganizationMembership.user_id).where(
                UserOrganizationMembership.organization_id == organization_id,
                UserOrganizationMembership.status == "active",
            )
        ),
    ]
    if status:
        filters.append(User.status == status)
    if search:
        term = f"%{search.strip()}%"
        filters.append(
            or_(
                User.email.ilike(term),
                User.display_name.ilike(term),
                User.employee_code.ilike(term),
            )
        )

    total = db.scalar(select(func.count()).select_from(User).where(*filters)) or 0
    rows = db.scalars(
        select(User)
        .options(selectinload(User.user_roles).selectinload(UserRole.role))
        .where(*filters)
        .order_by(asc(User.display_name))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return ([_serialize_user(u, organization_id) for u in rows], total)


def get_user_in_org(db: Session, *, user_id: uuid.UUID, organization_id: uuid.UUID) -> User:
    user = db.scalar(
        select(User)
        .options(selectinload(User.user_roles).selectinload(UserRole.role))
        .join(UserOrganizationMembership, UserOrganizationMembership.user_id == User.id)
        .where(
            User.id == user_id,
            User.is_deleted.is_(False),
            UserOrganizationMembership.organization_id == organization_id,
        )
    )
    if not user:
        raise NotFoundError("User not found in this organization.")
    return user


def create_user(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: UserCreate,
    actor: User,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    commit: bool = True,
) -> UserOut:
    email_norm = payload.email.strip().lower()
    if db.scalar(select(User).where(User.email == email_norm)):
        raise ConflictError(f"User with email '{email_norm}' already exists.")

    err = validate_password_strength(payload.password)
    if err:
        raise ValidationAppError(err)

    org = db.scalar(select(Organization).where(Organization.id == organization_id))
    expiry_days = int((org.security_policy or {}).get("password_expiry_days", 90)) if org else 90
    now = utc_now()
    pw_hash = hash_password(payload.password)

    user = User(
        primary_organization_id=organization_id,
        employee_code=payload.employee_code.upper() if payload.employee_code else None,
        email=email_norm,
        phone_number=payload.phone_number,
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip(),
        display_name=f"{payload.first_name.strip()} {payload.last_name.strip()}",
        password_hash=pw_hash,
        password_changed_at=now,
        password_expires_at=now + timedelta(days=expiry_days),
        must_change_password=payload.must_change_password,
        default_location_id=payload.default_location_id,
        default_department_id=payload.default_department_id,
    )
    db.add(user)
    db.flush()

    db.add(PasswordHistory(user_id=user.id, password_hash=pw_hash))
    db.add(
        UserOrganizationMembership(
            user_id=user.id,
            organization_id=organization_id,
            is_default=True,
            status="active",
        )
    )

    if payload.roles:
        _replace_user_roles(db, user=user, organization_id=organization_id, assignments=payload.roles, actor=actor)
    else:
        default_emp_role = db.scalar(select(Role).where(Role.code == "employee", Role.organization_id.is_(None)))
        if default_emp_role:
            db.add(
                UserRole(
                    user_id=user.id,
                    role_id=default_emp_role.id,
                    organization_id=organization_id,
                    scope_type="self",
                    assigned_by_user_id=actor.id,
                )
            )

    record_audit_log(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="USER_CREATED",
        module="settings",
        resource_type="user",
        resource_id=str(user.id),
        action="create",
        ip_address=ip_address,
        after_state={"email": user.email, "employee_code": user.employee_code},
    )
    db.flush()
    if commit:
        db.commit()
    return _serialize_user(get_user_in_org(db, user_id=user.id, organization_id=organization_id), organization_id)


def update_user(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    payload: UserUpdate,
    actor: User,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> UserOut:
    user = get_user_in_org(db, user_id=user_id, organization_id=organization_id)
    before = {"status": user.status, "first_name": user.first_name, "last_name": user.last_name}
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if k == "employee_code" and v is not None:
            v = v.upper()
        setattr(user, k, v)
    user.display_name = f"{user.first_name} {user.last_name}"

    record_audit_log(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="USER_UPDATED",
        module="settings",
        resource_type="user",
        resource_id=str(user.id),
        action="edit",
        ip_address=ip_address,
        before_state=before,
        after_state={"status": user.status, "display_name": user.display_name},
    )
    db.commit()
    return _serialize_user(get_user_in_org(db, user_id=user.id, organization_id=organization_id), organization_id)


def _replace_user_roles(db: Session, *, user: User, organization_id: uuid.UUID, assignments, actor: User) -> None:
    existing = db.scalars(
        select(UserRole).where(
            UserRole.user_id == user.id,
            UserRole.organization_id == organization_id,
        )
    ).all()
    for row in existing:
        db.delete(row)
    db.flush()

    for item in assignments:
        role = db.scalar(
            select(Role).where(
                Role.id == item.role_id,
                Role.is_deleted.is_(False),
                or_(Role.organization_id.is_(None), Role.organization_id == organization_id),
            )
        )
        if not role:
            raise ValidationAppError("Assigned role does not exist in this organization.")
        if role.code == "super_admin" and not actor.is_super_admin:
            raise ForbiddenError("Only a Super Admin can assign the Super Admin role.")
        db.add(
            UserRole(
                user_id=user.id,
                role_id=role.id,
                organization_id=organization_id,
                scope_type=item.scope_type,
                scope_id=item.scope_id,
                valid_from=item.valid_from,
                valid_until=item.valid_until,
                assigned_by_user_id=actor.id,
            )
        )


def assign_user_roles(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    payload: AssignUserRolesRequest,
    actor: User,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> UserOut:
    user = get_user_in_org(db, user_id=user_id, organization_id=organization_id)
    before_roles = [ur.role.code for ur in user.user_roles if ur.organization_id == organization_id and ur.role]
    _replace_user_roles(db, user=user, organization_id=organization_id, assignments=payload.assignments, actor=actor)
    db.flush()
    updated = get_user_in_org(db, user_id=user.id, organization_id=organization_id)
    after_roles = [ur.role.code for ur in updated.user_roles if ur.organization_id == organization_id and ur.role]

    record_audit_log(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="USER_ROLES_UPDATED",
        module="settings",
        resource_type="user",
        resource_id=str(user.id),
        action="assign",
        ip_address=ip_address,
        before_state={"roles": before_roles},
        after_state={"roles": after_roles},
    )
    db.commit()
    return _serialize_user(updated, organization_id)


def unlock_user_account(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    actor: User,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> UserOut:
    user = get_user_in_org(db, user_id=user_id, organization_id=organization_id)
    user.failed_login_attempts = 0
    user.locked_until = None
    if user.status == "locked":
        user.status = "active"
    record_audit_log(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="USER_ACCOUNT_UNLOCKED",
        module="settings",
        resource_type="user",
        resource_id=str(user.id),
        action="manage",
        ip_address=ip_address,
    )
    db.commit()
    return _serialize_user(get_user_in_org(db, user_id=user.id, organization_id=organization_id), organization_id)


def admin_force_logout_user(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    actor: User,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> int:
    user = get_user_in_org(db, user_id=user_id, organization_id=organization_id)
    return revoke_all_user_sessions(
        db,
        target_user_id=user.id,
        actor_user=actor,
        organization_id=organization_id,
        reason=f"Admin force logout by {actor.email}",
        request_id=request_id,
        ip_address=ip_address,
    )


def admin_issue_password_recovery(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    actor: User,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> AdminPasswordRecoveryResponse:
    user = get_user_in_org(db, user_id=user_id, organization_id=organization_id)
    raw_token = secrets.token_urlsafe(32)
    expires_at = utc_now() + timedelta(hours=2)

    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            issued_by_admin_id=actor.id,
            expires_at=expires_at,
        )
    )
    user.must_change_password = True
    record_audit_log(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="ADMIN_ACCOUNT_RECOVERY_ISSUED",
        module="settings",
        resource_type="user",
        resource_id=str(user.id),
        action="manage",
        ip_address=ip_address,
    )
    db.commit()

    return AdminPasswordRecoveryResponse(
        user_id=user.id,
        recovery_token=raw_token,
        expires_at=expires_at,
        message="One-time recovery token generated. Deliver securely to the employee.",
    )
