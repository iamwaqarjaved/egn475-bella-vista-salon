import re
import shutil
import sqlite3
import tempfile
import unittest
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

from app import app
from werkzeug.security import generate_password_hash


ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = ROOT / "instance" / "salon.sqlite"
TABLES = ("users", "services", "appointments")


class AppointmentPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.original_database = app.config["DATABASE"]
        self.original_testing = app.config.get("TESTING", False)
        self.original_snapshot = self.database_snapshot(DATABASE_PATH)
        self.original_appointment_count = len(
            self.original_snapshot[0]["appointments"][1]
        )
        self.temp_directory = tempfile.TemporaryDirectory()
        self.test_database = Path(self.temp_directory.name) / "salon.sqlite"
        shutil.copy2(DATABASE_PATH, self.test_database)
        app.config.update(DATABASE=str(self.test_database), TESTING=True)
        self.client = self.create_authenticated_client("client")
        self.staff_client = self.create_authenticated_client("staff")
        self.test_user_count = 2
        self.appointment_date = (date.today() + timedelta(days=7)).isoformat()

    def tearDown(self):
        app.config.update(
            DATABASE=self.original_database,
            TESTING=self.original_testing,
        )
        self.temp_directory.cleanup()

    def create_authenticated_client(self, role):
        username = f"stage-three-{role}"
        with sqlite3.connect(self.test_database) as database:
            cursor = database.execute(
                """
                INSERT INTO users (username, password_hash, role)
                VALUES (?, ?, ?)
                """,
                (username, generate_password_hash("test-only-password"), role),
            )
            database.commit()
            user_id = cursor.lastrowid

        client = app.test_client()
        with client.session_transaction() as session:
            session["user_id"] = user_id
        return client

    @staticmethod
    def database_snapshot(path):
        uri = f"{path.resolve().as_uri()}?mode=ro"
        with sqlite3.connect(uri, uri=True) as database:
            snapshot = {}
            for table in TABLES:
                columns = tuple(
                    row[1]
                    for row in database.execute(f"PRAGMA table_info({table})")
                )
                rows = database.execute(
                    f"SELECT * FROM {table} ORDER BY id"
                ).fetchall()
                snapshot[table] = (columns, tuple(rows))
            integrity_errors = tuple(
                database.execute("PRAGMA foreign_key_check").fetchall()
            )
        return snapshot, integrity_errors

    @contextmanager
    def connect_test_database(self):
        database = sqlite3.connect(self.test_database)
        database.row_factory = sqlite3.Row
        database.execute("PRAGMA foreign_keys = ON")
        try:
            yield database
        finally:
            database.close()

    def appointment_count(self):
        with self.connect_test_database() as database:
            return database.execute(
                "SELECT COUNT(*) FROM appointments"
            ).fetchone()[0]

    def post_booking(self, **overrides):
        form_data = {
            "service_id": "7",
            "appointment_date": self.appointment_date,
            "appointment_time": "09:30",
            "client_name": "Taylor Guest",
            "client_email": "taylor.guest@example.com",
            "client_phone": "202-555-0142",
        }
        form_data.update(overrides)
        return self.client.post("/book/review", data=form_data)

    def assert_rejected(self, expected_error, **overrides):
        original_count = self.appointment_count()
        response = self.post_booking(**overrides)
        self.assertEqual(response.status_code, 400)
        self.assertIn(expected_error.encode(), response.data)
        self.assertEqual(self.appointment_count(), original_count)
        return response

    def test_booking_lists_only_active_database_services(self):
        response = self.client.get("/book")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Premium Hair Treatment", response.data)

        with self.connect_test_database() as database:
            database.execute("UPDATE services SET active = 0 WHERE id = ?", (7,))
            database.commit()

        inactive_response = self.client.get("/book")
        self.assertNotIn(b"Premium Hair Treatment", inactive_response.data)
        self.assertEqual(
            self.client.get("/book?service_id=7").status_code,
            404,
        )

    def test_booking_page_clarifies_requested_time_and_preserves_selections(self):
        response = self.client.get(
            "/book?service_id=7"
            f"&appointment_date={self.appointment_date}"
            "&appointment_time=10%3A30"
        )
        page = response.get_data(as_text=True)
        lower_page = page.lower()

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "Select your service, preferred date, and requested time.",
            page,
        )
        self.assertRegex(
            page,
            r'<label for="appointment-time">Requested Appointment Time</label>',
        )
        self.assertIn(
            "Requested times must be between 9:00 AM and 5:30 PM. "
            "Staff will review availability and confirm your appointment.",
            " ".join(page.split()),
        )
        self.assertNotIn("appointment times are available", lower_page)
        self.assertNotIn("available appointment slot", lower_page)
        self.assertIn('type="time"', page)
        self.assertIn('min="09:00"', page)
        self.assertIn('max="17:30"', page)
        self.assertRegex(page, r'<option\s+value="7"\s+selected\s*>')
        self.assertIn(f'value="{self.appointment_date}"', page)
        self.assertIn('value="10:30"', page)

        review = self.client.get(
            "/book/review?service_id=7"
            f"&appointment_date={self.appointment_date}"
            "&appointment_time=10%3A30"
        )
        self.assertIn(
            b"Your appointment request will require staff confirmation.",
            review.data,
        )

    def test_valid_submission_persists_without_creating_a_user(self):
        response = self.post_booking()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.headers["Location"],
            "/appointments?contact=taylor.guest@example.com",
        )
        with self.connect_test_database() as database:
            appointment = database.execute(
                """
                SELECT user_id, service_id, client_name, client_email,
                    client_phone, date, time, status
                FROM appointments
                WHERE client_email = ?
                """,
                ("taylor.guest@example.com",),
            ).fetchone()
            self.assertEqual(
                tuple(appointment),
                (
                    None,
                    7,
                    "Taylor Guest",
                    "taylor.guest@example.com",
                    "202-555-0142",
                    self.appointment_date,
                    "09:30",
                    "Pending",
                ),
            )
            self.assertEqual(
                database.execute("SELECT COUNT(*) FROM users").fetchone()[0],
                self.test_user_count,
            )
            self.assertEqual(database.execute("PRAGMA foreign_keys").fetchone()[0], 1)

    def test_new_appointment_is_visible_in_customer_history(self):
        response = self.post_booking()
        with self.connect_test_database() as database:
            appointment_id = database.execute(
                "SELECT id FROM appointments WHERE client_email = ?",
                ("taylor.guest@example.com",),
            ).fetchone()["id"]
        history = self.client.get(response.headers["Location"])
        page = history.get_data(as_text=True)

        self.assertEqual(history.status_code, 200)
        self.assertIn("Appointment Reference", page)
        self.assertIn(f"<td>#{appointment_id}</td>", page)
        self.assertIn("Premium Hair Treatment", page)
        expected_date = date.fromisoformat(self.appointment_date)
        self.assertIn(
            f"{expected_date:%B} {expected_date.day}, {expected_date.year}",
            page,
        )
        self.assertIn("9:30 AM", page)

    def test_customer_history_without_contact_shows_lookup_prompt(self):
        response = self.client.get("/appointments")
        page = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "Enter the email address or phone number used when booking",
            page,
        )
        self.assertNotIn('aria-label="Appointment results"', page)

    def test_customer_history_with_empty_contact_shows_lookup_prompt(self):
        response = self.client.get("/appointments?contact=")
        page = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "Enter the email address or phone number used when booking",
            page,
        )
        self.assertNotIn('aria-label="Appointment results"', page)

    def test_unrelated_contact_does_not_return_another_customers_appointment(self):
        self.post_booking()

        response = self.client.get("/appointments?contact=other@example.com")
        page = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("No appointments matched that contact information.", page)
        self.assertNotIn('aria-label="Appointment results"', page)

    def test_customer_history_matches_normalized_phone_numbers(self):
        response = self.post_booking(
            client_email="",
            client_phone="(202) 555-0142",
        )
        self.assertEqual(response.status_code, 302)

        history = self.client.get("/appointments?contact=2025550142")
        self.assertEqual(history.status_code, 200)
        self.assertIn(b"Premium Hair Treatment", history.data)

    def test_new_appointment_is_visible_in_staff_calendar(self):
        self.post_booking()
        calendar = self.staff_client.get(f"/calendar?date={self.appointment_date}")
        page = calendar.get_data(as_text=True)

        self.assertEqual(calendar.status_code, 200)
        self.assertIn("Taylor Guest", page)
        self.assertIn("taylor.guest@example.com", page)
        self.assertIn("Premium Hair Treatment", page)
        self.assertIn("9:30 AM", page)

    def test_success_flash_is_shown_once_and_refresh_does_not_duplicate(self):
        response = self.post_booking()
        location = response.headers["Location"]
        with self.connect_test_database() as database:
            appointment_id = database.execute(
                "SELECT id FROM appointments WHERE client_email = ?",
                ("taylor.guest@example.com",),
            ).fetchone()["id"]

        first_page = self.client.get(location)
        success_message = (
            "Appointment request submitted successfully. "
            f"Appointment reference number: #{appointment_id}."
        )
        self.assertEqual(
            first_page.get_data(as_text=True).count(
                success_message
            ),
            1,
        )
        self.assertIn(
            f"<td>#{appointment_id}</td>",
            first_page.get_data(as_text=True),
        )

        refreshed_page = self.client.get(location)
        self.assertNotIn(
            success_message.encode(),
            refreshed_page.data,
        )
        self.assertEqual(
            self.appointment_count(),
            self.original_appointment_count + 1,
        )

    def test_different_appointments_have_distinct_references(self):
        first_response = self.post_booking()
        second_response = self.post_booking(
            appointment_date=(date.today() + timedelta(days=8)).isoformat(),
            appointment_time="10:30",
        )
        self.assertEqual(first_response.status_code, 302)
        self.assertEqual(second_response.status_code, 302)

        with self.connect_test_database() as database:
            appointment_ids = tuple(
                row["id"]
                for row in database.execute(
                    """
                    SELECT id FROM appointments
                    WHERE client_email = ?
                    ORDER BY id
                    """,
                    ("taylor.guest@example.com",),
                ).fetchall()
            )

        self.assertEqual(len(appointment_ids), 2)
        self.assertNotEqual(appointment_ids[0], appointment_ids[1])
        history = self.client.get(second_response.headers["Location"])
        page = history.get_data(as_text=True)
        for appointment_id in appointment_ids:
            self.assertIn(f"#{appointment_id}", page)

    def test_missing_date_is_rejected(self):
        self.assert_rejected("Enter a valid appointment date", appointment_date="")

    def test_invalid_date_is_rejected(self):
        self.assert_rejected(
            "Enter a valid appointment date",
            appointment_date="2026-02-30",
        )

    def test_past_date_is_rejected(self):
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        self.assert_rejected(
            "Appointment date cannot be in the past",
            appointment_date=yesterday,
        )

    def test_missing_time_is_rejected(self):
        self.assert_rejected("Enter a valid appointment time", appointment_time="")

    def test_invalid_time_is_rejected(self):
        self.assert_rejected(
            "Enter a valid appointment time",
            appointment_time="25:00",
        )

    def test_time_before_opening_is_rejected(self):
        self.assert_rejected(
            "between 09:00 and 17:30",
            appointment_time="08:59",
        )

    def test_time_after_closing_is_rejected(self):
        self.assert_rejected(
            "between 09:00 and 17:30",
            appointment_time="17:31",
        )

    def test_opening_and_closing_times_are_accepted(self):
        for index, appointment_time in enumerate(("09:00", "17:30")):
            with self.subTest(appointment_time=appointment_time):
                response = self.post_booking(
                    appointment_time=appointment_time,
                    client_email=f"boundary{index}@example.com",
                )
                self.assertEqual(response.status_code, 302)
        self.assertEqual(
            self.appointment_count(),
            self.original_appointment_count + 2,
        )

    def test_missing_or_malformed_service_id_is_rejected(self):
        self.assert_rejected("valid active service", service_id="")
        self.assert_rejected("valid active service", service_id="not-an-id")

    def test_nonexistent_service_id_is_rejected(self):
        self.assert_rejected("unavailable", service_id="999")

    def test_inactive_service_cannot_be_booked(self):
        with self.connect_test_database() as database:
            database.execute("UPDATE services SET active = 0 WHERE id = ?", (7,))
            database.commit()

        self.assert_rejected("unavailable", service_id="7")

    def test_required_customer_and_contact_fields_are_validated(self):
        self.assert_rejected("Full name is required", client_name=" ")
        self.assert_rejected(
            "email address or phone number",
            client_email="",
            client_phone="",
        )
        self.assert_rejected("valid email address", client_email="not-an-email")
        self.assert_rejected("valid phone number", client_email="", client_phone="abc")

    def test_submitted_values_are_preserved_after_validation_errors(self):
        response = self.post_booking(
            appointment_date="not-a-date",
            appointment_time="bad-time",
            client_name="Preserved Guest",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b'name="service_id" value="7"', response.data)
        self.assertIn(b'value="not-a-date"', response.data)
        self.assertIn(b'value="bad-time"', response.data)
        self.assertIn(b'value="Preserved Guest"', response.data)
        self.assertIn(b'value="taylor.guest@example.com"', response.data)
        self.assertIn(b'value="202-555-0142"', response.data)

    def test_existing_appointment_records_remain_unchanged_after_booking(self):
        with self.connect_test_database() as database:
            original_appointments = tuple(
                tuple(row)
                for row in database.execute(
                    "SELECT * FROM appointments ORDER BY id"
                ).fetchall()
            )

        self.post_booking()

        with self.connect_test_database() as database:
            appointments_after = tuple(
                tuple(row)
                for row in database.execute(
                    "SELECT * FROM appointments ORDER BY id"
                ).fetchall()
            )
        self.assertEqual(
            appointments_after[: len(original_appointments)],
            original_appointments,
        )

    def test_original_database_contents_and_counts_are_unchanged(self):
        original_snapshot, original_integrity_errors = self.original_snapshot
        current_snapshot, current_integrity_errors = self.database_snapshot(
            DATABASE_PATH
        )
        self.assertEqual(current_snapshot, original_snapshot)
        self.assertEqual(current_integrity_errors, original_integrity_errors)
        self.assertEqual(current_integrity_errors, ())
        self.assertEqual(len(current_snapshot["services"][1]), 7)
        self.assertEqual(
            len(current_snapshot["appointments"][1]),
            self.original_appointment_count,
        )


if __name__ == "__main__":
    unittest.main()
