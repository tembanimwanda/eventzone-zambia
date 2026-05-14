import os
import bcrypt
from datetime import date as date_type
from flask import Flask, jsonify
from flask_cors import CORS
from db import db
from utils import api_error


def create_app(test_config=None):
    """Flask application factory."""
    app = Flask(__name__)

    # ── Configuration ──────────────────────────────────────────────────────
    # On Render, set DATABASE_URL env var for PostgreSQL.
    # Falls back to SQLite for local development.
    database_url = os.environ.get("DATABASE_URL", "sqlite:///lodge.db")
    # Render uses postgres:// but SQLAlchemy needs postgresql://
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql://", 1)

    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["JWT_SECRET_KEY"] = os.environ.get(
        "JWT_SECRET_KEY", "eventzone-secret-key-change-in-production"
    )

    if test_config:
        app.config.update(test_config)

    # ── Extensions ─────────────────────────────────────────────────────────
    # Allow requests from the React frontend (Render static site or localhost)
    allowed_origins = os.environ.get(
        "ALLOWED_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")

    CORS(app, resources={r"/api/*": {"origins": allowed_origins}})
    db.init_app(app)

    app.url_map.strict_slashes = False

    # ── Blueprints ─────────────────────────────────────────────────────────
    from auth import auth_bp
    from events import events_bp
    from bookings import bookings_bp
    from payments import payments_bp
    from admin import admin_bp

    app.register_blueprint(auth_bp,     url_prefix="/api/auth")
    app.register_blueprint(events_bp,   url_prefix="/api/events")
    app.register_blueprint(bookings_bp, url_prefix="/api/bookings")
    app.register_blueprint(payments_bp, url_prefix="/api/payments")
    app.register_blueprint(admin_bp,    url_prefix="/api/admin")

    # ── Database init & seed ───────────────────────────────────────────────
    with app.app_context():
        db.create_all()
        seed_data()

    # ── Health check ───────────────────────────────────────────────────────
    @app.route("/health")
    def health():
        return jsonify({"status": "ok"})

    # ── Global error handlers ──────────────────────────────────────────────
    @app.errorhandler(404)
    def not_found(e):
        return api_error("Resource not found", 404)

    @app.errorhandler(405)
    def method_not_allowed(e):
        return api_error("Method not allowed", 405)

    @app.errorhandler(500)
    def server_error(e):
        return api_error("Internal server error", 500)

    return app


# ── Seed data ──────────────────────────────────────────────────────────────

SEED_EVENTS = [
    {
        "title": "Afrobeats Night Live",
        "category": "concert",
        "venue": "Lusaka Arena",
        "event_date": "2026-08-15",
        "event_time": "19:00",
        "ticket_price": 50.0,
        "total_tickets": 500,
        "description": "The biggest Afrobeats concert of the year.",
        "image_url": "https://images.unsplash.com/photo-1470229722913-7c0e2dbbafd3?w=800",
    },
    {
        "title": "Comedy Gala 2026",
        "category": "show",
        "venue": "Levy Mall Theatre",
        "event_date": "2026-09-20",
        "event_time": "20:00",
        "ticket_price": 35.0,
        "total_tickets": 300,
        "description": "A night of non-stop laughter with top comedians.",
        "image_url": "https://images.unsplash.com/photo-1503095396549-807759245b35?w=800",
    },
    {
        "title": "Zambia vs Tanzania — AFCON Qualifier",
        "category": "sport",
        "venue": "National Heroes Stadium",
        "event_date": "2026-10-10",
        "event_time": "15:00",
        "ticket_price": 25.0,
        "total_tickets": 1000,
        "description": "Cheer the Chipolopolo in this crucial qualifier.",
        "image_url": "https://images.unsplash.com/photo-1431324155629-1a6deb1dec8d?w=800",
    },
    {
        "title": "Jazz & Wine Evening",
        "category": "concert",
        "venue": "Radisson Blu Rooftop",
        "event_date": "2026-11-05",
        "event_time": "18:30",
        "ticket_price": 80.0,
        "total_tickets": 150,
        "description": "An intimate evening of jazz under the stars.",
        "image_url": "https://images.unsplash.com/photo-1415201364774-f6f0bb35f28f?w=800",
    },
    {
        "title": "Magic Show Spectacular",
        "category": "show",
        "venue": "Arcades Entertainment",
        "event_date": "2026-12-01",
        "event_time": "17:00",
        "ticket_price": 20.0,
        "total_tickets": 200,
        "description": "Mind-blowing illusions for the whole family.",
        "image_url": "https://images.unsplash.com/photo-1516450360452-9312f5e86fc7?w=800",
    },
]

SEED_ADMIN = {
    "full_name": "System Admin",
    "email": "admin@eventzone.com",
    "password": "Admin1234",
    "role": "admin",
}


def seed_data():
    """Insert seed events and admin account only when tables are empty."""
    from models import Event, User

    if Event.query.count() == 0:
        for e in SEED_EVENTS:
            event = Event(
                title=e["title"],
                category=e["category"],
                venue=e["venue"],
                event_date=date_type.fromisoformat(e["event_date"]),
                event_time=e["event_time"],
                ticket_price=e["ticket_price"],
                total_tickets=e["total_tickets"],
                tickets_sold=0,
                description=e.get("description", ""),
                image_url=e.get("image_url", ""),
                is_active=True,
            )
            db.session.add(event)

    if User.query.filter_by(role="admin").count() == 0:
        hashed = bcrypt.hashpw(
            SEED_ADMIN["password"].encode("utf-8"), bcrypt.gensalt()
        )
        admin = User(
            full_name=SEED_ADMIN["full_name"],
            email=SEED_ADMIN["email"],
            password_hash=hashed.decode("utf-8"),
            role=SEED_ADMIN["role"],
        )
        db.session.add(admin)

    db.session.commit()


# ── Entry point ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    application = create_app()
    port = int(os.environ.get("PORT", 5000))
    application.run(host="0.0.0.0", port=port, debug=False)
