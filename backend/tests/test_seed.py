import pytest
from support import TEST_SECRET

from app import create_app
from app.extensions import db
from app.models import Category, Feature, Place, User
from app.seed import (
    ADMIN_EMAIL,
    ADMIN_PASSWORD,
    CATEGORY_DATA,
    DEMO_PASSWORD,
    FEATURE_DATA,
    PLACES,
    seed_database,
)


@pytest.fixture()
def seeded_app(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'seed.db').as_posix()}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "JWT_SECRET_KEY": TEST_SECRET,
            "SECRET_KEY": TEST_SECRET,
        }
    )
    ctx = application.app_context()
    ctx.push()
    yield application
    db.session.remove()
    db.drop_all()
    ctx.pop()


def test_seed_creates_demo_dataset(seeded_app):
    summary = seed_database()
    assert "Seed complete" in summary

    assert User.query.count() == 4
    assert Category.query.count() == len(CATEGORY_DATA)
    assert Feature.query.count() == len(FEATURE_DATA)
    assert Place.query.filter_by(status="approved").count() == len(PLACES)
    assert Place.query.filter_by(status="pending").count() == 1
    assert Place.query.filter_by(status="rejected").count() == 1

    admin = User.query.filter_by(email=ADMIN_EMAIL).one()
    assert admin.is_admin is True
    assert admin.check_password(ADMIN_PASSWORD)

    demo = User.query.filter_by(email="demo@accesscheck.dev").one()
    assert demo.check_password(DEMO_PASSWORD)

    scored = [
        place
        for place in Place.query.filter_by(status="approved").all()
        if place.score is not None and place.score.score is not None
    ]
    assert scored


def test_seed_is_idempotent(seeded_app):
    seed_database()
    second_summary = seed_database()
    assert "skipped" in second_summary.lower()
    assert User.query.count() == 4
    assert Place.query.filter_by(status="approved").count() == len(PLACES)
