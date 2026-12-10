import hashlib
import os
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from werkzeug.security import check_password_hash

import db
import usability_test_environment as usability_environment
from app import app
from usability_test_environment import (
    CASEY_NOTE,
    _assert_distinct_database_path,
    _verify_database,
    prepare_usability_environment,
    reset_participant_database,
)


ROOT = Path(__file__).resolve().parents[1]
SOURCE_DATABASE = ROOT / "instance" / "salon.sqlite"
CLIENT_CREDENTIALS = ("usability-client@example.com", secrets.token_urlsafe(24))
STAFF_CREDENTIALS = ("usability-staff", secrets.token_urlsafe(24))
ENVIRONMENT = {
    "USABILITY_CLIENT_USERNAME": CLIENT_CREDENTIALS[0],
    "USABILITY_CLIENT_PASSWORD": CLIENT_CREDENTIALS[1],
    "USABILITY_STAFF_USERNAME": STAFF_CREDENTIALS[0],
    "USABILITY_STAFF_PASSWORD": STAFF_CREDENTIALS[1],
}


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as database_file:
        for chunk in iter(lambda: database_file.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def database_snapshot(path):
    with sqlite3.connect(path) as database:
        tables = [
            row[0]
            for row in database.execute(
                """
                SELECT name FROM sqlite_master
                WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
                ORDER BY name
                """
            )
        ]
        records = {
            table: database.execute(
                f'SELECT * FROM "{table}" ORDER BY rowid'
            ).fetchall()
            for table in tables
        }
        sequences = database.execute(
            "SELECT name, seq FROM sqlite_sequence ORDER BY name"
        ).fetchall()
    return records, sequences


class UsabilitySeedTests(unittest.TestCase):
    def setUp(self):
        self.original_database = app.config["DATABASE"]
        self.original_testing = app.config.get("TESTING", False)
        self.temp_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_directory.name)
        self.source = self.root / "source.sqlite"
        self.workspace = self.root / "prepared"
        self.copy_database(SOURCE_DATABASE, self.source)
        app.config.update(DATABASE=str(self.root / "unused.sqlite"), TESTING=True)

    def tearDown(self):
        app.config.update(
            DATABASE=self.original_database,
            TESTING=self.original_testing,
        )
        self.temp_directory.cleanup()

    @staticmethod
    def copy_database(source_path, destination_path):
        source_uri = f"{Path(source_path).resolve().as_uri()}?mode=ro"
        with sqlite3.connect(source_uri, uri=True) as source:
            with sqlite3.connect(destination_path) as destination:
                source.backup(destination)

    def prepare(self):
        with patch.dict(os.environ, ENVIRONMENT, clear=False):
            return prepare_usability_environment(self.source, self.workspace)

    def test_destination_cannot_resolve_to_source_or_original_database(self):
        with self.assertRaisesRegex(ValueError, "protected path"):
            _assert_distinct_database_path(self.source, self.source)
        with self.assertRaisesRegex(ValueError, "protected path"):
            _assert_distinct_database_path(
                SOURCE_DATABASE,
                SOURCE_DATABASE,
            )
        hard_link = self.root / "source-hard-link.sqlite"
        os.link(self.source, hard_link)
        with self.assertRaisesRegex(ValueError, "aliases a protected file"):
            _assert_distinct_database_path(hard_link, self.source)
        symbolic_link = self.root / "source-symbolic-link.sqlite"
        symbolic_link.symlink_to(self.source)
        with self.assertRaisesRegex(ValueError, "symbolic links"):
            _assert_distinct_database_path(symbolic_link, self.source)

    def test_workspace_inside_repository_is_refused(self):
        with patch.dict(os.environ, ENVIRONMENT, clear=False):
            with self.assertRaisesRegex(ValueError, "outside the repository"):
                prepare_usability_environment(self.source, ROOT / "temporary-db-copy")

    def test_source_file_is_required(self):
        with patch.dict(os.environ, ENVIRONMENT, clear=False):
            with self.assertRaises(FileNotFoundError):
                prepare_usability_environment(
                    self.root / "missing.sqlite",
                    self.workspace,
                )

    def test_prepare_uses_sqlite_backup_and_never_changes_source_hash(self):
        original_hash = sha256(self.source)
        result = self.prepare()
        self.assertEqual(sha256(self.source), original_hash)
        self.assertEqual(result["source_sha256"], original_hash)

        with sqlite3.connect(self.source) as source, sqlite3.connect(
            result["baseline"]
        ) as baseline:
            source_services = source.execute(
                "SELECT id, name, duration_minutes, price_cents "
                "FROM services ORDER BY id"
            ).fetchall()
            baseline_services = baseline.execute(
                "SELECT id, name, duration_minutes, price_cents "
                "FROM services ORDER BY id"
            ).fetchall()
            self.assertEqual(source_services, baseline_services)
            self.assertEqual(
                baseline.execute("SELECT COUNT(*) FROM appointments").fetchone()[0],
                source.execute("SELECT COUNT(*) FROM appointments").fetchone()[0] + 1,
            )

    def test_prepared_baseline_and_first_working_copy_are_distinct(self):
        result = self.prepare()
        self.assertNotEqual(
            Path(result["baseline"]).resolve(),
            Path(result["working"]).resolve(),
        )
        self.assertNotEqual(
            os.stat(result["baseline"]).st_ino,
            os.stat(result["working"]).st_ino,
        )
        self.assertEqual(
            result["baseline_sha256_before_copy"],
            result["baseline_sha256_after_copy"],
        )
        self.assertEqual(Path(result["baseline"]).stat().st_mode & 0o777, 0o600)
        self.assertEqual(Path(result["working"]).stat().st_mode & 0o777, 0o600)

    def test_preparation_refuses_to_overwrite_an_existing_baseline(self):
        result = self.prepare()
        baseline_hash = sha256(result["baseline"])
        with patch.dict(os.environ, ENVIRONMENT, clear=False):
            with self.assertRaisesRegex(ValueError, "Refusing to overwrite"):
                prepare_usability_environment(self.source, self.workspace)
        self.assertEqual(sha256(result["baseline"]), baseline_hash)

    def test_reset_refuses_a_baseline_that_differs_from_its_manifest(self):
        result = self.prepare()
        baseline = Path(result["baseline"])
        with sqlite3.connect(baseline) as database:
            database.execute(
                "UPDATE services SET price_cents = price_cents + 1 "
                "WHERE name = 'Haircut'"
            )
            database.commit()
        with patch.dict(
            os.environ,
            {
                "USABILITY_CLIENT_USERNAME": CLIENT_CREDENTIALS[0],
                "USABILITY_STAFF_USERNAME": STAFF_CREDENTIALS[0],
            },
            clear=False,
        ):
            with self.assertRaisesRegex(ValueError, "SHA-256 manifest"):
                reset_participant_database(self.workspace, "tester-2")

    def _assert_participant_sidecar_refused(self, suffix, participant_exists):
        baseline_hash_source = sha256(SOURCE_DATABASE)
        self.workspace = self.root / f"participant-{suffix[1:]}-{participant_exists}"
        result = self.prepare()
        baseline_path = Path(result["baseline"])
        baseline_hash = sha256(baseline_path)
        working_path = self.workspace / "tester-2.sqlite"
        original_working_bytes = b"existing participant database"
        if participant_exists:
            working_path.write_bytes(original_working_bytes)
        sidecar_path = Path(f"{working_path}{suffix}")
        sidecar_contents = b"unexpected SQLite sidecar"
        sidecar_path.write_bytes(sidecar_contents)

        with patch.dict(
            os.environ,
            {
                "USABILITY_CLIENT_USERNAME": CLIENT_CREDENTIALS[0],
                "USABILITY_STAFF_USERNAME": STAFF_CREDENTIALS[0],
            },
            clear=False,
        ):
            with self.assertRaisesRegex(ValueError, "SQLite sidecar"):
                reset_participant_database(self.workspace, "tester-2")

        self.assertEqual(sidecar_path.read_bytes(), sidecar_contents)
        if participant_exists:
            self.assertEqual(working_path.read_bytes(), original_working_bytes)
        else:
            self.assertFalse(working_path.exists())
        self.assertEqual(sha256(baseline_path), baseline_hash)
        self.assertEqual(sha256(SOURCE_DATABASE), baseline_hash_source)

    def test_existing_participant_wal_sidecar_is_rejected(self):
        self._assert_participant_sidecar_refused("-wal", participant_exists=True)

    def test_existing_participant_shm_sidecar_is_rejected(self):
        self._assert_participant_sidecar_refused("-shm", participant_exists=True)

    def test_existing_participant_journal_sidecar_is_rejected(self):
        self._assert_participant_sidecar_refused(
            "-journal",
            participant_exists=True,
        )

    def test_orphaned_participant_wal_sidecar_is_rejected(self):
        self._assert_participant_sidecar_refused("-wal", participant_exists=False)

    def test_orphaned_participant_shm_sidecar_is_rejected(self):
        self._assert_participant_sidecar_refused("-shm", participant_exists=False)

    def test_orphaned_participant_journal_sidecar_is_rejected(self):
        self._assert_participant_sidecar_refused(
            "-journal",
            participant_exists=False,
        )

    def _assert_baseline_sidecar_rejected(self, suffix):
        baseline_hash_source = sha256(SOURCE_DATABASE)
        self.workspace = self.root / f"baseline-{suffix[1:]}"
        result = self.prepare()
        baseline_path = Path(result["baseline"])
        baseline_hash = sha256(baseline_path)
        sidecar_path = Path(f"{baseline_path}{suffix}")
        sidecar_contents = b"unexpected baseline sidecar"
        sidecar_path.write_bytes(sidecar_contents)
        environment = {
            "USABILITY_CLIENT_USERNAME": CLIENT_CREDENTIALS[0],
            "USABILITY_STAFF_USERNAME": STAFF_CREDENTIALS[0],
        }

        with patch.dict(os.environ, environment, clear=False):
            with self.assertRaisesRegex(ValueError, "SQLite sidecar"):
                reset_participant_database(self.workspace, "tester-2")

            verification = app.test_cli_runner().invoke(
                args=[
                    "verify-usability-database",
                    "--database",
                    str(baseline_path),
                ]
            )

        self.assertNotEqual(verification.exit_code, 0)
        self.assertIn("SQLite sidecar", verification.output)
        self.assertEqual(sidecar_path.read_bytes(), sidecar_contents)
        self.assertEqual(sha256(baseline_path), baseline_hash)
        self.assertFalse((self.workspace / "tester-2.sqlite").exists())
        self.assertEqual(sha256(SOURCE_DATABASE), baseline_hash_source)

    def test_baseline_wal_sidecar_is_rejected(self):
        self._assert_baseline_sidecar_rejected("-wal")

    def test_baseline_shm_sidecar_is_rejected(self):
        self._assert_baseline_sidecar_rejected("-shm")

    def test_baseline_journal_sidecar_is_rejected(self):
        self._assert_baseline_sidecar_rejected("-journal")

    def test_baseline_hash_verification_succeeds_without_sidecars(self):
        result = self.prepare()
        baseline_path = Path(result["baseline"])
        baseline_hash = sha256(baseline_path)
        self.assertFalse(any(Path(f"{baseline_path}{suffix}").exists()
                             for suffix in ("-wal", "-shm", "-journal")))

        with patch.dict(
            os.environ,
            {
                "USABILITY_CLIENT_USERNAME": CLIENT_CREDENTIALS[0],
                "USABILITY_STAFF_USERNAME": STAFF_CREDENTIALS[0],
            },
            clear=False,
        ):
            verification = app.test_cli_runner().invoke(
                args=[
                    "verify-usability-database",
                    "--database",
                    str(baseline_path),
                ]
            )

        self.assertEqual(verification.exit_code, 0, verification.output)
        self.assertEqual(sha256(baseline_path), baseline_hash)

    def test_preparation_preserves_unexpected_baseline_sidecar(self):
        source_hash = sha256(SOURCE_DATABASE)
        original_backup = usability_environment._backup_database

        def backup_with_baseline_sidecar(source, destination_path):
            result = original_backup(source, destination_path)
            if Path(destination_path).name == "baseline.sqlite":
                Path(f"{destination_path}-wal").write_bytes(b"unexpected")
            return result

        with patch.dict(os.environ, ENVIRONMENT, clear=False):
            with patch(
                "usability_test_environment._backup_database",
                side_effect=backup_with_baseline_sidecar,
            ):
                with self.assertRaisesRegex(ValueError, "SQLite sidecar"):
                    prepare_usability_environment(self.source, self.workspace)

        baseline_path = self.workspace / "baseline.sqlite"
        sidecar_path = Path(f"{baseline_path}-wal")
        self.assertTrue(baseline_path.exists())
        self.assertEqual(sidecar_path.read_bytes(), b"unexpected")
        self.assertFalse((self.workspace / "baseline.sha256").exists())
        self.assertFalse((self.workspace / "tester-1.sqlite").exists())
        self.assertEqual(sha256(SOURCE_DATABASE), source_hash)

    def test_preparation_creates_correct_hashed_test_accounts(self):
        result = self.prepare()
        with sqlite3.connect(result["baseline"]) as database:
            accounts = database.execute(
                "SELECT username, password_hash, role FROM users "
                "WHERE username IN (?, ?)",
                (CLIENT_CREDENTIALS[0], STAFF_CREDENTIALS[0]),
            ).fetchall()
        self.assertEqual({row[0] for row in accounts}, {
            CLIENT_CREDENTIALS[0],
            STAFF_CREDENTIALS[0],
        })
        by_username = {row[0]: row for row in accounts}
        self.assertEqual(by_username[CLIENT_CREDENTIALS[0]][2], "client")
        self.assertEqual(by_username[STAFF_CREDENTIALS[0]][2], "staff")
        self.assertTrue(
            check_password_hash(
                by_username[CLIENT_CREDENTIALS[0]][1],
                CLIENT_CREDENTIALS[1],
            )
        )
        self.assertTrue(
            check_password_hash(
                by_username[STAFF_CREDENTIALS[0]][1],
                STAFF_CREDENTIALS[1],
            )
        )
        for _, password_hash, _ in accounts:
            self.assertNotIn(CLIENT_CREDENTIALS[1], password_hash)
            self.assertNotIn(STAFF_CREDENTIALS[1], password_hash)

    def test_role_collision_aborts_without_changing_unrelated_accounts(self):
        with sqlite3.connect(self.source) as database:
            database.execute(
                """
                INSERT INTO users (username, password_hash, role)
                VALUES (?, 'existing-hash', 'staff')
                """,
                (CLIENT_CREDENTIALS[0],),
            )
            database.commit()
        with patch.dict(os.environ, ENVIRONMENT, clear=False):
            with self.assertRaisesRegex(ValueError, "not 'client'"):
                prepare_usability_environment(self.source, self.workspace)

        with sqlite3.connect(self.source) as database:
            collision = database.execute(
                "SELECT role, password_hash FROM users WHERE username = ?",
                (CLIENT_CREDENTIALS[0],),
            ).fetchone()
        self.assertEqual(collision, ("staff", "existing-hash"))
        self.assertFalse((self.workspace / "baseline.sqlite").exists())

    def test_repeated_account_seeding_does_not_duplicate_or_change_roles(self):
        result = self.prepare()
        with sqlite3.connect(result["working"]) as database:
            database.row_factory = sqlite3.Row
            before = database.execute(
                "SELECT id, password_hash, role FROM users WHERE username = ?",
                (CLIENT_CREDENTIALS[0],),
            ).fetchone()
            from usability_test_environment import seed_usability_test_data

            seed_usability_test_data(database, CLIENT_CREDENTIALS, STAFF_CREDENTIALS)
            after = database.execute(
                "SELECT id, password_hash, role FROM users WHERE username = ?",
                (CLIENT_CREDENTIALS[0],),
            ).fetchone()
            self.assertEqual(before, after)
            self.assertEqual(
                database.execute(
                    "SELECT COUNT(*) FROM users WHERE username IN (?, ?)",
                    (CLIENT_CREDENTIALS[0], STAFF_CREDENTIALS[0]),
                ).fetchone()[0],
                2,
            )

    def test_existing_test_account_password_update_preserves_other_users(self):
        result = self.prepare()
        with sqlite3.connect(result["working"]) as database:
            database.row_factory = sqlite3.Row
            unrelated_before = database.execute(
                "SELECT id, username, password_hash, role FROM users "
                "WHERE username NOT IN (?, ?) ORDER BY id",
                (CLIENT_CREDENTIALS[0], STAFF_CREDENTIALS[0]),
            ).fetchall()
            client_id_before = database.execute(
                "SELECT id FROM users WHERE username = ?",
                (CLIENT_CREDENTIALS[0],),
            ).fetchone()[0]
            from usability_test_environment import seed_usability_test_data

            replacement_password = secrets.token_urlsafe(24)
            seed_usability_test_data(
                database,
                (CLIENT_CREDENTIALS[0], replacement_password),
                STAFF_CREDENTIALS,
            )
            updated_hash = database.execute(
                "SELECT id, password_hash FROM users WHERE username = ?",
                (CLIENT_CREDENTIALS[0],),
            ).fetchone()
            unrelated_after = database.execute(
                "SELECT id, username, password_hash, role FROM users "
                "WHERE username NOT IN (?, ?) ORDER BY id",
                (CLIENT_CREDENTIALS[0], STAFF_CREDENTIALS[0]),
            ).fetchall()
        self.assertEqual(updated_hash[0], client_id_before)
        self.assertTrue(check_password_hash(updated_hash[1], replacement_password))
        self.assertFalse(check_password_hash(updated_hash[1], CLIENT_CREDENTIALS[1]))
        self.assertEqual(unrelated_before, unrelated_after)

    def test_missing_or_short_test_credentials_are_refused(self):
        invalid_environment = {
            "USABILITY_CLIENT_USERNAME": CLIENT_CREDENTIALS[0],
            "USABILITY_CLIENT_PASSWORD": "short",
            "USABILITY_STAFF_USERNAME": STAFF_CREDENTIALS[0],
            "USABILITY_STAFF_PASSWORD": STAFF_CREDENTIALS[1],
        }
        source_hash = sha256(self.source)
        with patch.dict(os.environ, invalid_environment, clear=False):
            with self.assertRaisesRegex(ValueError, "at least 8 characters"):
                prepare_usability_environment(self.source, self.workspace)
        self.assertEqual(sha256(self.source), source_hash)
        self.assertFalse((self.workspace / "baseline.sqlite").exists())

    def test_migration_is_applied_only_to_the_working_copy(self):
        source_text = (ROOT / "schema.sql").read_text(encoding="utf-8").replace(
            "role IN ('client', 'staff')",
            "role IN ('admin', 'staff', 'client')",
        )
        with sqlite3.connect(self.source) as source:
            source.execute("PRAGMA foreign_keys = OFF")
            source.execute("DROP TABLE appointments")
            source.execute("DROP TABLE users")
            source.executescript(source_text)
            source.executemany(
                """
                INSERT INTO users (id, username, password_hash, role)
                VALUES (?, ?, ?, ?)
                """,
                (
                    (7, "legacy-test-client", "hashed-client", "client"),
                    (19, "legacy-test-staff", "hashed-staff", "staff"),
                ),
            )
            source.execute(
                "UPDATE appointments SET user_id = 7 WHERE id = 1"
            )
            source.commit()
            source_users = source.execute(
                "SELECT id, username, password_hash, role FROM users ORDER BY id"
            ).fetchall()
            source_appointments = source.execute(
                """
                SELECT id, user_id, service_id, client_name, date, time, status, notes
                FROM appointments ORDER BY id
                """
            ).fetchall()
            source_user_sequence = source.execute(
                "SELECT seq FROM sqlite_sequence WHERE name='users'"
            ).fetchone()[0]

        with patch.dict(os.environ, ENVIRONMENT, clear=False):
            result = prepare_usability_environment(self.source, self.workspace)
        with sqlite3.connect(self.source) as source, sqlite3.connect(
            result["baseline"]
        ) as baseline:
            source_sql = source.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name='users'"
            ).fetchone()[0]
            baseline_sql = baseline.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name='users'"
            ).fetchone()[0]
        self.assertIn("'admin'", source_sql)
        self.assertNotIn("'admin'", baseline_sql)
        with sqlite3.connect(result["baseline"]) as baseline:
            preserved_users = baseline.execute(
                """
                SELECT id, username, password_hash, role FROM users
                WHERE id IN (7, 19) ORDER BY id
                """
            ).fetchall()
            preserved_appointments = baseline.execute(
                """
                SELECT id, user_id, service_id, client_name, date, time, status, notes
                FROM appointments WHERE id <= 4 ORDER BY id
                """
            ).fetchall()
            sequence = baseline.execute(
                "SELECT seq FROM sqlite_sequence WHERE name='users'"
            ).fetchone()[0]
            self.assertEqual(
                baseline.execute("PRAGMA foreign_key_check").fetchall(),
                [],
            )
        self.assertEqual(preserved_users, source_users)
        self.assertEqual(preserved_appointments, source_appointments)
        self.assertGreaterEqual(sequence, source_user_sequence)

    def test_casey_sample_is_normalized_and_only_seed_duplicates_are_removed(self):
        result = self.prepare()
        with sqlite3.connect(result["working"]) as database:
            client_id = database.execute(
                "SELECT id FROM users WHERE username = ?",
                (CLIENT_CREDENTIALS[0],),
            ).fetchone()[0]
            database.execute(
                """
                UPDATE appointments
                SET user_id = ?, client_name = 'Corrupt name',
                    status = 'Confirmed', date = '2026-12-12',
                    time = '12:00'
                WHERE notes = ?
                """,
                (client_id, CASEY_NOTE),
            )
            database.execute(
                """
                INSERT INTO appointments (
                    user_id, service_id, client_name, date, time, status, notes
                )
                SELECT ?, id, 'Casey Sample', '2026-12-10', '10:00',
                       'Canceled', ?
                FROM services WHERE name = 'Haircut'
                """,
                (client_id, CASEY_NOTE),
            )
            unrelated_before = database.execute(
                "SELECT id, client_name, date, time, status, notes "
                "FROM appointments WHERE notes != ? ORDER BY id",
                (CASEY_NOTE,),
            ).fetchall()
            database.commit()

        with sqlite3.connect(result["working"]) as database:
            database.row_factory = sqlite3.Row
            from usability_test_environment import seed_usability_test_data

            seed_usability_test_data(database, CLIENT_CREDENTIALS, STAFF_CREDENTIALS)
            casey_rows = database.execute(
                """
                SELECT a.user_id, a.client_name, a.date, a.time, a.status,
                       a.client_email, a.client_phone, a.notes, s.name, s.active
                FROM appointments a JOIN services s ON s.id = a.service_id
                WHERE a.notes = ?
                """,
                (CASEY_NOTE,),
            ).fetchall()
            unrelated_after = database.execute(
                "SELECT id, client_name, date, time, status, notes "
                "FROM appointments WHERE notes != ? ORDER BY id",
                (CASEY_NOTE,),
            ).fetchall()
            unrelated_after = [tuple(row) for row in unrelated_after]
            seed_usability_test_data(database, CLIENT_CREDENTIALS, STAFF_CREDENTIALS)
            self.assertEqual(
                database.execute(
                    "SELECT COUNT(*) FROM appointments WHERE notes = ?",
                    (CASEY_NOTE,),
                ).fetchone()[0],
                1,
            )
        self.assertEqual(len(casey_rows), 1)
        self.assertEqual(
            tuple(casey_rows[0]),
            (
                None,
                "Casey Sample",
                "2026-12-11",
                "11:00",
                "Pending",
                "casey.sample@example.com",
                "202-555-0143",
                CASEY_NOTE,
                "Haircut",
                1,
            ),
        )
        self.assertEqual(unrelated_before, unrelated_after)

    def test_reset_restores_each_participant_without_changing_baseline(self):
        result = self.prepare()
        baseline_path = Path(result["baseline"])
        baseline_hash = sha256(baseline_path)
        with patch.dict(
            os.environ,
            {
                "USABILITY_CLIENT_USERNAME": CLIENT_CREDENTIALS[0],
                "USABILITY_STAFF_USERNAME": STAFF_CREDENTIALS[0],
            },
            clear=False,
        ):
            first_working = Path(result["working"])
            with sqlite3.connect(first_working) as database:
                database.execute(
                    "UPDATE appointments SET status = 'Confirmed' WHERE notes = ?",
                    (CASEY_NOTE,),
                )
                database.execute(
                    "UPDATE services SET active = 0 WHERE name = 'Haircut'"
                )
                database.commit()

            for participant in ("tester-2", "tester-3", "tester-1"):
                reset = reset_participant_database(self.workspace, participant)
                working = Path(reset["working"])
                self.assertEqual(reset["baseline_sha256_before_reset"], baseline_hash)
                self.assertEqual(reset["baseline_sha256_after_reset"], baseline_hash)
                self.assertEqual(sha256(baseline_path), baseline_hash)
                _verify_database(
                    working,
                    CLIENT_CREDENTIALS[0],
                    STAFF_CREDENTIALS[0],
                )
                self.assertEqual(
                    database_snapshot(working),
                    database_snapshot(baseline_path),
                )
                with sqlite3.connect(working) as database:
                    self.assertEqual(
                        database.execute(
                            "SELECT active FROM services WHERE name = 'Haircut'"
                        ).fetchone()[0],
                        1,
                    )
                    baseline_services = sqlite3.connect(baseline_path)
                    try:
                        self.assertEqual(
                            database.execute(
                                "SELECT id, name, description, duration_minutes, "
                                "price_cents, active FROM services ORDER BY id"
                            ).fetchall(),
                            baseline_services.execute(
                                "SELECT id, name, description, duration_minutes, "
                                "price_cents, active FROM services ORDER BY id"
                            ).fetchall(),
                        )
                    finally:
                        baseline_services.close()

    def test_reset_refuses_while_flask_database_lock_is_held(self):
        result = self.prepare()
        working = Path(result["working"])
        database_path = str(working.resolve())
        original_testing = app.config["TESTING"]
        original_database = app.config["DATABASE"]
        try:
            app.config.update(DATABASE=database_path, TESTING=False)
            with app.app_context():
                db.get_db()
            descriptor = db._DATABASE_USAGE_LOCKS[database_path]
            with patch.dict(
                os.environ,
                {
                    "USABILITY_CLIENT_USERNAME": CLIENT_CREDENTIALS[0],
                    "USABILITY_STAFF_USERNAME": STAFF_CREDENTIALS[0],
                },
                clear=False,
            ):
                with self.assertRaisesRegex(ValueError, "server is still using"):
                    reset_participant_database(self.workspace, "tester-1")
        finally:
            app.config.update(DATABASE=original_database, TESTING=original_testing)
            descriptor = db._DATABASE_USAGE_LOCKS.pop(database_path, None)
            if descriptor is not None:
                os.close(descriptor)

    def test_preparation_refuses_a_source_database_in_use_by_flask(self):
        source_hash = sha256(self.source)
        database_path = str(self.source.resolve())
        original_testing = app.config["TESTING"]
        original_database = app.config["DATABASE"]
        try:
            app.config.update(DATABASE=database_path, TESTING=False)
            with app.app_context():
                db.get_db()
            with patch.dict(os.environ, ENVIRONMENT, clear=False):
                with self.assertRaisesRegex(ValueError, "source database is in use"):
                    prepare_usability_environment(self.source, self.workspace)
        finally:
            app.config.update(DATABASE=original_database, TESTING=original_testing)
            descriptor = db._DATABASE_USAGE_LOCKS.pop(database_path, None)
            if descriptor is not None:
                os.close(descriptor)
        self.assertEqual(sha256(self.source), source_hash)

    def test_source_baseline_and_working_database_integrity(self):
        result = self.prepare()
        for database_path in (result["baseline"], result["working"]):
            with sqlite3.connect(database_path) as database:
                self.assertEqual(
                    database.execute("PRAGMA integrity_check").fetchone()[0],
                    "ok",
                )
                self.assertEqual(
                    database.execute("PRAGMA foreign_key_check").fetchall(),
                    [],
                )

    def test_preparation_does_not_print_credentials(self):
        runner = app.test_cli_runner()
        with patch.dict(os.environ, ENVIRONMENT, clear=False):
            result = runner.invoke(
                args=[
                    "prepare-usability-test",
                    "--source",
                    str(self.source),
                    "--workspace",
                    str(self.workspace),
                ]
            )
        self.assertEqual(result.exit_code, 0, result.output)
        for secret in (CLIENT_CREDENTIALS[1], STAFF_CREDENTIALS[1]):
            self.assertNotIn(secret, result.output)
        self.assertIn(
            str((self.workspace / "baseline.sqlite").resolve()),
            result.output,
        )
        with patch.dict(os.environ, ENVIRONMENT, clear=False):
            verification = runner.invoke(
                args=[
                    "verify-usability-database",
                    "--database",
                    str(self.workspace / "baseline.sqlite"),
                ]
            )
            reset = runner.invoke(
                args=[
                    "reset-usability-participant",
                    "--workspace",
                    str(self.workspace),
                    "--participant",
                    "tester-2",
                ]
            )
            participant_verification = runner.invoke(
                args=[
                    "verify-usability-database",
                    "--database",
                    str(self.workspace / "tester-2.sqlite"),
                ]
            )
        self.assertEqual(verification.exit_code, 0, verification.output)
        self.assertEqual(reset.exit_code, 0, reset.output)
        self.assertEqual(
            participant_verification.exit_code,
            0,
            participant_verification.output,
        )
        outputs = (
            verification.output,
            reset.output,
            participant_verification.output,
        )
        for output in outputs:
            self.assertNotIn(CLIENT_CREDENTIALS[1], output)
            self.assertNotIn(STAFF_CREDENTIALS[1], output)

    def test_application_uses_resolved_environment_database_path(self):
        configured_path = self.root / "custom" / "participant.sqlite"
        environment = os.environ.copy()
        environment["BELLA_VISTA_DATABASE"] = str(configured_path)
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "from app import app; print(app.config['DATABASE'])",
            ],
            cwd=ROOT,
            env=environment,
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.stdout.strip(), str(configured_path.resolve()))


if __name__ == "__main__":
    unittest.main()
