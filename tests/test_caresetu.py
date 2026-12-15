"""End-to-end tests for CareSetu using a throwaway demo database."""
import os
import tempfile
import unittest
from datetime import date

from caregov import create_app
from caregov import services
from caregov.db import get_db


class CareSetuTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret",
                "DATABASE": os.path.join(cls.tmp.name, "caresetu-test.sqlite"),
                "DEMO_MODE": True,
            }
        )
        with cls.app.app_context():
            db = get_db()
            cls.doctor_count = db.execute("SELECT COUNT(*) AS c FROM doctors").fetchone()["c"]
            cls.hospital_id = db.execute("SELECT id FROM hospitals ORDER BY id LIMIT 1").fetchone()["id"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.client = self.app.test_client()

    def login(self, email, password, follow_redirects=False):
        return self.client.post(
            "/login",
            data={"email": email, "password": password},
            follow_redirects=follow_redirects,
        )

    # ------------------------------------------------------------------
    # Public pages
    # ------------------------------------------------------------------
    def test_public_pages_render(self):
        paths = [
            "/",
            "/find",
            "/find?q=fever",
            "/find?dept=cardiology&district=Chennai",
            "/doctors/1",
            "/hospitals",
            "/hospitals/%d" % self.hospital_id,
            "/monitor",
            "/login",
            "/register",
            "/api/overview",
        ]
        for path in paths:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)

    def test_unknown_pages_and_doctors_return_404(self):
        self.assertEqual(self.client.get("/doctors/99999").status_code, 404)
        self.assertEqual(self.client.get("/hospitals/99999").status_code, 404)
        self.assertEqual(self.client.get("/this-does-not-exist").status_code, 404)

    def test_dashboard_is_protected(self):
        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    # ------------------------------------------------------------------
    # Patient journey
    # ------------------------------------------------------------------
    def test_patient_can_book_and_cancel_token(self):
        self.login("patient@caresetu.gov.in", "Patient@123")

        dashboard = self.client.get("/dashboard")
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn(b"Namaste, Asha", dashboard.data)

        slots = self.client.get("/api/doctors/2/slots")
        self.assertEqual(slots.status_code, 200)
        available = [s for s in slots.get_json()["slots"] if not s["is_full"]]
        self.assertTrue(available, "Expected at least one bookable demo slot")

        booking = self.client.post(
            "/api/appointments",
            json={"doctor_id": 2, "date": available[0]["date"], "reason": "Test chest discomfort"},
        )
        self.assertEqual(booking.status_code, 201, booking.get_json())
        appointment = booking.get_json()["appointment"]
        self.assertGreaterEqual(appointment["token_no"], 1)
        self.assertIn("queue", appointment)

        mine = self.client.get("/api/appointments/mine").get_json()
        self.assertTrue(any(a["id"] == appointment["id"] for a in mine["upcoming"]))

        cancel = self.client.post(f"/api/appointments/{appointment['id']}/cancel")
        self.assertEqual(cancel.status_code, 200)
        self.assertTrue(cancel.get_json()["ok"])

    def test_booking_requires_a_patient_account(self):
        anonymous = self.client.post(
            "/api/appointments", json={"doctor_id": 1, "date": str(date.today())}
        )
        self.assertEqual(anonymous.status_code, 401)

        self.login("doctor@caresetu.gov.in", "Doctor@123")
        doctor = self.client.post(
            "/api/appointments", json={"doctor_id": 1, "date": str(date.today())}
        )
        self.assertEqual(doctor.status_code, 403)

    def test_patient_cannot_open_admin_console(self):
        self.login("patient@caresetu.gov.in", "Patient@123")
        self.assertEqual(self.client.get("/admin").status_code, 403)

    # ------------------------------------------------------------------
    # Doctor console
    # ------------------------------------------------------------------
    def test_doctor_console_and_call_next(self):
        self.login("doctor@caresetu.gov.in", "Doctor@123")

        page = self.client.get("/doctor")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Doctor console", page.data)

        summary = self.client.get("/api/doctor/summary")
        self.assertEqual(summary.status_code, 200)
        data = summary.get_json()
        self.assertIn("stats", data)
        self.assertTrue(data["appointments"])

        call_next = self.client.post("/api/doctor/call-next")
        self.assertEqual(call_next.status_code, 200)
        self.assertIn("message", call_next.get_json())

        status = self.client.post("/api/doctor/status", json={"status": "on_break"})
        self.assertEqual(status.status_code, 200)
        self.assertEqual(status.get_json()["status"], "on_break")
        self.client.post("/api/doctor/status", json={"status": "available"})

    def test_doctor_cannot_use_admin_apis(self):
        self.login("doctor@caresetu.gov.in", "Doctor@123")
        self.assertEqual(self.client.get("/api/admin/summary").status_code, 403)

    # ------------------------------------------------------------------
    # Admin console
    # ------------------------------------------------------------------
    def test_admin_summary_bed_update_and_doctor_creation(self):
        self.login("admin@caresetu.gov.in", "Admin@123")

        self.assertEqual(self.client.get("/admin").status_code, 200)
        summary = self.client.get("/api/admin/summary")
        self.assertEqual(summary.status_code, 200)
        data = summary.get_json()
        self.assertGreaterEqual(data["stats"]["doctors"], 31)
        hospital = data["hospitals"][0]

        update = self.client.patch(
            f"/api/admin/hospitals/{hospital['id']}",
            json={
                "available_beds": max(0, hospital["total_beds"] - 10),
                "total_beds": hospital["total_beds"],
                "icu_available": hospital["icu_available"],
                "icu_total": hospital["icu_total"],
            },
        )
        self.assertEqual(update.status_code, 200)
        self.assertEqual(update.get_json()["hospital"]["available_beds"], hospital["total_beds"] - 10)

        roster = self.client.get("/api/admin/doctors")
        self.assertEqual(roster.status_code, 200)
        self.assertEqual(len(roster.get_json()["doctors"]), self.doctor_count)

        created = self.client.post(
            "/api/admin/doctors",
            json={
                "name": "Dr. Test Specialist",
                "qualification": "MD (Test Medicine)",
                "department_id": 1,
                "hospital_id": hospital["id"],
                "experience_years": 6,
                "avg_minutes": 8,
                "start_time": "09:00",
                "end_time": "13:00",
                "max_tokens": 20,
                "days": [0, 1, 2, 3, 4],
                "room_no": "OPD Test Room",
                "languages": "Tamil, English",
                "phone": "044-4000 9999",
                "email": "dr.test@caresetu.gov.in",
                "bio": "Test profile created by the automated suite.",
            },
        )
        self.assertEqual(created.status_code, 201, created.get_json())
        new_id = created.get_json()["doctor"]["id"]

        roster = self.client.get("/api/admin/doctors").get_json()["doctors"]
        self.assertEqual(len(roster), self.doctor_count + 1)
        self.assertTrue(any(d["id"] == new_id for d in roster))

        # Deactivate the test doctor so it cannot appear in patient search.
        toggled = self.client.patch(f"/api/admin/doctors/{new_id}", json={"is_active": False})
        self.assertEqual(toggled.status_code, 200)
        search = self.client.get("/find?q=Test+Specialist")
        self.assertIn(b"0 specialists found", search.data)

    def test_admin_appointments_filter(self):
        self.login("admin@caresetu.gov.in", "Admin@123")
        response = self.client.get(f"/api/admin/appointments?date={date.today()}")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIn("appointments", data)
        self.assertGreaterEqual(data["total"], 1)
        if data["appointments"]:
            self.client.get(
                f"/api/admin/appointments?date={date.today()}&status=booked&hospital={self.hospital_id}"
            )
            self.assertEqual(response.status_code, 200)

    def test_services_queue_state_is_consistent(self):
        with self.app.app_context():
            db = get_db()
            today = str(date.today())
            queue = services.queue_state(db, 1, today)
            self.assertIn("waiting", queue)
            self.assertIn("est_wait", queue)
            self.assertGreaterEqual(queue["waiting"], 0)
            self.assertIsNotNone(services.next_available(db, 1))


if __name__ == "__main__":
    unittest.main()
