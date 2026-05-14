"""
conftest.py — pytest fixtures for EventZone tests.
"""
import sys
import os
import pytest

# Ensure the workspace root is on the path so imports work
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from db import db as _db


# ── App fixture ───────────────────────────────────────────────────────────

@pytest.fixture(scope="function")
def app():
    """Create a fresh Flask app with an in-memory SQLite database per test."""
    application = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "JWT_SECRET_KEY": "test-secret-key-that-is-32-bytes!!",
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
    })
    yield application


# ── Client fixture ────────────────────────────────────────────────────────

@pytest.fixture(scope="function")
def client(app):
    """Return a Flask test client."""
    return app.test_client()


# ── DB session fixture ────────────────────────────────────────────────────

@pytest.fixture(scope="function")
def db_session(app):
    """Yield the db object within the app context; drop all tables after."""
    with app.app_context():
        _db.create_all()
        yield _db
        _db.session.remove()
        _db.drop_all()


# ── Auth header fixtures ──────────────────────────────────────────────────

@pytest.fixture(scope="function")
def auth_header(client):
    """Register a guest user, log in, and return the Authorization header."""
    client.post("/api/auth/register", json={
        "full_name": "Test Guest",
        "email":     "guest@test.com",
        "password":  "Password123",
    })
    res  = client.post("/api/auth/login", json={
        "email":    "guest@test.com",
        "password": "Password123",
    })
    token = res.get_json()["data"]["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="function")
def admin_header(client):
    """Log in as the seeded admin and return the Authorization header."""
    res = client.post("/api/auth/login", json={
        "email":    "admin@eventzone.com",
        "password": "Admin1234",
    })
    token = res.get_json()["data"]["token"]
    return {"Authorization": f"Bearer {token}"}
