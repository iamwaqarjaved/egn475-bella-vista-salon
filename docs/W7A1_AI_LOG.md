# EGN 475 — Week 7 Assignment 7.1 AI Log

Prompt entries in this decision record are summaries of the user instructions,
not verbatim quotations.

| Stage | Prompt/task summary | Copilot-generated output | Decision (kept, changed, or rejected) | Reason for the decision |
|---|---|---|---|---|
| Stage 1: pytest setup | **Prompt summary:** Install and configure pytest; add reusable Flask test fixtures using a fresh temporary SQLite database, hashed test-only client and staff accounts, and a login helper; write only the initial home-page status test; preserve existing tests and avoid the production database. | Installed pytest and froze the environment requirements. Added `pytest.ini`, `tests/conftest.py` with the temporary database app/client fixtures and login helper, and `test_home_page_returns_200` in `tests/test_app.py`. | **Kept.** | The fixture initializes `schema.sql` only after pointing the real Flask app at `tmp_path/test.sqlite`; account passwords are hashed and the original app configuration is restored. This met the requested isolation while preserving existing unittest discovery. |
| Stage 1 remediation | **Prompt summary:** Remove only the five brittle assertions requiring exactly seven services; retain before/after database checks, integrity and foreign-key checks, appointment counts, and service-record assertions. Do not change app behavior or database records. | Removed the five fixed service-count assertions from the appointment persistence, appointment status, service creation, service deletion, and service edit tests. Renamed the service-edit test to `test_original_database_is_unchanged`. | **Kept.** | The local original database had eight services, so the exact-seven assertions were stale. Existing snapshot/count comparisons and other integrity checks remain; the tests continue to check that the original database is unchanged without assuming its service count. |
| Stage 2: happy-path tests | **Prompt summary:** Add four tests in `tests/test_app.py`: active services page, authenticated client appointment creation and persistence, successful redirect to `/appointments`, and staff calendar access. Reuse existing fixtures and login helper; use actual routes and fields, future dates, unique test emails, and no production or participant databases. | Added `test_services_page_returns_200`, `test_client_can_create_appointment_and_save_it`, `test_successful_booking_redirects_to_appointments`, and `test_staff_can_open_staff_calendar`. The persistence test follows the redirect to check the success flash and queries the fixture-selected database for the saved appointment and client user ID. | **Kept.** The suggested test names and behaviors were used. No alternative implementation or suggestion was generated or rejected. | Source inspection confirmed `/book/review`, the form fields `service_id`, `appointment_date`, `appointment_time`, `client_name`, `client_email`, and `client_phone`, and the `/appointments` redirect. The tests use schema service ID `1` (Haircut), dynamically future-dated appointments, distinct test emails, and the existing fixtures. |

## Validation history

- **Stage 1, before remediation:** pytest collected 173 tests; 168 passed and
  five failed on the exact-seven-service assumptions (69 subtests passed).
  Unittest discovery ran 172 tests and had the same five failures.
- **Stage 1, after remediation:** pytest reported 173 passed and 69 subtests
  passed; unittest discovery ran 172 tests successfully.
- **Stage 2:** pytest reported 177 passed and 69 subtests passed; unittest
  discovery ran 172 tests successfully. No tests were skipped.
- The production database SHA-256 before and after Stage 2 was unchanged:
  `a1f304faad46c0132d0605247adac835cd68a91afd8c382d3899c669def005f0`.
- `git diff --check` passed after Stage 2.
