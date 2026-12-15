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
See `/api/v1/auth/dev-accounts` or the Development Quick-Fill panel on `/login`.
