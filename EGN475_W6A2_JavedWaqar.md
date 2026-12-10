# Bella Vista Salon — Usability Test Report

**Course:** EGN 475 — Software Prototyping
**Assignment:** Week 6 — Assignment 6.2
**Student:** Waqar Javed
**Prototype:** Bella Vista Salon
**Repository:** https://github.com/iamwaqarjaved/egn475-bella-vista-salon

## Status of this report

This report records the test script and submission structure but does **not**
invent participant sessions or findings. The usability observations, timings,
screenshots, findings, fixes, and post-test questions must be completed after
three real participants outside EGN 475 perform the sessions.

## Test objective

Evaluate how easily clients can request appointments and find their booking
information, and how easily staff can manage appointments and salon services.

Each session should last approximately 15 minutes. Test three people who are not
enrolled in EGN 475.

## Opening statement

Read this statement exactly before each session:

> “I am testing the app, not you. Please say what you are thinking as you go. I will not help, so do what you would do at home.”

Ask permission to take notes. Do not explain the interface or demonstrate the tasks.

## Test tasks and predefined success criteria

### Task 1 — Client: Book a haircut

**Read aloud:** “You are planning a visit to Bella Vista Salon. Arrange a haircut for Friday morning, December 11, 2026, at a time that works for you.”

**Success criteria**

- The client completes the appointment request.
- Haircut is selected.
- The appointment is requested for Friday morning.
- The application confirms that the request was submitted.
- An appointment reference number is displayed.

### Task 2 — Client: Find the appointment

**Read aloud:** “You want to check whether your appointment request has been received. Find your booking and tell me its reference number, appointment date, requested time, and current status.”

**Success criteria**

- The client finds their own appointment.
- The correct reference number is identified.
- The correct date and time are reported.
- The client identifies the Pending status.

### Task 3 — Staff: Confirm an appointment

**Read aloud:** “A customer has requested a haircut for Friday morning. Review the salon schedule and confirm the pending appointment for Casey Sample at 11:00 AM on December 11.”

**Success criteria**

- Staff reaches the correct date in the staff calendar.
- The correct customer's appointment is identified.
- The appointment changes from Pending to Confirmed.
- The updated status is visible in the calendar.

### Task 4 — Staff: Add a salon service

**Read aloud:** “The salon has decided to offer a new service called Kids cut. It takes 30 minutes and costs $18. Add this service to the salon's service list.”

**Success criteria**

- The service is successfully created.
- Its name is exactly Kids cut.
- Its duration is 30 minutes.
- Its price is $18.00.
- It appears in the existing services list.

## Test data preparation

Before testing:

- Prepare one client account for the client role.
- Prepare one staff account for the staff role.
- Keep an active Haircut service.
- Seed one pending Casey Sample haircut appointment for December 11, 2026 at 11:00 AM.
- Create a clean starting database snapshot for each participant.

Use the standard test profile:

- Client name: Jordan Test
- Email: jordan.test@example.com
- Phone: 202-555-0142

Use dedicated client and staff test accounts. Set their usernames and enter
passwords without terminal echo using the exact steps in
[docs/W6A2_FACILITATOR_GUIDE.md](docs/W6A2_FACILITATOR_GUIDE.md). Do not include
passwords in this report or in participant notes.

The preparation workflow reads `instance/salon.sqlite` read-only and writes
only to a disposable workspace outside the repository. It creates an immutable
prepared baseline and an independent `tester-1.sqlite` copy. Restore each
subsequent participant database from that baseline; never restore to or seed
`instance/salon.sqlite`.

## Session protocol

1. Read one task aloud at a time.
2. Start the stopwatch when the participant begins.
3. Remain quiet and observe.
4. Record hesitation, navigation choices, errors, unexpected actions, and comments.
5. When a participant is stuck for more than two minutes, mark the task failed and move on.
6. Record the actual completion time or time at failure.
7. Do not change the prototype until all three sessions are finished.

## Post-session questions

After all four tasks, ask:

1. Which part of the application was easiest to use?
2. Which part was most confusing?
3. Was anything missing that you expected to find?
4. What would you improve first?

## Usability test results

Allowed results: **Success**, **With help**, **Failed**.

### Tester 1

**Not enrolled in EGN 475:** Yes / No

| Task | Result | Time | What the participant did | What the participant said |
|---|---|---|---|---|
| Task 1 — Book a haircut | Pending real session | Pending | Pending real observation | Pending real observation |
| Task 2 — Find the appointment | Pending real session | Pending | Pending real observation | Pending real observation |
| Task 3 — Confirm Casey Sample's appointment | Pending real session | Pending | Pending real observation | Pending real observation |
| Task 4 — Add Kids cut | Pending real session | Pending | Pending real observation | Pending real observation |

#### Post-session feedback

- **Easiest part:** Pending real session
- **Most confusing part:** Pending real session
- **What was missing:** Pending real session
- **Suggested improvement:** Pending real session

### Tester 2

**Not enrolled in EGN 475:** Yes / No

| Task | Result | Time | What the participant did | What the participant said |
|---|---|---|---|---|
| Task 1 — Book a haircut | Pending real session | Pending | Pending real observation | Pending real observation |
| Task 2 — Find the appointment | Pending real session | Pending | Pending real observation | Pending real observation |
| Task 3 — Confirm Casey Sample's appointment | Pending real session | Pending | Pending real observation | Pending real observation |
| Task 4 — Add Kids cut | Pending real session | Pending | Pending real observation | Pending real observation |

**Post-session feedback**

- **Easiest part:** Pending real session
- **Most confusing part:** Pending real session
- **What was missing:** Pending real session
- **Suggested improvement:** Pending real session

### Tester 3

**Not enrolled in EGN 475:** Yes / No

| Task | Result | Time | What the participant did | What the participant said |
|---|---|---|---|---|
| Task 1 — Book a haircut | Pending real session | Pending | Pending real observation | Pending real observation |
| Task 2 — Find the appointment | Pending real session | Pending | Pending real observation | Pending real observation |
| Task 3 — Confirm Casey Sample's appointment | Pending real session | Pending | Pending real observation | Pending real observation |
| Task 4 — Add Kids cut | Pending real session | Pending | Pending real observation | Pending real observation |

**Post-session feedback**

- **Easiest part:** Pending real session
- **Most confusing part:** Pending real session
- **What was missing:** Pending real session
- **Suggested improvement:** Pending real session

### Additional notes

- **Technical interruptions:** Pending real sessions
- **Any task that could not be attempted:** Pending real sessions
- **Unexpected participant behavior:** Pending real sessions

## Findings table

Complete only with problems observed during testing.

| # | Problem observed | Testers affected | Severity (1–4) | Heuristic broken | Suggested fix |
|---|---|---|---|---|---|
| 1 | No finding yet: actual testing pending | — | — | — | — |
| 2 | No finding yet: actual testing pending | — | — | — | — |
| 3 | No finding yet: actual testing pending | — | — | — | — |
| 4 | No finding yet: actual testing pending | — | — | — | — |

Severity:

- 1 — Cosmetic
- 2 — Minor
- 3 — Major
- 4 — Blocks the task

## Before-and-after fix evidence

| Finding | Before screenshot | Fix commit | After screenshot |
|---|---|---|---|
| Highest-severity finding | Pending real test evidence | Pending evidence-backed fix | Pending verification |
| Second-highest finding | Pending real test evidence | Pending evidence-backed fix | Pending verification |

Make one separate commit for each fix. Include the finding number in the commit message.

## Business-owner summary

Pending: after real testing and the two highest-severity fixes, write a
100–150-word paragraph explaining what was tested, what worked well, what the
two fixes improved, and what should be tested next.

## AI log

No evidence-backed UI findings or fix prompts have occurred yet. This section
must list every Copilot prompt used for the two fixes, what it generated,
what was kept, changed, or rejected, and why. No prompt or rejected suggestion
should be claimed unless it actually occurred.

## Submission checklist

- [ ] Three real participants outside EGN 475 completed all four tasks
- [ ] Timings and exact participant comments recorded
- [ ] Permission to take notes obtained
- [ ] No passwords included
- [ ] Findings contain only observed problems
- [ ] Highest and second-highest fixes have separate commits
- [ ] Before and after screenshots included
- [ ] 100–150-word business-owner summary completed
- [ ] AI log records only actual prompts and decisions
- [ ] Final PDF named `EGN475_W6A2_JavedWaqar.pdf`
