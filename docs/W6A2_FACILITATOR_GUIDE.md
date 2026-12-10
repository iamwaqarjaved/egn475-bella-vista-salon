# EGN 475 Week 6 Assignment 6.2 — Facilitator Guide

## Safety and repeatability

- Keep the original `instance/salon.sqlite` untouched. Preparation opens it
  read-only and writes only to the absolute workspace below.
- Use the same repository commit and the same `baseline.sqlite` for all three
  sessions. Do not edit the prototype between sessions.
- The workspace must be outside the repository. The CLI rejects repository
  paths, the source path, existing baseline files, and source aliases.
- Baselines are created once. Preparation refuses to overwrite an existing
  baseline or initial `tester-1.sqlite`.
- Participant reset copies the baseline with SQLite's backup API. It never
  writes to the baseline.
- Start the Flask server with the participant database selected explicitly.
  The application holds an OS file lock when it opens that database. Reset
  refuses to proceed while the lock is held.
- Do not put passwords in this guide, notes, reports, or shell command text.

The commands below assume a Bash shell, the repository root as the current
directory, and the project's `.venv`.

## 1. Set temporary credentials securely

The client uses the standard Jordan Test profile. Choose unique test usernames
if those usernames already exist in your local source database. Enter each
password at the hidden prompt; do not type it into a command or save it in a
file.

```bash
PROJECT_ROOT="$(pwd -P)"
WORKSPACE="/tmp/bella-vista-w6a2"

source_sha256() {
  python3 - "$1" <<'PY'
import hashlib
import sys

print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())
PY
}

SOURCE_HASH_BEFORE="$(source_sha256 "$PROJECT_ROOT/instance/salon.sqlite")"
printf 'Original database SHA-256 before sessions: %s\n' "$SOURCE_HASH_BEFORE"

export USABILITY_CLIENT_USERNAME="jordan.test@example.com"
read -r -s -p "Client test password: " USABILITY_CLIENT_PASSWORD
printf '\n'
export USABILITY_CLIENT_PASSWORD

export USABILITY_STAFF_USERNAME="salon-staff-test"
read -r -s -p "Staff test password: " USABILITY_STAFF_PASSWORD
printf '\n'
export USABILITY_STAFF_PASSWORD
```

Both passwords must be at least eight characters. The application stores only
Werkzeug password hashes. Commands never print either password.

## 2. Create the isolated baseline and first participant database

Use a new workspace for a new test series. Do not delete a previous workspace
until its reports and evidence have been retained.

```bash
test -f "$PROJECT_ROOT/instance/salon.sqlite"
./.venv/bin/flask --app app prepare-usability-test \
  --source "$PROJECT_ROOT/instance/salon.sqlite" \
  --workspace "$WORKSPACE"
```

The command reports absolute source, baseline, and tester-1 paths and baseline
SHA-256 hashes before and after the participant copy. It opens the source in
read-only mode, backs up to a staging database, applies any auth migration and
test seed to that staging copy, then creates the baseline and tester-1 copy.
The source hash is checked before and after preparation.
The baseline's expected SHA-256 is recorded in `baseline.sha256`; baseline
verification and reset reject a baseline that does not match that manifest.

The prepared baseline has:

- The dedicated client and staff test accounts, with their expected roles.
- One Casey Sample test appointment for Haircut on December 11, 2026 at 11:00,
  Pending, with `user_id` set to `NULL`.
- The original service and appointment records copied from the read-only
  source.

## 3. Verify the baseline

```bash
./.venv/bin/flask --app app verify-usability-database \
  --database "$WORKSPACE/baseline.sqlite"
python3 - "$WORKSPACE/baseline.sqlite" <<'PY'
import hashlib
import sys

digest = hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest()
print(f"Baseline SHA-256: {digest}")
PY
```

Verification checks SQLite integrity, foreign keys, both test-account roles,
and exactly one normalized Casey Sample seed appointment.

## 4. Start participant 1 with the disposable database

```bash
export BELLA_VISTA_DATABASE="$WORKSPACE/tester-1.sqlite"
./.venv/bin/flask --app app run --host 127.0.0.1
```

Open the local Flask URL in a browser. Use the client login for Tasks 1–2 and
the staff login for Tasks 3–4. Provide login credentials privately, separately
from this guide and the report. Record only the requested observations and
results.

## 5. Stop the server and verify participant 1

Stop Flask with **Ctrl+C** in its terminal before running verification or reset.
Then:

```bash
unset BELLA_VISTA_DATABASE
./.venv/bin/flask --app app verify-usability-database \
  --database "$WORKSPACE/tester-1.sqlite"
```

The application lock remains held for the life of the server process, even
between HTTP requests. If reset says the server is still using the database,
stop the server and retry.

## 6. Restore participant 2 from the baseline

```bash
./.venv/bin/flask --app app reset-usability-participant \
  --workspace "$WORKSPACE" \
  --participant tester-2
./.venv/bin/flask --app app verify-usability-database \
  --database "$WORKSPACE/tester-2.sqlite"
export BELLA_VISTA_DATABASE="$WORKSPACE/tester-2.sqlite"
./.venv/bin/flask --app app run --host 127.0.0.1
```

After the session, stop Flask with **Ctrl+C**, then run:

```bash
unset BELLA_VISTA_DATABASE
./.venv/bin/flask --app app verify-usability-database \
  --database "$WORKSPACE/tester-2.sqlite"
```

## 7. Restore participant 3 from the baseline

```bash
./.venv/bin/flask --app app reset-usability-participant \
  --workspace "$WORKSPACE" \
  --participant tester-3
./.venv/bin/flask --app app verify-usability-database \
  --database "$WORKSPACE/tester-3.sqlite"
export BELLA_VISTA_DATABASE="$WORKSPACE/tester-3.sqlite"
./.venv/bin/flask --app app run --host 127.0.0.1
```

After the session, stop Flask with **Ctrl+C**, then run:

```bash
unset BELLA_VISTA_DATABASE
./.venv/bin/flask --app app verify-usability-database \
  --database "$WORKSPACE/tester-3.sqlite"
```

Each reset rechecks and reports the baseline SHA-256 before and after copying.
The participant file is created or replaced from the immutable baseline using
SQLite's online backup API; previous participant changes are not reused.

## 8. Close the test environment and clear credentials

Stop any running Flask server with **Ctrl+C**, then clear temporary variables:

```bash
SOURCE_HASH_AFTER="$(source_sha256 "$PROJECT_ROOT/instance/salon.sqlite")"
test "$SOURCE_HASH_BEFORE" = "$SOURCE_HASH_AFTER"
printf 'Original database SHA-256 after sessions: %s\n' "$SOURCE_HASH_AFTER"

unset BELLA_VISTA_DATABASE
unset USABILITY_CLIENT_USERNAME
unset USABILITY_CLIENT_PASSWORD
unset USABILITY_STAFF_USERNAME
unset USABILITY_STAFF_PASSWORD
unset WORKSPACE
unset PROJECT_ROOT
unset SOURCE_HASH_BEFORE
unset SOURCE_HASH_AFTER
```

Do not copy any participant database back over `instance/salon.sqlite`.
Retain the baseline and per-participant database files only as long as needed
for this assignment. They are outside the repository and must not be committed.

## Test session protocol and task script

Use the four tasks, exact opening statement, success criteria, and post-session
questions in [../EGN475_W6A2_JavedWaqar.md](../EGN475_W6A2_JavedWaqar.md).
Results and findings must remain pending until observed with real participants.
