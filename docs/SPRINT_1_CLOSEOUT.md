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

At the reviewed Sprint 1 revision, the JSON interface is the signed-in Student's read-only `GET /api/availability/?date=YYYY-MM-DD&min_capacity=4`. Valid filters return `slots`, including an empty list when there are no matches. Each entry holds room and slot data, the Melbourne timestamps, availability and `eligible_actions`. The API omits the booking-holder identity. The replay verified HTTP 400 for invalid filters, HTTP 403 for Staff and signed-out requests and HTTP 405 for POST from an authenticated Student with a valid CSRF token.

Weeks 7–8 JSON lab evidence belongs to individual coursework. The shared project verifies the proposal’s availability endpoint and browser workflows. The second-team-member walkthrough and formal Sprint 1 freeze decision stay with the team's integration record. T-25 covers the separate Week 11 final ZIP repeatability check.

## T-19 independent walkthrough and freeze

The revised Sprint 2 plan sets merged revision [`ad8d804`](https://github.com/ed1thub/cram-space/commit/ad8d804fc898016b8d40ca86d04c33341949f2ec) as the Docker handoff baseline. Gagan conducted the independent Windows Docker walkthrough on the staged 17 December 2026 Melbourne date. On 21 December, Nur inspected all 22 supplied screenshots and the original terminal log, accepted the technical walkthrough with evidence limitations and approved the historical freeze of `ad8d804` as team lead. On 22 December, Nur reported team acknowledgement of the freeze. The formal team review remains pending.

The terminal log identifies the isolated Windows Docker project, staged clock and clean `ad8d804` checkout. It records passing Django system and migration drift checks, five rooms and 280 slots, and both 106-test runs (12.577 and 10.986 seconds). Screenshots substantiate matching browser/JSON availability, empty results, cancellation and rebooking, check-in at 10:05, closure at 10:15, the staff release audit, original-student claim denial, other-student claim eligibility, staff room creation and editing, blocking, and role and ownership denials.

The actual claim completion at 10:20, retained 11:00 end and post-recreation persistence counts are transcribed observations in Gagan's archive README. Original claim confirmation, reopened student availability, post-logout redirection and active-booking block-rejection screenshots or raw persistence outputs were not supplied separately. The automated suite corroborates these workflows, and the separate verification record referenced by the archive may be supplied for completeness. No independent concurrent-request stress or row-by-row persistence replay is claimed for this historical return. Evidence files and the accepted freeze decision are retained in the coursework space. The subsequent [merged-main regression](VERIFICATION_STATUS.md#21-december-sprint-2-closeout-verification) provides fresh evidence for the current library workflow.

### Start the Docker walkthrough

From the agreed T-19 revision, start Docker and run these commands from the repository root:

```sh
git rev-parse --short HEAD
docker compose -f compose.t19.yaml up --build -d
```

Open [http://127.0.0.1:8001/](http://127.0.0.1:8001/). After the sign-in page loads, create fictional local accounts and read the demo date:

```sh
docker compose -f compose.t19.yaml exec web python manage.py seed_accounts
docker compose -f compose.t19.yaml exec web python -m config.t19_demo status
```

Keep the fictional passwords local. Use the date printed by `status` throughout the walkthrough. On a fresh volume the clock starts at **09:55 Melbourne time** and the five demo rooms are seeded for that date. Use `student_demo`, `student_demo_2`, and `staff_demo`, signing out between roles or keeping them in separate browser profiles.

### Run the six requirements

**At 09:55**, use the demo date from `status`:

- **FR-01**. As a student, search with minimum capacity 6. Check that the displayed rooms meet the filter and that their slot states agree with `/api/availability/?date=YYYY-MM-DD&min_capacity=6`. Also try a date or capacity with no results.
- **FR-02**. As `student_demo`, book **Study Room C at 11:00**, open it in **My bookings**, and note its detail URL. As `student_demo_2`, check that the slot is Taken. Sign back in as the owner and cancel it. Confirm the cancelled entry is retained and the other student can book the same slot.
- **FR-05**. As staff, add a room, edit its capacity and create a **12:00** slot for it. Block and reopen it, checking student availability after each change. Try to block an actively reserved future slot from the schedule and verify the block action is unavailable.
- **FR-06**. Check both dashboards and sign-out. As `student_demo_2`, confirm that `/rooms/staff/` is denied. Open the URL saved for `student_demo` in FR-02 and confirm it returns HTTP 404. Sign out and check that the dashboard redirects to sign-in.
- Prepare **FR-03 and FR-04**. Set minimum capacity to 4. As `student_demo`, book **Study Room A at 10:00** and **Study Room B at 10:00**. At 09:55, confirm Check in is unavailable for A and Staff Schedule offers no release for B.

Wait for each browser action to finish before advancing the clock. Refresh the relevant page after each command.

1. **FR-03 at 10:05**. Run the command below. In **My bookings**, check in to Room A as its owner. Verify the booking shows **Checked In** and the recorded time is 10:05. Leave Room B unchecked.

   ```sh
   docker compose -f compose.t19.yaml exec web python -m config.t19_demo check-in
   ```

2. **FR-04 at 10:15**. Run the command below. Confirm the Room B owner can no longer check in. As staff, open **Staff Schedule** for the demo date and choose **Review overdue reservation** for Room B. Confirm vacancy, enter a fictional reason, and release it. Verify the audit shows who released it, when and why. Room A should have no release action.

   ```sh
   docker compose -f compose.t19.yaml exec web python -m config.t19_demo release
   ```

3. **FR-04 at 10:20**. Run the command below. Check that the original student sees **Released** in history and has no claim action. As `student_demo_2`, search again, choose **Book and check in** for Room B, and confirm **Checked In** through the original **11:00** end.

   ```sh
   docker compose -f compose.t19.yaml exec web python -m config.t19_demo claim
   ```

### Record the independent result

Copy this record into the team coursework space and fill in the observed results. Use **Pass**, **Fail**, or **Blocked**. Link a screenshot or test output for each row. Keep passwords and personal coursework evidence out of Git.

- Reviewer and machine:
- Run date and Docker version:
- Git revision and demo date:
- Open defects, owner and next check:
- Team freeze decision and date (Nur completes after the independent review):

| Requirement | Expected result | Observed result | Outcome | Evidence |
| --- | --- | --- | --- | --- |
| FR-01 | Correct date and capacity results, matching JSON and an empty result case | | | |
| FR-02 | A single active booking, cancellation retained in history and successful rebooking | | | |
| FR-03 | Check-in unavailable before the start, accepted at 10:05 and closed at 10:15 | | | |
| FR-04 | Vacancy-confirmed release and audit at 10:15, different student claims at 10:20 and the 11:00 end is intact | | | |
| FR-05 | Room add/edit and slot creation work. Block/reopen updates student availability and an active booking prevents a block | | | |
| FR-06 | Both roles sign in. Staff actions and another student’s booking are denied to a student. Sign-out closes the session | | | |

Stop the walkthrough with `docker compose -f compose.t19.yaml down`. The project keeps its fictional results and clock. To rehearse from a clean slate, stop this run and start a new project with a fresh name, for example `docker compose -p cram-space-t19-repeat -f compose.t19.yaml up --build -d`. Use the same `-p` value for all commands on that run. If port 8001 is busy, set `CRAM_SPACE_T19_PORT` before startup. This walkthrough is T-19. T-25 verifies the final source ZIP separately.
