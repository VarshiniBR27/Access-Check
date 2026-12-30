from support import auth, create_place, login, submit_report


def test_my_reports_listing_and_status_filter(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user_token = login(client, "user@test.dev", "User@12345")
    place = create_place(client, admin_token, name="My Reports Place")

    first = submit_report(
        client, user_token, place["id"], feature_id=1, status="present", comment="Ramp is present."
    )
    assert first.status_code == 201
    second = submit_report(
        client, user_token, place["id"], comment="The handrail near the gate is broken."
    )
    assert second.status_code == 201

    listing = client.get("/api/reports/mine", headers=auth(user_token)).get_json()
    assert listing["meta"]["total"] == 2

    pending = client.get(
        "/api/reports/mine?status=pending", headers=auth(user_token)
    ).get_json()
    assert pending["meta"]["total"] == 2

    report_id = first.get_json()["report"]["id"]
    verified = client.post(
        f"/api/reports/{report_id}/verify",
        json={"decision": "approved"},
        headers=auth(admin_token),
    )
    assert verified.status_code == 200

    approved = client.get(
        "/api/reports/mine?status=approved", headers=auth(user_token)
    ).get_json()
    assert approved["meta"]["total"] == 1
    assert approved["reports"][0]["status"] == "approved"

    invalid_filter = client.get(
        "/api/reports/mine?status=bogus", headers=auth(user_token)
    ).get_json()
    assert invalid_filter["meta"]["total"] == 2


def test_admin_report_listing_and_permissions(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user_token = login(client, "user@test.dev", "User@12345")
    place = create_place(client, admin_token, name="Admin Reports Place")
    submit_report(
        client, user_token, place["id"], feature_id=1, status="absent", comment="No ramp at the gate."
    )

    assert client.get("/api/reports").status_code == 401
    assert client.get("/api/reports", headers=auth(user_token)).status_code == 403

    everything = client.get("/api/reports", headers=auth(admin_token)).get_json()
    assert everything["meta"]["total"] == 1

    pending = client.get(
        "/api/reports?status=pending", headers=auth(admin_token)
    ).get_json()
    assert pending["meta"]["total"] == 1

    approved = client.get(
        "/api/reports?status=approved", headers=auth(admin_token)
    ).get_json()
    assert approved["meta"]["total"] == 0


def test_verify_unknown_report_and_invalid_decision(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user_token = login(client, "user@test.dev", "User@12345")
    place = create_place(client, admin_token, name="Verify Edge Place")

    missing = client.post(
        "/api/reports/9999/verify",
        json={"decision": "approved"},
        headers=auth(admin_token),
    )
    assert missing.status_code == 404

    report = submit_report(
        client, user_token, place["id"], feature_id=1, status="present", comment="Ramp present."
    ).get_json()["report"]
    invalid = client.post(
        f"/api/reports/{report['id']}/verify",
        json={"decision": "maybe"},
        headers=auth(admin_token),
    )
    assert invalid.status_code == 400


def test_verify_comment_only_report_leaves_score_unverified(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user_token = login(client, "user@test.dev", "User@12345")
    place = create_place(client, admin_token, name="Comment Only Place")
    report = submit_report(
        client, user_token, place["id"], comment="The lift button is hard to reach."
    ).get_json()["report"]

    response = client.post(
        f"/api/reports/{report['id']}/verify",
        json={"decision": "approved", "notes": "Seen on site."},
        headers=auth(admin_token),
    )
    assert response.status_code == 200
    score = response.get_json()["score"]
    assert score["score"] is None
    assert score["rating"] == "Unverified"
    assert score["verified_feature_count"] == 0


def test_ai_analysis_failure_falls_back_gracefully(client, monkeypatch):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user_token = login(client, "user@test.dev", "User@12345")
    place = create_place(client, admin_token, name="AI Failure Place")

    def boom(*_args, **_kwargs):
        raise RuntimeError("model crashed")

    monkeypatch.setattr("app.places.analyze_image", boom)

    response = submit_report(
        client,
        user_token,
        place["id"],
        feature_id=1,
        status="present",
        comment="Photo of the ramp entrance.",
        photo=True,
        analyze=True,
    )
    assert response.status_code == 201
    analysis = response.get_json()["ai_analysis"]
    assert analysis["method"] == "unavailable"
    assert analysis["model_available"] is False
    assert analysis["requires_human_verification"] is True
    assert analysis["predictions"] == []
