import uuid
from typing import List, Optional

from sqlalchemy import asc, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.core.security import utc_now
from app.models.auth import User
from app.models.rbac import Permission, Role, RolePermission, UserPermissionOverride
from app.schemas.rbac import RoleCreate, RolePermissionOut, RoleOut, RoleUpdate, UserPermissionOverrideRequest
from app.services.audit_service import record_audit_log


def _serialize_role(role: Role) -> RoleOut:
    perms = [
        RolePermissionOut(
            permission_code=rp.permission.code,
            module=rp.permission.module,
            action=rp.permission.action,
            effect=rp.effect,
            scope_type=rp.scope_type,
        )
        for rp in role.role_permissions
        if rp.permission is not None
    ]
    return RoleOut(
        id=role.id,
        organization_id=role.organization_id,
        parent_role_id=role.parent_role_id,
        code=role.code,
        name=role.name,
        description=role.description,
        is_system=role.is_system,
        is_template=role.is_template,
        priority=role.priority,
        is_active=role.is_active,
        permissions=sorted(perms, key=lambda p: p.permission_code),
        created_at=role.created_at,
    )


def list_permissions(db: Session) -> List[Permission]:
    return list(db.scalars(select(Permission).order_by(asc(Permission.module), asc(Permission.code))).all())


def list_roles(db: Session, *, organization_id: uuid.UUID) -> List[RoleOut]:
    roles = db.scalars(
        select(Role)
        .options(selectinload(Role.role_permissions).selectinload(RolePermission.permission))
        .where(
            Role.is_deleted.is_(False),
            or_(Role.organization_id.is_(None), Role.organization_id == organization_id),
        )
        .order_by(asc(Role.priority), asc(Role.name))
    ).all()
    return [_serialize_role(r) for r in roles]


def get_role(db: Session, *, role_id: uuid.UUID, organization_id: uuid.UUID) -> Role:
    role = db.scalar(
        select(Role)
        .options(selectinload(Role.role_permissions).selectinload(RolePermission.permission))
        .where(
            Role.id == role_id,
            Role.is_deleted.is_(False),
            or_(Role.organization_id.is_(None), Role.organization_id == organization_id),
        )
    )
    if not role:
        raise NotFoundError("Role not found.")
    return role


def _apply_role_grants(db: Session, role: Role, grants) -> None:
    perm_map = {p.code: p for p in db.scalars(select(Permission)).all()}
    role.role_permissions.clear()
    db.flush()
    seen = set()
    for g in grants:
        perm = perm_map.get(g.permission_code)
        if not perm:
            raise ValidationAppError(f"Unknown permission code: {g.permission_code}")
        key = (perm.id, g.scope_type)
        if key in seen:
            continue
        seen.add(key)
        db.add(
            RolePermission(
                role_id=role.id,
                permission_id=perm.id,
                effect=g.effect,
                scope_type=g.scope_type,
            )
        )


def create_role(
    db: Session,
    *,
    organization_id: uuid.UUID,
    payload: RoleCreate,
    actor: User,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> RoleOut:
    existing = db.scalar(
        select(Role).where(
            Role.code == payload.code,
            or_(Role.organization_id == organization_id, Role.organization_id.is_(None)),
            Role.is_deleted.is_(False),
        )
    )
    if existing:
        raise ConflictError(f"Role code '{payload.code}' already exists.")

    role = Role(
        organization_id=organization_id,
        parent_role_id=payload.parent_role_id,
        code=payload.code,
        name=payload.name.strip(),
        description=payload.description,
        is_system=False,
        is_template=payload.is_template,
        priority=payload.priority,
    )
    db.add(role)
    db.flush()

    if payload.clone_from_role_id and not payload.permissions:
        source_role = get_role(db, role_id=payload.clone_from_role_id, organization_id=organization_id)
        for rp in source_role.role_permissions:
            db.add(
                RolePermission(
                    role_id=role.id,
                    permission_id=rp.permission_id,
                    effect=rp.effect,
                    scope_type=rp.scope_type,
                )
            )
    else:
        _apply_role_grants(db, role, payload.permissions)

    record_audit_log(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="ROLE_CREATED",
        module="settings",
        resource_type="role",
        resource_id=str(role.id),
        action="create",
        ip_address=ip_address,
        after_state={"code": role.code, "name": role.name},
    )
    db.commit()
    return _serialize_role(get_role(db, role_id=role.id, organization_id=organization_id))


def update_role(
    db: Session,
    *,
    organization_id: uuid.UUID,
    role_id: uuid.UUID,
    payload: RoleUpdate,
    actor: User,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> RoleOut:
    role = get_role(db, role_id=role_id, organization_id=organization_id)
    if role.is_system and role.organization_id is None and not actor.is_super_admin:
        raise ForbiddenError("Only Super Admins may modify global system roles.")

    before_perms = [
        f"{rp.permission.code}:{rp.effect}:{rp.scope_type}"
        for rp in role.role_permissions
        if rp.permission
    ]

    if payload.name is not None:
        role.name = payload.name.strip()
    if payload.description is not None:
        role.description = payload.description
    if payload.parent_role_id is not None:
        if payload.parent_role_id == role.id:
            raise ValidationAppError("Role cannot inherit from itself.")
        role.parent_role_id = payload.parent_role_id
    if payload.priority is not None:
        role.priority = payload.priority
    if payload.is_active is not None:
        role.is_active = payload.is_active
    if payload.permissions is not None:
        _apply_role_grants(db, role, payload.permissions)

    db.flush()
    refreshed = get_role(db, role_id=role.id, organization_id=organization_id)
    after_perms = [
        f"{rp.permission.code}:{rp.effect}:{rp.scope_type}"
        for rp in refreshed.role_permissions
        if rp.permission
    ]

    record_audit_log(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="ROLE_UPDATED",
        module="settings",
        resource_type="role",
        resource_id=str(role.id),
        action="edit",
        ip_address=ip_address,
        before_state={"permissions": before_perms},
        after_state={"permissions": after_perms},
    )
    db.commit()
    return _serialize_role(get_role(db, role_id=role.id, organization_id=organization_id))


def delete_role(
    db: Session,
    *,
    organization_id: uuid.UUID,
    role_id: uuid.UUID,
    actor: User,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> None:
    role = get_role(db, role_id=role_id, organization_id=organization_id)
    if role.is_system:
        raise ForbiddenError("Built-in enterprise system roles cannot be deleted.")
    role.is_deleted = True
    role.deleted_at = utc_now()
    role.is_active = False
    record_audit_log(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="ROLE_DELETED",
        module="settings",
        resource_type="role",
        resource_id=str(role.id),
        action="delete",
        ip_address=ip_address,
        before_state={"code": role.code, "name": role.name},
    )
    db.commit()


def set_user_permission_override(
    db: Session,
    *,
    organization_id: uuid.UUID,
    target_user_id: uuid.UUID,
    payload: UserPermissionOverrideRequest,
    actor: User,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> None:
    perm = db.scalar(select(Permission).where(Permission.code == payload.permission_code))
    if not perm:
        raise ValidationAppError(f"Unknown permission code: {payload.permission_code}")

    existing = db.scalar(
        select(UserPermissionOverride).where(
            UserPermissionOverride.user_id == target_user_id,
            UserPermissionOverride.organization_id == organization_id,
            UserPermissionOverride.permission_id == perm.id,
        )
    )
    if existing:
        existing.effect = payload.effect
        existing.scope_type = payload.scope_type
        existing.scope_id = payload.scope_id
        existing.reason = payload.reason
        existing.assigned_by_user_id = actor.id
    else:
        db.add(
            UserPermissionOverride(
                user_id=target_user_id,
                organization_id=organization_id,
                permission_id=perm.id,
                effect=payload.effect,
                scope_type=payload.scope_type,
                scope_id=payload.scope_id,
                reason=payload.reason,
                assigned_by_user_id=actor.id,
            )
        )

    record_audit_log(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="USER_PERMISSION_OVERRIDE_SET",
        module="settings",
        resource_type="user",
        resource_id=str(target_user_id),
        action="edit",
        ip_address=ip_address,
        after_state={
            "permission_code": payload.permission_code,
            "effect": payload.effect,
            "scope_type": payload.scope_type,
            "reason": payload.reason,
        },
    )
    db.commit()
