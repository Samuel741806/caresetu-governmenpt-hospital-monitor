"""Focused tests for the PostgreSQL compatibility layer."""
import os
import unittest
from unittest import mock

from caregov import create_app
from caregov.db import PostgresConnection, insert_and_get_id


class FakeCursor:
    def fetchone(self):
        return {"id": 42}


class FakeConnection:
    def __init__(self):
        self.query = None
        self.parameters = None

    def execute(self, query, parameters):
        self.query = query
        self.parameters = parameters
        return FakeCursor()


class PostgresAdapterTests(unittest.TestCase):
    def setUp(self):
        self.connection = FakeConnection()
        self.db = PostgresConnection(self.connection)

    def test_execute_translates_sqlite_placeholders_and_like(self):
        self.db.execute(
            "SELECT id FROM doctors WHERE name LIKE ? AND id = ?",
            ("%demo%", 7),
        )

        self.assertEqual(
            self.connection.query,
            "SELECT id FROM doctors WHERE name ILIKE %s AND id = %s",
        )
        self.assertEqual(self.connection.parameters, ("%demo%", 7))

    def test_insert_and_get_id_uses_postgres_returning(self):
        new_id = insert_and_get_id(
            self.db,
            "INSERT INTO users (name) VALUES (?)",
            ("Demo",),
        )

        self.assertEqual(new_id, 42)
        self.assertEqual(
            self.connection.query,
            "INSERT INTO users (name) VALUES (%s) RETURNING id",
        )

    def test_vercel_uses_neon_postgres_url_when_database_url_is_unset(self):
        env = {
            "VERCEL": "1",
            "POSTGRES_URL": "postgresql://example/db",
            "CARESETU_SECRET_KEY": "test-secret",
        }
        with mock.patch.dict(os.environ, env, clear=True):
            with mock.patch("caregov.db.init_app"):
                app = create_app()

        self.assertEqual(app.config["DATABASE_URL"], env["POSTGRES_URL"])


if __name__ == "__main__":
    unittest.main()
