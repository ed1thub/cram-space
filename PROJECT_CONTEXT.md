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
- After staff release, a different eligible student can claim and check in before the original slot ends when there is no active booking. Preserve the original booking and release event in history.
- Enforce role and ownership on the server. Shared browser and JSON availability responses omit booking-holder identity.
- Review the SRS, design and roadmap together before feature branches depend on the shared model.

## Local handoff

Capture your own Week 4 screenshot after running Django locally. For implementation tests, record the requirement or test ID, environment, expected and actual result, pass/fail and an evidence location. Keep evidence files in the team coursework space.

## Current state

- T-01 is complete. The team agreed on ownership, booking rules and acceptance checks. [Booking rules and acceptance checks](docs/BOOKING_RULES.md).
- T-02 is complete. The team confirmed the benchmark comparison and SRS Figures 1–2 on 5 December 2026. [Comparative review](docs/T02_COMPARATIVE_REVIEW.md).
- T-06 is complete. The team confirmed the [ERD, module responsibilities and navigation](docs/ERD.md) on 5 December 2026.
- [PR #2](https://github.com/ed1thub/cram-space/pull/2) merged the T-07 Django baseline and the T-08 sign-in, sign-out and dashboard checks on 6 December 2026. Booking ownership checks remain part of the feature work. DRF is installed for the planned JSON routes.
- T-04 is complete. Nur reviewed UC-03 and UC-04, both activity diagrams and all seven acceptance checks.
- Nur’s local Weeks 1–4 lab documents were verified. The Weeks 3–4 document includes Django running in VS Code and the live sign-in page in Chrome. Individual lab and submission evidence is tracked under T-26.
- The [second local V-01 record](docs/V01_WINDOWS_VERIFICATION.md) covers the Windows setup on PR revision `5996419`.
- Gagan can start T-09 and Daksh can start T-10 from `main`. T-11 needs the room and search features, T-14 needs the reservation flow, and T-17 needs T-15 staff release.

## Merge log

Add a short entry to this section in every PR targeting `main`. Include the task or PR reference, what changed, the checks actually run and any follow-up. Update the sections above when the change affects them.

- Repository bootstrap. Added the team workflow, ignore rules and Sprint 1 handoff.
- Repository workflow setup. Added the PR template and context check. Clarified the Week 4 evidence and test handoff.
### T-07/T-08 – Django baseline and authentication (Draft PR)

**Date:** 3 December 2026

**Completed:**
- Initialised Django 5.2.20 with SQLite and Django REST Framework.
- Created accounts, rooms and bookings applications.
- Configured Melbourne timezone, templates and static directories.
- Applied initial database migrations.
- Implemented Student and Staff login, logout and role-based redirection.
- Implemented dashboard access restrictions.
- Created a reusable seed_accounts management command.

**Verification:**
- Django system check passed.
- Local development server running successfully.
- Manual authentication and access control tests passed.
- All 8 automated authentication tests passed.
- Sample-account command repeatability verified.
- Virtual environment and SQLite database excluded from Git.

**Pending at this stage:**
- Awaiting team confirmation of T-01 and T-06.
- Shared ERD, database fields and booking constraints require confirmation.
- Shared database models, migrations and sample room data are pending.
- Fresh-database testing of seed_accounts is pending.
- FR-05 room management and booking ownership checks are pending.

This draft PR is for early team feedback and is not ready to merge.

### T-06 – Shared ERD Review and Refinement

**Date:** 3 December 2026

**Completed:**
- Reviewed the existing ERD against the project requirements.
- Retained the original database entities and relationships.
- Added detailed attributes, primary keys and foreign keys.
- Documented database constraints and business rules.
- Defined booking statuses and state transitions.
- Documented concurrency requirements.
- Clarified implementation responsibilities.
- Created docs/ERD.md with Mermaid diagrams.

**Verification:**
- ERD successfully rendered in VS Code.
- Booking state transition diagram successfully rendered.
- Existing project scope retained.

**Pending:**
- Share the refined ERD with teammates for feedback.
- Implement shared database models and constraints.
- Generate and test database migrations.

### T-01/T-06/T-07/T-08 – Shared Baseline and PR #2 Review Updates

**Date:** 3 December 2026

**Completed changes:**

- Addressed peer review feedback on Draft PR #2.
- Updated seed_accounts to detect unexpected username collisions.
- Preserved existing users' passwords, roles and account permissions.
- Implemented shared Room, Slot, Booking and ReleaseEvent models.
- Generated and applied initial database migrations.
- Added database constraints to prevent multiple active bookings.
- Added slot duration and overlap validation.
- Implemented seed_rooms management command.
- Created five fictional study rooms and 280 future slots.
- Updated README with Python version, setup, migration, seeding and testing instructions.
- Updated ERD with remaining-time claim behaviour.
- Documented T-01 booking rules and acceptance checks.
- Documented T-06 ERD review and sign-off status.

**Verification results:**

- Django system check: zero issues.
- Authentication tests: 8 passed.
- Account seeding tests: 3 passed.
- Room model tests: 3 passed.
- Slot model tests: 7 passed.
- Booking model tests: 6 passed.
- ReleaseEvent model tests: 3 passed.
- Sample room seeding tests: 3 passed.
- Total: 33 automated tests passed in 10.691 seconds.

**Sample data verification:**

- First execution: 5 rooms and 280 slots created.
- Second execution: 0 rooms and 0 slots created.
- All 280 existing slots skipped.
- Existing room capacity and blocked-slot settings preserved.

**Handoff for teammates:**

- Daksh can use the shared Room, Slot and Booking models for FR-01 and FR-02.
- Nur can use the shared Booking and ReleaseEvent models for FR-03 and FR-04.
- Shared field names and booking status values are documented in docs/ERD.md.
- Booking rules and acceptance checks are documented in docs/BOOKING_RULES.md.
- Local setup instructions are available in README.md.

**Pending at this stage:**

- Verify README instructions from a clean checkout.
- Record clean-checkout verification results.
- Record final team agreement for T-01.
- Record final ERD sign-off for T-06.
- Obtain another peer review of PR #2.
- Complete FR-05 staff room and slot management.
- Complete remaining FR-06 permissions and ownership checks.
- Perform functional, concurrency and integration testing.

PR #2 was kept in draft at this stage for clean-checkout verification and peer review.

### Clean-Checkout Verification – 3 December 2026

**Responsible member:** Gagan Shrestha
**Branch:** `sprint1/t07-django-baseline`
**Verified commit:** `1bc570c`
**Related tasks:** T-01, T-06, T-07 and T-08
**Related pull request:** PR #2

#### Verification Environment

- Windows PowerShell
- Python 3.14.3
- Django 5.2.20
- Django REST Framework 3.18.3
- SQLite
- Separate clean checkout: `C:\cram-space-verify`

#### Verification Results

- Successfully cloned the repository into a separate directory.
- Created a fresh virtual environment and installed dependencies from `requirements.txt`.
- Django system check reported no issues.
- All database migrations applied successfully.
- No missing migrations were detected.
- Demo Student and Staff accounts were successfully configured.
- Re-running `seed_accounts` retained existing accounts without modification.
- Verified that both demo accounts had their correct roles without administrative privileges.
- Initial sample data seeding created five rooms and 280 slots.
- Re-running `seed_rooms` created no duplicate rooms or slots and skipped all 280 existing slots.
- All 33 automated tests passed in 10.595 seconds.
- Manually verified Student and Staff login, dashboard access, role-based access restrictions and logout.

#### Outcome

The shared Django baseline was successfully reproduced from a clean checkout on the development machine. The account seeding, database migrations, sample data and baseline authentication checks passed.

#### Remaining Actions

- Request another review of PR #2.
- T-06 module responsibilities, navigation and ERD were subsequently confirmed on 5 December 2026.
- Complete remaining FR-05 and FR-06 functionality and cross-module integration testing.
- Keep PR #2 in draft until the outstanding review requirements are resolved.

### T-01 – Team agreement recorded

On 5 December 2026 (Melbourne time), Nur recorded the team's agreement on requirement ownership, booking rules and acceptance checks. See [Booking rules and acceptance checks](docs/BOOKING_RULES.md) for the agreed rules. T-06 ERD sign-off is tracked separately.

### T-02 – Comparative research and diagram review

On 5 December 2026 (Melbourne time), the review verified the RMIT and UNSW no-show policies and checked SRS system context and use-case coverage against T-01. The [review notes](docs/T02_COMPARATIVE_REVIEW.md) record suggested Figure 1 exchange labels and clarify the two FR-04 actions in Figure 2. Nur confirmed team agreement on the comparison and current diagrams on 5 December 2026. Use the confirmed scope for T-04 and T-06.

### PR #2 – Demo accounts and ERD agreement

The demo seeder now provisions three Student accounts and one Staff account. Existing compatible demo accounts retain their passwords and roles. The seeding tests cover all four accounts, repeat execution and collisions.

The [ERD](docs/ERD.md) records the team's agreement on 5 December 2026 and states the exact release and claim conditions. The module responsibilities, screen navigation and final verification are tracked separately.

### PR #2 – Clean Django verification

[GitHub Actions](https://github.com/ed1thub/cram-space/actions/runs/47506456418) verified PR head `48c7ef0` as merged with its base. On Ubuntu 24.04 with Python 3.14.3, the pinned dependencies installed, Django checks passed, migrations were current and applied, and seeding created five rooms and 280 slots. All 33 tests passed, including the four-account seed and safe rerun. The second local V-01 run is recorded below.

### T-06 – Module and navigation agreement

On 5 December 2026 (Melbourne time), Nur confirmed the team agreed on the `accounts`, `rooms` and `bookings` responsibilities and the planned student and staff routes. See [T-06 sign-off](docs/ERD.md#t-06--erd-review-and-sign-off). T-06 is complete. The V-01 results are recorded below.

### PR #2 – Second local V-01 run

On 6 December 2026 (Melbourne time), the second setup ran on Nur’s Windows workstation from a byte-verified copy of PR head `5996419`, a fresh virtual environment and a new SQLite database. The [V-01 record](docs/V01_WINDOWS_VERIFICATION.md) captures the setup, clean migrations, data seeding and safe reruns. All 33 tests passed. Sign-in, dashboard access, role restrictions and logout passed for all four demo accounts through Django’s request client. Individual Week 4 setup screenshots are tracked separately under T-26.

### Baseline review after PR #2

A Windows review of merged revision `8b26c01` passed Django’s system check, the migration drift check, fresh SQLite migrations and all 33 existing tests. The sample-room command created five fictional rooms and 280 slots. A same-day rerun created zero rooms and zero slots. These are local baseline results.

T-09 follow-up. In an isolated database, direct slot saves accepted a 30-minute slot and an overlapping slot. Model validation rejected both when called explicitly. Model validation also accepted an off-grid start. Verify duration, overlap and the agreed hourly grid through the slot write paths used by T-09. T-13 tracks the competing booking and blocking checks.

### Individual lab evidence handoff

Verified Nur’s two local Word documents against the Weeks 1–4 lab guides. The Weeks 1–2 file contains the context and use-case diagrams, the two allocated use cases, their activity diagrams and seven acceptance checks. The Weeks 3–4 file contains the design diagrams, Django setup results and two live screenshots. T-26 continues to track individual coursework evidence.
