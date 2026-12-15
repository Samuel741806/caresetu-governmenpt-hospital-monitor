"""Database helpers for CareSetu."""
import os
import sqlite3
from flask import current_app, g


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(
            current_app.config["DATABASE"],
            detect_types=sqlite3.PARSE_DECLTYPES,
        )
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    with current_app.open_resource("schema.sql") as f:
        db.executescript(f.read().decode("utf8"))
    from . import seed

    seed.seed(db)
    db.commit()


def init_app(app):
    app.teardown_appcontext(close_db)

    with app.app_context():
        db = get_db()
        has_tables = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'hospitals'"
        ).fetchone()
        if not has_tables:
            init_db()
        elif app.config.get("DEMO_MODE"):
            # Keep the public "live OPD" demo populated on any new day.
            from . import seed

            seed.populate_today(db)
            db.commit()
