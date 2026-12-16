# EGN 475 Week 8 Assignment 8.2 — AI Log

**Project:** Bella Vista Salon

## Implementation summary

| Prompt | What Copilot produced | Kept / Changed / Rejected | Why |
|---|---|---|---|
| **Paraphrased prompt summary:** Inspect the existing booking path and test setup, then prevent overlapping appointments on the salon's shared calendar using service durations. Make the check server-side and safe against concurrent submissions, preserve booking details on conflict, and add isolated-database regression tests for the specified scheduling rules. | Modified `app.py` to check availability in the booking POST handler inside a SQLite `BEGIN IMMEDIATE` transaction. It calculates half-open appointment intervals from the selected and existing services' `duration_minutes`. Pending and Confirmed appointments block overlapping times; Canceled and Completed appointments do not. Back-to-back appointments remain valid. A conflict returns HTTP 400 with a helpful message and the submitted form values preserved; no conflicting appointment is inserted. Added `tests/test_appointment_overlaps.py`, using the temporary database test fixture, with cases for exact and directional overlaps, both new and existing service durations, back-to-back times, different dates, each relevant status, and a direct POST attempt. | **Kept.** | This implements the requested server-side scheduling rule without changing the existing authentication, authorization, status, service-management, or caching behavior. No alternative implementation or rejected suggestion was recorded. |

## Validation

### Copilot-reported implementation results

The following results were reported by Copilot in the implementation turn. They are reported here as prior implementation results, not as independent verification performed for this log:

- Focused booking and appointment tests: **21 passed**.
- Full suite (`.venv/bin/python -m pytest -v`): **204 passed**.
- Subtests: **84 passed**.
- `git diff --check`: **passed**.

### Verification for this log

No independent test-suite rerun was performed while creating this documentation. `git diff --check` was run for the current worktree and passed. Git status after this log was added:

```text
## main...origin/main
 M app.py
?? docs/screenshots/my-appointments-pending.png
?? docs/W8A2_AI_LOG.md
?? tests/test_appointment_overlaps.py
```

The screenshot was already untracked before this documentation task and was not changed. The application and test changes are the implementation being documented; this task added only `docs/W8A2_AI_LOG.md`.

## Remaining limitation

Concurrent submissions were not stress-tested. The implementation uses SQLite `BEGIN IMMEDIATE` to serialize competing booking transactions before checking availability and inserting an appointment.
