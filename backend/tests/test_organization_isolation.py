from tests.conftest import auth_headers, login_as


def test_multi_tenant_isolation_and_super_admin_switching(client):
    super_admin = login_as(client, "superadmin@nexus-demo.local")
    sa_hdrs = auth_headers(super_admin["access_token"])

    orgs = client.get("/api/v1/organizations", headers=sa_hdrs).json()["items"]
    assert len(orgs) >= 2
    org_global = next(o for o in orgs if o["code"] == "NEXUS_GLOBAL")
    org_apac = next(o for o in orgs if o["code"] == "NEXUS_APAC")

    # Org admin of NEXUS_GLOBAL cannot query NEXUS_APAC
    org_admin = login_as(client, "orgadmin@nexus-demo.local")
    cross_header = client.get(
        f"/api/v1/organizations/{org_apac['id']}/locations",
        headers=auth_headers(org_admin["access_token"], org_id=org_apac["id"]),
    )
    assert cross_header.status_code == 403

    cross_path = client.get(
        f"/api/v1/organizations/{org_apac['id']}/locations",
        headers=auth_headers(org_admin["access_token"]),
    )
    assert cross_path.status_code == 403
    assert cross_path.json()["error"]["code"] == "TENANT_ISOLATION_VIOLATION"

    # Super Admin CAN switch to NEXUS_APAC via X-Organization-ID
    apac_locs = client.get(
        f"/api/v1/organizations/{org_apac['id']}/locations",
        headers=auth_headers(super_admin["access_token"], org_id=org_apac["id"]),
    )
    assert apac_locs.status_code == 200
    assert any(l["code"] == "LOC-SIN-HQ" for l in apac_locs.json()["items"])
    assert org_global["id"] != org_apac["id"]


def test_organization_structure_crud_and_cycle_guard(client):
    admin = login_as(client, "orgadmin@nexus-demo.local")
    org_id = admin["context"]["active_organization"]["id"]
    hdrs = auth_headers(admin["access_token"], org_id=org_id)

    # Create Legal Entity
    le = client.post(
        f"/api/v1/organizations/{org_id}/legal-entities",
        json={"code": "NGT-UK", "name": "Nexus UK Ltd", "country_code": "GB", "currency_code": "GBP"},
        headers=hdrs,
    )
    assert le.status_code == 201
    le_id = le.json()["id"]

    # Create Location
    loc = client.post(
        f"/api/v1/organizations/{org_id}/locations",
        json={
            "code": "LOC-LDN",
            "name": "London Canary Wharf",
            "legal_entity_id": le_id,
            "location_type": "office",
            "country_code": "GB",
            "city": "London",
            "timezone": "Europe/London",
            "latitude": 51.5054,
            "longitude": -0.0235,
            "geofence_radius_meters": 150,
        },
        headers=hdrs,
    )
    assert loc.status_code == 201

    # Create hierarchical departments & verify cycle detection
    d1 = client.post(
        f"/api/v1/organizations/{org_id}/departments",
        json={"code": "DEPT-EU", "name": "EMEA Operations", "location_id": loc.json()["id"]},
        headers=hdrs,
    ).json()
    d2 = client.post(
        f"/api/v1/organizations/{org_id}/departments",
        json={"code": "DEPT-EU-SEC", "name": "EMEA Security", "parent_department_id": d1["id"]},
        headers=hdrs,
    ).json()

    cycle_attempt = client.patch(
        f"/api/v1/organizations/{org_id}/departments/{d1['id']}",
        json={"parent_department_id": d2["id"]},
        headers=hdrs,
    )
    assert cycle_attempt.status_code == 422

    # Summary reflects new entities
    summary = client.get(f"/api/v1/organizations/{org_id}/summary", headers=hdrs).json()
    assert summary["legal_entities_count"] >= 3
    assert summary["locations_count"] >= 3
    assert summary["departments_count"] >= 5
