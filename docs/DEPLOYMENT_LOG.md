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

## 10. Demo Account and End-to-End Verification

- **Verification date:** December 15, 2026
- **Performed by:** Project owner, manually on the live application.

### Demo accounts

- Client demo username: `bella-vista-demo-client`. Registration and login succeeded on the live website. This is a test-only demonstration account.
- Staff demo username: `bella-vista-staff`. The account was already provisioned on PythonAnywhere, and staff login succeeded. Its password is a dedicated test-only password.
- Both demo passwords are shared privately with the instructor and are intentionally omitted from this public log.

### Appointment workflow

The project owner completed and verified this workflow on the live application:

1. Registered and signed in as the client demo account.
2. Created appointment **#8** for **Haircut** on **December 22, 2026 at 10:00 AM**, with a **45-minute** duration. Its initial status was **Pending**.
3. Signed out of the client account and signed in as the staff demo account.
4. Opened Staff Calendar, located the Demo Client appointment, and changed its status to **Confirmed**.
5. Signed out of the staff account, signed back in as the client demo account, and verified appointment **#8** displayed **Confirmed** in My Appointments.

**Result:** Client registration and authentication, appointment creation, staff authorization and status management, and client-side status synchronization were manually verified. These were live functional checks, not a pytest run.

### Attribution and deployment state

- The project owner performed the account, browser, and appointment actions. Copilot assisted with documenting owner-reported results; it did not deploy the application, log in, or conduct the live tests.
- The deployed application source remains commit `419b125` (v0.3). The latest GitHub documentation commit is `25f7d32` and contains documentation changes only. No redeployment after that documentation commit is claimed.
- The PythonAnywhere pytest failures and the historical local test result recorded in Section 8 are unchanged. The live workflow result above does not resolve or replace either test result.

### Screenshot evidence status

The project owner supplied new genuine screenshots using synthetic demonstration appointment data:

- `my-appointments.png` shows appointment **#8** for Haircut on December 22, 2026 at 10:00 AM, with a 45-minute duration and **Confirmed** status.
- `staff-calendar.png` shows the matching Demo Client appointment in the staff calendar as **Confirmed**.
- `my-appointments-pending.png` shows appointment **#8** before staff confirmation, with **Pending** status.

At the initial screenshot review, the README displayed only the confirmed client and staff views; the services and booking-review images were withheld because the former shows browser-profile UI and the latter contains details from an earlier live booking. The project owner subsequently requested that the README use all four core screenshot paths. The README now renders `services.png`, `booking-form.png`, `my-appointments.png`, and `staff-calendar.png`; the screenshots were not edited. The supplementary `my-appointments-pending.png` image is not included in the gallery. The confirmed and pending appointment screenshots are owner-supplied evidence using synthetic demonstration appointment data. This documentation update does not change the manually performed workflow or test history recorded above.

## 11. Appointment-overlap prevention deployment and live verification

- **Deployment and verification date:** December 16, 2026.
- **Repository:** `iamwaqarjaved/egn475-bella-vista-salon`.
- **Branch:** `main`.
- **Deployed commit:** `2d779ea`.
- **Feature:** Server-side, duration-aware appointment-overlap prevention during booking submission.

The project owner manually tested the deployed feature on the live PythonAnywhere application:

1. Existing appointment **#8** was a **Haircut** scheduled for **December 22, 2026 at 10:00 AM**, with a **45-minute** duration and **Confirmed** status.
2. The owner attempted to submit another Haircut booking for **December 22 at 10:30 AM**. The requested interval overlapped appointment #8.
3. The application rejected the booking and displayed: **"This time overlaps an existing appointment. Please choose another time."**
4. The client My Appointments page continued to show appointment **#8** as **Confirmed**, and no duplicate appointment was created.

**Result:** The overlap-conflict path was manually verified on the live application by the project owner. This was a live manual check, not a pytest run. The local automated results reported during implementation are documented separately in [`W8A2_AI_LOG.md`](W8A2_AI_LOG.md); they are not PythonAnywhere test results. The historical PythonAnywhere pytest failure in Section 8 remains unchanged and is not resolved by this manual test.

No production concurrency stress test, live back-to-back booking, or additional live appointment status-transition scenarios were performed as part of this verification.
