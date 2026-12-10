from datetime import date, timedelta

import db
from tests.conftest import login


def test_home_page_returns_200(client):
    response = client.get("/")

    assert response.status_code == 200


def _booking_data(client_name, email, phone):
    return {
        "service_id": "1",
        "appointment_date": (date.today() + timedelta(days=7)).isoformat(),
        "appointment_time": "10:30",
        "client_name": client_name,
        "client_email": email,
        "client_phone": phone,
    }


def test_services_page_returns_200(client):
    response = client.get("/services")

    assert response.status_code == 200
    assert b"Haircut" in response.data


def test_client_can_create_appointment_and_save_it(client, app):
    login(client, "test-client")
    booking = _booking_data(
        "Pytest Booking Client",
        "pytest-booking-persist@example.test",
        "+1 (555) 010-0101",
    )

    response = client.post("/book/review", data=booking)

    assert response.status_code == 302
    appointments_page = client.get(response.headers["Location"])
    assert b"Appointment request submitted successfully." in appointments_page.data

    with app.app_context():
        database = db.get_db()
        client_user_id = database.execute(
            "SELECT id FROM users WHERE username = ?",
            ("test-client",),
        ).fetchone()["id"]
        appointment = database.execute(
            """
            SELECT user_id, service_id, client_name, client_email, client_phone,
                   date, time, status
            FROM appointments
            WHERE client_email = ?
            """,
            (booking["client_email"],),
        ).fetchone()

    assert appointment is not None
    assert tuple(appointment) == (
        client_user_id,
        1,
        booking["client_name"],
        booking["client_email"],
        booking["client_phone"],
        booking["appointment_date"],
        booking["appointment_time"],
        "Pending",
    )


def test_successful_booking_redirects_to_appointments(client):
    login(client, "test-client")
    booking = _booking_data(
        "Pytest Redirect Client",
        "pytest-booking-redirect@example.test",
        "+1 (555) 010-0102",
    )

    response = client.post("/book/review", data=booking)

    assert response.status_code == 302
    assert response.headers["Location"] == "/appointments"


def test_staff_can_open_staff_calendar(client):
    login(client, "test-staff")

    response = client.get("/calendar")

    assert response.status_code == 200
    assert b"<h1>Staff Calendar</h1>" in response.data
