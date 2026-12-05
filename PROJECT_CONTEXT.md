# Project context

## Sprint 1 · 30 November–18 December 2026

Integrate FR-01 to FR-06 in one runnable local Django project. The 18 December milestone is a demo of the full student booking and staff release flow on two machines.

| Owner | Requirements | Sprint 1 work |
| --- | --- | --- |
| Gagan | FR-05, FR-06 | T-07/T-08 Django baseline, shared migrations, sample data and student/staff sign-in. Extend this with room and slot controls and access enforcement. |
| Daksh | FR-01, FR-02 | Search and availability, then reserve, view history and cancel. Add the first authenticated availability JSON response in T-12. |
| Nur | FR-03, FR-04 | Check-in, staff no-show release, remaining-time claim and integration. |

### T-01 team agreement

The team agreed on requirement ownership, the booking rules below and the SRS acceptance checks. The agreement was recorded on 5 December 2026 (Melbourne time). T-06 tracks the shared ERD and navigation sign-off.

### T-02 comparative review

On 5 December 2026 (Melbourne time), the team confirmed the [benchmark comparison and SRS Figures 1–2](docs/T02_COMPARATIVE_REVIEW.md). The review records the 15-minute rule and the roles for vacancy-confirmed release and remaining-time claims.

**Week 4** — Confirm the ERD and booking rules together. Gagan opens the Django baseline PR. Everyone runs the project locally and captures their individual setup evidence.

**Week 5** — Complete access and room controls early. Get Daksh's reservation flow working so Nur can integrate check-in and release.

**Week 6** — Connect remaining-time claims to search and history. Test all six flows on two machines and capture the results.

## Shared rules

- Use Django apps `accounts`, `rooms` and `bookings`, templates for browser pages, and SQLite locally. Deploy and verify the full JSON contract in Sprint 2.
- Use fixed 60-minute slots in Melbourne local time with timezone-aware timestamps. Keep at most one active booking per slot. Reserved and Checked In are the active statuses.
- Before a slot starts, a student can reserve an open, unreserved slot and cancel their own Reserved booking. Staff can block or reopen eligible unreserved future slots.
- The booking owner can check in from the slot start up to, but excluding, 15 minutes after the start.
- Once 15 minutes have elapsed and before the slot ends, staff can release an unchecked reservation after confirming vacancy. Store the staff actor, timestamp and reason.
- A different eligible student can claim and check in for the remaining time before the original slot ends. Preserve the original booking and release event in history.
- Enforce role and ownership on the server. Shared browser and JSON availability responses omit booking-holder identity.
- Review the SRS, design and roadmap together before feature branches depend on the shared model.

## Local handoff

Capture your own Week 4 screenshot after running Django locally. For implementation tests, record the requirement or test ID, environment, expected and actual result, pass/fail and an evidence location. Keep evidence files in the team coursework space.

## Current state

- Repository bootstrap. The Django project, migrations and first runnable release begin with T-07/T-08.
- T-10 search needs the shared room and slot baseline. T-14 check-in needs the reservation baseline. T-17 remaining-time claim needs T-15 staff release.

## Merge log

Add a short entry to this section in every PR targeting `main`. Include the task or PR reference, what changed, the checks actually run and any follow-up. Update the sections above when the change affects them.

- Repository bootstrap. Added the team workflow, ignore rules and Sprint 1 handoff.
- Repository workflow setup. Added the PR template and context check. Clarified the Week 4 evidence and test handoff.
