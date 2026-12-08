import re
import shutil
import sqlite3
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from app import app
from werkzeug.security import generate_password_hash


ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = ROOT / "instance" / "salon.sqlite"
TABLES = ("users", "services", "appointments")


class AppointmentStatusTests(unittest.TestCase):
    def setUp(self):
        self.original_database = app.config["DATABASE"]
        self.original_testing = app.config.get("TESTING", False)
        self.original_snapshot = self.database_snapshot(DATABASE_PATH)
        self.temp_directory = tempfile.TemporaryDirectory()
        self.test_database = Path(self.temp_directory.name) / "salon.sqlite"
        shutil.copy2(DATABASE_PATH, self.test_database)
        app.config.update(DATABASE=str(self.test_database), TESTING=True)
        self.client, _ = self.create_authenticated_client("staff")
        self.customer_client, self.customer_user_id = (
            self.create_authenticated_client("client")
        )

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
        return client, user_id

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

    def fetch_appointment(self, appointment_id):
        with self.connect_test_database() as database:
            return database.execute(
                "SELECT * FROM appointments WHERE id = ?",
                (appointment_id,),
            ).fetchone()

    def set_status(self, appointment_id, status):
        with self.connect_test_database() as database:
            database.execute(
                "UPDATE appointments SET status = ? WHERE id = ?",
                (status, appointment_id),
            )
            database.commit()

    def post_status(self, appointment_id, new_status, expected_status):
        return self.client.post(
            f"/admin/appointments/{appointment_id}/status",
            data={
                "expected_status": expected_status,
                "new_status": new_status,
            },
        )

    def assert_status_guide(self, page):
        expected_statuses = (
            (
                "Pending",
                "Appointment request submitted; waiting for staff confirmation.",
            ),
            ("Confirmed", "Staff has accepted the appointment."),
            ("Completed", "The appointment has been completed."),
            (
                "Canceled",
                "The appointment has been canceled; no further status action is available.",
            ),
        )
        self.assertIn(
            '<h2 id="status-guide-heading">Appointment Status Guide</h2>',
            page,
        )
        for status, explanation in expected_statuses:
            with self.subTest(status=status):
                self.assertRegex(
                    page,
                    rf'<li>\s*<span class="status status-{status.lower()}">'
                    rf'{status}</span>\s*<span>{re.escape(explanation)}</span>\s*</li>',
                )

    def test_customer_and_staff_pages_show_the_status_guide(self):
        with self.connect_test_database() as database:
            database.execute(
                """
                UPDATE appointments
                SET user_id = ?, client_email = ?
                WHERE id = ?
                """,
                (self.customer_user_id, "guide.customer@example.com", 1),
            )
            database.commit()

        customer_history = self.customer_client.get("/appointments")
        customer_page = customer_history.get_data(as_text=True)
        self.assertEqual(customer_history.status_code, 200)
        self.assert_status_guide(customer_page)
        self.assertIn("<td>#1</td>", customer_page)

        calendar = self.client.get("/calendar?date=2026-11-25")
        calendar_page = calendar.get_data(as_text=True)
        self.assertEqual(calendar.status_code, 200)
        self.assert_status_guide(calendar_page)
        self.assertIn('class="status status-pending"', calendar_page)
        self.assertIn('action="/admin/appointments/1/status"', calendar_page)
        self.assertIn(">Confirm</button>", calendar_page)

    def test_all_required_valid_transitions_succeed(self):
        transitions = (
            (1, "Pending", "Confirmed", "2026-11-25"),
            (3, "Pending", "Canceled", "2026-11-27"),
            (2, "Confirmed", "Completed", "2026-11-26"),
            (4, "Confirmed", "Canceled", "2026-11-28"),
        )
        for appointment_id, current, new_status, appointment_date in transitions:
            with self.subTest(current=current, new_status=new_status):
                response = self.post_status(
                    appointment_id,
                    new_status,
                    current,
                )
                self.assertEqual(response.status_code, 302)
                self.assertEqual(
                    response.headers["Location"],
                    f"/calendar?date={appointment_date}",
                )
                self.assertEqual(
                    self.fetch_appointment(appointment_id)["status"],
                    new_status,
                )

    def test_invalid_transitions_are_rejected_without_changing_status(self):
        invalid_transitions = (
            (1, "Pending", "Completed"),
            (2, "Confirmed", "Pending"),
            (3, "Completed", "Confirmed"),
            (4, "Canceled", "Confirmed"),
            (1, "Pending", "Pending"),
            (1, "Pending", "Unknown"),
        )
        for appointment_id, current, new_status in invalid_transitions:
            with self.subTest(current=current, new_status=new_status):
                self.set_status(appointment_id, current)
                response = self.post_status(
                    appointment_id,
                    new_status,
                    current,
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn(b"Invalid appointment status transition.", response.data)
                self.assertEqual(
                    self.fetch_appointment(appointment_id)["status"],
                    current,
                )

    def test_get_status_route_returns_method_not_allowed(self):
        response = self.client.get("/admin/appointments/1/status")
        self.assertEqual(response.status_code, 405)

    def test_unknown_appointment_returns_404(self):
        response = self.post_status(999, "Confirmed", "Pending")
        self.assertEqual(response.status_code, 404)

    def test_missing_expected_status_is_rejected(self):
        response = self.client.post(
            "/admin/appointments/1/status",
            data={"new_status": "Confirmed"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Expected current appointment status is required.", response.data)
        self.assertEqual(self.fetch_appointment(1)["status"], "Pending")

    def test_incorrect_expected_status_is_rejected_as_stale(self):
        response = self.post_status(1, "Confirmed", "Completed")
        self.assertEqual(response.status_code, 409)
        self.assertIn(b"Appointment status changed.", response.data)
        self.assertEqual(self.fetch_appointment(1)["status"], "Pending")

    def test_valid_looking_stale_request_does_not_overwrite_newer_status(self):
        self.set_status(1, "Confirmed")

        response = self.post_status(1, "Canceled", "Pending")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.fetch_appointment(1)["status"], "Confirmed")

    def test_zero_row_conditional_update_rolls_back_as_stale(self):
        class NoMatchingUpdateDatabase:
            def __init__(self, database):
                self.database = database

            def execute(self, statement, parameters=()):
                if statement.lstrip().startswith("UPDATE appointments"):
                    statement = statement.replace(
                        "WHERE id = ? AND status = ?",
                        "WHERE id = ? AND status = ? AND 0",
                    )
                return self.database.execute(statement, parameters)

            def rollback(self):
                self.database.rollback()

            def commit(self):
                self.database.commit()

        with self.connect_test_database() as database:
            fake_database = NoMatchingUpdateDatabase(database)
            with patch("app.db.get_db", return_value=fake_database):
                response = self.post_status(1, "Confirmed", "Pending")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.fetch_appointment(1)["status"], "Pending")

    def test_pending_calendar_row_has_confirm_and_cancel_post_forms(self):
        response = self.client.get("/calendar?date=2026-11-25")
        page = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn('action="/admin/appointments/1/status"', page)
        self.assertIn('method="post"', page)
        self.assertIn('name="expected_status"\n                              value="Pending"', page)
        self.assertIn('name="appointment_date"', page)
        self.assertIn('name="new_status"\n                              value="Confirmed"', page)
        self.assertIn('name="new_status"\n                              value="Canceled"', page)
        self.assertIn(">Confirm</button>", page)
        self.assertIn(">Cancel</button>", page)

    def test_confirmed_calendar_row_has_complete_and_cancel_post_forms(self):
        response = self.client.get("/calendar?date=2026-11-26")
        page = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn('action="/admin/appointments/2/status"', page)
        self.assertIn('name="expected_status"\n                              value="Confirmed"', page)
        self.assertIn('name="new_status"\n                              value="Completed"', page)
        self.assertIn(">Mark Completed</button>", page)
        self.assertIn('name="new_status"\n                              value="Canceled"', page)
        self.assertIn(">Cancel</button>", page)

    def test_terminal_appointments_have_no_transition_forms(self):
        self.set_status(1, "Completed")
        self.set_status(2, "Canceled")

        completed_page = self.client.get("/calendar?date=2026-11-25")
        canceled_page = self.client.get("/calendar?date=2026-11-26")

        self.assertNotIn(
            'action="/admin/appointments/1/status"',
            completed_page.get_data(as_text=True),
        )
        self.assertNotIn(
            'action="/admin/appointments/2/status"',
            canceled_page.get_data(as_text=True),
        )
        self.assertIn(b"No further action", completed_page.data)
        self.assertIn(b"No further action", canceled_page.data)

    def test_successful_transition_flashes_once_and_refreshes_calendar(self):
        response = self.post_status(1, "Confirmed", "Pending")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/calendar?date=2026-11-25")

        calendar = self.client.get(response.headers["Location"])
        page = calendar.get_data(as_text=True)
        self.assertEqual(page.count("Appointment status updated to Confirmed."), 1)
        self.assertIn('class="status status-confirmed"', page)
        self.assertIn("Confirmed", page)

        refreshed_calendar = self.client.get(response.headers["Location"])
        self.assertNotIn(
            b"Appointment status updated to Confirmed.",
            refreshed_calendar.data,
        )

    def test_customer_history_shows_updated_status(self):
        with self.connect_test_database() as database:
            database.execute(
                "UPDATE appointments SET user_id = ? WHERE id = ?",
                (self.customer_user_id, 1),
            )
            database.commit()

        self.post_status(1, "Confirmed", "Pending")

        history = self.customer_client.get("/appointments")
        self.assertEqual(history.status_code, 200)
        self.assertIn(b"Confirmed", history.data)
        self.assertIn(b"class=\"status status-confirmed\"", history.data)

    def test_appointment_fields_other_than_status_are_unchanged(self):
        before = tuple(self.fetch_appointment(1))

        response = self.post_status(1, "Confirmed", "Pending")

        after = tuple(self.fetch_appointment(1))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(before[:8] + before[9:], after[:8] + after[9:])
        self.assertEqual(after[8], "Confirmed")

    def test_foreign_key_integrity_remains_valid(self):
        self.post_status(1, "Confirmed", "Pending")

        with self.connect_test_database() as database:
            self.assertEqual(database.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            self.assertEqual(
                database.execute("PRAGMA foreign_key_check").fetchall(),
                [],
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
            len(original_snapshot["appointments"][1]),
        )


if __name__ == "__main__":
    unittest.main()
