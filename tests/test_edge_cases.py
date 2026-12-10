
from datetime import date, timedelta

import db
from tests.conftest import login


def _booking_data(client_name, email, phone):
    return {
        "service_id": "1",
        "appointment_date": (date.today() + timedelta(days=7)).isoformat(),
        "appointment_time": "10:30",
        "client_name": client_name,
        "client_email": email,
        "client_phone": phone,
    }


def _appointment_count(app):
    """Return the number of appointments in the temporary test database."""
    with app.app_context():
        database = db.get_db()
        return database.execute(
            "SELECT COUNT(*) FROM appointments"
        ).fetchone()[0]


def test_whitespace_only_client_name_is_rejected(client, app):
    login(client, "test-client")

    count_before = _appointment_count(app)

    booking = _booking_data(
        "   ",
        "edge-blank-name@example.test",
        "+1 (555) 010-0201",
    )

    response = client.post("/book/review", data=booking)

    # EDGE CASE (mine): A whitespace-only name must not create an
    # appointment because the salon needs a valid customer name.

    assert response.status_code == 400
    assert b"Appointment request submitted successfully." not in response.data

    count_after = _appointment_count(app)
    assert count_after == count_before


def test_booking_without_email_or_phone_is_rejected(client, app):
    login(client, "test-client")

    count_before = _appointment_count(app)

    booking = _booking_data(
        "Contact Missing Client",
        "",
        "",
    )

    response = client.post("/book/review", data=booking)

    # EDGE CASE (mine): A customer must provide at least one valid
    # contact method so the salon can confirm the appointment.

    assert response.status_code == 400
    assert b"Appointment request submitted successfully." not in response.data

    count_after = _appointment_count(app)
    assert count_after == count_before


def test_unauthenticated_visitor_cannot_submit_booking(client, app):
    count_before = _appointment_count(app)

    booking = _booking_data(
        "Unauthenticated Client",
        "edge-unauthenticated@example.test",
        "+1 (555) 010-0203",
    )

    response = client.post("/book/review", data=booking)

    # EDGE CASE (mine): A visitor who is not logged in must not be
    # allowed to create an appointment.

    assert response.status_code == 302
    assert response.headers["Location"].startswith("/login")

    count_after = _appointment_count(app)
    assert count_after == count_before


def test_client_cannot_access_staff_calendar(client):
    login(client, "test-client")

    response = client.get("/calendar")

    # EDGE CASE (mine): A client must not access the staff calendar
    # because it may expose other customers' appointment information.

    assert response.status_code == 403
