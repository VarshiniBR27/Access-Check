from support import auth, login


def test_auth_index(client):
    response = client.get("/api/auth/")
    assert response.status_code == 200
    assert "authentication" in response.get_json()["message"].lower()


def test_register_reports_missing_fields(client):
    response = client.post("/api/auth/register", json={"name": "Only Name"})
    assert response.status_code == 400
    details = response.get_json()["details"]
    assert set(details) == {"email", "password"}


def test_register_rejects_invalid_input(client):
    cases = [
        {"name": "A", "email": "valid@test.dev", "password": "Strong1234"},
        {"name": "Valid Name", "email": "not-an-email", "password": "Strong1234"},
        {"name": "Valid Name", "email": "valid2@test.dev", "password": "short1"},
        {"name": "Valid Name", "email": "valid3@test.dev", "password": "lettersonly"},
    ]
    for payload in cases:
        response = client.post("/api/auth/register", json=payload)
        assert response.status_code == 400, payload


def test_register_duplicate_email_is_case_insensitive(client):
    response = client.post(
        "/api/auth/register",
        json={"name": "Copy Cat", "email": "USER@TEST.DEV", "password": "Strong1234"},
    )
    assert response.status_code == 409


def test_login_requires_fields(client):
    response = client.post("/api/auth/login", json={"email": "user@test.dev"})
    assert response.status_code == 400
    assert "password" in response.get_json()["details"]


def test_login_is_case_insensitive_for_email(client):
    response = client.post(
        "/api/auth/login", json={"email": "  USER@TEST.DEV ", "password": "User@12345"}
    )
    assert response.status_code == 200
    assert response.get_json()["user"]["email"] == "user@test.dev"


def test_update_profile_validation(client):
    token = login(client, "user@test.dev", "User@12345")

    short_name = client.patch("/api/auth/me", json={"name": "A"}, headers=auth(token))
    assert short_name.status_code == 400

    long_bio = client.patch(
        "/api/auth/me", json={"bio": "x" * 301}, headers=auth(token)
    )
    assert long_bio.status_code == 400

    wrong_password = client.patch(
        "/api/auth/me",
        json={"current_password": "wrong", "new_password": "EvenStronger123"},
        headers=auth(token),
    )
    assert wrong_password.status_code == 400

    weak_password = client.patch(
        "/api/auth/me",
        json={"current_password": "User@12345", "new_password": "short"},
        headers=auth(token),
    )
    assert weak_password.status_code == 400


def test_update_profile_clears_bio(client):
    token = login(client, "user@test.dev", "User@12345")
    client.patch("/api/auth/me", json={"bio": "Wheelchair user."}, headers=auth(token))
    cleared = client.patch("/api/auth/me", json={"bio": "   "}, headers=auth(token))
    assert cleared.status_code == 200
    assert cleared.get_json()["user"]["bio"] is None


def test_invalid_token_is_rejected(client):
    response = client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-token"})
    assert response.status_code in {401, 422}
