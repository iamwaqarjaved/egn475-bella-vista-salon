# Bella Vista Salon — PythonAnywhere Deployment Log

**Assignment:** EGN 475 Week 8 Assignment 8.1

**Project option:** Option B — Appointment Booker

**Live application:** <https://iamwaqarjaved.pythonanywhere.com>

**Repository:** <https://github.com/iamwaqarjaved/egn475-bella-vista-salon>

The deployment date and live workflow test dates were not recorded. The source commit's Git metadata shows it was committed on **2026-12-10**; this is not asserted as the PythonAnywhere deployment date. Appointment dates below are scheduled dates, not test execution dates.

## 1. Deployment environment

- Hosting provider: PythonAnywhere, Beginner account.
- Python runtime: Python 3.13.1.
- The deployed release was identified as v0.3 in the supplied deployment context.
- Account-specific paths are shown with `<account>` to avoid publishing the hosting account identifier.

## 2. Repository and dependency setup

- Repository: <https://github.com/iamwaqarjaved/egn475-bella-vista-salon>
- Branch: `main`.
- Deployment source commit: `419b1252e2b2fa241e180823a3dd2cfaa35506b3`.
- The commit was committed on 2026-12-10 according to Git metadata.
- Repository directory: `/home/<account>/egn475-bella-vista-salon`.
- Virtual environment: `/home/<account>/.virtualenvs/egn475-venv`.
- Dependencies installed successfully.
- `pip check` reported no broken requirements.

## 3. WSGI and static configuration

- A PythonAnywhere WSGI file is configured for the application. Its exact path and contents are not recorded here.
- `SECRET_KEY` is held in the server-side WSGI configuration and is not committed to GitHub. The secret value is intentionally not included in this log.
- Static mapping: `/static/` points to the project's `static/` directory.

## 4. Database setup and seed data

- The SQLite database is located inside the Flask instance directory.
- Before initialization, it was inspected as a zero-byte file with no tables.
- The database was initialized successfully once.
- Post-initialization verification reported `integrity ok`, six services, four sample appointments, and one staff user.
- No staff credentials, password hashes, customer names, or contact details are included here.

## 5. Live client workflow

- The live home page and services page loaded successfully.
- All six seeded services were displayed.
- Client registration and login succeeded.
- Appointment **#5** was submitted for Facial on **December 16, 2026 at 10:00 AM**.

## 6. Live staff workflow

- Staff confirmed appointment **#5**.
- The client subsequently viewed appointment **#5** with status **Confirmed**.

## 7. Physical mobile / external tester verification

- An external tester used an actual iPhone to exercise the mobile workflow.
- The tester checked the mobile Services page, service details, booking review, and My Appointments.
- Appointment **#6** was submitted for Facial on **December 17, 2026 at 10:00 AM** and appeared with status **Pending**.
- No tester feedback text was supplied for this log. Add the tester's actual feedback here only after it has been recorded:

  > **External tester feedback:** `[Project owner: insert the tester's exact feedback here. Do not infer or paraphrase unrecorded feedback.]`

## 8. Errors encountered and resolutions

- A full pytest attempt on PythonAnywhere encountered missing database table errors and temporary-directory cleanup errors. **That run did not pass.**
- The exact error messages, traceback, run date, and confirmed root cause were not provided. The cause and any resolution are therefore **unconfirmed**; this log does not claim the errors were fixed.
- These test errors are separate from the successful live functional checks listed above. A working live workflow does not make the PythonAnywhere pytest run pass.
- A separate local full-suite result is recorded in [`ASSIGNMENT_7_2_AI_LOG.md`](../ASSIGNMENT_7_2_AI_LOG.md): **192 passed, 84 subtests passed**. That historical local result has no run date recorded here, is not the PythonAnywhere run, and is not evidence that the PythonAnywhere test environment passed.

## 9. Remaining limitations

- The PythonAnywhere pytest errors remain unresolved or unverified until the original output is reviewed and a fresh run is recorded.
- The deployment date and PythonAnywhere test execution date were not recorded.
- External tester feedback remains a placeholder pending the tester's actual recorded comments.
- The exact WSGI file path and server-side environment configuration are not reproduced here; secrets must remain private.
