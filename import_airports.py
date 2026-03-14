import csv
import mysql.connector

db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="aswin123",   # change if different
    database="airline_management"
)

cursor = db.cursor()

count = 0

with open("airports_utf8.csv", "r", encoding="utf-8") as file:
    reader = csv.reader(file)
    next(reader)

    for row in reader:
        try:
            cursor.execute("""
                INSERT INTO airports (name, city, country, iata, icao, latitude, longitude)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (
                row[1], row[2], row[3], row[4], row[5], row[6], row[7]
            ))
            count += 1
        except:
            continue

db.commit()
cursor.close()
db.close()

print("Inserted rows:", count)