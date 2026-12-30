from decimal import Decimal, InvalidOperation
from functools import wraps
import os
import re
import secrets
import sqlite3

import click
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config["DATABASE"] = os.environ.get(
    "DATABASE_PATH",
    os.path.join(os.path.dirname(__file__), "users.db"),
)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

INITIAL_BALANCE_PAISE = 5_500_000


def get_db_connection():
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_account_number(conn):
    while True:
        account_number = str(secrets.randbelow(900_000_000) + 100_000_000)
        exists = conn.execute(
            "SELECT 1 FROM users WHERE account_number = ?",
            (account_number,),
        ).fetchone()
        if not exists:
            return account_number


def init_db():
    conn = get_db_connection()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                full_name TEXT NOT NULL DEFAULT '',
                email TEXT NOT NULL DEFAULT '',
                account_number TEXT,
                balance_paise INTEGER NOT NULL DEFAULT 5500000,
                role TEXT NOT NULL DEFAULT 'user',
                account_status TEXT NOT NULL DEFAULT 'active'
            )
        """)

        columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(users)")
        }
        migrations = {
            "full_name": "ALTER TABLE users ADD COLUMN full_name TEXT NOT NULL DEFAULT ''",
            "email": "ALTER TABLE users ADD COLUMN email TEXT NOT NULL DEFAULT ''",
            "account_number": "ALTER TABLE users ADD COLUMN account_number TEXT",
            "balance_paise": (
                "ALTER TABLE users ADD COLUMN balance_paise INTEGER NOT NULL "
                "DEFAULT 5500000"
            ),
            "role": "ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'user'",
            "account_status": (
                "ALTER TABLE users ADD COLUMN account_status TEXT NOT NULL "
                "DEFAULT 'active'"
            ),
        }
        for column, statement in migrations.items():
            if column not in columns:
                conn.execute(statement)

        users_without_account_numbers = conn.execute(
            "SELECT id FROM users WHERE account_number IS NULL OR account_number = ''"
        ).fetchall()
        for user in users_without_account_numbers:
            conn.execute(
                "UPDATE users SET account_number = ? WHERE id = ?",
                (create_account_number(conn), user["id"]),
            )

        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS users_account_number_unique
            ON users(account_number)
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS transfers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender_id INTEGER NOT NULL REFERENCES users(id),
                recipient_id INTEGER NOT NULL REFERENCES users(id),
                amount_paise INTEGER NOT NULL CHECK(amount_paise > 0),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                reversal_of INTEGER
            )
        """)
        transfer_columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(transfers)")
        }
        if "reversal_of" not in transfer_columns:
            conn.execute("ALTER TABLE transfers ADD COLUMN reversal_of INTEGER")
        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS transfers_reversal_of_unique
            ON transfers(reversal_of) WHERE reversal_of IS NOT NULL
        """)
        conn.commit()
    finally:
        conn.close()


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/") or request.is_json:
                return jsonify({"success": False, "message": "Please sign in first."}), 401
            return redirect(url_for("home"))
        conn = get_db_connection()
        try:
            user = conn.execute(
                "SELECT account_status FROM users WHERE id = ?",
                (session["user_id"],),
            ).fetchone()
        finally:
            conn.close()
        if user is None or user["account_status"] != "active":
            session.clear()
            if request.path.startswith("/api/") or request.is_json:
                return jsonify({
                    "success": False,
                    "message": "This account is unavailable. Please contact an administrator.",
                }), 403
            return redirect(url_for("home"))
        return view(*args, **kwargs)

    return wrapped_view


def admin_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        conn = get_db_connection()
        try:
            user = conn.execute(
                "SELECT role FROM users WHERE id = ?",
                (session["user_id"],),
            ).fetchone()
        finally:
            conn.close()
        if user is None or user["role"] != "admin":
            if request.path.startswith("/api/admin/"):
                return jsonify({"success": False, "message": "Admin access required."}), 403
            return redirect(url_for("dashboard"))
        return view(*args, **kwargs)

    return wrapped_view


def read_json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None
    return data


def parse_amount_paise(value):
    if not isinstance(value, (str, int, float)) or len(str(value)) > 32:
        return None
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    if (
        not amount.is_finite()
        or amount <= 0
        or amount > Decimal("9999999999999.99")
        or amount.as_tuple().exponent < -2
    ):
        return None
    return int(amount * 100)


def parse_balance_paise(value):
    if (
        isinstance(value, bool)
        or not isinstance(value, (str, int, float))
        or len(str(value)) > 32
    ):
        return None
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    if (
        not amount.is_finite()
        or amount < 0
        or amount > Decimal("9999999999999.99")
        or amount.as_tuple().exponent < -2
    ):
        return None
    return int(amount * 100)


@app.cli.command("create-admin")
def create_admin():
    """Create an admin or promote an existing user, prompting for credentials."""
    username = click.prompt("Admin username").strip()
    if not username:
        raise click.ClickException("Username cannot be empty.")
    password = click.prompt(
        "Admin password",
        hide_input=True,
        confirmation_prompt=True,
    )
    if not password:
        raise click.ClickException("Password cannot be empty.")

    conn = get_db_connection()
    try:
        user = conn.execute(
            "SELECT id, role FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        if user:
            conn.execute(
                """
                UPDATE users
                SET role = 'admin', password = ?, account_status = 'active'
                WHERE id = ?
                """,
                (generate_password_hash(password), user["id"]),
            )
        else:
            conn.execute(
                """
                INSERT INTO users
                    (username, password, full_name, account_number, balance_paise, role)
                VALUES (?, ?, ?, ?, 0, 'admin')
                """,
                (
                    username,
                    generate_password_hash(password),
                    username,
                    create_account_number(conn),
                ),
            )
        conn.commit()
    except sqlite3.IntegrityError as error:
        conn.rollback()
        raise click.ClickException("Unable to create the admin account.") from error
    finally:
        conn.close()
    click.echo("Admin account is ready.")


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")

    data = read_json_body()
    if data is None:
        return jsonify({"success": False, "message": "Invalid request data."}), 400

    full_name = data.get("fullName", "")
    email = data.get("email", "")
    username = data.get("username", "")
    password = data.get("password", "")
    if not all(isinstance(value, str) for value in (full_name, email, username, password)):
        return jsonify({"success": False, "message": "Registration fields must be text."}), 400
    full_name = full_name.strip()
    email = email.strip()
    username = username.strip()
    if not full_name or not email or not username or not password:
        return jsonify({"success": False, "message": "Complete all registration fields."}), 400

    conn = get_db_connection()
    try:
        account_number = create_account_number(conn)
        cursor = conn.execute(
            """
            INSERT INTO users
                (username, password, full_name, email, account_number, balance_paise)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                username,
                generate_password_hash(password),
                full_name,
                email,
                account_number,
                INITIAL_BALANCE_PAISE,
            ),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        existing_user = conn.execute(
            "SELECT 1 FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        if existing_user:
            return jsonify({
                "success": False,
                "message": "That username is already registered.",
            }), 409
        raise
    finally:
        conn.close()

    session.clear()
    session["user_id"] = cursor.lastrowid
    return jsonify({"success": True, "message": "Account created successfully."}), 201


@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_db_connection()
    try:
        user = conn.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],),
        ).fetchone()
    finally:
        conn.close()
    if user["role"] == "admin":
        return redirect(url_for("admin_panel"))
    return render_template("dashboard.html")


@app.route("/admin")
@login_required
@admin_required
def admin_panel():
    return render_template("admin.html")


@app.route("/transfer-money")
@login_required
def transfer_money():
    conn = get_db_connection()
    try:
        user = conn.execute(
            "SELECT role FROM users WHERE id = ?",
            (session["user_id"],),
        ).fetchone()
    finally:
        conn.close()
    if user["role"] == "admin":
        return redirect(url_for("admin_panel"))
    return render_template("transfer_money.html")


@app.route("/login", methods=["POST"])
def login():
    data = read_json_body()
    if data is None:
        return jsonify({"success": False, "message": "Invalid request data."}), 400

    username = data.get("username", "")
    password = data.get("password", "")
    if not isinstance(username, str) or not isinstance(password, str):
        return jsonify({"success": False, "message": "Enter your username and password."}), 400
    username = username.strip()
    if not username:
        return jsonify({"success": False, "message": "Enter your username and password."}), 400

    conn = get_db_connection()
    try:
        user = conn.execute(
            "SELECT id, password, account_status, role FROM users WHERE username = ?",
            (username,),
        ).fetchone()
    finally:
        conn.close()

    if user and check_password_hash(user["password"], password):
        if user["account_status"] != "active":
            return jsonify({
                "success": False,
                "message": "This account is suspended. Please contact an administrator.",
            }), 403
        session.clear()
        session["user_id"] = user["id"]
        return jsonify({
            "success": True,
            "message": "Login successful!",
            "isAdmin": user["role"] == "admin",
        })

    return jsonify({"success": False, "message": "Invalid username or password."}), 401


@app.route("/api/account")
@login_required
def account():
    conn = get_db_connection()
    try:
        user = conn.execute(
            """
            SELECT username, full_name, email, account_number, balance_paise,
                   account_status
            FROM users WHERE id = ?
            """,
            (session["user_id"],),
        ).fetchone()
    finally:
        conn.close()

    if user is None:
        session.clear()
        return jsonify({"success": False, "message": "Account not found."}), 404

    return jsonify({
        "success": True,
        "account": {
            "username": user["username"],
            "fullName": user["full_name"] or user["username"],
            "email": user["email"],
            "accountNumber": user["account_number"],
            "balancePaise": user["balance_paise"],
            "accountStatus": user["account_status"],
        },
    })


@app.route("/api/profile", methods=["PUT"])
@login_required
def update_profile():
    data = read_json_body()
    if data is None:
        return jsonify({"success": False, "message": "Invalid request data."}), 400

    full_name = data.get("fullName")
    email = data.get("email")
    if not isinstance(full_name, str) or not isinstance(email, str):
        return jsonify({"success": False, "message": "Enter a valid name and email address."}), 400

    full_name = full_name.strip()
    email = email.strip()
    if not full_name or len(full_name) > 100:
        return jsonify({
            "success": False,
            "message": "Name must be between 1 and 100 characters.",
        }), 400
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return jsonify({"success": False, "message": "Enter a valid email address."}), 400

    conn = get_db_connection()
    try:
        cursor = conn.execute(
            "UPDATE users SET full_name = ?, email = ? WHERE id = ?",
            (full_name, email, session["user_id"]),
        )
        if cursor.rowcount == 0:
            conn.rollback()
            session.clear()
            return jsonify({"success": False, "message": "Account not found."}), 404
        conn.commit()
    finally:
        conn.close()

    return jsonify({
        "success": True,
        "message": "Profile updated successfully.",
        "profile": {"fullName": full_name, "email": email},
    })


@app.route("/api/transfers")
@login_required
def recent_transfers():
    conn = get_db_connection()
    try:
        rows = conn.execute(
            """
            SELECT transfers.amount_paise, transfers.created_at,
                   CASE
                       WHEN transfers.sender_id = ? THEN recipient.username
                       ELSE sender.username
                   END AS counterparty,
                   CASE
                       WHEN transfers.sender_id = ? THEN 'sent'
                       ELSE 'received'
                   END AS direction
            FROM transfers
            JOIN users AS sender ON sender.id = transfers.sender_id
            JOIN users AS recipient ON recipient.id = transfers.recipient_id
            WHERE transfers.sender_id = ? OR transfers.recipient_id = ?
            ORDER BY transfers.id DESC
            LIMIT 10
            """,
            (
                session["user_id"],
                session["user_id"],
                session["user_id"],
                session["user_id"],
            ),
        ).fetchall()
    finally:
        conn.close()

    return jsonify({
        "success": True,
        "transfers": [
            {
                "amountPaise": row["amount_paise"],
                "createdAt": row["created_at"],
                "counterparty": row["counterparty"],
                "direction": row["direction"],
            }
            for row in rows
        ],
    })


@app.route("/api/admin/users")
@login_required
@admin_required
def admin_users():
    conn = get_db_connection()
    try:
        users = conn.execute(
            """
            SELECT id, username, full_name, email, account_number,
                   balance_paise, account_status
            FROM users
            WHERE role = 'user'
            ORDER BY id
            """
        ).fetchall()
    finally:
        conn.close()

    return jsonify({
        "success": True,
        "users": [
            {
                "id": user["id"],
                "username": user["username"],
                "fullName": user["full_name"] or user["username"],
                "email": user["email"],
                "accountNumber": user["account_number"],
                "balancePaise": user["balance_paise"],
                "status": user["account_status"],
            }
            for user in users
        ],
    })


@app.route("/api/admin/transfers")
@login_required
@admin_required
def admin_transfers():
    conn = get_db_connection()
    try:
        transfers = conn.execute(
            """
            SELECT transfers.id, transfers.sender_id, transfers.recipient_id,
                   transfers.amount_paise, transfers.created_at, transfers.reversal_of,
                   sender.username AS sender_username,
                   recipient.username AS recipient_username,
                   EXISTS(
                       SELECT 1 FROM transfers AS reversal
                       WHERE reversal.reversal_of = transfers.id
                   ) AS is_reversed
            FROM transfers
            JOIN users AS sender ON sender.id = transfers.sender_id
            JOIN users AS recipient ON recipient.id = transfers.recipient_id
            ORDER BY transfers.id DESC
            """
        ).fetchall()
    finally:
        conn.close()

    return jsonify({
        "success": True,
        "transfers": [
            {
                "id": transfer["id"],
                "sender": transfer["sender_username"],
                "recipient": transfer["recipient_username"],
                "amountPaise": transfer["amount_paise"],
                "createdAt": transfer["created_at"],
                "reversalOf": transfer["reversal_of"],
                "isReversed": bool(transfer["is_reversed"]),
            }
            for transfer in transfers
        ],
    })


@app.route("/api/admin/users/<int:user_id>/status", methods=["PUT"])
@login_required
@admin_required
def admin_update_status(user_id):
    data = read_json_body()
    status = data.get("status") if data else None
    if not isinstance(status, str) or status not in {"active", "suspended"}:
        return jsonify({
            "success": False,
            "message": "Status must be active or suspended.",
        }), 400

    conn = get_db_connection()
    try:
        editable, error_response, error_status = admin_user_is_editable(conn, user_id)
        if not editable:
            return error_response, error_status
        conn.execute(
            "UPDATE users SET account_status = ? WHERE id = ?",
            (status, user_id),
        )
        conn.commit()
    finally:
        conn.close()

    return jsonify({"success": True, "message": "Account status updated."})


@app.route("/api/admin/users/<int:user_id>/balance", methods=["PUT"])
@login_required
@admin_required
def admin_update_balance(user_id):
    data = read_json_body()
    balance_paise = parse_balance_paise(data.get("balance") if data else None)
    if balance_paise is None:
        return jsonify({
            "success": False,
            "message": "Enter a valid non-negative balance with up to two decimals.",
        }), 400

    conn = get_db_connection()
    try:
        user = conn.execute(
            "SELECT role FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if user is None:
            return jsonify({"success": False, "message": "User not found."}), 404
        if user["role"] != "user":
            return jsonify({"success": False, "message": "Admin accounts cannot be changed here."}), 403
        conn.execute(
            "UPDATE users SET balance_paise = ? WHERE id = ?",
            (balance_paise, user_id),
        )
        conn.commit()
    finally:
        conn.close()

    return jsonify({"success": True, "message": "Account balance updated."})


def admin_user_is_editable(conn, user_id):
    user = conn.execute(
        "SELECT role FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    if user is None:
        return False, jsonify({"success": False, "message": "User not found."}), 404
    if user["role"] != "user":
        return False, jsonify({
            "success": False,
            "message": "Admin accounts cannot be changed here.",
        }), 403
    return True, None, None


@app.route("/api/admin/users/<int:user_id>", methods=["DELETE"])
@login_required
@admin_required
def admin_delete_user(user_id):
    if user_id == session["user_id"]:
        return jsonify({"success": False, "message": "You cannot delete your own admin account."}), 400

    conn = get_db_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        user = conn.execute(
            "SELECT role FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if user is None:
            conn.rollback()
            return jsonify({"success": False, "message": "User not found."}), 404
        if user["role"] != "user":
            conn.rollback()
            return jsonify({"success": False, "message": "Admin accounts cannot be deleted here."}), 403
        conn.execute(
            "DELETE FROM transfers WHERE sender_id = ? OR recipient_id = ?",
            (user_id, user_id),
        )
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
    except sqlite3.Error:
        conn.rollback()
        raise
    finally:
        conn.close()

    return jsonify({
        "success": True,
        "message": "User and linked transaction history deleted.",
    })


@app.route("/api/admin/transfers/<int:transfer_id>/reverse", methods=["POST"])
@login_required
@admin_required
def admin_reverse_transfer(transfer_id):
    conn = get_db_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        transfer = conn.execute(
            """
            SELECT sender_id, recipient_id, amount_paise, reversal_of
            FROM transfers WHERE id = ?
            """,
            (transfer_id,),
        ).fetchone()
        if transfer is None:
            conn.rollback()
            return jsonify({"success": False, "message": "Transfer not found."}), 404
        if transfer["reversal_of"] is not None:
            conn.rollback()
            return jsonify({"success": False, "message": "A reversal entry cannot be reversed."}), 400
        existing_reversal = conn.execute(
            "SELECT 1 FROM transfers WHERE reversal_of = ?",
            (transfer_id,),
        ).fetchone()
        if existing_reversal:
            conn.rollback()
            return jsonify({"success": False, "message": "This transfer was already reversed."}), 409

        recipient = conn.execute(
            "SELECT balance_paise FROM users WHERE id = ?",
            (transfer["recipient_id"],),
        ).fetchone()
        if recipient is None:
            conn.rollback()
            return jsonify({"success": False, "message": "A transfer account no longer exists."}), 409
        if recipient["balance_paise"] < transfer["amount_paise"]:
            conn.rollback()
            return jsonify({
                "success": False,
                "message": "The recipient's current balance is too low to reverse this transfer.",
            }), 400

        conn.execute(
            "UPDATE users SET balance_paise = balance_paise - ? WHERE id = ?",
            (transfer["amount_paise"], transfer["recipient_id"]),
        )
        conn.execute(
            "UPDATE users SET balance_paise = balance_paise + ? WHERE id = ?",
            (transfer["amount_paise"], transfer["sender_id"]),
        )
        conn.execute(
            """
            INSERT INTO transfers (sender_id, recipient_id, amount_paise, reversal_of)
            VALUES (?, ?, ?, ?)
            """,
            (
                transfer["recipient_id"],
                transfer["sender_id"],
                transfer["amount_paise"],
                transfer_id,
            ),
        )
        conn.commit()
    except sqlite3.Error:
        conn.rollback()
        raise
    finally:
        conn.close()

    return jsonify({
        "success": True,
        "message": "Transfer reversed with a compensating ledger entry.",
    })


@app.route("/transfer", methods=["POST"])
@login_required
def transfer():
    data = read_json_body()
    if data is None:
        return jsonify({"success": False, "message": "Invalid request data."}), 400

    recipient_username = data.get("username", "")
    account_number = data.get("account_no", "")
    amount_paise = parse_amount_paise(data.get("amount"))
    if not isinstance(recipient_username, str) or not isinstance(account_number, str):
        return jsonify({
            "success": False,
            "message": "Enter a recipient username, account number, and valid positive amount.",
        }), 400
    recipient_username = recipient_username.strip()
    account_number = account_number.strip()
    if not recipient_username or not account_number or amount_paise is None:
        return jsonify({
            "success": False,
            "message": "Enter a recipient username, account number, and valid positive amount.",
        }), 400

    conn = get_db_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        sender = conn.execute(
            "SELECT id, balance_paise FROM users WHERE id = ?",
            (session["user_id"],),
        ).fetchone()
        recipient = conn.execute(
            """
            SELECT id, account_status FROM users
            WHERE username = ? AND account_number = ?
            """,
            (recipient_username, account_number),
        ).fetchone()

        if sender is None:
            conn.rollback()
            session.clear()
            return jsonify({"success": False, "message": "Sender account not found."}), 404
        if recipient is None:
            conn.rollback()
            return jsonify({
                "success": False,
                "message": "Recipient username and account number do not match.",
            }), 404
        if recipient["account_status"] != "active":
            conn.rollback()
            return jsonify({
                "success": False,
                "message": "Recipient account is suspended.",
            }), 400
        if recipient["id"] == sender["id"]:
            conn.rollback()
            return jsonify({"success": False, "message": "You cannot transfer to your own account."}), 400
        if sender["balance_paise"] < amount_paise:
            conn.rollback()
            return jsonify({"success": False, "message": "Insufficient balance."}), 400

        conn.execute(
            "UPDATE users SET balance_paise = balance_paise - ? WHERE id = ?",
            (amount_paise, sender["id"]),
        )
        conn.execute(
            "UPDATE users SET balance_paise = balance_paise + ? WHERE id = ?",
            (amount_paise, recipient["id"]),
        )
        conn.execute(
            "INSERT INTO transfers (sender_id, recipient_id, amount_paise) VALUES (?, ?, ?)",
            (sender["id"], recipient["id"], amount_paise),
        )
        conn.commit()
    except sqlite3.Error:
        conn.rollback()
        raise
    finally:
        conn.close()

    return jsonify({"success": True, "message": "Demo transfer completed successfully."})


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"success": True})


init_db()


if __name__ == "__main__":
    app.run(debug=True)
