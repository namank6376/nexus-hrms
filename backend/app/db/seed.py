import json
from datetime import date, timedelta
from typing import Dict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.core.security import encrypt_secret, hash_password, utc_now
from app.db.session import SessionLocal
from app.models.auth import PasswordHistory, User, UserOrganizationMembership
from app.models.employee import (
    Designation,
    Employee,
    EmployeeProfile,
    EmploymentRecord,
    ReportingRelationship,
)
from app.models.organization import (
    BusinessUnit,
    Department,
    LegalEntity,
    Location,
    Organization,
    default_security_policy,
    default_sso_config,
)
from app.models.rbac import Permission, Role, RolePermission, UserRole
from app.permissions.catalog import DEFAULT_ROLES, PERMISSION_DEFINITIONS


DEMO_PASSWORD = "Nexus@2026!Enterprise"
SYNCED_ROLE_PERMISSION_CODES = {
    "tasks.items:view",
    "tasks.items:create",
    "tasks.items:edit",
}


def ensure_rbac_catalog(db: Session) -> Dict[str, Role]:
    """Idempotently seed all enterprise permissions and the 15 default RBAC roles."""
    existing_perms = {p.code: p for p in db.scalars(select(Permission)).all()}
    for pdef in PERMISSION_DEFINITIONS:
        if pdef.code not in existing_perms:
            perm = Permission(
                code=pdef.code,
                module=pdef.module,
                resource=pdef.resource,
                action=pdef.action,
                description=pdef.description,
                is_sensitive=pdef.is_sensitive,
            )
            db.add(perm)
            db.flush()
            existing_perms[perm.code] = perm

    roles_by_code: Dict[str, Role] = {
        r.code: r
        for r in db.scalars(
            select(Role).where(Role.organization_id.is_(None), Role.is_deleted.is_(False))
        ).all()
    }

    # Pass 1: create roles without parent links first
    for rdef in DEFAULT_ROLES:
        if rdef.code not in roles_by_code:
            role = Role(
                organization_id=None,
                code=rdef.code,
                name=rdef.name,
                description=rdef.description,
                is_system=True,
                is_template=True,
                priority=rdef.priority,
            )
            db.add(role)
            db.flush()
            roles_by_code[role.code] = role

    # Pass 2: link parent inheritance and seed role_permissions
    for rdef in DEFAULT_ROLES:
        role = roles_by_code[rdef.code]
        if rdef.parent_code and rdef.parent_code in roles_by_code:
            role.parent_role_id = roles_by_code[rdef.parent_code].id

        existing_rp = db.scalars(select(RolePermission).where(RolePermission.role_id == role.id)).all()
        existing_grants = {
            (rp.permission_id, rp.scope_type, rp.effect) for rp in existing_rp
        }
        for perm_code, scope_type, effect in rdef.grants:
            is_new_feature_grant = perm_code in SYNCED_ROLE_PERMISSION_CODES or (
                rdef.code == "hr_executive"
                and perm_code == "performance.reviews:view"
            )
            if existing_rp and not is_new_feature_grant:
                continue
            perm = existing_perms.get(perm_code)
            grant = (perm.id, scope_type, effect) if perm else None
            if grant is not None and grant not in existing_grants:
                db.add(
                    RolePermission(
                        role_id=role.id,
                        permission_id=perm.id,
                        scope_type=scope_type,
                        effect=effect,
                    )
                )
                existing_grants.add(grant)
    db.flush()
    return roles_by_code


def seed_development_data(db: Session) -> None:
    """Seed RBAC catalog plus clearly labeled development demo organizations & users."""
    roles_by_code = ensure_rbac_catalog(db)

    if not settings.is_demo_enabled:
        if not settings.is_development:
            demo_users = db.scalars(
                select(User).where(
                    User.email.like("%@nexus-demo.local"),
                    User.status != "inactive",
                    User.is_deleted.is_(False),
                )
            ).all()
            for user in demo_users:
                user.status = "inactive"
                user.employment_status_summary = "inactive"
            if demo_users:
                logger.info("Deactivated %s seeded demo account(s) for production mode.", len(demo_users))
        db.commit()
        logger.info("Production/non-demo mode: RBAC catalog ensured without demo accounts.")
        return

    # Idempotent check for demo tenant
    org_global = db.scalar(select(Organization).where(Organization.code == "NEXUS_GLOBAL"))
    if org_global is not None:
        seed_phase2_employees(db)
        db.commit()
        return

    org_global = Organization(
        code="NEXUS_GLOBAL",
        name="Nexus Global Technologies",
        legal_name="Nexus Global Technologies Inc.",
        industry="Enterprise Software & Cloud",
        country_code="US",
        default_currency="USD",
        default_timezone="America/New_York",
        default_language="en",
        security_policy=default_security_policy(),
        sso_config=default_sso_config(),
    )
    org_apac = Organization(
        code="NEXUS_APAC",
        name="Nexus APAC Holdings",
        legal_name="Nexus APAC Holdings Pte. Ltd.",
        industry="Technology Services",
        country_code="IN",
        default_currency="INR",
        default_timezone="Asia/Kolkata",
        default_language="en",
        security_policy=default_security_policy(),
        sso_config=default_sso_config(),
    )
    db.add_all([org_global, org_apac])
    db.flush()

    # Legal Entities
    le_us = LegalEntity(
        organization_id=org_global.id,
        code="NGT-US",
        name="Nexus Global USA Inc.",
        registration_number="US-DE-8829104",
        tax_id="94-3829102",
        country_code="US",
        currency_code="USD",
        fiscal_year_start_month=1,
    )
    le_in = LegalEntity(
        organization_id=org_global.id,
        code="NGT-IN",
        name="Nexus Global India Pvt. Ltd.",
        registration_number="U72900KA2020PTC102931",
        tax_id="29AABCN1234F1Z5",
        country_code="IN",
        currency_code="INR",
        fiscal_year_start_month=4,
    )
    le_sg = LegalEntity(
        organization_id=org_apac.id,
        code="NAP-SG",
        name="Nexus APAC Singapore Pte. Ltd.",
        registration_number="202109482K",
        tax_id="M90381224G",
        country_code="SG",
        currency_code="SGD",
        fiscal_year_start_month=1,
    )
    db.add_all([le_us, le_in, le_sg])
    db.flush()

    # Business Units
    bu_eng = BusinessUnit(
        organization_id=org_global.id,
        legal_entity_id=le_us.id,
        code="BU-PLATFORM",
        name="Cloud & Platform Engineering",
        cost_center_code="CC-1000",
    )
    bu_ops = BusinessUnit(
        organization_id=org_global.id,
        legal_entity_id=le_in.id,
        code="BU-GOC",
        name="Global Operations Center",
        cost_center_code="CC-2000",
    )
    db.add_all([bu_eng, bu_ops])
    db.flush()

    # Locations
    loc_nyc = Location(
        organization_id=org_global.id,
        legal_entity_id=le_us.id,
        code="LOC-NYC-HQ",
        name="New York Global HQ",
        location_type="hq",
        country_code="US",
        state_province="NY",
        city="New York",
        timezone="America/New_York",
        latitude=40.7580,
        longitude=-73.9855,
        geofence_radius_meters=250,
    )
    loc_blr = Location(
        organization_id=org_global.id,
        legal_entity_id=le_in.id,
        code="LOC-BLR-HUB",
        name="Bengaluru Tech Campus",
        location_type="branch",
        country_code="IN",
        state_province="Karnataka",
        city="Bengaluru",
        timezone="Asia/Kolkata",
        latitude=12.9716,
        longitude=77.5946,
        geofence_radius_meters=300,
    )
    loc_sg = Location(
        organization_id=org_apac.id,
        legal_entity_id=le_sg.id,
        code="LOC-SIN-HQ",
        name="Singapore Marina Office",
        location_type="hq",
        country_code="SG",
        city="Singapore",
        timezone="Asia/Singapore",
        latitude=1.2804,
        longitude=103.8505,
        geofence_radius_meters=200,
    )
    db.add_all([loc_nyc, loc_blr, loc_sg])
    db.flush()

    # Departments
    dept_hr = Department(
        organization_id=org_global.id,
        legal_entity_id=le_us.id,
        business_unit_id=bu_eng.id,
        location_id=loc_nyc.id,
        code="DEPT-HR",
        name="People & Culture",
        cost_center="CC-HR-01",
    )
    dept_eng = Department(
        organization_id=org_global.id,
        legal_entity_id=le_in.id,
        business_unit_id=bu_ops.id,
        location_id=loc_blr.id,
        code="DEPT-ENG",
        name="Enterprise Engineering",
        cost_center="CC-ENG-01",
    )
    dept_fin = Department(
        organization_id=org_global.id,
        legal_entity_id=le_us.id,
        location_id=loc_nyc.id,
        code="DEPT-FIN",
        name="Finance & Payroll",
        cost_center="CC-FIN-01",
    )
    db.add_all([dept_hr, dept_eng, dept_fin])
    db.flush()

    now = utc_now()
    pw_hash = hash_password(DEMO_PASSWORD)

    demo_users = [
        {
            "email": "superadmin@nexus-demo.local",
            "emp_code": "NX-0001",
            "phone": "+12125550101",
            "first": "Elena",
            "last": "Vance",
            "org": org_global,
            "loc": loc_nyc,
            "dept": dept_hr,
            "role": "super_admin",
            "scope": "all",
            "super": True,
            "extra_org": org_apac,
        },
        {
            "email": "orgadmin@nexus-demo.local",
            "emp_code": "NX-0002",
            "phone": "+12125550102",
            "first": "Marcus",
            "last": "Sterling",
            "org": org_global,
            "loc": loc_nyc,
            "dept": dept_hr,
            "role": "organization_admin",
            "scope": "organization",
            "super": False,
        },
        {
            "email": "hrmanager@nexus-demo.local",
            "emp_code": "NX-0101",
            "phone": "+919845000101",
            "first": "Priya",
            "last": "Nair",
            "org": org_global,
            "loc": loc_blr,
            "dept": dept_hr,
            "role": "hr_manager",
            "scope": "organization",
            "super": False,
        },
        {
            "email": "payroll@nexus-demo.local",
            "emp_code": "NX-0201",
            "phone": "+12125550201",
            "first": "David",
            "last": "Chen",
            "org": org_global,
            "loc": loc_nyc,
            "dept": dept_fin,
            "role": "payroll_admin",
            "scope": "organization",
            "super": False,
        },
        {
            "email": "manager@nexus-demo.local",
            "emp_code": "NX-0301",
            "phone": "+919845000301",
            "first": "Arjun",
            "last": "Mehta",
            "org": org_global,
            "loc": loc_blr,
            "dept": dept_eng,
            "role": "reporting_manager",
            "scope": "direct_reports",
            "super": False,
        },
        {
            "email": "employee@nexus-demo.local",
            "emp_code": "NX-0401",
            "phone": "+919845000401",
            "first": "Sophia",
            "last": "Patel",
            "org": org_global,
            "loc": loc_blr,
            "dept": dept_eng,
            "role": "employee",
            "scope": "self",
            "super": False,
        },
    ]

    for item in demo_users:
        user = User(
            primary_organization_id=item["org"].id,
            employee_code=item["emp_code"],
            email=item["email"],
            phone_number=item["phone"],
            first_name=item["first"],
            last_name=item["last"],
            display_name=f"{item['first']} {item['last']}",
            password_hash=pw_hash,
            password_changed_at=now,
            password_expires_at=now + timedelta(days=90),
            must_change_password=False,
            default_location_id=item["loc"].id,
            default_department_id=item["dept"].id,
            is_super_admin=item["super"],
        )
        db.add(user)
        db.flush()
        db.add(PasswordHistory(user_id=user.id, password_hash=pw_hash))
        db.add(
            UserOrganizationMembership(
                user_id=user.id,
                organization_id=item["org"].id,
                is_default=True,
                status="active",
            )
        )
        if item.get("extra_org"):
            db.add(
                UserOrganizationMembership(
                    user_id=user.id,
                    organization_id=item["extra_org"].id,
                    is_default=False,
                    status="active",
                )
            )
        role = roles_by_code[item["role"]]
        db.add(
            UserRole(
                user_id=user.id,
                role_id=role.id,
                organization_id=item["org"].id,
                scope_type=item["scope"],
            )
        )
        if item.get("extra_org"):
            db.add(
                UserRole(
                    user_id=user.id,
                    role_id=role.id,
                    organization_id=item["extra_org"].id,
                    scope_type=item["scope"],
                )
            )

    db.flush()
    seed_phase2_employees(db)
    db.commit()
    logger.info("Development demo organizations, RBAC roles, employees, and test personas seeded.")


def seed_phase2_employees(db: Session) -> None:
    """Idempotently seed Phase 2 designations, 27-section employee profiles, and reporting lines."""
    org_global = db.scalar(select(Organization).where(Organization.code == "NEXUS_GLOBAL"))
    org_apac = db.scalar(select(Organization).where(Organization.code == "NEXUS_APAC"))
    if not org_global:
        return

    existing_emp = db.scalar(select(Employee).where(Employee.organization_id == org_global.id))
    if existing_emp is not None:
        return

    le_us = db.scalar(select(LegalEntity).where(LegalEntity.organization_id == org_global.id, LegalEntity.code == "NGT-US"))
    le_in = db.scalar(select(LegalEntity).where(LegalEntity.organization_id == org_global.id, LegalEntity.code == "NGT-IN"))
    bu_eng = db.scalar(select(BusinessUnit).where(BusinessUnit.organization_id == org_global.id, BusinessUnit.code == "BU-PLATFORM"))
    bu_ops = db.scalar(select(BusinessUnit).where(BusinessUnit.organization_id == org_global.id, BusinessUnit.code == "BU-GOC"))
    loc_nyc = db.scalar(select(Location).where(Location.organization_id == org_global.id, Location.code == "LOC-NYC-HQ"))
    loc_blr = db.scalar(select(Location).where(Location.organization_id == org_global.id, Location.code == "LOC-BLR-HUB"))
    dept_hr = db.scalar(select(Department).where(Department.organization_id == org_global.id, Department.code == "DEPT-HR"))
    dept_eng = db.scalar(select(Department).where(Department.organization_id == org_global.id, Department.code == "DEPT-ENG"))
    dept_fin = db.scalar(select(Department).where(Department.organization_id == org_global.id, Department.code == "DEPT-FIN"))

    des_defs = [
        ("DES-EXEC", "Chief Executive Officer", "L10", "Executive"),
        ("DES-VP-OPS", "VP Organization Operations", "L9", "Leadership"),
        ("DES-HR-MGR", "HR Manager", "L7", "Management"),
        ("DES-PAY-ADM", "Senior Payroll Lead", "L6", "Specialist"),
        ("DES-ENG-MGR", "Engineering Manager", "L7", "Management"),
        ("DES-SWE2", "Senior Software Engineer", "L5", "IC"),
        ("DES-SRE", "Site Reliability Engineer", "L5", "IC"),
        ("DES-DES1", "Product Designer", "L4", "IC"),
    ]
    des_map: Dict[str, Designation] = {}
    for code, name, grade, band in des_defs:
        d = Designation(
            organization_id=org_global.id,
            code=code,
            name=name,
            grade_level=grade,
            band=band,
        )
        db.add(d)
        db.flush()
        des_map[code] = d

    today = date.today()
    bday_soon_1 = (today + timedelta(days=5)).replace(year=1993)
    bday_soon_2 = (today + timedelta(days=12)).replace(year=1996)
    anniv_soon_1 = (today + timedelta(days=7)).replace(year=today.year - 3)
    anniv_soon_2 = (today + timedelta(days=15)).replace(year=today.year - 2)

    users_by_email = {
        u.email: u
        for u in db.scalars(select(User).where(User.email.like("%@nexus-demo.local"))).all()
    }

    seed_specs = [
        {
            "email": "superadmin@nexus-demo.local",
            "code": "NX-0001",
            "first": "Elena",
            "last": "Vance",
            "gender": "Female",
            "dob": date(1984, 5, 14),
            "join": anniv_soon_1,
            "le": le_us,
            "bu": bu_eng,
            "loc": loc_nyc,
            "dept": dept_hr,
            "des": des_map["DES-EXEC"],
            "emp_type": "full_time",
            "status": "active",
            "mode": "onsite",
            "ctc": 280000,
            "currency": "USD",
            "skills": [{"name": "Enterprise Governance", "level": "Expert"}, {"name": "M&A Integration", "level": "Expert"}],
            "mgr_code": None,
        },
        {
            "email": "orgadmin@nexus-demo.local",
            "code": "NX-0002",
            "first": "Marcus",
            "last": "Sterling",
            "gender": "Male",
            "dob": date(1987, 9, 2),
            "join": date(2022, 3, 1),
            "le": le_us,
            "bu": bu_eng,
            "loc": loc_nyc,
            "dept": dept_hr,
            "des": des_map["DES-VP-OPS"],
            "emp_type": "full_time",
            "status": "active",
            "mode": "hybrid",
            "ctc": 210000,
            "currency": "USD",
            "skills": [{"name": "IAM & Compliance", "level": "Expert"}],
            "mgr_code": "NX-0001",
        },
        {
            "email": "hrmanager@nexus-demo.local",
            "code": "NX-0101",
            "first": "Priya",
            "last": "Nair",
            "gender": "Female",
            "dob": bday_soon_1,
            "join": anniv_soon_2,
            "le": le_in,
            "bu": bu_ops,
            "loc": loc_blr,
            "dept": dept_hr,
            "des": des_map["DES-HR-MGR"],
            "emp_type": "full_time",
            "status": "active",
            "mode": "hybrid",
            "ctc": 3200000,
            "currency": "INR",
            "skills": [{"name": "People Operations", "level": "Expert"}, {"name": "Indian Labor Law", "level": "Advanced"}],
            "mgr_code": "NX-0001",
        },
        {
            "email": "payroll@nexus-demo.local",
            "code": "NX-0201",
            "first": "David",
            "last": "Chen",
            "gender": "Male",
            "dob": date(1990, 11, 20),
            "join": date(2023, 1, 15),
            "le": le_us,
            "bu": bu_eng,
            "loc": loc_nyc,
            "dept": dept_fin,
            "des": des_map["DES-PAY-ADM"],
            "emp_type": "full_time",
            "status": "active",
            "mode": "onsite",
            "ctc": 155000,
            "currency": "USD",
            "skills": [{"name": "Global Payroll", "level": "Expert"}, {"name": "SOX Controls", "level": "Advanced"}],
            "mgr_code": "NX-0001",
        },
        {
            "email": "manager@nexus-demo.local",
            "code": "NX-0301",
            "first": "Arjun",
            "last": "Mehta",
            "gender": "Male",
            "dob": date(1989, 7, 8),
            "join": date(2021, 8, 10),
            "le": le_in,
            "bu": bu_ops,
            "loc": loc_blr,
            "dept": dept_eng,
            "des": des_map["DES-ENG-MGR"],
            "emp_type": "full_time",
            "status": "active",
            "mode": "hybrid",
            "ctc": 4500000,
            "currency": "INR",
            "skills": [{"name": "Distributed Systems", "level": "Expert"}, {"name": "Engineering Leadership", "level": "Advanced"}],
            "mgr_code": "NX-0001",
        },
        {
            "email": "employee@nexus-demo.local",
            "code": "NX-0401",
            "first": "Sophia",
            "last": "Patel",
            "gender": "Female",
            "dob": bday_soon_2,
            "join": date(2024, 2, 5),
            "le": le_in,
            "bu": bu_ops,
            "loc": loc_blr,
            "dept": dept_eng,
            "des": des_map["DES-SWE2"],
            "emp_type": "full_time",
            "status": "active",
            "mode": "onsite",
            "ctc": 2400000,
            "currency": "INR",
            "skills": [{"name": "Python / FastAPI", "level": "Expert"}, {"name": "TypeScript / React", "level": "Advanced"}],
            "mgr_code": "NX-0301",
        },
        {
            "email": "liam.oconnor@nexus-demo.local",
            "code": "NX-0402",
            "first": "Liam",
            "last": "O'Connor",
            "gender": "Male",
            "dob": date(1994, 4, 19),
            "join": today - timedelta(days=10),
            "le": le_us,
            "bu": bu_eng,
            "loc": loc_nyc,
            "dept": dept_eng,
            "des": des_map["DES-SRE"],
            "emp_type": "full_time",
            "status": "active",
            "mode": "remote",
            "ctc": 162000,
            "currency": "USD",
            "skills": [{"name": "Kubernetes", "level": "Expert"}, {"name": "PostgreSQL", "level": "Advanced"}],
            "mgr_code": "NX-0301",
        },
        {
            "email": "meera.kapoor@nexus-demo.local",
            "code": "NX-0403",
            "first": "Meera",
            "last": "Kapoor",
            "gender": "Female",
            "dob": date(1997, 10, 3),
            "join": today - timedelta(days=18),
            "le": le_in,
            "bu": bu_ops,
            "loc": loc_blr,
            "dept": dept_hr,
            "des": des_map["DES-DES1"],
            "emp_type": "contract",
            "status": "probation",
            "mode": "hybrid",
            "ctc": 1800000,
            "currency": "INR",
            "skills": [{"name": "Design Systems", "level": "Advanced"}],
            "mgr_code": "NX-0101",
        },
    ]

    created_emps: Dict[str, Employee] = {}
    for spec in seed_specs:
        user = users_by_email.get(spec["email"])
        emp = Employee(
            organization_id=org_global.id,
            user_id=user.id if user else None,
            employee_id_number=spec["code"],
            legal_entity_id=spec["le"].id if spec["le"] else None,
            business_unit_id=spec["bu"].id if spec["bu"] else None,
            location_id=spec["loc"].id if spec["loc"] else None,
            department_id=spec["dept"].id if spec["dept"] else None,
            designation_id=spec["des"].id,
            employment_type=spec["emp_type"],
            employment_status=spec["status"],
            work_mode=spec["mode"],
            joining_date=spec["join"],
            probation_period_days=90,
            probation_end_date=spec["join"] + timedelta(days=90),
            confirmation_date=(spec["join"] + timedelta(days=90)) if spec["status"] == "active" else None,
            is_verified=spec["status"] == "active",
            verified_at=utc_now() if spec["status"] == "active" else None,
        )
        db.add(emp)
        db.flush()
        created_emps[spec["code"]] = emp

        sal_json = {
            "currency": spec["currency"],
            "annual_ctc": spec["ctc"],
            "basic_percent": 50,
            "hra_percent": 20,
            "special_allowance_percent": 30,
        }
        bank_json = {
            "bank_name": "Global Enterprise Bank",
            "account_last4": spec["code"][-4:],
            "ifsc_or_routing": "GEBK0001024",
        }
        tax_json = {
            "tax_regime": "Standard Corporate Withholding",
            "tax_id_masked": f"XXX-XX-{spec['code'][-4:]}",
        }
        stat_json = {
            "pf_or_401k_enrolled": True,
            "jurisdiction": spec["le"].country_code if spec["le"] else "US",
        }

        profile = EmployeeProfile(
            organization_id=org_global.id,
            employee_id=emp.id,
            first_name=spec["first"],
            last_name=spec["last"],
            gender=spec["gender"],
            date_of_birth=spec["dob"],
            marital_status="Single",
            nationality="Indian" if (spec["le"] and spec["le"].country_code == "IN") else "American",
            work_email=spec["email"],
            phone_primary=user.phone_number if user else "+12125550999",
            current_address={"city": spec["loc"].city if spec["loc"] else "New York", "country": spec["le"].country_code if spec["le"] else "US"},
            emergency_contacts=[{"name": "Primary Emergency Contact", "relationship": "Family", "phone": "+12125550000", "is_primary": True}],
            job_title=spec["des"].name,
            job_grade=spec["des"].grade_level,
            cost_center=spec["dept"].cost_center if spec["dept"] else None,
            salary_structure_encrypted=encrypt_secret(json.dumps(sal_json)),
            bank_details_encrypted=encrypt_secret(json.dumps(bank_json)),
            tax_info_encrypted=encrypt_secret(json.dumps(tax_json)),
            statutory_info_encrypted=encrypt_secret(json.dumps(stat_json)),
            education_details=[{"degree": "B.S. / B.Tech", "institution": "Premier University", "year": 2016}],
            experience_history=[{"company": "Prior Enterprise Corp", "role": spec["des"].name, "years": 3}],
            skills_certifications=spec["skills"],
            performance_history=[{"cycle": "FY2025", "rating": "Exceeds Expectations"}],
            assets_assigned=[{"asset_tag": f"AST-{spec['code']}", "type": "Laptop", "model": "MacBook Pro 16"}],
        )
        db.add(profile)
        db.add(
            EmploymentRecord(
                organization_id=org_global.id,
                employee_id=emp.id,
                event_type="hire",
                effective_date=spec["join"],
                previous_values={},
                new_values={"employee_id_number": spec["code"], "designation": spec["des"].name},
                reason="Initial enterprise record",
            )
        )

    # Link primary reporting hierarchy
    for spec in seed_specs:
        mgr_code = spec.get("mgr_code")
        if mgr_code and mgr_code in created_emps:
            db.add(
                ReportingRelationship(
                    organization_id=org_global.id,
                    employee_id=created_emps[spec["code"]].id,
                    manager_employee_id=created_emps[mgr_code].id,
                    relationship_type="primary",
                    effective_from=spec["join"],
                    is_active=True,
                )
            )

    # Seed one employee in APAC org for cross-tenant verification
    if org_apac:
        loc_sg = db.scalar(select(Location).where(Location.organization_id == org_apac.id, Location.code == "LOC-SIN-HQ"))
        le_sg = db.scalar(select(LegalEntity).where(LegalEntity.organization_id == org_apac.id, LegalEntity.code == "NAP-SG"))
        des_sg = Designation(organization_id=org_apac.id, code="DES-APAC-LEAD", name="APAC Regional Lead", grade_level="L8")
        db.add(des_sg)
        db.flush()
        emp_sg = Employee(
            organization_id=org_apac.id,
            employee_id_number="NAP-0001",
            legal_entity_id=le_sg.id if le_sg else None,
            location_id=loc_sg.id if loc_sg else None,
            designation_id=des_sg.id,
            employment_type="full_time",
            employment_status="active",
            work_mode="onsite",
            joining_date=date(2022, 6, 1),
            is_verified=True,
        )
        db.add(emp_sg)
        db.flush()
        db.add(
            EmployeeProfile(
                organization_id=org_apac.id,
                employee_id=emp_sg.id,
                first_name="Wei",
                last_name="Lin",
                gender="Male",
                work_email="wei.lin@nexus-apac.local",
                job_title="APAC Regional Lead",
            )
        )


if __name__ == "__main__":
    db = SessionLocal()
    try:
        seed_development_data(db)
    finally:
        db.close()
