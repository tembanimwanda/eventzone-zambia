"""
tickets.py — Professional E-Ticket PDF Generation
Industrial-grade ticket design with QR codes and security features
"""

from io import BytesIO
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor, white, black
from reportlab.pdfgen import canvas
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, Image, Table, TableStyle, PageBreak
import hashlib
import qrcode
from db import db


def generate_ticket_qr(booking_id, user_email):
    """Generate a secure QR code for a ticket."""
    # Create a unique ticket code from booking ID and email
    ticket_code = hashlib.sha256(
        f"{booking_id}:{user_email}".encode()
    ).hexdigest()[:16].upper()
    
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=2,
    )
    qr.add_data(ticket_code)
    qr.make(fit=True)
    
    qr_img = qr.make_image(fill_color="black", back_color="white")
    img_buffer = BytesIO()
    qr_img.save(img_buffer, format='PNG')
    img_buffer.seek(0)
    return img_buffer, ticket_code


def generate_ticket_pdf(booking_data, user_name, event_data):
    """
    Generate a professional industrial-style ticket PDF.
    
    Args:
        booking_data: Dict with booking_id, total_price, ticket_quantity
        user_name: Str with guest full name
        event_data: Dict with event title, venue, event_date, event_time
    
    Returns:
        BytesIO PDF buffer
    """
    buffer = BytesIO()
    
    # Generate QR code
    qr_buffer, ticket_code = generate_ticket_qr(
        booking_data['booking_id'], user_name
    )
    
    # Create PDF canvas
    c = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    
    # ── BACKGROUND ──
    c.setFillColor(HexColor("#0a0a0c"))
    c.rect(0, 0, width, height, fill=1, stroke=0)
    
    # ── TOP ACCENT STRIPE ──
    c.setFillColor(HexColor("#3b82f6"))
    c.rect(0, height - 0.5*inch, width, 0.5*inch, fill=1, stroke=0)
    
    # ── HEADER TEXT ──
    c.setFont("Helvetica-Bold", 28)
    c.setFillColor(white)
    c.drawString(0.5*inch, height - 0.3*inch, "⚡ EVENTZONE")
    
    c.setFont("Helvetica", 10)
    c.setFillColor(HexColor("#cbd5e1"))
    c.drawString(0.5*inch, height - 0.45*inch, "OFFICIAL E-TICKET")
    
    # ── MAIN CONTENT ──
    y_pos = height - 1.2*inch
    
    # Event Title
    c.setFont("Helvetica-Bold", 20)
    c.setFillColor(white)
    title = event_data.get('title', 'Event')
    if len(title) > 50:
        title = title[:47] + "..."
    c.drawString(0.5*inch, y_pos, title)
    y_pos -= 0.35*inch
    
    # Divider line
    c.setStrokeColor(HexColor("#2a2a30"))
    c.setLineWidth(1)
    c.line(0.5*inch, y_pos, width - 0.5*inch, y_pos)
    y_pos -= 0.25*inch
    
    # Event Details Grid
    c.setFont("Helvetica", 10)
    c.setFillColor(HexColor("#94a3b8"))
    
    # Column 1: Date/Time
    c.setFont("Helvetica", 9)
    c.drawString(0.5*inch, y_pos, "EVENT DATE & TIME")
    c.setFont("Helvetica-Bold", 11)
    c.setFillColor(HexColor("#3b82f6"))
    c.drawString(0.5*inch, y_pos - 0.2*inch, event_data.get('event_date', 'N/A'))
    c.setFont("Helvetica-Bold", 11)
    c.drawString(2.2*inch, y_pos - 0.2*inch, event_data.get('event_time', 'N/A'))
    
    # Column 2: Venue
    c.setFont("Helvetica", 9)
    c.setFillColor(HexColor("#94a3b8"))
    c.drawString(3.8*inch, y_pos, "VENUE")
    c.setFont("Helvetica-Bold", 11)
    c.setFillColor(white)
    venue = event_data.get('venue', 'TBD')
    if len(venue) > 30:
        venue = venue[:27] + "..."
    c.drawString(3.8*inch, y_pos - 0.2*inch, venue)
    
    y_pos -= 0.5*inch
    
    # Divider
    c.setStrokeColor(HexColor("#2a2a30"))
    c.line(0.5*inch, y_pos, width - 0.5*inch, y_pos)
    y_pos -= 0.25*inch
    
    # Guest & Tickets Info
    c.setFont("Helvetica", 9)
    c.setFillColor(HexColor("#94a3b8"))
    c.drawString(0.5*inch, y_pos, "GUEST NAME")
    c.setFont("Helvetica-Bold", 12)
    c.setFillColor(white)
    c.drawString(0.5*inch, y_pos - 0.25*inch, user_name)
    
    c.setFont("Helvetica", 9)
    c.setFillColor(HexColor("#94a3b8"))
    c.drawString(2.8*inch, y_pos, "TICKET QUANTITY")
    c.setFont("Helvetica-Bold", 12)
    c.setFillColor(HexColor("#10b981"))
    c.drawString(2.8*inch, y_pos - 0.25*inch, str(booking_data.get('ticket_quantity', 1)))
    
    c.setFont("Helvetica", 9)
    c.setFillColor(HexColor("#94a3b8"))
    c.drawString(4.2*inch, y_pos, "TOTAL PRICE")
    c.setFont("Helvetica-Bold", 12)
    c.setFillColor(HexColor("#d4a574"))
    c.drawString(4.2*inch, y_pos - 0.25*inch, f"ZMW {booking_data.get('total_price', 0):.2f}")
    
    y_pos -= 0.65*inch
    
    # QR Code Section
    c.setFont("Helvetica", 9)
    c.setFillColor(HexColor("#94a3b8"))
    c.drawString(width/2 - 0.5*inch, y_pos, "SCAN YOUR TICKET")
    
    # Draw QR code
    from reportlab.lib.utils import ImageReader
    qr_reader = ImageReader(qr_buffer)
    qr_size = 1.2*inch
    c.drawImage(qr_reader, width/2 - qr_size/2, y_pos - 1.5*inch, width=qr_size, height=qr_size, preserveAspectRatio=True)
    
    y_pos -= 2.0*inch
    
    # Booking Reference & Ticket Code
    c.setFont("Helvetica", 9)
    c.setFillColor(HexColor("#94a3b8"))
    c.drawString(0.5*inch, y_pos, "BOOKING REFERENCE")
    c.setFont("Helvetica-Bold", 11)
    c.setFillColor(HexColor("#3b82f6"))
    booking_ref = f"EZ-{booking_data.get('booking_id', 0):06d}"
    c.drawString(0.5*inch, y_pos - 0.2*inch, booking_ref)
    
    c.setFont("Helvetica", 9)
    c.setFillColor(HexColor("#94a3b8"))
    c.drawString(3.0*inch, y_pos, "TICKET CODE")
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(white)
    c.drawString(3.0*inch, y_pos - 0.2*inch, ticket_code)
    
    y_pos -= 0.5*inch
    
    # Footer - Legal & Terms
    c.setFont("Helvetica", 8)
    c.setFillColor(HexColor("#94a3b8"))
    footer_text = "This is a valid electronic ticket. Present the above code at entry. Non-transferable. Valid only for listed bearer and event."
    c.drawString(0.5*inch, 0.4*inch, footer_text)
    
    c.setFont("Helvetica", 7)
    c.setFillColor(HexColor("#64748b"))
    c.drawString(0.5*inch, 0.2*inch, f"Issued: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Terms: eventzone.com/terms")
    
    # Finish
    c.save()
    buffer.seek(0)
    return buffer


def generate_ticket_buffer(booking_id, user_email, user_name):
    """
    Fetch booking and event data and generate ticket PDF.
    
    Args:
        booking_id: Int
        user_email: Str
        user_name: Str
    
    Returns:
        BytesIO buffer with PDF
    """
    from models import Booking, Event
    
    booking = Booking.query.get(booking_id)
    if not booking:
        raise ValueError("Booking not found")
    
    event = Event.query.get(booking.event_id)
    if not event:
        raise ValueError("Event not found")
    
    booking_data = {
        'booking_id': booking.id,
        'total_price': booking.total_price,
        'ticket_quantity': booking.ticket_quantity,
    }
    
    event_data = {
        'title': event.title,
        'venue': event.venue,
        'event_date': event.event_date.isoformat() if event.event_date else 'TBD',
        'event_time': event.event_time or 'TBD',
    }
    
    return generate_ticket_pdf(booking_data, user_name, event_data)
