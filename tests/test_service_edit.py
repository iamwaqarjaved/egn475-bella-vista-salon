import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import app
from werkzeug.security import generate_password_hash


ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = ROOT / "instance" / "salon.sqlite"


class ServiceEditTests(unittest.TestCase):
    def setUp(self):
        self.original_database = app.config["DATABASE"]
        self.original_testing = app.config.get("TESTING", False)
        self.original_counts = self.database_counts(DATABASE_PATH)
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
    def database_counts(path):
        with sqlite3.connect(path) as database:
            return (
                database.execute("SELECT COUNT(*) FROM users").fetchone()[0],
                database.execute("SELECT COUNT(*) FROM services").fetchone()[0],
                database.execute("SELECT COUNT(*) FROM appointments").fetchone()[0],
            )

    def fetch_service(self, service_id):
        with sqlite3.connect(self.test_database) as database:
            return database.execute(
                """
                SELECT id, name, description, duration_minutes, price_cents
                FROM services
                WHERE id = ?
                """,
                (service_id,),
            ).fetchone()

    def post_form(self, service_id=1, **overrides):
        form_data = {
            "name": "Haircut",
            "description": "Professional haircut",
            "duration_minutes": "45",
            "price": "35.00",
        }
        form_data.update(overrides)
        return self.client.post(
            f"/admin/services/{service_id}/edit",
            data=form_data,
        )

    def assert_rejected(self, expected_error, **overrides):
        original_service = self.fetch_service(1)
        response = self.post_form(**overrides)
        self.assertEqual(response.status_code, 400)
        self.assertIn(expected_error.encode(), response.data)
        self.assertEqual(self.fetch_service(1), original_service)
        return response

    def test_admin_lists_database_services_with_edit_links(self):
        with sqlite3.connect(self.test_database) as database:
            services = database.execute(
                "SELECT id, name FROM services ORDER BY name"
            ).fetchall()

        response = self.client.get("/services/admin")
        page = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        for service_id, name in services:
            with self.subTest(service_id=service_id):
                self.assertIn(name, page)
                self.assertIn(
                    f'href="/admin/services/{service_id}/edit"',
                    page,
                )
        self.assertIn('href="/admin/services/new"', page)

    def test_admin_table_scrolls_with_readable_minimum_width(self):
        stylesheet = (
            ROOT / "static" / "css" / "services_admin.css"
        ).read_text(encoding="utf-8")
        wrapper_styles = stylesheet.split(
            ".table-scroll {",
            maxsplit=1,
        )[1].split("}", maxsplit=1)[0]
        table_styles = stylesheet.split(
            ".table-scroll table {",
            maxsplit=1,
        )[1].split("}", maxsplit=1)[0]

        self.assertIn("overflow-x: auto;", wrapper_styles)
        self.assertIn("max-width: 100%;", wrapper_styles)
        self.assertIn("min-width: 60rem;", table_styles)

    def test_get_edit_form_prefills_all_existing_values(self):
        response = self.client.get("/admin/services/1/edit")
        page = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn('value="Haircut"', page)
        self.assertIn("<textarea", page)
        self.assertIn("Professional haircut</textarea>", page)
        self.assertIn('value="45"', page)
        self.assertIn('value="35.00"', page)
        self.assertIn("Save Changes", page)
        self.assertIn("Back to Services Administration", page)
        self.assertIn("css/services_admin.css", page)

    def test_get_unknown_service_returns_404(self):
        response = self.client.get("/admin/services/999/edit")
        self.assertEqual(response.status_code, 404)

    def test_post_unknown_service_returns_404(self):
        response = self.post_form(service_id=999)
        self.assertEqual(response.status_code, 404)

    def test_valid_update_uses_cents_redirects_and_flashes_once(self):
        response = self.post_form(
            name="Updated Haircut",
            description="An updated haircut service",
            duration_minutes="75",
            price="75.25",
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/services/admin")
        self.assertEqual(
            self.fetch_service(1),
            (1, "Updated Haircut", "An updated haircut service", 75, 7525),
        )

        admin_page = self.client.get(response.headers["Location"])
        self.assertEqual(admin_page.status_code, 200)
        self.assertEqual(
            admin_page.get_data(as_text=True).count("Service updated successfully."),
            1,
        )
        refreshed_page = self.client.get("/services/admin")
        self.assertNotIn(b"Service updated successfully.", refreshed_page.data)
        self.assertEqual(
            self.fetch_service(1),
            (1, "Updated Haircut", "An updated haircut service", 75, 7525),
        )

    def test_successful_update_does_not_change_other_service_records(self):
        with sqlite3.connect(self.test_database) as database:
            others_before = database.execute(
                """
                SELECT id, name, description, duration_minutes, price_cents
                FROM services
                WHERE id != 1
                ORDER BY id
                """
            ).fetchall()

        response = self.post_form(name="Updated Haircut")
        self.assertEqual(response.status_code, 302)

        with sqlite3.connect(self.test_database) as database:
            others_after = database.execute(
                """
                SELECT id, name, description, duration_minutes, price_cents
                FROM services
                WHERE id != 1
                ORDER BY id
                """
            ).fetchall()
        self.assertEqual(others_after, others_before)

    def test_blank_service_name_is_rejected(self):
        self.assert_rejected("Service name is required", name="   ")

    def test_service_name_over_80_characters_is_rejected(self):
        response = self.assert_rejected("80 characters or fewer", name="S" * 81)
        self.assertIn(f'value="{"S" * 81}"'.encode(), response.data)

    def test_invalid_descriptions_are_rejected(self):
        self.assert_rejected(
            "Service description is required",
            description=" \t ",
        )

    def test_invalid_durations_are_rejected(self):
        for invalid_duration, expected_error in (
            ("abc", "whole number between 15 and 240"),
            ("14", "between 15 and 240"),
            ("241", "between 15 and 240"),
        ):
            with self.subTest(duration=invalid_duration):
                response = self.assert_rejected(
                    expected_error,
                    duration_minutes=invalid_duration,
                )
                self.assertIn(
                    f'value="{invalid_duration}"'.encode(),
                    response.data,
                )

    def test_invalid_prices_are_rejected(self):
        for invalid_price, expected_error in (
            ("abc", "valid amount greater than $0.00"),
            ("0", "greater than $0.00"),
            ("-1.25", "greater than $0.00"),
            ("12.500", "no more than two decimal places"),
        ):
            with self.subTest(price=invalid_price):
                response = self.assert_rejected(
                    expected_error,
                    price=invalid_price,
                )
                self.assertIn(f'value="{invalid_price}"'.encode(), response.data)

    def test_extreme_price_edit_is_rejected_without_changing_service(self):
        original_propagation = app.config.get("PROPAGATE_EXCEPTIONS")
        app.config["PROPAGATE_EXCEPTIONS"] = False
        try:
            response = self.assert_rejected(
                "Price must not exceed",
                price="9" * 500,
            )
        finally:
            app.config["PROPAGATE_EXCEPTIONS"] = original_propagation

        self.assertNotIn(b"Traceback", response.data)

    def test_all_submitted_values_are_preserved_after_validation_errors(self):
        response = self.post_form(
            name="  Submitted Name  ",
            description="Submitted description",
            duration_minutes="not a number",
            price="12.500",
        )
        page = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 400)
        self.assertIn('value="  Submitted Name  "', page)
        self.assertIn("Submitted description</textarea>", page)
        self.assertIn('value="not a number"', page)
        self.assertIn('value="12.500"', page)
        self.assertIn("Duration must be a whole number", page)
        self.assertIn("Price must have no more than two decimal places", page)

    def test_duplicate_service_name_is_rejected(self):
        response = self.assert_rejected(
            "A service with this name already exists",
            name="Hair Coloring",
        )
        self.assertIn('value="Hair Coloring"', response.get_data(as_text=True))

    def test_existing_service_name_does_not_conflict_with_itself(self):
        response = self.post_form(
            description="Updated description",
            price="36.50",
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            self.fetch_service(1),
            (1, "Haircut", "Updated description", 45, 3650),
        )

    def test_original_database_is_unchanged(self):
        self.assertEqual(self.database_counts(DATABASE_PATH), self.original_counts)


if __name__ == "__main__":
    unittest.main()
