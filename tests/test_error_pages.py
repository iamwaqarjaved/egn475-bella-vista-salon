import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import app
from werkzeug.security import generate_password_hash


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schema.sql"
PICO_CSS_URL = (
    "https://cdn.jsdelivr.net/npm/@picocss/pico@2/css/pico.min.css"
)


class ErrorPageTests(unittest.TestCase):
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
            SECRET_KEY="stage-five-test-secret",
        )
        with sqlite3.connect(self.test_database) as database:
            database.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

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
                    f"stage-five-{role}",
                    generate_password_hash("test-only-password"),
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

    def assert_shared_layout(self, response):
        page = response.get_data(as_text=True)
        self.assertIn('<main class="container">', page)
        self.assertEqual(page.count(PICO_CSS_URL), 1)

    def assert_custom_404(self, client):
        response = client.get("/path-that-does-not-exist")

        self.assertEqual(response.status_code, 404)
        self.assertIn(b"Page Not Found", response.data)
        self.assertIn(
            b"We couldn't find the page you requested.",
            response.data,
        )
        self.assertIn(b'href="/"', response.data)
        self.assertIn(b"Return to Home", response.data)
        self.assert_shared_layout(response)

    def test_unknown_url_returns_custom_404_for_guest(self):
        self.assert_custom_404(self.guest)

    def test_unknown_url_returns_custom_404_for_client(self):
        self.assert_custom_404(self.client)

    def test_unknown_url_returns_custom_404_for_staff(self):
        self.assert_custom_404(self.staff)

    def test_403_still_returns_custom_403_without_becoming_404(self):
        response = self.client.get("/calendar")

        self.assertEqual(response.status_code, 403)
        self.assertIn(b"Access Denied", response.data)
        self.assertIn(
            b"not authorized to access the requested staff resource",
            response.data,
        )
        self.assert_shared_layout(response)

    def test_other_http_errors_keep_their_status_codes(self):
        response = self.staff.get("/calendar?date=not-a-date")

        self.assertEqual(response.status_code, 400)
        self.assertNotEqual(response.status_code, 404)

    def test_public_routes_remain_accessible(self):
        for path in ("/", "/services", "/services/1", "/register", "/login"):
            with self.subTest(path=path):
                response = self.guest.get(path)
                self.assertEqual(response.status_code, 200)
                self.assert_shared_layout(response)

    def test_professional_home_page_content_and_responsive_stylesheet(self):
        guest_response = self.guest.get("/")
        guest_page = guest_response.get_data(as_text=True)

        self.assertEqual(guest_response.status_code, 200)
        self.assertIn("Feel confident. Look your best.", guest_page)
        self.assertIn("Services for every occasion", guest_page)
        self.assertIn("css/home.css", guest_page)
        self.assertIn('href="/register"', guest_page)
        self.assertIn('href="/login"', guest_page)
        hero_actions = guest_page.split('<div class="hero-actions">', 1)[1]
        hero_actions = hero_actions.split("</div>", 1)[0]
        self.assertIn(
            '<a href="/login" role="button" class="secondary">Log in</a>',
            hero_actions,
        )

        client_page = self.client.get("/").get_data(as_text=True)
        staff_page = self.staff.get("/").get_data(as_text=True)
        self.assertIn('href="/book"', client_page)
        self.assertIn('href="/appointments"', client_page)
        self.assertIn('href="/calendar"', staff_page)
        self.assertIn('href="/services/admin"', staff_page)

    def test_authenticated_workflows_render_with_shared_pico_layout(self):
        pages = (
            (self.client, "/book"),
            (self.client, "/appointments"),
            (self.staff, "/calendar"),
            (self.staff, "/services/admin"),
            (self.client, "/book/review?service_id=1"),
        )
        for client, path in pages:
            with self.subTest(path=path):
                response = client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assert_shared_layout(response)

    def test_role_specific_navigation_remains_correct(self):
        guest_page = self.guest.get("/").get_data(as_text=True)
        client_page = self.client.get("/").get_data(as_text=True)
        staff_page = self.staff.get("/").get_data(as_text=True)

        for page in (guest_page, client_page, staff_page):
            self.assertIn('aria-label="Bella Vista Salon home"', page)
            self.assertIn('class="brand-mark" aria-hidden="true">BV</span>', page)
            self.assertIn('class="brand-name">Bella Vista</span>', page)

        self.assertIn('href="/login"', guest_page)
        self.assertIn('href="/register"', guest_page)
        self.assertNotIn('href="/calendar"', guest_page)

        self.assertIn('href="/book"', client_page)
        self.assertIn('href="/appointments"', client_page)
        self.assertIn("Log out", client_page)
        self.assertNotIn('href="/calendar"', client_page)
        self.assertNotIn('href="/services/admin"', client_page)

        self.assertIn('href="/calendar"', staff_page)
        self.assertIn('href="/services/admin"', staff_page)
        self.assertIn('href="/admin/services/new"', staff_page)
        self.assertIn("Log out", staff_page)
        self.assertNotIn('href="/book"', staff_page)
        self.assertNotIn('href="/appointments"', staff_page)

    def test_navigation_styles_keep_desktop_row_and_stack_at_narrow_widths(self):
        base_template = (
            ROOT / "templates" / "base.html"
        ).read_text(encoding="utf-8")
        navigation_styles = base_template.split(
            "</style>",
            maxsplit=1,
        )[0]

        self.assertIn(".site-links {", navigation_styles)
        self.assertIn("flex-wrap: nowrap;", navigation_styles)
        self.assertIn("@media (max-width: 900px)", navigation_styles)
        self.assertIn("flex-direction: column;", navigation_styles)
        self.assertIn("justify-content: center;", navigation_styles)
        self.assertIn("flex-wrap: wrap;", navigation_styles)
        self.assertIn("white-space: nowrap;", navigation_styles)
        self.assertIn("min-width: 5.5rem;", navigation_styles)
        self.assertIn("prefers-reduced-motion: reduce", navigation_styles)

    def test_calendar_date_form_resets_flex_sizing_on_mobile(self):
        stylesheet = (
            ROOT / "static" / "css" / "calendar.css"
        ).read_text(encoding="utf-8")
        desktop_styles, mobile_styles = stylesheet.split(
            "@media (max-width: 600px)",
            maxsplit=1,
        )

        self.assertIn("flex: 1 1 15rem;", desktop_styles)
        self.assertIn(
            ".date-form label {\n    flex: 0 1 auto;",
            mobile_styles,
        )
        self.assertIn(
            ".date-form input {\n    margin-bottom: 0;",
            mobile_styles,
        )


if __name__ == "__main__":
    unittest.main()
