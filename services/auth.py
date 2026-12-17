from functools import wraps
from flask import session, redirect, url_for, flash, request
from database import get_db


def get_current_user():
    """Return the logged-in user record and role, or (None, None)."""
    role = session.get("user_role")
    user_id = session.get("user_id")
    if not role or not user_id:
        return None, None

    db = get_db()
    if role == "worker":
        user = db.execute("SELECT * FROM workers WHERE id = ?", (user_id,)).fetchone()
    elif role == "employer":
        user = db.execute("SELECT * FROM employers WHERE id = ?", (user_id,)).fetchone()
    elif role == "admin":
        user = db.execute("SELECT * FROM admin_accounts WHERE id = ?", (user_id,)).fetchone()
    else:
        return None, None

    if user is None:
        session.clear()
        return None, None
    return user, role


def login_user_session(role, user_id, name):
    """Store authenticated user metadata in Flask session."""
    session.clear()
    session["user_role"] = role
    session["user_id"] = user_id
    session["user_name"] = name


def logout_user_session():
    """Clear authentication keys while preserving language preference."""
    lang = session.get("lang", "en")
    session.clear()
    session["lang"] = lang


def role_required(*allowed_roles):
    """Decorator enforcing authentication and role-based access control."""
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            user, role = get_current_user()
            if user is None or role not in allowed_roles:
                if user is None:
                    flash("Please log in to access that page.", "warning")
                    if "employer" in allowed_roles and "worker" not in allowed_roles:
                        return redirect(url_for("auth.employer_login", next=request.path))
                    if "admin" in allowed_roles and len(allowed_roles) == 1:
                        return redirect(url_for("auth.admin_login", next=request.path))
                    return redirect(url_for("auth.worker_login", next=request.path))
                flash("You do not have permission to access that portal.", "danger")
                return redirect(url_for("public.index"))
            return view_func(*args, **kwargs)
        return wrapped
    return decorator


def validate_phone(phone):
    """Validate Indian 10-digit mobile number (or clean digits)."""
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if len(digits) == 10:
        return digits
    if len(digits) == 12 and digits.startswith("91"):
        return digits[2:]
    return None
