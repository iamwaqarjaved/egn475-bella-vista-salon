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
