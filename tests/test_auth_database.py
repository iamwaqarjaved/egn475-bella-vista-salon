import os
import shutil
import sqlite3
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from werkzeug.security import check_password_hash

import db
from app import app


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schema.sql"
LIVE_DATABASE_PATH = ROOT / "instance" / "salon.sqlite"


class AuthenticationDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.original_database = app.config["DATABASE"]
        self.temp_directory = tempfile.TemporaryDirectory()
        self.test_database = Path(self.temp_directory.name) / "salon.sqlite"
        app.config["DATABASE"] = str(self.test_database)

    def tearDown(self):
        app.config["DATABASE"] = self.original_database
        self.temp_directory.cleanup()

    @contextmanager
    def connect_database(self, legacy_roles=False, copy_live=False):
        if copy_live:
            shutil.copy2(LIVE_DATABASE_PATH, self.test_database)
            database = sqlite3.connect(self.test_database)
            database.row_factory = sqlite3.Row
            database.execute("PRAGMA foreign_keys = ON")
            try:
                yield database
            finally:
                database.close()
            return

        database = sqlite3.connect(self.test_database)
        database.row_factory = sqlite3.Row
        database.execute("PRAGMA foreign_keys = ON")
        schema = SCHEMA_PATH.read_text(encoding="utf-8")
        if legacy_roles:
            schema = schema.replace(
                "role IN ('client', 'staff')",
                "role IN ('admin', 'staff', 'client')",
            )
        database.executescript(schema)
        database.commit()
        try:
            yield database
        finally:
            database.close()

    def test_fresh_schema_has_supported_user_roles_and_nullable_ownership(self):
        with self.connect_database() as database:
            columns = database.execute("PRAGMA table_info(users)").fetchall()
            self.assertEqual(
                [(row["name"], row["type"], row["notnull"], row["pk"]) for row in columns],
                [
                    ("id", "INTEGER", 0, 1),
                    ("username", "TEXT", 1, 0),
                    ("password_hash", "TEXT", 1, 0),
                    ("role", "TEXT", 1, 0),
                ],
            )

            users_sql = database.execute(
                "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'users'"
            ).fetchone()["sql"]
            self.assertIn("role IN ('client', 'staff')", users_sql)
            self.assertNotIn("'admin'", users_sql)

            appointment_columns = {
                row["name"]: row for row in database.execute(
                    "PRAGMA table_info(appointments)"
                )
            }
            self.assertEqual(appointment_columns["user_id"]["notnull"], 0)
            user_foreign_key = next(
                row
                for row in database.execute("PRAGMA foreign_key_list(appointments)")
                if row["from"] == "user_id"
            )
            self.assertEqual(
                (user_foreign_key["table"], user_foreign_key["to"]),
                ("users", "id"),
            )
            self.assertEqual(
                database.execute(
                    "SELECT COUNT(*) FROM appointments WHERE user_id IS NULL"
                ).fetchone()[0],
                4,
            )
            self.assertEqual(database.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_role_constraint_accepts_client_and_staff_only(self):
        with self.connect_database() as database:
            database.executemany(
                """
                INSERT INTO users (username, password_hash, role)
                VALUES (?, ?, ?)
                """,
                (
                    ("client-user", "test-hash-client", "client"),
                    ("staff-user", "test-hash-staff", "staff"),
                ),
            )
            for role in ("admin", "owner", "unknown"):
                with self.subTest(role=role):
                    with self.assertRaises(sqlite3.IntegrityError):
                        database.execute(
                            """
                            INSERT INTO users (username, password_hash, role)
                            VALUES (?, ?, ?)
                            """,
                            (f"rejected-{role}", "test-hash", role),
                        )

    def test_staff_provisioning_stores_only_a_valid_hash(self):
        password = "testpass"
        with self.connect_database() as database, patch.dict(
            os.environ,
            {"STAFF_USERNAME": "initial-staff", "STAFF_PASSWORD": password},
        ):
            self.assertTrue(db.seed_staff_account(database))
            user = database.execute(
                "SELECT username, password_hash, role FROM users"
            ).fetchone()

            self.assertEqual(user["username"], "initial-staff")
            self.assertEqual(user["role"], "staff")
            self.assertNotEqual(user["password_hash"], password)
            self.assertNotIn(password, user["password_hash"])
            self.assertTrue(check_password_hash(user["password_hash"], password))
            self.assertEqual(
                database.execute("SELECT COUNT(*) FROM users").fetchone()[0],
                1,
            )
            self.assertEqual(database.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_repeated_staff_provisioning_does_not_duplicate_or_reset_account(self):
        password = "test-only-password"
        with self.connect_database() as database:
            with patch.dict(
                os.environ,
                {"STAFF_USERNAME": "initial-staff", "STAFF_PASSWORD": password},
            ):
                self.assertTrue(db.seed_staff_account(database))
            original_hash = database.execute(
                "SELECT password_hash FROM users WHERE username = ?",
                ("initial-staff",),
            ).fetchone()["password_hash"]

            with patch.dict(
                os.environ,
                {
                    "STAFF_USERNAME": "initial-staff",
                    "STAFF_PASSWORD": "different-test-password",
                },
            ):
                self.assertFalse(db.seed_staff_account(database))

            self.assertEqual(
                database.execute("SELECT COUNT(*) FROM users").fetchone()[0],
                1,
            )
            self.assertEqual(
                database.execute(
                    "SELECT password_hash FROM users WHERE username = ?",
                    ("initial-staff",),
                ).fetchone()["password_hash"],
                original_hash,
            )
            self.assertTrue(check_password_hash(original_hash, password))

    def test_client_username_cannot_be_converted_to_staff(self):
        with self.connect_database() as database:
            database.execute(
                """
                INSERT INTO users (username, password_hash, role)
                VALUES (?, ?, 'client')
                """,
                ("existing-client", "existing-test-hash"),
            )
            database.commit()

            with patch.dict(
                os.environ,
                {
                    "STAFF_USERNAME": "existing-client",
                    "STAFF_PASSWORD": "test-only-password",
                },
            ):
                with self.assertRaisesRegex(ValueError, "client account"):
                    db.seed_staff_account(database)

            user = database.execute(
                "SELECT password_hash, role FROM users WHERE username = ?",
                ("existing-client",),
            ).fetchone()
            self.assertEqual(
                (user["password_hash"], user["role"]),
                ("existing-test-hash", "client"),
            )
            self.assertEqual(
                database.execute("SELECT COUNT(*) FROM users").fetchone()[0],
                1,
            )

    def test_missing_or_invalid_staff_environment_credentials_are_rejected(self):
        invalid_environments = (
            {},
            {"STAFF_USERNAME": " ", "STAFF_PASSWORD": "test-only-password"},
            {"STAFF_USERNAME": "initial-staff"},
            {"STAFF_USERNAME": "initial-staff", "STAFF_PASSWORD": "1234567"},
            {"STAFF_USERNAME": "initial-staff", "STAFF_PASSWORD": "short"},
        )
        for environment in invalid_environments:
            with self.subTest(environment=environment):
                with self.connect_database() as database, patch.dict(
                    os.environ,
                    environment,
                    clear=True,
                ):
                    with self.assertRaises(ValueError):
                        db.seed_staff_account(database)
                    self.assertEqual(
                        database.execute("SELECT COUNT(*) FROM users").fetchone()[0],
                        0,
                    )

    def test_init_db_checks_credentials_before_loading_destructive_schema(self):
        with patch.dict(os.environ, {}, clear=True):
            with app.app_context(), patch.object(app, "open_resource") as open_resource:
                with self.assertRaisesRegex(ValueError, "STAFF_USERNAME"):
                    db.init_db()

            open_resource.assert_not_called()
            self.assertFalse(self.test_database.exists())

    def test_init_db_seeds_staff_after_creating_fresh_schema(self):
        password = "test-only-password"
        result = app.test_cli_runner().invoke(
            args=["init-db"],
            env={
                "STAFF_USERNAME": "initial-staff",
                "STAFF_PASSWORD": password,
            },
        )
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("Initialized the database.", result.output)

        with sqlite3.connect(self.test_database) as database:
            database.row_factory = sqlite3.Row
            user = database.execute(
                "SELECT username, password_hash, role FROM users"
            ).fetchone()
            self.assertEqual((user["username"], user["role"]), ("initial-staff", "staff"))
            self.assertTrue(check_password_hash(user["password_hash"], password))
            self.assertEqual(
                database.execute("SELECT COUNT(*) FROM services").fetchone()[0],
                6,
            )
            self.assertEqual(
                database.execute("SELECT COUNT(*) FROM appointments").fetchone()[0],
                4,
            )
            self.assertEqual(
                database.execute("PRAGMA foreign_key_check").fetchall(),
                [],
            )

    def test_invalid_init_credentials_leave_existing_database_unchanged(self):
        with self.connect_database() as database:
            before = {
                table: tuple(
                    tuple(row)
                    for row in database.execute(f"SELECT * FROM {table} ORDER BY id")
                )
                for table in ("users", "services", "appointments")
            }

        with patch.dict(
            os.environ,
            {"STAFF_USERNAME": "initial-staff", "STAFF_PASSWORD": "short"},
        ):
            with app.app_context():
                with self.assertRaisesRegex(ValueError, "at least 8 characters"):
                    db.init_db()

        with sqlite3.connect(self.test_database) as database:
            after = {
                table: tuple(
                    tuple(row)
                    for row in database.execute(f"SELECT * FROM {table} ORDER BY id")
                )
                for table in ("users", "services", "appointments")
            }
            self.assertEqual(after, before)

    def test_seed_staff_cli_uses_idempotent_seed_function(self):
        with self.connect_database():
            pass

        runner = app.test_cli_runner()
        first = runner.invoke(
            args=["seed-staff"],
            env={
                "STAFF_USERNAME": "initial-staff",
                "STAFF_PASSWORD": "test-only-password",
            },
        )
        second = runner.invoke(
            args=["seed-staff"],
            env={
                "STAFF_USERNAME": "initial-staff",
                "STAFF_PASSWORD": "different-test-password",
            },
        )

        self.assertEqual(first.exit_code, 0, first.output)
        self.assertIn("Created initial staff account.", first.output)
        self.assertNotIn("test-only-password", first.output)
        self.assertEqual(second.exit_code, 0, second.output)
        self.assertIn("no changes made", second.output)
        with sqlite3.connect(self.test_database) as database:
            self.assertEqual(database.execute("SELECT COUNT(*) FROM users").fetchone()[0], 1)

    def test_migration_preserves_user_and_appointment_rows_and_is_idempotent(self):
        with self.connect_database(copy_live=True) as database:
            database.execute(
                """
                INSERT INTO users (username, password_hash, role)
                VALUES ('existing-client', 'existing-test-hash', 'client')
                """
            )
            database.execute(
                "UPDATE appointments SET user_id = 1 WHERE id = 1"
            )
            database.commit()
            users_before = tuple(
                tuple(row)
                for row in database.execute("SELECT * FROM users ORDER BY id")
            )
            appointments_before = tuple(
                tuple(row)
                for row in database.execute("SELECT * FROM appointments ORDER BY id")
            )
            appointment_columns_before = tuple(
                tuple(row) for row in database.execute("PRAGMA table_info(appointments)")
            )
            appointment_foreign_keys_before = tuple(
                tuple(row)
                for row in database.execute("PRAGMA foreign_key_list(appointments)")
            )

            self.assertTrue(db.migrate_auth_schema(database))
            self.assertFalse(db.migrate_auth_schema(database))

            users_after = tuple(
                tuple(row)
                for row in database.execute("SELECT * FROM users ORDER BY id")
            )
            appointments_after = tuple(
                tuple(row)
                for row in database.execute("SELECT * FROM appointments ORDER BY id")
            )
            self.assertEqual(users_after, users_before)
            self.assertEqual(appointments_after, appointments_before)
            self.assertEqual(
                tuple(
                    tuple(row)
                    for row in database.execute("PRAGMA table_info(appointments)")
                ),
                appointment_columns_before,
            )
            self.assertEqual(
                tuple(
                    tuple(row)
                    for row in database.execute(
                        "PRAGMA foreign_key_list(appointments)"
                    )
                ),
                appointment_foreign_keys_before,
            )
            self.assertTrue(
                database.execute(
                    """
                    SELECT 1 FROM appointments
                    WHERE user_id IS NULL LIMIT 1
                    """
                ).fetchone()
            )
            self.assertEqual(database.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            self.assertEqual(database.execute("PRAGMA foreign_key_check").fetchall(), [])

            with self.assertRaises(sqlite3.IntegrityError):
                database.execute(
                    """
                    INSERT INTO users (username, password_hash, role)
                    VALUES ('rejected-admin', 'test-hash', 'admin')
                    """
                )

    def test_migration_refuses_existing_unsupported_role_without_changes(self):
        with self.connect_database(legacy_roles=True) as database:
            database.execute(
                """
                INSERT INTO users (username, password_hash, role)
                VALUES ('legacy-admin', 'existing-test-hash', 'admin')
                """
            )
            database.commit()
            users_before = tuple(
                tuple(row)
                for row in database.execute("SELECT * FROM users ORDER BY id")
            )
            appointments_before = tuple(
                tuple(row)
                for row in database.execute("SELECT * FROM appointments ORDER BY id")
            )

            with self.assertRaisesRegex(ValueError, "unsupported existing role"):
                db.migrate_auth_schema(database)

            self.assertEqual(
                tuple(
                    tuple(row)
                    for row in database.execute("SELECT * FROM users ORDER BY id")
                ),
                users_before,
            )
            self.assertEqual(
                tuple(
                    tuple(row)
                    for row in database.execute("SELECT * FROM appointments ORDER BY id")
                ),
                appointments_before,
            )
            self.assertEqual(database.execute("PRAGMA foreign_key_check").fetchall(), [])


if __name__ == "__main__":
    unittest.main()
