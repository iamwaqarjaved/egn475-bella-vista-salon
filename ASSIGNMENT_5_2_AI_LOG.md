# Assignment 5.2 AI Log

## Iteration #3 — Original prompt

# Assignment 5.2 — Iteration Change for Feedback #3

## Add an Appointment Reference Number

### User problem
After submitting an appointment, a customer sees "Appointment request submitted successfully" and is redirected to My Appointments. However, there is no clearly identified booking reference number.

A customer may need to contact the salon about a particular booking. Without an easy-to-quote reference, finding and discussing the correct appointment is less convenient.

Improve this experience by displaying a unique appointment reference number using the existing SQLite appointment ID.

### Requirements

1. Inspect the existing appointment submission route, appointment history route, templates, and persistence tests before editing.
2. Use the existing auto-generated appointment ID. Do not introduce a new database column or change the schema.
3. Capture the generated ID from the existing INSERT operation using the appropriate SQLite cursor property.
4. Include the reference number in the one-time booking success flash message.
5. Add a clearly labeled Appointment Reference column to the My Appointments results table, displaying the reference for each booking.
6. Keep the reference consistent between the success message and appointment history.
7. Preserve the existing customer email/phone lookup privacy rules.
8. Preserve Post/Redirect/Get behavior and avoid duplicate appointment submissions on refresh.
9. Maintain the existing responsive design and accessible table structure.

### Tests
Extend the existing appointment persistence tests to verify:

- A successful booking receives a reference number.
- The success message displays the correct generated reference.
- The same reference appears in appointment history.
- Different appointments have distinct reference numbers.
- Existing appointment creation, lookup, and status tests continue passing.
- The original database remains unchanged during automated tests.
Run:

`./.venv/bin/python -m unittest discover -s tests -v`

Also run Python syntax compilation and `git diff --check`.

### Scope restrictions

- Do not modify appointment status logic.
- Do not modify service management.
- Do not add payment functionality.
- Do not modify the database schema.
- Do not commit or push.
- Do not alter the original SQLite database.

### Final report
Provide changed files, exact implementation behavior, tests and actual results, complete diffs, and final Git status.

Stop for code review before committing.

## Iteration #4 — Original prompt

# Assignment 5.2 — Iteration #4

## Add an Appointment Status Legend (Feedback #4)

### User problem
During the AI-assisted usability walkthrough, the application displayed colored status badges such as Pending and Confirmed, but did not explain their meanings.

A first-time customer may not understand whether an appointment has been accepted, whether staff action is still required, or whether a completed or canceled appointment can be changed.

Improve the interface by adding a compact, consistent status guide to both My Appointments and Staff Calendar.

Source: AI-assisted heuristic walkthrough, observation #4. Do not represent this as a human tester quotation.

### Required status explanations
Use the existing application status vocabulary:

- Pending: Appointment request submitted; waiting for staff confirmation.
- Confirmed: Staff has accepted the appointment.
- Completed: The appointment has been completed.
- Canceled: The appointment has been canceled; no further status action is available.

### Implementation requirements

1. Inspect `templates/appointments.html`, `templates/calendar.html`, their CSS files, `base.html`, and existing status badge classes.
2. Add a clearly labeled section titled "Appointment Status Guide" to both customer appointment history and staff calendar.
3. Display all four statuses using the existing status badge styling.
4. Display the corresponding plain-language explanation beside each badge.
5. Use a consistent, compact layout that works on desktop and mobile.
6. Prefer a shared Jinja partial if that fits the existing template organization; avoid unnecessary duplication.
7. Use semantic HTML and accessible headings.
8. Position the guide so users can find it without confusing it with the appointment results or action buttons.
9. Do not change the existing appointment statuses, database schema, status-transition rules, booking flow, or appointment references.
10. Do not redesign unrelated page components.

### Automated tests
Add or extend tests to verify:

- All four statuses appear in the Staff Calendar guide.
- All four statuses appear in My Appointments.
- Each status has its correct explanation.
- Existing status badge classes and appointment actions still render correctly.
- Existing appointment reference numbers remain visible.
- Existing customer lookup privacy remains unchanged.
Run the full test suite:

`./.venv/bin/python -m unittest discover -s tests -v`

Also run Python syntax compilation for changed Python files, `git diff --check`, and verify that the original database is unchanged.

Use isolated temporary databases for tests. If the local database contains additional manual test appointments, make tests baseline-relative rather than assuming an exact four-row count.

### Git and scope restrictions

- Keep this iteration separate from other changes.
- Do not commit or push.
- Do not modify the schema.
- Do not change appointment business logic.
- Do not remove existing tests.
- Record this actual prompt in the Assignment 5.2 AI log.

### Final report
Provide changed files, screenshots/evidence requirements, actual test results, complete diffs, and final Git status.

Stop for code review before committing.

## Iteration #4 — Copilot output change

The status-guide test was refined to verify each badge and its explanation as a pair within the same list item, using whitespace-tolerant matching rather than relying on exact rendered line breaks. This changed the test assertion approach only; it did not alter application behavior. No Copilot output was rejected.

## Iteration #5 — Original prompt

# Assignment 5.2 — Iteration #5

## Clarify Requested Appointment Time (Feedback #5)

### User problem
During the AI-assisted heuristic walkthrough, the booking page used the phrase "available time" and said appointment times were available between 9:00 AM and 5:30 PM.

However, the prototype does not perform live appointment-slot availability checks. It accepts a requested time and creates a Pending appointment request that staff must review.

A first-time customer could mistakenly interpret the selected time as a guaranteed available reservation.

Improve the booking interface so customers understand that they are requesting a time and must wait for staff confirmation.

Source: AI-assisted heuristic walkthrough, observation #1 regarding booking-time expectations. This is not a human tester quotation.

### Required changes

1. Inspect `templates/book.html`, the booking-related CSS, and `tests/test_appointment_persistence.py`.
2. Change the booking-page introduction from "available time" to "requested time".
3. Change the time-field label from "Choose Appointment Time" to "Requested Appointment Time".
4. Replace the current helper text with:

"Requested times must be between 9:00 AM and 5:30 PM. Staff will review availability and confirm your appointment."
5. Keep the existing 09:00–17:30 validation rules unchanged.
6. Keep the existing HTML time input and appointment booking POST workflow unchanged.
7. Preserve selected service, date, time, and entered form values when validation errors occur.
8. Do not claim that the application checks live availability.
9. Keep the existing review-page notice explaining that staff confirmation is required.
10. Do not redesign unrelated components.

### Automated tests
Add regression tests verifying:

- The booking page describes the selected time as a requested time.
- The field label is "Requested Appointment Time".
- The helper explains staff review and confirmation.
- The page no longer describes the input as a guaranteed available appointment slot.
- Existing time boundaries (09:00 and 17:30) still work.
- Invalid times outside the range are still rejected.
- Successful booking and appointment reference display still work.
- Existing appointment status and service workflows remain intact.
Run:

`./.venv/bin/python -m unittest discover -s tests -v`

Also run Python syntax compilation, `git diff --check`, and verify original database preservation.

### AI log
Update `ASSIGNMENT_5_2_AI_LOG.md`:

- Include the actual Iteration #3 appointment-reference prompt, which is currently missing.
- Retain the existing Iteration #4 prompt.
- Record this Iteration #5 prompt verbatim after execution.
- Include an honest entry for at least one changed or rejected Copilot output. The earlier status-test adjustment from a whitespace-sensitive assertion to semantic assertions can be documented as a changed output, based on the actual development record.
- Do not invent Copilot suggestions or claim that an output was rejected if it was not.

### Git and scope restrictions

- Keep this iteration separate.
- Do not commit or push.
- Do not change the database schema or scheduling logic.
- Do not implement live availability checking.
- Do not modify the original SQLite database.
- Preserve all existing tests.

### Final report
Provide the complete diff, changed files, actual test results, AI log changes, and final Git status.

Stop for review before committing.
