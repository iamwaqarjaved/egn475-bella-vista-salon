import fcntl
import os
import re
import sqlite3
import threading
from pathlib import Path

import click
from flask import current_app, g
from flask.cli import with_appcontext
from werkzeug.security import generate_password_hash


_DATABASE_USAGE_LOCKS = {}
_DATABASE_USAGE_LOCK_GUARD = threading.Lock()


def get_db():
    if "db" not in g:
        database_path = Path(current_app.config["DATABASE"]).expanduser().resolve()
        if not current_app.testing:
            _hold_database_usage_lock(database_path)
        g.db = sqlite3.connect(str(database_path))
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")

    return g.db


def _hold_database_usage_lock(database_path):
    database_path = Path(database_path)
    with _DATABASE_USAGE_LOCK_GUARD:
        if str(database_path) in _DATABASE_USAGE_LOCKS:
            return

        from database_lock import database_lock_file

        descriptor = database_lock_file(database_path)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError as error:
            os.close(descriptor)
            raise RuntimeError(
                f"Database is already in use by another application process: "
                f"{database_path}"
            ) from error

        _DATABASE_USAGE_LOCKS[str(database_path)] = descriptor


def _validated_staff_credentials(username, password):
    if not isinstance(username, str) or not username.strip():
        raise ValueError("STAFF_USERNAME must be set to a non-empty username.")
    if not isinstance(password, str) or len(password) < 8:
        raise ValueError("STAFF_PASSWORD must be set and at least 8 characters.")

    return username.strip(), password


def _staff_credentials():
    return _validated_staff_credentials(
        os.environ.get("STAFF_USERNAME"),
        os.environ.get("STAFF_PASSWORD"),
    )


def seed_staff_account(database=None, credentials=None):
    if credentials is None:
        credentials = _staff_credentials()
    else:
        credentials = _validated_staff_credentials(*credentials)

    username, password = credentials
    database = database if database is not None else get_db()
    database.execute("BEGIN IMMEDIATE")

    try:
        existing_user = database.execute(
            "SELECT role FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        if existing_user is not None:
            if existing_user["role"] != "staff":
                if existing_user["role"] == "client":
                    raise ValueError(
                        f"Username '{username}' already belongs to a client account."
                    )
                raise ValueError(
                    f"Username '{username}' already belongs to an account with "
                    f"unsupported role '{existing_user['role']}'."
                )
            database.commit()
            return False

        password_hash = generate_password_hash(password)
        database.execute(
            """
            INSERT INTO users (username, password_hash, role)
            VALUES (?, ?, 'staff')
            """,
            (username, password_hash),
        )
        database.commit()
        return True
    except Exception:
        database.rollback()
        raise


def _users_table_has_strict_roles(create_sql):
    role_check = re.search(
        r"check\s*\(\s*role\s+in\s*\(([^()]*)\)\s*\)",
        create_sql,
        flags=re.IGNORECASE,
    )
    if role_check is None:
        return False

    allowed_roles = re.findall(r"""['"]([^'"]+)['"]""", role_check.group(1))
    return len(allowed_roles) == 2 and set(allowed_roles) == {"client", "staff"}


def migrate_auth_schema(database=None):
    database = database if database is not None else get_db()
    table = database.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'users'"
    ).fetchone()
    if table is None:
        raise ValueError("Cannot migrate authentication schema: users table is missing.")
    if _users_table_has_strict_roles(table["sql"]):
        return False

    if database.in_transaction:
        raise RuntimeError(
            "Cannot migrate authentication schema during an active transaction."
        )

    foreign_keys_enabled = database.execute("PRAGMA foreign_keys").fetchone()[0]
    database.execute("PRAGMA foreign_keys = OFF")

    try:
        database.execute("BEGIN IMMEDIATE")
        unsupported_roles = database.execute(
            """
            SELECT DISTINCT role
            FROM users
            WHERE role IS NULL OR role NOT IN ('client', 'staff')
            """
        ).fetchall()
        if unsupported_roles:
            roles = ", ".join(repr(row["role"]) for row in unsupported_roles)
            raise ValueError(
                "Cannot migrate authentication schema: unsupported existing role(s): "
                f"{roles}. Resolve these accounts explicitly before migrating."
            )

        sequence_row = database.execute(
            "SELECT seq FROM sqlite_sequence WHERE name = 'users'"
        ).fetchone()
        previous_sequence = sequence_row["seq"] if sequence_row is not None else 0
        database.execute(
            """
            CREATE TABLE users_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE
                    CHECK (length(trim(username)) > 0),
                password_hash TEXT NOT NULL
                    CHECK (length(password_hash) > 0),
                role TEXT NOT NULL
                    CHECK (role IN ('client', 'staff'))
            )
            """
        )
        database.execute(
            """
            INSERT INTO users_new (id, username, password_hash, role)
            SELECT id, username, password_hash, role
            FROM users
            ORDER BY id
            """
        )
        database.execute("DROP TABLE users")
        database.execute("ALTER TABLE users_new RENAME TO users")

        maximum_id = database.execute(
            "SELECT COALESCE(MAX(id), 0) FROM users"
        ).fetchone()[0]
        sequence = max(previous_sequence, maximum_id)
        sequence_update = database.execute(
            "UPDATE sqlite_sequence SET seq = ? WHERE name = 'users'",
            (sequence,),
        )
        if sequence_update.rowcount == 0:
            database.execute(
                "INSERT INTO sqlite_sequence (name, seq) VALUES ('users', ?)",
                (sequence,),
            )

        if database.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise sqlite3.IntegrityError(
                "Authentication migration would break foreign-key integrity."
            )
        database.commit()
        return True
    except Exception:
        database.rollback()
        raise
    finally:
        database.execute(f"PRAGMA foreign_keys = {foreign_keys_enabled}")


def close_db(exception=None):
    database = g.pop("db", None)

    if database is not None:
        database.close()


def init_db():
    credentials = _staff_credentials()
    database = get_db()

    with current_app.open_resource("schema.sql") as schema_file:
        database.executescript(schema_file.read().decode("utf8"))

    database.commit()
    seed_staff_account(database, credentials)


@click.command("init-db")
@with_appcontext
def init_db_command():
    try:
        init_db()
    except ValueError as error:
        raise click.ClickException(str(error)) from error
    click.echo("Initialized the database.")


@click.command("seed-staff")
@with_appcontext
def seed_staff_command():
    try:
        created = seed_staff_account()
    except ValueError as error:
        raise click.ClickException(str(error)) from error

    if created:
        click.echo("Created initial staff account.")
    else:
        click.echo("Staff account already exists; no changes made.")


@click.command("migrate-auth-schema")
@with_appcontext
def migrate_auth_schema_command():
    try:
        migrated = migrate_auth_schema()
    except ValueError as error:
        raise click.ClickException(str(error)) from error

    if migrated:
        click.echo("Migrated users table to client/staff roles.")
    else:
        click.echo("Users table already uses client/staff roles.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
    app.cli.add_command(seed_staff_command)
    app.cli.add_command(migrate_auth_schema_command)
    import usability_test_environment

    usability_test_environment.register_cli(app)
