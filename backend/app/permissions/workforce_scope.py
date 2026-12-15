import uuid
from typing import Optional, Set

from app.permissions.engine import AuthorizationContext


HR_ROLE_CODES = {"hr_executive", "hr_manager", "hr_director"}


def has_full_workforce_access(auth_ctx: AuthorizationContext) -> bool:
    return auth_ctx.user.is_super_admin or bool(HR_ROLE_CODES.intersection(auth_ctx.role_codes))


def visible_workforce_employee_ids(
    auth_ctx: AuthorizationContext,
    *,
    permission_code: str = "employees.profile:view",
) -> Optional[Set[uuid.UUID]]:
    """Return constrained self/report ids, or None for HR and Super Admin access."""
    if has_full_workforce_access(auth_ctx):
        return None

    visible_ids: Set[uuid.UUID] = set()
    candidates = set(auth_ctx.direct_report_employee_ids)
    if auth_ctx.actor_employee_id:
        candidates.add(auth_ctx.actor_employee_id)

    for employee_id in candidates:
        if auth_ctx.has_permission(
            permission_code,
            target_org_id=auth_ctx.organization_id,
            target_employee_id=employee_id,
        ):
            visible_ids.add(employee_id)
    return visible_ids


def can_view_workforce_employee(
    auth_ctx: AuthorizationContext,
    employee_id: uuid.UUID,
    *,
    permission_code: str = "employees.profile:view",
    target_location_id: Optional[uuid.UUID] = None,
    target_department_id: Optional[uuid.UUID] = None,
    target_user_id: Optional[uuid.UUID] = None,
) -> bool:
    visible_ids = visible_workforce_employee_ids(auth_ctx, permission_code=permission_code)
    if visible_ids is not None and employee_id not in visible_ids:
        return False
    return auth_ctx.has_permission(
        permission_code,
        target_org_id=auth_ctx.organization_id,
        target_location_id=target_location_id,
        target_department_id=target_department_id,
        target_user_id=target_user_id,
        target_employee_id=employee_id,
    )
