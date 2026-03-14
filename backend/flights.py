from database.db_connection import get_connection
from decimal import Decimal
from datetime import datetime, date
import random


# ======================================================
# ADD FLIGHT
# ======================================================
def add_flight(flight_name, source, destination, date_value, time,
               seats_total, price, seats_business, seats_premium, seats_economy):

    conn = get_connection()
    cur = conn.cursor()

    query = """
        INSERT INTO flights (
            flight_name, source, destination, date, time,
            seats_total, seats_available, price,
            seats_business, seats_premium, seats_economy
        )
        VALUES (%s, %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s)
    """

    cur.execute(query, (
        flight_name, source, destination, date_value, time,
        seats_total, seats_total, price,
        seats_business, seats_premium, seats_economy
    ))

    conn.commit()
    conn.close()


# ======================================================
# LOGIC-BASED WEATHER (NO API)
# ======================================================
def generate_weather_by_date(flight_date):
    """
    Weather based on season logic
    """

    if isinstance(flight_date, str):
        flight_date = datetime.strptime(flight_date, "%Y-%m-%d").date()

    month = flight_date.month

    # Summer (Mar–May)
    if month in [3, 4, 5]:
        options = [
            ("Sunny ☀️", "good"),
            ("Clear Sky 🌤️", "good")
        ]

    # Monsoon (Jun–Sep)
    elif month in [6, 7, 8, 9]:
        options = [
            ("Rainy 🌧️ Possible Delay", "bad"),
            ("Cloudy ⛅", "ok")
        ]

    # Winter (Oct–Feb)
    else:
        options = [
            ("Foggy 🌫️", "ok"),
            ("Cool & Clear 🌥️", "good")
        ]

    return random.choice(options)


# ======================================================
# MAIN SEARCH FUNCTION
# ======================================================
def search_flights(source, destination, date_input, max_budget=None):
    conn = get_connection()
    cur = conn.cursor(dictionary=True)

    if max_budget:
        query = """
            SELECT * FROM flights
            WHERE source=%s AND destination=%s AND date=%s AND price <= %s
        """
        cur.execute(query, (source, destination, date_input, max_budget))
    else:
        query = """
            SELECT * FROM flights
            WHERE source=%s AND destination=%s AND date=%s
        """
        cur.execute(query, (source, destination, date_input))

    flights = cur.fetchall()
    if not flights:
        return []

    today = date.today()
    cheapest_price = min(f["price"] for f in flights)

    for f in flights:

        # ---------- SAFE DATE CONVERSION ----------
        flight_date_raw = f["date"]
        flight_date = (
            datetime.strptime(flight_date_raw, "%Y-%m-%d").date()
            if isinstance(flight_date_raw, str)
            else flight_date_raw
        )

        days_left = (flight_date - today).days

        # ---------- DYNAMIC PRICING ----------
        base_price = Decimal(f["price"])

        if days_left <= 2:
            base_price *= Decimal("1.40")
        elif days_left <= 5:
            base_price *= Decimal("1.20")

        seats_left = f["seats_available"]
        total = f["seats_total"]
        fill = (total - seats_left) / total

        if fill >= 0.90:
            base_price *= Decimal("1.30")
        elif fill >= 0.70:
            base_price *= Decimal("1.15")

        f["dynamic_price"] = int(base_price)

        # ---------- WEATHER ----------
        weather_msg, weather_status = generate_weather_by_date(flight_date)
        f["weather_message"] = weather_msg
        f["weather_status"] = weather_status

        # ---------- RECOMMENDATION ----------
        if seats_left > 50:
            f["recommendation"] = "🟢 Plenty of seats"
        elif seats_left > 20:
            f["recommendation"] = "🙂 Moderate availability"
        else:
            f["recommendation"] = "🔥 Fast filling – Book soon"

        # ---------- PRICE COLOR ----------
        if f["price"] == cheapest_price:
            f["best_deal"] = "🟩 BEST DEAL"
            f["price_color"] = "green"
        elif f["price"] <= cheapest_price * Decimal("1.5"):
            f["best_deal"] = ""
            f["price_color"] = "orange"
        else:
            f["best_deal"] = ""
            f["price_color"] = "red"

        # ---------- TOP CHOICE ----------
        if f["price"] == cheapest_price and seats_left > 20:
            f["top_choice"] = "🌟 Best Choice for You"
        else:
            f["top_choice"] = ""

    conn.close()
    return flights