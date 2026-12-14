import os
import secrets
import time
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash
import psycopg
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parent
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
    MAX_CONTENT_LENGTH=32 * 1024,
)

def db():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not configured. Add your Supabase PostgreSQL connection string in Render Environment Variables.")
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=15)

def init_db():
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS enquiries (
                id BIGSERIAL PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                service TEXT NOT NULL,
                budget TEXT,
                timeline TEXT,
                details TEXT NOT NULL,
                created_at TEXT NOT NULL,
                is_read INTEGER NOT NULL DEFAULT 0
            )
        """)

def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]

@app.context_processor
def inject_csrf():
    return {"csrf_token": csrf_token()}

def valid_csrf(data):
    supplied = data.get("csrf_token", "")
    expected = session.get("csrf_token", "")
    return bool(expected and supplied and secrets.compare_digest(str(supplied), str(expected)))

def clean(value, limit):
    return str(value or "").strip()[:limit]

@app.get("/")
def home():
    return render_template("index.html")

# Lightweight per-process abuse guard. Use a reverse-proxy/WAF rate limit in production too.
_recent_posts = {}
def rate_limited(ip):
    now = time.time()
    previous = [stamp for stamp in _recent_posts.get(ip, []) if now - stamp < 600]
    if len(previous) >= 5:
        _recent_posts[ip] = previous
        return True
    previous.append(now)
    _recent_posts[ip] = previous
    return False

@app.post("/api/enquiries")
def create_enquiry():
    data = request.get_json(silent=True) or {}
    if not valid_csrf(data):
        return jsonify(error="Your page session expired. Refresh the page and try again."), 400

    # Honeypot: bots often fill hidden fields; silently accept without storing.
    if clean(data.get("company_website"), 200):
        return jsonify(ok=True), 201

    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "unknown").split(",")[0].strip()
    if rate_limited(ip):
        return jsonify(error="Too many requests. Please wait a few minutes and try again."), 429

    name = clean(data.get("name"), 100)
    email = clean(data.get("email"), 160)
    service = clean(data.get("service"), 100)
    budget = clean(data.get("budget"), 50)
    timeline = clean(data.get("timeline"), 50)
    details = clean(data.get("details"), 4000)

    if not name or not email or not service or not details:
        return jsonify(error="Please complete all required fields."), 400
    if "@" not in email or "." not in email.rsplit("@", 1)[-1] or len(email) > 160:
        return jsonify(error="Please enter a valid email address."), 400

    with db() as conn:
        conn.execute(
            """INSERT INTO enquiries(name,email,service,budget,timeline,details,created_at)
               VALUES(%s,%s,%s,%s,%s,%s,%s)""",
            (name, email, service, budget, timeline, details,
             datetime.now(timezone.utc).isoformat(timespec="seconds"))
        )
    return jsonify(ok=True), 201

def owner_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("owner_logged_in"):
            return redirect(url_for("admin_login", next=request.path))
        return fn(*args, **kwargs)
    return wrapped

@app.get("/admin/login")
def admin_login():
    return render_template("admin_login.html", error=None)

@app.post("/admin/login")
def admin_login_post():
    data = request.form
    if not valid_csrf(data):
        return render_template("admin_login.html", error="Session expired. Refresh and try again."), 400
    password = os.environ.get("ADMIN_PASSWORD", "")
    password_hash = os.environ.get("ADMIN_PASSWORD_HASH", "")
    supplied = data.get("password", "")
    valid = bool(password and secrets.compare_digest(supplied, password))
    if password_hash:
        valid = check_password_hash(password_hash, supplied)
    if not valid:
        return render_template("admin_login.html", error="Incorrect password."), 401
    session.clear()
    session["owner_logged_in"] = True
    session["csrf_token"] = secrets.token_urlsafe(32)
    return redirect(url_for("admin_inbox"))

@app.get("/admin")
def admin():
    if not session.get("owner_logged_in"):
        return redirect(url_for("admin_login"))
    return redirect(url_for("admin_inbox"))

@app.get("/admin/inbox")
@owner_required
def admin_inbox():
    with db() as conn:
        messages = conn.execute("SELECT * FROM enquiries ORDER BY id DESC").fetchall()
        unread = conn.execute("SELECT COUNT(*) FROM enquiries WHERE is_read=0").fetchone()[0]
    return render_template("admin_inbox.html", messages=messages, unread=unread)

@app.post("/admin/messages/<int:message_id>/read")
@owner_required
def mark_read(message_id):
    if not valid_csrf(request.form):
        abort(400)
    with db() as conn:
        conn.execute("UPDATE enquiries SET is_read=1 WHERE id=%s", (message_id,))
    return redirect(url_for("admin_inbox"))

@app.post("/admin/messages/<int:message_id>/delete")
@owner_required
def delete_message(message_id):
    if not valid_csrf(request.form):
        abort(400)
    with db() as conn:
        conn.execute("DELETE FROM enquiries WHERE id=%s", (message_id,))
    return redirect(url_for("admin_inbox"))

@app.post("/admin/logout")
@owner_required
def logout():
    if not valid_csrf(request.form):
        abort(400)
    session.clear()
    return redirect(url_for("home"))

@app.errorhandler(413)
def too_large(_error):
    return jsonify(error="Your message is too large. Please shorten it and try again."), 413

init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=False)
    
