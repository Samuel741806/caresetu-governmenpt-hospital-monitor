"""Focused tests for the PostgreSQL compatibility layer."""
import os
import unittest
from decimal import Decimal
from unittest import mock

from caregov import create_app
from caregov.db import PostgresConnection, insert_and_get_id
from caregov.services import hospital_live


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

    def test_hospital_live_accepts_postgres_decimal_average(self):
        hospital = {
            "id": 1,
            "name": "Demo Hospital",
            "short_name": "Demo",
            "district": "Demo district",
            "address": "",
            "phone": None,
            "emergency_phone": None,
            "opd_hours": "",
            "total_beds": 0,
            "available_beds": 0,
            "icu_total": 0,
            "icu_available": 0,
            "doctor_count": 1,
        }
        db = mock.Mock()
        db.execute.side_effect = [
            mock.Mock(fetchall=mock.Mock(return_value=[hospital])),
            mock.Mock(fetchone=mock.Mock(return_value={"c": 1})),
            mock.Mock(fetchall=mock.Mock(return_value=[{"status": "booked", "c": 2}])),
            mock.Mock(fetchone=mock.Mock(return_value={"a": Decimal("12.5")})),
        ]

        result = hospital_live(db, 1)

        self.assertEqual(result[0]["queue"]["est_wait"], 25)


if __name__ == "__main__":
    unittest.main()
