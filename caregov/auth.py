"""Authentication and role helpers."""
import re
from functools import wraps

from flask import (
    Blueprint, abort, flash, g, redirect, render_template, request, session, url_for
)
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db, insert_and_get_id

bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def dashboard_url(role):
    if role == "doctor":
        return url_for("pages.doctor_dashboard")
    if role == "admin":
        return url_for("pages.admin_dashboard")
    return url_for("pages.patient_dashboard")


def _safe_next(target):
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return None


@bp.before_app_request
def load_logged_in_user():
    user_id = session.get("user_id")
    if user_id is None:
        g.user = None
    else:
        g.user = get_db().execute(
            """SELECT u.*, d.name AS linked_doctor_name
               FROM users u LEFT JOIN doctors d ON d.id = u.doctor_id
               WHERE u.id = ?""",
            (user_id,),
        ).fetchone()
        if g.user is None:
            session.clear()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please sign in to continue.", "info")
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)

    return wrapped


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                flash("Please sign in to continue.", "info")
                return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
            if g.user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator


@bp.route("/login", methods=("GET", "POST"))
def login():
    if g.user is not None:
        return redirect(dashboard_url(g.user["role"]))

    next_url = request.values.get("next", "")
    error = None
    email = ""

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()
        if user is None or not check_password_hash(user["password_hash"], password):
            error = "Incorrect email or password. Please try again."
        else:
            session.clear()
            session["user_id"] = user["id"]
            session.permanent = True
            target = _safe_next(next_url)
            if target:
                return redirect(target)
            return redirect(dashboard_url(user["role"]))

    return render_template("login.html", error=error, email=email, next_url=next_url)


@bp.route("/register", methods=("GET", "POST"))
def register():
    if g.user is not None:
        return redirect(dashboard_url(g.user["role"]))

    next_url = request.values.get("next", "")
    error = None
    form = {"name": "", "email": "", "phone": ""}

    if request.method == "POST":
        form["name"] = request.form.get("name", "").strip()
        form["email"] = request.form.get("email", "").strip().lower()
        form["phone"] = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        phone_digits = re.sub(r"[\s\-()]", "", form["phone"])

        if len(form["name"]) < 2:
            error = "Please enter your full name."
        elif not EMAIL_RE.match(form["email"]):
            error = "Please enter a valid email address."
        elif form["phone"] and not (10 <= len(phone_digits) <= 15 and phone_digits.isdigit()):
            error = "Please enter a valid phone number (10–15 digits)."
        elif len(password) < 8:
            error = "Password must be at least 8 characters long."
        elif password != confirm:
            error = "Passwords do not match."
        elif get_db().execute(
            "SELECT 1 FROM users WHERE email = ?", (form["email"],)
        ).fetchone():
            error = "An account with this email already exists. Try signing in."
        else:
            db = get_db()
            user_id = insert_and_get_id(
                db,
                """INSERT INTO users (name, email, phone, password_hash, role, created_at)
                   VALUES (?, ?, ?, ?, 'patient', ?)""",
                (
                    form["name"], form["email"], form["phone"] or None,
                    generate_password_hash(password),
                    __import__("datetime").datetime.now().isoformat(timespec="seconds"),
                ),
            )
            db.commit()
            session.clear()
            session["user_id"] = user_id
            session.permanent = True
            flash(f"Welcome to CareSetu, {form['name'].split()[0]}! Your account is ready.", "success")
            target = _safe_next(next_url)
            if target:
                return redirect(target)
            return redirect(url_for("pages.patient_dashboard"))

    return render_template("register.html", error=error, form=form, next_url=next_url)


@bp.post("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("pages.home"))
