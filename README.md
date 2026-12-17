# Bella Vista Salon

A Flask appointment-booking prototype where clients request salon appointments and staff manage services and appointment status.

**Live application:** <https://iamwaqarjaved.pythonanywhere.com/>

**GitHub repository:** <https://github.com/iamwaqarjaved/egn475-bella-vista-salon>

## Project option and users

This project is **EGN 475 Week 8 Assignment 8.1, Option B: Appointment Booker**. Its primary users are salon clients and salon staff.

## Problem

Appointment requests handled manually can be difficult to track and coordinate. This prototype gives clients a place to browse services and submit appointment requests, while staff can review the schedule and manage requests.

## Features

- Browse active salon services, descriptions, durations, and prices.
- Register as a client, sign in, and sign out. Public registration creates client accounts; staff accounts are provisioned separately.
- Request an appointment by selecting a service, preferred date and time, and contact details, then review and submit the request.
- During booking submission, the server prevents overlapping appointments using the selected service's duration. Pending and Confirmed appointments reserve their time; Canceled and Completed appointments do not block a time. Back-to-back appointments are permitted.
- View a client’s own appointment history and status.
- Let staff view the daily calendar and move appointments through supported statuses: Pending, Confirmed, Completed, or Canceled.
- Let staff create, edit, and manage salon services.

Appointment times are requests for staff review; the app does not provide a live availability calendar or real-time visual slot selection. The project does not process payments or send appointment notifications.

## Screenshots

![Salon service catalog showing service descriptions, durations, and prices](docs/screenshots/services.png)

![Appointment review showing the selected service and appointment details before submission](docs/screenshots/booking-form.png)

![Client My Appointments showing appointment 8 for Haircut as Confirmed](docs/screenshots/my-appointments.png)

![Staff Calendar showing the Demo Client Haircut appointment as Confirmed](docs/screenshots/staff-calendar.png)

The client and staff screenshots document the confirmed appointment #8 workflow. The supplementary `my-appointments-pending.png` capture is not included in this gallery.

## Local setup

### Python environments

- **Local development:** Python 3.12.10.
- **PythonAnywhere deployment:** Python 3.13.1.

The commands below assume macOS/Linux, Bash, and Python 3.12.10. Run them from the repository root.

```bash
git clone https://github.com/iamwaqarjaved/egn475-bella-vista-salon.git
cd egn475-bella-vista-salon
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Set a private session-signing key. The application requires `SECRET_KEY` and deliberately has no development-key fallback:

```bash
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
```

Set the staff account credentials for the fresh local database. Use a test-only username and enter a private password when prompted; staff passwords must be at least eight characters.

```bash
export STAFF_USERNAME="local-test-staff"
read -r -s -p "Test-only staff password: " STAFF_PASSWORD
printf '\n'
export STAFF_PASSWORD
```

Before initializing, confirm this is a fresh, disposable local database. The default database is `<Flask instance folder>/salon.sqlite` (normally `instance/salon.sqlite`); the application creates the instance directory automatically. `BELLA_VISTA_DATABASE` can optionally override the database path.

```bash
python -m flask --app app init-db
unset STAFF_PASSWORD STAFF_USERNAME
python -m flask --app app run
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). Keep `SECRET_KEY` set while the app runs. Use a stable, private value in a deployment so sessions remain valid across restarts. Never commit or publish it.

**Important:** `init-db` drops and recreates the users, services, and appointments tables. Run it only against a fresh database. For an existing database, use `python -m flask --app app seed-staff` to add the separately provisioned staff account; do not use `init-db` to reset production data.

Run the test suite locally with:

```bash
python -m pytest -v
```

## Demo accounts

These are test-only demonstration accounts. Usernames may be shared publicly; both dedicated demo passwords are provided privately to the instructor and are not published in this repository.

| Role | Username | Password |
|---|---|---|
| Client demo | `bella-vista-demo-client` | Provided privately to the instructor |
| Staff demo | `bella-vista-staff` | Provided privately to the instructor |

Client accounts can be created through the registration page. Staff accounts cannot be created through public registration; provision local staff accounts using `STAFF_USERNAME` and `STAFF_PASSWORD` with `seed-staff` for an existing local database, or during `init-db` for a fresh local database. Never reuse personal or production passwords.

## Technology

- Python and Flask
- SQLite
- Jinja templates, HTML, and project CSS
- Pico CSS, loaded from jsDelivr
- pytest

## How GitHub Copilot was used

GitHub Copilot Chat assisted during iterative project development with Flask implementation, template and validation work, test writing, and review of user stories and UI behavior. The developer reviewed the suggestions and kept or adjusted them based on project requirements and test results. The project owner manually performed the PythonAnywhere deployment and live account and appointment workflow checks; Copilot assisted with documenting those owner-reported results, not with executing them. See [the Week 8 AI usage log](docs/W8A1_AI_LOG.md).

## Known limitations

- Appointment times are requested by clients and reviewed by staff; there is no live availability calendar or real-time visual slot selection.
- Appointment confirmation and status updates are manual staff actions.
- Online payments, email/SMS reminders, native mobile apps, loyalty features, payroll, and third-party calendar integrations are not implemented.

## Future improvements

- Add a live availability calendar and real-time visual slot selection.
- Add secure backup/migration guidance and deployment documentation.
- Consider notifications, payment processing, or calendar integrations only if they become approved project requirements.

**Author:** Waqar Javed  
**Course:** EGN 475 – Software Prototyping
