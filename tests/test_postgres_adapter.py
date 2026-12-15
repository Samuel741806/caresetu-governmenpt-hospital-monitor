"""Focused tests for the PostgreSQL compatibility layer."""
import unittest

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


if __name__ == "__main__":
    unittest.main()
