from support import auth, create_place, login, submit_report

from app.extensions import db
from app.models import Admin, User


def test_promote_and_demote_user(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user_token = login(client, "user@test.dev", "User@12345")

    promoted = client.patch(
        "/api/admin/users/2", json={"role": "admin"}, headers=auth(admin_token)
    )
    assert promoted.status_code == 200
    assert promoted.get_json()["user"]["admin"] is True
    assert Admin.query.filter_by(user_id=2).first() is not None
    assert client.get("/api/admin/stats", headers=auth(user_token)).status_code == 200

    demoted = client.patch(
        "/api/admin/users/2", json={"role": "user"}, headers=auth(admin_token)
    )
    assert demoted.status_code == 200
    assert demoted.get_json()["user"]["admin"] is False
    assert Admin.query.filter_by(user_id=2).first() is None
    assert client.get("/api/admin/stats", headers=auth(user_token)).status_code == 403


def test_admin_user_update_validation(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    headers = auth(admin_token)

    assert (
        client.patch("/api/admin/users/9999", json={"role": "admin"}, headers=headers).status_code
        == 404
    )
    assert (
        client.patch("/api/admin/users/2", json={"role": "superuser"}, headers=headers).status_code
        == 400
    )
    assert (
        client.patch("/api/admin/users/1", json={"role": "user"}, headers=headers).status_code
        == 400
    )
    assert (
        client.patch("/api/admin/users/1", json={"is_active": False}, headers=headers).status_code
        == 400
    )


def test_admin_deactivate_and_reactivate_user(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    headers = auth(admin_token)

    deactivated = client.patch("/api/admin/users/2", json={"is_active": "off"}, headers=headers)
    assert deactivated.status_code == 200
    assert deactivated.get_json()["user"]["is_active"] is False

    blocked = client.post(
        "/api/auth/login", json={"email": "user@test.dev", "password": "User@12345"}
    )
    assert blocked.status_code == 403

    reactivated = client.patch("/api/admin/users/2", json={"is_active": True}, headers=headers)
    assert reactivated.status_code == 200
    assert reactivated.get_json()["user"]["is_active"] is True

    allowed = client.post(
        "/api/auth/login", json={"email": "user@test.dev", "password": "User@12345"}
    )
    assert allowed.status_code == 200


def test_admin_list_users_search_and_meta(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    headers = auth(admin_token)

    all_users = client.get("/api/admin/users", headers=headers).get_json()
    assert all_users["meta"]["total"] == 2
    assert set(all_users["meta"]) == {"page", "per_page", "total", "pages"}

    by_name = client.get("/api/admin/users?q=regular", headers=headers).get_json()
    assert by_name["meta"]["total"] == 1
    assert by_name["users"][0]["email"] == "user@test.dev"

    by_email = client.get("/api/admin/users?q=ADMIN@TEST.DEV", headers=headers).get_json()
    assert by_email["meta"]["total"] == 1
    assert by_email["users"][0]["admin"] is True

    assert client.get("/api/admin/users", headers=auth(login(client, "user@test.dev", "User@12345"))).status_code == 403


def test_admin_list_places_filters_and_search(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user_token = login(client, "user@test.dev", "User@12345")
    headers = auth(admin_token)

    approved = create_place(client, admin_token, name="Sunrise Hospital")
    pending = create_place(client, user_token, name="Hidden Library")

    all_places = client.get("/api/admin/places", headers=headers).get_json()
    assert all_places["meta"]["total"] == 2

    pending_only = client.get("/api/admin/places?status=pending", headers=headers).get_json()
    assert pending_only["meta"]["total"] == 1
    assert pending_only["places"][0]["id"] == pending["id"]
    assert pending_only["places"][0]["pending_reports"] == 0

    approved_only = client.get("/api/admin/places?status=approved", headers=headers).get_json()
    assert approved_only["meta"]["total"] == 1
    assert approved_only["places"][0]["id"] == approved["id"]

    by_name = client.get("/api/admin/places?q=Sunrise", headers=headers).get_json()
    assert by_name["meta"]["total"] == 1

    assert client.get("/api/admin/places", headers=auth(user_token)).status_code == 403


def test_admin_analytics_reflects_data(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user_token = login(client, "user@test.dev", "User@12345")
    place = create_place(client, admin_token, name="Analytics Hospital")

    client.post(
        f"/api/places/{place['id']}/reviews",
        json={"rating": 3, "comment": "Average experience overall."},
        headers=auth(user_token),
    )
    report = submit_report(
        client, user_token, place["id"], feature_id=1, status="present", comment="Ramp present."
    ).get_json()["report"]
    client.post(
        f"/api/reports/{report['id']}/verify",
        json={"decision": "approved", "notes": "Verified."},
        headers=auth(admin_token),
    )

    analytics = client.get("/api/admin/analytics", headers=auth(admin_token)).get_json()
    assert analytics["reports_by_status"]["approved"] == 1
    assert analytics["rating_distribution"]["Highly Accessible"] == 1
    assert analytics["reviews_by_rating"]["3"] == 1
    assert any(item["id"] == place["id"] for item in analytics["top_places"])

    hospital = next(
        item for item in analytics["by_category"] if item["category"] == "Hospital"
    )
    assert hospital["places"] == 1
    assert hospital["average_score"] == 100.0


def test_admin_stats_counts(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    stats = client.get("/api/admin/stats", headers=auth(admin_token)).get_json()
    assert stats["total_users"] == 2
    assert stats["total_places"] == 0
    assert stats["total_reports"] == 0
    assert stats["uploaded_images"] == 0
    assert set(stats["rating_distribution"]) == {
        "Highly Accessible",
        "Partially Accessible",
        "Not Accessible",
        "Unverified",
    }

    user = db.session.get(User, 2)
    assert user is not None
    assert user.is_admin is False
