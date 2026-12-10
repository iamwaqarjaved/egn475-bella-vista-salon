import sqlite3
import tempfile
import unittest
from pathlib import Path

from flask import g
from werkzeug.security import check_password_hash, generate_password_hash

from app import app


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schema.sql"


class AuthenticationTests(unittest.TestCase):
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
            SECRET_KEY="stage-two-test-secret",
        )
        with sqlite3.connect(self.test_database) as database:
            database.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.client = app.test_client()

    def tearDown(self):
        app.config.update(**self.original_config)
        self.temp_directory.cleanup()

    def create_user(self, username="client-user", password="test-password-123"):
        password_hash = generate_password_hash(password)
        with sqlite3.connect(self.test_database) as database:
            cursor = database.execute(
                """
                INSERT INTO users (username, password_hash, role)
                VALUES (?, ?, 'client')
                """,
                (username, password_hash),
            )
            database.commit()
            return cursor.lastrowid, password_hash

    def fetch_user(self, username):
        with sqlite3.connect(self.test_database) as database:
            return database.execute(
                """
                SELECT id, username, password_hash, role
                FROM users
                WHERE username = ?
                """,
                (username,),
            ).fetchone()

    def test_auth_pages_render_and_link_to_each_other(self):
        registration_page = self.client.get("/register")
        login_page = self.client.get("/login")
        home_page = self.client.get("/")

        self.assertEqual(registration_page.status_code, 200)
        self.assertIn(b"Create an Account", registration_page.data)
        self.assertIn(b"css/auth.css", registration_page.data)
        self.assertIn(b'href="/login"', registration_page.data)
        self.assertEqual(login_page.status_code, 200)
        self.assertIn(b"Log In", login_page.data)
        self.assertIn(b'action="/login"', login_page.data)
        self.assertIn(b'href="/register"', login_page.data)
        self.assertIn(b'href="/login"', home_page.data)
        self.assertIn(b'href="/register"', home_page.data)

    def test_valid_registration_creates_client_and_redirects_to_login(self):
        response = self.client.post(
            "/register",
            data={"username": "new-client", "password": "test-password-123"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/login")
        user = self.fetch_user("new-client")
        self.assertEqual(user[3], "client")
        login_page = self.client.get(response.headers["Location"])
        self.assertIn(b"Your account has been created. Please log in.", login_page.data)

    def test_registration_stores_a_werkzeug_password_hash(self):
        password = "test-password-123"
        self.client.post(
            "/register",
            data={"username": "hash-client", "password": password},
        )

        user = self.fetch_user("hash-client")
        self.assertNotEqual(user[2], password)
        self.assertNotIn(password, user[2])
        self.assertTrue(check_password_hash(user[2], password))

    def test_registration_rejects_blank_username(self):
        response = self.client.post(
            "/register",
            data={"username": "  ", "password": "test-password-123"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Username is required.", response.data)
        self.assertIsNone(self.fetch_user(""))

    def test_registration_rejects_password_shorter_than_eight_characters(self):
        response = self.client.post(
            "/register",
            data={"username": "short-password", "password": "1234567"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Password must be at least 8 characters.", response.data)
        self.assertIsNone(self.fetch_user("short-password"))

    def test_duplicate_registration_shows_friendly_error(self):
        self.create_user(username="taken-name")

        response = self.client.post(
            "/register",
            data={"username": "taken-name", "password": "different-test-password"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"That username is taken.", response.data)
        self.assertNotIn(b"UNIQUE constraint failed", response.data)
        self.assertNotIn(b"Traceback", response.data)
        with sqlite3.connect(self.test_database) as database:
            self.assertEqual(
                database.execute(
                    "SELECT COUNT(*) FROM users WHERE username = ?",
                    ("taken-name",),
                ).fetchone()[0],
                1,
            )

    def test_registration_ignores_submitted_staff_role(self):
        response = self.client.post(
            "/register",
            data={
                "username": "attempted-staff",
                "password": "test-password-123",
                "role": "staff",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.fetch_user("attempted-staff")[3], "client")

    def test_successful_login_sets_only_authenticated_user_id(self):
        user_id, _ = self.create_user()
        login_page = self.client.get("/login")
        self.assertEqual(login_page.status_code, 200)
        self.assertIn(b'action="/login"', login_page.data)

        response = self.client.post(
            "/login",
            data={"username": "client-user", "password": "test-password-123"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/")
        with self.client.session_transaction() as session:
            self.assertEqual(dict(session), {"user_id": user_id})

    def test_login_clears_existing_session_before_setting_user_id(self):
        user_id, _ = self.create_user()
        with self.client.session_transaction() as session:
            session["user_id"] = 9999
            session["unrelated"] = "remove-me"

        response = self.client.post(
            "/login",
            data={"username": "client-user", "password": "test-password-123"},
        )

        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as session:
            self.assertEqual(dict(session), {"user_id": user_id})

    def test_incorrect_password_uses_generic_login_error(self):
        self.create_user()

        response = self.client.post(
            "/login",
            data={"username": "client-user", "password": "wrong-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Invalid username or password.", response.data)

    def test_unknown_username_uses_the_same_generic_login_error(self):
        response = self.client.post(
            "/login",
            data={"username": "unknown-client", "password": "wrong-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Invalid username or password.", response.data)

    def test_login_rejects_unsafe_open_redirect_and_accepts_local_target(self):
        self.create_user()

        external = self.client.post(
            "/login?next=https://attacker.example/",
            data={"username": "client-user", "password": "test-password-123"},
        )
        self.assertEqual(external.headers["Location"], "/")

        protocol_relative = self.client.post(
            "/login?next=//example.com",
            data={"username": "client-user", "password": "test-password-123"},
        )
        self.assertEqual(protocol_relative.headers["Location"], "/")

        local = self.client.post(
            "/login?next=%2Fservices",
            data={"username": "client-user", "password": "test-password-123"},
        )
        self.assertEqual(local.headers["Location"], "/services")

    def test_logout_clears_session_and_get_is_not_allowed(self):
        self.create_user()
        self.client.post(
            "/login",
            data={"username": "client-user", "password": "test-password-123"},
        )

        response = self.client.post("/logout")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/")
        self.assertEqual(response.headers["Cache-Control"], "no-store, private")
        with self.client.session_transaction() as session:
            self.assertEqual(dict(session), {})
        protected_page = self.client.get("/appointments")
        self.assertEqual(protected_page.status_code, 302)
        self.assertTrue(protected_page.headers["Location"].startswith("/login?next="))
        self.assertEqual(self.client.get("/logout").status_code, 405)

    def test_anonymous_request_has_no_current_user(self):
        with self.client:
            response = self.client.get("/")
            self.assertEqual(response.status_code, 200)
            self.assertIsNone(g.user)

    def test_authenticated_request_loads_safe_current_user(self):
        user_id, password_hash = self.create_user()
        with self.client.session_transaction() as session:
            session["user_id"] = user_id

        with self.client:
            response = self.client.get("/")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                g.user,
                {"id": user_id, "username": "client-user", "role": "client"},
            )
            self.assertNotIn("password_hash", g.user)
            self.assertNotIn(password_hash.encode(), response.data)

    def test_deleted_user_id_clears_invalid_session(self):
        user_id, _ = self.create_user()
        with sqlite3.connect(self.test_database) as database:
            database.execute("DELETE FROM users WHERE id = ?", (user_id,))
            database.commit()
        with self.client.session_transaction() as session:
            session["user_id"] = user_id

        with self.client:
            response = self.client.get("/")
            self.assertEqual(response.status_code, 200)
            self.assertIsNone(g.user)

        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)


if __name__ == "__main__":
    unittest.main()
