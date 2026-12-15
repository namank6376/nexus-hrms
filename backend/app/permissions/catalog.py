from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


@dataclass(frozen=True)
class PermissionDef:
    code: str
    module: str
    resource: str
    action: str
    description: str
    is_sensitive: bool = False


@dataclass(frozen=True)
class ModuleDef:
    code: str
    label: str
    route: str
    icon: str
    order: int
    required_permission: str
    phase: int
    implemented_now: bool


@dataclass(frozen=True)
class RoleSeedDef:
    code: str
    name: str
    description: str
    priority: int
    parent_code: Optional[str]
    grants: List[Tuple[str, str, str]]  # (permission_code, scope_type, effect)


MODULES: List[ModuleDef] = [
    ModuleDef("overview", "Overview", "/overview", "LayoutDashboard", 1, "overview.dashboard:view", 1, True),
    ModuleDef("workspace", "My Workspace", "/my-workspace", "UserCheck", 2, "workspace.self:view", 1, True),
    ModuleDef("employees", "Employee Management", "/employees", "Users", 3, "employees.profile:view", 2, True),
    ModuleDef("attendance", "Attendance", "/attendance", "Clock", 4, "attendance.records:view", 3, True),
    ModuleDef("tasks", "Task Management", "/tasks", "ClipboardList", 5, "tasks.items:view", 6, True),
    ModuleDef("overtime", "Overtime", "/overtime", "Timer", 5, "overtime.requests:view", 4, False),
    ModuleDef("shifts", "Shift Management", "/shifts", "CalendarClock", 6, "shifts.schedules:view", 3, False),
    ModuleDef("leave", "Leave Management", "/leave", "CalendarOff", 7, "leave.requests:view", 4, False),
    ModuleDef("payroll", "Payroll", "/payroll", "Wallet", 8, "payroll.runs:view", 5, False),
    ModuleDef("recruitment", "Recruitment", "/recruitment", "Briefcase", 9, "recruitment.requisitions:view", 6, False),
    ModuleDef("onboarding", "Onboarding", "/onboarding", "UserPlus", 10, "onboarding.tasks:view", 6, False),
    ModuleDef("performance", "Performance", "/performance", "TrendingUp", 11, "performance.reviews:view", 6, True),
    ModuleDef("expenses", "Expenses", "/expenses", "Receipt", 12, "expenses.claims:view", 7, False),
    ModuleDef("assets", "Assets", "/assets", "Laptop", 13, "assets.inventory:view", 7, False),
    ModuleDef("documents", "Documents", "/documents", "FileText", 14, "documents.vault:view", 7, False),
    ModuleDef("reports", "Reports", "/reports", "BarChart3", 15, "reports.analytics:view", 8, False),
    ModuleDef("organization", "Organization", "/organization", "Building2", 16, "organization.structure:view", 1, True),
    ModuleDef("settings", "Settings", "/settings", "Settings", 17, "settings.rbac:view", 1, True),
]


PERMISSION_DEFINITIONS: List[PermissionDef] = [
    # Overview & Workspace
    PermissionDef("overview.dashboard:view", "overview", "dashboard", "view", "View executive and operational overview"),
    PermissionDef("overview.analytics:export", "overview", "analytics", "export", "Export dashboard metrics"),
    PermissionDef("workspace.self:view", "workspace", "self", "view", "Access personal workspace and security settings"),
    PermissionDef("workspace.sessions:manage", "workspace", "sessions", "manage", "Manage own active sessions and MFA"),

    # Organization & Multi-Location
    PermissionDef("organization.orgs:view", "organization", "orgs", "view", "View organization profiles"),
    PermissionDef("organization.orgs:create", "organization", "orgs", "create", "Create new tenant organizations", True),
    PermissionDef("organization.orgs:edit", "organization", "orgs", "edit", "Edit organization profile and policies", True),
    PermissionDef("organization.structure:view", "organization", "structure", "view", "View legal entities, locations, BUs, departments"),
    PermissionDef("organization.structure:create", "organization", "structure", "create", "Create legal entities, locations, BUs, departments"),
    PermissionDef("organization.structure:edit", "organization", "structure", "edit", "Edit legal entities, locations, BUs, departments"),
    PermissionDef("organization.structure:delete", "organization", "structure", "delete", "Archive or delete organization structure entities", True),
    PermissionDef("organization.structure:configure", "organization", "structure", "configure", "Configure organization security & SSO settings", True),

    # Settings, Users, RBAC & Audit
    PermissionDef("settings.rbac:view", "settings", "rbac", "view", "View roles, permission matrix, and access control"),
    PermissionDef("settings.rbac:create", "settings", "rbac", "create", "Create custom roles and permission templates", True),
    PermissionDef("settings.rbac:edit", "settings", "rbac", "edit", "Modify role permissions and overrides", True),
    PermissionDef("settings.rbac:delete", "settings", "rbac", "delete", "Delete custom roles", True),
    PermissionDef("settings.rbac:assign", "settings", "rbac", "assign", "Assign roles and scopes to users", True),
    PermissionDef("settings.users:view", "settings", "users", "view", "View organization users and access status"),
    PermissionDef("settings.users:create", "settings", "users", "create", "Provision user accounts", True),
    PermissionDef("settings.users:edit", "settings", "users", "edit", "Modify user accounts and org memberships", True),
    PermissionDef("settings.users:manage", "settings", "users", "manage", "Unlock accounts, force logout, and admin recovery", True),
    PermissionDef("settings.audit:view", "settings", "audit", "view", "View immutable security and audit logs", True),
    PermissionDef("settings.audit:export", "settings", "audit", "export", "Export audit logs", True),

    # Phase 2–8 Enterprise Module Permissions (Full RBAC Matrix Ready)
    PermissionDef("employees.profile:view", "employees", "profile", "view", "View employee profiles"),
    PermissionDef("employees.profile:create", "employees", "profile", "create", "Create employee records"),
    PermissionDef("employees.profile:edit", "employees", "profile", "edit", "Edit employee profiles"),
    PermissionDef("employees.profile:delete", "employees", "profile", "delete", "Offboard/archive employee records", True),
    PermissionDef("employees.profile:import", "employees", "profile", "import", "Bulk import employees via Excel"),
    PermissionDef("employees.profile:export", "employees", "profile", "export", "Export employee master records", True),
    PermissionDef("employees.compensation:view", "employees", "compensation", "view", "View employee salary & tax details", True),

    PermissionDef("attendance.records:view", "attendance", "records", "view", "View attendance records"),
    PermissionDef("attendance.records:create", "attendance", "records", "create", "Record attendance punches"),
    PermissionDef("attendance.records:edit", "attendance", "records", "edit", "Adjust attendance records", True),
    PermissionDef("attendance.records:approve", "attendance", "records", "approve", "Approve attendance regularization requests"),
    PermissionDef("attendance.records:reject", "attendance", "records", "reject", "Reject attendance regularization requests"),
    PermissionDef("attendance.geofence:configure", "attendance", "geofence", "configure", "Configure office geofences and attendance policies", True),

    PermissionDef("tasks.items:view", "tasks", "items", "view", "View own or authorized employee tasks"),
    PermissionDef("tasks.items:create", "tasks", "items", "create", "Create own tasks or assign tasks to direct reports"),
    PermissionDef("tasks.items:edit", "tasks", "items", "edit", "Update own or authorized employee tasks"),

    PermissionDef("shifts.schedules:view", "shifts", "schedules", "view", "View shift definitions and rosters"),
    PermissionDef("shifts.schedules:manage", "shifts", "schedules", "manage", "Create and assign shifts"),
    PermissionDef("shifts.schedules:approve", "shifts", "schedules", "approve", "Approve shift swap/change requests"),

    PermissionDef("overtime.requests:view", "overtime", "requests", "view", "View overtime requests"),
    PermissionDef("overtime.requests:create", "overtime", "requests", "create", "Submit overtime requests"),
    PermissionDef("overtime.requests:approve", "overtime", "requests", "approve", "Approve overtime claims"),
    PermissionDef("overtime.requests:reject", "overtime", "requests", "reject", "Reject overtime claims"),
    PermissionDef("overtime.policies:configure", "overtime", "policies", "configure", "Configure overtime caps and multipliers", True),

    PermissionDef("leave.requests:view", "leave", "requests", "view", "View leave applications and balances"),
    PermissionDef("leave.requests:create", "leave", "requests", "create", "Apply for leave"),
    PermissionDef("leave.requests:approve", "leave", "requests", "approve", "Approve leave applications"),
    PermissionDef("leave.requests:reject", "leave", "requests", "reject", "Reject leave applications"),
    PermissionDef("leave.policies:configure", "leave", "policies", "configure", "Configure leave policies and accruals", True),

    PermissionDef("payroll.runs:view", "payroll", "runs", "view", "View payroll runs and payslips", True),
    PermissionDef("payroll.runs:manage", "payroll", "runs", "manage", "Execute, approve, and lock payroll runs", True),
    PermissionDef("payroll.runs:approve", "payroll", "runs", "approve", "Approve payroll disbursements", True),
    PermissionDef("payroll.statutory:configure", "payroll", "statutory", "configure", "Configure tax and statutory rules", True),

    PermissionDef("recruitment.requisitions:view", "recruitment", "requisitions", "view", "View job requisitions and candidates"),
    PermissionDef("recruitment.requisitions:manage", "recruitment", "requisitions", "manage", "Manage ATS stages, interviews, and offers"),
    PermissionDef("recruitment.requisitions:approve", "recruitment", "requisitions", "approve", "Approve job requisitions and offers"),

    PermissionDef("onboarding.tasks:view", "onboarding", "tasks", "view", "View onboarding and offboarding checklists"),
    PermissionDef("onboarding.tasks:manage", "onboarding", "tasks", "manage", "Manage onboarding/offboarding tasks"),

    PermissionDef("performance.reviews:view", "performance", "reviews", "view", "View appraisals, OKRs, and KPIs"),
    PermissionDef("performance.reviews:manage", "performance", "reviews", "manage", "Manage review cycles and PIPs"),

    PermissionDef("expenses.claims:view", "expenses", "claims", "view", "View expense claims"),
    PermissionDef("expenses.claims:create", "expenses", "claims", "create", "Submit expense claims"),
    PermissionDef("expenses.claims:approve", "expenses", "claims", "approve", "Approve expense reimbursements"),

    PermissionDef("assets.inventory:view", "assets", "inventory", "view", "View assigned assets and inventory"),
    PermissionDef("assets.inventory:assign", "assets", "inventory", "assign", "Allocate and recover corporate assets"),

    PermissionDef("documents.vault:view", "documents", "vault", "view", "View accessible HR documents and policies"),
    PermissionDef("documents.vault:publish", "documents", "vault", "publish", "Publish company policies and letters"),

    PermissionDef("reports.analytics:view", "reports", "analytics", "view", "View enterprise analytics and reports"),
    PermissionDef("reports.analytics:export", "reports", "analytics", "export", "Export reports to Excel, CSV, and PDF", True),
]


ALL_PERMISSION_CODES = [p.code for p in PERMISSION_DEFINITIONS]


DEFAULT_ROLES: List[RoleSeedDef] = [
    RoleSeedDef(
        code="super_admin",
        name="Super Admin",
        description="Global platform administrator with full cross-organization governance.",
        priority=1,
        parent_code=None,
        grants=[(code, "all", "allow") for code in ALL_PERMISSION_CODES],
    ),
    RoleSeedDef(
        code="organization_admin",
        name="Organization Admin",
        description="Full administrative authority within assigned tenant organizations.",
        priority=10,
        parent_code=None,
        grants=[
            (code, "organization", "allow")
            for code in ALL_PERMISSION_CODES
            if code != "organization.orgs:create"
        ],
    ),
    RoleSeedDef(
        code="hr_executive",
        name="HR Executive",
        description="Manages day-to-day employee lifecycle, onboarding, and HR records.",
        priority=50,
        parent_code="employee",
        grants=[
            ("organization.structure:view", "organization", "allow"),
            ("employees.profile:view", "organization", "allow"),
            ("employees.profile:create", "organization", "allow"),
            ("employees.profile:edit", "organization", "allow"),
            ("attendance.records:view", "organization", "allow"),
            ("tasks.items:view", "organization", "allow"),
            ("tasks.items:create", "organization", "allow"),
            ("tasks.items:edit", "organization", "allow"),
            ("performance.reviews:view", "organization", "allow"),
            ("leave.requests:view", "organization", "allow"),
            ("expenses.claims:view", "organization", "allow"),
            ("onboarding.tasks:view", "organization", "allow"),
            ("onboarding.tasks:manage", "organization", "allow"),
            ("documents.vault:view", "organization", "allow"),
            ("documents.vault:publish", "organization", "allow"),
            # Explicitly deny payroll administration for HR separation of duties
            ("payroll.runs:manage", "organization", "deny"),
            ("payroll.statutory:configure", "organization", "deny"),
        ],
    ),
    RoleSeedDef(
        code="hr_manager",
        name="HR Manager",
        description="Leads HR operations, approvals, attendance policies, and workforce reporting.",
        priority=30,
        parent_code="hr_executive",
        grants=[
            ("organization.structure:create", "organization", "allow"),
            ("organization.structure:edit", "organization", "allow"),
            ("settings.users:view", "organization", "allow"),
            ("settings.users:create", "organization", "allow"),
            ("settings.users:edit", "organization", "allow"),
            ("employees.profile:import", "organization", "allow"),
            ("employees.profile:export", "organization", "allow"),
            ("employees.profile:delete", "organization", "allow"),
            ("attendance.records:approve", "organization", "allow"),
            ("attendance.records:reject", "organization", "allow"),
            ("attendance.geofence:configure", "organization", "allow"),
            ("shifts.schedules:manage", "organization", "allow"),
            ("leave.requests:approve", "organization", "allow"),
            ("leave.requests:reject", "organization", "allow"),
            ("leave.policies:configure", "organization", "allow"),
            ("overtime.requests:approve", "organization", "allow"),
            ("performance.reviews:manage", "organization", "allow"),
            ("reports.analytics:view", "organization", "allow"),
            ("reports.analytics:export", "organization", "allow"),
        ],
    ),
    RoleSeedDef(
        code="hr_director",
        name="HR Director",
        description="Executive HR leadership across all business units and organizational hierarchies.",
        priority=20,
        parent_code="hr_manager",
        grants=[
            ("organization.orgs:edit", "organization", "allow"),
            ("organization.structure:configure", "organization", "allow"),
            ("settings.rbac:view", "organization", "allow"),
            ("settings.audit:view", "organization", "allow"),
            ("recruitment.requisitions:approve", "organization", "allow"),
            ("overtime.policies:configure", "organization", "allow"),
        ],
    ),
    RoleSeedDef(
        code="payroll_admin",
        name="Payroll Administrator",
        description="Administers compensation structures, payroll runs, and statutory filings.",
        priority=35,
        parent_code="employee",
        grants=[
            ("organization.structure:view", "organization", "allow"),
            ("employees.profile:view", "organization", "allow"),
            ("employees.compensation:view", "organization", "allow"),
            ("attendance.records:view", "organization", "allow"),
            ("overtime.requests:view", "organization", "allow"),
            ("payroll.runs:view", "organization", "allow"),
            ("payroll.runs:manage", "organization", "allow"),
            ("payroll.statutory:configure", "organization", "allow"),
            ("reports.analytics:view", "organization", "allow"),
            ("reports.analytics:export", "organization", "allow"),
            # Separation of duties: cannot approve own payroll or alter HR disciplinary/ATS
            ("recruitment.requisitions:manage", "organization", "deny"),
        ],
    ),
    RoleSeedDef(
        code="finance_manager",
        name="Finance Manager",
        description="Approves payroll disbursements, expense claims, and overtime cost budgets.",
        priority=36,
        parent_code="employee",
        grants=[
            ("organization.structure:view", "organization", "allow"),
            ("payroll.runs:view", "organization", "allow"),
            ("payroll.runs:approve", "organization", "allow"),
            ("expenses.claims:view", "organization", "allow"),
            ("expenses.claims:approve", "organization", "allow"),
            ("overtime.requests:view", "organization", "allow"),
            ("reports.analytics:view", "organization", "allow"),
            ("reports.analytics:export", "organization", "allow"),
        ],
    ),
    RoleSeedDef(
        code="employee",
        name="Employee",
        description="Standard self-service employee access scoped strictly to own records.",
        priority=100,
        parent_code=None,
        grants=[
            ("overview.dashboard:view", "self", "allow"),
            ("workspace.self:view", "self", "allow"),
            ("workspace.sessions:manage", "self", "allow"),
            ("employees.profile:view", "self", "allow"),
            ("employees.compensation:view", "self", "allow"),
            ("attendance.records:view", "self", "allow"),
            ("attendance.records:create", "self", "allow"),
            ("tasks.items:view", "self", "allow"),
            ("tasks.items:create", "self", "allow"),
            ("tasks.items:edit", "self", "allow"),
            ("shifts.schedules:view", "self", "allow"),
            ("overtime.requests:view", "self", "allow"),
            ("overtime.requests:create", "self", "allow"),
            ("leave.requests:view", "self", "allow"),
            ("leave.requests:create", "self", "allow"),
            ("payroll.runs:view", "self", "allow"),
            ("performance.reviews:view", "self", "allow"),
            ("expenses.claims:view", "self", "allow"),
            ("expenses.claims:create", "self", "allow"),
            ("assets.inventory:view", "self", "allow"),
            ("documents.vault:view", "self", "allow"),
        ],
    ),
    RoleSeedDef(
        code="team_leader",
        name="Team Leader",
        description="Leads immediate team schedules and operational attendance visibility.",
        priority=80,
        parent_code="employee",
        grants=[
            ("employees.profile:view", "direct_reports", "allow"),
            ("attendance.records:view", "direct_reports", "allow"),
            ("tasks.items:view", "direct_reports", "allow"),
            ("tasks.items:create", "direct_reports", "allow"),
            ("tasks.items:edit", "direct_reports", "allow"),
            ("shifts.schedules:view", "direct_reports", "allow"),
            ("leave.requests:view", "direct_reports", "allow"),
        ],
    ),
    RoleSeedDef(
        code="reporting_manager",
        name="Reporting Manager",
        description="Approves direct reports' leave, attendance, overtime, and reviews.",
        priority=60,
        parent_code="team_leader",
        grants=[
            ("attendance.records:approve", "direct_reports", "allow"),
            ("attendance.records:reject", "direct_reports", "allow"),
            ("overtime.requests:view", "direct_reports", "allow"),
            ("overtime.requests:approve", "direct_reports", "allow"),
            ("overtime.requests:reject", "direct_reports", "allow"),
            ("leave.requests:approve", "direct_reports", "allow"),
            ("leave.requests:reject", "direct_reports", "allow"),
            ("shifts.schedules:approve", "direct_reports", "allow"),
            ("performance.reviews:view", "direct_reports", "allow"),
            ("performance.reviews:manage", "direct_reports", "allow"),
            ("expenses.claims:view", "direct_reports", "allow"),
            ("expenses.claims:approve", "direct_reports", "allow"),
        ],
    ),
    RoleSeedDef(
        code="department_head",
        name="Department Head",
        description="Department-wide workforce, approval, and operational oversight.",
        priority=40,
        parent_code="reporting_manager",
        grants=[
            ("organization.structure:view", "department", "allow"),
            ("employees.profile:view", "department", "allow"),
            ("attendance.records:view", "department", "allow"),
            ("overtime.requests:view", "department", "allow"),
            ("overtime.requests:approve", "department", "allow"),
            ("leave.requests:view", "department", "allow"),
            ("recruitment.requisitions:view", "department", "allow"),
            ("recruitment.requisitions:approve", "department", "allow"),
            ("reports.analytics:view", "department", "allow"),
        ],
    ),
    RoleSeedDef(
        code="recruiter",
        name="Recruiter",
        description="Manages talent acquisition pipelines, interviews, and candidate offers.",
        priority=70,
        parent_code="employee",
        grants=[
            ("organization.structure:view", "organization", "allow"),
            ("recruitment.requisitions:view", "organization", "allow"),
            ("recruitment.requisitions:manage", "organization", "allow"),
            ("onboarding.tasks:view", "organization", "allow"),
        ],
    ),
    RoleSeedDef(
        code="auditor",
        name="Auditor",
        description="Read-only compliance auditor with full visibility into logs and reports.",
        priority=45,
        parent_code=None,
        grants=[
            ("overview.dashboard:view", "organization", "allow"),
            ("workspace.self:view", "self", "allow"),
            ("workspace.sessions:manage", "self", "allow"),
            ("organization.orgs:view", "organization", "allow"),
            ("organization.structure:view", "organization", "allow"),
            ("settings.rbac:view", "organization", "allow"),
            ("settings.users:view", "organization", "allow"),
            ("settings.audit:view", "organization", "allow"),
            ("settings.audit:export", "organization", "allow"),
            ("employees.profile:view", "organization", "allow"),
            ("payroll.runs:view", "organization", "allow"),
            ("reports.analytics:view", "organization", "allow"),
            ("reports.analytics:export", "organization", "allow"),
        ],
    ),
    RoleSeedDef(
        code="it_admin",
        name="IT Administrator",
        description="Manages IT assets, account provisioning, sessions, and SSO configuration.",
        priority=38,
        parent_code="employee",
        grants=[
            ("organization.structure:view", "organization", "allow"),
            ("organization.structure:configure", "organization", "allow"),
            ("settings.rbac:view", "organization", "allow"),
            ("settings.users:view", "organization", "allow"),
            ("settings.users:create", "organization", "allow"),
            ("settings.users:edit", "organization", "allow"),
            ("settings.users:manage", "organization", "allow"),
            ("settings.audit:view", "organization", "allow"),
            ("assets.inventory:view", "organization", "allow"),
            ("assets.inventory:assign", "organization", "allow"),
            ("onboarding.tasks:view", "organization", "allow"),
            ("onboarding.tasks:manage", "organization", "allow"),
        ],
    ),
    RoleSeedDef(
        code="branch_admin",
        name="Branch Administrator",
        description="Location-scoped administrator managing branch offices, geofences, and assets.",
        priority=42,
        parent_code="employee",
        grants=[
            ("organization.structure:view", "location", "allow"),
            ("organization.structure:edit", "location", "allow"),
            ("employees.profile:view", "location", "allow"),
            ("attendance.records:view", "location", "allow"),
            ("attendance.geofence:configure", "location", "allow"),
            ("shifts.schedules:view", "location", "allow"),
            ("shifts.schedules:manage", "location", "allow"),
            ("assets.inventory:view", "location", "allow"),
            ("assets.inventory:assign", "location", "allow"),
        ],
    ),
]


ROLE_WIDGET_MAP: Dict[str, List[str]] = {
    "overview.dashboard:view": ["security_posture"],
    "employees.profile:view": [
        "workforce_kpis",
        "workforce_distributions",
        "upcoming_events",
        "diversity_analytics",
        "attrition_metrics",
    ],
    "organization.structure:view": ["org_summary", "org_entities_breakdown", "locations_coverage"],
    "settings.users:view": ["active_users_sessions"],
    "settings.audit:view": ["recent_audit_events", "suspicious_login_alerts"],
}
