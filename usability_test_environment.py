import contextlib
import fcntl
import hashlib
import os
import sqlite3
import tempfile
from pathlib import Path

import click
from flask.cli import with_appcontext
from werkzeug.security import check_password_hash, generate_password_hash

from database_lock import database_lock_file


PROJECT_ROOT = Path(__file__).resolve().parent
PROTECTED_DATABASE = PROJECT_ROOT / "instance" / "salon.sqlite"
CASEY_NOTE = "Usability test seed appointment."
PARTICIPANTS = ("tester-1", "tester-2", "tester-3")
SQLITE_SIDECAR_SUFFIXES = ("-wal", "-shm", "-journal")


def _resolved_path(path, *, strict=False):
    return Path(path).expanduser().resolve(strict=strict)


def _is_relative_to(path, parent):
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def _assert_safe_workspace(workspace):
    workspace = _resolved_path(workspace)
    project_root = PROJECT_ROOT.resolve()
    protected = _resolved_path(PROTECTED_DATABASE)

    if _is_relative_to(workspace, project_root):
        raise ValueError("Usability databases must be stored outside the repository.")
    if workspace == protected.parent or _is_relative_to(protected, workspace):
        raise ValueError("The workspace could contain the protected source database.")
    if workspace.exists() and not workspace.is_dir():
        raise ValueError("The usability workspace path must be a directory.")
    return workspace


def _assert_distinct_database_path(path, *protected_paths, must_not_exist=False):
    requested_path = Path(path).expanduser()
    if requested_path.is_symlink():
        raise ValueError(
            f"Database destinations cannot be symbolic links: {requested_path}"
        )
    resolved = requested_path.resolve()
    for protected_path in protected_paths:
        protected = _resolved_path(protected_path)
        if resolved == protected:
            raise ValueError(
                f"Database destination resolves to protected path: {resolved}"
            )
        if (
            resolved.exists()
            and protected.exists()
            and os.path.samefile(resolved, protected)
        ):
            raise ValueError(
                f"Database destination aliases a protected file: {resolved}"
            )
    if must_not_exist and resolved.exists():
        raise ValueError(f"Refusing to overwrite existing database: {resolved}")
    if must_not_exist and any(
        Path(str(resolved) + suffix).exists()
        for suffix in ("-wal", "-shm", "-journal")
    ):
        raise ValueError(
            f"Refusing to use a destination with SQLite sidecars: {resolved}"
        )
    return resolved


def _open_readonly(database_path):
    database_path = _resolved_path(database_path, strict=True)
    if not database_path.is_file():
        raise ValueError(f"SQLite source must be a regular file: {database_path}")
    uri = f"{database_path.as_uri()}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only = ON")
    return connection


def _backup_database(source, destination_path):
    destination_path = _resolved_path(destination_path)
    if destination_path.exists():
        raise ValueError(f"Refusing to overwrite existing database: {destination_path}")

    destination_path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(
        destination_path,
        os.O_CREAT | os.O_EXCL | os.O_RDWR,
        0o600,
    )
    os.close(descriptor)
    try:
        with sqlite3.connect(str(destination_path)) as destination:
            source.backup(destination)
        os.chmod(destination_path, 0o600)
    except Exception:
        _remove_database_files(destination_path)
        raise
    return destination_path


def _file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as database_file:
        for chunk in iter(lambda: database_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sqlite_sidecars(database_path):
    database_path = Path(database_path)
    return tuple(
        Path(f"{database_path}{suffix}")
        for suffix in SQLITE_SIDECAR_SUFFIXES
        if os.path.lexists(f"{database_path}{suffix}")
    )


def _assert_no_sqlite_sidecars(database_path):
    sidecars = _sqlite_sidecars(database_path)
    if sidecars:
        paths = ", ".join(str(sidecar) for sidecar in sidecars)
        raise ValueError(
            f"Unexpected SQLite sidecar(s) for {database_path}: {paths}. "
            "Stop any process using this database and inspect these files "
            "before retrying."
        )


def _baseline_manifest_path(baseline_path):
    return baseline_path.with_name("baseline.sha256")


def _write_baseline_manifest(baseline_path, digest):
    manifest_path = _baseline_manifest_path(baseline_path)
    with open(manifest_path, "x", encoding="ascii") as manifest:
        manifest.write(f"{digest}\n")
    return manifest_path


def _expected_baseline_sha256(baseline_path):
    manifest_path = _baseline_manifest_path(baseline_path)
    try:
        expected = manifest_path.read_text(encoding="ascii").strip()
    except FileNotFoundError as error:
        raise ValueError(
            f"Baseline integrity manifest is missing: {manifest_path}"
        ) from error
    if len(expected) != 64 or any(
        character not in "0123456789abcdef" for character in expected
    ):
        raise ValueError(f"Baseline integrity manifest is invalid: {manifest_path}")
    return expected


def _remove_database_files(path):
    sidecars = (Path(str(path) + suffix) for suffix in ("-wal", "-shm", "-journal"))
    for candidate in (path, *sidecars):
        candidate.unlink(missing_ok=True)


def _validate_credentials(username, password, label):
    if not isinstance(username, str) or not username.strip():
        raise ValueError(f"{label}_USERNAME must be set to a non-empty username.")
    if not isinstance(password, str) or len(password) < 8:
        raise ValueError(f"{label}_PASSWORD must be set and at least 8 characters.")
    return username.strip(), password


def _upsert_account(database, username, password, role, label):
    row = database.execute(
        "SELECT id, password_hash, role FROM users WHERE username = ?",
        (username,),
    ).fetchone()
    if row is not None and row["role"] != role:
        raise ValueError(
            f"{label} test username already belongs to role '{row['role']}', "
            f"not '{role}'."
        )

    if row is None:
        database.execute(
            """
            INSERT INTO users (username, password_hash, role)
            VALUES (?, ?, ?)
            """,
            (username, generate_password_hash(password), role),
        )
    elif not check_password_hash(row["password_hash"], password):
        database.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (generate_password_hash(password), row["id"]),
        )


def _normalize_casey_appointment(database):
    haircut = database.execute(
        "SELECT id FROM services WHERE name = 'Haircut' AND active = 1"
    ).fetchone()
    if haircut is None:
        raise ValueError("An active Haircut service is required for test preparation.")

    seeded_rows = database.execute(
        """
        SELECT id
        FROM appointments
        WHERE notes = ?
        ORDER BY id
        """,
        (CASEY_NOTE,),
    ).fetchall()
    if not seeded_rows:
        database.execute(
            """
            INSERT INTO appointments (
                user_id, service_id, client_name, client_email, client_phone,
                date, time, status, notes
            )
            VALUES (NULL, ?, 'Casey Sample', 'casey.sample@example.com',
                    '202-555-0143', '2026-12-11', '11:00', 'Pending', ?)
            """,
            (haircut["id"], CASEY_NOTE),
        )
        return

    retained_id = seeded_rows[0]["id"]
    database.execute(
        """
        UPDATE appointments
        SET user_id = NULL,
            service_id = ?,
            client_name = 'Casey Sample',
            client_email = 'casey.sample@example.com',
            client_phone = '202-555-0143',
            date = '2026-12-11',
            time = '11:00',
            status = 'Pending',
            notes = ?
        WHERE id = ?
        """,
        (haircut["id"], CASEY_NOTE, retained_id),
    )
    duplicate_ids = [row["id"] for row in seeded_rows[1:]]
    if duplicate_ids:
        placeholders = ",".join("?" for _ in duplicate_ids)
        database.execute(
            f"DELETE FROM appointments WHERE id IN ({placeholders})",
            duplicate_ids,
        )


def seed_usability_test_data(database, client_credentials, staff_credentials):
    if database is None:
        raise ValueError("An explicit disposable SQLite connection is required.")

    client_username, client_password = _validate_credentials(
        *client_credentials,
        "USABILITY_CLIENT",
    )
    staff_username, staff_password = _validate_credentials(
        *staff_credentials,
        "USABILITY_STAFF",
    )
    if client_username == staff_username:
        raise ValueError("Client and staff test usernames must be different.")

    database.execute("BEGIN IMMEDIATE")
    try:
        _upsert_account(
            database,
            client_username,
            client_password,
            "client",
            "Client",
        )
        _upsert_account(
            database,
            staff_username,
            staff_password,
            "staff",
            "Staff",
        )
        _normalize_casey_appointment(database)
        database.commit()
    except Exception:
        database.rollback()
        raise


def _verify_database(database_path, client_username=None, staff_username=None):
    database_path = _resolved_path(database_path, strict=True)
    connection = _open_readonly(database_path)
    try:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise ValueError(
                f"SQLite integrity check failed for {database_path}: {integrity}"
            )
        foreign_key_errors = connection.execute("PRAGMA foreign_key_check").fetchall()
        if foreign_key_errors:
            raise ValueError(f"SQLite foreign-key check failed for {database_path}.")

        if client_username:
            client = connection.execute(
                "SELECT role FROM users WHERE username = ?",
                (client_username,),
            ).fetchone()
            if client is None or client["role"] != "client":
                raise ValueError(
                    "Client test account is missing or has the wrong role."
                )
        if staff_username:
            staff = connection.execute(
                "SELECT role FROM users WHERE username = ?",
                (staff_username,),
            ).fetchone()
            if staff is None or staff["role"] != "staff":
                raise ValueError("Staff test account is missing or has the wrong role.")

        casey = connection.execute(
            """
            SELECT a.id, a.user_id, a.client_name, a.date, a.time, a.status,
                   a.notes, s.name AS service_name, s.active
            FROM appointments AS a
            JOIN services AS s ON s.id = a.service_id
            WHERE a.notes = ?
            """,
            (CASEY_NOTE,),
        ).fetchall()
        if len(casey) != 1:
            raise ValueError(
                "Database must contain exactly one Casey Sample seed appointment."
            )
        appointment = casey[0]
        if (
            appointment["user_id"] is not None
            or appointment["client_name"] != "Casey Sample"
            or appointment["service_name"] != "Haircut"
            or appointment["active"] != 1
            or appointment["date"] != "2026-12-11"
            or appointment["time"] != "11:00"
            or appointment["status"] != "Pending"
        ):
            raise ValueError(
                "Casey Sample seed appointment does not match the baseline."
            )
    finally:
        connection.close()


def _read_environment_credentials():
    client_credentials = _validate_credentials(
        os.environ.get("USABILITY_CLIENT_USERNAME"),
        os.environ.get("USABILITY_CLIENT_PASSWORD"),
        "USABILITY_CLIENT",
    )
    staff_credentials = _validate_credentials(
        os.environ.get("USABILITY_STAFF_USERNAME"),
        os.environ.get("USABILITY_STAFF_PASSWORD"),
        "USABILITY_STAFF",
    )
    if client_credentials[0] == staff_credentials[0]:
        raise ValueError("Client and staff test usernames must be different.")
    return client_credentials, staff_credentials


def _read_environment_usernames():
    client_username = os.environ.get("USABILITY_CLIENT_USERNAME", "").strip()
    staff_username = os.environ.get("USABILITY_STAFF_USERNAME", "").strip()
    if not client_username:
        raise ValueError("USABILITY_CLIENT_USERNAME must be set.")
    if not staff_username:
        raise ValueError("USABILITY_STAFF_USERNAME must be set.")
    if client_username == staff_username:
        raise ValueError("Client and staff test usernames must be different.")
    return client_username, staff_username


def prepare_usability_environment(source_path, workspace_path):
    source_path = _resolved_path(source_path, strict=True)
    if not source_path.is_file():
        raise ValueError(f"SQLite source must be a regular file: {source_path}")
    workspace = _assert_safe_workspace(workspace_path)
    workspace.mkdir(parents=True, exist_ok=True)

    protected = _resolved_path(PROTECTED_DATABASE)
    baseline_path = _assert_distinct_database_path(
        workspace / "baseline.sqlite",
        source_path,
        protected,
        must_not_exist=True,
    )
    tester_one_path = _assert_distinct_database_path(
        workspace / "tester-1.sqlite",
        source_path,
        protected,
        baseline_path,
        must_not_exist=True,
    )
    manifest_path = _assert_distinct_database_path(
        workspace / "baseline.sha256",
        source_path,
        protected,
        baseline_path,
        tester_one_path,
        must_not_exist=True,
    )
    client_credentials, staff_credentials = _read_environment_credentials()

    descriptor, staging_name = tempfile.mkstemp(
        prefix=".w6a2-preparation-",
        suffix=".sqlite",
        dir=workspace,
    )
    os.close(descriptor)
    staging_path = Path(staging_name)
    staging_path.unlink()
    created_paths = []
    try:
        source_error = (
            f"Refusing to prepare while the source database is in use: {source_path}"
        )
        with _exclusive_database_lock(source_path, source_error):
            source_hash_before = _file_sha256(source_path)
            with _open_readonly(source_path) as source:
                created_paths.append(staging_path)
                _backup_database(source, staging_path)
            source_hash_after = _file_sha256(source_path)
            if source_hash_before != source_hash_after:
                raise RuntimeError(
                    "The read-only source database changed during source backup."
                )

        import db

        connection = sqlite3.connect(str(staging_path))
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            db.migrate_auth_schema(connection)
            seed_usability_test_data(
                connection,
                client_credentials,
                staff_credentials,
            )
        finally:
            connection.close()

        _verify_database(
            staging_path,
            client_credentials[0],
            staff_credentials[0],
        )
        with _open_readonly(staging_path) as prepared:
            created_paths.append(baseline_path)
            _backup_database(prepared, baseline_path)
        _assert_no_sqlite_sidecars(baseline_path)
        _verify_database(
            baseline_path,
            client_credentials[0],
            staff_credentials[0],
        )

        baseline_hash_before_copy = _file_sha256(baseline_path)
        created_paths.append(manifest_path)
        _write_baseline_manifest(baseline_path, baseline_hash_before_copy)
        with _open_readonly(baseline_path) as baseline:
            created_paths.append(tester_one_path)
            _backup_database(baseline, tester_one_path)
        _verify_database(
            tester_one_path,
            client_credentials[0],
            staff_credentials[0],
        )
        baseline_hash_after_copy = _file_sha256(baseline_path)
        if baseline_hash_before_copy != baseline_hash_after_copy:
            raise RuntimeError(
                "The immutable baseline changed while creating a participant copy."
            )
    except Exception:
        for created_path in created_paths:
            if created_path == manifest_path:
                created_path.unlink(missing_ok=True)
            elif created_path == baseline_path and _sqlite_sidecars(created_path):
                continue
            else:
                _remove_database_files(created_path)
        raise
    finally:
        _remove_database_files(staging_path)

    return {
        "source": source_path,
        "baseline": baseline_path,
        "working": tester_one_path,
        "source_sha256": source_hash_after,
        "baseline_sha256_before_copy": baseline_hash_before_copy,
        "baseline_sha256_after_copy": baseline_hash_after_copy,
    }


@contextlib.contextmanager
def _exclusive_database_lock(database_path, error_message):
    descriptor = database_lock_file(database_path)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError(error_message) from error
        yield
    finally:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
        except OSError:
            pass
        os.close(descriptor)


def reset_participant_database(workspace_path, participant):
    if participant not in PARTICIPANTS:
        raise ValueError(f"Participant must be one of: {', '.join(PARTICIPANTS)}.")

    workspace = _assert_safe_workspace(workspace_path)
    baseline_path = _assert_distinct_database_path(
        workspace / "baseline.sqlite",
        _resolved_path(PROTECTED_DATABASE),
    )
    if not baseline_path.is_file():
        raise ValueError(f"Prepared baseline does not exist: {baseline_path}")
    working_path = _assert_distinct_database_path(
        workspace / f"{participant}.sqlite",
        baseline_path,
        _resolved_path(PROTECTED_DATABASE),
    )
    if working_path == baseline_path:
        raise ValueError("Participant database cannot be the baseline.")
    error_message = (
        f"Refusing to reset {working_path}: its Flask server is still using it."
    )
    client_username, staff_username = _read_environment_usernames()
    with _exclusive_database_lock(working_path, error_message):
        _assert_no_sqlite_sidecars(baseline_path)
        _assert_no_sqlite_sidecars(working_path)
        baseline_hash_before = _file_sha256(baseline_path)
        expected_baseline_hash = _expected_baseline_sha256(baseline_path)
        if baseline_hash_before != expected_baseline_hash:
            raise ValueError(
                "baseline.sqlite does not match its prepared SHA-256 manifest."
            )
        _verify_database(baseline_path, client_username, staff_username)

        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{participant}-reset-",
            suffix=".sqlite",
            dir=workspace,
        )
        os.close(descriptor)
        temporary_path = Path(temporary_name)
        temporary_path.unlink()
        try:
            with _open_readonly(baseline_path) as baseline:
                _backup_database(baseline, temporary_path)
            _verify_database(temporary_path, client_username, staff_username)
            os.replace(temporary_path, working_path)
        finally:
            _remove_database_files(temporary_path)

        baseline_hash_after = _file_sha256(baseline_path)
        if (
            baseline_hash_before != baseline_hash_after
            or baseline_hash_after != expected_baseline_hash
        ):
            raise RuntimeError(
                "Participant reset unexpectedly changed baseline.sqlite."
            )
    return {
        "baseline": baseline_path,
        "working": working_path,
        "baseline_sha256_before_reset": baseline_hash_before,
        "baseline_sha256_after_reset": baseline_hash_after,
    }


def register_cli(app):
    @app.cli.command("prepare-usability-test")
    @click.option(
        "--source",
        required=True,
        type=click.Path(path_type=Path, exists=True, dir_okay=False),
    )
    @click.option("--workspace", required=True, type=click.Path(path_type=Path))
    @with_appcontext
    def prepare_command(source, workspace):
        try:
            result = prepare_usability_environment(source, workspace)
        except (OSError, sqlite3.Error, ValueError, RuntimeError) as error:
            raise click.ClickException(str(error)) from error
        click.echo(f"Source: {result['source']}")
        click.echo(f"Baseline: {result['baseline']}")
        click.echo(f"Working database: {result['working']}")
        click.echo(f"Source SHA-256: {result['source_sha256']}")
        click.echo(
            "Baseline SHA-256 before participant copy: "
            f"{result['baseline_sha256_before_copy']}"
        )
        click.echo(
            "Baseline SHA-256 after participant copy: "
            f"{result['baseline_sha256_after_copy']}"
        )

    @app.cli.command("reset-usability-participant")
    @click.option("--workspace", required=True, type=click.Path(path_type=Path))
    @click.option(
        "--participant",
        required=True,
        type=click.Choice(PARTICIPANTS, case_sensitive=True),
    )
    @with_appcontext
    def reset_command(workspace, participant):
        try:
            result = reset_participant_database(workspace, participant)
        except (OSError, sqlite3.Error, ValueError, RuntimeError) as error:
            raise click.ClickException(str(error)) from error
        click.echo(f"Baseline: {result['baseline']}")
        click.echo(f"Working database: {result['working']}")
        click.echo(
            f"Baseline SHA-256 before reset: "
            f"{result['baseline_sha256_before_reset']}"
        )
        click.echo(
            f"Baseline SHA-256 after reset: "
            f"{result['baseline_sha256_after_reset']}"
        )

    @app.cli.command("verify-usability-database")
    @click.option(
        "--database",
        required=True,
        type=click.Path(path_type=Path, exists=True),
    )
    @with_appcontext
    def verify_command(database):
        try:
            resolved_database = _resolved_path(database, strict=True)
            client_username, staff_username = _read_environment_usernames()
            if resolved_database.name == "baseline.sqlite":
                _assert_no_sqlite_sidecars(resolved_database)
                expected_hash = _expected_baseline_sha256(resolved_database)
                if _file_sha256(resolved_database) != expected_hash:
                    raise ValueError(
                        "baseline.sqlite does not match its prepared SHA-256 manifest."
                    )
            _verify_database(
                resolved_database,
                client_username,
                staff_username,
            )
        except (OSError, sqlite3.Error, ValueError) as error:
            raise click.ClickException(str(error)) from error
        click.echo(f"Database verified: {resolved_database}")
