from support import auth, create_place, login, make_image_bytes

from app.extensions import db
from app.models import Feature, FeatureObservation, User


def admin_token(client):
    return login(client, "admin@test.dev", "Admin@12345")


def user_token(client):
    return login(client, "user@test.dev", "User@12345")


def add_observation(place_id, code, status="present", verified=True):
    feature = Feature.query.filter_by(code=code).first()
    db.session.add(
        FeatureObservation(
            place_id=place_id,
            feature_id=feature.id,
            status=status,
            verified=verified,
        )
    )
    db.session.commit()


def test_lift_update_and_warning(client):
    token = admin_token(client)
    place = create_place(client, token)
    response = client.patch(
        f"/api/places/{place['id']}/lift",
        json={
            "available": True,
            "lift_count": 2,
            "wheelchair_accessible": True,
            "status": "out_of_service",
            "braille_buttons": True,
            "audio_announcements": True,
        },
        headers=auth(token),
    )
    assert response.status_code == 200, response.get_json()
    lift = response.get_json()["lift"]
    assert lift["lift_count"] == 2
    assert lift["status"] == "out_of_service"
    assert "out of service" in lift["warning"].lower()
    assert lift["recorded"] is True


def test_lift_requires_admin(client):
    admin = admin_token(client)
    place = create_place(client, admin)
    user = user_token(client)
    response = client.patch(
        f"/api/places/{place['id']}/lift",
        json={"available": True},
        headers=auth(user),
    )
    assert response.status_code == 403


def test_emergency_contacts_and_warnings(client):
    token = admin_token(client)
    place = create_place(client, token)
    response = client.patch(
        f"/api/places/{place['id']}/emergency",
        json={
            "accessible_exits": True,
            "evacuation_routes_wheelchair": False,
            "visual_fire_alarms": False,
            "assistance_staff": True,
        },
        headers=auth(token),
    )
    assert response.status_code == 200, response.get_json()
    warnings = response.get_json()["emergency"]["critical_warnings"]
    assert any("evacuation route" in warning.lower() for warning in warnings)
    assert any("visual fire alarm" in warning.lower() for warning in warnings)

    contact = client.post(
        f"/api/places/{place['id']}/emergency/contacts",
        json={"name": "Security", "phone": "100", "is_primary": True},
        headers=auth(token),
    )
    assert contact.status_code == 201
    payload = client.get(f"/api/places/{place['id']}/accessibility").get_json()
    assert payload["emergency_contacts"][0]["name"] == "Security"

    route = client.post(
        f"/api/places/{place['id']}/routes",
        json={
            "name": "Lobby to ward",
            "from_location": "Lobby",
            "to_location": "Ward",
            "step_free": True,
        },
        headers=auth(token),
    )
    assert route.status_code == 201
    blocked = client.patch(
        f"/api/routes/{route.get_json()['route']['id']}",
        json={"blocked": True},
        headers=auth(token),
    )
    assert blocked.status_code == 200
    assert blocked.get_json()["route"]["blocked"] is True


def test_facility_status_and_history(client):
    token = admin_token(client)
    place = create_place(client, token)
    response = client.patch(
        f"/api/places/{place['id']}/facility-status",
        json={
            "facility_type": "lift",
            "status": "under_maintenance",
            "notes": "Repair in progress",
        },
        headers=auth(token),
    )
    assert response.status_code == 200, response.get_json()
    payload = response.get_json()["accessibility"]
    statuses = {row["facility_type"]: row for row in payload["facility_statuses"]}
    assert statuses["lift"]["status"] == "under_maintenance"
    assert statuses["lift"]["temporary"] is True
    assert payload["status_history"][0]["facility_type"] == "lift"


def test_scoring_breakdown_and_classification(client):
    admin = admin_token(client)
    place = create_place(client, admin)
    add_observation(place["id"], "ramp", "present")
    add_observation(place["id"], "accessible_entrance", "present")
    client.patch(
        f"/api/places/{place['id']}/lift",
        json={
            "available": True,
            "wheelchair_accessible": True,
            "audio_announcements": True,
            "braille_buttons": True,
            "visual_indicators": True,
            "status": "working",
        },
        headers=auth(admin),
    )
    response = client.patch(
        f"/api/places/{place['id']}/emergency",
        json={
            "accessible_exits": True,
            "evacuation_routes_wheelchair": True,
            "visual_fire_alarms": True,
            "audio_fire_alarms": True,
            "emergency_call_buttons": True,
            "assistance_staff": True,
        },
        headers=auth(admin),
    )
    breakdown = response.get_json()["accessibility"]["breakdown"]
    assert breakdown["mobility_score"] is not None
    assert breakdown["visual_score"] is not None
    assert 0 < breakdown["emergency_score"] <= 100
    assert breakdown["classification"] in {
        "Fully Accessible",
        "Partially Accessible",
        "Not Accessible",
    }


def test_search_filters_by_lift_and_emergency(client):
    admin = admin_token(client)
    place = create_place(client, admin, name="Lift Friendly Hall")
    client.patch(
        f"/api/places/{place['id']}/lift",
        json={"available": True, "wheelchair_accessible": True, "braille_buttons": True},
        headers=auth(admin),
    )
    client.patch(
        f"/api/places/{place['id']}/emergency",
        json={"accessible_exits": True, "emergency_call_buttons": True},
        headers=auth(admin),
    )
    for query in ("lift=1", "wheelchair=1", "emergency_exit=1", "sos=1", "braille=1"):
        response = client.get(f"/api/places?{query}")
        assert response.status_code == 200
        names = [item["name"] for item in response.get_json()["places"]]
        assert "Lift Friendly Hall" in names, query


def test_sos_flow_and_permissions(client):
    admin = admin_token(client)
    user = user_token(client)
    place = create_place(client, admin)

    other = User(name="Other User", email="other@test.dev", role="user")
    other.set_password("Other@12345")
    db.session.add(other)
    db.session.commit()
    other_token = login(client, "other@test.dev", "Other@12345")

    anonymous = client.post(
        "/api/sos", json={"place_id": place["id"], "emergency_type": "medical"}
    )
    assert anonymous.status_code == 401

    created = client.post(
        "/api/sos",
        json={
            "place_id": place["id"],
            "emergency_type": "mobility",
            "message": "Need help near the lift",
            "contact_number": "100",
        },
        headers=auth(user),
    )
    assert created.status_code == 201, created.get_json()
    payload = created.get_json()
    sos_id = payload["sos_request"]["id"]
    assert payload["sos_request"]["status"] == "pending"
    assert payload["notification"]["external_services_contacted"] is False

    duplicate = client.post(
        "/api/sos",
        json={"place_id": place["id"], "emergency_type": "mobility"},
        headers=auth(user),
    )
    assert duplicate.status_code == 200
    assert duplicate.get_json()["duplicate"] is True

    mine = client.get("/api/sos/mine", headers=auth(user))
    assert mine.get_json()["meta"]["total"] == 1

    queue = client.get("/api/admin/sos?status=pending", headers=auth(admin))
    assert queue.get_json()["meta"]["total"] == 1

    refused = client.patch(
        f"/api/sos/{sos_id}",
        json={"status": "accepted"},
        headers=auth(other_token),
    )
    assert refused.status_code == 403

    accepted = client.patch(
        f"/api/sos/{sos_id}",
        json={"status": "accepted", "response_note": "Staff dispatched"},
        headers=auth(admin),
    )
    assert accepted.status_code == 200
    assert accepted.get_json()["sos_request"]["status"] == "accepted"

    resolved = client.patch(
        f"/api/sos/{sos_id}",
        json={"status": "resolved", "response_note": "Assistance provided"},
        headers=auth(admin),
    )
    assert resolved.get_json()["sos_request"]["resolved_at"] is not None

    closed = client.patch(
        f"/api/sos/{sos_id}", json={"status": "cancelled"}, headers=auth(user)
    )
    assert closed.status_code == 400


def test_feedback_verification_and_photo(client):
    admin = admin_token(client)
    user = user_token(client)
    place = create_place(client, admin)

    response = client.post(
        f"/api/places/{place['id']}/feedback",
        data={
            "category": "broken_lift",
            "comment": "The lift button is broken.",
            "photo": (make_image_bytes(), "broken-lift.png"),
        },
        headers=auth(user),
        content_type="multipart/form-data",
    )
    assert response.status_code == 201, response.get_json()
    feedback = response.get_json()["feedback"]
    assert feedback["photo"]["url"].startswith("/uploads/")

    mine = client.get("/api/feedback/mine", headers=auth(user))
    assert mine.get_json()["meta"]["total"] == 1

    queue = client.get("/api/admin/feedback?status=pending", headers=auth(admin))
    assert queue.get_json()["meta"]["total"] == 1

    verified = client.patch(
        f"/api/feedback/{feedback['id']}",
        json={"status": "verified", "verification_notes": "Confirmed on site."},
        headers=auth(admin),
    )
    assert verified.status_code == 200
    assert verified.get_json()["feedback"]["status"] == "verified"
    assert verified.get_json()["feedback"]["reviewer"] == "Admin"


def test_recommendations_and_comparison(client):
    admin = admin_token(client)
    first = create_place(client, admin, name="First Place")
    second = create_place(client, admin, name="Second Place")
    add_observation(first["id"], "ramp", "present")
    add_observation(second["id"], "ramp", "absent")

    recs = client.get(f"/api/places/{second['id']}/recommendations")
    assert recs.status_code == 200
    payload = recs.get_json()
    assert payload["recommendations"]
    assert any(item["code"] == "ramp" for item in payload["recommendations"])

    comparison = client.get(f"/api/places/compare?ids={first['id']},{second['id']}")
    assert comparison.status_code == 200
    rows = comparison.get_json()["places"]
    assert len(rows) == 2
    assert rows[0]["id"] == first["id"]

    bad = client.get("/api/places/compare?ids=1")
    assert bad.status_code == 400


def test_admin_stats_include_new_modules(client):
    admin = admin_token(client)
    create_place(client, admin)
    response = client.get("/api/admin/stats", headers=auth(admin))
    assert response.status_code == 200
    payload = response.get_json()
    assert "classification_distribution" in payload
    assert "lifts" in payload
    assert "emergency" in payload
    assert "sos_by_status" in payload
    assert payload["pending_sos"] == 0


def test_ml_summary_never_fabricates_accuracy(client):
    admin = admin_token(client)
    create_place(client, admin)
    response = client.get("/api/admin/ml/summary", headers=auth(admin))
    assert response.status_code == 200
    payload = response.get_json()
    if payload["available"]:
        assert payload["sample_count"] >= 12
        assert "caveat" in payload
    else:
        assert payload["sample_count"] < 12 or "scikit-learn" in payload["reason"]
