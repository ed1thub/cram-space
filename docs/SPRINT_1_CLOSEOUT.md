# Sprint 1 use-case and implementation closeout

Reviewed against merged revision `72027f0` on 12 December 2026 (Melbourne time). Figure numbers below refer to the planning SRS. The parity check is TC-01-04 in the shared SRS v6 and US-01-AC04 in the product backlog, as reconciled in PR #20.

## T-03 Student use cases

| Use case | Diagram review and implemented flow | Evidence |
| --- | --- | --- |
| UC-01 · FR-01 · Figure 3 | The Student enters a Melbourne date and minimum capacity. Invalid fields show errors. Valid input returns matching slots or an empty state. Availability hides booking-holder identity. An eligible released slot offers a claim to the signed-in Student. The written alternate flow specifies empty results, and BR-06 specifies claim eligibility. | TC-01-01 to TC-01-03 in `rooms/test_search.py`. TC-01-04 / US-01-AC04 in `rooms/test_availability_api.py` and the browser and JSON replay. |
| UC-02 · FR-02 · Figure 4 | Keep the read and write paths separate. Opening My bookings displays owned records. Reserving a future open slot or cancelling an owned future reservation uses a POST. A stale or competing reservation shows an unavailable message and a return link to search. A cancellation remains in history and frees the slot. | TC-02-01, TC-02-03 and TC-02-04 in `bookings/test_reservations.py`. TC-02-02 in the [T-13 contention results](VERIFICATION_STATUS.md#t-13-integrated-workflow). |

## T-05 Staff and access use cases

| Use case | Diagram review and implemented flow | Evidence |
| --- | --- | --- |
| UC-05 · FR-05 · Figure 7 | Staff can add and edit rooms with positive capacity and create fixed hourly slots. The slot action guard checks that the slot is in the future and has no active booking. On success, the schedule and Student availability reflect the change. The diagram's rejection branch also covers started and elapsed slots and preserves existing reservations. | TC-05-01 to TC-05-03 in `rooms/test_staff_schedule.py`. The competing reserve and block case is in the [T-13 results](VERIFICATION_STATUS.md#t-13-integrated-workflow). |
| UC-06 · FR-06 · Figure 8 | Valid Student or Staff credentials open the corresponding dashboard. Protected routes recheck role and, for Student booking actions, ownership. Invalid credentials create no session. Signed-out browser access redirects to login, Student requests for Staff actions receive HTTP 403, and another Student's booking receives HTTP 404. Include sign-out as the end of the authenticated session. | TC-06-01 to TC-06-03 in `accounts/tests.py` and `bookings/test_access.py`. The API suite covers denied requests to the JSON endpoint. |

The shared review closes the repository work for T-03 and T-05. The allocated owners retain their own lab documents and Moodle receipts under T-26.

## T-18 Week 6 implementation evidence

| Requirement | Implementation | Evidence to use for the Week 6 record |
| --- | --- | --- |
| FR-01 · search and availability JSON | `rooms/views.py`, `rooms/availability.py`, `rooms/api.py` | Filtered search, matching availability and actions in browser and JSON, and an invalid-filter and empty JSON result. |
| FR-02 · reservation, history and cancellation | `bookings/views.py`, `bookings/models.py` | Create, cancel and rebook a future slot. The original cancellation remains in SQLite. |
| FR-03 · Student check-in | `bookings/views.py` | Check-in just before minute 15. Early, late and non-owner attempts rejected. |
| FR-04 · vacancy-confirmed release and remaining-time claim | `bookings/views.py`, `bookings/models.py` | Staff audit record, claim by a different Student and the preserved slot end. Competing claims returned one HTTP 302 and one HTTP 409. |
| FR-05 · Staff room and slot controls | `rooms/views.py`, `rooms/forms.py` | Add and edit a room, add an hourly slot, block and reopen it, and observe Student availability. |
| FR-06 · role and ownership checks | `accounts/roles.py`, `accounts/views.py`, `bookings/views.py` | Both dashboards, cross-owner and cross-role denials, and protected access after sign-out. |

### Available JSON scope

The implemented JSON interface is the signed-in Student's read-only `GET /api/availability/?date=YYYY-MM-DD&min_capacity=4`. Valid filters return `slots`, including an empty list when there are no matches. Each entry holds room and slot data, the Melbourne timestamps, availability and `eligible_actions`. The API omits the booking-holder identity. The replay verified HTTP 400 for invalid filters, HTTP 403 for Staff and signed-out requests and HTTP 405 for POST from an authenticated Student with a valid CSRF token.

Week 7–8 JSON lab scope and each member's submission remain later coursework. The shared capture and current endpoint cover the Sprint 1 implementation portion. The second-team-member walkthrough and formal Sprint 1 freeze decision stay with the team's integration record. T-25 covers the separate Week 11 final ZIP repeatability check.

## T-19 independent walkthrough and freeze

The integration baseline has passed. The 14 December sprint review records the independent walkthrough and team freeze decision as pending. A second team member runs the current baseline on a second machine and sends the results to Nur before the team records its decision.

1. Record the commit with `git rev-parse --short HEAD`, the machine and the verification environment. Follow the [Docker setup](../README.md#docker-compose) with fictional accounts and a separate local Compose project for the walkthrough.
2. Reserve two different rooms before the same hourly slot starts. Use one for owner check-in and leave the other unchecked for the no-show scenario. Check in during the first 15 minutes. From minute 15, release the unchecked booking and have a different student claim it before the original end.
3. Record each result alongside the expected behavior below. Capture links to actual evidence, and give any failure an owner and next check. Nur uses the independent record to confirm the baseline and capture the team's freeze decision.

| Requirement | Expected behavior |
| --- | --- |
| FR-01 | Filter by local date and minimum capacity. Compare matching slots and eligibility with the availability JSON. |
| FR-02 | Reserve a future slot, reject a competing booking, and cancel before the start. Check that history retains the cancellation and the slot is available again. |
| FR-03 | The owner can check in from the slot start until minute 15, exclusive. |
| FR-04 | Staff confirm vacancy and release at or after minute 15. Another student can claim the remaining time. The original end and staff audit are preserved. |
| FR-05 | Add or edit a room and block or reopen a future unreserved slot. Confirm the student view updates and an active booking prevents blocking. |
| FR-06 | Sign in as both roles. Confirm a student cannot access staff actions or another student's booking. |

Record the result as requirement, revision, machine, expected result, observed result, pass/fail and evidence link. Keep personal evidence in the coursework space. T-25 repeats a clean extraction check on the final submission ZIP.
