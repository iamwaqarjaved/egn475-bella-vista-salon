import os
import re
import sqlite3
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from functools import wraps
from urllib.parse import unquote, urlparse

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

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

APPOINTMENT_STATUS_TRANSITIONS = {
    "Pending": ("Confirmed", "Canceled"),
    "Confirmed": ("Completed", "Canceled"),
    "Completed": (),
    "Canceled": (),
}

APPOINTMENT_STATUS_ACTION_LABELS = {
    "Confirmed": "Confirm",
    "Completed": "Mark Completed",
    "Canceled": "Cancel",
}

MAX_SERVICE_PRICE_CENTS = (1 << 63) - 1
MAX_SERVICE_PRICE = Decimal(MAX_SERVICE_PRICE_CENTS) / Decimal("100")

app = Flask(__name__)
secret_key = os.environ.get("SECRET_KEY")
if not secret_key or not secret_key.strip():
    raise RuntimeError(
        "SECRET_KEY environment variable must be set before starting the application."
    )
app.config["SECRET_KEY"] = secret_key
os.makedirs(app.instance_path, exist_ok=True)
database_path = os.environ.get(
    "BELLA_VISTA_DATABASE",
    os.path.join(app.instance_path, "salon.sqlite"),
)
if not database_path.strip():
    raise RuntimeError("BELLA_VISTA_DATABASE must not be empty.")
app.config["DATABASE"] = os.path.realpath(
    os.path.abspath(os.path.expanduser(database_path))
)
db.init_app(app)


@app.before_request
def load_logged_in_user():
    g.user = None
    user_id = session.get("user_id")
    if user_id is None:
        return

    user = (
        db.get_db()
        .execute(
            "SELECT id, username, role FROM users WHERE id = ?",
            (user_id,),
        )
        .fetchone()
    )
    if user is None:
        session.clear()
        return

    g.user = {
        "id": user["id"],
        "username": user["username"],
        "role": user["role"],
    }


@app.after_request
def prevent_private_response_caching(response):
    if getattr(g, "private_response", False):
        response.headers["Cache-Control"] = "no-store, private"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


def is_safe_redirect_target(target):
    if not target:
        return False

    decoded_target = unquote(target)
    parsed_target = urlparse(target)
    return (
        decoded_target.startswith("/")
        and not decoded_target.startswith("//")
        and "\\" not in decoded_target
        and not parsed_target.scheme
        and not parsed_target.netloc
    )


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("login", next=request.full_path))
        g.private_response = True
        return view(*args, **kwargs)

    return wrapped_view


def _role_required(role, view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None or g.user["role"] != role:
            abort(403)
        return view(*args, **kwargs)

    return wrapped_view


def staff_required(view):
    return _role_required("staff", view)


def client_required(view):
    return _role_required("client", view)


@app.errorhandler(403)
def handle_forbidden(_error):
    if request.endpoint in {"book", "booking_review"}:
        message = "Appointment booking is available to client accounts."
    else:
        message = "You are not authorized to access the requested staff resource."
    return render_template("403.html", message=message), 403


@app.errorhandler(404)
def handle_not_found(_error):
    return render_template("404.html"), 404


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
        elif price > MAX_SERVICE_PRICE:
            errors.append(
                f"Price must not exceed ${MAX_SERVICE_PRICE:,.2f}."
            )

    return errors


def validate_appointment_form(form):
    errors = []
    client_name = form.get("client_name", "").strip()
    client_email = form.get("client_email", "").strip()
    client_phone = form.get("client_phone", "").strip()
    raw_date = form.get("appointment_date", "").strip()
    raw_time = form.get("appointment_time", "").strip()

    if not client_name:
        errors.append("Full name is required.")

    if not client_email and not client_phone:
        errors.append("Provide an email address or phone number.")
    if client_email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", client_email):
        errors.append("Enter a valid email address.")
    if client_phone and (
        not re.fullmatch(r"[0-9()+.\- ]+", client_phone)
        or not 7 <= len(re.sub(r"\D", "", client_phone)) <= 15
    ):
        errors.append("Enter a valid phone number.")

    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw_date):
            raise ValueError
        appointment_date = date.fromisoformat(raw_date)
    except ValueError:
        errors.append("Enter a valid appointment date.")
    else:
        if appointment_date < date.today():
            errors.append("Appointment date cannot be in the past.")

    try:
        if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", raw_time):
            raise ValueError
        appointment_time = datetime.strptime(raw_time, "%H:%M").time()
    except ValueError:
        errors.append("Enter a valid appointment time.")
    else:
        if not time(9, 0) <= appointment_time <= time(17, 30):
            errors.append("Appointment time must be between 09:00 and 17:30.")

    return errors


def display_appointment_date(value):
    try:
        parsed_date = date.fromisoformat(value)
    except ValueError:
        return value
    return f"{parsed_date:%B} {parsed_date.day}, {parsed_date.year}"


def display_appointment_time(value):
    try:
        parsed_time = datetime.strptime(value, "%H:%M")
    except ValueError:
        return value
    return parsed_time.strftime("%I:%M %p").lstrip("0")


@app.template_filter("format_price_cents")
def format_price_cents(price_cents):
    return f"{price_cents // 100}.{price_cents % 100:02d}"


def appointment_for_view(row):
    return {
        "id": row["id"],
        "customer_name": row["client_name"],
        "email": row["client_email"] or row["client_phone"] or "",
        "service_name": row["service_name"],
        "appointment_date": display_appointment_date(row["date"]),
        "appointment_date_iso": row["date"],
        "appointment_time": display_appointment_time(row["time"]),
        "duration_minutes": row["duration_minutes"],
        "status": row["status"],
    }


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    form_data = {"username": ""}
    error = None

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        form_data["username"] = username

        if not username:
            error = "Username is required."
        elif len(password) < 8:
            error = "Password must be at least 8 characters."
        else:
            database = db.get_db()
            password_hash = generate_password_hash(password)
            try:
                database.execute(
                    """
                    INSERT INTO users (username, password_hash, role)
                    VALUES (?, ?, 'client')
                    """,
                    (username, password_hash),
                )
                database.commit()
            except sqlite3.IntegrityError:
                database.rollback()
                error = "That username is taken."
            else:
                flash("Your account has been created. Please log in.", "success")
                return redirect(url_for("login"))

    return (
        render_template("register.html", form_data=form_data, error=error),
        400 if error else 200,
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    form_data = {"username": ""}
    error = None

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        form_data["username"] = username
        user = (
            db.get_db()
            .execute(
                """
                SELECT id, username, password_hash, role
                FROM users
                WHERE username = ?
                """,
                (username,),
            )
            .fetchone()
        )

        if user is None or not check_password_hash(user["password_hash"], password):
            error = "Invalid username or password."
        else:
            session.clear()
            session["user_id"] = user["id"]
            next_url = request.args.get("next", "")
            if is_safe_redirect_target(next_url):
                return redirect(next_url)
            return redirect(url_for("home"))

    return render_template("login.html", form_data=form_data, error=error)


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    return redirect(url_for("home"))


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
@login_required
@staff_required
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
@login_required
@staff_required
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
@login_required
@staff_required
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
@login_required
@staff_required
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
@login_required
@client_required
def book():
    database = db.get_db()
    services = database.execute(
        """
        SELECT id, name, description, duration_minutes, price_cents
        FROM services
        WHERE active = 1
        ORDER BY name
        """
    ).fetchall()

    raw_service_id = request.args.get("service_id")
    selected_service = None
    if raw_service_id is not None:
        try:
            service_id = int(raw_service_id)
        except ValueError:
            abort(404)

        selected_service = next(
            (service for service in services if service["id"] == service_id),
            None,
        )
        if selected_service is None:
            abort(404)

    return render_template(
        "book.html",
        services=services,
        selected_service=selected_service,
        appointment_date=request.args.get("appointment_date", ""),
        appointment_time=request.args.get("appointment_time", ""),
        minimum_date=date.today().isoformat(),
    )


@app.route("/book/review", methods=["GET", "POST"])
@login_required
@client_required
def booking_review():
    submitted_data = request.form if request.method == "POST" else request.args
    form_data = {
        "service_id": submitted_data.get("service_id", ""),
        "appointment_date": submitted_data.get("appointment_date", ""),
        "appointment_time": submitted_data.get("appointment_time", ""),
        "client_name": submitted_data.get("client_name", ""),
        "client_email": submitted_data.get("client_email", ""),
        "client_phone": submitted_data.get("client_phone", ""),
    }

    database = db.get_db()
    try:
        service_id = int(form_data["service_id"])
    except ValueError:
        service_id = None

    service = None
    errors = []
    if service_id is None:
        if request.method == "GET":
            abort(404)
        errors.append("Please select a valid active service.")
    else:
        service = database.execute(
            """
            SELECT id, name, description, duration_minutes, price_cents
            FROM services
            WHERE id = ? AND active = 1
            """,
            (service_id,),
        ).fetchone()
        if service is None:
            if request.method == "GET":
                abort(404)
            errors.append("This service is unavailable. Choose an active service.")

    if request.method == "GET":
        return render_template(
            "review_confirm.html",
            service=service,
            form_data=form_data,
            errors=errors,
            display_date=display_appointment_date(form_data["appointment_date"]),
            display_time=display_appointment_time(form_data["appointment_time"]),
        )

    errors.extend(validate_appointment_form(form_data))
    if errors:
        return (
            render_template(
                "review_confirm.html",
                service=service,
                form_data=form_data,
                errors=errors,
                display_date=display_appointment_date(form_data["appointment_date"]),
                display_time=display_appointment_time(form_data["appointment_time"]),
            ),
            400,
        )

    database.execute("BEGIN IMMEDIATE")
    service = database.execute(
        """
        SELECT id, name, description, duration_minutes, price_cents
        FROM services
        WHERE id = ? AND active = 1
        """,
        (service_id,),
    ).fetchone()
    if service is None:
        database.rollback()
        errors.append("This service is unavailable. Choose an active service.")
        return (
            render_template(
                "review_confirm.html",
                service=None,
                form_data=form_data,
                errors=errors,
                display_date=display_appointment_date(form_data["appointment_date"]),
                display_time=display_appointment_time(form_data["appointment_time"]),
            ),
            400,
        )

    appointment_start = datetime.strptime(form_data["appointment_time"], "%H:%M")
    start_minute = appointment_start.hour * 60 + appointment_start.minute
    end_minute = start_minute + service["duration_minutes"]
    existing_appointments = database.execute(
        """
        SELECT a.time, s.duration_minutes
        FROM appointments AS a
        JOIN services AS s ON s.id = a.service_id
        WHERE a.date = ? AND a.status IN ('Pending', 'Confirmed')
        """,
        (form_data["appointment_date"],),
    ).fetchall()
    for appointment in existing_appointments:
        existing_start = datetime.strptime(appointment["time"], "%H:%M")
        existing_start_minute = existing_start.hour * 60 + existing_start.minute
        existing_end_minute = (
            existing_start_minute + appointment["duration_minutes"]
        )
        overlaps = (
            start_minute < existing_end_minute
            and existing_start_minute < end_minute
        )
        if overlaps:
            database.rollback()
            errors.append(
                "This time overlaps an existing appointment. Please choose another time."
            )
            return (
                render_template(
                    "review_confirm.html",
                    service=service,
                    form_data=form_data,
                    errors=errors,
                    display_date=display_appointment_date(
                        form_data["appointment_date"]
                    ),
                    display_time=display_appointment_time(
                        form_data["appointment_time"]
                    ),
                ),
                400,
            )

    appointment_cursor = database.execute(
        """
        INSERT INTO appointments (
            user_id, service_id, client_name, client_email, client_phone, date, time
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            g.user["id"],
            service_id,
            form_data["client_name"].strip(),
            form_data["client_email"].strip() or None,
            form_data["client_phone"].strip() or None,
            form_data["appointment_date"],
            form_data["appointment_time"],
        ),
    )
    appointment_id = appointment_cursor.lastrowid
    database.commit()
    flash(
        f"Appointment request submitted successfully. "
        f"Appointment reference number: #{appointment_id}.",
        "success",
    )
    return redirect(url_for("appointment_history"))


@app.route("/appointments")
@login_required
def appointment_history():
    ownership_filter = ""
    parameters = ()
    if g.user["role"] != "staff":
        ownership_filter = "WHERE a.user_id = ?"
        parameters = (g.user["id"],)

    appointments = db.get_db().execute(
        f"""
            SELECT
                a.id,
                a.client_name,
                a.client_email,
                a.client_phone,
                a.date,
                a.time,
                a.status,
                s.name AS service_name,
                s.duration_minutes
            FROM appointments AS a
            JOIN services AS s ON s.id = a.service_id
            {ownership_filter}
            ORDER BY a.date DESC, a.time DESC, a.id DESC
        """,
        parameters,
    ).fetchall()
    appointments = [appointment_for_view(row) for row in appointments]

    return render_template(
        "appointments.html",
        appointments=appointments,
    )


@app.route("/calendar")
@login_required
@staff_required
def staff_calendar():
    selected_date = request.args.get("date", date.today().isoformat())
    try:
        parsed_date = date.fromisoformat(selected_date)
    except ValueError:
        abort(400)

    appointment_rows = (
        db.get_db()
        .execute(
            """
            SELECT
                a.id,
                a.client_name,
                a.client_email,
                a.client_phone,
                a.date,
                a.time,
                a.status,
                s.name AS service_name,
                s.duration_minutes
            FROM appointments AS a
            JOIN services AS s ON s.id = a.service_id
            WHERE a.date = ?
            ORDER BY a.time, a.id
            """,
            (selected_date,),
        )
        .fetchall()
    )
    appointments = [appointment_for_view(row) for row in appointment_rows]
    for appointment in appointments:
        appointment["available_transitions"] = APPOINTMENT_STATUS_TRANSITIONS.get(
            appointment["status"],
            (),
        )

    return render_template(
        "calendar.html",
        appointments=appointments,
        selected_date=selected_date,
        status_action_labels=APPOINTMENT_STATUS_ACTION_LABELS,
        human_readable_date=(
            f"{parsed_date:%B} {parsed_date.day}, {parsed_date.year}"
        ),
    )


@app.route(
    "/admin/appointments/<int:appointment_id>/status",
    methods=["POST"],
)
@login_required
@staff_required
def update_appointment_status(appointment_id):
    database = db.get_db()
    appointment = database.execute(
        "SELECT id, status, date FROM appointments WHERE id = ?",
        (appointment_id,),
    ).fetchone()
    if appointment is None:
        abort(404)

    expected_status = request.form.get("expected_status", "")
    if not expected_status:
        return "Expected current appointment status is required.", 400
    if expected_status != appointment["status"]:
        return "Appointment status changed. Reload the calendar and try again.", 409

    new_status = request.form.get("new_status", "")
    if new_status not in APPOINTMENT_STATUS_TRANSITIONS.get(
        appointment["status"],
        (),
    ):
        return "Invalid appointment status transition.", 400

    update = database.execute(
        """
        UPDATE appointments
        SET status = ?
        WHERE id = ? AND status = ?
        """,
        (new_status, appointment_id, expected_status),
    )
    if update.rowcount != 1:
        database.rollback()
        return "Appointment status changed. Reload the calendar and try again.", 409

    database.commit()
    flash(f"Appointment status updated to {new_status}.", "success")
    return redirect(url_for("staff_calendar", date=appointment["date"]))
