from support import auth, login
from test_inspections import all_responses, create_facility, default_template, schedule

from app.facilities.models import FacilityAvailabilityHistory
from app.maintenance.models import CLOSED_STATUSES, MaintenanceRequest
from app.security.models import AuditLog


def admin_token(client):
    return login(client, "admin@test.dev", "Admin@12345")


def user_token(client):
    return login(client, "user@test.dev", "User@12345")


def create_request(client, token, facility_id, **overrides):
    payload = {
        "title": "Repair accessible ramp",
        "facility_id": facility_id,
        "priority": "high",
        "description": "Ramp surface is loose.",
    }
    payload.update(overrides)
    response = client.post("/api/maintenance/requests", json=payload, headers=auth(token))
    assert response.status_code == 201, response.get_json()
    return response.get_json()["request"]


def test_regular_user_cannot_create_or_view_maintenance(client):
    admin = admin_token(client)
    user = user_token(client)
    facility = create_facility(client, admin)

    denied = client.post(
        "/api/maintenance/requests",
        json={"title": "Unauthorized", "facility_id": facility["id"]},
        headers=auth(user),
    )
    assert denied.status_code == 403
    assert client.get("/api/maintenance/requests", headers=auth(user)).status_code == 403


def test_resolve_requires_resolution_note(client):
    admin = admin_token(client)
    facility = create_facility(client, admin)
    maintenance_request = create_request(client, admin, facility["id"])

    response = client.patch(
        f"/api/maintenance/requests/{maintenance_request['id']}/status",
        json={"status": "resolved"},
        headers=auth(admin),
    )
    assert response.status_code == 400


def test_maintenance_lifecycle_and_facility_verification(client):
    admin = admin_token(client)
    facility = create_facility(client, admin)
    maintenance_request = create_request(client, admin, facility["id"])
    assert maintenance_request["status"] == "open"
    assert maintenance_request["due_at"] is not None
    assert maintenance_request["code"].startswith("MNT-")

    in_progress = client.patch(
        f"/api/maintenance/requests/{maintenance_request['id']}/status",
        json={"status": "in_progress", "message": "Inspected the ramp."},
        headers=auth(admin),
    )
    assert in_progress.status_code == 200, in_progress.get_json()
    assert in_progress.get_json()["request"]["started_at"] is not None

    note = client.post(
        f"/api/maintenance/requests/{maintenance_request['id']}/updates",
        json={"message": "Replacement surface ordered."},
        headers=auth(admin),
    )
    assert note.status_code == 201

    resolved = client.patch(
        f"/api/maintenance/requests/{maintenance_request['id']}/status",
        json={"status": "resolved", "resolution_note": "Ramp surface replaced."},
        headers=auth(admin),
    )
    assert resolved.status_code == 200, resolved.get_json()

    verified = client.post(
        f"/api/maintenance/requests/{maintenance_request['id']}/verify",
        json={
            "message": "Checked on site.",
            "apply_facility_status": True,
            "facility_availability": "available",
        },
        headers=auth(admin),
    )
    assert verified.status_code == 200, verified.get_json()
    data = verified.get_json()["request"]
    assert data["status"] == "verified"
    assert data["verified_at"] is not None
    assert data["status"] in CLOSED_STATUSES

    db_request = MaintenanceRequest.query.filter_by(code=maintenance_request["code"]).first()
    assert len(db_request.updates) >= 4
    history = (
        FacilityAvailabilityHistory.query.filter_by(facility_id=facility["id"])
        .order_by(FacilityAvailabilityHistory.id.desc())
        .first()
    )
    assert history.new_status == "available"
    assert db_request.code in history.reason
    assert AuditLog.query.filter_by(action="maintenance.verified").count() == 1

    stats = client.get("/api/maintenance/stats", headers=auth(admin)).get_json()
    assert stats["by_status"]["verified"] == 1
    assert stats["by_priority"]["high"] == 1


def test_verification_blocked_by_unresolved_critical_finding(client):
    admin = admin_token(client)
    facility = create_facility(client, admin)
    inspection = schedule(client, admin, facility["id"])
    template = default_template()
    critical = next(question for question in template.questions if question.code == "lift_operation")

    client.post(
        f"/api/inspections/{inspection['id']}/responses",
        json={"responses": all_responses(template, failed_code=critical.code)},
        headers=auth(admin),
    )
    finding = client.post(
        f"/api/inspections/{inspection['id']}/findings",
        json={
            "question_id": critical.id,
            "title": "Lift still unsafe",
            "severity": "critical",
            "recommendation": "Do not reopen.",
        },
        headers=auth(admin),
    ).get_json()["finding"]

    maintenance_request = create_request(
        client,
        admin,
        facility["id"],
        finding_id=finding["id"],
        priority="critical",
    )
    client.patch(
        f"/api/maintenance/requests/{maintenance_request['id']}/status",
        json={"status": "resolved", "resolution_note": "Temporary repair."},
        headers=auth(admin),
    )
    response = client.post(
        f"/api/maintenance/requests/{maintenance_request['id']}/verify",
        json={"apply_facility_status": True, "facility_availability": "available"},
        headers=auth(admin),
    )
    assert response.status_code == 409
