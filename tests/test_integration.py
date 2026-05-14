"""
test_integration.py — End-to-end integration tests for EventZone.
All tests run against a real in-memory SQLite database.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from app import create_app
from db import db as _db


# ── Fixtures ──────────────────────────────────────────────────────────────

@pytest.fixture(scope="function")
def app():
    application = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "JWT_SECRET_KEY": "integration-test-secret-key-32bytes!",
    })
    yield application


@pytest.fixture(scope="function")
def client(app):
    with app.app_context():
        yield app.test_client()


# ── Helpers ───────────────────────────────────────────────────────────────

def register_and_login(client, email="user@int.com", password="Password123", name="Int User"):
    client.post("/api/auth/register", json={"full_name": name, "email": email, "password": password})
    res   = client.post("/api/auth/login", json={"email": email, "password": password})
    token = res.get_json()["data"]["token"]
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def admin_login(client):
    res   = client.post("/api/auth/login", json={"email": "admin@eventzone.com", "password": "Admin1234"})
    token = res.get_json()["data"]["token"]
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


# ── Test 16.1: Full guest flow — register → login → book → pay ────────────

def test_full_guest_flow(client):
    """Complete happy-path: register, login, book an event, pay by card, confirm."""
    headers = register_and_login(client)

    # Get events
    events_res = client.get("/api/events")
    assert events_res.status_code == 200
    events = events_res.get_json()["data"]
    assert len(events) > 0
    event = events[0]
    event_id = event["id"]

    # Create booking
    book_res = client.post("/api/bookings", json={
        "event_id":        event_id,
        "ticket_quantity": 2,
    }, headers=headers)
    assert book_res.status_code == 201
    booking_data = book_res.get_json()["data"]
    assert booking_data["status"] == "pending"
    assert booking_data["total_price"] == round(event["ticket_price"] * 2, 2)

    # Pay by card
    pay_res = client.post("/api/payments", json={
        "booking_id":     booking_data["booking_id"],
        "payment_method": "card",
        "card_number":    "4111111111111111",
        "card_expiry":    "12/99",
        "card_cvv":       "123",
    }, headers=headers)
    assert pay_res.status_code == 200
    pay_data = pay_res.get_json()["data"]
    assert pay_data["status"] == "confirmed"
    assert "booking_ref" in pay_data
    assert pay_data["booking_ref"].startswith("EZ-")


# ── Test 16.2: Admin access flow ──────────────────────────────────────────

def test_admin_access_flow(client):
    """Admin can access stats, bookings list, and users list."""
    headers = admin_login(client)

    # Stats
    stats_res = client.get("/api/admin/stats", headers=headers)
    assert stats_res.status_code == 200
    stats = stats_res.get_json()["data"]
    assert "total_bookings"   in stats
    assert "total_revenue"    in stats
    assert "active_events"    in stats
    assert "registered_users" in stats

    # Bookings
    bookings_res = client.get("/api/admin/bookings", headers=headers)
    assert bookings_res.status_code == 200
    bdata = bookings_res.get_json()["data"]
    assert "bookings"    in bdata
    assert "total"       in bdata
    assert "total_pages" in bdata

    # Users
    users_res = client.get("/api/admin/users", headers=headers)
    assert users_res.status_code == 200
    users = users_res.get_json()["data"]
    assert isinstance(users, list)
    # Seeded admin must be present
    emails = [u["email"] for u in users]
    assert "admin@eventzone.com" in emails


# ── Test 16.3: Auth guard integration ────────────────────────────────────

def test_auth_guard_integration(client):
    """Unauthenticated requests to protected endpoints must return 401."""
    res1 = client.get("/api/bookings/my")
    assert res1.status_code == 401

    res2 = client.post("/api/bookings", json={
        "event_id": 1, "ticket_quantity": 1,
    })
    assert res2.status_code == 401


# ── Test 16.4: Duplicate email integration ────────────────────────────────

def test_duplicate_email_integration(client):
    """Registering the same email twice must return 409 on the second attempt."""
    payload = {"full_name": "Dup User", "email": "dup@int.com", "password": "Password123"}
    r1 = client.post("/api/auth/register", json=payload)
    assert r1.status_code == 201

    r2 = client.post("/api/auth/register", json=payload)
    assert r2.status_code == 409
    assert "already registered" in r2.get_json()["message"].lower()


# ── Test 16.5: Booking cancellation integration ───────────────────────────

def test_booking_cancellation_integration(client):
    """Cancel a booking — tickets_sold decrements and same event can be rebooked."""
    headers = register_and_login(client, email="cancel@int.com")

    events  = client.get("/api/events").get_json()["data"]
    event   = events[0]
    event_id = event["id"]

    # First booking
    r1 = client.post("/api/bookings", json={
        "event_id":        event_id,
        "ticket_quantity": 2,
    }, headers=headers)
    assert r1.status_code == 201
    booking_id = r1.get_json()["data"]["booking_id"]

    # Cancel
    rc = client.put(f"/api/bookings/{booking_id}/cancel", headers=headers)
    assert rc.status_code == 200
    assert rc.get_json()["data"]["status"] == "cancelled"

    # Second booking for same event must succeed (tickets freed)
    r2 = client.post("/api/bookings", json={
        "event_id":        event_id,
        "ticket_quantity": 2,
    }, headers=headers)
    assert r2.status_code == 201


# ── Test 16.6: MTN MoMo two-step payment flow ─────────────────────────────

def test_mtn_momo_payment_flow(client):
    """MTN MoMo: step 1 returns 202 with transaction_id, step 2 confirms booking."""
    headers = register_and_login(client, email="momo@int.com")

    events   = client.get("/api/events").get_json()["data"]
    event_id = events[0]["id"]

    # Create booking
    book_res = client.post("/api/bookings", json={
        "event_id":        event_id,
        "ticket_quantity": 1,
    }, headers=headers)
    assert book_res.status_code == 201
    booking_id = book_res.get_json()["data"]["booking_id"]

    # Step 1: initiate MoMo
    momo_res = client.post("/api/payments", json={
        "booking_id":     booking_id,
        "payment_method": "mtn_momo",
        "phone_number":   "0961234567",
    }, headers=headers)
    assert momo_res.status_code == 202
    momo_data = momo_res.get_json()["data"]
    assert "transaction_id" in momo_data
    assert momo_data["transaction_id"].startswith("MTN-")

    # Step 2: confirm with PIN
    confirm_res = client.post("/api/payments/confirm", json={
        "transaction_id": momo_data["transaction_id"],
        "pin":            "1234",
    }, headers=headers)
    assert confirm_res.status_code == 200
    confirm_data = confirm_res.get_json()["data"]
    assert confirm_data["status"] == "confirmed"
    assert confirm_data["booking_ref"].startswith("EZ-")
    assert confirm_data["payment_method"] == "mtn_momo"


# ── Test 16.7: Ticket availability enforcement ────────────────────────────

def test_ticket_availability_enforcement(client):
    """Booking more tickets than available must return 409."""
    headers = register_and_login(client, email="avail@int.com")
    admin   = admin_login(client)

    # Create a small-capacity event
    create_res = client.post("/api/events", json={
        "title":         "Tiny Show",
        "category":      "show",
        "venue":         "Small Hall",
        "event_date":    "2030-01-01",
        "event_time":    "18:00",
        "ticket_price":  10.0,
        "total_tickets": 2,
        "description":   "Very limited.",
    }, headers=admin)
    assert create_res.status_code == 201
    event_id = create_res.get_json()["data"]["id"]

    # Book all 2 tickets
    r1 = client.post("/api/bookings", json={
        "event_id":        event_id,
        "ticket_quantity": 2,
    }, headers=headers)
    assert r1.status_code == 201

    # Try to book 1 more — should fail
    r2 = client.post("/api/bookings", json={
        "event_id":        event_id,
        "ticket_quantity": 1,
    }, headers=headers)
    assert r2.status_code == 409
