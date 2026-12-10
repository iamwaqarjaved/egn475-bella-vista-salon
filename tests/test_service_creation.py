import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import app
from werkzeug.security import generate_password_hash


ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = ROOT / "instance" / "salon.sqlite"


class ServiceCreationTests(unittest.TestCase):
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

    def service_count(self):
        return self.database_counts(self.test_database)[1]

    def post_form(self, **overrides):
        form_data = {
            "name": "Test Service",
            "description": "A test service description",
            "duration_minutes": "45",
            "price": "12.50",
        }
        form_data.update(overrides)
        return self.client.post("/admin/services/new", data=form_data)

    def assert_rejected(self, expected_error, **overrides):
        initial_count = self.service_count()
        response = self.post_form(**overrides)
        self.assertEqual(response.status_code, 400)
        self.assertIn(expected_error.encode(), response.data)
        self.assertEqual(self.service_count(), initial_count)
        return response

    def test_get_service_form(self):
        response = self.client.get("/admin/services/new")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Add New Service", response.data)

    def test_mobile_service_form_uses_one_column_with_full_width_fields(self):
        stylesheet = (
            ROOT / "static" / "css" / "services_admin.css"
        ).read_text(encoding="utf-8")
        mobile_styles = stylesheet.split(
            "@media (max-width: 768px)",
            maxsplit=1,
        )[1]

        self.assertIn("grid-template-columns: repeat(2, minmax(0, 1fr));", stylesheet)
        self.assertIn("grid-template-columns: minmax(0, 1fr);", mobile_styles)
        self.assertIn(".form-field {\n  min-width: 0;", stylesheet)
        self.assertIn(".form-field input,\n.form-field textarea {", stylesheet)
        self.assertIn("width: 100%;", stylesheet)

    def test_valid_creation_redirects_and_flashes_once(self):
        initial_count = self.service_count()
        response = self.post_form()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/services")
        self.assertEqual(self.service_count(), initial_count + 1)
        with sqlite3.connect(self.test_database) as database:
            price_cents = database.execute(
                "SELECT price_cents FROM services WHERE name = ?",
                ("Test Service",),
            ).fetchone()[0]
        self.assertEqual(price_cents, 1250)

        services_response = self.client.get(response.headers["Location"])
        self.assertEqual(services_response.status_code, 200)
        self.assertIn(b"Service created successfully.", services_response.data)
        self.assertEqual(self.service_count(), initial_count + 1)

        refreshed_response = self.client.get("/services")
        self.assertNotIn(b"Service created successfully.", refreshed_response.data)
        self.assertEqual(self.service_count(), initial_count + 1)

    def test_blank_name_is_rejected(self):
        self.assert_rejected("Service name is required", name="")

    def test_whitespace_name_is_rejected(self):
        self.assert_rejected("Service name is required", name=" \t ")

    def test_name_longer_than_80_characters_is_rejected(self):
        self.assert_rejected("80 characters or fewer", name="S" * 81)

    def test_blank_description_is_rejected(self):
        self.assert_rejected("Service description is required", description="  ")

    def test_duration_below_minimum_is_rejected(self):
        self.assert_rejected("between 15 and 240", duration_minutes="14")

    def test_duration_above_maximum_is_rejected(self):
        self.assert_rejected("between 15 and 240", duration_minutes="241")

    def test_non_integer_duration_is_rejected(self):
        response = self.assert_rejected(
            "whole number between 15 and 240",
            duration_minutes="abc",
        )
        self.assertIn(b'value="abc"', response.data)

    def test_zero_price_is_rejected(self):
        self.assert_rejected("greater than $0.00", price="0")

    def test_negative_price_is_rejected(self):
        self.assert_rejected("greater than $0.00", price="-1.25")

    def test_non_numeric_price_is_rejected(self):
        response = self.assert_rejected(
            "valid amount greater than $0.00",
            price="abc",
        )
        self.assertIn(b'value="abc"', response.data)

    def test_price_with_more_than_two_decimal_places_is_rejected(self):
        response = self.assert_rejected(
            "no more than two decimal places",
            price="12.500",
        )
        self.assertIn(b'value="12.500"', response.data)

    def test_maximum_sqlite_integer_price_is_accepted(self):
        response = self.post_form(
            name="Maximum Price Service",
            price="92233720368547758.07",
        )

        self.assertEqual(response.status_code, 302)
        with sqlite3.connect(self.test_database) as database:
            service_id, price_cents = database.execute(
                "SELECT id, price_cents FROM services WHERE name = ?",
                ("Maximum Price Service",),
            ).fetchone()
        self.assertEqual(price_cents, 9223372036854775807)

        customer = self.create_authenticated_client("client")
        rendered_pages = (
            self.client.get("/services").get_data(as_text=True),
            self.client.get(f"/services/{service_id}").get_data(as_text=True),
            self.client.get("/services/admin").get_data(as_text=True),
            customer.get(f"/book/review?service_id={service_id}").get_data(as_text=True),
        )
        for page_index, page in enumerate(rendered_pages):
            with self.subTest(page_index=page_index):
                self.assertIn("$92233720368547758.07", page)

    def test_price_above_sqlite_integer_limit_is_rejected(self):
        for price in ("92233720368547758.08", "9" * 500):
            with self.subTest(price_length=len(price)):
                original_propagation = app.config.get("PROPAGATE_EXCEPTIONS")
                app.config["PROPAGATE_EXCEPTIONS"] = False
                try:
                    response = self.assert_rejected(
                        "Price must not exceed",
                        price=price,
                    )
                finally:
                    app.config["PROPAGATE_EXCEPTIONS"] = original_propagation

                self.assertNotIn(b"Traceback", response.data)

    def test_all_submitted_values_are_preserved_after_validation_failure(self):
        response = self.post_form(
            name="  Test Name  ",
            description="A description to preserve",
            duration_minutes="abc",
            price="12.500",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Duration must be a whole number", response.data)
        self.assertIn(b"Price must have no more than two decimal places", response.data)
        self.assertIn(b'value="  Test Name  "', response.data)
        self.assertIn(b"A description to preserve", response.data)
        self.assertIn(b'value="abc"', response.data)
        self.assertIn(b'value="12.500"', response.data)

    def test_duplicate_service_name_displays_useful_error(self):
        response = self.assert_rejected(
            "A service with this name already exists",
            name="Haircut",
        )
        self.assertIn(b'value="Haircut"', response.data)

    def test_existing_service_listing_and_detail_routes_work(self):
        listing = self.client.get("/services")
        detail = self.client.get("/services/1")
        self.assertEqual(listing.status_code, 200)
        self.assertIn(b"Haircut", listing.data)
        self.assertEqual(detail.status_code, 200)

    def test_original_database_is_unchanged(self):
        self.assertEqual(self.database_counts(DATABASE_PATH), self.original_counts)


if __name__ == "__main__":
    unittest.main()
