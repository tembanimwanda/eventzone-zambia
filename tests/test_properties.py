"""
test_properties.py — Hypothesis property-based tests for Smart Lodge Booking System.
Each test is tagged: # Feature: smart-lodge-booking-system, Property <N>: <text>
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bcrypt
import jwt as pyjwt
import pytest
from datetime import date, timedelta

from hypothesis import given, settings, assume, HealthCheck
import hypothesis.strategies as st

from app import create_app
from db import db as _db
from bookings import calculate_total_price, has_overlap
from models import User, Booking, Room


# ── Shared app/client helpers ─────────────────────────────────────────────

@pytest.fixture(autouse=True)
def fresh_app(request):
    """Give every test a clean in-memory database."""
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "JWT_SECRET_KEY": "test-secret-key-that-is-32-bytes!!",
    })
    ctx = app.app_context()
    ctx.push()
    _db.create_all()
    request.addfinalizer(lambda: (ctx.pop(),))
    request.addfinalizer(lambda: (_db.session.remove(), _db.drop_all()))
    request.node._app = app
    return app


def get_client(request):
    return request.node._app.test_client()


# ─────────────────────────────────────────────────────────────────────────
# Feature: smart-lodge-booking-system, Property 1: Password hashing round-trip
# ─────────────────────────────────────────────────────────────────────────

@given(password=st.text(min_size=8, max_size=64))
@settings(max_examples=100, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_password_hashing_round_trip(password, fresh_app):
    """Stored hash must differ from plaintext and verify correctly."""
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    assert hashed != password.encode("utf-8")
    assert bcrypt.checkpw(password.encode("utf-8"), hashed) is True


# ─────────────────────────────────────────────────────────────────────────
# Feature: smart-lodge-booking-system, Property 2: Duplicate email registration is rejected
# ─────────────────────────────────────────────────────────────────────────

@given(
    name=st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=("Lu","Ll","Nd","Zs"))),
    password=st.text(min_size=8, max_size=64),
)
@settings(max_examples=50, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_duplicate_email_rejected(name, password, fresh_app):
    """Second registration with same email must fail; user count must not increase."""
    client = fresh_app.test_client()
    email  = "dup@example.com"
    client.post("/api/auth/register", json={"full_name": name, "email": email, "password": password})
    mid_count = User.query.count()
    res = client.post("/api/auth/register", json={"full_name": name, "email": email, "password": password})
    assert res.status_code in (400, 409)
    assert User.query.count() == mid_count


# ─────────────────────────────────────────────────────────────────────────
# Feature: smart-lodge-booking-system, Property 3: Short password registration is rejected
# ─────────────────────────────────────────────────────────────────────────

@given(password=st.text(min_size=1, max_size=7))
@settings(max_examples=100, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_short_password_rejected(password, fresh_app):
    """Password < 8 chars must return 400 and not insert a user row."""
    client = fresh_app.test_client()
    before = User.query.count()
    res = client.post("/api/auth/register", json={
        "full_name": "Test", "email": "short@test.com", "password": password,
    })
    assert res.status_code == 400
    assert User.query.count() == before


# ─────────────────────────────────────────────────────────────────────────
# Feature: smart-lodge-booking-system, Property 4: Valid registration creates a user record
# ─────────────────────────────────────────────────────────────────────────

@given(
    name=st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=("Lu","Ll","Zs"))),
    password=st.text(min_size=8, max_size=64),
)
@settings(max_examples=50, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_valid_registration_creates_user(name, password, fresh_app):
    """Valid registration must return 201 and create a user row with the submitted email."""
    client = fresh_app.test_client()
    email  = "valid@example.com"
    # Ensure clean state
    User.query.filter_by(email=email).delete()
    _db.session.commit()

    res = client.post("/api/auth/register", json={
        "full_name": name.strip() or "User", "email": email, "password": password,
    })
    assert res.status_code == 201
    assert User.query.filter_by(email=email).first() is not None


# ─────────────────────────────────────────────────────────────────────────
# Feature: smart-lodge-booking-system, Property 5: JWT login round-trip
# ─────────────────────────────────────────────────────────────────────────

@given(password=st.text(min_size=8, max_size=64))
@settings(max_examples=50, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_jwt_login_round_trip(password, fresh_app):
    """Login with correct credentials must return a JWT containing correct user_id and role."""
    client = fresh_app.test_client()
    email  = "jwt@test.com"
    User.query.filter_by(email=email).delete()
    _db.session.commit()

    client.post("/api/auth/register", json={"full_name": "JWT User", "email": email, "password": password})
    user = User.query.filter_by(email=email).first()

    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    token   = res.get_json()["data"]["token"]
    payload = pyjwt.decode(token, "test-secret-key-that-is-32-bytes!!", algorithms=["HS256"])
    assert payload["user_id"] == user.id
    assert payload["role"]    == user.role


# ─────────────────────────────────────────────────────────────────────────
# Feature: smart-lodge-booking-system, Property 6: Invalid credentials are rejected
# ─────────────────────────────────────────────────────────────────────────

@given(wrong_password=st.text(min_size=1, max_size=64))
@settings(max_examples=50, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_invalid_credentials_rejected(wrong_password, fresh_app):
    """Login with wrong password must return 401 and no token."""
    assume(wrong_password != "Password123")
    client = fresh_app.test_client()
    email  = "creds@test.com"
    User.query.filter_by(email=email).delete()
    _db.session.commit()
    client.post("/api/auth/register", json={"full_name": "Creds", "email": email, "password": "Password123"})

    res = client.post("/api/auth/login", json={"email": email, "password": wrong_password})
    assert res.status_code == 401
    assert res.get_json().get("data") is None or "token" not in (res.get_json().get("data") or {})


# ─────────────────────────────────────────────────────────────────────────
# Feature: smart-lodge-booking-system, Property 7: Protected endpoints reject missing or invalid JWTs
# ─────────────────────────────────────────────────────────────────────────

@given(token=st.one_of(st.just(""), st.text(min_size=1, max_size=50)))
@settings(max_examples=50, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_protected_endpoints_reject_bad_jwt(token, fresh_app):
    """Malformed or missing JWT must return 401 on protected endpoints."""
    client  = fresh_app.test_client()
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    for url in ["/api/bookings/my", "/api/admin/stats"]:
        res = client.get(url, headers=headers)
        assert res.status_code in (401, 403)


# ─────────────────────────────────────────────────────────────────────────
# Feature: smart-lodge-booking-system, Property 8: Room search returns only available rooms
# ─────────────────────────────────────────────────────────────────────────

@given(
    check_in=st.dates(min_value=date(2027, 1, 1), max_value=date(2027, 6, 1)),
    nights=st.integers(min_value=1, max_value=30),
)
@settings(max_examples=30, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_room_search_returns_only_available(check_in, nights, fresh_app):
    """A room with a confirmed booking must not appear in overlapping search results."""
    client    = fresh_app.test_client()
    check_out = check_in + timedelta(days=nights)

    # Register and login
    client.post("/api/auth/register", json={"full_name": "Searcher", "email": "search@test.com", "password": "Password123"})
    login_res = client.post("/api/auth/login", json={"email": "search@test.com", "password": "Password123"})
    token     = login_res.get_json()["data"]["token"]
    headers   = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    # Get first room
    rooms_res = client.get("/api/rooms")
    rooms     = rooms_res.get_json()["data"]
    assume(len(rooms) > 0)
    room_id   = rooms[0]["id"]

    # Book and confirm it
    book_res = client.post("/api/bookings", json={
        "room_id": room_id, "check_in_date": check_in.isoformat(),
        "check_out_date": check_out.isoformat(), "num_guests": 1,
    }, headers=headers)
    assume(book_res.status_code == 201)
    booking_id = book_res.get_json()["data"]["booking_id"]

    client.post("/api/payments", json={
        "booking_id": booking_id, "card_number": "1234567890123456",
        "card_expiry": "12/99", "card_cvv": "123",
    }, headers=headers)

    # Search for overlapping dates — booked room must not appear
    search_res = client.get(
        f"/api/rooms?check_in={check_in.isoformat()}&check_out={check_out.isoformat()}"
    )
    result_ids = [r["id"] for r in search_res.get_json()["data"]]
    assert room_id not in result_ids


# ─────────────────────────────────────────────────────────────────────────
# Feature: smart-lodge-booking-system, Property 9: Room results contain all required fields
# ─────────────────────────────────────────────────────────────────────────

def test_room_results_contain_required_fields(fresh_app):
    """Every room in GET /api/rooms must have the required fields."""
    client = fresh_app.test_client()
    res    = client.get("/api/rooms")
    assert res.status_code == 200
    rooms  = res.get_json()["data"]
    required = {"id", "name", "type", "price_per_night", "description", "is_active"}
    for room in rooms:
        assert required.issubset(room.keys()), f"Room missing fields: {required - room.keys()}"


# ─────────────────────────────────────────────────────────────────────────
# Feature: smart-lodge-booking-system, Property 10: Invalid date order rejected at booking time
# ─────────────────────────────────────────────────────────────────────────

@given(
    check_in=st.dates(min_value=date(2027, 1, 1), max_value=date(2027, 12, 1)),
    delta=st.integers(min_value=0, max_value=30),
)
@settings(max_examples=50, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_invalid_date_order_rejected(check_in, delta, fresh_app):
    """check_out <= check_in must return 400 and not insert a booking row."""
    client    = fresh_app.test_client()
    check_out = check_in - timedelta(days=delta)

    client.post("/api/auth/register", json={"full_name": "DateTest", "email": "date@test.com", "password": "Password123"})
    login_res = client.post("/api/auth/login", json={"email": "date@test.com", "password": "Password123"})
    token     = login_res.get_json()["data"]["token"]
    headers   = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    before = Booking.query.count()
    res = client.post("/api/bookings", json={
        "room_id": 1, "check_in_date": check_in.isoformat(),
        "check_out_date": check_out.isoformat(), "num_guests": 1,
    }, headers=headers)
    assert res.status_code == 400
    assert Booking.query.count() == before


# ─────────────────────────────────────────────────────────────────────────
# Feature: smart-lodge-booking-system, Property 11: Overlap detection prevents double-booking
# ─────────────────────────────────────────────────────────────────────────

@given(
    check_in_a=st.dates(min_value=date(2027, 1, 1), max_value=date(2027, 6, 1)),
    nights_a=st.integers(min_value=1, max_value=30),
    offset=st.integers(min_value=-10, max_value=10),
    nights_b=st.integers(min_value=1, max_value=30),
)
@settings(max_examples=50, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_overlap_detection_prevents_double_booking(check_in_a, nights_a, offset, nights_b, fresh_app):
    """A second booking overlapping an existing confirmed booking must be rejected."""
    check_out_a = check_in_a + timedelta(days=nights_a)
    check_in_b  = check_in_a + timedelta(days=offset)
    check_out_b = check_in_b + timedelta(days=nights_b)

    assume(check_in_b < check_out_a and check_out_b > check_in_a)
    assume(check_in_b < check_out_b)

    client = fresh_app.test_client()
    client.post("/api/auth/register", json={"full_name": "Overlap", "email": "overlap@test.com", "password": "Password123"})
    login_res = client.post("/api/auth/login", json={"email": "overlap@test.com", "password": "Password123"})
    token     = login_res.get_json()["data"]["token"]
    headers   = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    rooms   = client.get("/api/rooms").get_json()["data"]
    assume(len(rooms) > 0)
    room_id = rooms[0]["id"]

    # First booking
    r1 = client.post("/api/bookings", json={
        "room_id": room_id, "check_in_date": check_in_a.isoformat(),
        "check_out_date": check_out_a.isoformat(), "num_guests": 1,
    }, headers=headers)
    assume(r1.status_code == 201)

    # Second overlapping booking must fail
    r2 = client.post("/api/bookings", json={
        "room_id": room_id, "check_in_date": check_in_b.isoformat(),
        "check_out_date": check_out_b.isoformat(), "num_guests": 1,
    }, headers=headers)
    assert r2.status_code in (400, 409)


# ─────────────────────────────────────────────────────────────────────────
# Feature: smart-lodge-booking-system, Property 12: Total price calculation invariant
# ─────────────────────────────────────────────────────────────────────────

@given(
    price=st.floats(min_value=1.0, max_value=10000.0, allow_nan=False, allow_infinity=False),
    nights=st.integers(min_value=1, max_value=365),
)
@settings(max_examples=100)
def test_total_price_invariant(price, nights):
    """calculate_total_price must equal price * nights within 0.001 tolerance."""
    total = calculate_total_price(price, nights)
    assert abs(total - price * nights) < 0.001


# ─────────────────────────────────────────────────────────────────────────
# Feature: smart-lodge-booking-system, Property 13: Valid payment confirms the booking
# ─────────────────────────────────────────────────────────────────────────

@given(card=st.from_regex(r"\d{16}", fullmatch=True))
@settings(max_examples=30, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_valid_payment_confirms_booking(card, fresh_app):
    """Valid card details must set Payment status=completed and Booking status=confirmed."""
    client = fresh_app.test_client()
    client.post("/api/auth/register", json={"full_name": "Payer", "email": "pay@test.com", "password": "Password123"})
    login_res = client.post("/api/auth/login", json={"email": "pay@test.com", "password": "Password123"})
    token     = login_res.get_json()["data"]["token"]
    headers   = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    rooms   = client.get("/api/rooms").get_json()["data"]
    assume(len(rooms) > 0)
    room_id = rooms[0]["id"]

    book_res = client.post("/api/bookings", json={
        "room_id": room_id, "check_in_date": "2028-01-10",
        "check_out_date": "2028-01-12", "num_guests": 1,
    }, headers=headers)
    assume(book_res.status_code == 201)
    booking_id = book_res.get_json()["data"]["booking_id"]

    pay_res = client.post("/api/payments", json={
        "booking_id": booking_id, "card_number": card,
        "card_expiry": "12/99", "card_cvv": "123",
    }, headers=headers)
    assert pay_res.status_code == 200
    assert pay_res.get_json()["data"]["status"] == "confirmed"


# ─────────────────────────────────────────────────────────────────────────
# Feature: smart-lodge-booking-system, Property 14: Invalid card fields rejected without side effects
# ─────────────────────────────────────────────────────────────────────────

@given(bad_card=st.text(min_size=1, max_size=15, alphabet="0123456789"))
@settings(max_examples=50, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_invalid_card_rejected_no_side_effects(bad_card, fresh_app):
    """Card number != 16 digits must return 400 and not insert a Payment row."""
    assume(len(bad_card) != 16)
    from models import Payment
    client = fresh_app.test_client()
    client.post("/api/auth/register", json={"full_name": "BadCard", "email": "badcard@test.com", "password": "Password123"})
    login_res = client.post("/api/auth/login", json={"email": "badcard@test.com", "password": "Password123"})
    token     = login_res.get_json()["data"]["token"]
    headers   = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    rooms   = client.get("/api/rooms").get_json()["data"]
    assume(len(rooms) > 0)
    room_id = rooms[0]["id"]

    book_res = client.post("/api/bookings", json={
        "room_id": room_id, "check_in_date": "2028-02-10",
        "check_out_date": "2028-02-12", "num_guests": 1,
    }, headers=headers)
    assume(book_res.status_code == 201)
    booking_id = book_res.get_json()["data"]["booking_id"]

    before = Payment.query.count()
    res = client.post("/api/payments", json={
        "booking_id": booking_id, "card_number": bad_card,
        "card_expiry": "12/99", "card_cvv": "123",
    }, headers=headers)
    assert res.status_code == 400
    assert Payment.query.count() == before
    booking = Booking.query.get(booking_id)
    assert booking.status == "pending"


# ─────────────────────────────────────────────────────────────────────────
# Feature: smart-lodge-booking-system, Property 15: Cancellation releases room availability
# ─────────────────────────────────────────────────────────────────────────

def test_cancellation_releases_availability(fresh_app):
    """After cancelling a booking, the same room/dates must be bookable again."""
    client = fresh_app.test_client()
    client.post("/api/auth/register", json={"full_name": "Cancel", "email": "cancel@test.com", "password": "Password123"})
    login_res = client.post("/api/auth/login", json={"email": "cancel@test.com", "password": "Password123"})
    token     = login_res.get_json()["data"]["token"]
    headers   = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    rooms   = client.get("/api/rooms").get_json()["data"]
    room_id = rooms[0]["id"]

    # Book
    r1 = client.post("/api/bookings", json={
        "room_id": room_id, "check_in_date": "2028-03-10",
        "check_out_date": "2028-03-12", "num_guests": 1,
    }, headers=headers)
    assert r1.status_code == 201
    booking_id = r1.get_json()["data"]["booking_id"]

    # Cancel
    rc = client.put(f"/api/bookings/{booking_id}/cancel", headers=headers)
    assert rc.status_code == 200

    # Book same dates again — must succeed
    r2 = client.post("/api/bookings", json={
        "room_id": room_id, "check_in_date": "2028-03-10",
        "check_out_date": "2028-03-12", "num_guests": 1,
    }, headers=headers)
    assert r2.status_code == 201


# ─────────────────────────────────────────────────────────────────────────
# Feature: smart-lodge-booking-system, Property 16: My bookings returns only the requesting user's bookings
# ─────────────────────────────────────────────────────────────────────────

def test_my_bookings_isolation(fresh_app):
    """GET /api/bookings/my must return only the authenticated user's bookings."""
    client = fresh_app.test_client()

    for i, email in enumerate(["userA@test.com", "userB@test.com"]):
        client.post("/api/auth/register", json={"full_name": f"User{i}", "email": email, "password": "Password123"})

    def get_token(email):
        res = client.post("/api/auth/login", json={"email": email, "password": "Password123"})
        return res.get_json()["data"]["token"]

    token_a = get_token("userA@test.com")
    token_b = get_token("userB@test.com")
    hdrs_a  = {"Authorization": f"Bearer {token_a}", "Content-Type": "application/json"}
    hdrs_b  = {"Authorization": f"Bearer {token_b}", "Content-Type": "application/json"}

    rooms   = client.get("/api/rooms").get_json()["data"]
    room_id = rooms[0]["id"]

    # User A books
    client.post("/api/bookings", json={
        "room_id": room_id, "check_in_date": "2028-04-01",
        "check_out_date": "2028-04-03", "num_guests": 1,
    }, headers=hdrs_a)

    # User B books different dates
    client.post("/api/bookings", json={
        "room_id": room_id, "check_in_date": "2028-05-01",
        "check_out_date": "2028-05-03", "num_guests": 1,
    }, headers=hdrs_b)

    res_a = client.get("/api/bookings/my", headers=hdrs_a)
    user_a = User.query.filter_by(email="userA@test.com").first()
    for b in res_a.get_json()["data"]:
        assert b["user_id"] == user_a.id


# ─────────────────────────────────────────────────────────────────────────
# Feature: smart-lodge-booking-system, Property 17: Bookings returned in descending check-in order
# ─────────────────────────────────────────────────────────────────────────

def test_bookings_sorted_descending(fresh_app):
    """GET /api/bookings/my must return bookings sorted by check_in_date DESC."""
    client = fresh_app.test_client()
    client.post("/api/auth/register", json={"full_name": "Sorter", "email": "sort@test.com", "password": "Password123"})
    login_res = client.post("/api/auth/login", json={"email": "sort@test.com", "password": "Password123"})
    token     = login_res.get_json()["data"]["token"]
    headers   = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    rooms   = client.get("/api/rooms").get_json()["data"]
    room_id = rooms[0]["id"]

    date_pairs = [
        ("2028-06-01", "2028-06-03"),
        ("2028-07-10", "2028-07-12"),
        ("2028-08-05", "2028-08-07"),
    ]
    for ci, co in date_pairs:
        client.post("/api/bookings", json={
            "room_id": room_id, "check_in_date": ci,
            "check_out_date": co, "num_guests": 1,
        }, headers=headers)
        # Cancel so next booking can use same room
        bids = client.get("/api/bookings/my", headers=headers).get_json()["data"]
        if bids:
            client.put(f"/api/bookings/{bids[0]['id']}/cancel", headers=headers)

    # Re-book without cancelling to have multiple active bookings
    for ci, co in date_pairs:
        client.post("/api/bookings", json={
            "room_id": room_id, "check_in_date": ci,
            "check_out_date": co, "num_guests": 1,
        }, headers=headers)

    res    = client.get("/api/bookings/my", headers=headers)
    dates  = [b["check_in_date"] for b in res.get_json()["data"]]
    assert dates == sorted(dates, reverse=True)


# ─────────────────────────────────────────────────────────────────────────
# Feature: smart-lodge-booking-system, Property 18: Non-admin users forbidden from admin endpoints
# ─────────────────────────────────────────────────────────────────────────

@given(endpoint=st.sampled_from(["/api/admin/bookings", "/api/admin/users", "/api/admin/stats"]))
@settings(max_examples=30, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_non_admin_forbidden_from_admin_endpoints(endpoint, fresh_app):
    """Guest JWT must receive 403 on all /api/admin/* endpoints."""
    client = fresh_app.test_client()
    email  = "guest403@test.com"
    User.query.filter_by(email=email).delete()
    _db.session.commit()
    client.post("/api/auth/register", json={"full_name": "Guest", "email": email, "password": "Password123"})
    login_res = client.post("/api/auth/login", json={"email": email, "password": "Password123"})
    token     = login_res.get_json()["data"]["token"]
    headers   = {"Authorization": f"Bearer {token}"}

    res = client.get(endpoint, headers=headers)
    assert res.status_code == 403
