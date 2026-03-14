from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from io import BytesIO
import qrcode


def generate_boarding_pass(booking, passenger, flight):
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)

    width, height = A4

    # ================= HEADER =================
    c.setFillColorRGB(0, 0.3, 0.8)
    c.setFont("Helvetica-Bold", 22)
    c.drawString(2 * cm, height - 2 * cm, "SKYFLY AIRLINES")

    c.setFont("Helvetica", 12)
    c.setFillColorRGB(0, 0, 0)
    c.drawString(2 * cm, height - 3 * cm, "Boarding Pass")

    # ================= PASSENGER DETAILS =================
    y = height - 5 * cm
    gap = 0.8 * cm

    c.setFont("Helvetica-Bold", 11)
    c.drawString(2 * cm, y, "Passenger Details")
    c.line(2 * cm, y - 0.2 * cm, width - 2 * cm, y - 0.2 * cm)

    c.setFont("Helvetica", 10)
    y -= gap

    c.drawString(2 * cm, y, f"Name: {passenger['name']}")
    y -= gap
    c.drawString(2 * cm, y, f"Email: {passenger['email']}")
    y -= gap
    c.drawString(2 * cm, y, f"Gender: {passenger['gender']}")
    y -= gap
    c.drawString(2 * cm, y, f"Seat: {booking['seat']}")

    # ================= FLIGHT DETAILS =================
    y -= 1.2 * cm
    c.setFont("Helvetica-Bold", 11)
    c.drawString(2 * cm, y, "Flight Details")
    c.line(2 * cm, y - 0.2 * cm, width - 2 * cm, y - 0.2 * cm)

    c.setFont("Helvetica", 10)
    y -= gap

    c.drawString(2 * cm, y, f"Flight: {flight['flight_name']}")
    y -= gap
    c.drawString(2 * cm, y, f"Route: {flight['source']} → {flight['destination']}")
    y -= gap
    c.drawString(2 * cm, y, f"Date: {flight['date']}  Time: {flight['time']}")

    # ================= PAYMENT =================
    y -= 1.2 * cm
    c.setFont("Helvetica-Bold", 11)
    c.drawString(2 * cm, y, "Payment Summary")
    c.line(2 * cm, y - 0.2 * cm, width - 2 * cm, y - 0.2 * cm)

    c.setFont("Helvetica", 10)
    y -= gap
    c.drawString(2 * cm, y, f"Amount Paid: ₹{booking['amount']}")

    # ================= QR CODE =================
    qr_data = f"BOOKING ID: {booking['id']} | SEAT: {booking['seat']}"
    qr = qrcode.make(qr_data)

    qr_buffer = BytesIO()
    qr.save(qr_buffer, format="PNG")
    qr_buffer.seek(0)

    qr_image = ImageReader(qr_buffer)

    c.drawImage(
        qr_image,
        width - 6 * cm,
        height - 8 * cm,
        4 * cm,
        4 * cm,
        mask="auto"
    )

    # ================= FOOTER =================
    c.setFont("Helvetica-Oblique", 9)
    c.drawCentredString(
        width / 2,
        1.5 * cm,
        "Thank you for choosing SKYFLY AIRLINES — Have a pleasant journey ✈"
    )

    c.showPage()
    c.save()

    buffer.seek(0)
    return buffer