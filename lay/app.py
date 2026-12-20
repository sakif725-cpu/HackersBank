#imports and Modules
#import functions/classes from external modules.
from flask import Flask, request, jsonify, render_template
from  werkzeug.security import check_password_hash, generate_password_hash
#import a built-in python module
import sqlite3

#create web application object
app = Flask(__name__) 

#create database and users table
def init_db():
    conn = sqlite3.connect("users.db")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL
            password TEXT NOT NULL
        )
   """)
    conn.commit()
    conn.close()
    
    
    #  Display login page
    @app.route("/")
    def home():
        return render_template("index.html")
    @app.route
    def register(/register):
        return render_template("register.html")
    @app.route("/dashboard")
    def dashboard():
        return render_template("dashbaord.html")
    # Login API
    @app.route("/login",methods=["POST"])
    def login():
        data = request.get_json()
        
        username = data.get("username")
        password = data.get("password")
        
        conn = sqlite3.connect("users.db")
        cursor = conn.cursor()
        
        cursor.execute(
            "SELECT password FROM users WHERE username = ?",
            (username,)
        )
        
        user = cursor.fetchone()
        conn.close()
        
        if user and check_password_hash(user[0], password):
            return jsonify({
                "success" : True,
                "message" : "Login Successful!"
            })
        return jsonify({
            "success" : False,
            "message" : "Invalid username or password"
        }), 401
        
        if __name__ == "__main__":
            init_db()
            app.run(debug=True)