import io
from datetime import date

from openpyxl import Workbook

from tests.conftest import auth_headers, login_as


def test_auto_employee_id_and_27_section_profile_lifecycle(client):
    hr = login_as(client, "hrmanager@nexus-demo.local")
    hr_hdrs = auth_headers(hr["access_token"])
    org_id = hr["context"]["active_organization"]["id"]

    # Create employee without providing employee_id_number -> auto-generated
    locs = client.get(f"/api/v1/organizations/{org_id}/locations", headers=hr_hdrs).json()["items"]
    depts = client.get(f"/api/v1/organizations/{org_id}/departments", headers=hr_hdrs).json()["items"]
    desigs = client.get("/api/v1/employees/designations", headers=hr_hdrs).json()

    created = client.post(
        "/api/v1/employees",
        json={
            "work_email": "jordan.blake@nexus-demo.local",
            "first_name": "Jordan",
            "last_name": "Blake",
            "phone_primary": "+12125550888",
            "gender": "Male",
            "location_id": locs[0]["id"],
            "department_id": depts[0]["id"],
            "designation_id": desigs[0]["id"],
            "employment_type": "full_time",
            "work_mode": "remote",
            "salary_structure": {"currency": "USD", "annual_ctc": 140000},
            "bank_details": {"bank_name": "Chase", "account_last4": "9912"},
            "tax_info": {"tax_regime": "W2"},
            "statutory_info": {"pf_or_401k_enrolled": True},
        },
        headers=hr_hdrs,
    )
    assert created.status_code == 201, created.text
    emp = created.json()
    assert emp["employee_id_number"].startswith("NX-")
    assert emp["work_mode"] == "remote"

    # Transfer, Promote, Verify, Status Change, Offboard -> immutable lifecycle records
    emp_id = emp["id"]
    tr = client.post(
        f"/api/v1/employees/{emp_id}/transfer",
        json={"location_id": locs[-1]["id"], "department_id": depts[-1]["id"], "reason": "Reorg transfer"},
        headers=hr_hdrs,
    )
    assert tr.status_code == 200

    pr = client.post(
        f"/api/v1/employees/{emp_id}/promote",
        json={"job_title": "Staff Engineer", "job_grade": "L6", "reason": "Annual promotion"},
        headers=hr_hdrs,
    )
    assert pr.status_code == 200
    assert pr.json()["job_title"] == "Staff Engineer"

    vr = client.post(
        f"/api/v1/employees/{emp_id}/verify",
        json={"is_verified": True, "notes": "KYC verified"},
        headers=hr_hdrs,
    )
    assert vr.status_code == 200
    assert vr.json()["is_verified"] is True

    off = client.post(
        f"/api/v1/employees/{emp_id}/offboard",
        json={
            "exit_type": "resigned",
            "exit_date": date.today().isoformat(),
            "notice_period_days": 30,
            "suspend_login_immediately": True,
            "reason": "Voluntary resignation",
        },
        headers=hr_hdrs,
    )
    assert off.status_code == 200
    assert off.json()["employment_status"] == "resigned"
    events = [r["event_type"] for r in off.json()["lifecycle_history"]]
    assert {"hire", "transfer", "promotion", "verification", "offboarding"}.issubset(set(events))


def test_abac_direct_reports_scope_and_salary_redaction(client):
    # Employee only sees self
    emp = login_as(client, "employee@nexus-demo.local")
    emp_hdrs = auth_headers(emp["access_token"])
    emp_list = client.get("/api/v1/employees", headers=emp_hdrs).json()["items"]
    assert len(emp_list) == 1
    assert emp_list[0]["employee_id_number"] == "NX-0401"

    # Employee CAN view own compensation
    own_detail = client.get(f"/api/v1/employees/{emp_list[0]['id']}", headers=emp_hdrs).json()
    assert own_detail["compensation_authorized"] is True
    assert own_detail["salary_structure"] is not None

    # Reporting Manager sees self + direct reports (Sophia & Liam), NOT unrelated HR Manager Priya
    mgr = login_as(client, "manager@nexus-demo.local")
    mgr_hdrs = auth_headers(mgr["access_token"])
    mgr_list = client.get("/api/v1/employees?page_size=50", headers=mgr_hdrs).json()["items"]
    mgr_codes = {e["employee_id_number"] for e in mgr_list}
    assert {"NX-0301", "NX-0401", "NX-0402"}.issubset(mgr_codes)
    assert "NX-0101" not in mgr_codes  # Priya is outside Arjun's reporting line

    # Reporting Manager CANNOT view direct report's encrypted salary/bank/tax/disciplinary!
    sophia = next(e for e in mgr_list if e["employee_id_number"] == "NX-0401")
    sophia_detail = client.get(f"/api/v1/employees/{sophia['id']}", headers=mgr_hdrs).json()
    assert sophia_detail["compensation_authorized"] is False
    assert sophia_detail["salary_structure"] is None
    assert sophia_detail["bank_details"] is None
    assert sophia_detail["disciplinary_records"] is None

    # Reporting Manager gets 403 if probing out-of-scope employee directly
    hr = login_as(client, "hrmanager@nexus-demo.local")
    hr_list = client.get("/api/v1/employees?page_size=50", headers=auth_headers(hr["access_token"])).json()["items"]
    priya = next(e for e in hr_list if e["employee_id_number"] == "NX-0101")
    forbidden = client.get(f"/api/v1/employees/{priya['id']}", headers=mgr_hdrs)
    assert forbidden.status_code == 403


def test_manager_cycle_detection_bulk_ops_excel_import_and_documents(client):
    hr = login_as(client, "hrmanager@nexus-demo.local")
    hr_hdrs = auth_headers(hr["access_token"])
    items = client.get("/api/v1/employees?page_size=50", headers=hr_hdrs).json()["items"]
    arjun = next(e for e in items if e["employee_id_number"] == "NX-0301")
    sophia = next(e for e in items if e["employee_id_number"] == "NX-0401")

    # Sophia reports to Arjun -> setting Arjun's manager to Sophia must fail (cycle!)
    cycle_resp = client.post(
        f"/api/v1/employees/{arjun['id']}/manager",
        json={"manager_employee_id": sophia["id"], "reason": "Invalid cycle"},
        headers=hr_hdrs,
    )
    assert cycle_resp.status_code == 422

    # Bulk operation
    bulk = client.post(
        "/api/v1/employees/bulk",
        json={
            "employee_ids": [sophia["id"]],
            "operation": "change_status",
            "employment_status": "active",
            "reason": "Bulk verification",
        },
        headers=hr_hdrs,
    )
    assert bulk.status_code == 200

    # Excel template & import (rollback on invalid row, then valid import)
    tpl = client.get("/api/v1/employees/import-template", headers=hr_hdrs)
    assert tpl.status_code == 200

    wb_bad = Workbook()
    ws_bad = wb_bad.active
    ws_bad.append(["work_email", "first_name", "last_name", "department_code"])
    ws_bad.append(["valid.user@nexus-demo.local", "Valid", "User", "DEPT-ENG"])
    ws_bad.append(["bad.user@nexus-demo.local", "Bad", "User", "NONEXISTENT_DEPT"])
    buf_bad = io.BytesIO()
    wb_bad.save(buf_bad)

    bad_import = client.post(
        "/api/v1/employees/import",
        files={"file": ("bad.xlsx", buf_bad.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=hr_hdrs,
    )
    assert bad_import.status_code == 200
    assert bad_import.json()["imported_count"] == 0
    assert len(bad_import.json()["errors"]) == 1

    wb_ok = Workbook()
    ws_ok = wb_ok.active
    ws_ok.append(["work_email", "first_name", "last_name", "department_code", "location_code", "work_mode"])
    ws_ok.append(["excel.hire@nexus-demo.local", "Excel", "Hire", "DEPT-ENG", "LOC-NYC-HQ", "remote"])
    buf_ok = io.BytesIO()
    wb_ok.save(buf_ok)

    ok_import = client.post(
        "/api/v1/employees/import",
        files={"file": ("ok.xlsx", buf_ok.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=hr_hdrs,
    )
    assert ok_import.status_code == 200
    assert ok_import.json()["imported_count"] == 1

    # Upload & download employee document
    up = client.post(
        f"/api/v1/employees/{sophia['id']}/documents",
        data={"title": "Offer Letter", "document_category": "offer_letter"},
        files={"file": ("offer.pdf", b"%PDF-1.4 fake pdf bytes", "application/pdf")},
        headers=hr_hdrs,
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]
    dl = client.get(f"/api/v1/employees/{sophia['id']}/documents/{doc_id}/download", headers=hr_hdrs)
    assert dl.status_code == 200
    assert dl.content == b"%PDF-1.4 fake pdf bytes"
