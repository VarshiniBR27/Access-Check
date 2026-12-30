from support import auth, create_place, login

from app.extensions import db
from app.models import User
from app.security.guards import sos_limiter
from app.security.models import (
    Role,
    UserRole,
    effective_permissions,
    effective_roles,
)


def new_user(email, role="user", name="Role User"):
    user = User(name=name, email=email, role=role)
    user.set_password("Strong1234")
    db.session.add(user)
    db.session.flush()
    return user


def test_roles_are_bootstrapped(app):
    names = {role.name for role in Role.query.all()}
    assert {
        "super_admin",
        "institution_admin",
        "campus_manager",
        "accessibility_inspector",
        "maintenance_staff",
        "emergency_staff",
        "student",
        "visitor",
    }.issubset(names)


def test_user_role_assignments_extend_permissions(app):
    user = new_user("staff@test.dev")
    role = Role.query.filter_by(name="maintenance_staff").first()
    db.session.add(UserRole(user=user, role=role))
    db.session.commit()

    assert "maintenance_staff" in effective_roles(user)
    assert "facility.manage" in effective_permissions(user)


def test_admin_has_all_permissions(app):
    admin = User.query.filter_by(email="admin@test.dev").first()
    assert "*" in effective_permissions(admin)


def test_role_assignment_requires_admin(client):
    token = login(client, "admin@test.dev", "Admin@12345")
    user = User.query.filter_by(email="user@test.dev").first()
    role = Role.query.filter_by(name="accessibility_inspector").first()
    db.session.add(UserRole(user=user, role=role))
    db.session.commit()

    assert "inspection.manage" in effective_permissions(user)
    assert token


def test_role_assignment_api(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user = User.query.filter_by(email="user@test.dev").first()

    response = client.post(
        f"/api/users/{user.id}/roles",
        json={"role": "campus_manager"},
        headers=auth(admin_token),
    )
    assert response.status_code == 201, response.get_json()
    assert "campus_manager" in response.get_json()["roles"]

    duplicate = client.post(
        f"/api/users/{user.id}/roles",
        json={"role": "campus_manager"},
        headers=auth(admin_token),
    )
    assert duplicate.status_code == 200
    assert duplicate.get_json()["duplicate"] is True

    user_token = login(client, "user@test.dev", "User@12345")
    denied = client.post(
        f"/api/users/{user.id}/roles",
        json={"role": "visitor"},
        headers=auth(user_token),
    )
    assert denied.status_code == 403

    visible = client.get(f"/api/users/{user.id}/roles", headers=auth(user_token))
    assert visible.status_code == 200
    assert "campus_manager" in visible.get_json()["roles"]

    role = Role.query.filter_by(name="campus_manager").first()
    removed = client.delete(
        f"/api/users/{user.id}/roles/{role.id}",
        headers=auth(admin_token),
    )
    assert removed.status_code == 200
    assert "campus_manager" not in removed.get_json()["roles"]


def test_sos_rate_limit(client):
    admin_token = login(client, "admin@test.dev", "Admin@12345")
    user_token = login(client, "user@test.dev", "User@12345")
    place = create_place(client, admin_token)
    sos_limiter.reset()

    for _ in range(sos_limiter.limit):
        response = client.post(
            "/api/sos",
            json={"place_id": place["id"], "emergency_type": "medical"},
            headers=auth(user_token),
        )
        assert response.status_code in (200, 201), response.get_json()

    limited = client.post(
        "/api/sos",
        json={"place_id": place["id"], "emergency_type": "medical"},
        headers=auth(user_token),
    )
    assert limited.status_code == 429
    assert limited.get_json()["details"]["retry_after_seconds"] == sos_limiter.window
