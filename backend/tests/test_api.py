from io import BytesIO

from support import (
    FEATURES,
    auth,
    create_place,
    login,
    submit_report,
)

from app.scoring import rating_for


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_rating_thresholds():
    assert rating_for(None) == "Unverified"
    assert rating_for(80) == "Highly Accessible"
    assert rating_for(79.9) == "Partially Accessible"
    assert rating_for(50) == "Partially Accessible"
    assert rating_for(49.9) == "Not Accessible"


def test_register_login_and_profile(client):
    response = client.post(
        "/api/auth/register",
        json={"name": "New Person", "email": "new@test.dev", "password": "Strong1234", "role": "admin"},
    )
    assert response.status_code == 201
    payload = response.get_json()
    assert payload["user"]["role"] == "user"
    assert payload["access_token"]

    duplicate = client.post(
        "/api/auth/register",
        json={"name": "New Person", "email": "new@test.dev", "password": "Strong1234"},
    )
    assert duplicate.status_code == 409

    token = payload["access_token"]
    me = client.get("/api/auth/me", headers=auth(token))
    assert me.status_code == 200
    assert me.get_json()["user"]["email"] == "new@test.dev"

    updated = client.patch(
        "/api/auth/me",
        json={"name": "Updated Person", "bio": "Wheelchair user and accessibility advocate."},
        headers=auth(token),
    )
    assert updated.status_code == 200
    assert updated.get_json()["user"]["name"] == "Updated Person"

    changed = client.patch(
        "/api/auth/me",
        json={"current_password": "Strong1234", "new_password": "EvenStronger123"},
        headers=auth(token),
    )
    assert changed.status_code == 200
    assert client.post(
        "/api/auth/login", json={"email": "new@test.dev", "password": "EvenStronger123"}
    ).status_code == 200


def test_register_validation(client):
    assert (
        client.post(
            "/api/auth/register",
            json={"name": "A", "email": "bad-email", "password": "short"},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/auth/login", json={"email": "user@test.dev", "password": "wrong"}
        ).status_code
        == 401
    )
    assert client.get("/api/auth/me").status_code == 401


def test_role_based_access(client):
    user_token = login(client, "user@test.dev", "User@12345")
    admin_token = login(client, "admin@test.dev", "Admin@12345")

    assert client.get("/api/admin/stats", headers=auth(user_token)).status_code == 403
    assert client.get("/api/admin/stats", headers=auth(admin_token)).status_code == 200
    assert client.get("/api/admin/stats").status_code == 401

    denied = client.post(
        "/api/categories", json={"name": "Library"}, headers=auth(user_token)
    )
    assert denied.status_code == 403
    allowed = client.post(
        "/api/categories", json={"name": "Library"}, headers=auth(admin_token)
    )
    assert allowed.status_code == 201


def test_place_approval_flow_and_visibility(client):
    user_token = login(client, "user@test.dev", "User@12345")
    admin_token = login(client, "admin@test.dev", "Admin@12345")

    place = create_place(client, user_token, name="Community Library")
    assert place["status"] == "pending"
    assert place["score"]["rating"] == "Unverified"

    assert client.get(f"/api/places/{place['id']}").status_code == 404
    owner_view = client.get(f"/api/places/{place['id']}", headers=auth(user_token))
    assert owner_view.status_code == 200

    listing = client.get("/api/places").get_json()["places"]
    assert place["id"] not in [item["id"] for item in listing]

    approved = client.patch(
        f"/api/places/{place['id']}",
        json={"status": "approved"},
        headers=auth(admin_token),
    )
    assert approved.status_code == 200
    assert approved.get_json()["place"]["status"] == "approved"

    detail = client.get(f"/api/places/{place['id']}")
    assert detail.status_code == 200
    assert len(detail.get_json()["place"]["features"]) == len(FEATURES)

    rejected = client.patch(
        f"/api/places/{place['id']}",
        json={"status": "rejected"},
        headers=auth(admin_token),
    )
    assert rejected.status_code == 400
    with_reason = client.patch(
        f"/api/places/{place['id']}",
        json={"status": "rejected", "rejection_reason": "Duplicate record."},
        headers=auth(admin_token),
    )
    assert with_reason.status_code == 200


def test_search_and_filters(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    create_place(client, admin_token, name="Sunrise Hospital")
    create_place(
        client,
        admin_token,
        name="Green Park",
        city="Mysuru",
        latitude=12.2958,
        longitude=76.6394,
    )

    by_name = client.get("/api/places?q=sunrise").get_json()
    assert by_name["meta"]["total"] == 1
    assert by_name["places"][0]["name"] == "Sunrise Hospital"

    by_city = client.get("/api/places?q=Mysuru").get_json()
    assert by_city["meta"]["total"] == 1

    by_category = client.get("/api/places?category=hospital").get_json()
    assert by_category["meta"]["total"] == 2

    unverified = client.get("/api/places?rating=Unverified").get_json()
    assert unverified["meta"]["total"] == 2

    nearby = client.get("/api/places?lat=12.9716&lng=77.5946&radius_km=5").get_json()
    assert nearby["meta"]["nearby"] is True
    assert nearby["places"][0]["distance_km"] == 0.0

    stats = client.get("/api/stats").get_json()
    assert stats["approved_places"] == 2
    assert stats["rating_counts"]["Unverified"] == 2


def test_report_verification_updates_score(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user_token = login(client, "user@test.dev", "User@12345")
    place = create_place(client, admin_token, name="Accessible Clinic")
    detail = client.get(f"/api/places/{place['id']}").get_json()["place"]
    features = {feature["code"]: feature for feature in detail["features"]}

    ramp_report = submit_report(
        client,
        user_token,
        place["id"],
        feature_id=features["ramp"]["id"],
        status="present",
        comment="Ramp is present at the main gate and has handrails.",
    )
    assert ramp_report.status_code == 201
    report_id = ramp_report.get_json()["report"]["id"]
    assert ramp_report.get_json()["report"]["status"] == "pending"

    approved = client.post(
        f"/api/reports/{report_id}/verify",
        json={"decision": "approved", "notes": "Confirmed on site visit."},
        headers=auth(admin_token),
    )
    assert approved.status_code == 200
    assert approved.get_json()["score"]["score"] == 100.0
    assert approved.get_json()["score"]["rating"] == "Highly Accessible"

    restroom_report = submit_report(
        client,
        user_token,
        place["id"],
        feature_id=features["accessible_restroom"]["id"],
        status="absent",
        comment="No accessible restroom is available on the ground floor.",
    )
    restroom_id = restroom_report.get_json()["report"]["id"]
    result = client.post(
        f"/api/reports/{restroom_id}/verify",
        json={"decision": "approved", "notes": "Verified."},
        headers=auth(admin_token),
    )
    score = result.get_json()["score"]
    assert score["score"] == 50.0
    assert score["rating"] == "Partially Accessible"
    assert score["verified_feature_count"] == 2

    again = client.post(
        f"/api/reports/{restroom_id}/verify",
        json={"decision": "approved"},
        headers=auth(admin_token),
    )
    assert again.status_code == 409

    pending = submit_report(
        client,
        user_token,
        place["id"],
        feature_id=features["elevator"]["id"],
        status="present",
        comment="There is a lift next to the reception desk.",
    ).get_json()["report"]
    rejection = client.post(
        f"/api/reports/{pending['id']}/verify",
        json={"decision": "rejected"},
        headers=auth(admin_token),
    )
    assert rejection.status_code == 400
    rejected = client.post(
        f"/api/reports/{pending['id']}/verify",
        json={"decision": "rejected", "notes": "Lift is under maintenance."},
        headers=auth(admin_token),
    )
    assert rejected.status_code == 200
    assert rejected.get_json()["report"]["status"] == "rejected"


def test_report_validation(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user_token = login(client, "user@test.dev", "User@12345")
    place = create_place(client, admin_token, name="Validation Place")

    empty = submit_report(client, user_token, place["id"], comment="")
    assert empty.status_code == 400

    bad_status = submit_report(
        client, user_token, place["id"], feature_id=1, status="maybe", comment="Test comment"
    )
    assert bad_status.status_code == 400

    short = submit_report(client, user_token, place["id"], comment="bad")
    assert short.status_code == 400


def test_reviews(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user_token = login(client, "user@test.dev", "User@12345")
    place = create_place(client, admin_token, name="Reviewable Place")

    created = client.post(
        f"/api/places/{place['id']}/reviews",
        json={"rating": 4, "comment": "Helpful staff and a calm waiting area."},
        headers=auth(user_token),
    )
    assert created.status_code == 201
    duplicate = client.post(
        f"/api/places/{place['id']}/reviews",
        json={"rating": 5, "comment": "Second attempt at reviewing the same place."},
        headers=auth(user_token),
    )
    assert duplicate.status_code == 409

    listing = client.get(f"/api/places/{place['id']}/reviews").get_json()
    assert listing["count"] == 1
    assert listing["average_experience_rating"] == 4.0


def test_image_upload_and_ai_analysis(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user_token = login(client, "user@test.dev", "User@12345")
    place = create_place(client, admin_token, name="Photo Test Place")

    response = submit_report(
        client,
        user_token,
        place["id"],
        feature_id=1,
        status="present",
        comment="Photo of the entrance ramp for verification.",
        photo=True,
        analyze=True,
    )
    assert response.status_code == 201
    payload = response.get_json()
    analysis = payload["ai_analysis"]
    assert analysis is not None
    assert analysis["requires_human_verification"] is True
    assert "human" in analysis["disclaimer"].lower()
    assert "quality" in analysis
    report_id = payload["report"]["id"]

    public_images = client.get(f"/api/places/{place['id']}/images").get_json()["images"]
    assert public_images == []

    owner_images = client.get(
        f"/api/places/{place['id']}/images", headers=auth(user_token)
    ).get_json()["images"]
    assert len(owner_images) == 1
    assert owner_images[0]["ai_analysis"]["requires_human_verification"] is True

    client.post(
        f"/api/reports/{report_id}/verify",
        json={"decision": "approved", "notes": "Verified."},
        headers=auth(admin_token),
    )
    public_images = client.get(f"/api/places/{place['id']}/images").get_json()["images"]
    assert len(public_images) == 1

    invalid = client.post(
        f"/api/places/{place['id']}/reports",
        data={"comment": "Testing an invalid upload.", "photo": (BytesIO(b"not-an-image"), "bad.png")},
        headers=auth(user_token),
        content_type="multipart/form-data",
    )
    assert invalid.status_code == 400


def test_admin_user_management(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    users = client.get("/api/admin/users", headers=auth(admin_token)).get_json()
    assert users["meta"]["total"] == 2

    admin_self = client.patch(
        "/api/admin/users/1", json={"is_active": False}, headers=auth(admin_token)
    )
    assert admin_self.status_code == 400

    deactivated = client.patch(
        "/api/admin/users/2", json={"is_active": False}, headers=auth(admin_token)
    )
    assert deactivated.status_code == 200
    assert deactivated.get_json()["user"]["is_active"] is False
    blocked = client.post(
        "/api/auth/login", json={"email": "user@test.dev", "password": "User@12345"}
    )
    assert blocked.status_code == 403


def test_admin_stats_and_analytics(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    stats = client.get("/api/admin/stats", headers=auth(admin_token)).get_json()
    assert stats["total_users"] == 2
    assert stats["categories"] == 1
    assert set(stats["rating_distribution"]) == {
        "Highly Accessible",
        "Partially Accessible",
        "Not Accessible",
        "Unverified",
    }

    analytics = client.get("/api/admin/analytics", headers=auth(admin_token))
    assert analytics.status_code == 200
    payload = analytics.get_json()
    assert "by_category" in payload
    assert "reports_by_status" in payload
    assert "top_places" in payload
