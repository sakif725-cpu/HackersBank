import sqlite3
from werkzeug.security import generate_password_hash

conn = sqlite3.connect("users.db")

username = "admin"
password = generate_password_hash("12345")

conn.execute(
    "INSERT INTO users (username, password) VALUES (?, ?)",
    (username, password)
)

conn.commit()
conn.close()

print("User created successfully!")