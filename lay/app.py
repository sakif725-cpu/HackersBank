#imports and Modules
#import functions/classes from external modules.
from flask import Flask, request, jsonify, render_template
from  werkzeug.security import check_password_hash, generate_password_hash
#import a built-in python module
import sqlite3

#crate web application object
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
