import os
import secrets

import pytest
from werkzeug.security import generate_password_hash

# The module-level Flask app is imported before pytest fixtures can configure it.
os.environ["SECRET_KEY"] = secrets.token_urlsafe(32)

import db
from app import app as flask_app


@pytest.fixture
def app(tmp_path):
    original_config = flask_app.config.copy()
    flask_app.config.update(
        TESTING=True,
        DATABASE=str(tmp_path / "test.sqlite"),
    )

    try:
        with flask_app.app_context():
            database = db.get_db()
            with flask_app.open_resource("schema.sql") as schema_file:
                database.executescript(schema_file.read().decode("utf8"))

            database.executemany(
                """
                INSERT INTO users (username, password_hash, role)
                VALUES (?, ?, ?)
                """,
                [
                    ("test-client", generate_password_hash("test-pass"), "client"),
                    ("test-staff", generate_password_hash("test-pass"), "staff"),
                ],
            )
            database.commit()

        yield flask_app
    finally:
        try:
            with flask_app.app_context():
                db.close_db()
        finally:
            flask_app.config.clear()
            flask_app.config.update(original_config)


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, username, password="test-pass"):
    return client.post(
        "/login",
        data={"username": username, "password": password},
    )
