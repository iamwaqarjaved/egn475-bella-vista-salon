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

## Stage 4 — User prompt (verbatim)

```text
# EGN 475 — Week 6 Assignment 6.1

# Stage 4: Enforce Client Appointment Ownership
Repository: Bella Vista Salon
Baseline commit: 1e4180d
Roles: client and staff

## Objective
Implement appointment ownership using the authenticated user identity.

The application must ensure that clients can see only their own appointments, while staff retain access to all appointments, including historical records with NULL user_id.

Use the Stage 0 audit and completed Stages 1–3 as the baseline.

## 1. Persist ownership when booking
Inspect the existing appointment creation route and booking workflow.

Requirements:

- Every new appointment must store the authenticated client's ID in appointments.user_id.
- Obtain the ID exclusively from g.user["id"].
- Never trust a user_id supplied through the form, query string, or URL.
- Use a parameterized SQL INSERT.
- Preserve all existing booking validation.
- Preserve appointment reference-number generation and display.
- Preserve service selection, contact details, appointment date/time, requested appointment time messaging, and status defaults.
- Do not change the appointment status-transition workflow.
- Do not permit staff accounts to book appointments; Stage 3 already restricts booking to clients.

## 2. Enforce appointment-history ownership
Inspect the existing /appointments route and its SQL query.

Implement role-dependent behavior:

For clients:

- Retrieve only rows where appointments.user_id = g.user["id"].
- Use a parameterized query.
- Never accept a user ID from request parameters.
- A client must not be able to view another client's appointments by manipulating a URL or query string.
For staff:

- Retrieve all appointments.
- Include appointments whose user_id is NULL.
- Preserve access to historical records that existed before authentication was introduced.
Staff may see all appointments; clients must see only their own.

## 3. Remove contact-based history lookup
The existing history workflow uses a contact query parameter to find appointments.

Replace that mechanism with authenticated ownership.

Requirements:

- Remove the contact-based appointment lookup from the history route.
- Remove the corresponding search form from appointments.html.
- Remove obsolete contact lookup variables and logic.
- After a successful booking, redirect to the authenticated appointment-history page without a contact parameter.
- Keep appointment contact details in the database because staff still need them for communication.
- Do not delete or modify historical contact data.

## 4. Preserve historical records
The existing live database contains eight appointments with user_id NULL.

Requirements:

- Do not assign any existing appointment to an account.
- Do not infer ownership from email, phone, customer name, or other contact fields.
- Keep user_id nullable.
- Do not modify the users or appointments schema unnecessarily.
- Do not run a database migration or initialization command against the live database.
- Staff must continue to see the unowned historical appointments.

## 5. Tests
Add or update isolated tests using temporary databases.

Required tests:

1. A new authenticated client booking stores that client's user_id.
2. Submitted user_id values cannot override the authenticated user ID.
3. Client A sees their own appointments.
4. Client A cannot see Client B's appointments.
5. Client B sees their own appointments.
6. Staff can see appointments belonging to Client A.
7. Staff can see appointments belonging to Client B.
8. Staff can see historical appointments with user_id NULL.
9. Clients cannot see historical appointments with user_id NULL.
10. The contact-based history lookup no longer works as an ownership mechanism.
11. Booking redirects to the authenticated appointment-history page.
12. Existing appointment reference numbers remain correct.
13. Existing appointment status transitions and stale-update checks still work.
14. Staff calendar continues to display all relevant appointments.
15. Existing booking validation remains intact.
16. Unauthorized users cannot create appointments through an unprotected route.
Test cross-client isolation explicitly. Do not merely test that the history page loads successfully.

## 6. AI log and design review
Update ASSIGNMENT_6_1_AI_LOG.md.

Record:

- The exact Stage 4 prompt.
- The code Copilot generated.
- What was retained, changed, or rejected.
- The reasoning behind actual design decisions.
- Any genuine Copilot suggestion that was changed or rejected, if one occurs.
A useful design question to assess is whether any compatibility fallback to contact-based history lookup should remain. Do not retain such a fallback if it allows clients to access records without ownership verification.

Do not claim that a suggestion was rejected unless Copilot actually made that suggestion and the implementation was changed accordingly.

Preserve all existing Stage 1, Stage 2, and Stage 3 AI log entries.

## 7. Restrictions

- Do not modify instance/salon.sqlite.
- Do not run flask init-db.
- Do not run flask migrate-auth-schema.
- Do not run staff provisioning against the live database.
- Do not assign ownership to historical appointments.
- Do not change service administration behavior.
- Do not change appointment status-transition logic.
- Do not modify the users table.
- Do not commit real credentials or secret keys.
- Do not push.

## 8. Completion report
Before committing, report:

1. All changed files.
2. The exact appointment INSERT and ownership query behavior.
3. How client-to-client data isolation is enforced.
4. How staff access to historical unowned records is preserved.
5. How the contact lookup was removed.
6. Actual targeted and full test results.
7. Confirmation that the live database was not modified.
8. AI log changes.
9. Git diff summary.
10. Outstanding issues.
Commit only when targeted and full tests pass and the changes are limited to Stage 4.

Commit message:

feat(appointments): enforce client appointment ownership
```

## Stage 4 — Implementation record

### Code generated

- Booking now inserts `appointments.user_id` from `g.user["id"]` using a parameterized value; submitted user IDs are not read by the route.
- Appointment history applies a parameterized `a.user_id = ?` filter for non-staff users. Staff history has no ownership filter, so it includes client-owned rows and historical rows with NULL user IDs.
- Removed contact-based history selection, its template form and lookup variables, and the contact-bearing post-booking redirect. The contact fields remain in appointment storage and in staff calendar data.
- Added isolated cross-client, unowned-history, forged-user-ID, unauthorized-booking, staff-history, and staff-calendar tests; adjusted existing status/history tests to use owned test rows.

### Retained, changed, and rejected

- **Retained:** Existing booking validation, service selection, requested-time messaging, contact data storage, reference generation/display, status defaults, and appointment status-transition logic. The nullable ownership schema and historical rows were left untouched.
- **Changed:** History is selected by the authenticated user rather than email or phone. Staff history omits the ownership condition; client requests always use the authenticated ID, never a request parameter. The `contact` query parameter has no effect, and no contact-based compatibility fallback remains because it would bypass ownership.
- **Design decision:** Contact lookup is not retained as a fallback. Staff communication contact data remains stored and available through the existing staff calendar. A shared history query uses a fixed SQL fragment selected by the authenticated role and a parameterized client ID; no user-controlled SQL or ownership value is used.
- **Copilot suggestions:** No separate implementation suggestion was changed or rejected.

### Validation record

- `.venv/bin/python -m unittest discover -s tests -p 'test_appointment_*.py' -v`: 47 tests passed.
- `.venv/bin/python -m unittest discover -s tests -v`: 129 tests passed.
- Pylance found no syntax errors in `app.py` or the two changed appointment test modules; `git diff --check` passed.
- The live database SHA-256 remained `e9c977013ffa497e6d591c03ff6384c66c47feee2ccda6d7262d7536f670af86`, matching the Stage 3 baseline. No init, migration, or provisioning command was run against it.

## Stage 5 — User prompt (verbatim)

```text
# EGN 475 — Week 6 Assignment 6.1

# Stage 5: Custom 404, Pico CSS Consistency and Responsive Polish
Repository: Bella Vista Salon
Baseline commit: 5113352
Roles: client and staff

## Objective
Complete the remaining interface and error-handling requirements for Assignment 6.1.

Inspect the current implementation before making changes.

## 1. Custom 404 page
Implement a custom Flask 404 error handler.

Requirements:

- Use @app.errorhandler(404).
- Render a dedicated 404 template.
- Return HTTP status code 404 explicitly.
- Extend the existing base.html.
- Provide a helpful message and a link to return home.
- Do not convert other HTTP error responses into 404.
- Do not change the existing custom 403 handler.
- Verify the page works for guests, clients, and staff.

## 2. Pico CSS consistency
Inspect base.html and all relevant templates.

The application already includes Pico CSS v2 through jsDelivr.

Requirements:

- Preserve the existing Pico CSS integration.
- Do not add a duplicate Pico CSS stylesheet.
- Preserve the existing <main class="container"> wrapper.
- Keep existing custom theme variables and styling.
- Check login, registration, 403, appointment history, booking, staff calendar, services admin, and error pages.
- Ensure forms, labels, buttons, tables, headings, and navigation remain readable and consistent.
- Avoid unnecessary redesign or changes to the established Bella Vista Salon visual identity.

## 3. Responsive behavior
Inspect existing stylesheets for:

- Horizontal page overflow.
- Tables exceeding narrow viewport width.
- Navigation wrapping or clipping.
- Forms wider than the screen.
- Buttons and links that are difficult to use on mobile.
- Cards or content that overflow their containers.
Make only necessary responsive corrections.

Where tables require it, use an appropriate horizontally scrollable wrapper without changing the table's data or functionality.

Do not invent or claim actual mobile screenshot testing. Report what was inspected programmatically and what requires manual browser verification.

## 4. Actual implementation decision record
Before implementing the 404 handler, consider at least two valid implementation approaches and explain the trade-offs.

Use the approach that best fits the existing Flask architecture.

Record the actual alternatives Copilot proposed, the selected approach, and why the alternative was not used.

This must be a genuine design decision. Do not invent an alternative or claim a suggestion was rejected unless Copilot actually proposed it.

Preserve the original AI log content and add the Stage 5 prompt and implementation record.

## 5. Tests
Add focused tests for:

1. Unknown URL returns HTTP 404.
2. Custom 404 content is rendered.
3. The 404 response extends the shared application layout.
4. Guest receives the custom 404.
5. Client receives the custom 404.
6. Staff receives the custom 404.
7. Existing 403 response remains HTTP 403.
8. Public routes remain accessible.
9. Authenticated booking and appointment-history routes remain functional.
10. Role-specific navigation remains correct.
11. Existing appointment, service and authentication tests continue passing.
Use isolated temporary databases where needed.

## 6. Manual visual verification checklist
Provide a checklist for manually inspecting these pages in a phone-sized browser viewport:

- Home
- Services
- Registration
- Login
- Booking
- Appointment review/confirmation
- My Appointments
- Staff Calendar
- Services Administration
- 403
- 404
Do not claim these manual checks were completed unless actual browser inspection occurred.

## 7. Restrictions

- Do not modify instance/salon.sqlite.
- Do not run flask init-db.
- Do not run flask migrate-auth-schema.
- Do not run staff provisioning against the live database.
- Do not modify appointment ownership logic.
- Do not change appointment status-transition behavior.
- Do not weaken any route authorization.
- Do not commit secrets or credentials.
- Do not push.

## 8. Completion report
Before committing, report:

1. All changed files.
2. 404 implementation and actual HTTP response.
3. Confirmation that 403 behavior is unchanged.
4. Pico CSS integration and responsive changes.
5. Actual test results.
6. Manual checks still requiring screenshots.
7. AI log updates, including the genuine design alternative if produced.
8. Live database integrity confirmation.
9. Git diff summary.
10. Remaining issues.
Commit only after targeted and full tests pass and changes are limited to Stage 5.

Commit message:

feat(ui): add custom 404 and responsive polish
```

## Stage 5 — Implementation record

### 404 implementation alternatives considered

Copilot evaluated two valid approaches:

1. A dedicated `@app.errorhandler(404)` that renders a 404 template and returns status 404 explicitly.
2. A generic `HTTPException` handler that checks the exception code, renders the custom page only for 404, and passes all other HTTP exceptions through with their original status.

The dedicated 404 handler was selected because it matches the existing dedicated 403 handler, directly satisfies the required Flask architecture, and affects only 404 responses. The generic handler was not used because it broadens error handling unnecessarily and creates more opportunity to alter the existing 400, 403, or 405 behavior.

### Code generated

- Added the dedicated error handler and a `base.html`-extending 404 template with a helpful message and home link.
- Added isolated error-page tests covering all three user states, shared layout/Pico inclusion, access behavior, and preservation of non-404 status codes.
- Moved the existing mobile navigation wrapping rules from the services-admin stylesheet into the shared base styles so the same responsive navigation applies across pages.

### Retained, changed, and rejected

- **Retained:** The existing Pico CSS v2 CDN include, the single shared `main.container`, custom theme variables, established salon styling, and custom 403 handler. No duplicate Pico stylesheet was added.
- **Changed:** At phone widths, the shared navigation wraps rather than relying on a page-specific services-admin stylesheet. Existing appointment, calendar, and administration tables remain inside horizontally scrollable wrappers; existing form/card responsive rules were inspected and retained.
- **Rejected:** No compatibility or generic exception-handler code was implemented. The generic `HTTPException` approach above was evaluated but not selected for the narrower 404-specific approach. No unrelated code suggestion was changed.

### Responsive inspection and manual verification

Programmatic inspection covered the rendered page layouts and Pico stylesheet count, the shared container, responsive CSS rules, form and card widths, and horizontally scrollable appointment/calendar/administration tables. No phone-sized browser screenshot or manual browser inspection was performed.

Manual phone-viewport checklist still to complete:

- [ ] Home
- [ ] Services
- [ ] Registration
- [ ] Login
- [ ] Booking
- [ ] Appointment review/confirmation
- [ ] My Appointments
- [ ] Staff Calendar
- [ ] Services Administration
- [ ] 403
- [ ] 404

### Validation record

- `.venv/bin/python -m unittest discover -s tests -p 'test_error_pages.py' -v`: 8 tests passed.
- `.venv/bin/python -m unittest discover -s tests -v`: 137 tests passed.
- Pylance found no syntax errors in `app.py` or `tests/test_error_pages.py`; responsive and page-layout checks ran as part of the test suite.
- `git diff --check` passed. The live database SHA-256 remained `e9c977013ffa497e6d591c03ff6384c66c47feee2ccda6d7262d7536f670af86`, matching the Stage 4 baseline. No init, migration, or provisioning command was run.

## Mobile navigation correction — User prompt (verbatim)

```text
Correct the mobile navigation in the Bella Vista Salon Flask application.

The latest phone-sized browser screenshot shows that the navigation is compressed: the brand wraps into multiple lines, navigation labels break awkwardly, and the logout button is too narrow.

Inspect templates/base.html and the existing shared CSS before modifying anything.

Requirements:

1. At phone widths, place the brand on its own readable row.
2. Place navigation links below it in a centered, wrapping layout.
3. Prevent individual words in navigation labels from breaking unnecessarily.
4. Keep the logout button readable and appropriately sized.
5. Preserve the desktop navigation appearance.
6. Support both client and staff navigation, including their different number of links.
7. Preserve Pico CSS and existing theme colors.
8. Do not modify route logic, authorization, appointment ownership, or database code.
9. Add or update responsive tests where appropriate.
10. Record the exact prompt and actual implementation decisions in ASSIGNMENT_6_1_AI_LOG.md.
Do not claim visual verification without checking the result in a phone-sized browser.

Run the relevant tests and full test suite. Do not modify the live database.

Commit only if all tests pass:

fix(ui): improve mobile navigation layout
```

## Mobile navigation correction — Implementation record

- **Inspected:** Shared navigation markup and its existing `@media (max-width: 600px)` rules in `templates/base.html`; no shared external navigation stylesheet exists.
- **Changed:** At phone widths only, the nav stacks vertically; the brand occupies a centered, full-width row; the role-dependent nav row centers and wraps its list items. Navigation items and links use no-wrap behavior so words remain together. Logout has a minimum width, adequate padding, and vertically centered form alignment.
- **Preserved:** Desktop rules and markup behavior, route destinations, role authorization, Pico CSS inclusion, and the existing theme colors. No application or database logic was changed.
- **Responsive test:** Updated role-navigation assertions and added a test that checks the shared mobile CSS contract for stacked rows, centered wrapping, no-break labels, and logout sizing.
- **Visual verification:** Used an isolated temporary database and browser screenshots at a 390px viewport for guest, client, and staff navigation. Also checked staff navigation at 320px: document width remained 320px, brand text occupied one line, labels remained intact, and the logout button measured 88px wide. No live database was used by the browser session.
- **Alternatives:** Kept the existing shared navigation structure and scoped adjustments to its mobile media query rather than restructuring desktop navigation or introducing a separate stylesheet; this limits impact to the reported phone-width issue.

### Validation record

The first full run executed 139 tests and failed three assertions that assumed the copied local database contained zero users. Updated those test checks to use the copied database's actual starting user count and retain the seven-service assertion; no application/database code was changed.

- Focused run: `.venv/bin/python -m unittest tests.test_error_pages tests.test_appointment_persistence tests.test_service_creation tests.test_service_edit -v` — 72 tests passed.
- Full run: `.venv/bin/python -m unittest discover -s tests -v` — 139 tests passed.
- `git diff --check` passed. The test fixtures copy the local DB to temporary databases; a read-only check after the runs found 3 users, 7 services, and 9 appointments in `instance/salon.sqlite`. No database initialization, migration, provisioning, or write command was run for this task.

## Brand and navigation polish — User prompt (verbatim)

```text
can you analysis this snap app logo and navigation, needs professional look. Please make it.
```

## Brand and navigation polish — Implementation record

- **Screenshot analysis:** The header used a plain text brand that broke into three lines, staff navigation labels wrapped at word boundaries, and the logout control became too narrow. The rendered CSS viewport was 752px.
- **Changed:** Replaced the text-only brand with a compact BV monogram and Bella Vista / Salon wordmark; added balanced navigation spacing, a primary action for Register / Book / New Service, and a readable pill-style logout control. Desktop keeps the brand and navigation on one row; widths at or below 900px place the brand above centered, wrapping links. Small-screen spacing tightens while labels remain intact.
- **Preserved:** Pico CSS, existing green/cream theme, all role-specific links, route logic, and authorization.
- **Responsive verification:** Used an isolated temporary database and browser preview. Staff navigation was checked at 1280px (single row), 752px (centered two-row wrap), 390px, and 320px. Document width matched each viewport, the wordmark stayed on one line, and logout remained at least 88px wide on phone widths. The temporary server did not use the live database.
- **Regression coverage:** Updated shared-layout tests to verify the logo/wordmark for guest, client, and staff, and the desktop/tablet responsive CSS contract.

### Validation record

- Focused run: `.venv/bin/python -m unittest tests.test_error_pages -v` — 10 tests passed.
- Full run: `.venv/bin/python -m unittest discover -s tests -v` — 139 tests passed.
- Browser preview: checked staff navigation at 1280px, 752px, 390px, and 320px. Desktop stayed in a single row; narrower widths stacked the wordmark above centered links; document width matched viewport at each size and the logout control measured 88px wide at 390px and 320px. Captured a browser screenshot at 752px.
- `git diff --check` passed. The preview used a temporary database and test-only staff account; no live database write or provisioning command was run.

## Service administration responsiveness — User prompt (verbatim)

```text
Make two targeted mobile responsiveness corrections in Bella Vista Salon.

1. Add New Service form:

- At phone-sized widths, change the two-column form grid to a single-column layout.
- Keep every label and input readable and full-width.
- Preserve the existing two-column desktop layout.
2. Services Administration table:

- Prevent table columns from shrinking excessively on mobile.
- Give the table an appropriate minimum width.
- Retain horizontal scrolling on its existing wrapper.
- Preserve all columns, data, and existing actions.
Preserve the redesigned shared navigation, Pico CSS, colors, desktop styling, and all application functionality.

Do not change Python routes, authentication, authorization, appointment ownership, or database code.

Add or update responsive tests if the existing test structure supports them. Run the full test suite, check git diff, and update ASSIGNMENT_6_1_AI_LOG.md with the actual prompt and implementation decisions.

Do not modify the live database.

Commit only when tests pass:

fix(ui): improve mobile service admin layouts
```

## Service administration responsiveness — Implementation record

- **Inspected:** `service_new.html`, `services_admin.html`, the shared `services_admin.css`, and existing service creation/edit tests. The form already used a two-column grid with a single-column rule only at 600px; fields were globally full-width. The admin table already had a scroll wrapper and a 52rem minimum width.
- **Changed:** Expanded the form's single-column breakpoint to 768px while preserving the two-column desktop grid and full-width field controls. Constrained the existing table wrapper to its available width and increased the table minimum width to 60rem so its six columns and actions remain legible while the wrapper scrolls horizontally.
- **Tests:** Added focused CSS regression checks for the mobile form grid/full-width controls and the table's minimum width/scrolling wrapper.
- **Browser verification:** Used an isolated temporary database. At 390px the form rendered one column with all four controls matching the grid width; the administration table's wrapper was 358px wide and scrolled a 960px table without widening the document. At 1280px the form retained two equal columns. No live database was used.

### Validation record

- Focused run: `.venv/bin/python -m unittest tests.test_service_creation tests.test_service_edit -v` — 34 tests passed.
- Full run: `.venv/bin/python -m unittest discover -s tests -v` — 141 tests passed.
- `git diff --check` passed. A read-only post-test check found 3 users, 7 services, and 9 appointments in `instance/salon.sqlite`; the suite used copied temporary databases and the browser preview used its own temporary database.
