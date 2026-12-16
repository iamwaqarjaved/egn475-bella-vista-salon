from datetime import date, timedelta

import pytest

import db
from tests.conftest import login


APPOINTMENT_DATE = (date.today() + timedelta(days=30)).isoformat()


def _booking_data(**overrides):
    form_data = {
        "service_id": "1",
        "appointment_date": APPOINTMENT_DATE,
        "appointment_time": "10:00",
        "client_name": "Overlap Test Client",
        "client_email": "overlap-test@example.test",
        "client_phone": "+1 (555) 010-0301",
    }
    form_data.update(overrides)
    return form_data


def _insert_appointment(
    app,
    *,
    time="10:00",
    status="Pending",
    appointment_date=None,
    service_id=1,
):
    with app.app_context():
        database = db.get_db()
        database.execute(
            """
            INSERT INTO appointments (
                service_id, client_name, client_email, date, time, status
            )
            VALUES (?, 'Existing Client', 'existing@example.test', ?, ?, ?)
            """,
            (service_id, appointment_date or APPOINTMENT_DATE, time, status),
        )
        database.commit()


def _appointment_count(app):
    with app.app_context():
        return db.get_db().execute(
            "SELECT COUNT(*) FROM appointments"
        ).fetchone()[0]


def _submit_booking(client, **overrides):
    login(client, "test-client")
    return client.post("/book/review", data=_booking_data(**overrides))


@pytest.mark.parametrize(
    ("existing_time", "new_time"),
    [
        ("10:00", "10:00"),
        ("10:00", "10:15"),
        ("10:30", "10:00"),
    ],
    ids=("same-start", "starts-during-existing", "starts-before-existing"),
)
def test_overlapping_booking_is_rejected_without_inserting(
    client, app, existing_time, new_time
):
    _insert_appointment(app, time=existing_time)
    count_before = _appointment_count(app)

    response = _submit_booking(
        client,
        appointment_time=new_time,
        client_name="Preserved Client Name",
        client_email="preserved@example.test",
        client_phone="+1 (555) 010-0302",
    )
    page = response.get_data(as_text=True)

    assert response.status_code == 400
    assert (
        "This time overlaps an existing appointment. Please choose another time."
        in page
    )
    assert 'name="service_id" value="1"' in page
    assert (
        f'name="appointment_date"\n        value="{APPOINTMENT_DATE}"' in page
    )
    assert f'name="appointment_time"\n        value="{new_time}"' in page
    assert 'name="client_name"' in page
    assert 'value="Preserved Client Name"' in page
    assert 'value="preserved@example.test"' in page
    assert 'value="+1 (555) 010-0302"' in page
    assert _appointment_count(app) == count_before


def test_back_to_back_appointments_are_allowed(client, app):
    _insert_appointment(app, time="10:00")
    count_before = _appointment_count(app)

    response = _submit_booking(client, appointment_time="10:45")

    assert response.status_code == 302
    assert _appointment_count(app) == count_before + 1


def test_new_service_duration_is_used_when_checking_overlap(client, app):
    _insert_appointment(app, time="10:45")
    count_before = _appointment_count(app)

    response = _submit_booking(
        client,
        service_id="2",
        appointment_time="10:00",
    )

    assert response.status_code == 400
    assert b"overlaps an existing appointment" in response.data
    assert _appointment_count(app) == count_before


def test_existing_service_duration_is_used_when_checking_overlap(client, app):
    _insert_appointment(app, time="10:00", service_id=2)
    count_before = _appointment_count(app)

    response = _submit_booking(client, appointment_time="11:30")

    assert response.status_code == 400
    assert b"overlaps an existing appointment" in response.data
    assert _appointment_count(app) == count_before


def test_appointment_on_a_different_date_is_allowed(client, app):
    _insert_appointment(app, appointment_date=APPOINTMENT_DATE)
    next_date = (date.fromisoformat(APPOINTMENT_DATE) + timedelta(days=1)).isoformat()
    count_before = _appointment_count(app)

    response = _submit_booking(
        client,
        appointment_date=next_date,
    )

    assert response.status_code == 302
    assert _appointment_count(app) == count_before + 1


def test_canceled_appointment_releases_its_time(client, app):
    _insert_appointment(app, status="Canceled")
    count_before = _appointment_count(app)

    response = _submit_booking(client)

    assert response.status_code == 302
    assert _appointment_count(app) == count_before + 1


@pytest.mark.parametrize("status", ["Pending", "Confirmed"])
def test_pending_and_confirmed_appointments_block_time(client, app, status):
    _insert_appointment(app, status=status)
    count_before = _appointment_count(app)

    response = _submit_booking(client, appointment_time="10:15")

    assert response.status_code == 400
    assert b"overlaps an existing appointment" in response.data
    assert _appointment_count(app) == count_before


def test_completed_appointment_does_not_block_time(client, app):
    _insert_appointment(app, status="Completed")
    count_before = _appointment_count(app)

    response = _submit_booking(client)

    assert response.status_code == 302
    assert _appointment_count(app) == count_before + 1


def test_direct_post_cannot_bypass_overlap_validation(client, app):
    _insert_appointment(app, time="10:00")
    count_before = _appointment_count(app)

    response = client.post(
        "/book/review",
        data=_booking_data(appointment_time="10:15"),
    )

    assert response.status_code == 302
    assert response.headers["Location"].startswith("/login")

    login(client, "test-client")
    response = client.post(
        "/book/review",
        data=_booking_data(appointment_time="10:15"),
    )

    assert response.status_code == 400
    assert b"overlaps an existing appointment" in response.data
    assert _appointment_count(app) == count_before
