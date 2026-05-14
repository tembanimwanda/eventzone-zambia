from app import create_app
from db import db
from models import Event

app = create_app()

with app.app_context():
    event = Event.query.filter_by(title="Jose Magic Show").first()
    if event:
        db.session.delete(event)
        db.session.commit()
        print("Jose Magic Show event deleted successfully")
    else:
        print("Event 'Jose Magic Show' not found")