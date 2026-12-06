"""Shared extension objects used by every teammate's routes."""

import sqlite3

from flask import request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_login import LoginManager, current_user
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect
from sqlalchemy import event
from sqlalchemy.engine import Engine

db = SQLAlchemy()
migrate = Migrate()
csrf = CSRFProtect()

# Req 29a: one site-wide limit per visitor, shared across every route, on top of the
# stricter per-route limits (login, sign-up, posting, reports, ...). Normal browsing
# is a few requests per page, so only scripts and floods reach it.
GLOBAL_RATE_LIMIT = "200 per minute;2000 per hour"
# Never limited: page assets, and Render's health checks (which come from Render).
RATE_LIMIT_EXEMPT_ENDPOINTS = {"static", "health"}


def rate_limit_key():
    """Count logged-in users per account and everyone else per IP address.

    Students on campus Wi-Fi often share one public IP; keying by account keeps one
    busy user from using up everyone else's allowance.
    """
    if current_user.is_authenticated:
        return f"user:{current_user.id}"
    return f"ip:{get_remote_address()}"


# Counts live in memory, which is correct for the single gunicorn worker in
# render.yaml; with more workers or servers, set RATELIMIT_STORAGE_URI to a shared
# store such as Redis.
limiter = Limiter(
    key_func=rate_limit_key,
    # Application limits are one shared count per visitor across all routes, so
    # spreading requests over many pages doesn't get around the limit.
    application_limits=[GLOBAL_RATE_LIMIT],
    application_limits_exempt_when=lambda: request.endpoint in RATE_LIMIT_EXEMPT_ENDPOINTS,
)

login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Please log in to continue."
login_manager.login_message_category = "info"
# Invalidates the session if the user's IP/browser fingerprint changes mid-session.
login_manager.session_protection = "strong"


@event.listens_for(Engine, "connect")
def enable_foreign_keys(connection, _record):
    # SQLite requires this on every connection to enforce user/item relationships.
    if isinstance(connection, sqlite3.Connection):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()
