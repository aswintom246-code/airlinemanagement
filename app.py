from flask import Flask, render_template, request, redirect, session, flash, jsonify, send_file
import requests
from flask_wtf import CSRFProtect
from flask_limiter import Limiter
import smtplib
from email.mime.text import MIMEText
import random
from flask_limiter.util import get_remote_address
from database.db_connection import get_connection
import io
from datetime import date, datetime, timedelta
import re
from werkzeug.security import generate_password_hash, check_password_hash
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.graphics.shapes import Drawing
from reportlab.graphics.barcode import qr
from decimal import Decimal


app = Flask(__name__)

# 🔐 Secret Key FIRST
app.config['SECRET_KEY'] = "your_secret_key"

# 📧 Gmail Email Config  ← ADD THIS HERE
EMAIL_ADDRESS = "aswintom369@gmail.com"
EMAIL_PASSWORD = "mbqvsommgfqaiurx"

# 🔐 Secure Session Cookie Settings
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=False,
    SESSION_COOKIE_SAMESITE='Lax'
)

# 🛡 Enable CSRF Protection
csrf = CSRFProtect(app)

# 🚦 Initialize Limiter AFTER config
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["200 per day", "50 per hour"]
)



# ================= SEND OTP EMAIL FUNCTION =================
def send_otp_email(to_email, otp):
    subject = "SkyFly Airlines - OTP Verification"
    body = f"Your OTP for registration is: {otp}\n\nDo not share this OTP with anyone."

    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = EMAIL_ADDRESS
    msg["To"] = to_email

    server = smtplib.SMTP("smtp.gmail.com", 587)
    server.starttls()
    server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
    server.send_message(msg)
    server.quit()


def get_weather(city):

    API_KEY = "64e8963755292a7adfa098ee88c56346"

    url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={API_KEY}&units=metric"

    try:
        response = requests.get(url)
        data = response.json()

        weather = data["weather"][0]["main"]
        temp = data["main"]["temp"]

        if weather in ["Rain", "Thunderstorm"]:
            delay = "HIGH"
        elif weather in ["Clouds"]:
            delay = "MEDIUM"
        else:
            delay = "LOW"

        return weather, temp, delay

    except:
        return "Unavailable", "--", "Unknown"

        # ================= GENERAL EMAIL FUNCTION =================
def send_general_email(to_email, subject, message):

    sender_email = "yourgmail@gmail.com"     # SAME AS OTP
    app_password = "your_app_password"      # SAME AS OTP

    msg = MIMEText(message)
    msg["Subject"] = subject
    msg["From"] = sender_email
    msg["To"] = to_email

    try:
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(sender_email, app_password)
        server.sendmail(sender_email, to_email, msg.as_string())
        server.quit()
        print("Email sent successfully!")

    except Exception as e:
        print("Email failed:", e)

# ================= HOME =================
@app.route("/")
def home():
    return redirect("/login")


# ================= REGISTER =================
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":

        username = request.form.get("username")
        email = request.form.get("email")
        password_raw = request.form.get("password")

        # 🔐 Strong password validation
        if not re.match(r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,}$', password_raw):
            flash("Password must be 8+ characters and include uppercase, lowercase, and number.")
            return redirect("/register")

        # Hash password AFTER validation
        password = generate_password_hash(password_raw)

        conn = get_connection()
        cur = conn.cursor(dictionary=True)

        # ✅ Check if email exists
        cur.execute("SELECT * FROM users WHERE email=%s", (email,))
        if cur.fetchone():
            flash("Email already exists!")
            conn.close()
            return redirect("/register")

        # ✅ Check if username exists
        cur.execute("SELECT * FROM users WHERE username=%s", (username,))
        if cur.fetchone():
            flash("Username already taken!")
            conn.close()
            return redirect("/register")

        conn.close()

        # 🔐 Generate OTP
        otp = random.randint(100000, 999999)

        # Store temporarily in session
        session["otp"] = str(otp)
        session["temp_user"] = {
            "username": username,
            "email": email,
            "password": password
        }

        session["otp_time"] = datetime.now().isoformat()

        # Send email
        send_otp_email(email, otp)

        flash("OTP sent to your email. Please verify.")
        return redirect("/verify_otp")

    return render_template("register.html")

# ================= VERIFY OTP =================
@app.route("/verify_otp", methods=["GET", "POST"])
def verify_otp():

    if request.method == "POST":

        user_otp = request.form.get("otp")

        # 🔥 Check if OTP expired
        otp_time_str = session.get("otp_time")

        if not otp_time_str:
            flash("Session expired. Please register again.")
            return redirect("/register")

        otp_time = datetime.fromisoformat(otp_time_str)

        if datetime.now() > otp_time + timedelta(minutes=5):
            session.pop("otp", None)
            session.pop("temp_user", None)
            session.pop("otp_time", None)

            flash("OTP expired. Please register again.")
            return redirect("/register")

        # ✅ If not expired, check OTP
        if user_otp == session.get("otp"):

            temp_user = session.get("temp_user")

            conn = get_connection()
            cur = conn.cursor()

            try:
                cur.execute(
                    "INSERT INTO users (username, email, password, role) VALUES (%s,%s,%s,%s)",
                    (temp_user["username"], temp_user["email"], temp_user["password"], "user")
                )
                conn.commit()
            except Exception as e:
                conn.rollback()
                conn.close()
                flash("Registration failed. Try again.")
                return redirect("/register")

            conn.close()

            session.pop("otp", None)
            session.pop("temp_user", None)
            session.pop("otp_time", None)

            flash("Registration successful! You can now login.")
            return redirect("/login")

        else:
            flash("Invalid OTP!")

    return render_template("verify_otp.html")
    # ================= RESEND OTP =================
@app.route("/resend_otp")
def resend_otp():

    temp_user = session.get("temp_user")

    if not temp_user:
        flash("Session expired. Please register again.")
        return redirect("/register")

    # Generate new OTP
    otp = random.randint(100000, 999999)

    session["otp"] = str(otp)
    session["otp_time"] = datetime.now().isoformat()

    # Send email again
    send_otp_email(temp_user["email"], otp)

    flash("New OTP sent to your email.")
    return redirect("/verify_otp")
# ================= LOGIN =================

@app.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute; 20 per hour")
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        conn = get_connection()
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cur.fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["user"] = user["username"]
            session["role"] = user["role"]

            if user["role"] == "admin":
                return redirect("/admin_dashboard")
            else:
                return redirect("/search_flights")

        flash("Invalid credentials!")
        return redirect("/login")

    return render_template("login.html")

    # ================= FORGOT PASSWORD =================
@app.route("/forgot_password", methods=["GET", "POST"])
def forgot_password():

    if request.method == "POST":

        email = request.form.get("email")

        conn = get_connection()
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cur.fetchone()
        conn.close()

        if not user:
            flash("Email not registered!")
            return redirect("/forgot_password")

        # Generate OTP
        otp = random.randint(100000, 999999)

        session["reset_otp"] = str(otp)
        session["reset_email"] = email
        session["reset_time"] = datetime.now().isoformat()

        send_otp_email(email, otp)

        flash("OTP sent to your email.")
        return redirect("/verify_reset_otp")

    return render_template("forgot_password.html")

    # ================= VERIFY RESET OTP =================
@app.route("/verify_reset_otp", methods=["GET", "POST"])
def verify_reset_otp():

    if request.method == "POST":

        user_otp = request.form.get("otp")

        otp_time_str = session.get("reset_time")

        if not otp_time_str:
            flash("Session expired. Try again.")
            return redirect("/forgot_password")

        otp_time = datetime.fromisoformat(otp_time_str)

        # OTP valid only 5 minutes
        if datetime.now() > otp_time + timedelta(minutes=5):
            session.pop("reset_otp", None)
            session.pop("reset_email", None)
            session.pop("reset_time", None)

            flash("OTP expired. Try again.")
            return redirect("/forgot_password")

        if user_otp == session.get("reset_otp"):
            return redirect("/reset_password")
        else:
            flash("Invalid OTP!")

    return render_template("verify_reset_otp.html")

    # ================= RESET PASSWORD =================
@app.route("/reset_password", methods=["GET", "POST"])
def reset_password():

    # Security check
    if "reset_email" not in session:
        return redirect("/forgot_password")

    if request.method == "POST":

        new_password = request.form.get("password")

        # Strong password validation
        if not re.match(r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,}$', new_password):
            flash("Password must be 8+ characters, include uppercase, lowercase and number.")
            return redirect("/reset_password")

        hashed_password = generate_password_hash(new_password)

        conn = get_connection()
        cur = conn.cursor()

        cur.execute(
            "UPDATE users SET password=%s WHERE email=%s",
            (hashed_password, session["reset_email"])
        )

        conn.commit()
        conn.close()

        # Clear reset session
        session.pop("reset_otp", None)
        session.pop("reset_email", None)
        session.pop("reset_time", None)

        flash("Password updated successfully! Please login.")
        return redirect("/login")

    return render_template("reset_password.html")


# ===== LOGOUT =====
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ===== CANCEL BOOKING =====
@app.route("/cancel_booking/<int:booking_id>")
def cancel_booking(booking_id):

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        UPDATE bookings
        SET status='Cancelled'
        WHERE id=%s
    """, (booking_id,))

    conn.commit()
    conn.close()

    flash("Booking cancelled successfully!")

    return redirect("/my_bookings")


# ===== SEND TICKET =====
@app.route("/send_ticket/<int:booking_id>")
def send_ticket(booking_id):

    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT b.id, b.passenger_name, b.seat,
               f.flight_number, f.date,
               u.email
        FROM bookings b
        JOIN flights f ON b.flight_id = f.id
        JOIN users u ON b.user_id = u.id
        WHERE b.id=%s
    """, (booking_id,))

    booking = cur.fetchone()
    conn.close()

    # Email content
    body = f"""
SKYFLY AIRLINES ✈

Booking ID: {booking['id']}
Passenger: {booking['passenger_name']}
Flight: {booking['flight_number']}
Date: {booking['date']}
Seat: {booking['seat']}

Thank you for choosing SKYFLY Airlines.
"""

    msg = MIMEText(body)
    msg["Subject"] = "Your SKYFLY Flight Ticket"
    msg["From"] = EMAIL_ADDRESS
    msg["To"] = booking["email"]

    server = smtplib.SMTP("smtp.gmail.com", 587)
    server.starttls()
    server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
    server.send_message(msg)
    server.quit()

    flash("📧 Ticket sent to your email!")
    return redirect("/my_bookings")
# ================= ADMIN DASHBOARD =================
@app.route("/admin_dashboard")
def admin_dashboard():
    if session.get("role") != "admin":
        return redirect("/login")

    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    # 🔥 AUTO EXPIRE PAST FLIGHTS
    from datetime import date
    today = date.today()

    cur.execute("""
        UPDATE flights
        SET status='Expired'
        WHERE date < %s AND status='Active'
    """, (today,))
    conn.commit()

    # ===== FETCH STATS =====
    cur.execute("SELECT COUNT(*) AS total_flights FROM flights")
    total_flights = cur.fetchone()["total_flights"]

    cur.execute("SELECT COUNT(*) AS total_users FROM users WHERE role='user'")
    total_users = cur.fetchone()["total_users"]

    cur.execute("SELECT COUNT(*) AS total_bookings FROM bookings")
    total_bookings = cur.fetchone()["total_bookings"]

    cur.execute("SELECT IFNULL(SUM(amount),0) AS total_revenue FROM bookings")
    total_revenue = cur.fetchone()["total_revenue"]

    conn.close()

    stats = {
        "total_flights": total_flights,
        "total_users": total_users,
        "total_bookings": total_bookings,
        "total_revenue": total_revenue
    }

    return render_template("admin_dashboard.html", stats=stats)


# ================= ADD FLIGHT =================
@app.route("/add_flight", methods=["GET", "POST"])
def add_flight():

    if session.get("role") != "admin":
        return redirect("/login")

    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    # Load airports
    cur.execute("""
        SELECT name, city, country, iata
        FROM airports
        WHERE iata IS NOT NULL
        AND iata != ''
        AND LENGTH(iata) = 3
        ORDER BY city ASC
    """)
    airports = cur.fetchall()

    if request.method == "POST":

        selected_date = request.form["date"]
        today = str(date.today())

        if selected_date < today:
            flash("❌ Cannot add flight for past date!")
            conn.close()
            return render_template("add_flight.html", airports=airports)

        flight_number = request.form["flight_number"]
        flight_time = request.form["time"]

        # 🔍 Check duplicate flight
        cur.execute("""
            SELECT * FROM flights
            WHERE flight_number=%s AND date=%s AND time=%s
        """, (flight_number, selected_date, flight_time))

        if cur.fetchone():
            flash("⚠ Flight already exists for this date and time!")
            conn.close()
            return render_template("add_flight.html", airports=airports)

        # ✅ Insert flight
        cur.execute("""
            INSERT INTO flights
            (flight_number, source, destination, date, time,
             seats_total, price, seats_business, seats_premium,
             seats_economy, status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            flight_number,
            request.form["source"],
            request.form["destination"],
            selected_date,
            flight_time,
            request.form["seats_total"],
            request.form["price"],
            request.form["seats_business"],
            request.form["seats_premium"],
            request.form["seats_economy"],
            "Active"
        ))

        conn.commit()
        conn.close()

        flash("✅ Flight added successfully!")
        return redirect("/admin_dashboard")

    conn.close()
    return render_template("add_flight.html", airports=airports)



## ================= CANCEL FLIGHT =================
@app.route("/cancel_flight/<int:flight_id>")
def cancel_flight(flight_id):

    if session.get("role") != "admin":
        return redirect("/login")

    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    # 🔹 Get flight details
    cur.execute("SELECT flight_number FROM flights WHERE id=%s", (flight_id,))
    flight = cur.fetchone()

    if not flight:
        conn.close()
        flash("Flight not found.")
        return redirect("/view_flights")

    flight_number = flight["flight_number"]

    # 🔹 Cancel flight
    cur.execute(
        "UPDATE flights SET status='Cancelled' WHERE id=%s",
        (flight_id,)
    )

    # 🔹 Get confirmed bookings for that flight
    cur.execute("""
        SELECT * FROM bookings 
        WHERE flight_id=%s AND status='Confirmed'
    """, (flight_id,))

    bookings = cur.fetchall()

    # 🔹 Refund each booking + Send Email
    for booking in bookings:

        refund = booking["amount"] * Decimal("0.8")

        # Update booking
        cur.execute("""
            UPDATE bookings
            SET status='Cancelled',
                refund_amount=%s,
                payment_status='Refunded'
            WHERE id=%s
        """, (refund, booking["id"]))

        # 🔹 Send Refund Email
        send_general_email(
            booking["email"],
            "Flight Cancelled ❌ - SkyFly Airlines",
            f"""
Dear {booking['passenger_name']},

Your flight has been cancelled.

Flight Number : {flight_number}
Seat          : {booking['seat']}
Original Amount : ₹{booking['amount']}
Refund Amount   : ₹{refund}

The amount will be credited within 3-5 working days.

SkyFly Airlines
"""
        )

    # 🔹 Insert notification
    cur.execute(
        "INSERT INTO notifications (message) VALUES (%s)",
        (f"Flight {flight_number} was cancelled. All passengers refunded.",)
    )

    conn.commit()
    conn.close()

    flash("Flight cancelled successfully! All bookings refunded.")
    return redirect("/view_flights")
    # ================= EDIT FLIGHT =================
@app.route("/edit_flight/<int:flight_id>", methods=["GET", "POST"])
def edit_flight(flight_id):

    if session.get("role") != "admin":
        return redirect("/login")

    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    if request.method == "POST":
        cur.execute("""
            UPDATE flights SET
            flight_number=%s,
            source=%s,
            destination=%s,
            date=%s,
            time=%s,
            price=%s,
            seats_business=%s,
            seats_premium=%s,
            seats_economy=%s,
            status=%s
            WHERE id=%s
        """, (
            request.form["flight_number"],
            request.form["source"],
            request.form["destination"],
            request.form["date"],
            request.form["time"],
            request.form["price"],
            request.form["seats_business"],
            request.form["seats_premium"],
            request.form["seats_economy"],
            request.form["status"],
            flight_id
        ))

        conn.commit()
        conn.close()

        flash("Flight updated successfully!")
        return redirect("/view_flights")

    # GET request
    cur.execute("SELECT * FROM flights WHERE id=%s", (flight_id,))
    flight = cur.fetchone()
    conn.close()

    return render_template("edit_flight.html", flight=flight)

    # ================= ACTIVATE FLIGHT =================
@app.route("/activate_flight/<int:flight_id>")
def activate_flight(flight_id):

    if session.get("role") != "admin":
        return redirect("/login")

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("UPDATE flights SET status='Active' WHERE id=%s", (flight_id,))
    conn.commit()
    conn.close()

    flash("Flight activated successfully!")
    return redirect("/view_flights")


# ================= VIEW ALL FLIGHTS =================
@app.route("/view_flights")
def view_flights():

    if session.get("role") != "admin":
        return redirect("/login")

    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT * FROM flights")
    flights = cur.fetchall()

    conn.close()

    return render_template("view_flights.html", flights=flights)

  # ================= VIEW BOOKINGS WITH SEARCH =================
@app.route("/view_bookings", methods=["GET", "POST"])
def view_bookings():

    if session.get("role") != "admin":
        return redirect("/login")

    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    query = """
        SELECT b.*, f.flight_number, f.date
        FROM bookings b
        JOIN flights f ON b.flight_id = f.id
        WHERE 1=1
    """

    params = []

    if request.method == "POST":

        passenger = request.form.get("passenger_name")
        flight = request.form.get("flight_number")
        date = request.form.get("date")

        if passenger:
            query += " AND b.passenger_name LIKE %s"
            params.append(f"%{passenger}%")

        if flight:
            query += " AND f.flight_number LIKE %s"
            params.append(f"%{flight}%")

        if date:
            query += " AND f.date = %s"
            params.append(date)

    # 🔥 Show latest bookings first
    query += " ORDER BY b.id DESC"

    cur.execute(query, tuple(params))
    bookings = cur.fetchall()

    conn.close()

    # 🔥 Calculate total revenue in backend (safer)
    total_revenue = sum(b["amount"] for b in bookings)
    total_count = len(bookings)

    return render_template(
        "my_bookings.html",
        bookings=bookings,
        total_revenue=total_revenue,
        total_count=total_count
    )

# ================= SEARCH FLIGHTS =================
@app.route("/search_flights", methods=["GET", "POST"])
def search_flights():

    if "user_id" not in session:
        return redirect("/login")

    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    # 🔹 Load airport list for dropdown
    cur.execute("""
        SELECT city, country, iata
        FROM airports
        WHERE iata IS NOT NULL
        AND iata != ''
        AND LENGTH(iata) = 3
        ORDER BY city ASC
    """)
    airports = cur.fetchall()

    flights = []

    if request.method == "POST":

        # Get form values
        source = request.form.get("source", "").strip().upper()
        destination = request.form.get("destination", "").strip().upper()
        selected_date = request.form.get("date")

        if not source or not destination or not selected_date:
            flash("Please fill all fields!")
            conn.close()
            return render_template("search_flights.html",
                                   flights=[],
                                   airports=airports)

        today = str(date.today())

        if selected_date < today:
            flash("Cannot search past flights!")
            conn.close()
            return render_template("search_flights.html",
                                   flights=[],
                                   airports=airports)

        # DEBUG (temporary)
        print("SOURCE:", source)
        print("DESTINATION:", destination)
        print("DATE:", selected_date)

        cur.execute("""
            SELECT 
                f.*,
                (f.seats_total -
                (SELECT COUNT(*) 
                 FROM bookings 
                 WHERE bookings.flight_id = f.id 
                 AND bookings.status='Confirmed')) AS seats_available
            FROM flights f
            WHERE f.source=%s
            AND f.destination=%s
            AND f.date=%s
            AND f.status='Active'
        """, (source, destination, selected_date))

        flights = cur.fetchall()

        print("FLIGHTS FOUND:", len(flights))  # Debug

        # Seat Predictor + Dynamic Pricing
        for f in flights:

            seats = f["seats_available"]
            price = f["price"]

            # Seat predictor
            if seats <= 5:
                f["prediction"] = "⚠ Almost Full"
            elif seats <= 20:
                f["prediction"] = "🔥 Filling Fast"
            else:
                f["prediction"] = "🟢 Seats Available"

            # Dynamic pricing
            if seats <= 5:
                f["dynamic_price"] = int(price * 1.4)
            elif seats <= 20:
                f["dynamic_price"] = int(price * 1.2)
            elif seats <= 50:
                f["dynamic_price"] = int(price * 1.1)
            else:
                f["dynamic_price"] = price

        if not flights:
            flash("No flights found for selected route and date.")

    conn.close()

    return render_template(
        "search_flights.html",
        flights=flights,
        airports=airports
    )

# ================= ADMIN NOTIFICATION =================
@app.route("/admin_notification")
def admin_notification():
    return render_template("admin_notification.html")


# ================= SEND NOTIFICATION =================
@app.route("/send_notification", methods=["POST"])
def send_notification():

    flight_id = request.form["flight_id"]
    message = request.form["message"]

    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT u.email, f.flight_number
        FROM bookings b
        JOIN users u ON b.user_id = u.id
        JOIN flights f ON b.flight_id = f.id
        WHERE b.flight_id=%s
    """, (flight_id,))

    users = cur.fetchall()
    conn.close()

    if not users:
        flash("No passengers found for this flight.")
        return redirect("/admin_notification")

    # Open email server once
    server = smtplib.SMTP("smtp.gmail.com", 587)
    server.starttls()
    server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)

    for user in users:

        body = f"""
SKYFLY AIRLINES ALERT

Flight: {user['flight_number']}

{message}

Thank you,
SKYFLY Airlines
"""

        msg = MIMEText(body)
        msg["Subject"] = "SKYFLY Flight Notification"
        msg["From"] = EMAIL_ADDRESS
        msg["To"] = user["email"]

        server.send_message(msg)

    # Close server after all emails sent
    server.quit()

    flash("Notification sent to passengers!")

    return redirect("/admin_notification")
   # ================= WEATHER =================
@app.route("/weather/<airport_code>")
def weather(airport_code):

    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    # Get city name
    cur.execute("SELECT city FROM airports WHERE iata=%s", (airport_code,))
    result = cur.fetchone()
    conn.close()

    if not result:
        flash("Airport not found.")
        return redirect("/search_flights")

    city = result["city"]

    # Current weather
    weather, temp, delay = get_weather(city)

    # -------- 5 DAY FORECAST --------
    import requests

    api_key = "64e8963755292a7adfa098ee88c56346"   # replace with real key

    url = f"https://api.openweathermap.org/data/2.5/forecast?q={city}&appid={api_key}&units=metric"
    response = requests.get(url)
    data = response.json()

    forecast_list = []

    if "list" in data:
        for item in data["list"][::8]:
            forecast_list.append({
                "date": item["dt_txt"].split(" ")[0],
                "temp": round(item["main"]["temp"], 1),
                "condition": item["weather"][0]["description"]
            })

    # -------- AUTO DELAY BASED ON FORECAST --------
    for day in forecast_list:
        condition = day["condition"].lower()

        if "storm" in condition or "thunder" in condition:
            delay = "HIGH"
            break
        elif "rain" in condition:
            delay = "MEDIUM"

    return render_template(
        "weather.html",
        airport=airport_code,
        city=city,
        weather=weather,
        temp=temp,
        delay=delay,
        forecast=forecast_list
    )
    
# ================= SELECT SEAT =================
@app.route("/select_seat/<int:flight_id>")
def select_seat(flight_id):

    if "user_id" not in session:
        return redirect("/login")

    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT * FROM flights WHERE id=%s", (flight_id,))
    flight = cur.fetchone()

    if not flight:
        conn.close()
        return redirect("/search_flights")

    # Get already booked seats
    cur.execute("""
        SELECT seat FROM bookings
        WHERE flight_id=%s AND status='Confirmed'
    """, (flight_id,))
    booked_seats = [row["seat"] for row in cur.fetchall()]

    conn.close()

    # Generate seats dynamically
    business = [f"B{i}" for i in range(1, int(flight["seats_business"]) + 1)]
    premium = [f"P{i}" for i in range(1, int(flight["seats_premium"]) + 1)]
    economy = [f"E{i}" for i in range(1, int(flight["seats_economy"]) + 1)]

    return render_template(
        "seat_map.html",
        flight=flight,
        business_seats=business,
        premium_seats=premium,
        economy_seats=economy,
        booked_seats=booked_seats
    )
# ================= CONFIRM BOOKING =================
@app.route("/confirm_booking/<int:flight_id>")
def confirm_booking(flight_id):

    if "user_id" not in session:
        return redirect("/login")

    # Check seat selected
    if (
        "selected_seat" not in session or
        "selected_flight_id" not in session or
        session["selected_flight_id"] != flight_id
    ):
        flash("Please select a seat first.")
        return redirect("/search_flights")

    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    # Get flight details
    cur.execute("SELECT * FROM flights WHERE id=%s", (flight_id,))
    flight = cur.fetchone()
    conn.close()

    if not flight:
        flash("Flight not found.")
        return redirect("/search_flights")

    # Calculate amount
    seat_class = session.get("selected_seat_class")
    base_price = float(flight["price"])

    if seat_class == "Business":
        amount = base_price * 1.5
    elif seat_class == "Premium":
        amount = base_price * 1.25
    else:
        amount = base_price

    amount = int(amount)

    # Store amount in session (important)
    session["final_amount"] = amount

    return render_template(
        "booking.html",
        flight=flight,
        seat=session["selected_seat"],
        amount=amount
    )
# ================= SAVE SEAT =================
@app.route("/save_seat/<int:flight_id>", methods=["POST"])
@csrf.exempt
def save_seat(flight_id):

    if "user_id" not in session:
        return jsonify({"status": "error", "message": "Not logged in"})

    data = request.get_json()

    if not data:
        return jsonify({"status": "error", "message": "No data received"})

    seat = data.get("seat")

    if not seat:
        return jsonify({"status": "error", "message": "Seat not selected"})

    # Detect seat class
    if seat.startswith("B"):
        seat_class = "Business"
    elif seat.startswith("P"):
        seat_class = "Premium"
    else:
        seat_class = "Economy"

    # Save in session
    session["selected_seat"] = seat
    session["selected_seat_class"] = seat_class
    session["selected_flight_id"] = flight_id

    return jsonify({"status": "saved"})

# ================= BOOK TICKET → PAYMENT =================
@app.route("/book_ticket", methods=["POST"])
def book_ticket():

    if "user_id" not in session:
        return redirect("/login")

    if "selected_seat" not in session or "selected_seat_class" not in session:
        flash("Please select a seat first.")
        return redirect("/search_flights")

    flight_id = request.form.get("flight_id")
    passenger_name = request.form.get("name")

    if not flight_id or not passenger_name:
        flash("Missing passenger details.")
        return redirect("/search_flights")

    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    # 🔥 Get real flight price
    cur.execute("SELECT price FROM flights WHERE id=%s", (flight_id,))
    flight = cur.fetchone()
    conn.close()

    if not flight:
        flash("Flight not found.")
        return redirect("/search_flights")

    base_price = float(flight["price"])
    seat_class = session["selected_seat_class"]

    # Calculate final amount
    if seat_class == "Business":
        amount = base_price * 1.5
    elif seat_class == "Premium":
        amount = base_price * 1.25
    else:
        amount = base_price

    amount = int(amount)

    # Store payment data in session
    session["payment_data"] = {
        "user_id": session["user_id"],
        "passenger_name": passenger_name,
        "flight_id": flight_id,
        "seat": session["selected_seat"],
        "seat_class": seat_class,
        "amount": amount
    }

    return redirect("/payment")


# ================= PAYMENT =================
@app.route("/payment")
def payment():

    if "payment_data" not in session:
        flash("Session expired. Please book again.")
        return redirect("/search_flights")

    return render_template(
        "payment.html",
        data=session["payment_data"]
    )

# ================= PROCESS PAYMENT =================
@app.route("/process_payment", methods=["POST"])
def process_payment():

    if "payment_data" not in session:
        flash("Session expired.")
        return redirect("/search_flights")

    data = session["payment_data"]

    conn = get_connection()
    cur = conn.cursor()

    # 🔹 Insert booking (Correct Status Format)
    cur.execute("""
        INSERT INTO bookings
        (user_id, passenger_name, flight_id, seat, seat_class, amount, status, payment_status)
        VALUES (%s, %s, %s, %s, %s, %s, 'Confirmed', 'Paid')
    """, (
        data["user_id"],
        data["passenger_name"],
        data["flight_id"],
        data["seat"],
        data["seat_class"],
        data["amount"]
    ))

    booking_id = cur.lastrowid

    # 🔔 Insert notification
    cur.execute(
        "INSERT INTO notifications (message) VALUES (%s)",
        (f"New booking: {data['passenger_name']} booked seat {data['seat']}",)
    )

    conn.commit()
    conn.close()

    # 🔹 Clear booking-related session
    session.pop("selected_seat", None)
    session.pop("selected_seat_class", None)
    session.pop("selected_flight_id", None)
    session.pop("payment_data", None)

    return redirect(f"/success/{booking_id}")

# ================= SUCCESS =================
@app.route("/success/<int:booking_id>")
def success(booking_id):

    if "user_id" not in session:
        return redirect("/login")

    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT b.*, f.flight_number, f.source, f.destination, f.date
        FROM bookings b
        JOIN flights f ON b.flight_id = f.id
        WHERE b.id=%s AND b.user_id=%s
    """, (booking_id, session["user_id"]))

    booking = cur.fetchone()
    conn.close()

    if not booking:
        flash("Booking not found.")
        return redirect("/my_bookings")

    return render_template("success.html", booking=booking)


   # ================= MY BOOKINGS =================
@app.route("/my_bookings")
def my_bookings():

    if "user_id" not in session:
        return redirect("/login")

    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT b.*, f.flight_number, f.source, f.destination, f.date, f.status
        FROM bookings b
        JOIN flights f ON b.flight_id = f.id
        WHERE b.user_id=%s
        ORDER BY b.id DESC
    """, (session["user_id"],))

    bookings = cur.fetchall()
    conn.close()

    return render_template("my_bookings.html", bookings=bookings)



# ================= DOWNLOAD BOARDING PASS =================
@app.route("/download_pass/<int:booking_id>")
def download_pass(booking_id):

    if "user_id" not in session:
        return redirect("/login")

    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("""
        SELECT b.*, f.flight_number, f.source, f.destination, f.date
        FROM bookings b
        JOIN flights f ON b.flight_id = f.id
        WHERE b.id=%s AND b.user_id=%s
    """, (booking_id, session["user_id"]))

    booking = cur.fetchone()
    conn.close()

    # 🚨 If booking not found
    if not booking:
        flash("Boarding pass not found or unauthorized access.")
        return redirect("/my_bookings")

    # 🚫 Prevent download if cancelled
    if booking["status"] != "Confirmed":
        flash("Cannot download boarding pass for cancelled booking.")
        return redirect("/my_bookings")

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    elements = []
    styles = getSampleStyleSheet()

    # 🔥 Title
    elements.append(Paragraph("SKYFLY AIRLINES", styles["Heading1"]))
    elements.append(Paragraph("BOARDING PASS", styles["Heading2"]))
    elements.append(Spacer(1, 20))

    # 🔹 Booking Data
    data = [
        ["Booking ID", booking["id"]],
        ["Passenger", booking["passenger_name"]],
        ["Flight", booking["flight_number"]],
        ["Route", f'{booking["source"]} → {booking["destination"]}'],
        ["Date", str(booking["date"])],
        ["Seat", booking["seat"]],
        ["Class", booking["seat_class"]],
        ["Amount Paid", f'₹{booking["amount"]}'],
        ["Status", booking["status"]]
    ]

    table = Table(data, colWidths=[150, 250])
    table.setStyle(TableStyle([
        ("GRID", (0,0), (-1,-1), 0.5, colors.grey),
        ("BACKGROUND", (0,0), (-1,0), colors.lightgrey),
    ]))

    elements.append(table)

    # 🔹 QR Code
    elements.append(Spacer(1, 20))
    qr_code = qr.QrCodeWidget(f"Booking:{booking['id']}")
    bounds = qr_code.getBounds()
    width = bounds[2] - bounds[0]
    height = bounds[3] - bounds[1]
    d = Drawing(120, 120, transform=[120./width,0,0,120./height,0,0])
    d.add(qr_code)

    elements.append(d)

    doc.build(elements)
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"Boarding_Pass_{booking_id}.pdf",
        mimetype="application/pdf"
    )

# =====================Feedback==================
@app.route("/feedback", methods=["POST"])
def feedback():

    if "user_id" not in session:
        return redirect("/login")

    rating = request.form.get("rating")
    comment = request.form.get("comment")

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO feedback(user_id, rating, comment)
        VALUES(%s,%s,%s)
    """,(session["user_id"], rating, comment))

    conn.commit()
    conn.close()

    flash("Thank you for your feedback!")

    return redirect("/search_flights")

   # ================= GET NOTIFICATIONS =================
@app.route("/get_notifications")
def get_notifications():

    if session.get("role") != "admin":
        return jsonify([])

    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    # Get only unread notifications
    cur.execute("""
        SELECT * FROM notifications
        WHERE status='unread'
        ORDER BY id DESC
        LIMIT 5
    """)
    notes = cur.fetchall()

    # Mark them as read
    cur.execute("""
        UPDATE notifications
        SET status='read'
        WHERE status='unread'
    """)

    conn.commit()
    conn.close()

    return jsonify(notes)
# ================= CHATBOT =================
@app.route("/chatbot", methods=["POST"])
@csrf.exempt
def chatbot():

    data = request.get_json()
    message = data.get("message","").lower()

    # simple AI responses
    if "hello" in message or "hi" in message:
        reply = "Hello 👋 How can I help you with flights today?"

    elif "book" in message:
        reply = "You can book a flight by searching flights and selecting a seat."

    elif "cancel" in message:
        reply = "To cancel a ticket go to My Bookings and choose cancel."

    elif "baggage" in message:
        reply = "Standard baggage allowance is 20kg for economy class."

    elif "check in" in message:
        reply = "Online check-in opens 24 hours before departure."

    elif "airport" in message:
        reply = "Airports are facilities where aircraft take off and land."

    else:
        reply = "I'm SKYFLY assistant. Ask me about flights, booking, baggage, or travel."

    return jsonify({"reply": reply})
if __name__ == "__main__":
    app.run(debug=True)