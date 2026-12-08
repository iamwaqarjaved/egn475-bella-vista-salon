# Assignment 6.1 AI Log

## Stage 2 — User prompt (verbatim)

```text
# EGN 475 — Week 6 Assignment 6.1

# Stage 2: Client Registration, Login, Logout and Current User Loading
Repository: Bella Vista Salon
Baseline commit: 084a1e4
Roles: client and staff

## Objective
Implement the authentication lifecycle using the existing Stage 1 database foundation.

Implement:

1. Client registration.
2. Login.
3. Logout.
4. Current-user loading through Flask's before_request hook.
5. Authentication tests.
6. A maintained assignment AI log.
Do not implement staff-only decorators or protect existing staff routes in this stage. That belongs to Stage 3.

## 1. Registration
Add a registration route and template.

Requirements:

- Accept a username and password.
- Validate that the username is not blank.
- Validate that the password has at least eight characters.
- Hash the password with werkzeug.security.generate_password_hash().
- Insert the new account with role='client' explicitly.
- Never accept a role from the submitted form.
- Use parameterized SQL.
- Catch sqlite3.IntegrityError for duplicate usernames.
- Display a friendly message: "That username is taken."
- Do not expose database exception details to users.
- Redirect appropriately after successful registration.
- Do not automatically create staff accounts through registration.

## 2. Login
Add a login route and template.

Requirements:

- Retrieve users with a parameterized SQL query.
- Check the password using check_password_hash().
- Use one generic message for both an unknown username and an incorrect password.
- Do not reveal which part of the credentials was incorrect.
- On successful authentication:

- Call session.clear().
- Store session["user_id"].
- Redirect to an appropriate page.
- Do not store passwords or password hashes in the Flask session.
- Protect against unsafe open redirects; do not blindly trust a next URL from the query string.

## 3. Logout
Add a logout route.

Requirements:

- Call session.clear().
- Redirect to the home page.
- Use POST for logout if consistent with the existing application structure; do not introduce a state-changing GET endpoint.

## 4. Load the current user
Implement an app.before_request function.

Requirements:

- Read session.get("user_id").
- Set g.user = None when no authenticated user ID exists.
- Otherwise load the corresponding user from the users table using a parameterized query.
- If the user ID no longer exists, clear the invalid session and set g.user = None.
- Do not expose password_hash to templates. Either create a safe user representation without that field or ensure templates never receive it.

## 5. SECRET_KEY configuration
Align the Flask configuration with the assignment:

app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev")

Use "dev" only as the local development fallback.

Do not add or commit a real secret key.
Do not change deployment secrets or claim that production secret configuration is complete.

## 6. Templates and navigation
Add the login and registration templates using the existing Bella Vista Salon visual system.

Keep this stage limited to authentication entry points.

Do not redesign all navigation or expose staff links yet. Role-aware navigation belongs in a later stage.

Keep the existing Pico CSS inclusion and existing custom CSS behavior intact.

## 7. Tests
Add isolated tests for:

- Valid client registration.
- Password hash is stored rather than plaintext.
- Password hash verifies using check_password_hash().
- Registration rejects blank username.
- Registration rejects passwords shorter than eight characters.
- Duplicate username is handled without an exception page.
- Registration cannot create a staff account by submitting role='staff'.
- Successful login sets the user ID in session.
- Login clears existing session data before storing user ID.
- Incorrect password displays the generic error.
- Unknown username displays the same generic error.
- Logout clears the session.
- Anonymous requests have g.user = None.
- Authenticated requests load the correct user.
- An invalid or deleted user ID does not remain authenticated.
- Password hashes are not exposed to templates.
Use temporary test databases and the existing project test conventions.

Preserve all existing booking, service and appointment workflow behavior.

## 8. AI log
Create or update ASSIGNMENT_6_1_AI_LOG.md.

Record:

- The exact Copilot prompt used for this stage.
- What code Copilot generated.
- What was retained, changed or rejected.
- The reason for each decision.
Do not invent prompts or claim that a suggestion was rejected unless it actually happened.

## 9. Restrictions

- Do not modify the real instance/salon.sqlite.
- Do not run flask init-db.
- Do not run flask migrate-auth-schema against the live database.
- Do not create real staff credentials.
- Do not protect staff routes yet.
- Do not change appointment ownership queries yet.
- Do not modify appointment status transitions.
- Do not commit real secrets.
- Do not push.

## 10. Completion report
Before committing, report:

1. All changed files.
2. Registration and login behavior.
3. Session lifecycle.
4. Current-user loading behavior.
5. Tests actually executed and their results.
6. Confirmation that the real database was not modified.
7. Git diff summary.
8. Any outstanding issues.
Commit only when the targeted and full test suites pass and the changes are limited to Stage 2.

Commit message:

feat(auth): add client registration and login
```

## Implementation record

### Code generated

- Added registration and login routes, a POST-only logout route, a safe local-path redirect check, and current-user loading in `app.py`.
- Added client registration and login pages, a small auth stylesheet, and login/register links on the home page.
- Added isolated authentication tests and changed the documented Flask key from the previous Stage 1 name to `SECRET_KEY` with the requested development fallback.

### Retained, changed, and rejected

- **Retained:** Registration assigns `client` in the SQL statement; submitted roles are ignored. Passwords are hashed and checked using Werkzeug. Login clears the session before storing only the user ID. Logout clears the session and is POST-only. The request hook loads only `id`, `username`, and `role`.
- **Changed:** The requested `next` redirect is limited to same-site absolute paths; external, protocol-relative, and encoded protocol-relative destinations fall back to the home page. This preserves useful local redirects while preventing open redirects. Auth entry links were added to the home page rather than redesigning the existing global navigation or changing staff links.
- **Rejected:** No alternate Copilot code suggestion was produced and no suggestion was rejected.

## Validation record

- `.venv/bin/python -m unittest discover -s tests -p 'test_auth.py' -v`: 16 tests passed.
- `.venv/bin/python -m unittest discover -s tests -v`: 114 tests passed.
- Pylance syntax checks reported no errors in `app.py` or `tests/test_auth.py`.
- `git diff --check` passed.
- SHA-256 of `instance/salon.sqlite` was identical before and after the full test suite. No live database initialization, migration, or staff provisioning was run.
- No real staff credentials or secret keys were created or committed.

Staff-route protection and role-aware global navigation remain intentionally deferred to Stage 3.

## Stage 1 — User prompt (verbatim; documentation correction)

The Stage 1 prompt was omitted from the earlier log. This section records the original prompt supplied in the conversation.

```text
# EGN 475 — Week 6 Assignment 6.1

# Stage 1: Authentication Database and Staff Provisioning
Repository: Bella Vista Salon
Assignment: EGN 475 Week 6 — Assignment 6.1
Option: B
Roles: client, staff

## Objective
Implement the database foundation for authentication and secure staff-account provisioning.

Use the completed Stage 0 repository audit as the architectural baseline.

This stage is limited to database schema, staff seeding, and database-related tests. Do not implement registration, login, logout, session management, route decorators, or role-based navigation yet.

## 1. User schema
Inspect the existing schema before changing it.

The intended users table is:

- id: INTEGER PRIMARY KEY AUTOINCREMENT
- username: TEXT UNIQUE NOT NULL
- password_hash: TEXT NOT NULL
- role: TEXT NOT NULL CHECK (role IN ('client', 'staff'))
Add appropriate blank-value validation if consistent with the existing schema.

Do not introduce an admin role.

Do not create a duplicate users table.

## 2. Appointment ownership
Preserve the existing appointments.user_id column and its foreign key to users(id).

The column must remain nullable because the existing historical appointments are unowned.

Do not assign any existing appointments to an arbitrary user.

Do not remove or rename any existing appointment columns.

## 3. Staff account provisioning
Create a reusable staff-seeding function.

Requirements:

- Use werkzeug.security.generate_password_hash().
- Store only the resulting hash.
- Never store or log a plaintext password.
- Use STAFF_USERNAME and STAFF_PASSWORD environment variables for initial staff provisioning.
- Validate that both values exist and that the password meets the assignment's minimum eight-character requirement.
- Make the seeding operation idempotent.
- If the staff username already exists as a staff account, do not create another account or overwrite its password.
- If the username already belongs to a client account, return a clear error. Do not silently change the client's role.
- Never permit public registration or user input to create staff accounts; that will be implemented in a later stage.

## 4. Initialization and existing database support
The assignment requires a staff account to be created during flask init-db.

Implement staff seeding as part of the initialization workflow.

IMPORTANT: The current init-db command executes destructive SQL that drops and recreates tables.

Therefore:

- Validate required staff credentials before executing any destructive initialization.
- Do not execute flask init-db against the existing instance/salon.sqlite.
- Do not modify the existing live database during this stage.
- Add a separate safe, idempotent CLI command for creating the initial staff account in an already initialized database.
- Use the same staff-seeding function for both initialization and the separate command.
- If a migration is required to align an existing users table with the strict client/staff role constraint, implement it separately and test it against a disposable copy. Do not execute it against the real database.
Do not change existing service or appointment seed records unnecessarily.

## 5. Tests
Add focused tests using isolated temporary databases.

Verify:

1. Fresh schema creates the correct users table.
2. The role constraint accepts client and staff.
3. The role constraint rejects admin and other unsupported values.
4. Staff provisioning creates one staff account.
5. The stored password is a valid Werkzeug-generated hash.
6. The plaintext password is not stored.
7. Repeated staff provisioning does not create duplicate users.
8. An existing client username cannot be silently converted into staff.
9. Missing or invalid environment credentials are rejected.
10. Initialization validates credentials before destructive schema execution.
11. Existing appointment rows and nullable user_id behavior are preserved by any migration logic.
12. Foreign-key integrity remains valid after the tested operations.
Use the existing project test conventions and fixtures.

Do not introduce unnecessary dependencies.

## 6. Documentation
Update README.md with:

- The two supported roles.
- The required environment variables for initial staff provisioning.
- How to create a staff account safely in an existing initialized database.
- A clear warning that flask init-db is destructive and deletes existing application data.
- The distinction between a development secret and a real deployment secret.
Never include actual credentials in README.md.

## 7. Restrictions

- Do not implement login or registration yet.
- Do not modify appointment booking behavior.
- Do not modify appointment-history behavior.
- Do not change status-transition logic.
- Do not modify service administration logic.
- Do not run flask init-db against instance/salon.sqlite.
- Do not delete or replace instance/salon.sqlite.
- Do not commit any real secrets.
- Do not commit unless all Stage 1 tests pass.

## 8. Completion report
Before committing, report:

1. Every modified or added file.
2. The final users table schema.
3. The staff-seeding implementation.
4. How the existing database is protected.
5. Tests executed and their actual results.
6. Any migration limitations.
7. The exact Git diff summary.
If all tests pass and the working tree contains only intended Stage 1 changes, create one separate commit:

feat(auth): define role schema and hashed staff seed

Do not push until the completion report is reviewed.
```

## Stage 3 — User prompt (verbatim)

```text
# EGN 475 — Week 6 Assignment 6.1

# Stage 3: Login and Staff-Only Route Protection
Repository: Bella Vista Salon
Baseline commit: 2b4ecf1
Roles: client and staff

## Objective
Implement server-side authorization for existing application routes.

Use the Stage 0 audit and existing Stage 1/Stage 2 implementation as the baseline.

## 1. Create login_required
Implement a reusable login_required decorator.

Requirements:

- Use functools.wraps.
- Check g.user.
- Redirect anonymous users to the login page.
- Preserve the requested local destination using a safe next parameter.
- Do not allow external redirect destinations.
- Keep the decorator reusable across application routes.

## 2. Create staff_required
Implement a reusable staff_required decorator.

Requirements:

- Use functools.wraps.
- Check that g.user exists and has role == "staff".
- Return abort(403) when an authenticated user is not staff.
- Do not silently redirect an authenticated client to the home page.
- Do not use template navigation visibility as a substitute for authorization.
Use decorators in the order required by the assignment:
@login_required
@staff_required

Explain why the ordering matters in the AI log.

## 3. Protect existing routes
Apply the appropriate decorators to all routes identified in the Stage 0 audit.

Staff-only routes:

- /services/admin
- /admin/services/new
- /admin/services/<service_id>/edit
- POST /admin/services/<service_id>/delete
- /calendar
- POST /admin/appointments/<appointment_id>/status
Ensure every route that performs staff administration or status mutation is protected, including POST endpoints.

Do not accidentally leave an alternate route or HTTP method unprotected.

## 4. Client booking access
The booking workflow must require authentication.

For this stage, protect the booking routes using login_required.

Do not implement appointment ownership or alter appointment-history queries yet. That is Stage 4.

Do not introduce an accidental authorization bypass through review/confirmation routes.

If staff booking is not explicitly needed, restrict the booking workflow to clients with a separate client-role check only if it can be implemented cleanly without duplicating authorization logic. Explain the decision.

## 5. Custom 403 behavior
Add a user-friendly 403 page or error template if consistent with the existing application.

The page must return HTTP status 403, not 200.

It should explain that the user is not authorized to access the requested staff resource.

Keep the existing error handling behavior intact.

## 6. Tests
Add isolated tests for:

- Anonymous access to staff calendar redirects to login.
- Authenticated client access to staff calendar returns 403.
- Staff access to staff calendar succeeds.
- Anonymous access to services admin redirects to login.
- Authenticated client access to services admin returns 403.
- Staff can access services admin.
- Guest POST requests to staff mutation routes are rejected.
- Client POST requests to staff mutation routes return 403.
- Staff POST requests retain existing service and appointment behavior.
- Booking pages require authentication.
- The login redirect preserves a safe local next destination.
- No staff endpoint remains accessible to clients through an alternate route or method.
Preserve existing tests for service validation, deletion, appointment status transitions, stale-update checks, and booking validation.

Use temporary test databases and the existing project conventions.

## 7. Navigation
Update base.html with role-specific navigation only after server-side protections are implemented.

Requirements:

- Guests see public navigation and login/register links.
- Clients see client-appropriate navigation.
- Staff see staff-appropriate navigation.
- Do not expose staff administration links to clients.
- Remember that navigation is a user-experience control, not a security boundary.
Do not implement the Stage 4 appointment ownership changes.

## 8. AI log
Update ASSIGNMENT_6_1_AI_LOG.md.

Record the exact Stage 3 prompt, code generated, and actual decisions made.

Include the explanation for decorator order.

Record any genuine Copilot suggestion that you changed or rejected, if one occurs. Describe what Copilot actually proposed and why you changed or rejected it. Do not invent an example.

Do not remove the existing Stage 2 record.

The missing Stage 1 prompt should also be added to the AI log in a separate documentation correction using the original prompt supplied in the ChatGPT conversation. Do not reconstruct it from memory or describe a paraphrase as verbatim.

## 9. Restrictions

- Do not modify instance/salon.sqlite.
- Do not run flask init-db.
- Do not run flask migrate-auth-schema.
- Do not run staff provisioning against the live database.
- Do not implement appointment ownership queries.
- Do not modify booking data persistence.
- Do not change appointment status transitions.
- Do not commit real secrets.
- Do not push.

## 10. Completion report
Before committing, provide:

1. All changed files.
2. The exact routes protected and their access requirements.
3. Decorator implementations and ordering.
4. 403 behavior.
5. Role-based navigation changes.
6. Actual targeted and full test results.
7. Confirmation that the live database was not modified.
8. AI log changes.
9. Git diff summary.
10. Any outstanding issues.
Commit only when the targeted and full test suites pass and the changes are limited to Stage 3.

Commit message:

feat(auth): protect staff workflows by role
```

## Stage 3 — Implementation record

### Code generated

- Added reusable `login_required` and role checks using `functools.wraps`. `staff_required` checks for the staff role, and `client_required` uses the same shared role-check helper for the client-only booking workflow.
- Protected all staff administration and appointment-status routes, both booking review methods, appointment history, and POST logout.
- Added a custom HTTP 403 template and conditional messages for staff-only resources versus client-only booking.
- Updated global navigation and the home page so guests, clients, and staff see the appropriate links and logout is a POST form.
- Added isolated authorization tests and updated existing workflow tests to establish temporary client/staff sessions.

### Retained, changed, and rejected

- **Retained:** Existing service validation, deletion/edit behavior, appointment status transitions and persistence remain unchanged. No appointment ownership query or booking persistence changes were made.
- **Changed:** Booking was restricted to client accounts via `client_required`, because staff booking is not required by the assignment and the shared role-check helper avoids duplicating the authorization check. Appointment history and logout require a login. Tests now set up temporary role users to preserve coverage of the original workflows after their access requirements changed.
- **Decorator order:** Staff routes use `@login_required` above `@staff_required`. Python applies the inner staff decorator first, then wraps it with the login decorator, so anonymous users are redirected to login while authenticated clients reach the staff check and receive HTTP 403.
- **Rejected:** No alternate Copilot suggestion was produced and no suggestion was rejected.

### Validation record

- `.venv/bin/python -m unittest discover -s tests -p 'test_authorization.py' -v`: 11 tests passed.
- `.venv/bin/python -m unittest discover -s tests -p 'test_appointment_*.py' -v`: 43 tests passed.
- `.venv/bin/python -m unittest discover -s tests -p 'test_service_*.py' -v`: 43 tests passed.
- `.venv/bin/python -m unittest discover -s tests -v`: 125 tests passed.
- Pylance syntax checks found no syntax errors in `app.py` or the changed Python test files; `git diff --check` passed.
- The live database SHA-256 remained `e9c977013ffa497e6d591c03ff6384c66c47feee2ccda6d7262d7536f670af86`, matching the Stage 2 baseline. No init, migration, or staff-provisioning command was run against the live database.
