from io import BytesIO

from support import auth, create_place, login, make_image_bytes, submit_report


def place_payload(**overrides):
    payload = {
        "name": "City General Hospital",
        "category_id": 1,
        "address": "12 Main Road",
        "city": "Bengaluru",
        "description": "A public hospital.",
        "latitude": 12.9716,
        "longitude": 77.5946,
    }
    payload.update(overrides)
    return payload


def register_user(client, email="extra@test.dev", name="Extra User"):
    response = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": "Extra@12345"},
    )
    assert response.status_code == 201, response.get_json()
    return response.get_json()["access_token"]


def test_create_place_validation(client):
    user_token = login(client, "user@test.dev", "User@12345")
    headers = auth(user_token)

    missing = client.post("/api/places", json={"name": "Only a name"}, headers=headers)
    assert missing.status_code == 400
    assert "category_id" in missing.get_json()["details"]

    invalid_cases = [
        {"name": "AB"},
        {"address": "1234"},
        {"city": "X"},
        {"description": "x" * 2001},
        {"category_id": 9999},
        {"latitude": "not-a-number"},
        {"latitude": 91},
        {"longitude": -181},
    ]
    for overrides in invalid_cases:
        response = client.post("/api/places", json=place_payload(**overrides), headers=headers)
        assert response.status_code == 400, overrides


def test_create_place_requires_authentication(client):
    response = client.post("/api/places", json=place_payload())
    assert response.status_code == 401


def test_missing_place_returns_404(client):
    assert client.get("/api/places/9999").status_code == 404


def test_pending_place_visibility(client):
    user_token = login(client, "user@test.dev", "User@12345")
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    other_token = register_user(client)

    place = create_place(client, user_token, name="Pending Library")
    assert place["status"] == "pending"

    assert client.get(f"/api/places/{place['id']}").status_code == 404
    assert (
        client.get(f"/api/places/{place['id']}", headers=auth(other_token)).status_code
        == 404
    )
    assert (
        client.get(f"/api/places/{place['id']}", headers=auth(user_token)).status_code
        == 200
    )
    admin_view = client.get(f"/api/places/{place['id']}", headers=auth(admin_token))
    assert admin_view.status_code == 200
    assert admin_view.get_json()["place"]["pending_reports"] == 0


def test_update_place_fields_and_status(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    headers = auth(admin_token)
    place = create_place(client, admin_token, name="Editable Place")

    updated = client.patch(
        f"/api/places/{place['id']}",
        json={
            "name": "Renamed Place",
            "address": "99 New Avenue",
            "city": "Mysuru",
            "description": "Updated description.",
            "latitude": 12.3,
            "longitude": 76.6,
        },
        headers=headers,
    )
    assert updated.status_code == 200
    body = updated.get_json()["place"]
    assert body["name"] == "Renamed Place"
    assert body["city"] == "Mysuru"
    assert body["latitude"] == 12.3

    approved_at = body["approved_at"]
    assert approved_at is not None

    pending = client.patch(
        f"/api/places/{place['id']}", json={"status": "pending"}, headers=headers
    )
    assert pending.status_code == 200
    assert pending.get_json()["place"]["approved_at"] is None

    rejected = client.patch(
        f"/api/places/{place['id']}",
        json={"status": "rejected", "rejection_reason": "Not a public facility."},
        headers=headers,
    )
    assert rejected.status_code == 200
    assert rejected.get_json()["place"]["rejection_reason"] == "Not a public facility."

    re_approved = client.patch(
        f"/api/places/{place['id']}", json={"status": "approved"}, headers=headers
    )
    assert re_approved.status_code == 200
    assert re_approved.get_json()["place"]["rejection_reason"] is None
    assert re_approved.get_json()["place"]["approved_at"] is not None


def test_update_place_validation(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    headers = auth(admin_token)
    place = create_place(client, admin_token, name="Validate Update Place")

    invalid_cases = [
        {"name": "AB"},
        {"address": "1234"},
        {"city": "X"},
        {"description": "x" * 2001},
        {"category_id": 9999},
        {"latitude": "not-a-number"},
        {"status": "unknown"},
    ]
    for overrides in invalid_cases:
        response = client.patch(f"/api/places/{place['id']}", json=overrides, headers=headers)
        assert response.status_code == 400, overrides

    assert (
        client.patch("/api/places/9999", json={"name": "New"}, headers=headers).status_code
        == 404
    )


def test_update_place_requires_admin(client):
    user_token = login(client, "user@test.dev", "User@12345")
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    place = create_place(client, admin_token, name="Admin Only Update")
    response = client.patch(
        f"/api/places/{place['id']}", json={"name": "Hacked"}, headers=auth(user_token)
    )
    assert response.status_code == 403


def test_category_crud(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    headers = auth(admin_token)

    created = client.post(
        "/api/categories",
        json={"name": "Public Library", "description": "Borrow books."},
        headers=headers,
    )
    assert created.status_code == 201
    category = created.get_json()["category"]
    assert category["slug"] == "public-library"

    duplicate = client.post("/api/categories", json={"name": "public library"}, headers=headers)
    assert duplicate.status_code == 409

    for invalid in ({"name": "A"}, {"name": "!!!"}):
        response = client.post("/api/categories", json=invalid, headers=headers)
        assert response.status_code == 400

    renamed = client.patch(
        f"/api/categories/{category['id']}",
        json={"name": "City Library", "description": "Updated."},
        headers=headers,
    )
    assert renamed.status_code == 200
    assert renamed.get_json()["category"]["slug"] == "city-library"

    conflict = client.patch(
        f"/api/categories/{category['id']}", json={"name": "Hospital"}, headers=headers
    )
    assert conflict.status_code == 409

    assert (
        client.patch("/api/categories/9999", json={"name": "Nope"}, headers=headers).status_code
        == 404
    )

    listing = client.get("/api/categories").get_json()["categories"]
    assert any(item["slug"] == "city-library" for item in listing)


def test_review_validation_and_deletion(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user_token = login(client, "user@test.dev", "User@12345")
    place = create_place(client, admin_token, name="Review Rules Place")

    invalid_reviews = [
        {"rating": "five", "comment": "Nice place overall."},
        {"rating": 0, "comment": "Nice place overall."},
        {"rating": 6, "comment": "Nice place overall."},
        {"rating": 4, "comment": "ab"},
        {"rating": 4, "comment": "x" * 1001},
        {"comment": "Missing rating value."},
    ]
    for payload in invalid_reviews:
        response = client.post(
            f"/api/places/{place['id']}/reviews", json=payload, headers=auth(user_token)
        )
        assert response.status_code == 400, payload

    created = client.post(
        f"/api/places/{place['id']}/reviews",
        json={"rating": 4, "comment": "Helpful staff and a calm area."},
        headers=auth(user_token),
    )
    assert created.status_code == 201
    review_id = created.get_json()["review"]["id"]

    admin_review = client.post(
        f"/api/places/{place['id']}/reviews",
        json={"rating": 5, "comment": "Admin confirms accessibility."},
        headers=auth(admin_token),
    )
    assert admin_review.status_code == 201
    admin_review_id = admin_review.get_json()["review"]["id"]

    forbidden = client.delete(f"/api/reviews/{admin_review_id}", headers=auth(user_token))
    assert forbidden.status_code == 403

    removed = client.delete(f"/api/reviews/{review_id}", headers=auth(user_token))
    assert removed.status_code == 204

    admin_removed = client.delete(
        f"/api/reviews/{admin_review_id}", headers=auth(admin_token)
    )
    assert admin_removed.status_code == 204

    assert (
        client.delete("/api/reviews/9999", headers=auth(user_token)).status_code == 404
    )


def test_reviews_hidden_for_pending_places(client):
    user_token = login(client, "user@test.dev", "User@12345")
    place = create_place(client, user_token, name="Pending Review Place")
    assert client.get(f"/api/places/{place['id']}/reviews").status_code == 404


def test_image_visibility_for_admin_and_other_users(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user_token = login(client, "user@test.dev", "User@12345")
    other_token = register_user(client, email="viewer@test.dev", name="Viewer")
    place = create_place(client, admin_token, name="Image Visibility Place")

    report = submit_report(
        client,
        user_token,
        place["id"],
        feature_id=1,
        status="present",
        comment="Photo of the ramp for review.",
        photo=True,
    )
    assert report.status_code == 201

    assert client.get(f"/api/places/{place['id']}/images").get_json()["images"] == []
    assert (
        len(
            client.get(
                f"/api/places/{place['id']}/images", headers=auth(other_token)
            ).get_json()["images"]
        )
        == 0
    )
    assert (
        len(
            client.get(
                f"/api/places/{place['id']}/images", headers=auth(admin_token)
            ).get_json()["images"]
        )
        == 1
    )
    assert (
        len(
            client.get(
                f"/api/places/{place['id']}/images", headers=auth(user_token)
            ).get_json()["images"]
        )
        == 1
    )


def test_map_places_and_category_filter(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user_token = login(client, "user@test.dev", "User@12345")
    approved = create_place(client, admin_token, name="Mapped Hospital")
    pending = create_place(client, user_token, name="Hidden Clinic")

    payload = client.get("/api/map/places").get_json()["places"]
    ids = [item["id"] for item in payload]
    assert approved["id"] in ids
    assert pending["id"] not in ids

    hospital_only = client.get("/api/map/places?category=hospital").get_json()["places"]
    assert all(item["category"] == "Hospital" for item in hospital_only)

    unknown = client.get("/api/map/places?category=does-not-exist").get_json()["places"]
    assert unknown == []


def test_public_stats_include_category_breakdown(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    create_place(client, admin_token, name="Stats Hospital")

    stats = client.get("/api/stats").get_json()
    assert stats["approved_places"] >= 1
    assert "rating_counts" in stats
    assert any(item["category"] == "Hospital" for item in stats["places_by_category"])


def test_report_validation_edge_cases(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user_token = login(client, "user@test.dev", "User@12345")
    place = create_place(client, admin_token, name="Report Validation Place")
    pending = create_place(client, user_token, name="Pending Report Place")

    on_pending = submit_report(
        client, user_token, pending["id"], feature_id=1, status="present", comment="Testing."
    )
    assert on_pending.status_code == 400

    analyze_without_photo = submit_report(
        client, user_token, place["id"], feature_id=1, status="present", comment="Testing.", analyze=True
    )
    assert analyze_without_photo.status_code == 400

    for feature_id in ("abc", 9999):
        response = submit_report(
            client, user_token, place["id"], feature_id=feature_id, status="present", comment="Testing."
        )
        assert response.status_code == 400

    no_status = submit_report(
        client, user_token, place["id"], feature_id=1, comment="Testing the ramp."
    )
    assert no_status.status_code == 400

    short_comment = submit_report(client, user_token, place["id"], comment="bad")
    assert short_comment.status_code == 400

    long_comment = submit_report(client, user_token, place["id"], comment="x" * 1001)
    assert long_comment.status_code == 400

    comment_only = submit_report(
        client, user_token, place["id"], comment="There is a broken handrail near the gate."
    )
    assert comment_only.status_code == 201
    assert comment_only.get_json()["report"]["observed_status"] is None

    feature_only = submit_report(
        client, user_token, place["id"], feature_id=1, status="present"
    )
    assert feature_only.status_code == 201
    assert "Wheelchair ramp" in feature_only.get_json()["report"]["comment"]


def test_report_rejects_unsupported_or_invalid_photos(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user_token = login(client, "user@test.dev", "User@12345")
    place = create_place(client, admin_token, name="Photo Validation Place")

    gif = client.post(
        f"/api/places/{place['id']}/reports",
        data={
            "comment": "GIF upload should be rejected.",
            "photo": (make_image_bytes("GIF"), "animation.gif"),
        },
        headers=auth(user_token),
        content_type="multipart/form-data",
    )
    assert gif.status_code == 400

    oversized = client.post(
        f"/api/places/{place['id']}/reports",
        data={
            "comment": "Oversized upload should be rejected.",
            "photo": (BytesIO(b"0" * (5 * 1024 * 1024 + 1)), "big.png"),
        },
        headers=auth(user_token),
        content_type="multipart/form-data",
    )
    assert oversized.status_code == 400

    empty = client.post(
        f"/api/places/{place['id']}/reports",
        data={
            "comment": "Empty upload should be rejected.",
            "photo": (BytesIO(b""), "empty.png"),
        },
        headers=auth(user_token),
        content_type="multipart/form-data",
    )
    assert empty.status_code == 400
