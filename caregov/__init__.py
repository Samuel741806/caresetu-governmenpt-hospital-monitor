"""CareSetu application factory."""
import json
import os
import secrets
from datetime import date, datetime, timedelta

from flask import Flask, jsonify, render_template, request

from . import db, services


def _get_secret_key(instance_path):
    env_key = os.environ.get("CARESETU_SECRET_KEY")
    if env_key:
        return env_key
    key_path = os.path.join(instance_path, "secret_key")
    if os.path.exists(key_path):
        with open(key_path, "r", encoding="utf-8") as fh:
            key = fh.read().strip()
        if key:
            return key
    key = secrets.token_hex(32)
    with open(key_path, "w", encoding="utf-8") as fh:
        fh.write(key)
    return key


def create_app(test_config=None):
    is_vercel = os.environ.get("VERCEL") == "1"
    database_url = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
    secret_key = os.environ.get("CARESETU_SECRET_KEY")
    if is_vercel:
        missing = [
            name for name, value in (
                ("DATABASE_URL or POSTGRES_URL", database_url),
                ("CARESETU_SECRET_KEY", secret_key),
            ) if not value
        ]
        if missing:
            raise RuntimeError(
                "Missing required Vercel environment variable(s): "
                + ", ".join(missing)
            )

    app = Flask(
        __name__,
        instance_relative_config=True,
    )
    if not is_vercel:
        os.makedirs(app.instance_path, exist_ok=True)

    app.config.from_mapping(
        SECRET_KEY=secret_key or _get_secret_key(app.instance_path),
        DATABASE=os.path.join(app.instance_path, "caresetu.sqlite"),
        DATABASE_URL=database_url,
        DEMO_MODE=os.environ.get("CARESETU_DEMO", "1") != "0",
        PERMANENT_SESSION_LIFETIME=timedelta(days=7),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=is_vercel,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if test_config:
        app.config.update(test_config)

    db.init_app(app)

    from . import api, auth, pages

    app.register_blueprint(auth.bp)
    app.register_blueprint(pages.bp)
    app.register_blueprint(api.bp)

    @app.context_processor
    def inject_globals():
        return {
            "current_year": datetime.now().year,
            "status_meta": services.status_meta,
            "today_human": services.human_date(date.today()),
        }

    @app.template_filter("human_date")
    def human_date_filter(value):
        return services.human_date(value)

    @app.template_filter("time_label")
    def time_label_filter(value):
        return services.time_label(value)

    @app.template_filter("initials")
    def initials_filter(value):
        return services.initials(value)

    @app.template_filter("status_label")
    def status_label_filter(value):
        return services.status_meta(value)["label"]

    @app.template_filter("fromjson")
    def fromjson_filter(value):
        try:
            return json.loads(value or "[]")
        except (TypeError, ValueError):
            return []

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(404)
    def not_found(exc):
        if request.path.startswith("/api/"):
            return jsonify(ok=False, error="Resource not found."), 404
        return render_template(
            "error.html",
            code=404,
            title="Page not found",
            message="The page you are looking for may have moved, or the link is incorrect.",
        ), 404

    @app.errorhandler(403)
    def forbidden(exc):
        if request.path.startswith("/api/"):
            return jsonify(ok=False, error="You do not have access to this action."), 403
        return render_template(
            "error.html",
            code=403,
            title="Access restricted",
            message="Your account does not have permission to open this page.",
        ), 403

    @app.errorhandler(500)
    def server_error(exc):
        if request.path.startswith("/api/"):
            return jsonify(ok=False, error="Something went wrong. Please try again."), 500
        return render_template(
            "error.html",
            code=500,
            title="Something went wrong",
            message="An unexpected error occurred. Please retry in a moment.",
        ), 500

    return app
