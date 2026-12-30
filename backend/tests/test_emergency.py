from support import auth, create_place, login

from app.extensions import db
from app.facilities.models import Notification
from app.models import SosRequest
from app.security.models import AuditLog


def _make_sos(client):
    admin = login(client, "admin@test.dev", "Admin@12345")
    user = login(client, "user@test.dev", "User@12345")
    place = create_place(client, admin)
    response = client.post(
        "/api/sos",
        json={
            "place_id": place["id"],
            "emergency_type": "mobility",
            "message": "Need help at the entrance",
            "location_note": "Main gate",
        },
        headers=auth(user),
    )
    assert response.status_code == 201, response.get_json()
    return admin, user, response.get_json()["sos_request"]


def test_emergency_queue_requires_manage_permission(client):
    _admin, user, sos = _make_sos(client)
    response = client.get("/api/emergency/sos", headers=auth(user))
    assert response.status_code == 403
    assert client.get("/api/emergency/stats", headers=auth(user)).status_code == 403
    assert client.get(f"/api/emergency/sos/{sos['id']}", headers=auth(user)).status_code == 403

    admin = login(client, "admin@test.dev", "Admin@12345")
    response = client.get("/api/emergency/sos", headers=auth(admin))
    assert response.status_code == 200
    assert response.get_json()["sos_requests"][0]["id"] == sos["id"]
    assert "does not automatically contact" in response.get_json()["safety_notice"]


def test_emergency_response_workflow_records_log_notification_and_audit(client):
    admin, _user, sos = _make_sos(client)

    accepted = client.post(
        f"/api/emergency/sos/{sos['id']}/accept",
        json={"note": "Responder assigned"},
        headers=auth(admin),
    )
    assert accepted.status_code == 200, accepted.get_json()
    payload = accepted.get_json()
    assert payload["sos_request"]["status"] == "accepted"
    assert payload["sos_request"]["handled_by"] == "Admin"
    assert payload["response_log"][-1]["action"] == "accepted"
    assert payload["response_log"][-1]["responder"] == "Admin"
    assert "does not automatically contact" in payload["safety_notice"]

    assistance = client.post(
        f"/api/emergency/sos/{sos['id']}/assistance",
        json={"note": "Escorted to the accessible exit"},
        headers=auth(admin),
    )
    assert assistance.status_code == 200, assistance.get_json()
    assert assistance.get_json()["sos_request"]["status"] == "assistance_provided"

    resolved = client.post(
        f"/api/emergency/sos/{sos['id']}/resolve",
        json={"note": "Person reached their destination safely."},
        headers=auth(admin),
    )
    assert resolved.status_code == 200, resolved.get_json()
    assert resolved.get_json()["sos_request"]["status"] == "resolved"
    assert resolved.get_json()["sos_request"]["resolved_at"]

    logs = [item["action"] for item in resolved.get_json()["response_log"]]
    assert logs == ["accepted", "assistance_provided", "resolved"]

    notifications = Notification.query.filter_by(category="emergency").all()
    assert len(notifications) == 3
    assert all("does not automatically contact" in item.message for item in notifications)

    audits = AuditLog.query.filter(AuditLog.action.like("emergency.%")).all()
    assert {item.action for item in audits} == {
        "emergency.accepted",
        "emergency.assistance_provided",
        "emergency.resolved",
    }

    stats = client.get("/api/emergency/stats", headers=auth(admin)).get_json()
    assert stats["open"] == 0
    assert stats["counts"]["resolved"] == 1

    assert db.session.get(SosRequest, sos["id"]).status == "resolved"


def test_emergency_rejects_invalid_transitions_and_missing_resolution_note(client):
    admin, _user, sos = _make_sos(client)
    endpoint = f"/api/emergency/sos/{sos['id']}"

    invalid = client.post(f"{endpoint}/assistance", json={}, headers=auth(admin))
    assert invalid.status_code == 409
    assert invalid.get_json()["error"]

    accepted = client.post(f"{endpoint}/accept", json={}, headers=auth(admin))
    assert accepted.status_code == 200

    duplicate = client.post(f"{endpoint}/accept", json={}, headers=auth(admin))
    assert duplicate.status_code == 409

    missing_note = client.post(f"{endpoint}/resolve", json={}, headers=auth(admin))
    assert missing_note.status_code == 400

    cancelled = client.post(f"{endpoint}/cancel", json={"note": "False alarm"}, headers=auth(admin))
    assert cancelled.status_code == 200
    assert cancelled.get_json()["sos_request"]["status"] == "cancelled"

    after_close = client.post(f"{endpoint}/resolve", json={"note": "Late"}, headers=auth(admin))
    assert after_close.status_code == 409
