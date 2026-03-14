from database.db_connection import get_connection

def add_passenger(name, age, gender, email):
    conn = get_connection()
    cur = conn.cursor()
    query = "INSERT INTO passengers (name, age, gender, email) VALUES (%s, %s, %s, %s)"
    cur.execute(query, (name, age, gender, email))
    conn.commit()
    passenger_id = cur.lastrowid
    conn.close()
    return passenger_id
