from io import BytesIO

from support import auth, login

from app.models import User


def admin_token(client):
    return login(client, "admin@test.dev", "Admin@12345")


def user_token(client):
    return login(client, "user@test.dev", "User@12345")


def create_institution(client, token):
    response = client.post(
        "/api/institutions",
        json={
            "name": "State University",
            "code": "SU",
            "institution_type": "university",
            "address": "1 University Road",
            "city": "Bengaluru",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "contact_name": "Registrar",
            "contact_phone": "080-00000000",
        },
        headers=auth(token),
    )
    assert response.status_code == 201, response.get_json()
    return response.get_json()["institution"]


def create_campus(client, token, institution_id):
    response = client.post(
        "/api/campuses",
        json={
            "institution_id": institution_id,
            "name": "Main Campus",
            "code": "MAIN",
            "address": "1 University Road",
            "latitude": 12.972,
            "longitude": 77.595,
        },
        headers=auth(token),
    )
    assert response.status_code == 201, response.get_json()
    return response.get_json()["campus"]


def create_building(client, token, campus_id, name="Block A", code="A", building_type="academic_block"):
    response = client.post(
        "/api/buildings",
        json={
            "campus_id": campus_id,
            "name": name,
            "code": code,
            "building_type": building_type,
            "latitude": 12.9722,
            "longitude": 77.5952,
        },
        headers=auth(token),
    )
    assert response.status_code == 201, response.get_json()
    return response.get_json()["building"]


def create_floor(client, token, building_id, number="0"):
    response = client.post(
        f"/api/buildings/{building_id}/floors",
        json={"number": number, "label": "Ground floor"},
        headers=auth(token),
    )
    assert response.status_code == 201, response.get_json()
    return response.get_json()["floor"]


def create_facility(client, token, building_id, name="Ground floor ramp", category="ramp"):
    response = client.post(
        "/api/facilities",
        json={
            "name": name,
            "category": category,
            "code": f"{name.lower().replace(' ', '-')}-1",
            "building_id": building_id,
        },
        headers=auth(token),
    )
    assert response.status_code == 201, response.get_json()
    return response.get_json()["facility"]


def test_campus_hierarchy_crud_and_permissions(client):
    admin = admin_token(client)
    institution = create_institution(client, admin)
    campus = create_campus(client, admin, institution["id"])
    building = create_building(client, admin, campus["id"])
    floor = create_floor(client, admin, building["id"])
    room_response = client.post(
        f"/api/floors/{floor['id']}/rooms",
        json={"number": "101", "name": "Computer Lab 1", "room_type": "computer_lab", "capacity": 40},
        headers=auth(admin),
    )
    assert room_response.status_code == 201, room_response.get_json()

    detail = client.get(f"/api/buildings/{building['id']}").get_json()["building"]
    assert detail["floors"][0]["number"] == "0"

    user = user_token(client)
    denied = client.post(
        "/api/institutions",
        json={
            "name": "Unauthorized University",
            "code": "UU",
            "address": "1 Road",
            "city": "City",
            "latitude": 12,
            "longitude": 77,
        },
        headers=auth(user),
    )
    assert denied.status_code == 403

    search = client.get("/api/campus/search?q=lab").get_json()
    assert any(room["number"] == "101" for room in search["rooms"])


def test_facility_defaults_to_not_verified(client):
    admin = admin_token(client)
    institution = create_institution(client, admin)
    campus = create_campus(client, admin, institution["id"])
    building = create_building(client, admin, campus["id"])
    facility = create_facility(client, admin, building["id"])

    assert facility["availability"] == "not_verified"
    assert facility["verified"] is False
    assert facility["location"] == "State University / Main Campus / Block A"

    detail = client.get(f"/api/facilities/{facility['id']}").get_json()["facility"]
    assert detail["history"][0]["new_status"] == "not_verified"


def test_facility_status_transition_history_and_verification(client):
    admin = admin_token(client)
    institution = create_institution(client, admin)
    campus = create_campus(client, admin, institution["id"])
    building = create_building(client, admin, campus["id"])
    facility = create_facility(client, admin, building["id"])

    no_reason = client.patch(
        f"/api/facilities/{facility['id']}/availability",
        json={"availability": "out_of_service"},
        headers=auth(admin),
    )
    assert no_reason.status_code == 400

    updated = client.patch(
        f"/api/facilities/{facility['id']}/availability",
        json={
            "availability": "out_of_service",
            "reason": "Ramp surface damaged during rain.",
            "verify": True,
        },
        headers=auth(admin),
    )
    assert updated.status_code == 200, updated.get_json()
    data = updated.get_json()["facility"]
    assert data["availability"] == "out_of_service"
    assert data["tone"] == "danger"

    history = client.get(f"/api/facilities/{facility['id']}/history").get_json()["history"]
    assert history[0]["previous_status"] == "not_verified"
    assert "damaged" in history[0]["reason"]

    stats = client.get("/api/facilities/stats").get_json()
    assert stats["total"] == 1
    assert stats["by_status"]["out_of_service"] == 1

    notifications = client.get("/api/notifications", headers=auth(admin)).get_json()
    assert notifications["notifications"]


def test_non_manager_cannot_update_facility(client):
    admin = admin_token(client)
    institution = create_institution(client, admin)
    campus = create_campus(client, admin, institution["id"])
    building = create_building(client, admin, campus["id"])
    facility = create_facility(client, admin, building["id"])
    user = user_token(client)
    response = client.patch(
        f"/api/facilities/{facility['id']}/availability",
        json={"availability": "available", "reason": "Checked."},
        headers=auth(user),
    )
    assert response.status_code == 403

    db_user = User.query.filter_by(email="user@test.dev").first()
    assert db_user is not None


def test_facility_evidence_accepts_documents(client):
    admin = admin_token(client)
    institution = create_institution(client, admin)
    campus = create_campus(client, admin, institution["id"])
    building = create_building(client, admin, campus["id"])
    facility = create_facility(client, admin, building["id"])

    response = client.post(
        f"/api/facilities/{facility['id']}/evidence",
        data={
            "file": (BytesIO(b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n"), "inspection.pdf"),
            "title": "Inspection report",
        },
        headers=auth(admin),
        content_type="multipart/form-data",
    )
    assert response.status_code == 201, response.get_json()
    evidence = response.get_json()["evidence"]
    assert evidence["evidence_type"] == "document"
    assert evidence["content_type"] == "application/pdf"
    assert evidence["url"].endswith(".pdf")
