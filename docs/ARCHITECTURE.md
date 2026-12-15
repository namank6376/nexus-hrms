# NEXUS HRMS — Enterprise Architecture & Directory Structure

## 1. Architectural Principles

NEXUS HRMS is an enterprise, multi-tenant, multi-company, and multi-location Human Resource Management & Workforce Intelligence Platform designed for multinational corporations (MNCs).

### Core Architectural Tenets
1. **Strict Tenant & Organization Isolation**: Every tenant-owned record carries `organization_id` (plus optional `legal_entity_id`, `location_id`, `business_unit_id`, and `department_id` scopes). Isolation is enforced in backend dependency injection, service authorization, and repository queries—never via frontend filtering alone.
2. **Defense-in-Depth Security (RBAC + ABAC)**:
   - Authentication uses **Argon2id** password hashing, short-lived **JWT Access Tokens** (15m default), rotating **JWT Refresh Tokens** (`jti` family tracking + reuse detection), **TOTP RFC 6238 MFA**, **OTP**, and **SAML/OIDC SSO** readiness.
   - Authorization evaluates **Multiple Roles per User** + **Role Inheritance** + **Explicit Denies** (explicit `deny` always overrides `allow`) + **ABAC Scope Predicates** (`all`, `organization`, `legal_entity`, `location`, `department`, `direct_reports`, `self`).
   - **Hidden Module Architecture**: `GET /api/v1/auth/context` computes the authorized navigation tree, widget manifest, and capability flags; backend route dependencies enforce the exact same permission checks on every endpoint.
3. **Immutable Auditability & Financial Integrity**:
   - Original attendance punches, payroll runs, salary revisions, permission modifications, login attempts, and data exports are never silently overwritten; corrections produce auditable adjustment records and immutable entries in `audit_logs`.
   - Critical state transitions (payroll locking, leave balance deductions, attendance regularization, token rotation) run inside ACID database transactions.
4. **Modular Monolith Backend + Modern App Router Frontend**:
   - **Frontend**: Next.js (App Router), React, TypeScript, Tailwind CSS, shadcn/ui primitives, Lucide Icons, TanStack Table, Recharts, React Hook Form, Zod.
   - **Backend**: Python FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic migrations, PostgreSQL (primary production store with portable dialect adapters for local zero-infra dev/testing), Redis (caching, rate-limiting, pub/sub, token blacklist), Celery (async payroll runs, report exports, notifications, accrual jobs), WebSockets (real-time dashboard, notifications, punch streams).

---

## 2. High-Level System Topology

```
                   +-------------------------------------------+
                   |         Client Browser / Mobile Web       |
                   |  Next.js App Router (TS + Tailwind + UI)  |
                   +---------------------+---------------------+
                                         | HTTPS / WSS
                                         v
                   +-------------------------------------------+
                   |       API Gateway / Reverse Proxy         |
                   |   Rate Limit | TLS | Security Headers     |
                   +---------------------+---------------------+
                                         |
            +----------------------------+----------------------------+
            |                                                         |
            v                                                         v
+-----------------------------+                         +-----------------------------+
|   FastAPI Application       |                         |   WebSocket Hub             |
|   /api/v1 REST Endpoints    | <---- Redis Pub/Sub --> |   /ws/notifications         |
|   Auth | RBAC/ABAC | Audits |                         |   /ws/dashboard             |
+--------------+--------------+                         +-----------------------------+
               |
   +-----------+-----------+-------------------+
   |                       |                   |
   v                       v                   v
+----------------+  +--------------+  +-----------------------+
| PostgreSQL 16  |  | Redis 7      |  | Celery Workers & Beat |
| Primary RDBMS  |  | Cache / Lock |  | Payroll | Reports     |
| Tenant-Scoped  |  | Rate Limiter |  | Accruals | Emails/SMS |
+----------------+  +--------------+  +-----------------------+
```

---

## 3. Repository Directory Structure

```text
nexus-hrms/
├── .env.example
├── .gitignore
├── README.md
├── docker-compose.yml
├── .github/
│   └── workflows/
│       └── ci.yml
├── docs/
│   ├── ARCHITECTURE.md
│   ├── DATABASE_SCHEMA.md
│   ├── API_DESIGN.md
│   └── ROADMAP.md
├── infra/
│   ├── backend.Dockerfile
│   ├── frontend.Dockerfile
│   └── nginx/
│       └── default.conf
├── backend/
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       └── 0001_phase1_core_iam_org.py
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   │   ├── deps.py
│   │   │   └── v1/
│   │   │       ├── router.py
│   │   │       └── endpoints/
│   │   │           ├── health.py
│   │   │           ├── auth.py
│   │   │           ├── sessions.py
│   │   │           ├── organizations.py
│   │   │           ├── rbac.py
│   │   │           ├── users.py
│   │   │           └── audit_logs.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── security.py
│   │   │   ├── totp.py
│   │   │   ├── logging.py
│   │   │   ├── middleware.py
│   │   │   ├── rate_limit.py
│   │   │   ├── cache.py
│   │   │   └── exceptions.py
│   │   ├── db/
│   │   │   ├── base.py
│   │   │   ├── session.py
│   │   │   ├── types.py
│   │   │   └── seed.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── mixins.py
│   │   │   ├── organization.py
│   │   │   ├── auth.py
│   │   │   ├── rbac.py
│   │   │   └── audit.py
│   │   ├── schemas/
│   │   │   ├── common.py
│   │   │   ├── auth.py
│   │   │   ├── organization.py
│   │   │   ├── rbac.py
│   │   │   ├── user.py
│   │   │   └── audit.py
│   │   ├── repositories/
│   │   │   ├── base.py
│   │   │   ├── organization.py
│   │   │   ├── user.py
│   │   │   ├── rbac.py
│   │   │   └── audit.py
│   │   ├── services/
│   │   │   ├── auth_service.py
│   │   │   ├── session_service.py
│   │   │   ├── organization_service.py
│   │   │   ├── rbac_service.py
│   │   │   ├── user_service.py
│   │   │   └── audit_service.py
│   │   ├── permissions/
│   │   │   ├── catalog.py
│   │   │   ├── engine.py
│   │   │   └── dependencies.py
│   │   ├── workflows/        # Phase 4+ configurable approval engine
│   │   ├── workers/          # Celery app & async tasks
│   │   └── integrations/     # Email, SMS, SSO SAML/OIDC adapters
│   └── tests/
│       ├── conftest.py
│       ├── test_auth.py
│       ├── test_sessions_security.py
│       ├── test_rbac_abac.py
│       ├── test_organization_isolation.py
│       └── test_audit_logs.py
└── frontend/
    ├── package.json
    ├── tsconfig.json
    ├── next.config.mjs
    ├── tailwind.config.ts
    ├── postcss.config.mjs
    └── src/
        ├── app/
        │   ├── layout.tsx
        │   ├── page.tsx
        │   ├── login/page.tsx
        │   ├── reset-password/page.tsx
        │   └── (authenticated)/
        │       ├── layout.tsx
        │       ├── overview/page.tsx
        │       ├── my-workspace/page.tsx
        │       ├── organization/page.tsx
        │       └── settings/page.tsx
        ├── components/
        │   ├── ui/           # shadcn/ui primitives (Button, Card, Table, Dialog, Tabs, Badge...)
        │   ├── layout/       # EnterpriseShell, Sidebar, TopNav, ThemeToggle, RouteGuard
        │   └── shared/       # DataTable (TanStack), ConfirmDialog, EmptyState, Skeletons
        ├── modules/
        │   ├── auth/         # LoginForm, OTPFlow, MFAChallenge, SSOButtons, DemoQuickFill
        │   ├── dashboard/    # ExecutiveSummaryWidgets, RealTimeSecurityFeed
        │   ├── workspace/    # ActiveSessionsTable, SecuritySettings, TOTPSetupModal, LoginHistory
        │   ├── organization/ # OrgsPanel, LegalEntitiesPanel, LocationsPanel, DepartmentsPanel
        │   └── rbac/         # RolesMatrix, UsersAccessPanel, SecurityPolicyPanel, AuditLogsViewer
        ├── contexts/
        │   ├── auth-context.tsx
        │   └── theme-context.tsx
        ├── hooks/
        │   ├── use-permission.ts
        │   └── use-debounced-value.ts
        ├── services/
        │   ├── api-client.ts
        │   ├── auth.service.ts
        │   ├── organization.service.ts
        │   └── rbac.service.ts
        ├── lib/
        │   ├── utils.ts
        │   └── navigation.ts
        └── types/
            ├── api.ts
            ├── auth.ts
            ├── organization.ts
            └── rbac.ts
```

---

## 4. Security & Authorization Architecture

### 4.1 Context-Aware Authentication Flow
1. User authenticates via **Email + Password**, **Employee ID + Password**, **Phone + OTP**, or **OIDC/SAML SSO**.
2. Backend checks account status (`active`, `locked_until`, `password_expires_at`, `failed_login_attempts`).
3. If MFA is enabled for the user or enforced by organization security policy, login returns `status: "mfa_required"` with a short-lived signed `mfa_challenge_token` (5 minutes). No access/refresh tokens are issued until TOTP or backup recovery code succeeds.
4. On full verification:
   - Risk engine checks device fingerprint, IP address change, user-agent anomaly, and records `login_events`.
   - Creates a `user_sessions` record with refresh token family ID and JTI hash.
   - Issues JWT Access Token (`sub`, `org_id`, `sid`, `jti`, `type=access`) and rotating Refresh Token (`type=refresh`, `family_id`, `jti`).
   - Computes effective authorization context via `/api/v1/auth/context`:
     - Identity & active organization metadata
     - Assigned roles & scopes
     - Resolved effective permissions (`module:action` -> allowed scopes, after inheritance & explicit denies)
     - Authorized left-sidebar modules (`hidden module architecture`)
     - Authorized dashboard widget IDs

### 4.2 RBAC + ABAC Evaluation Precedence
1. **Explicit User/Role Deny (`effect = 'deny'`)** -> Immediately **DENY** (wins over any role grant, including inherited grants).
2. **Direct User Allow / Assigned Roles** (including inherited parent role permissions) -> Collect matching `(permission_code, scope_type, scope_id)`.
3. **ABAC Scope Check**:
   - `all` (Super Admin across organizations)
   - `organization` (matches active `organization_id`)
   - `legal_entity` / `location` / `department` (matches target resource's entity/location/department)
   - `direct_reports` (matches reporting hierarchy in `reporting_relationships`)
   - `self` (matches `resource.user_id == actor.user_id` or `resource.employee_id == actor.employee_id`)
4. **Super Admin Safeguard**: `super_admin` is still subject to explicit denials, audit logging, and organization boundary checks unless operating in platform-level scope.
