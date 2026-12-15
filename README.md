# NEXUS HRMS
**Enterprise Human Resource Management & Workforce Intelligence Platform**

NEXUS HRMS is an enterprise-grade, multi-company, multi-location HRMS engineered for multinational corporations using **Next.js (App Router, TypeScript, Tailwind CSS)** and **Python FastAPI (SQLAlchemy 2.0, PostgreSQL, Redis, Celery, WebSockets)**.

> **Current Milestone**: **Phase 1 Complete** — Project Architecture, Database & Migrations, Enterprise Authentication (Email/Employee ID/Phone OTP/TOTP 2FA/SSO scaffold), Session & Device Security, Multi-Company/Multi-Location Organization Management, Granular RBAC+ABAC Engine with Hidden Module Architecture, and Immutable Audit Logging.

---

## Documentation
- [Architecture & Directory Structure](docs/ARCHITECTURE.md)
- [Normalized PostgreSQL Schema](docs/DATABASE_SCHEMA.md)
- [API Design (`/api/v1`)](docs/API_DESIGN.md)
- [9-Phase Execution Roadmap](docs/ROADMAP.md)

---

## Quick Start (Docker — Full Production Stack)

1. Copy environment variables:
   ```bash
   cp .env.example .env
   ```
   For local demo accounts, set `ENABLE_DEMO_MODE=true` before starting. Keep it `false` in production.
2. Launch PostgreSQL, Redis, FastAPI Backend, Celery Worker, and Next.js Frontend:
   ```bash
   docker compose up --build
   ```
3. Run Alembic migrations and development seed (automatically executed in entrypoint or manually):
   ```bash
   docker compose exec backend alembic upgrade head
   docker compose exec backend python -m app.db.seed
   ```
4. Open:
   - Frontend: `http://localhost:3000`
   - Backend OpenAPI Docs: `http://localhost:8000/docs`

---

## Local Development (Without Docker)

### Backend (FastAPI + Alembic)
```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate   # or use system python3
pip install -r requirements.txt
export ENV=development
export ENABLE_DEMO_MODE=true
export DATABASE_URL="sqlite+pysqlite:///./nexus_hrms_dev.db"  # or postgresql+psycopg://nexus:nexus@localhost:5432/nexus_hrms
alembic upgrade head
python -m app.db.seed
uvicorn app.main:app --reload --port 8000
```

### Run Backend Automated Tests
```bash
cd backend
pytest -v
```

### Frontend (Next.js App Router)
```bash
cd frontend
npm install
cp .env.example .env.local   # NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
npm run dev
```

---

## Development Seed Personas (`ENABLE_DEMO_MODE=true` only)
When `ENV=development` and `ENABLE_DEMO_MODE=true`, the seed command initializes two sample multinational organizations (`Nexus Global Corp` and `Nexus APAC Holdings`) and test accounts across key enterprise roles (Super Admin, Organization Admin, HR Manager, Payroll Administrator, Reporting Manager, and Employee).
Demo personas are intended only for local development and automated tests. They are not listed on the login page or through a public API.

## Employee Account Access
The login page accepts account access requests, which are stored in the organization's database for HR review. Users with both `settings.users:view` and `settings.users:create` can review requests under **Settings → Access Requests** and provision an employee account with a temporary password. The new user must change that password at first sign-in.

HR must share the temporary password with the employee through a secure channel. No email provider is configured, so the app does not email the request or password. In production (`ENV=production`), startup deactivates existing `@nexus-demo.local` accounts without deleting their records.

For a fresh production organization, set `BOOTSTRAP_HR_ORGANIZATION_CODE`, `BOOTSTRAP_HR_EMAIL`, and `BOOTSTRAP_HR_PASSWORD` as temporary service environment variables. If no active organization has that code yet, also set `BOOTSTRAP_HR_ORGANIZATION_NAME`; `BOOTSTRAP_HR_ORGANIZATION_LEGAL_NAME` is optional and defaults to the organization name. The bootstrap creates that initial organization and first HR manager together. Run `python -m app.db.bootstrap_hr` from the backend shell, or on platforms without shell access set `BOOTSTRAP_HR_ON_START=true` and deploy once; `start.sh` runs the bootstrap after migrations and seeding. Remove the bootstrap credentials and disable `BOOTSTRAP_HR_ON_START` immediately after successful creation because the command refuses to run when an active HR manager already exists. The initial account is restricted to the HR manager role and must change its password at first sign-in.
