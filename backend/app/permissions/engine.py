import uuid
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ForbiddenError
from app.core.security import utc_now
from app.models.auth import User, UserOrganizationMembership
from app.models.employee import Employee, ReportingRelationship
from app.models.rbac import Role, RolePermission, UserPermissionOverride, UserRole
from app.permissions.catalog import MODULES, ROLE_WIDGET_MAP


SCOPE_RANK: Dict[str, int] = {
    "all": 100,
    "organization": 80,
    "legal_entity": 60,
    "location": 50,
    "department": 40,
    "direct_reports": 30,
    "self": 10,
}


@dataclass(frozen=True)
class ScopeGrant:
    scope_type: str
    scope_id: Optional[uuid.UUID] = None
    source: str = "role"


@dataclass
class AuthorizationContext:
    user: User
    organization_id: uuid.UUID
    role_codes: List[str]
    role_names: List[str]
    allows: Dict[str, List[ScopeGrant]] = field(default_factory=dict)
    denies: Dict[str, List[ScopeGrant]] = field(default_factory=dict)
    actor_employee_id: Optional[uuid.UUID] = None
    direct_report_user_ids: Set[uuid.UUID] = field(default_factory=set)
    direct_report_employee_ids: Set[uuid.UUID] = field(default_factory=set)

    def _scope_matches(
        self,
        grant: ScopeGrant,
        *,
        target_org_id: Optional[uuid.UUID] = None,
        target_location_id: Optional[uuid.UUID] = None,
        target_department_id: Optional[uuid.UUID] = None,
        target_user_id: Optional[uuid.UUID] = None,
        target_employee_id: Optional[uuid.UUID] = None,
    ) -> bool:
        st = grant.scope_type
        if st == "all":
            return True
        if st == "organization":
            return target_org_id is None or target_org_id == self.organization_id
        if st == "location":
            if target_location_id is not None:
                ref = grant.scope_id or self.user.default_location_id
                return ref == target_location_id
            return True
        if st == "department":
            if target_department_id is not None:
                ref = grant.scope_id or self.user.default_department_id
                return ref == target_department_id
            return True
        if st == "direct_reports":
            if target_employee_id is not None:
                return (
                    target_employee_id == self.actor_employee_id
                    or target_employee_id in self.direct_report_employee_ids
                )
            if target_user_id is not None:
                return (
                    target_user_id == self.user.id
                    or target_user_id in self.direct_report_user_ids
                )
            return True
        if st == "self":
            if target_employee_id is not None and self.actor_employee_id is not None:
                return target_employee_id == self.actor_employee_id
            if target_user_id is not None:
                return target_user_id == self.user.id
            return True
        return False

    def has_permission(
        self,
        permission_code: str,
        *,
        target_org_id: Optional[uuid.UUID] = None,
        target_location_id: Optional[uuid.UUID] = None,
        target_department_id: Optional[uuid.UUID] = None,
        target_user_id: Optional[uuid.UUID] = None,
        target_employee_id: Optional[uuid.UUID] = None,
    ) -> bool:
        """Evaluate explicit DENY-wins RBAC + ABAC scope match."""
        # 1. Explicit denials ALWAYS override role or user allows
        for deny_grant in self.denies.get(permission_code, []):
            if self._scope_matches(
                deny_grant,
                target_org_id=target_org_id,
                target_location_id=target_location_id,
                target_department_id=target_department_id,
                target_user_id=target_user_id,
                target_employee_id=target_employee_id,
            ):
                return False

        # 2. Super admin bypasses missing grants unless explicitly denied above
        if self.user.is_super_admin:
            return True

        # 3. Check matching allow grants
        for allow_grant in self.allows.get(permission_code, []):
            if self._scope_matches(
                allow_grant,
                target_org_id=target_org_id,
                target_location_id=target_location_id,
                target_department_id=target_department_id,
                target_user_id=target_user_id,
                target_employee_id=target_employee_id,
            ):
                return True

        return False

    def best_scope(self, permission_code: str) -> Optional[str]:
        if self.has_permission(permission_code):
            if self.user.is_super_admin and permission_code not in self.allows:
                return "all"
            grants = self.allows.get(permission_code, [])
            if not grants:
                return None
            return max(grants, key=lambda g: SCOPE_RANK.get(g.scope_type, 0)).scope_type
        return None

    def effective_permission_map(self) -> Dict[str, str]:
        """Map granted permission codes to their highest effective scope after denials."""
        result: Dict[str, str] = {}
        candidate_codes: Set[str] = set(self.allows.keys())
        if self.user.is_super_admin:
            from app.permissions.catalog import ALL_PERMISSION_CODES
            candidate_codes.update(ALL_PERMISSION_CODES)

        for code in sorted(candidate_codes):
            scope = self.best_scope(code)
            if scope:
                result[code] = scope
        return result

    def allowed_modules(self) -> List[Dict[str, object]]:
        eff = self.effective_permission_map()
        modules = []
        for mod in sorted(MODULES, key=lambda m: m.order):
            if mod.required_permission in eff:
                modules.append(
                    {
                        "code": mod.code,
                        "label": mod.label,
                        "route": mod.route,
                        "icon": mod.icon,
                        "order": mod.order,
                        "phase": mod.phase,
                        "implemented_now": mod.implemented_now,
                        "scope": eff[mod.required_permission],
                    }
                )
        return modules

    def allowed_widgets(self) -> List[str]:
        eff = self.effective_permission_map()
        widgets: List[str] = []
        for perm_code, widget_ids in ROLE_WIDGET_MAP.items():
            if perm_code in eff:
                for w in widget_ids:
                    if w not in widgets:
                        widgets.append(w)
        return widgets


def resolve_authorization_context(
    db: Session,
    user: User,
    organization_id: uuid.UUID,
) -> AuthorizationContext:
    """Resolve user roles (with inheritance), scoped grants, and explicit denials for an org."""
    if not user.is_super_admin:
        membership = db.scalar(
            select(UserOrganizationMembership).where(
                UserOrganizationMembership.user_id == user.id,
                UserOrganizationMembership.organization_id == organization_id,
                UserOrganizationMembership.status == "active",
            )
        )
        if membership is None:
            raise ForbiddenError(
                message="You do not belong to the requested organization.",
                code="ORGANIZATION_ACCESS_DENIED",
            )

    now = utc_now()
    user_roles = db.scalars(
        select(UserRole)
        .options(selectinload(UserRole.role))
        .where(
            UserRole.user_id == user.id,
            UserRole.organization_id == organization_id,
        )
    ).all()

    active_user_roles = [
        ur
        for ur in user_roles
        if (ur.valid_from is None or ur.valid_from <= now)
        and (ur.valid_until is None or ur.valid_until >= now)
        and ur.role is not None
        and ur.role.is_active
        and not ur.role.is_deleted
    ]

    # Preload roles + permissions in active org or system scope for inheritance traversal
    all_roles = db.scalars(
        select(Role)
        .options(selectinload(Role.role_permissions).selectinload(RolePermission.permission))
        .where(Role.is_deleted.is_(False), Role.is_active.is_(True))
    ).all()
    role_by_id = {r.id: r for r in all_roles}

    allows: Dict[str, List[ScopeGrant]] = {}
    denies: Dict[str, List[ScopeGrant]] = {}
    role_codes: List[str] = []
    role_names: List[str] = []

    for ur in active_user_roles:
        role = role_by_id.get(ur.role_id)
        if not role:
            continue
        if role.code not in role_codes:
            role_codes.append(role.code)
            role_names.append(role.name)

        # Traverse inheritance chain (child -> parent -> grandparent)
        visited: Set[uuid.UUID] = set()
        chain: List[Role] = []
        cursor: Optional[Role] = role
        while cursor is not None and cursor.id not in visited:
            visited.add(cursor.id)
            chain.append(cursor)
            cursor = role_by_id.get(cursor.parent_role_id) if cursor.parent_role_id else None

        for chain_role in reversed(chain):
            for rp in chain_role.role_permissions:
                if not rp.permission:
                    continue
                # UserRole scope bounds the grant if narrower than RolePermission scope
                effective_scope = rp.scope_type
                if SCOPE_RANK.get(ur.scope_type, 100) < SCOPE_RANK.get(rp.scope_type, 100):
                    effective_scope = ur.scope_type
                grant = ScopeGrant(
                    scope_type=effective_scope,
                    scope_id=ur.scope_id,
                    source=f"role:{chain_role.code}",
                )
                target_bucket = denies if rp.effect == "deny" else allows
                target_bucket.setdefault(rp.permission.code, []).append(grant)

    # Apply explicit user-level overrides
    overrides = db.scalars(
        select(UserPermissionOverride)
        .options(selectinload(UserPermissionOverride.permission))
        .where(
            UserPermissionOverride.user_id == user.id,
            UserPermissionOverride.organization_id == organization_id,
        )
    ).all()

    for ov in overrides:
        if not ov.permission:
            continue
        grant = ScopeGrant(scope_type=ov.scope_type, scope_id=ov.scope_id, source="user_override")
        target_bucket = denies if ov.effect == "deny" else allows
        target_bucket.setdefault(ov.permission.code, []).append(grant)

    if user.is_super_admin and "super_admin" not in role_codes:
        role_codes.insert(0, "super_admin")
        role_names.insert(0, "Super Admin")

    # Resolve actor's Employee record & reporting subtree in this organization for ABAC
    actor_emp = db.scalar(
        select(Employee).where(
            Employee.user_id == user.id,
            Employee.organization_id == organization_id,
            Employee.is_deleted.is_(False),
        )
    )
    direct_emp_ids: Set[uuid.UUID] = set()
    direct_user_ids: Set[uuid.UUID] = set()
    if actor_emp:
        rels = db.scalars(
            select(ReportingRelationship).where(
                ReportingRelationship.organization_id == organization_id,
                ReportingRelationship.is_active.is_(True),
            )
        ).all()
        children_by_mgr: Dict[uuid.UUID, List[uuid.UUID]] = {}
        for rel in rels:
            children_by_mgr.setdefault(rel.manager_employee_id, []).append(rel.employee_id)

        queue = list(children_by_mgr.get(actor_emp.id, []))
        while queue:
            eid = queue.pop(0)
            if eid not in direct_emp_ids:
                direct_emp_ids.add(eid)
                queue.extend(children_by_mgr.get(eid, []))

        if direct_emp_ids:
            uid_rows = db.scalars(
                select(Employee.user_id).where(
                    Employee.id.in_(direct_emp_ids),
                    Employee.user_id.is_not(None),
                )
            ).all()
            direct_user_ids = {uid for uid in uid_rows if uid is not None}

    return AuthorizationContext(
        user=user,
        organization_id=organization_id,
        role_codes=role_codes,
        role_names=role_names,
        allows=allows,
        denies=denies,
        actor_employee_id=actor_emp.id if actor_emp else None,
        direct_report_user_ids=direct_user_ids,
        direct_report_employee_ids=direct_emp_ids,
    )
