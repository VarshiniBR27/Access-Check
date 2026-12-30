from datetime import UTC, datetime, timedelta

from support import auth, login

from app.facilities.models import FacilityAvailabilityHistory
from app.inspections.models import (
    DEFAULT_TEMPLATE_NAME,
    Inspection,
    InspectionFinding,
    InspectionTemplate,
)
from app.security.models import AuditLog


def admin_token(client):
    return login(client, "admin@test.dev", "Admin@12345")


def create_facility(client, token):
    institution = client.post(
        "/api/institutions",
        json={
            "name": "State University",
            "code": "SU",
            "institution_type": "university",
            "address": "1 University Road",
            "city": "Bengaluru",
            "latitude": 12.9716,
            "longitude": 77.5946,
        },
        headers=auth(token),
    ).get_json()["institution"]
    campus = client.post(
        "/api/campuses",
        json={
            "institution_id": institution["id"],
            "name": "Main Campus",
            "code": "MAIN",
            "latitude": 12.972,
            "longitude": 77.595,
        },
        headers=auth(token),
    ).get_json()["campus"]
    building = client.post(
        "/api/buildings",
        json={
            "campus_id": campus["id"],
            "name": "Block A",
            "code": "A",
            "building_type": "academic_block",
        },
        headers=auth(token),
    ).get_json()["building"]
    facility = client.post(
        "/api/facilities",
        json={
            "name": "Ground floor lift",
            "code": "LIFT-GF-1",
            "category": "lift",
            "building_id": building["id"],
        },
        headers=auth(token),
    ).get_json()["facility"]
    return facility


def default_template():
    return InspectionTemplate.query.filter_by(name=DEFAULT_TEMPLATE_NAME).first()


def schedule(client, token, facility_id):
    template = default_template()
    response = client.post(
        "/api/inspections",
        json={
            "template_id": template.id,
            "facility_id": facility_id,
            "title": "Accessibility audit",
            "scheduled_for": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
        },
        headers=auth(token),
    )
    assert response.status_code == 201, response.get_json()
    return response.get_json()["inspection"]


def all_responses(template, failed_code=None):
    return [
        {
            "question_id": question.id,
            "status": "fail" if question.code == failed_code else "pass",
            "note": "Needs attention." if question.code == failed_code else None,
        }
        for question in template.questions
    ]


def test_default_inspection_template_bootstrapped(app):
    template = default_template()
    assert template is not None
    assert len(template.questions) == 10
    assert {question.severity for question in template.questions} >= {"critical", "high", "medium"}


def test_regular_user_cannot_schedule_inspection(client):
    admin = admin_token(client)
    user = login(client, "user@test.dev", "User@12345")
    facility = create_facility(client, admin)
    template = default_template()

    response = client.post(
        "/api/inspections",
        json={
            "template_id": template.id,
            "facility_id": facility["id"],
            "scheduled_for": datetime.now(UTC).isoformat(),
        },
        headers=auth(user),
    )
    assert response.status_code == 403


def test_complete_requires_every_question(client):
    admin = admin_token(client)
    facility = create_facility(client, admin)
    inspection = schedule(client, admin, facility["id"])
    template = default_template()

    saved = client.post(
        f"/api/inspections/{inspection['id']}/responses",
        json={"responses": all_responses(template)[:1]},
        headers=auth(admin),
    )
    assert saved.status_code == 200, saved.get_json()

    response = client.post(
        f"/api/inspections/{inspection['id']}/complete",
        json={"summary": "Partial inspection."},
        headers=auth(admin),
    )
    assert response.status_code == 400
    assert "missing_questions" in response.get_json()["details"]


def test_inspection_workflow_updates_facility(client):
    admin = admin_token(client)
    facility = create_facility(client, admin)
    inspection = schedule(client, admin, facility["id"])
    template = default_template()
    critical = next(question for question in template.questions if question.code == "lift_operation")

    saved = client.post(
        f"/api/inspections/{inspection['id']}/responses",
        json={"responses": all_responses(template, failed_code=critical.code)},
        headers=auth(admin),
    )
    assert saved.status_code == 200, saved.get_json()
    assert saved.get_json()["inspection"]["status"] == "in_progress"

    finding = client.post(
        f"/api/inspections/{inspection['id']}/findings",
        json={
            "question_id": critical.id,
            "title": "Lift out of service",
            "description": "The lift did not operate during inspection.",
            "severity": "critical",
            "recommendation": "Repair the lift before allowing independent use.",
        },
        headers=auth(admin),
    )
    assert finding.status_code == 201, finding.get_json()

    completed = client.post(
        f"/api/inspections/{inspection['id']}/complete",
        json={
            "summary": "Lift could not be operated.",
            "recommendation": "Schedule urgent repair.",
            "apply_facility_status": True,
            "facility_availability": "out_of_service",
        },
        headers=auth(admin),
    )
    assert completed.status_code == 200, completed.get_json()
    data = completed.get_json()["inspection"]
    assert data["status"] == "completed"
    assert data["score"] == 90

    db_inspection = Inspection.query.filter_by(code=inspection["code"]).first()
    assert db_inspection.completed_at is not None
    assert InspectionFinding.query.filter_by(inspection_id=db_inspection.id).count() == 1
    history = (
        FacilityAvailabilityHistory.query.filter_by(facility_id=facility["id"])
        .order_by(FacilityAvailabilityHistory.id.desc())
        .first()
    )
    assert history.new_status == "out_of_service"
    assert db_inspection.code in history.reason
    assert AuditLog.query.filter_by(action="inspection.completed").count() == 1

    stats = client.get("/api/inspections/stats", headers=auth(admin)).get_json()
    assert stats["by_status"]["completed"] == 1
    assert stats["open_critical_findings"] == 1


def test_critical_failure_cannot_be_marked_available(client):
    admin = admin_token(client)
    facility = create_facility(client, admin)
    inspection = schedule(client, admin, facility["id"])
    template = default_template()
    critical = next(question for question in template.questions if question.code == "emergency_exit")

    client.post(
        f"/api/inspections/{inspection['id']}/responses",
        json={"responses": all_responses(template, failed_code=critical.code)},
        headers=auth(admin),
    )
    client.post(
        f"/api/inspections/{inspection['id']}/findings",
        json={
            "question_id": critical.id,
            "title": "Emergency exit blocked",
            "severity": "critical",
            "recommendation": "Clear the exit route.",
        },
        headers=auth(admin),
    )
    response = client.post(
        f"/api/inspections/{inspection['id']}/complete",
        json={
            "apply_facility_status": True,
            "facility_availability": "available",
            "verify": True,
        },
        headers=auth(admin),
    )
    assert response.status_code == 409
