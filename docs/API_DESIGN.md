# NEXUS HRMS — API Design Specification (`/api/v1`)

## 1. Conventions & Standards
- **Base Prefix**: `/api/v1`
- **Tenant Context Header**: `X-Organization-ID: <uuid>` (validated against user's organization memberships; defaults to user's primary organization if omitted).
- **Traceability**: Every response echoes `X-Request-ID` and every mutating endpoint writes to `audit_logs`.
- **Pagination & Table Query Contract**:
  - Query params: `page=1`, `page_size=20`, `sort_by=created_at`, `sort_dir=desc`, `search=...`, plus module filters.
  - Response envelope: `{ "items": [...], "total": 142, "page": 1, "page_size": 20, "total_pages": 8 }`.
- **Error Envelope**:
  ```json
  {
    "error": {
      "code": "PERMISSION_DENIED",
      "message": "Missing required permission: organization.locations:create",
      "request_id": "req_...",
      "details": {}
    }
  }
  ```

---

## 2. Phase 1 Endpoints (Implemented in Phase 1)

### Health & Metadata
- `GET /api/v1/health` — Liveness & DB readiness check

### Authentication & Context
- `POST /api/v1/auth/account-requests` — Publicly submit an account request for HR review; no account or password is created at this stage.
- `POST /api/v1/auth/login` — Email or Employee ID + Password (handles account lockout, password expiry, risk scoring, MFA challenge issuance, session creation)
- `POST /api/v1/auth/otp/request` — Request SMS/Email OTP for phone login or recovery
- `POST /api/v1/auth/otp/verify` — Verify OTP and issue tokens (or MFA challenge if enabled)
- `POST /api/v1/auth/mfa/verify` — Complete TOTP or backup code challenge using `mfa_challenge_token`
- `POST /api/v1/auth/refresh` — Rotate refresh token (`jti` validation & reuse family revocation)
- `POST /api/v1/auth/logout` — Revoke current session & refresh token family
- `GET  /api/v1/auth/context` — Context-aware identity: profile, active org, roles, scoped permissions, allowed sidebar modules, authorized dashboard widgets
- `POST /api/v1/auth/password/change` — Authenticated password change (enforces password history)
- `POST /api/v1/auth/password/reset-request` — Public forgot-password token request
- `POST /api/v1/auth/password/reset-confirm` — Complete password reset via token
- `GET  /api/v1/auth/sso/providers` — List configured OIDC/SAML providers for an org code
- `POST /api/v1/auth/sso/{provider}/callback` — Scaffolded OIDC/SAML assertion verification callback

### Two-Factor Auth (MFA) & Active Session Management
- `POST /api/v1/auth/mfa/setup` — Generate TOTP secret + `otpauth://` provisioning URI
- `POST /api/v1/auth/mfa/enable` — Verify TOTP code, enable MFA, return one-time backup codes
- `POST /api/v1/auth/mfa/disable` — Verify password + TOTP to disable MFA
- `GET  /api/v1/sessions` — List current user's active & recent sessions (device, browser, IP, suspicious flag)
- `DELETE /api/v1/sessions/{session_id}` — Revoke specific session
- `POST /api/v1/sessions/revoke-others` — Force logout all other active sessions
- `GET  /api/v1/sessions/login-history` — Current user's login event history

### Organization & Multi-Location Management
- `GET/POST /api/v1/organizations` — List authorized orgs / Create org (Super Admin)
- `GET/PATCH /api/v1/organizations/{org_id}` — View / Update org profile & security policies
- `GET/POST /api/v1/organizations/{org_id}/legal-entities` — Manage legal entities / subsidiaries
- `PATCH/DELETE /api/v1/organizations/{org_id}/legal-entities/{entity_id}`
- `GET/POST /api/v1/organizations/{org_id}/locations` — Manage branches/offices (with lat/lng/geofence radius & timezone)
- `PATCH/DELETE /api/v1/organizations/{org_id}/locations/{location_id}`
- `GET/POST /api/v1/organizations/{org_id}/business-units` — Manage business units
- `PATCH/DELETE /api/v1/organizations/{org_id}/business-units/{bu_id}`
- `GET/POST /api/v1/organizations/{org_id}/departments` — Manage hierarchical departments
- `PATCH/DELETE /api/v1/organizations/{org_id}/departments/{dept_id}`
- `GET /api/v1/organizations/{org_id}/summary` — Real-time Phase 1 DB counts for authorized dashboard widgets

### RBAC, Users & Security Administration
- `GET /api/v1/rbac/permissions` — Full permission catalog grouped by module
- `GET/POST /api/v1/rbac/roles` — List roles (system + org custom) / Create custom role or clone from template
- `GET/PATCH/DELETE /api/v1/rbac/roles/{role_id}` — Manage role definition & permission allow/deny rules
- `GET/POST /api/v1/users` — List users in active org / Provision user
- `GET /api/v1/users/account-requests` — List access requests for the active organization; requires `settings.users:view`
- `POST /api/v1/users/account-requests/{request_id}/provision` — Create an employee-role account with a forced password change; requires `settings.users:create`
- `POST /api/v1/users/account-requests/{request_id}/reject` — Reject a pending access request; requires `settings.users:create`
- `GET/PATCH /api/v1/users/{user_id}` — Update user details, org memberships, status
- `POST /api/v1/users/{user_id}/roles` — Assign/replace scoped roles (`scope_type`, `scope_id`, validity window)
- `POST /api/v1/users/{user_id}/unlock` — Admin account recovery: unlock locked account
- `POST /api/v1/users/{user_id}/force-logout` — Admin force logout all active sessions for user
- `POST /api/v1/users/{user_id}/admin-reset-password` — Admin-triggered recovery reset token / temp password enforcement
- `GET /api/v1/audit-logs` — Filterable immutable audit trail (permission-gated)
- `GET /api/v1/audit-logs/login-events` — Organization-wide security login events (permission-gated)

---

## 3. Target APIs for Phases 2–8

- **Phase 2 (Employees & Dashboard)**: `/api/v1/employees` (27-section profile tabs, Excel import/export, lifecycle operations: transfer, promote, change manager/dept/designation, offboard), `/api/v1/dashboard/executive`, `/api/v1/dashboard/export` (CSV/XLSX/PDF), `/ws/dashboard`.
- **Phase 3 (Geofencing, Attendance & Shifts)**: Implemented endpoints: `GET /api/v1/attendance/me/today`, `POST /api/v1/attendance/me/check-in`, `POST /api/v1/attendance/me/check-out`, `GET /api/v1/attendance/calendar?year=&month=`, `GET /api/v1/attendance/requests`, `POST /api/v1/attendance/requests/leave`, `POST /api/v1/attendance/requests/regularization`, and `POST /api/v1/attendance/requests/reimbursement`. Managers decide requests through `POST /api/v1/attendance/requests/{request_id}/decision`. Attendance and request results are limited to the employee, their direct reports, or HR/Super Admin according to access; manager decisions are limited to direct reports. Only actual punches and approved leave are calendared. Absent, late, and holiday entries are not inferred without schedules and holiday configuration. Geofence punches retain distance/accuracy rather than raw coordinates; manager-approved punch corrections are explicitly marked as regularized/manual. Shifts, breaks, and configurable absence policies remain planned.
- **Task management & performance MVP**: `GET /api/v1/tasks`, `GET /api/v1/tasks/assignees`, `POST /api/v1/tasks`, and `PATCH /api/v1/tasks/{task_id}` provide scoped task tracking; `GET /api/v1/performance` returns task-completion metrics and manager-entered KPIs, and `POST /api/v1/performance/kpis` records a rated KPI. Employees see their own records, reporting managers can see/manage direct reports, and HR/Super Admin can view organization-wide data. Other roles do not receive workforce-wide access through broad permissions.
- **Phase 4 (Overtime, Leave & Approvals)**: `/api/v1/workflows`, `/api/v1/approvals/inbox`, `/api/v1/overtime/policies`, `/api/v1/overtime/requests`, `/api/v1/leave/types`, `/api/v1/leave/balances`, `/api/v1/leave/requests`.
- **Phase 5 (Payroll & Statutory)**: `/api/v1/payroll/structures`, `/api/v1/payroll/compensation`, `/api/v1/payroll/periods`, `/api/v1/payroll/runs`, `/api/v1/payroll/payslips/{id}/pdf`, `/api/v1/payroll/statutory-configs`.
- **Phase 6 (ATS, Onboarding, Offboarding & Performance)**: `/api/v1/recruitment/requisitions`, `/api/v1/recruitment/candidates`, `/api/v1/recruitment/interviews`, `/api/v1/onboarding/checklists`, `/api/v1/offboarding/resignations`, `/api/v1/performance/reviews`.
- **Phase 7 (Expenses, Assets, Documents & Comms)**: `/api/v1/expenses`, `/api/v1/assets`, `/api/v1/documents`, `/api/v1/announcements`, `/api/v1/notifications`, `/ws/notifications`.
- **Phase 8 (Analytics, Reports & Compliance)**: `/api/v1/reports/builder`, `/api/v1/reports/templates`, `/api/v1/reports/schedules`, `/api/v1/compliance/gdpr-export`.
