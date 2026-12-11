# Sprint 1 verification status

Scope reviewed on 6 December 2026 (Melbourne time). The approved topic is a campus study room booking system. The local demonstration uses fictional rooms, slots and accounts.

- The merged Django baseline includes shared models, migrations, demo seeding and Student and Staff sign-in, sign-out and dashboard gates. [Baseline PR #2](https://github.com/ed1thub/cram-space/pull/2)
- [PR #7](https://github.com/ed1thub/cram-space/pull/7) merged T-10 room search and the hourly slot checks on 7 December 2026 (Melbourne time) at `177b50b`.
- The 43 passing Django tests include existing baseline tests, eight T-10 tests and two slot-audit tests. This count is a suite result. The acceptance checks below show which user workflows have evidence.

| Requirement | Verified evidence for the merged features | Remaining verification |
| --- | --- | --- |
| FR-01 room search | TC-01-01 date and capacity filters. TC-01-03 invalid and empty results and booking-holder privacy. T-11 verifies that reservation and cancellation update browser search and JSON. | T-19 checks claim eligibility. See the T-12 verification below for TC-01-04 browser/JSON parity. |
| FR-02 reservations and cancellation | T-11 verifies reservation, history, cancellation, cutoffs and competing writes on local SQLite. | T-13 team integration review. |
| FR-03 student check-in | Shared model can record the timestamp and Checked In status. | T-14 ownership, timing, repeat and unauthorised actions. |
| FR-04 staff release and claim | Shared models link a release audit record to the original booking. Model fixtures retain that record when another booking uses the slot. | T-15 staff permission, vacancy and timing checks, and atomic release. T-17 same-slot claim and expiry. |
| FR-05 staff room and slot management | T-09 verifies staff room and slot changes, timing, active booking protection and Student availability. T-11 exercises competing block and reservation requests against both routes. | T-13 team integration review. |
| FR-06 access | Student and Staff dashboard access gates, sign-out, and T-10 Student-only route access. | See the T-08 checks below for booking ownership. T-19 retests access through the integrated staff and student workflows. |

## T-12 availability JSON

T-12 passed TC-01-04 locally before PR #9 merged. The same Student account and filters returned the same slots and availability statuses in the browser and JSON. The API suite also verified Melbourne date and offset handling across daylight saving, missing and invalid filters, empty results, role enforcement, read-only requests, and the absence of booking-holder data. All 50 Django tests passed locally, including seven API tests. Claim eligibility remains with T-19 and hosted verification remains with Sprint 2.

## T-08 role and ownership checks

The T-08 revision passed 57 local Django tests, including seven new booking access tests.

| Acceptance check | Observed local result |
| --- | --- |
| TC-06-01 | Existing Student and Staff sign-in and dashboard tests passed. The booking access suite also verified invalid credentials create no authenticated session. |
| TC-06-02 | A Student received 403 for the Staff dashboard. Another student's booking was absent from history. Direct detail and cancellation requests returned 404 and left the record unchanged. The owner could cancel a future reservation once through a CSRF-protected POST. |
| TC-06-03 | After sign-out, browser booking requests redirected to sign-in and availability JSON returned 403. A signed-out cancellation request left the record unchanged. |

These checks cover the current local routes. Complete the integrated V-08 retest during T-19 as staff management, reservation, check-in, release and claim are added.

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

## Repeatable verification

The system check, model migration check and full suite passed on Windows using Python 3.14.3 and Django 5.2.20. The database upgrade test started from the earlier schema and preserved 5 fictional rooms, 280 slots and one linked test booking. A same-day seed rerun skipped all existing slots. These checks used a disposable SQLite database.

The Django baseline and Project context GitHub workflows passed on the PR revision before merge. The Django workflow ran the system check, migration check, fresh migration, slot seeding and test suite. The class demo should test all six requirements. Record the actual results and evidence by requirement as each workflow is built.
