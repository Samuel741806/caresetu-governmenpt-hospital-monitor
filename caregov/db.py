"""Database helpers for CareSetu."""
import re
import sqlite3

from flask import current_app, g


class PostgresConnection:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, query, parameters=()):
        query = re.sub(r"\bLIKE\b", "ILIKE", query, flags=re.IGNORECASE)
        return self.connection.execute(query.replace("?", "%s"), parameters)

    def commit(self):
        self.connection.commit()

    def close(self):
        self.connection.close()


def get_db():
    if "db" not in g:
        database_url = current_app.config.get("DATABASE_URL")
        if database_url:
            import psycopg
            from psycopg.rows import dict_row

            connection = psycopg.connect(
                database_url,
                connect_timeout=10,
                prepare_threshold=None,
                row_factory=dict_row,
            )
            g.db = PostgresConnection(connection)
        else:
            g.db = sqlite3.connect(
                current_app.config["DATABASE"],
                detect_types=sqlite3.PARSE_DECLTYPES,
            )
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def insert_and_get_id(db, query, parameters=()):
    if isinstance(db, PostgresConnection):
        query = query.rstrip().rstrip(";") + " RETURNING id"
        return db.execute(query, parameters).fetchone()["id"]
    return db.execute(query, parameters).lastrowid


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    is_postgres = bool(current_app.config.get("DATABASE_URL"))
    schema_file = "schema_postgres.sql" if is_postgres else "schema.sql"
    with current_app.open_resource(schema_file) as f:
        schema = f.read().decode("utf8")
    if is_postgres:
        for statement in schema.split(";"):
            if statement.strip():
                db.execute(statement)
    else:
        db.executescript(schema)
    from . import seed

    seed.seed(db)
    db.commit()


def init_app(app):
    app.teardown_appcontext(close_db)

    with app.app_context():
        db = get_db()
        if app.config.get("DATABASE_URL"):
            db.execute("SELECT pg_advisory_xact_lock(2026121501)").fetchone()
            has_tables = db.execute(
                "SELECT to_regclass('public.hospitals') AS table_name"
            ).fetchone()["table_name"]
        else:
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
