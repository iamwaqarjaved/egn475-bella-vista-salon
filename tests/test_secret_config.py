import os
import subprocess
import sys
from pathlib import Path

from app import app


ROOT = Path(__file__).resolve().parents[1]


def _import_app_with_environment(environment):
    return subprocess.run(
        [sys.executable, "-c", "import app"],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        check=False,
        text=True,
    )


def test_missing_secret_rejects_application_startup():
    environment = os.environ.copy()
    environment.pop("SECRET_KEY", None)
    environment["PYTHONDONTWRITEBYTECODE"] = "1"

    result = _import_app_with_environment(environment)

    assert result.returncode != 0
    assert (
        "SECRET_KEY environment variable must be set before starting the application."
        in result.stderr
    )


def test_blank_secret_rejects_application_startup():
    environment = os.environ.copy()
    environment["SECRET_KEY"] = "   "
    environment["PYTHONDONTWRITEBYTECODE"] = "1"

    result = _import_app_with_environment(environment)

    assert result.returncode != 0
    assert (
        "SECRET_KEY environment variable must be set before starting the application."
        in result.stderr
    )


def test_supplied_secret_is_accepted():
    environment = os.environ.copy()
    environment["SECRET_KEY"] = "test-only-supplied-secret"
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    check_configured_secret = (
        "import os; from app import app; "
        "raise SystemExit(app.config['SECRET_KEY'] != os.environ['SECRET_KEY'])"
    )

    result = subprocess.run(
        [sys.executable, "-c", check_configured_secret],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.returncode == 0, result.stderr


def test_pytest_app_fixture_has_a_test_secret(app):
    assert app.testing
    assert app.config["SECRET_KEY"]
    assert app.config["SECRET_KEY"] == os.environ["SECRET_KEY"]


def test_authentication_and_authorization_work_with_test_secret(client, app):
    from tests.conftest import login

    login_response = login(client, "test-client")
    calendar_response = client.get("/calendar")
    history_response = client.get("/appointments")

    assert login_response.status_code == 302
    assert calendar_response.status_code == 403
    assert history_response.status_code == 200
