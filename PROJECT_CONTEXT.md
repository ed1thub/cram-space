# Project context

Start with [Contributing](CONTRIBUTING.md) for the working instructions, [Task map](docs/TASK_MAP.md) for dependencies, and [Project history](docs/PROJECT_HISTORY.md) for earlier decisions, merges and verification.

## Sprint 2 · 14 December 2026–3 January 2027

The revised sprint plan uses merged revision `ad8d804` for the local Docker handoff and schedules the sprint review for 4 January 2027. Gagan reported completing the independent T-19 walkthrough on `ad8d804`. Nur reviews his evidence and records the team's freeze decision. Evidence review and the decision are pending. See the [T-19 handoff](docs/SPRINT_1_CLOSEOUT.md#t-19-independent-walkthrough-and-freeze). The team develops the shared project from the proposal and the team backlog. Sprint 2 verifies the Student availability API and the six browser workflows. Weeks 7–8 JSON lab evidence belongs to individual coursework.

### Approved library study room scope

Nur approved the fictional Melbourne and Sydney library scenario for implementation. Each campus has 20 rooms (`ML-01`–`ML-20` and `SL-01`–`SL-20`), split into seven Pods, eight Squads and five Max rooms. Pods take 1–2 people. Squads take 3–4 and accept 1–2 only when all seven Pods are booked for that campus and hour. Max takes 3–6, with Squad displayed first for groups of 3–4. A blocked, missing or released Pod does not count as booked.

Use one-hour slots from 9:00 am to 6:00 pm campus-local time. The final regular slot starts at 5:00 pm. Preserve the 15-minute check-in window, staff-confirmed release and remaining-time claims through the original end. Each new reservation or claim records its party size. The checked-in booking view shows time remaining to the original end.

The submitted proposal and historical evidence describe the original single-campus prototype. The new scenario models both fictional library catalogues, with Melbourne as the assessed demonstration default. See the [approved specification](docs/superpowers/specs/2026-12-17-library-study-rooms-design.md) and [implementation plan](docs/superpowers/plans/2026-12-17-library-study-rooms.md).

## Sprint 1 · 30 November–18 December 2026

The 18 December target is to integrate FR-01 to FR-06 locally and demonstrate the full workflow on two machines. See the [verification status](docs/VERIFICATION_STATUS.md) for observed results and evidence still needed.

| Owner | Requirements | Sprint 1 work |
| --- | --- | --- |
| Gagan | FR-05, FR-06 | T-07/T-08 Django baseline, shared migrations, sample data and student/staff sign-in. Extend this with room and slot controls and access enforcement. |
| Daksh | FR-02 and FR-01 JSON | Reservation, booking history and cancellation in T-11. Add the authenticated availability JSON response in T-12. |
| Nur | FR-01 browser search, FR-03, FR-04 | Room search and availability in T-10. Check-in, staff no-show release, remaining-time claim and integration. |

### T-01 team agreement

The team agreed on requirement ownership, the booking rules below and the SRS acceptance checks. The agreement was recorded on 5 December 2026 (Melbourne time). T-06 tracks the shared ERD and navigation sign-off.

### T-02 comparative review

On 5 December 2026 (Melbourne time), the team confirmed the [benchmark comparison and SRS Figures 1–2](docs/T02_COMPARATIVE_REVIEW.md). The review records the 15-minute rule and the roles for vacancy-confirmed release and remaining-time claims.

**Week 4** — Confirm the ERD and booking rules together. Gagan opens the Django baseline PR. Everyone runs the project locally and captures their individual setup evidence.

**Week 5** — Complete access and room controls early. Get Daksh's reservation flow working so Nur can integrate check-in and release.

**Week 6** — Connect remaining-time claims to search and history. Test all six flows on two machines and capture the results.

## Shared rules

- Use Django apps `accounts`, `rooms` and `bookings`, templates for browser pages, and SQLite. Run the major assignment and class demonstration locally in Docker Compose. Use the proposal and team backlog to scope shared work.
- Use fixed 60-minute slots in the selected campus's local time with timezone-aware timestamps. Keep at most one active booking per slot. Reserved and Checked In are the active statuses.
- Before a slot starts, a student can reserve an open, unreserved slot and cancel their own Reserved booking. Staff can block or reopen eligible unreserved future slots.
- The booking owner can check in from the slot start up to, but excluding, 15 minutes after the start.
- Once 15 minutes have elapsed and before the slot ends, staff can release an unchecked reservation after confirming vacancy. Store the staff actor, timestamp and reason.
- After staff release, a different eligible student can claim and check in before the original slot ends when there is no active booking. Preserve the original booking and release event in history.
- Enforce role and ownership on the server. Shared browser and JSON availability responses omit booking-holder identity.
- Review the SRS, design and roadmap together before feature branches depend on the shared model.

## Local handoff

Capture your own Week 4 screenshot after running Django locally. For implementation tests, record the requirement or test ID, environment, expected and actual result, pass/fail and an evidence location. Keep evidence files in the team coursework space.

## Current state

- The library pilot adds Melbourne and Sydney room catalogues, exact party-size search and booking checks, and a countdown to the original end. The implementation at `5bcd2ea` passed 119 tests and the local six-workflow Chrome replay. See the [library verification record](docs/VERIFICATION_STATUS.md#library-study-room-verification).

- The repository records the reported team agreement on T-01, T-02 and T-06. See the [booking rules](docs/BOOKING_RULES.md), [comparative review](docs/T02_COMPARATIVE_REVIEW.md) and [ERD sign-off](docs/ERD.md#sign-off-status).
- [PR #2](https://github.com/ed1thub/cram-space/pull/2) merged the T-07 Django baseline and the T-08 sign-in, sign-out and dashboard checks on 6 December 2026. The T-08 follow-up shares role checks across the dashboards, room search, availability API and Student booking routes. DRF supports the T-12 availability endpoint.
- The [Sprint 1 closeout](docs/SPRINT_1_CLOSEOUT.md) records the shared T-03 and T-05 use-case and activity-diagram reviews. The [implemented design](docs/SYSTEM_DESIGN.md) links the component, navigation and database diagrams. The earlier handoff reports local T-04 and Weeks 3–4 artefacts. T-26 tracks individual submissions and receipts.
- The [second local V-01 record](docs/V01_WINDOWS_VERIFICATION.md) covers the Windows setup on PR revision `5996419`.
- T-10 is complete. [PR #7](https://github.com/ed1thub/cram-space/pull/7) merged signed-in Student room search from the dashboard. It filters by Melbourne date and minimum capacity and displays slot availability without exposing another student's identity.
- [PR #9](https://github.com/ed1thub/cram-space/pull/9) merged T-12 into `main` at `63d22ad` on 10 December 2026. The Student-only [availability API](README.md#availability-json) shares browser filters and slot rules. Browser and JSON parity covers TC-01-04 in the shared SRS v6 and US-01-AC04 in the product backlog.
- [PR #10](https://github.com/ed1thub/cram-space/pull/10) merged the T-08 follow-up on 11 December 2026. **My bookings** provides Student-only details and owner-only cancellation of future reservations.
- [PR #11](https://github.com/ed1thub/cram-space/pull/11) merged T-09 at `e2603d2` on 12 December 2026. **Staff Schedule** supports room edits, fixed hourly slot creation, and blocking or reopening future slots without an active booking. Student browser and JSON availability reflect the changes.
- [PR #12](https://github.com/ed1thub/cram-space/pull/12) merged T-11 at `0989ec7` on 12 December 2026. **Book** creates a Reserved booking in eligible Student search results. Owner cancellation keeps the booking in history and frees the slot for another Student.
- [PR #14](https://github.com/ed1thub/cram-space/pull/14) merged T-14 at `96bc265` on 12 December 2026. **Check in** saves Checked In and the server timestamp for the owner's Reserved booking within the 15-minute window.
- [PR #15](https://github.com/ed1thub/cram-space/pull/15) merged T-15 at `3143744` on 12 December 2026. Staff can review overdue reservations, confirm vacancy and record the release. The booking status and audit event save in the same transaction.
- [PR #16](https://github.com/ed1thub/cram-space/pull/16) merged T-17 at `555d2c1` on 12 December 2026. **Book and check in** gives a different eligible Student the remainder of the original slot after Staff release. Search and JSON share eligibility checks, and the new Checked In booking retains the original slot and release history.
- [PR #17](https://github.com/ed1thub/cram-space/pull/17) merged the T-13 integration verification at `767346c` on 12 December 2026. The integrated Chrome workflow, search and JSON parity, and both SQLite contention checks passed locally. See the [T-13 results](docs/VERIFICATION_STATUS.md#t-13-integrated-workflow).
- [PR #19](https://github.com/ed1thub/cram-space/pull/19) merged the T-16 [local Docker Compose setup](README.md#docker-compose) at `e27c6af` on 12 December 2026. One Django service applies migrations at startup and stores SQLite on a named volume. The trial-archive and persistence results are recorded. T-25 still covers the second team member's clean extraction of the final ZIP under QR-04.
- T-19 verified FR-01 to FR-06 on Windows and a separate GitHub-hosted Linux runner against `767346c`. PR #18 records that run and the audit fixes. The Sprint 1 freeze is on hold pending a second-team-member walkthrough on the revised baseline and the team's decision. See the [T-19 results](docs/VERIFICATION_STATUS.md#t-19-core-integration-and-freeze) and [independent walkthrough](docs/SPRINT_1_CLOSEOUT.md#t-19-independent-walkthrough-and-freeze).
- The PR #7 audit adds database checks for a whole-hour start and exactly 60 elapsed minutes. Together with unique room/start, these prevent same-room overlaps on the hourly grid. T-09 uses these constraints and the existing slot validation.

- T-18's [Week 6 implementation and JSON evidence](docs/SPRINT_1_CLOSEOUT.md#t-18-week-6-implementation-evidence) covers all six requirements on the merged PR #20 baseline. The Weeks 7–8 JSON lab uses its own individual submission.
- T-21 covers the FR-03 and FR-04 browser walkthrough. The booking page labels the current check-in phase, the staff release page shows the deadline beside the vacancy and reason fields, and the claim flow shows the original end time. A rejected claim links back to current availability with the same date and valid capacity filter. Use TC-03-01 through TC-03-03 and TC-04-01 through TC-04-04 for the workflow and QR-03 for usability.
- [PR #29](https://github.com/ed1thub/cram-space/pull/29) merged Gagan's T-21 frontend polish for FR-05 and FR-06 at `02e041c`. The Staff Dashboard, Staff Schedule, room and slot forms, and shared login page use consistent styling, responsive layouts, visible keyboard focus indicators and readable availability labels. Existing server-side permissions, booking rules and database models remain unchanged.

## Merge log

Add a short entry to this section in every PR targeting `main`. Include the task or PR reference, what changed, the checks actually run and any follow-up. See Current state for later status updates. Move older entries to [Project history](docs/PROJECT_HISTORY.md) as this section grows.

- The library scenario preserves existing booking and release history while applying the approved catalogue and Pod fallback to new reservations and claims. See the [verified behavior](docs/VERIFICATION_STATUS.md#library-study-room-verification).
- The [17 December proposal audit](docs/VERIFICATION_STATUS.md#17-december-proposal-audit) cross-checked the six proposal requirements and assessment evidence on merged `02e041c`. Rejected reservations now return to the selected availability filters. All six Chrome workflows and 107 Django tests passed after the fix. Review of the independent T-19 evidence and the team freeze decision are pending.

- PR #6 separates the current handoff from project history, adds the task dependency map and repository instructions, records the lab evidence, and points setup instructions to the merged baseline.
- PR #7 merged on 7 December 2026 (Melbourne time) at `177b50b`. It completes Nur's T-10 browser search and adds hourly slot database checks. Before merging, the updated revision passed the system check, migration drift check, 43 local Django tests and both GitHub workflows. A local upgrade from the earlier schema retained 5 fictional rooms, 280 slots and 1 linked test booking. A same-day rerun added zero rooms and slots. The grader evidence scope is recorded in [docs/VERIFICATION_STATUS.md](docs/VERIFICATION_STATUS.md).
- T-12 adds `GET /api/availability/` with session authentication, date and capacity filters, room and slot fields, and standard reservation eligibility. The system check, migration drift check and all 50 local tests passed, including seven API tests. Individual JSON lab evidence belongs in the coursework space.
- T-08 adds Student booking history, owner-scoped details and conditional cancellation, with the same application role policy used across browser and JSON routes. The system check, migration drift check and 57 Django tests passed locally, including seven new access tests. Re-run the role and ownership checks during T-19.
- T-09 implements FR-05 room and slot controls with the existing schema. The system check, migration drift check and 66 Django tests passed locally. See the [T-09 verification](docs/VERIFICATION_STATUS.md#t-09-staff-room-and-slot-management) for acceptance results and the T-13 follow-up.
- T-11 implements FR-02 reservation, history and cancellation from Student search. The system check, migration drift check and 73 Django tests passed locally. Separate SQLite connections verified competing Student requests and competing Staff block and Student reservation requests. T-13 tracks the team integration review. See the [T-11 verification](docs/VERIFICATION_STATUS.md#t-11-student-reservations).
- The proposal and rubric audit corrected acceptance IDs and merge status, and fixed a seed rerun failure when multiple rooms share a name and location. All 74 Django tests, the migration drift check, fresh SQLite setup, the Chrome smoke test and both local contention checks passed. See [audit evidence and open rubric items](docs/VERIFICATION_STATUS.md#proposal-and-rubric-audit).
- T-14 implements FR-03 standard check-in. The system check, migration drift check and all 81 local tests passed. The Chrome smoke test on staged Melbourne time and the SQLite timestamp check passed. See [TC-03-01 to TC-03-03 results](docs/VERIFICATION_STATUS.md#t-14-student-check-in).
- T-15 implements the staff release part of FR-04. The system check, migration drift check, all 92 local tests and the staged Chrome and SQLite smoke test passed. See [TC-04-01, TC-04-02 and V-06 results](docs/VERIFICATION_STATUS.md#t-15-staff-no-show-release).
- The timed integration audit corrected ambiguous Staff Schedule labels for rooms with the same name. All 94 tests passed. A staged Chrome run verified check-in and vacancy-confirmed release across the same cutoff, and the SQLite query captured the resulting booking and audit rows. See the [timed integration audit](docs/VERIFICATION_STATUS.md#timed-integration-audit).
- T-17 implements FR-04 remaining-time claims with shared browser and JSON eligibility. The system check, migration drift check and all 100 local tests passed. Chrome and SQLite verified the original end time, release history, and one successful claim under contention. See [TC-04-03 and TC-04-04 results](docs/VERIFICATION_STATUS.md#t-17-remaining-time-claims).
- T-13 records the integrated Chrome and file-backed SQLite results for room search, reservation, cancellation, Staff slot controls and access. The system check, migration drift check and all 100 Django tests passed. Eight Student reservation pairs and twelve Staff block and Student reservation pairs preserved a consistent slot state. See the [T-13 verification](docs/VERIFICATION_STATUS.md#t-13-integrated-workflow).
- T-19 records the Windows and Linux browser walkthroughs, SQLite results and timed rehearsals V-05 to V-08 and V-11. The Windows system check, migration drift check and all 100 tests passed. The team walkthrough and freeze approval remain open. See the [T-19 verification](docs/VERIFICATION_STATUS.md#t-19-core-integration-and-freeze).
- The Sprint 1 revision audit added locations to room choices, reservation controls and booking history, and checked the recorded claims against the proposal, SRS, design, rubric and original evidence. The system check, migration drift check, all 102 Django tests and the Windows browser replay passed. The audited code still needs the second-team-member walkthrough and team freeze approval. See the [revision audit](docs/VERIFICATION_STATUS.md#sprint-1-revision-audit).
- T-16 verified a Docker build and startup from an extracted source archive. The system check, migration drift check and all 102 Django tests passed in the container. Chrome verified both demo roles and a reservation that survived container recreation. This was a trial archive. T-25 covers the final source ZIP.
- The 12 December follow-up audit checked merged baseline `e27c6af` against the proposal and assignment description, reconciled the SRS and workbook references, and distinguished the Sprint 1 walkthrough from final QR-04 package verification. Student and Staff views now label both ends of the repeated Melbourne hour, with a regression test covering Student search, booking details, My bookings and Staff Schedule. The system check, migration drift check, fresh SQLite migration, sample seed and seed rerun, and all 103 local Django tests passed. See the [audit evidence](docs/VERIFICATION_STATUS.md#12-december-main-audit).
- The [Sprint 1 closeout](docs/SPRINT_1_CLOSEOUT.md) records T-03, T-05 and T-18 Week 6 on merged `72027f0`. Docker passed the system check, migration drift check and all 103 tests. The Windows Chrome walkthrough and JSON access and validation checks passed. Individual coursework and the formal team freeze remain separate.
- T-21 updates the FR-03 and FR-04 check-in, release and claim screens. The system check, migration drift check and all 104 Django tests passed locally over baseline `4038f29`. A staged Windows Chrome run replayed all six requirements with fictional records and confirmed SQLite integrity. The updated timed workflow passed keyboard action checks and fit 1440 px and 390 px viewports without horizontal overflow. Competing claims returned HTTP 302 and 409, and the original slot end and Staff release audit remained intact.
- T-19 repository cleanup puts Docker first in the README, records the independent walkthrough steps, and removes unused scaffolding. The clean Docker export passed the system check, migration drift check, all 104 Django tests and HTTP checks for all six requirements with staged timing for FR-03 and FR-04. The independent team walkthrough and formal freeze decision remain pending.
- T-19 adds a dedicated Docker walkthrough and reviewer checklist for all six requirements. The isolated service uses staged Melbourne time, fictional rooms and a separate SQLite volume. The clean Docker export passed the system check, migration drift check, all 105 Django tests, and HTTP checks for FR-01 through FR-06. A recreated container preserved the clock and audit, and a new project started clean at 09:55. The second-team-member walkthrough and team freeze decision remain pending.
- The 15 December proposal review adds diagrams for the implemented components and routes, reconciles planning attributions and fixes the staff slot start check and dashboard cache headers. Fresh Docker migrations and seed rerun passed. All 106 Django tests passed, and the staged Chrome walkthrough passed all six requirements. See the [review record](docs/VERIFICATION_STATUS.md#15-december-proposal-and-repository-review).
- The [Sprint 2 proposal cross-check](docs/VERIFICATION_STATUS.md#sprint-2-proposal-cross-check) reviewed merged `ad8d804`, clarified the second-machine handoff, and added mobile viewport settings to both dashboards. A fresh Docker run passed all six scripted HTTP workflows, SQLite integrity, system and migration checks, and all 106 tests. The independent team walkthrough, freeze decision and final assessment evidence remain open.
- The [T-21 Week 1 check](docs/VERIFICATION_STATUS.md#t-21-week-1-keyboard-and-timing-check) verified FR-03 and FR-04 timing, keyboard actions and viewport fit. Invalid Staff release submissions now focus the first invalid field. The staged Chrome replay, Django system check, migration drift check and all 106 tests passed in Docker.
- Clarified Sprint 2 scope from the project proposal and team backlog. The shared T-18 checks cover the Student availability API and the browser workflows. The Django system check, migration drift check, seven focused availability API tests and all 106 tests passed on the `d1e9860` baseline.
- The [T-18 Sprint 2 project verification](docs/VERIFICATION_STATUS.md#t-18-sprint-2-shared-project-verification) passed on merged `2ffb632`. Chrome replayed all six proposal workflows and matched 13 browser and JSON states. SQLite retained the staff release audit and original slot end, and all 106 tests passed in Docker.
- T-21 extends frontend polish to FR-05 and FR-06 over baseline `2ffb632`. Added a shared stylesheet and improved the login, Staff Dashboard, Staff Schedule and room and slot forms. Local Windows Docker verification passed the Django system check, migration drift check and all 106 regression tests in 9.936 seconds. Manual browser, form validation, slot status, responsive layout and keyboard checks were reported satisfactory by Gagan. PR #29 merged into `main` at `02e041c`.
- The [T-21 local timing and contention regression](docs/VERIFICATION_STATUS.md#t-21-local-timing-and-contention-regression) passed on merged `02e041c`. Docker passed all 106 tests. Competing claims returned HTTP 302 and HTTP 409 and preserved one active booking, the release audit and the original slot end. The independent T-19 evidence review and team freeze decision remain pending.
