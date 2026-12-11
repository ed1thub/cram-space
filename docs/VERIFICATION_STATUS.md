# Sprint 1 verification status

Proposal, SRS, design and marking rubric cross-checked on 12 December 2026 (Melbourne time). The proposal records the team's report of topic approval. Local runs use fictional rooms, slots and accounts.

- The merged Django baseline includes shared models, migrations, demo seeding and Student and Staff sign-in, sign-out and dashboard gates. [Baseline PR #2](https://github.com/ed1thub/cram-space/pull/2)
- [PR #7](https://github.com/ed1thub/cram-space/pull/7) merged T-10 room search and the hourly slot checks on 7 December 2026 (Melbourne time) at `177b50b`.
- [PR #12](https://github.com/ed1thub/cram-space/pull/12) merged T-11 at `0989ec7`. Its [Django CI run](https://github.com/ed1thub/cram-space/actions/runs/48802534195) verified setup, migrations, seeding and the test suite. Later audit results below include the seeder fix.

| Requirement | Verified evidence for the merged features | Remaining verification |
| --- | --- | --- |
| FR-01 room search | TC-01-01 filters and TC-01-03 invalid and empty results. TC-01-02 standard booking eligibility. Product backlog check US-01-AC04 covers browser and JSON parity and privacy. | TC-01-02 claim eligibility after T-17 and T-19. |
| FR-02 reservations and cancellation | T-11 verifies reservation, history, cancellation, cutoffs and competing writes on local SQLite. | T-13 team integration review. |
| FR-03 student check-in | T-14 exercises TC-03-01 to TC-03-03 through the check-in route. Chrome confirms the owner workflow and stored timestamp. | T-19 integration with staff release and the two-machine demonstration. |
| FR-04 staff release and claim | T-15 verifies vacancy-confirmed release, the Staff audit record and retention of the original booking under TC-04-01 and TC-04-02. | T-17 implements remaining-time claims and verifies TC-04-03 and TC-04-04. T-19 integrates the workflow and demonstrates it on two machines. |
| FR-05 staff room and slot management | T-09 verifies staff room and slot changes, timing, active booking protection and Student availability. T-11 exercises competing block and reservation requests against both routes. | T-13 team integration review. |
| FR-06 access | Student and Staff dashboard access gates, sign-out, and T-10 Student-only route access. | See the T-08 checks below for booking ownership. T-19 retests access through the integrated staff and student workflows. |

## T-12 availability JSON

T-12 passed product backlog check US-01-AC04 locally before PR #9 merged. It maps to SRS TC-01-03 and QR-02. The same Student account and filters returned the same slots and availability statuses in the browser and JSON. The API suite also verified Melbourne date and offset handling across daylight saving, missing and invalid filters, empty results, role enforcement, read-only requests, and the absence of booking-holder data. All 50 Django tests passed locally, including seven API tests. Claim eligibility remains with T-19 and hosted verification remains with Sprint 2.

## T-08 role and ownership checks

The T-08 revision passed 57 local Django tests, including seven new booking access tests.

| Acceptance check | Observed local result |
| --- | --- |
| TC-06-01 | Existing Student and Staff sign-in and dashboard tests passed. The booking access suite also verified invalid credentials create no authenticated session. |
| TC-06-02 | A Student received 403 for the Staff dashboard. Another student's booking was absent from history. Direct detail and cancellation requests returned 404 and left the record unchanged. The owner could cancel a future reservation once through a CSRF-protected POST. |
| TC-06-03 | After sign-out, browser booking requests redirected to sign-in and availability JSON returned 403. A signed-out cancellation request left the record unchanged. |

Repeat these checks during T-19 after release and claim are added.

## T-09 staff room and slot management

The system check, migration drift check and 66 Django tests passed on Windows with Python 3.13.14, Django 5.2.20 and SQLite. Nine tests exercise the Staff Schedule routes. The workflow uses the existing room, slot and booking schema.

On 12 December 2026 (Melbourne time), a local Chrome run used a fresh SQLite database with 5 fictional rooms, 280 seeded slots and separate Staff and Student sessions. Room add and edit, slot creation, block and reopen, Student browser and JSON status, rejection of a block on a reserved slot, and Student denial of Staff Schedule all passed.

| Acceptance check | Observed local result |
| --- | --- |
| TC-05-01 | A Staff member added a room and updated its details. Nonpositive capacity was rejected on add and edit. The existing reservation retained its slot, student and status. |
| TC-05-02 / AC-15 | Staff blocked and reopened a future slot. Student search and JSON changed from Blocked to Available, and JSON restored reservation eligibility. Release history and its audit record were preserved. |
| TC-05-03 / AC-16 | The slot update rejected an active reservation, a checked-in booking and a slot at or after its start. A file-backed SQLite check with two connections committed a reservation while the Staff update was pending. The slot stayed open and the reservation stayed active. The T-11 checks below exercise both application routes. |
| AC-17 | The staff form created an adjacent 60-minute slot and rejected a duplicate start and an off-grid start. |
| AC-14 | Student and mixed-role accounts received HTTP 403 for staff routes. Signed-out requests redirected to sign-in. Slot changes required a valid action and a CSRF-protected POST. |

## T-11 student reservations

The system check, migration drift check and all 73 Django tests passed on Windows using Python 3.13.14, Django 5.2.20 and SQLite. Seven new tests cover the Student booking action and its interaction with cancellation, availability and Staff slot controls. On 12 December 2026 (Melbourne time), a Chrome smoke test with one fictional Staff account and two fictional Student accounts passed block, reopen, reservation, history, cancellation, rebooking and JSON availability checks.

| Acceptance check | Observed local result |
| --- | --- |
| TC-02-01 / AC-02 | A Student booked an eligible slot from room search. The Reserved booking appeared in the owner's details and My bookings. |
| TC-02-02 / AC-18 | Eight pairs of competing Student requests against a file-backed SQLite database each produced one successful reservation, one HTTP 409 and one active booking. |
| TC-02-03 / AC-05 / AC-06 | The owner cancelled a future reservation and it stayed in history. Another Student saw it become available in search and JSON and could reserve it. Requests from another Student and cancellation at the start time were rejected. |
| TC-02-04 / AC-03 / AC-04 | Blocked, Reserved, Checked In and started slots offered no Book action. Direct submissions returned HTTP 409. A submission that reached the start time after the eligibility check rolled back. |
| AC-20 | Twelve pairs of simultaneous Staff block and Student reserve requests exercised both routes. Both winning outcomes occurred. No slot ended both blocked and actively booked. |

## T-14 student check-in

| Acceptance check | Observed local result |
| --- | --- |
| TC-03-01 / AC-07 | Separate Reserved bookings accepted a check-in at slot start and 1 millisecond before the cutoff. Each stored Checked In and the server timestamp on the existing booking. |
| TC-03-02 / AC-08 | A check-in 1 millisecond before start, at minute 15 and after the window returned HTTP 409. Each booking stayed Reserved with an empty check-in timestamp. |
| TC-03-03 | A different Student got HTTP 404 and Staff got HTTP 403. A repeat returned HTTP 409 and preserved the original timestamp. The route required a CSRF-protected POST. |

Chrome 158 used a disposable SQLite database, fictional accounts and a staged 10:00 am Melbourne clock. The owner navigated from My bookings, activated Check in with the keyboard and saw the confirmation and timestamp. Early, late and repeated requests were rejected in the browser. A database check confirmed the recorded timestamp and the untouched ineligible bookings. The screenshots and run log are in the private T-14 evidence folder.

## T-15 staff no-show release

| Acceptance check | Observed local result |
| --- | --- |
| TC-04-01 / AC-10 | Staff released a Reserved booking at minute 15 and another one 1 millisecond before slot end. The original booking kept its owner and slot. Staff Schedule linked to the audit record with the acting Staff member, server timestamp and required reason. The owner saw Released in history. |
| TC-04-02 / AC-09 | Releases before minute 15, at or after slot end, or for Checked In, Cancelled or Released bookings were rejected. Missing vacancy confirmation or reason, a missing CSRF token and non-Staff requests were denied. |
| V-06 | A failed audit insert rolled back the status update. A release whose audit timestamp reached slot end rolled back both writes. A repeat preserved the original audit record. |

Chrome 158 used fictional accounts and a disposable SQLite database with a staged 10:15 am Melbourne clock. The Staff workflow, Student history, role denial and rejected submissions passed. Two simultaneous Staff requests produced one redirect, one HTTP 409 and one audit record for the contested booking. Screenshots and the run log are in the private T-15 evidence folder.

## Proposal and rubric audit

The audit run started from merged revision `0989ec7` and includes the seeding correction. On Windows with Python 3.13.14 and Django 5.2.20, the system check, migration drift check and all 74 tests passed. Fresh SQLite migrations applied, seeding created five rooms and 280 slots, a same-day rerun skipped all 280, and SQLite reported database integrity as OK.

Chrome 158 verified Student search, reservation, history and cancellation, Staff block and reopen, a rejected stale reservation and JSON parity. Keyboard activation was exercised for booking, cancellation and blocking. Screenshots, a JSON response and the run log are in the private audit evidence folder. The file-backed SQLite rerun produced eight Student races with exactly one active booking each. Twelve Staff block versus Student reserve races preserved the invariant and exercised both winning outcomes. This is local evidence for T-13 team review.

| Rubric criterion | Evidence available and still needed |
| --- | --- |
| SRS (3) | The planning SRS has six requirements, a data dictionary, system context, use cases, activity diagrams and acceptance checks. Use the SRS and product backlog IDs in the traceability record. |
| Design (3) | The planning design has component, ERD and navigation diagrams. The live entry points are the Student and Staff dashboards. The release and claim diagrams describe planned workflows. |
| Implementation (4) | The audit captured current interface screenshots and observed tests for available routes. The final report still needs database implementation screenshots, remaining workflow screenshots and SRS-linked results. |
| Code structure (5) | The tracked source contains the `accounts`, `rooms` and `bookings` apps, settings, templates, migrations and tests. Verify the final ZIP from a clean extraction under T-25. |
| Correctness (20) | The local suite and contention runs cover standard check-in and vacancy-confirmed release. Remaining-time claims still need end-to-end checks. QR-03 needs a complete keyboard walkthrough and QR-04 needs a current second-member run. |
| Innovation (5) | Official university policies support the no-show comparison. Staff vacancy confirmation and audit recording have browser and database evidence. The same-slot claim remains planned under T-17. |
| Demonstration (10) | The local evidence covers the available workflows. The assignment calls for a live test of all six requirements, including the timed flows, using fictional data. |

The assessed report also requires at least five suitable IEEE references with working links and acknowledgement of assistance. The two university policy sources in the SRS support the comparison. The final reference list, team contribution evidence, hosted results and submission receipt remain open.
