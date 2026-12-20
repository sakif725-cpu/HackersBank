
from flask import Flask, request, jsonify, render_template
import sqlite3
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)

# Create database and users table
def init_db():
    conn = sqlite3.connect("users.db")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


# Display login page
@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register")
def register():
    return render_template("register.html")


@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")


# Login API
@app.route("/login", methods=["POST"])
def login():
    data = request.get_json()

    username = data.get("username")
    password = data.get("password")

    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    '''
    Parameterized - Prevents sqli
    cursor.execute(
        "SELECT password FROM users WHERE username = ?",
        (username,)
    )
    '''
    # vulnerable
    cursor.execute(
            f"SELECT password FROM users WHERE username = '{username}'"
            
        )
    
    user = cursor.fetchone()
    conn.close()

    if user and check_password_hash(user[0], password):
        return jsonify({
            "success": True,
            "message": "Login successful!"
        })

    return jsonify({
        "success": False,
        "message": "Invalid username or password"
    }), 401


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
