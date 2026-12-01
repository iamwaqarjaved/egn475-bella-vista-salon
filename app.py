import os
import re
import sqlite3
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from flask import Flask, abort, flash, redirect, render_template, request, url_for

import db

SERVICES = [
    {
        "id": 1,
        "name": "Haircut",
        "description": "Professional haircut",
        "duration_minutes": 45,
        "price_cents": 3500,
    },
    {
        "id": 2,
        "name": "Hair Coloring",
        "description": "Hair coloring and treatment",
        "duration_minutes": 120,
        "price_cents": 9000,
    },
    {
        "id": 3,
        "name": "Hair Styling",
        "description": "Professional hair styling",
        "duration_minutes": 60,
        "price_cents": 5000,
    },
    {
        "id": 4,
        "name": "Manicure",
        "description": "Nail care and treatment",
        "duration_minutes": 45,
        "price_cents": 3000,
    },
    {
        "id": 5,
        "name": "Pedicure",
        "description": "Professional foot care and treatment",
        "duration_minutes": 60,
        "price_cents": 4500,
    },
    {
        "id": 6,
        "name": "Facial",
        "description": "Skin cleansing and facial treatment",
        "duration_minutes": 60,
        "price_cents": 6500,
    },
]

APPOINTMENT_SLOTS = [
    {"time": "9:00 AM", "available": True},
    {"time": "10:00 AM", "available": True},
    {"time": "11:00 AM", "available": False},
    {"time": "1:00 PM", "available": True},
    {"time": "2:00 PM", "available": True},
    {"time": "3:00 PM", "available": True},
]

APPOINTMENTS = [
    {
        "id": 1,
        "customer_name": "Maria Rodriguez",
        "email": "maria@example.com",
        "phone": "202-555-0101",
        "service_name": "Haircut",
        "appointment_date": "November 12, 2026",
        "appointment_date_iso": "2026-11-12",
        "appointment_time": "9:00 AM",
        "duration_minutes": 45,
        "status": "Pending",
    },
    {
        "id": 2,
        "customer_name": "Sofia Martinez",
        "email": "sofia@example.com",
        "phone": "202-555-0102",
        "service_name": "Hair Coloring",
        "appointment_date": "November 13, 2026",
        "appointment_date_iso": "2026-11-13",
        "appointment_time": "10:00 AM",
        "duration_minutes": 120,
        "status": "Confirmed",
    },
    {
        "id": 3,
        "customer_name": "Elena Garcia",
        "email": "elena@example.com",
        "phone": "202-555-0103",
        "service_name": "Hair Styling",
        "appointment_date": "November 8, 2026",
        "appointment_date_iso": "2026-11-08",
        "appointment_time": "1:00 PM",
        "duration_minutes": 60,
        "status": "Completed",
    },
    {
        "id": 4,
        "customer_name": "Andrea Lopez",
        "email": "andrea@example.com",
        "phone": "202-555-0104",
        "service_name": "Manicure",
        "appointment_date": "November 9, 2026",
        "appointment_date_iso": "2026-11-09",
        "appointment_time": "2:00 PM",
        "duration_minutes": 45,
        "status": "Canceled",
    },
    {
        "id": 5,
        "customer_name": "Carlos Rivera",
        "email": "carlos@example.com",
        "phone": "202-555-0105",
        "service_name": "Pedicure",
        "appointment_date": "November 12, 2026",
        "appointment_date_iso": "2026-11-12",
        "appointment_time": "10:00 AM",
        "duration_minutes": 60,
        "status": "Confirmed",
    },
    {
        "id": 6,
        "customer_name": "Isabella Torres",
        "email": "isabella@example.com",
        "phone": "202-555-0106",
        "service_name": "Facial",
        "appointment_date": "November 12, 2026",
        "appointment_date_iso": "2026-11-12",
        "appointment_time": "1:00 PM",
        "duration_minutes": 60,
        "status": "Pending",
    },
]

app = Flask(__name__)
app.config["SECRET_KEY"] = (
    os.environ.get("FLASK_SECRET_KEY") or "bella-vista-development-secret-key"
)
os.makedirs(app.instance_path, exist_ok=True)
app.config["DATABASE"] = os.path.join(app.instance_path, "salon.sqlite")
db.init_app(app)


def validate_service_form(form):
    errors = []
    name = form.get("name", "").strip()
    description = form.get("description", "").strip()
    raw_duration = form.get("duration_minutes", "").strip()
    raw_price = form.get("price", "").strip()

    if not name:
        errors.append("Service name is required.")
    elif len(name) > 80:
        errors.append("Service name must be 80 characters or fewer.")

    if not description:
        errors.append("Service description is required.")

    try:
        duration_minutes = int(raw_duration)
    except ValueError:
        errors.append("Duration must be a whole number between 15 and 240 minutes.")
    else:
        if not 15 <= duration_minutes <= 240:
            errors.append("Duration must be between 15 and 240 minutes.")

    try:
        price = Decimal(raw_price)
    except (InvalidOperation, ValueError):
        errors.append("Price must be a valid amount greater than $0.00.")
    else:
        if not price.is_finite() or price <= 0:
            errors.append("Price must be greater than $0.00.")
        elif price.as_tuple().exponent < -2:
            errors.append("Price must have no more than two decimal places.")

    return errors


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/services")
def services():
    services = (
        db.get_db()
        .execute(
            """
            SELECT id, name, description, duration_minutes, price_cents
            FROM services
            WHERE active = 1
            ORDER BY name
            """
        )
        .fetchall()
    )
    return render_template("services.html", services=services)


@app.route("/services/admin")
def services_admin():
    services = (
        db.get_db()
        .execute(
            """
            SELECT id, name, description, duration_minutes, price_cents, active
            FROM services
            ORDER BY name
            """
        )
        .fetchall()
    )
    return render_template("services_admin.html", services=services)


@app.route("/admin/services/new", methods=["GET", "POST"])
def create_service():
    if request.method == "GET":
        return render_template("service_new.html", form_data={}, errors=[])

    form_data = {
        "name": request.form.get("name", ""),
        "description": request.form.get("description", ""),
        "duration_minutes": request.form.get("duration_minutes", ""),
        "price": request.form.get("price", ""),
    }

    def render_form_errors(errors):
        return (
            render_template(
                "service_new.html",
                form_data=form_data,
                errors=errors,
            ),
            400,
        )

    errors = validate_service_form(form_data)
    if errors:
        return render_form_errors(errors)

    name = form_data["name"].strip()
    description = form_data["description"].strip()
    duration_minutes = int(form_data["duration_minutes"])
    price = Decimal(form_data["price"])
    price_in_cents = price * 100

    database = db.get_db()
    try:
        database.execute(
            """
            INSERT INTO services (name, description, duration_minutes, price_cents)
            VALUES (?, ?, ?, ?)
            """,
            (name, description, duration_minutes, int(price_in_cents)),
        )
    except sqlite3.IntegrityError as error:
        if str(error) != "UNIQUE constraint failed: services.name":
            raise
        return render_form_errors(["A service with this name already exists."])

    database.commit()
    flash("Service created successfully.", "success")
    return redirect(url_for("services"))


@app.route("/admin/services/<int:service_id>/edit", methods=["GET", "POST"])
def edit_service(service_id):
    database = db.get_db()
    service = database.execute(
        """
        SELECT id, name, description, duration_minutes, price_cents
        FROM services
        WHERE id = ?
        """,
        (service_id,),
    ).fetchone()
    if service is None:
        abort(404)

    if request.method == "GET":
        form_data = {
            "name": service["name"],
            "description": service["description"],
            "duration_minutes": service["duration_minutes"],
            "price": f"{Decimal(service['price_cents']) / Decimal('100'):.2f}",
        }
        return render_template(
            "service_edit.html",
            service=service,
            form_data=form_data,
            errors=[],
        )

    form_data = {
        "name": request.form.get("name", ""),
        "description": request.form.get("description", ""),
        "duration_minutes": request.form.get("duration_minutes", ""),
        "price": request.form.get("price", ""),
    }

    def render_form_errors(errors):
        return (
            render_template(
                "service_edit.html",
                service=service,
                form_data=form_data,
                errors=errors,
            ),
            400,
        )

    errors = validate_service_form(form_data)
    if errors:
        return render_form_errors(errors)

    name = form_data["name"].strip()
    description = form_data["description"].strip()
    duration_minutes = int(form_data["duration_minutes"])
    price_in_cents = int(Decimal(form_data["price"]) * 100)

    try:
        database.execute(
            """
            UPDATE services
            SET name = ?, description = ?, duration_minutes = ?, price_cents = ?
            WHERE id = ?
            """,
            (name, description, duration_minutes, price_in_cents, service_id),
        )
    except sqlite3.IntegrityError as error:
        if str(error) != "UNIQUE constraint failed: services.name":
            raise
        return render_form_errors(["A service with this name already exists."])

    database.commit()
    flash("Service updated successfully.", "success")
    return redirect(url_for("services_admin"))


@app.route("/admin/services/<int:service_id>/delete", methods=["POST"])
def delete_service(service_id):
    database = db.get_db()
    service = database.execute(
        "SELECT id, name FROM services WHERE id = ?",
        (service_id,),
    ).fetchone()
    if service is None:
        abort(404)

    appointment = database.execute(
        "SELECT id FROM appointments WHERE service_id = ? LIMIT 1",
        (service_id,),
    ).fetchone()
    if appointment is not None:
        database.execute(
            "UPDATE services SET active = 0 WHERE id = ?",
            (service_id,),
        )
        database.commit()
        flash(
            f"{service['name']} was marked inactive because appointments reference it.",
            "success",
        )
        return redirect(url_for("services_admin"))

    try:
        database.execute("DELETE FROM services WHERE id = ?", (service_id,))
        database.commit()
    except sqlite3.IntegrityError as error:
        if str(error) != "FOREIGN KEY constraint failed":
            raise

        database.rollback()
        appointment = database.execute(
            "SELECT id FROM appointments WHERE service_id = ? LIMIT 1",
            (service_id,),
        ).fetchone()
        if appointment is None:
            raise

        database.execute(
            "UPDATE services SET active = 0 WHERE id = ?",
            (service_id,),
        )
        database.commit()
        flash(
            f"{service['name']} was marked inactive because appointments reference it.",
            "success",
        )
        return redirect(url_for("services_admin"))

    flash(f"{service['name']} was deleted successfully.", "success")
    return redirect(url_for("services_admin"))


@app.route("/services/<int:service_id>")
def service_detail(service_id):
    service = db.get_db().execute(
        "SELECT * FROM services WHERE id = ? AND active = 1",
        (service_id,),
    ).fetchone()
    if service is None:
        abort(404)

    return render_template("service_detail.html", service=service)


@app.route("/book")
def book():
    raw_service_id = request.args.get("service_id")
    selected_service = None
    if raw_service_id is not None:
        try:
            service_id = int(raw_service_id)
        except ValueError:
            abort(404)

        selected_service = next(
            (item for item in SERVICES if item["id"] == service_id),
            None,
        )
        if selected_service is None:
            abort(404)

    return render_template(
        "book.html",
        SERVICES=SERVICES,
        selected_service=selected_service,
        appointment_slots=APPOINTMENT_SLOTS,
    )


@app.route("/book/review")
def booking_review():
    raw_service_id = request.args.get("service_id")
    if raw_service_id is None:
        abort(404)

    try:
        service_id = int(raw_service_id)
    except ValueError:
        abort(404)

    service = next(
        (item for item in SERVICES if item["id"] == service_id),
        None,
    )
    if service is None:
        abort(404)

    return render_template(
        "review_confirm.html",
        service=service,
        appointment_date=request.args.get("appointment_date", ""),
        appointment_time=request.args.get("appointment_time", ""),
    )


@app.route("/appointments")
def appointment_history():
    contact_query = request.args.get("contact", "").strip()
    if contact_query:
        normalized_contact = contact_query.casefold()
        normalized_phone = re.sub(r"\D", "", contact_query)
        appointments = [
            appointment
            for appointment in APPOINTMENTS
            if appointment["email"].casefold() == normalized_contact
            or (
                normalized_phone
                and re.sub(r"\D", "", appointment["phone"]) == normalized_phone
            )
        ]
    else:
        appointments = APPOINTMENTS.copy()

    return render_template(
        "appointments.html",
        appointments=appointments,
        contact_query=contact_query,
    )


@app.route("/calendar")
def staff_calendar():
    selected_date = request.args.get("date", "2026-11-12")
    try:
        parsed_date = date.fromisoformat(selected_date)
    except ValueError:
        abort(400)

    appointments = [
        appointment
        for appointment in APPOINTMENTS
        if appointment["appointment_date_iso"] == selected_date
    ]
    appointments.sort(
        key=lambda appointment: datetime.strptime(
            appointment["appointment_time"],
            "%I:%M %p",
        )
    )

    return render_template(
        "calendar.html",
        appointments=appointments,
        selected_date=selected_date,
        human_readable_date=(
            f"{parsed_date:%B} {parsed_date.day}, {parsed_date.year}"
        ),
    )
