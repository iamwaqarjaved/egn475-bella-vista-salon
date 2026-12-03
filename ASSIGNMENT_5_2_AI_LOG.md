# Assignment 5.2 AI Log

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
