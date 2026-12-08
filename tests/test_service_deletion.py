import shutil
import sqlite3
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path

from app import app
from werkzeug.security import generate_password_hash


ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = ROOT / "instance" / "salon.sqlite"
TABLES = ("users", "services", "appointments")


class ServiceDeletionTests(unittest.TestCase):
    def setUp(self):
        self.original_database = app.config["DATABASE"]
        self.original_testing = app.config.get("TESTING", False)
        self.original_snapshot = self.database_snapshot(DATABASE_PATH)
        self.temp_directory = tempfile.TemporaryDirectory()
        self.test_database = Path(self.temp_directory.name) / "salon.sqlite"
        shutil.copy2(DATABASE_PATH, self.test_database)
        app.config.update(DATABASE=str(self.test_database), TESTING=True)
        self.client = self.create_authenticated_client("staff")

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
        database.execute("PRAGMA foreign_keys = ON")
        try:
            yield database
        finally:
            database.close()

    def add_unreferenced_service(self):
        with self.connect_test_database() as database:
            cursor = database.execute(
                """
                INSERT INTO services (
                    name, description, duration_minutes, price_cents, active
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                ("Unreferenced Service", "Safe to delete", 30, 2500, 1),
            )
            database.commit()
            return cursor.lastrowid

    def fetch_service(self, service_id):
        with self.connect_test_database() as database:
            return database.execute(
                "SELECT id, name, active FROM services WHERE id = ?",
                (service_id,),
            ).fetchone()

    def appointments_for_service(self, service_id):
        with self.connect_test_database() as database:
            return tuple(
                database.execute(
                    "SELECT * FROM appointments WHERE service_id = ? ORDER BY id",
                    (service_id,),
                ).fetchall()
            )

    def test_get_delete_url_returns_method_not_allowed(self):
        response = self.client.get("/admin/services/1/delete")
        self.assertEqual(response.status_code, 405)

    def test_post_delete_for_unknown_service_returns_404(self):
        response = self.client.post("/admin/services/999/delete")
        self.assertEqual(response.status_code, 404)

    def test_unreferenced_service_is_physically_deleted_and_redirects(self):
        service_id = self.add_unreferenced_service()
        self.assertEqual(self.appointment_count(service_id), 0)

        response = self.client.post(f"/admin/services/{service_id}/delete")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/services/admin")
        self.assertIsNone(self.fetch_service(service_id))

    def test_referenced_service_is_marked_inactive_and_redirects(self):
        response = self.client.post("/admin/services/1/delete")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/services/admin")
        self.assertEqual(self.fetch_service(1), (1, "Haircut", 0))
        self.assertGreater(len(self.appointments_for_service(1)), 0)

    def test_appointments_remain_unchanged_when_service_is_deactivated(self):
        appointments_before = self.appointments_for_service(1)
        self.assertTrue(appointments_before)

        self.client.post("/admin/services/1/delete")

        self.assertEqual(self.appointments_for_service(1), appointments_before)
        with self.connect_test_database() as database:
            self.assertEqual(database.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            self.assertEqual(
                database.execute("PRAGMA foreign_key_check").fetchall(),
                [],
            )

    def test_inactive_service_is_identified_without_delete_action(self):
        self.client.post("/admin/services/1/delete")

        response = self.client.get("/services/admin")
        page = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Haircut", page)
        self.assertIn("Inactive", page)
        self.assertNotIn('action="/admin/services/1/delete"', page)

    def test_active_service_has_accessible_post_form_and_confirmation(self):
        response = self.client.get("/services/admin")
        page = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn('action="/admin/services/1/delete"', page)
        self.assertIn('method="post"', page)
        self.assertIn("confirm('Delete this service?')", page)
        self.assertIn('aria-label="Delete Haircut"', page)

    def test_inactive_service_is_not_in_public_services_or_detail(self):
        self.client.post("/admin/services/1/delete")
        self.client.get("/services/admin")

        listing = self.client.get("/services")
        detail = self.client.get("/services/1")
        self.assertEqual(listing.status_code, 200)
        self.assertNotIn(b"Haircut", listing.data)
        self.assertEqual(detail.status_code, 404)

    def test_unreferenced_delete_flash_is_shown_once(self):
        service_id = self.add_unreferenced_service()
        response = self.client.post(f"/admin/services/{service_id}/delete")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/services/admin")

        admin_page = self.client.get(response.headers["Location"])
        self.assertEqual(
            admin_page.get_data(as_text=True).count(
                "Unreferenced Service was deleted successfully."
            ),
            1,
        )
        refreshed_page = self.client.get("/services/admin")
        self.assertNotIn(
            b"Unreferenced Service was deleted successfully.",
            refreshed_page.data,
        )

    def test_deactivation_flash_is_shown_once(self):
        response = self.client.post("/admin/services/1/delete")
        self.assertEqual(response.status_code, 302)

        admin_page = self.client.get(response.headers["Location"])
        self.assertEqual(
            admin_page.get_data(as_text=True).count(
                "Haircut was marked inactive because appointments reference it."
            ),
            1,
        )
        refreshed_page = self.client.get("/services/admin")
        self.assertNotIn(
            b"Haircut was marked inactive because appointments reference it.",
            refreshed_page.data,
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

    def appointment_count(self, service_id):
        with self.connect_test_database() as database:
            return database.execute(
                "SELECT COUNT(*) FROM appointments WHERE service_id = ?",
                (service_id,),
            ).fetchone()[0]


if __name__ == "__main__":
    unittest.main()
