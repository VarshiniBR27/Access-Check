import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from support import create_test_app

from app.extensions import db
from app.security.guards import auth_limiter, sos_limiter, write_limiter


@pytest.fixture(autouse=True)
def reset_rate_limiters():
    auth_limiter.reset()
    sos_limiter.reset()
    write_limiter.reset()


@pytest.fixture()
def app(tmp_path):
    application = create_test_app(tmp_path)
    ctx = application.app_context()
    ctx.push()
    yield application
    db.session.remove()
    db.drop_all()
    ctx.pop()


@pytest.fixture()
def client(app):
    return app.test_client()
