from database.db_connection import get_connection


# ===================== DETECT SEAT CLASS ======================
def detect_seat_class(seat):
    seat = seat.upper()

    if seat.startswith("B"):
        return "Business"
    elif seat.startswith("P"):
        return "Premium"
    elif seat.startswith("E"):
        return "Economy"
    else:
        return "Economy"  # Default fallback


# ===================== BOOK TICKET ======================
def book_ticket(passenger_id, flight_id, seat, amount):
    conn = get_connection()
    cur = conn.cursor()

    seat_class = detect_seat_class(seat)

    query = """
        INSERT INTO bookings (passenger_id, flight_id, seat, seat_class, amount)
        VALUES (%s, %s, %s, %s, %s)
    """

    cur.execute(query, (passenger_id, flight_id, seat, seat_class, amount))
    booking_id = cur.lastrowid  # ⭐ GET NEW BOOKING ID

    cur.execute(
        "UPDATE flights SET seats_available = seats_available - 1 WHERE id=%s",
        (flight_id,)
    )

    conn.commit()
    conn.close()

    return booking_id   # ⭐ RETURN IT

# ===================== VIEW ALL BOOKINGS ======================
def get_all_bookings():
    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    query = """
        SELECT 
            b.id,
            p.name AS passenger_name,
            b.flight_id,
            f.flight_name,
            b.seat,
            b.seat_class,
            b.amount
        FROM bookings b
        JOIN passengers p ON b.passenger_id = p.id
        JOIN flights f ON b.flight_id = f.id
        ORDER BY b.id DESC;
    """

    cur.execute(query)
    bookings = cur.fetchall()

    conn.close()
    return bookings


# ===================== GET SINGLE BOOKING DETAILS ======================
def get_booking_details(booking_id):
    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    # Booking details
    cur.execute("SELECT * FROM bookings WHERE id=%s", (booking_id,))
    booking = cur.fetchone()

    # Passenger details
    cur.execute("SELECT * FROM passengers WHERE id=%s", (booking["passenger_id"],))
    passenger = cur.fetchone()

    # Flight details
    cur.execute("SELECT * FROM flights WHERE id=%s", (booking["flight_id"],))
    flight = cur.fetchone()

    conn.close()
    return booking, passenger, flight