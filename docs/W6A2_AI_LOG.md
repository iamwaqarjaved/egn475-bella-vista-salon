# EGN 475 — Week 6 Assignment 6.2

# Stage 2: Secure, Repeatable Usability-Test Environment
Repository: Bella Vista Salon
Assignment: Usability Testing with Real Users
Baseline: Current local main branch and uncommitted Assignment 6.2 preparation changes.

## Objective
Resolve all three safety findings from the Assignment 6.2 preparation audit.

The current workflow can seed the original instance/salon.sqlite directly, does not reliably normalize Casey Sample's appointment, and does not establish an independent verified baseline.

Correct all three issues before any real participant sessions.

This is an implementation task, not a documentation-only task.

Preserve all existing Assignment 6.1 functionality and the current Assignment 6.2 report work.

## 1. Critical requirement: never modify the original database
The original database is:

instance/salon.sqlite

It must remain completely unchanged by all usability preparation, account seeding, migration, testing, and reset operations.

Implement a preparation workflow that:

1. Opens the original database read-only.
2. Creates a new isolated working copy using SQLite's backup API.
3. Performs all authentication migration and sample-data preparation on the isolated copy only.
4. Creates an independent baseline snapshot after successful preparation.
5. Creates a separate working database for each participant from that baseline.
The preparation command must refuse to operate if:

- The source database does not exist.
- The destination resolves to the source database.
- Source and destination are the same file or inode.
- The destination is inside an unsafe location that could overwrite the source.
- A requested baseline or working database path resolves to the original database.
Never use get_db() without an explicitly configured disposable database for usability seeding.

Never seed the application default database.

Never silently fall back to instance/salon.sqlite if an environment variable or destination argument is missing.

## 2. Database paths and application configuration
Inspect app.py and db.py.

Provide a safe configurable database path for the Flask application, for example:

BELLA_VISTA_DATABASE=/tmp/bella-vista-w6a2/tester-1.sqlite

The normal application may retain its existing local development default.

However, the usability preparation and session startup instructions must always explicitly select a disposable database.

Use absolute resolved paths.

The preparation command must print the selected source, baseline, and working database paths, but never credentials.

## 3. Staff and client accounts
Use dedicated test accounts.

Credentials must come from environment variables, not hardcoded source code.

Client:

- USABILITY_CLIENT_USERNAME
- USABILITY_CLIENT_PASSWORD
- role = client
Staff:

- USABILITY_STAFF_USERNAME
- USABILITY_STAFF_PASSWORD
- role = staff
Requirements:

- Validate both usernames and passwords.
- Minimum password length is eight characters.
- Hash using Werkzeug generate_password_hash().
- Verify existing roles before updating an account.
- Never convert a client account into a staff account or vice versa.
- If a dedicated test username already exists with the correct role, update only that test account's password hash as necessary.
- Never change unrelated accounts.
- Never print or log plaintext passwords.
- Never write credentials into Markdown, PDF, README, test output, or Git history.
Add clear instructions to create and clear temporary environment variables.

## 4. Authentication migration
The existing users table may have a different role constraint.

Inspect the schema and existing users before deciding whether migration is necessary.

If migration is required:

- Apply it only to the disposable working copy.
- Preserve user IDs and other database records.
- Preserve appointment foreign keys and nullable appointment.user_id values.
- Preserve SQLite sequence behavior.
- Verify foreign-key integrity after migration.
- Do not run migration against the original database.
Do not make unnecessary schema changes.

## 5. Casey Sample appointment normalization
The prepared database must contain exactly one designated sample appointment:

Customer: Casey Sample
Service: Haircut
Date: 2026-12-11
Time: 11:00 AM
Status: Pending
user_id: NULL

Use the existing active Haircut service.

Requirements:

- Make the seed operation idempotent.
- Repeated preparation must not create duplicate Casey appointments.
- If a matching sample appointment exists with incorrect status, ownership, or details, normalize it in the disposable database.
- If duplicate Casey Sample seed records exist, retain one correct record and remove only the duplicates identified as test records.
- Do not delete or change unrelated appointments.
- Do not assign the Casey appointment to a client.
- Preserve all other original appointments in the source copy.
- Use a transaction with rollback on errors.
The staff calendar must show this Pending appointment.

## 6. Independent baseline and participant reset
Establish three distinct database files:

1. baseline.sqlite — immutable prepared snapshot.
2. tester-1.sqlite — participant 1 working copy.
3. tester-2.sqlite — participant 2 working copy.
4. tester-3.sqlite — participant 3 working copy.
Create a safe CLI or script workflow.

Required commands should support:

- Preparing an isolated baseline.
- Creating or restoring a participant working database.
- Verifying the baseline.
- Checking participant database integrity.
The reset operation must use SQLite's backup API.

It must never write to baseline.sqlite.

It must refuse to reset while the Flask server is still using the participant database, or clearly require and verify that the server is stopped.

After each reset:

- One Casey Sample appointment exists.
- It is Pending.
- It has user_id NULL.
- The expected client and staff accounts exist.
- The same service records are available.
- The data matches the original baseline except for intentional test activity.
Calculate and compare SHA-256 hashes for the baseline before and after participant copies are created.

The baseline must remain unchanged.

## 7. Facilitator guide
Create or update:

docs/W6A2_FACILITATOR_GUIDE.md

Include exact, executable commands for:

1. Setting environment variables securely.
2. Creating the isolated database environment.
3. Starting Flask using the disposable participant database.
4. Logging in as client and staff.
5. Stopping the Flask server.
6. Restoring the next participant's working database.
7. Verifying database integrity.
8. Closing and clearing temporary credentials.
Explain that the same code version and baseline must be used across all three sessions.

Do not include passwords in the guide.

## 8. Preserve the usability task script and report
Keep the four existing tasks:

Task 1: Client books a haircut for Friday morning, December 11, 2026.

Task 2: Client finds the appointment and reports its reference number, date, time, and status.

Task 3: Staff finds Casey Sample's pending appointment at 11:00 AM on December 11 and confirms it.

Task 4: Staff adds Kids cut, 30 minutes, $18.00.

Do not change the task scope or success criteria without documenting why.

Keep Tester 1, Tester 2, and Tester 3 result and post-session note sections.

Keep results, findings, observations, elapsed times, and participant comments blank until real sessions occur.

Do not fabricate sessions or usability findings.

## 9. Tests
Add focused tests for all of these:

1. Preparation refuses to use the original database as its destination.
2. Preparation refuses identical source and destination paths.
3. Preparation does not alter source database SHA-256.
4. Preparation copies data with SQLite backup API.
5. Migration operates only on the copied database.
6. Client account is created with client role.
7. Staff account is created with staff role.
8. Passwords are hashed, not stored in plaintext.
9. Incorrect existing role causes a safe error.
10. Repeated preparation does not create duplicate accounts.
11. Casey Sample appointment is created correctly.
12. Repeated seeding does not duplicate Casey Sample.
13. Incorrect Casey status is normalized.
14. Casey's user_id remains NULL.
15. Unrelated appointments remain unchanged.
16. Baseline snapshot is created independently.
17. Participant 1, 2, and 3 working copies can be created independently.
18. Previous participant changes do not leak into the next participant.
19. Baseline SHA-256 remains unchanged after resets.
20. SQLite integrity and foreign-key checks pass.
Use temporary directories and temporary databases.

Update existing tests where their assumptions are affected.

Do not weaken any existing Assignment 6.1 tests.

## 10. Documentation and AI log
Update README.md and ASSIGNMENT_6_1_AI_LOG.md only where necessary.

Create or update:

docs/W6A2_FACILITATOR_GUIDE.md

Record:

- The exact Copilot prompt for this stage.
- What code it generated.
- What was retained, changed, or rejected.
- The reasoning behind design decisions.
- Actual tests and results.
Never claim an alternative was rejected unless it was actually proposed.

## 11. PDF generator
Preserve scripts/generate_w6_report.py.

Verify it still generates:

EGN475_W6A2_JavedWaqar.pdf

The PDF must clearly state that participant evidence is pending until three real sessions are completed.

Do not fabricate results.

## 12. Restrictions

- Never modify instance/salon.sqlite.
- Never run flask init-db against the original database.
- Never run flask migrate-auth-schema against the original database.
- Never seed the original database.
- Never store plaintext credentials.
- Never commit temporary database copies.
- Never invent participant data.
- Do not implement usability fixes yet.
- Do not push yet.

## 13. Final audit and completion report
Before committing, report:

1. Every file modified or added.
2. Exact implementation of source and destination isolation.
3. Exact account-seeding behavior.
4. Casey Sample normalization and duplicate handling.
5. Baseline and participant reset workflow.
6. All commands in the facilitator guide.
7. Actual focused test results.
8. Actual complete test-suite results.
9. Original database SHA-256 before and after.
10. Baseline SHA-256 before and after resets.
11. SQLite integrity and foreign-key results.
12. Git diff summary.
13. Remaining issues.
Run the complete test suite.

Run git diff --check.

Commit only when all tests pass and the source database remains unchanged.

Commit message:

fix(usability): isolate and reset participant test data

Do not push until the completion report has been reviewed.

---

## Copilot implementation record

The exact prompt is reproduced above from the user-provided prompt attachment.

### Generated and retained

- Added `BELLA_VISTA_DATABASE` configuration while preserving the existing local
  database default.
- Added a standalone usability environment module that opens the selected
  source read-only, creates an isolated staging copy with SQLite's backup API,
  migrates and seeds only that copy, then creates a prepared baseline and
  separate participant databases.
- Added dedicated client and staff test account seeding with role validation
  and Werkzeug password hashes.
- Added deterministic Casey Sample normalization, duplicate handling limited
  to records marked with the test-seed note, baseline verification, participant
  reset, baseline SHA-256 checks, and a server-use lock.
- Added a facilitator guide, focused safety tests, and updated the report setup
  instructions while leaving participant results and findings pending.

### Changed or rejected

- Changed the earlier `prepare-usability-test` behavior because it wrote to the
  configured live database. It now requires explicit `--source` and
  `--workspace` arguments and refuses repository workspaces and pre-existing
  baseline/initial participant files.
- Replaced the earlier single client-only seed with dedicated client and staff
  credentials from environment variables, as required by the prompt.
- Casey duplicate cleanup is restricted to appointments carrying the explicit
  `Usability test seed appointment.` marker, so unrelated appointments are not
  deleted or rewritten.
- No alternative implementation or suggestion was generated and rejected.

### Validation record

- `./.venv/bin/python -m unittest tests.test_usability_seed -v`: 20 tests passed.
- `./.venv/bin/python -m unittest discover -s tests -q`: 161 tests passed.
- Real Flask CLI smoke workflow prepared the baseline and tester-1 copy,
  verified baseline and tester-2/tester-3 copies, and reset tester-2/tester-3
  independently.
- Original `instance/salon.sqlite` SHA-256 before and after the full test suite
  and CLI smoke workflow was unchanged:
  `9ac1210e6310761f84fce9975110fcdc87723bee504026d16e9ee2ab336eb564`.
- Temporary CLI baseline SHA-256 before/after the participant-1 copy and
  participant-2/3 resets remained
  `01ab6d88e81eb93c4ad3d19944b45a001c678feb42704519018fa51c16f4de23`.
- Baseline and participant databases passed SQLite integrity and foreign-key
  checks; the focused tests also validated baseline manifest enforcement and
  source immutability.
- `scripts/generate_w6_report.py` generated
  `EGN475_W6A2_JavedWaqar.pdf`. Extracted PDF text confirms participant results,
  observations, feedback, and findings are explicitly pending real sessions.
- `git diff --check` passed.