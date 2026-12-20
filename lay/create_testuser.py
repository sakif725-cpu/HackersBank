import sqlite3
from werkzeug.security import generate_password_hash
conn = sqlite3.connect("users.db")
username = "admin"
password = generate_password_hash("1234")
'''
It is a parameterized and prevents sql injection
conn.execute(
    "INSERT INTO users (username, password) VALUES (? , ?)",
    (username,password)
)
'''
#SQLi vulnerable
conn.execute(
    f"INSERT INTO users (username, password) VALUES ('{username}','{password}')"
)
conn.commit();
conn.close();

print("User created sucessfully")



'''
VALUES ('{username}', '{password}')")
yo
'''
