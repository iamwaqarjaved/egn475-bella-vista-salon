import sqlite3
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from app import app
from werkzeug.security import generate_password_hash


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schema.sql"
STAFF_ROUTES = (
    ("/services/admin", ("GET",)),
    ("/admin/services/new", ("GET", "POST")),
    ("/admin/services/1/edit", ("GET", "POST")),
    ("/admin/services/1/delete", ("POST",)),
    ("/calendar", ("GET",)),
    ("/admin/appointments/1/status", ("POST",)),
)


class AuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.original_config = {
            key: app.config.get(key)
            for key in ("DATABASE", "TESTING", "SECRET_KEY")
        }
        self.temp_directory = tempfile.TemporaryDirectory()
        self.test_database = Path(self.temp_directory.name) / "salon.sqlite"
        app.config.update(
            DATABASE=str(self.test_database),
            TESTING=True,
            SECRET_KEY="stage-three-test-secret",
        )
        with sqlite3.connect(self.test_database) as database:
            database.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

        self.password = "stage-three-test-password"
        self.user_ids = {
            role: self.create_user(role)
            for role in ("client", "staff")
        }
        self.guest = app.test_client()
        self.client = self.authenticated_client("client")
        self.staff = self.authenticated_client("staff")

    def tearDown(self):
        app.config.update(**self.original_config)
        self.temp_directory.cleanup()

    def create_user(self, role):
        with sqlite3.connect(self.test_database) as database:
            cursor = database.execute(
                """
                INSERT INTO users (username, password_hash, role)
                VALUES (?, ?, ?)
                """,
                (
                    f"stage-three-{role}",
                    generate_password_hash(self.password),
                    role,
                ),
            )
            database.commit()
            return cursor.lastrowid

    def authenticated_client(self, role):
        client = app.test_client()
        with client.session_transaction() as session:
            session["user_id"] = self.user_ids[role]
        return client

    def assert_private_cache_headers(self, response):
        self.assertEqual(
            response.headers["Cache-Control"],
            "no-store, private",
        )
        self.assertEqual(response.headers["Pragma"], "no-cache")
        self.assertEqual(response.headers["Expires"], "0")

    def test_authenticated_pages_use_private_cache_policy(self):
        protected_pages = (
            (self.staff, "/calendar"),
            (self.staff, "/appointments"),
            (self.staff, "/services/admin"),
            (self.staff, "/admin/services/new"),
            (self.client, "/appointments"),
            (self.client, "/book"),
        )
        for authenticated_client, path in protected_pages:
            with self.subTest(path=path):
                response = authenticated_client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assert_private_cache_headers(response)

        calendar_response = self.staff.get("/calendar")
        self.assertIn(b'window.addEventListener("pagehide"', calendar_response.data)
        self.assertIn(b'window.addEventListener("pageshow"', calendar_response.data)

        denied_response = self.client.get("/calendar")
        self.assertEqual(denied_response.status_code, 403)
        self.assert_private_cache_headers(denied_response)

    def test_public_pages_and_static_assets_do_not_get_private_cache_policy(self):
        for path in ("/", "/services", "/static/css/auth.css"):
            with self.subTest(path=path):
                response = self.staff.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn(
                    "no-store",
                    response.headers.get("Cache-Control", ""),
                )
                if path != "/static/css/auth.css":
                    self.assertNotIn(
                        b'window.addEventListener("pagehide"',
                        response.data,
                    )

    def test_guest_staff_calendar_redirect_preserves_safe_destination(self):
        response = self.guest.get("/calendar?date=2030-01-02")

        self.assertEqual(response.status_code, 302)
        login_location = response.headers["Location"]
        login_url = urlsplit(login_location)
        self.assertEqual(login_url.path, "/login")
        next_destination = parse_qs(login_url.query)["next"][0]
        protected_url = "/calendar?date=2030-01-02"
        self.assertEqual(next_destination, protected_url)

        login_page = self.guest.get(login_location)
        self.assertEqual(login_page.status_code, 200)

        class LoginFormParser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.actions = []

            def handle_starttag(self, tag, attrs):
                if tag == "form":
                    action = dict(attrs).get("action")
                    if action:
                        self.actions.append(action)

        parser = LoginFormParser()
        parser.feed(login_page.get_data(as_text=True))
        self.assertEqual(len(parser.actions), 1)
        form_action = parser.actions[0]
        self.assertEqual(
            parse_qs(urlsplit(form_action).query)["next"][0],
            protected_url,
        )

        login_response = self.guest.post(
            form_action,
            data={
                "username": "stage-three-staff",
                "password": self.password,
            },
        )
        self.assertEqual(login_response.status_code, 302)
        self.assertEqual(login_response.headers["Location"], protected_url)

    def test_authenticated_client_gets_custom_403_for_staff_calendar(self):
        response = self.client.get("/calendar")

        self.assertEqual(response.status_code, 403)
        self.assertIn(b"Access Denied", response.data)
        self.assertIn(
            b"not authorized to access the requested staff resource",
            response.data,
        )

    def test_staff_can_access_staff_calendar(self):
        response = self.staff.get("/calendar?date=2026-11-25")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Staff Calendar", response.data)

    def test_guest_services_admin_redirects_to_login(self):
        response = self.guest.get("/services/admin")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(urlsplit(response.headers["Location"]).path, "/login")

    def test_client_services_admin_gets_403_and_staff_can_access(self):
        client_response = self.client.get("/services/admin")
        staff_response = self.staff.get("/services/admin")

        self.assertEqual(client_response.status_code, 403)
        self.assertEqual(staff_response.status_code, 200)

    def test_guest_staff_mutations_redirect_before_view_execution(self):
        mutation_routes = (
            ("/admin/services/new", {"name": "Blocked service"}),
            ("/admin/services/1/edit", {"name": "Blocked edit"}),
            ("/admin/services/1/delete", {}),
            (
                "/admin/appointments/1/status",
                {"expected_status": "Pending", "new_status": "Confirmed"},
            ),
        )
        for path, data in mutation_routes:
            with self.subTest(path=path):
                response = self.guest.post(path, data=data)
                self.assertEqual(response.status_code, 302)
                self.assertEqual(
                    urlsplit(response.headers["Location"]).path,
                    "/login",
                )

    def test_clients_cannot_access_any_staff_route_or_method(self):
        for path, methods in STAFF_ROUTES:
            for method in methods:
                with self.subTest(path=path, method=method):
                    response = self.client.open(path, method=method)
                    self.assertEqual(response.status_code, 403)

    def test_client_staff_mutations_return_403_without_changing_records(self):
        with sqlite3.connect(self.test_database) as database:
            services_before = database.execute(
                "SELECT id, name, active FROM services ORDER BY id"
            ).fetchall()
            appointments_before = database.execute(
                "SELECT id, status FROM appointments ORDER BY id"
            ).fetchall()

        mutation_routes = (
            ("/admin/services/new", {"name": "Blocked service"}),
            ("/admin/services/1/edit", {"name": "Blocked edit"}),
            ("/admin/services/1/delete", {}),
            (
                "/admin/appointments/1/status",
                {"expected_status": "Pending", "new_status": "Confirmed"},
            ),
        )
        for path, data in mutation_routes:
            with self.subTest(path=path):
                response = self.client.post(path, data=data)
                self.assertEqual(response.status_code, 403)

        with sqlite3.connect(self.test_database) as database:
            self.assertEqual(
                database.execute(
                    "SELECT id, name, active FROM services ORDER BY id"
                ).fetchall(),
                services_before,
            )
            self.assertEqual(
                database.execute(
                    "SELECT id, status FROM appointments ORDER BY id"
                ).fetchall(),
                appointments_before,
            )

    def test_staff_service_and_appointment_post_behavior_is_preserved(self):
        service_response = self.staff.post(
            "/admin/services/new",
            data={
                "name": "Staff-created service",
                "description": "A valid test service",
                "duration_minutes": "45",
                "price": "25.00",
            },
        )
        self.assertEqual(service_response.status_code, 302)
        self.assertEqual(service_response.headers["Location"], "/services")

        status_response = self.staff.post(
            "/admin/appointments/1/status",
            data={"expected_status": "Pending", "new_status": "Confirmed"},
        )
        self.assertEqual(status_response.status_code, 302)
        self.assertEqual(
            status_response.headers["Location"],
            "/calendar?date=2026-11-25",
        )
        with sqlite3.connect(self.test_database) as database:
            self.assertEqual(
                database.execute(
                    "SELECT status FROM appointments WHERE id = 1"
                ).fetchone()[0],
                "Confirmed",
            )

    def test_booking_and_history_require_login_and_booking_is_client_only(self):
        self.assertEqual(self.guest.get("/book").status_code, 302)
        self.assertEqual(
            self.guest.get("/book/review?service_id=1").status_code,
            302,
        )
        self.assertEqual(self.guest.get("/appointments").status_code, 302)
        self.assertEqual(self.staff.get("/book").status_code, 403)
        self.assertEqual(self.staff.get("/book/review?service_id=1").status_code, 403)
        self.assertEqual(self.client.get("/book").status_code, 200)
        self.assertEqual(
            self.client.get("/book/review?service_id=1").status_code,
            200,
        )
        self.assertEqual(self.client.get("/appointments").status_code, 200)

    def test_role_specific_navigation(self):
        guest_page = self.guest.get("/").get_data(as_text=True)
        client_page = self.client.get("/").get_data(as_text=True)
        staff_page = self.staff.get("/").get_data(as_text=True)

        self.assertIn('href="/login"', guest_page)
        self.assertIn('href="/register"', guest_page)
        self.assertNotIn('href="/calendar"', guest_page)
        self.assertNotIn('href="/services/admin"', guest_page)

        self.assertIn('href="/book"', client_page)
        self.assertIn('href="/appointments"', client_page)
        self.assertNotIn('href="/calendar"', client_page)
        self.assertNotIn('href="/services/admin"', client_page)
        self.assertIn('action="/logout"', client_page)
        self.assertIn('method="post"', client_page)

        self.assertIn('href="/calendar"', staff_page)
        self.assertIn('href="/services/admin"', staff_page)
        self.assertIn('href="/admin/services/new"', staff_page)
        self.assertNotIn('href="/book"', staff_page)
        self.assertNotIn('href="/appointments"', staff_page)
        self.assertIn('action="/logout"', staff_page)


if __name__ == "__main__":
    unittest.main()
