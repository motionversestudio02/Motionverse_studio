# MotionVerse Studio

A responsive Flask website with a working customer enquiry form and a password-protected owner inbox.

## Features
- Responsive studio homepage and service sections.
- Customer project enquiry form with server-side validation.
- Enquiries saved to SQLite (not just emailed from the browser).
- Private `/admin` inbox with unread count, mark-as-read, delete, and reply-by-email links.
- CSRF token checks, honeypot field, basic per-IP rate limiting, and secure session-cookie options.

## Run locally
1. Install Python 3.10+.
2. Create and activate a virtual environment.
3. Install dependencies: `pip install -r requirements.txt`
4. Copy `.env.example` to `.env` and set `SECRET_KEY` and `ADMIN_PASSWORD`.
5. Export those environment variables in your terminal (Flask does not automatically load `.env` without an extra package).
6. Start: `python app.py`
7. Open `http://127.0.0.1:5000` and visit `/admin` to sign in.

Example environment setup (macOS/Linux):
```bash
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export ADMIN_PASSWORD='choose-a-long-private-password'
python app.py
```

PowerShell:
```powershell
$env:SECRET_KEY = [guid]::NewGuid().ToString() + [guid]::NewGuid().ToString()
$env:ADMIN_PASSWORD = "choose-a-long-private-password"
python app.py
```

## Deploy online
Deploy as a Python web service on a host that supports Flask (for example Render, Railway, or another VPS).

- Build/install command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`
- Set environment variables: `SECRET_KEY`, `ADMIN_PASSWORD`, and `COOKIE_SECURE=1`.
- Attach a persistent disk and set `DATABASE_PATH` to a file on that disk. Without persistent storage, SQLite messages may be lost when the host restarts or redeploys.
- Use HTTPS. Keep the admin password private and use a strong unique value.

## Important
The project is fully wired for local testing, but it is not live on the internet until you deploy it and configure the environment variables and persistent database storage. The inbox is viewed at `/admin`; the form does not send email notifications by default. The owner can use the Reply by email link in each enquiry.
