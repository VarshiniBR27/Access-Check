from io import BytesIO

from PIL import Image

from app import create_app
from app.extensions import db
from app.models import Admin, Category, Feature, User

FEATURES = [
    ("ramp", "Wheelchair ramp", 12),
    ("accessible_entrance", "Wheelchair-accessible entrance", 12),
    ("elevator", "Elevator or lift", 12),
    ("accessible_restroom", "Accessible restroom", 12),
    ("tactile_flooring", "Tactile flooring", 8),
    ("braille_signage", "Braille signboards", 8),
    ("reserved_parking", "Reserved parking", 8),
    ("accessible_pathway", "Accessible pathway", 12),
    ("handrails", "Handrails", 8),
    ("wheelchair_facilities", "Wheelchair-friendly facilities", 8),
]

TEST_SECRET = "test-secret-key-that-is-at-least-32-bytes-long"


def create_test_app(tmp_path):
    database_uri = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    application = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": database_uri,
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "JWT_SECRET_KEY": TEST_SECRET,
            "SECRET_KEY": TEST_SECRET,
        }
    )
    with application.app_context():
        admin = User(name="Admin", email="admin@test.dev", role="admin")
        admin.set_password("Admin@12345")
        user = User(name="Regular User", email="user@test.dev", role="user")
        user.set_password("User@12345")
        db.session.add_all([admin, user])
        db.session.flush()
        db.session.add(Admin(user_id=admin.id))
        db.session.add(
            Category(name="Hospital", slug="hospital", description="Hospitals and clinics")
        )
        for order, (code, label, weight) in enumerate(FEATURES, start=1):
            db.session.add(
                Feature(code=code, label=label, weight=weight, sort_order=order)
            )
        db.session.commit()
    return application


def login(client, email, password):
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.get_json()
    return response.get_json()["access_token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def create_place(client, token, **overrides):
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
    response = client.post("/api/places", json=payload, headers=auth(token))
    assert response.status_code == 201, response.get_json()
    return response.get_json()["place"]


def make_image_bytes(fmt="PNG", size=(640, 480), color=(180, 200, 190)):
    buffer = BytesIO()
    Image.new("RGB", size, color).save(buffer, fmt)
    buffer.seek(0)
    return buffer


def submit_report(
    client,
    token,
    place_id,
    feature_id=None,
    status=None,
    comment="",
    photo=False,
    analyze=False,
):
    data = {"comment": comment}
    if feature_id:
        data["feature_id"] = str(feature_id)
    if status:
        data["observed_status"] = status
    if photo:
        data["photo"] = (make_image_bytes(), "evidence.png")
    if analyze:
        data["analyze_ai"] = "true"
    return client.post(
        f"/api/places/{place_id}/reports",
        data=data,
        headers=auth(token),
        content_type="multipart/form-data",
    )
