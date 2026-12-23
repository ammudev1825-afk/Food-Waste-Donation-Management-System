
import sqlite3
import io
import csv
import uuid
from datetime import datetime
from functools import wraps

import qrcode
from flask import (
    Flask, request, redirect, url_for, session,
    flash, render_template_string, send_file, abort
)
from markupsafe import Markup
from werkzeug.security import generate_password_hash, check_password_hash


# =========================================================
# APPLICATION SETTINGS
# =========================================================

app = Flask(__name__)
app.secret_key = "FoodShare-College-Project-2026-Change-This"

# NEW database: keeps your old foodshare.db untouched
DB_NAME = "foodshare_final.db"


# =========================================================
# DATABASE
# =========================================================

def get_db():
    con = sqlite3.connect(DB_NAME)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def init_db():
    con = get_db()

    con.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'Donor',
            created_at TEXT
        );

        CREATE TABLE IF NOT EXISTS donations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            food_name TEXT NOT NULL,
            category TEXT,
            quantity TEXT,
            location TEXT,
            expiry TEXT,
            description TEXT,
            status TEXT NOT NULL DEFAULT 'Available',
            created_at TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            donation_id INTEGER NOT NULL,
            volunteer_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            qr_token TEXT UNIQUE,
            collected_at TEXT,
            created_at TEXT,
            FOREIGN KEY(donation_id) REFERENCES donations(id),
            FOREIGN KEY(volunteer_id) REFERENCES users(id)
        );
    """)

    admin = con.execute(
        "SELECT id FROM users WHERE email=?",
        ("admin@foodshare.com",)
    ).fetchone()

    if not admin:
        con.execute("""
            INSERT INTO users(name,email,password,role,created_at)
            VALUES(?,?,?,?,?)
        """, (
            "Administrator",
            "admin@foodshare.com",
            generate_password_hash("Admin@123"),
            "Admin",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

    con.commit()
    con.close()


def update_expired_food():
    con = get_db()
    con.execute("""
        UPDATE donations
        SET status='Expired'
        WHERE expiry IS NOT NULL
        AND expiry != ''
        AND datetime(expiry) < datetime('now','localtime')
        AND status='Available'
    """)
    con.commit()
    con.close()


# =========================================================
# LOGIN AND PERMISSIONS
# =========================================================

def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please login first.")
            return redirect(url_for("login"))
        return func(*args, **kwargs)
    return wrapper


def role_required(*roles):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            if not session.get("user_id"):
                return redirect(url_for("login"))
            if session.get("role") not in roles:
                abort(403)
            return func(*args, **kwargs)
        return wrapper
    return decorator


# =========================================================
# COMMON HTML TEMPLATE
# =========================================================

BASE = """
<!DOCTYPE html>
<html>
<head>
    <title>{{ title }} | FoodShare</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">

    <style>
        * { box-sizing: border-box; }

        body {
            margin: 0;
            font-family: Arial, sans-serif;
            background: #f3f7f4;
            color: #26352c;
        }

        nav {
            background: #145c3b;
            padding: 17px 5%;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
        }

        nav a {
            color: white;
            text-decoration: none;
            margin: 5px 8px;
            font-weight: bold;
        }

        .brand { font-size: 23px; }

        .container {
            width: 92%;
            max-width: 1150px;
            margin: 30px auto;
        }

        .card {
            background: white;
            padding: 24px;
            border-radius: 12px;
            box-shadow: 0 3px 14px #0000000c;
            margin-bottom: 20px;
        }

        h1, h2, h3 { color: #145c3b; }

        input, select, textarea {
            width: 100%;
            padding: 12px;
            margin: 8px 0 15px;
            border: 1px solid #ccd8cf;
            border-radius: 7px;
        }

        textarea { min-height: 90px; }

        button, .btn {
            display: inline-block;
            background: #16834f;
            color: white;
            padding: 10px 16px;
            border: none;
            border-radius: 7px;
            text-decoration: none;
            cursor: pointer;
            margin: 3px;
        }

        .danger { background: #c0392b; }
        .secondary { background: #536b5c; }

        .grid {
            display: grid;
            grid-template-columns: repeat(auto-fit,minmax(190px,1fr));
            gap: 18px;
        }

        .stat {
            background: #e4f3e9;
            border-radius: 12px;
            padding: 22px;
        }

        .stat strong {
            display: block;
            font-size: 28px;
            color: #145c3b;
        }

        .message {
            background: #fff3cd;
            padding: 12px;
            border-radius: 7px;
            margin-bottom: 10px;
        }

        table {
            width: 100%;
            border-collapse: collapse;
            background: white;
        }

        th, td {
            padding: 12px;
            border-bottom: 1px solid #e1e8e3;
            text-align: left;
        }

        th { background: #e6f2e9; }

        footer {
            text-align: center;
            padding: 25px;
            color: #718078;
        }

        @media(max-width:650px) {
            nav { display: block; }
            table { font-size: 12px; }
            th, td { padding: 7px; }
        }
    </style>
</head>

<body>

<nav>
    <a class="brand" href="{{ url_for('home') }}">🍃 FoodShare</a>

    <div>
        <a href="{{ url_for('home') }}">Home</a>

        {% if session.get('user_id') %}
            <a href="{{ url_for('dashboard') }}">Dashboard</a>
            <a href="{{ url_for('donations') }}">Donations</a>
            <a href="{{ url_for('requests_page') }}">Requests</a>
            <a href="{{ url_for('history') }}">History</a>

            {% if session.get('role') == 'Admin' %}
                <a href="{{ url_for('reports') }}">Reports</a>
                <a href="{{ url_for('users') }}">Users</a>
            {% endif %}

            <a href="{{ url_for('logout') }}">Logout</a>
        {% else %}
            <a href="{{ url_for('login') }}">Login</a>
            <a href="{{ url_for('register') }}">Register</a>
        {% endif %}
    </div>
</nav>

<div class="container">
    {% with messages = get_flashed_messages() %}
        {% for message in messages %}
            <div class="message">{{ message }}</div>
        {% endfor %}
    {% endwith %}

    {{ content|safe }}
</div>

<footer>FoodShare © 2026 | Share Food, Spread Happiness</footer>

</body>
</html>
"""


def page(title, template, **context):
    rendered = render_template_string(template, **context)
    return render_template_string(
        BASE,
        title=title,
        content=Markup(rendered)
    )


# =========================================================
# HOME
# =========================================================

@app.route("/")
def home():
    con = get_db()

    total = con.execute(
        "SELECT COUNT(*) FROM donations"
    ).fetchone()[0]

    available = con.execute(
        "SELECT COUNT(*) FROM donations WHERE status='Available'"
    ).fetchone()[0]

    collected = con.execute(
        "SELECT COUNT(*) FROM donations WHERE status='Collected'"
    ).fetchone()[0]

    con.close()

    template = """
    <div class="card">
        <h1>Welcome to FoodShare 🍃</h1>
        <h3>Donate Food. Reduce Waste. Help People.</h3>

        <p>
            FoodShare connects food donors with volunteers and people
            who need food. It helps reduce food waste and supports
            the community.
        </p>

        {% if session.get('user_id') %}
            <a class="btn" href="{{ url_for('dashboard') }}">Dashboard</a>
        {% else %}
            <a class="btn" href="{{ url_for('register') }}">Get Started</a>
            <a class="btn secondary" href="{{ url_for('login') }}">Login</a>
        {% endif %}
    </div>

    <div class="grid">
        <div class="stat"><strong>{{ total }}</strong>Total Donations</div>
        <div class="stat"><strong>{{ available }}</strong>Available Food</div>
        <div class="stat"><strong>{{ collected }}</strong>Collected Donations</div>
    </div>
    """

    return page(
        "Home", template,
        total=total,
        available=available,
        collected=collected
    )


# =========================================================
# REGISTER
# =========================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        role = request.form["role"]

        if not name or not email:
            flash("Please enter your name and email.")
            return redirect(url_for("register"))

        if len(password) < 6:
            flash("Password must have at least 6 characters.")
            return redirect(url_for("register"))

        if role not in ["Donor", "Volunteer"]:
            flash("Invalid account type.")
            return redirect(url_for("register"))

        con = get_db()

        try:
            con.execute("""
                INSERT INTO users(name,email,password,role,created_at)
                VALUES(?,?,?,?,?)
            """, (
                name,
                email,
                generate_password_hash(password),
                role,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ))

            con.commit()
            flash("Registration successful. Please login.")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("This email is already registered.")

        finally:
            con.close()

    template = """
    <div class="card">
        <h2>Create Account</h2>

        <form method="POST">
            <label>Full Name</label>
            <input name="name" required>

            <label>Email</label>
            <input type="email" name="email" required>

            <label>Password</label>
            <input type="password" name="password" minlength="6" required>

            <label>Account Type</label>
            <select name="role">
                <option value="Donor">Donor</option>
                <option value="Volunteer">Volunteer</option>
            </select>

            <button>Create Account</button>
        </form>
    </div>
    """

    return page("Register", template)


# =========================================================
# LOGIN
# =========================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        con = get_db()
        user = con.execute(
            "SELECT * FROM users WHERE email=?",
            (email,)
        ).fetchone()
        con.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]

            flash("Login successful.")
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.")

    template = """
    <div class="card">
        <h2>Login</h2>

        <form method="POST">
            <label>Email</label>
            <input type="email" name="email" required>

            <label>Password</label>
            <input type="password" name="password" required>

            <button>Login</button>
        </form>
    </div>
    """

    return page("Login", template)


# =========================================================
# LOGOUT
# =========================================================

@app.route("/logout")
def logout():
    session.clear()
    flash("You have logged out.")
    return redirect(url_for("home"))


# =========================================================
# DASHBOARD
# =========================================================

@app.route("/dashboard")
@login_required
def dashboard():

    update_expired_food()
    con = get_db()
    role = session["role"]

    if role == "Admin":
        total = con.execute(
            "SELECT COUNT(*) FROM donations"
        ).fetchone()[0]

    elif role == "Donor":
        total = con.execute(
            "SELECT COUNT(*) FROM donations WHERE user_id=?",
            (session["user_id"],)
        ).fetchone()[0]

    else:
        total = con.execute(
            "SELECT COUNT(*) FROM requests WHERE volunteer_id=?",
            (session["user_id"],)
        ).fetchone()[0]

    available = con.execute(
        "SELECT COUNT(*) FROM donations WHERE status='Available'"
    ).fetchone()[0]

    collected = con.execute(
        "SELECT COUNT(*) FROM donations WHERE status='Collected'"
    ).fetchone()[0]

    expired = con.execute(
        "SELECT COUNT(*) FROM donations WHERE status='Expired'"
    ).fetchone()[0]

    requested = con.execute(
        "SELECT COUNT(*) FROM donations WHERE status='Requested'"
    ).fetchone()[0]

    con.close()

    template = """
    <h1>Hello, {{ name }} 👋</h1>
    <p>Account Type: <b>{{ role }}</b></p>

    <div class="grid">
        <div class="stat"><strong>{{ total }}</strong>
            {% if role == 'Volunteer' %}My Requests{% else %}My Donations{% endif %}
        </div>
        <div class="stat"><strong>{{ available }}</strong>Available Food</div>
        <div class="stat"><strong>{{ requested }}</strong>Requested</div>
        <div class="stat"><strong>{{ collected }}</strong>Collected</div>
        <div class="stat"><strong>{{ expired }}</strong>Expired</div>
    </div>

    <div class="card">
        <h2>Quick Actions</h2>

        {% if role in ['Donor','Admin'] %}
            <a class="btn" href="{{ url_for('add_donation') }}">Add Donation</a>
        {% endif %}

        <a class="btn secondary" href="{{ url_for('donations') }}">Browse Donations</a>
        <a class="btn secondary" href="{{ url_for('requests_page') }}">Requests</a>

        {% if role == 'Admin' %}
            <a class="btn" href="{{ url_for('reports') }}">Impact Reports</a>
            <a class="btn" href="{{ url_for('users') }}">Manage Users</a>
        {% endif %}
    </div>
    """

    return page(
        "Dashboard", template,
        name=session["name"],
        role=role,
        total=total,
        available=available,
        requested=requested,
        collected=collected,
        expired=expired
    )


# =========================================================
# ADD DONATION
# =========================================================

@app.route("/donate", methods=["GET", "POST"])
@login_required
@role_required("Donor", "Admin")
def add_donation():

    if request.method == "POST":

        expiry = request.form["expiry"].replace("T", " ")

        con = get_db()

        con.execute("""
            INSERT INTO donations(
                user_id,food_name,category,quantity,
                location,expiry,description,status,created_at
            )
            VALUES(?,?,?,?,?,?,?,?,?)
        """, (
            session["user_id"],
            request.form["food_name"].strip(),
            request.form["category"],
            request.form["quantity"].strip(),
            request.form["location"].strip(),
            expiry,
            request.form["description"].strip(),
            "Available",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

        con.commit()
        con.close()

        flash("Food donation submitted successfully!")
        return redirect(url_for("donations"))

    template = """
    <div class="card">
        <h2>Donate Food</h2>

        <form method="POST">
            <label>Food Name</label>
            <input name="food_name" required>

            <label>Food Category</label>
            <select name="category">
                <option>Cooked Food</option>
                <option>Fruits</option>
                <option>Vegetables</option>
                <option>Packaged Food</option>
                <option>Bakery Items</option>
                <option>Other</option>
            </select>

            <label>Quantity</label>
            <input name="quantity" placeholder="Example: 10 plates" required>

            <label>Pickup Location</label>
            <input name="location" required>

            <label>Expiry Date and Time</label>
            <input type="datetime-local" name="expiry" required>

            <label>Description</label>
            <textarea name="description"></textarea>

            <button type="submit">Submit Donation</button>
        </form>
    </div>
    """

    return page("Donate Food", template)


# =========================================================
# VIEW AND SEARCH DONATIONS
# =========================================================

@app.route("/donations")
@login_required
def donations():

    update_expired_food()

    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()

    query = """
        SELECT d.*,u.name AS donor_name
        FROM donations d
        LEFT JOIN users u ON u.id=d.user_id
        WHERE 1=1
    """

    params = []

    if search:
        query += """
            AND (
                d.food_name LIKE ?
                OR d.category LIKE ?
                OR d.location LIKE ?
            )
        """
        term = f"%{search}%"
        params.extend([term, term, term])

    if status:
        query += " AND d.status=?"
        params.append(status)

    query += " ORDER BY d.id DESC"

    con = get_db()
    rows = con.execute(query, params).fetchall()
    con.close()

    template = """
    <div class="card">
        <h2>Food Donations</h2>

        <form method="GET">
            <input name="search"
                   placeholder="Search food or location"
                   value="{{ search }}">

            <select name="status">
                <option value="">All Statuses</option>
                {% for s in ['Available','Requested','Collected','Expired'] %}
                    <option value="{{ s }}"
                        {% if status==s %}selected{% endif %}>
                        {{ s }}
                    </option>
                {% endfor %}
            </select>

            <button>Search</button>
        </form>

        {% if session.get('role') in ['Donor','Admin'] %}
            <a class="btn" href="{{ url_for('add_donation') }}">+ Add Donation</a>
        {% endif %}
    </div>

    {% for d in rows %}
    <div class="card">
        <h3>{{ d.food_name }}</h3>
        <p><b>Category:</b> {{ d.category }}</p>
        <p><b>Quantity:</b> {{ d.quantity }}</p>
        <p><b>Location:</b> {{ d.location }}</p>
        <p><b>Donor:</b> {{ d.donor_name or 'Unknown' }}</p>
        <p><b>Expiry:</b> {{ d.expiry }}</p>
        <p><b>Status:</b> {{ d.status }}</p>
        <p>{{ d.description or '' }}</p>

        {% if d.status == 'Available' and session.get('role') == 'Volunteer' %}
            <a class="btn"
               href="{{ url_for('request_food', donation_id=d.id) }}">
               Request Pickup
            </a>
        {% endif %}

        {% if session.get('role') == 'Admin'
          or (session.get('role') == 'Donor'
          and d.user_id == session.get('user_id')) %}

            <a class="btn secondary"
               href="{{ url_for('edit_donation', donation_id=d.id) }}">
               Edit
            </a>

            <form method="POST"
                action="{{ url_for('delete_donation', donation_id=d.id) }}"
                style="display:inline">
                <button class="danger"
                    onclick="return confirm('Delete this donation?')">
                    Delete
                </button>
            </form>
        {% endif %}
    </div>
    {% else %}
        <div class="card">No donations found.</div>
    {% endfor %}
    """

    return page(
        "Donations", template,
        rows=rows,
        search=search,
        status=status
    )


# =========================================================
# EDIT DONATION
# =========================================================

@app.route("/donation/edit/<int:donation_id>", methods=["GET", "POST"])
@login_required
def edit_donation(donation_id):

    con = get_db()

    donation = con.execute(
        "SELECT * FROM donations WHERE id=?",
        (donation_id,)
    ).fetchone()

    if not donation:
        con.close()
        abort(404)

    if session["role"] != "Admin" and donation["user_id"] != session["user_id"]:
        con.close()
        abort(403)

    if request.method == "POST":

        expiry = request.form["expiry"].replace("T", " ")

        con.execute("""
            UPDATE donations
            SET food_name=?,category=?,quantity=?,
                location=?,expiry=?,description=?
            WHERE id=?
        """, (
            request.form["food_name"],
            request.form["category"],
            request.form["quantity"],
            request.form["location"],
            expiry,
            request.form["description"],
            donation_id
        ))

        con.commit()
        con.close()

        flash("Donation updated successfully.")
        return redirect(url_for("donations"))

    con.close()

    expiry_value = (donation["expiry"] or "").replace(" ", "T")[:16]

    template = """
    <div class="card">
        <h2>Edit Donation</h2>

        <form method="POST">
            <label>Food Name</label>
            <input name="food_name" value="{{ d.food_name }}" required>

            <label>Category</label>
            <input name="category" value="{{ d.category or '' }}">

            <label>Quantity</label>
            <input name="quantity" value="{{ d.quantity or '' }}" required>

            <label>Location</label>
            <input name="location" value="{{ d.location or '' }}" required>

            <label>Expiry</label>
            <input type="datetime-local" name="expiry"
                   value="{{ expiry_value }}" required>

            <label>Description</label>
            <textarea name="description">{{ d.description or '' }}</textarea>

            <button>Save Changes</button>
        </form>
    </div>
    """

    return page(
        "Edit Donation", template,
        d=donation,
        expiry_value=expiry_value
    )


# =========================================================
# DELETE DONATION
# =========================================================

@app.route("/donation/delete/<int:donation_id>", methods=["POST"])
@login_required
def delete_donation(donation_id):

    con = get_db()

    donation = con.execute(
        "SELECT * FROM donations WHERE id=?",
        (donation_id,)
    ).fetchone()

    if not donation:
        con.close()
        abort(404)

    if session["role"] != "Admin" and donation["user_id"] != session["user_id"]:
        con.close()
        abort(403)

    con.execute(
        "DELETE FROM requests WHERE donation_id=?",
        (donation_id,)
    )

    con.execute(
        "DELETE FROM donations WHERE id=?",
        (donation_id,)
    )

    con.commit()
    con.close()

    flash("Donation deleted.")
    return redirect(url_for("donations"))


# =========================================================
# VOLUNTEER REQUEST
# =========================================================

@app.route("/request/<int:donation_id>")
@login_required
@role_required("Volunteer")
def request_food(donation_id):

    con = get_db()

    donation = con.execute(
        "SELECT * FROM donations WHERE id=?",
        (donation_id,)
    ).fetchone()

    if not donation or donation["status"] != "Available":
        con.close()
        flash("This donation is not available.")
        return redirect(url_for("donations"))

    existing = con.execute("""
        SELECT id FROM requests
        WHERE donation_id=?
        AND status IN ('Pending','Approved')
    """, (donation_id,)).fetchone()

    if existing:
        con.close()
        flash("This food already has an active pickup request.")
        return redirect(url_for("donations"))

    con.execute("""
        INSERT INTO requests(
            donation_id,volunteer_id,status,created_at
        )
        VALUES(?,?,?,?)
    """, (
        donation_id,
        session["user_id"],
        "Pending",
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))

    con.execute("""
        UPDATE donations SET status='Requested'
        WHERE id=?
    """, (donation_id,))

    con.commit()
    con.close()

    flash("Pickup request submitted.")
    return redirect(url_for("requests_page"))


# =========================================================
# VIEW REQUESTS
# =========================================================

@app.route("/requests")
@login_required
def requests_page():

    con = get_db()

    query = """
        SELECT r.*,d.food_name,d.location,
               u.name AS volunteer_name
        FROM requests r
        JOIN donations d ON d.id=r.donation_id
        JOIN users u ON u.id=r.volunteer_id
    """

    params = []

    if session["role"] != "Admin":
        query += " WHERE r.volunteer_id=?"
        params.append(session["user_id"])

    query += " ORDER BY r.id DESC"

    rows = con.execute(query, params).fetchall()
    con.close()

    template = """
    <h2>Donation Requests</h2>

    {% for r in rows %}
    <div class="card">
        <h3>{{ r.food_name }}</h3>
        <p><b>Volunteer:</b> {{ r.volunteer_name }}</p>
        <p><b>Location:</b> {{ r.location }}</p>
        <p><b>Status:</b> {{ r.status }}</p>

        {% if r.status == 'Approved' and session.get('role') == 'Admin' %}
            <a class="btn"
               href="{{ url_for('qr_page', request_id=r.id) }}">
               Generate Pickup QR
            </a>
        {% endif %}

        {% if session.get('role') == 'Admin' and r.status == 'Pending' %}
            <form method="POST"
                action="{{ url_for('request_action', request_id=r.id, action='approve') }}"
                style="display:inline">
                <button>Approve</button>
            </form>

            <form method="POST"
                action="{{ url_for('request_action', request_id=r.id, action='reject') }}"
                style="display:inline">
                <button class="danger">Reject</button>
            </form>
        {% endif %}
    </div>
    {% else %}
        <div class="card">No requests found.</div>
    {% endfor %}
    """

    return page("Requests", template, rows=rows)


# =========================================================
# ADMIN APPROVE OR REJECT
# =========================================================

@app.route("/request/action/<int:request_id>/<action>", methods=["POST"])
@login_required
@role_required("Admin")
def request_action(request_id, action):

    if action not in ["approve", "reject"]:
        abort(400)

    con = get_db()

    row = con.execute(
        "SELECT * FROM requests WHERE id=?",
        (request_id,)
    ).fetchone()

    if not row:
        con.close()
        abort(404)

    if row["status"] != "Pending":
        con.close()
        flash("This request has already been processed.")
        return redirect(url_for("requests_page"))

    if action == "approve":

        token = uuid.uuid4().hex

        con.execute("""
            UPDATE requests
            SET status='Approved',qr_token=?
            WHERE id=?
        """, (token, request_id))

        flash("Request approved.")

    else:

        con.execute("""
            UPDATE requests SET status='Rejected'
            WHERE id=?
        """, (request_id,))

        con.execute("""
            UPDATE donations SET status='Available'
            WHERE id=?
        """, (row["donation_id"],))

        flash("Request rejected.")

    con.commit()
    con.close()

    return redirect(url_for("requests_page"))


# =========================================================
# QR CODE GENERATION
# =========================================================

@app.route("/qr/<int:request_id>")
@login_required
@role_required("Admin")
def qr_page(request_id):

    con = get_db()

    row = con.execute("""
        SELECT r.*,d.food_name
        FROM requests r
        JOIN donations d ON d.id=r.donation_id
        WHERE r.id=?
    """, (request_id,)).fetchone()

    con.close()

    if not row or row["status"] != "Approved" or not row["qr_token"]:
        abort(404)

    verify_url = url_for(
        "verify_pickup",
        token=row["qr_token"],
        _external=True
    )

    qr = qrcode.make(verify_url)
    image = io.BytesIO()
    qr.save(image, format="PNG")
    image.seek(0)

    return send_file(
        image,
        mimetype="image/png",
        download_name="foodshare_qr.png"
    )


# =========================================================
# QR PICKUP VERIFICATION
# =========================================================

@app.route("/verify/<token>", methods=["GET", "POST"])
@login_required
@role_required("Admin")
def verify_pickup(token):

    con = get_db()

    row = con.execute("""
        SELECT r.*,d.food_name
        FROM requests r
        JOIN donations d ON d.id=r.donation_id
        WHERE r.qr_token=?
    """, (token,)).fetchone()

    if not row:
        con.close()
        return "Invalid QR code", 404

    if request.method == "POST" and row["status"] == "Approved":

        con.execute("""
            UPDATE requests
            SET status='Collected',collected_at=?
            WHERE id=?
        """, (
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            row["id"]
        ))

        con.execute("""
            UPDATE donations SET status='Collected'
            WHERE id=(
                SELECT donation_id FROM requests WHERE id=?
            )
        """, (row["id"],))

        con.commit()
        con.close()

        flash("Pickup successfully verified.")
        return redirect(url_for("requests_page"))

    con.close()

    template = """
    <div class="card">
        <h2>QR Pickup Verification</h2>
        <h3>{{ row.food_name }}</h3>
        <p>Request Status: <b>{{ row.status }}</b></p>

        {% if row.status == 'Approved' %}
            <form method="POST">
                <button>Confirm Food Collection</button>
            </form>
        {% elif row.status == 'Collected' %}
            <p>Food has already been collected.</p>
        {% else %}
            <p>This request cannot be verified.</p>
        {% endif %}
    </div>
    """

    return page("Verify Pickup", template, row=row)


# =========================================================
# DONATION HISTORY
# =========================================================

@app.route("/history")
@login_required
def history():

    con = get_db()

    if session["role"] == "Admin":

        rows = con.execute("""
            SELECT d.food_name,d.status,
                   d.created_at AS event_date,
                   'Donation' AS activity
            FROM donations d

            UNION ALL

            SELECT d.food_name,r.status,
                   COALESCE(r.collected_at,r.created_at),
                   'Pickup Request'
            FROM requests r
            JOIN donations d ON d.id=r.donation_id

            ORDER BY event_date DESC
        """).fetchall()

    elif session["role"] == "Donor":

        rows = con.execute("""
            SELECT food_name,status,
                   created_at AS event_date,
                   'Donation' AS activity
            FROM donations
            WHERE user_id=?
            ORDER BY event_date DESC
        """, (session["user_id"],)).fetchall()

    else:

        rows = con.execute("""
            SELECT d.food_name,r.status,
                   COALESCE(r.collected_at,r.created_at) AS event_date,
                   'Pickup Request' AS activity
            FROM requests r
            JOIN donations d ON d.id=r.donation_id
            WHERE r.volunteer_id=?
            ORDER BY event_date DESC
        """, (session["user_id"],)).fetchall()

    con.close()

    template = """
    <div class="card">
        <h2>Donation History</h2>
        <a class="btn" href="{{ url_for('download_history') }}">Download CSV</a>
    </div>

    <div class="card">
        <table>
            <tr>
                <th>Food</th>
                <th>Activity</th>
                <th>Status</th>
                <th>Date</th>
            </tr>

            {% for r in rows %}
            <tr>
                <td>{{ r.food_name }}</td>
                <td>{{ r.activity }}</td>
                <td>{{ r.status }}</td>
                <td>{{ r.event_date or '-' }}</td>
            </tr>
            {% else %}
            <tr><td colspan="4">No history available.</td></tr>
            {% endfor %}
        </table>
    </div>
    """

    return page("History", template, rows=rows)


# =========================================================
# CSV DOWNLOAD
# =========================================================

@app.route("/history/csv")
@login_required
def download_history():

    con = get_db()

    if session["role"] == "Admin":

        rows = con.execute("""
            SELECT d.food_name,d.status,
                   d.created_at AS event_date,
                   'Donation' AS activity
            FROM donations d

            UNION ALL

            SELECT d.food_name,r.status,
                   COALESCE(r.collected_at,r.created_at),
                   'Pickup Request'
            FROM requests r
            JOIN donations d ON d.id=r.donation_id
        """).fetchall()

    elif session["role"] == "Donor":

        rows = con.execute("""
            SELECT food_name,status,created_at AS event_date,
                   'Donation' AS activity
            FROM donations WHERE user_id=?
        """, (session["user_id"],)).fetchall()

    else:

        rows = con.execute("""
            SELECT d.food_name,r.status,
                   COALESCE(r.collected_at,r.created_at) AS event_date,
                   'Pickup Request' AS activity
            FROM requests r
            JOIN donations d ON d.id=r.donation_id
            WHERE r.volunteer_id=?
        """, (session["user_id"],)).fetchall()

    con.close()

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow(["Food Name", "Status", "Date", "Activity"])

    for row in rows:
        writer.writerow([
            row["food_name"],
            row["status"],
            row["event_date"],
            row["activity"]
        ])

    file_data = io.BytesIO(output.getvalue().encode("utf-8-sig"))
    file_data.seek(0)

    return send_file(
        file_data,
        mimetype="text/csv",
        as_attachment=True,
        download_name="foodshare_history.csv"
    )


# =========================================================
# ADMIN IMPACT REPORTS
# =========================================================

@app.route("/reports")
@login_required
@role_required("Admin")
def reports():

    con = get_db()

    total = con.execute(
        "SELECT COUNT(*) FROM donations"
    ).fetchone()[0]

    collected = con.execute(
        "SELECT COUNT(*) FROM donations WHERE status='Collected'"
    ).fetchone()[0]

    available = con.execute(
        "SELECT COUNT(*) FROM donations WHERE status='Available'"
    ).fetchone()[0]

    requested = con.execute(
        "SELECT COUNT(*) FROM donations WHERE status='Requested'"
    ).fetchone()[0]

    expired = con.execute(
        "SELECT COUNT(*) FROM donations WHERE status='Expired'"
    ).fetchone()[0]

    categories = con.execute("""
        SELECT category,COUNT(*) AS count
        FROM donations
        GROUP BY category
    """).fetchall()

    con.close()

    labels = [r["category"] or "Other" for r in categories]
    values = [r["count"] for r in categories]

    template = """
    <h2>FoodShare Impact Dashboard</h2>

    <div class="grid">
        <div class="stat"><strong>{{ total }}</strong>Total Donations</div>
        <div class="stat"><strong>{{ collected }}</strong>Collected</div>
        <div class="stat"><strong>{{ available }}</strong>Available</div>
        <div class="stat"><strong>{{ requested }}</strong>Requested</div>
        <div class="stat"><strong>{{ expired }}</strong>Expired</div>
    </div>

    <div class="card">
        <h3>Donation Status Chart</h3>
        <canvas id="statusChart"></canvas>
    </div>

    <div class="card">
        <h3>Food Category Chart</h3>
        <canvas id="categoryChart"></canvas>
    </div>

    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>

    <script>
        new Chart(document.getElementById('statusChart'), {
            type: 'bar',
            data: {
                labels: ['Collected','Available','Requested','Expired'],
                datasets: [{
                    label: 'Donations',
                    data: [
                        {{ collected }},
                        {{ available }},
                        {{ requested }},
                        {{ expired }}
                    ]
                }]
            },
            options: {responsive:true}
        });

        new Chart(document.getElementById('categoryChart'), {
            type: 'pie',
            data: {
                labels: {{ labels|tojson }},
                datasets: [{
                    data: {{ values|tojson }}
                }]
            },
            options: {responsive:true}
        });
    </script>
    """

    return page(
        "Reports", template,
        total=total,
        collected=collected,
        available=available,
        requested=requested,
        expired=expired,
        labels=labels,
        values=values
    )


# =========================================================
# ADMIN USER MANAGEMENT
# =========================================================

@app.route("/users")
@login_required
@role_required("Admin")
def users():

    con = get_db()

    rows = con.execute("""
        SELECT id,name,email,role
        FROM users
        ORDER BY id
    """).fetchall()

    con.close()

    template = """
    <div class="card">
        <h2>User Management</h2>

        <table>
            <tr>
                <th>Name</th>
                <th>Email</th>
                <th>Role</th>
                <th>Actions</th>
            </tr>

            {% for u in rows %}
            <tr>
                <td>{{ u.name }}</td>
                <td>{{ u.email }}</td>
                <td>{{ u.role }}</td>
                <td>
                    {% if u.id != session.get('user_id') %}

                        <form method="POST"
                            action="{{ url_for('change_role', user_id=u.id) }}">

                            <select name="role">
                                <option value="Donor">Donor</option>
                                <option value="Volunteer">Volunteer</option>
                                <option value="Admin">Admin</option>
                            </select>

                            <button>Update Role</button>
                        </form>

                        <form method="POST"
                            action="{{ url_for('delete_user', user_id=u.id) }}"
                            onsubmit="return confirm('Delete this user?')">

                            <button class="danger">Delete User</button>
                        </form>

                    {% else %}
                        Current Admin
                    {% endif %}
                </td>
            </tr>
            {% endfor %}
        </table>
    </div>
    """

    return page("Users", template, rows=rows)


@app.route("/user/role/<int:user_id>", methods=["POST"])
@login_required
@role_required("Admin")
def change_role(user_id):

    role = request.form["role"]

    if role not in ["Admin", "Donor", "Volunteer"]:
        abort(400)

    con = get_db()

    con.execute(
        "UPDATE users SET role=? WHERE id=?",
        (role, user_id)
    )

    con.commit()
    con.close()

    flash("User role updated.")
    return redirect(url_for("users"))


@app.route("/user/delete/<int:user_id>", methods=["POST"])
@login_required
@role_required("Admin")
def delete_user(user_id):

    if user_id == session["user_id"]:
        flash("You cannot delete your own account.")
        return redirect(url_for("users"))

    con = get_db()

    con.execute("""
        DELETE FROM requests
        WHERE volunteer_id=?
        OR donation_id IN (
            SELECT id FROM donations WHERE user_id=?
        )
    """, (user_id, user_id))

    con.execute(
        "DELETE FROM donations WHERE user_id=?",
        (user_id,)
    )

    con.execute(
        "DELETE FROM users WHERE id=?",
        (user_id,)
    )

    con.commit()
    con.close()

    flash("User and related records deleted.")
    return redirect(url_for("users"))


# =========================================================
# ABOUT AND CONTACT
# =========================================================

@app.route("/about")
def about():
    template = """
    <div class="card">
        <h2>About FoodShare</h2>
        <p>
            FoodShare is a food donation management system that
            connects donors and volunteers to reduce food waste.
        </p>
        <p>
            It provides food donation management, pickup requests,
            expiry alerts, QR verification and impact reports.
        </p>
    </div>
    """
    return page("About", template)


@app.route("/contact")
def contact():
    template = """
    <div class="card">
        <h2>Contact FoodShare</h2>
        <p>For project-related information, contact the FoodShare team.</p>
        <p>Email: foodshare@example.com</p>
    </div>
    """
    return page("Contact", template)


# =========================================================
# ERROR PAGES
# =========================================================

@app.errorhandler(403)
def forbidden(error):
    return page(
        "Access Denied",
        "<div class='card'><h2>Access Denied</h2><p>You do not have permission to access this page.</p></div>"
    ), 403


@app.errorhandler(404)
def not_found(error):
    return page(
        "Not Found",
        "<div class='card'><h2>Page Not Found</h2><p>The requested page does not exist.</p></div>"
    ), 404


# =========================================================
# START APPLICATION
# =========================================================

if __name__ == "__main__":
    init_db()
    update_expired_food()
    app.run(debug=True)
