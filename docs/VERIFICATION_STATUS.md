# Project verification status

The library pilot follows the [team-selected library specification](superpowers/specs/2026-12-17-library-study-rooms-design.md). Verification records retain the scope and status at each tested revision, including historical pending decisions. Verification runs use fictional rooms, slots and accounts. V-series IDs identify project scenarios. The SRS uses TC and QR IDs, and the product backlog uses US acceptance IDs. The [Sprint 2 closeout](#21-december-sprint-2-closeout-verification) supersedes earlier T-19 freeze status. See the [Sprint 3 review](#supervisor-perspective-repository-audit) for the most recent repository checks and remaining assessment evidence.

- The merged Django baseline includes shared models, migrations, demo seeding and Student and Staff sign-in, sign-out and dashboard gates. [Baseline PR #2](https://github.com/ed1thub/cram-space/pull/2)
- [PR #7](https://github.com/ed1thub/cram-space/pull/7) merged T-10 room search and the hourly slot checks on 7 December 2026 (Melbourne time) at `177b50b`.
- [PR #12](https://github.com/ed1thub/cram-space/pull/12) merged T-11 at `0989ec7`. Its [Django CI run](https://github.com/ed1thub/cram-space/actions/runs/48802534195) verified setup, migrations, seeding and the test suite. Later audit results below include the seeder fix.

| Requirement and module | Verified local evidence | Class demo step |
| --- | --- | --- |
| FR-01 room search · `rooms` | TC-01-01 filters and TC-01-03 invalid and empty results. T-19 confirms per-Student claim eligibility in browser and JSON for TC-01-02, and parity and privacy for shared SRS v6 TC-01-04 and US-01-AC04. | Compare browser and JSON, including a released slot for two Student accounts. |
| FR-02 reservations and cancellation · `bookings` | T-11 covers cutoffs. T-13 verifies competing writes on SQLite. T-19 verifies reservation, history, cancellation and rebooking together. | Reserve, reject a second request for the slot, cancel and show availability restored. |
| FR-03 student check-in · `bookings` | T-14 exercises TC-03-01 to TC-03-03. T-19 confirms the owner workflow, cutoff and persisted timestamp on Windows and Linux. | Check in before minute 15 and show an ineligible attempt. |
| FR-04 staff release and claim · `bookings` | T-15 and T-17 cover TC-04-01 to TC-04-04. T-19 replays the Staff audit, same-slot claim and competing requests in the combined workflow. | Confirm vacancy, switch to a different Student, claim the remainder and show the retained audit. |
| FR-05 staff room and slot management · `rooms` | T-09 verifies timing and active booking protection. T-13 verifies competing block and reservation writes. T-19 verifies room and slot forms and Student availability. | Edit a room and show a Staff block and reopen in Student availability. |
| FR-06 access · `accounts` and protected routes | T-19 repeats role and ownership checks from T-08 across the integrated workflow. | Sign in under both roles and show a denied Staff action and another Student's booking denial. |

## 21 December Sprint 2 closeout verification

The final merged development revision [`d710131`](https://github.com/ed1thub/cram-space/commit/d710131d2f358563392d421623901b6a5e415a3c) includes [PR #35](https://github.com/ed1thub/cram-space/pull/35). Nur accepted Gagan's independent historical T-19 return and approved the freeze of `ad8d804` as team lead. The [independent review](SPRINT_1_CLOSEOUT.md#t-19-independent-walkthrough-and-freeze) records the limitations. The following local current-main results are a separate staged regression on 22 December 2026 Melbourne time, conducted on 21 December using Chrome 159.0.8154.108, Docker Engine 29.9.3 and Compose 5.7.0.

- Fresh Docker seeding created 40 rooms and 2,520 slots. System and migration drift checks passed, and all 143 tests passed in 19.733 seconds.
- The browser and JSON matched 23 comparisons across both campuses, party sizes, hour filters, empty results, availability changes and claim eligibility. Invalid selections returned HTTP 400. Assignment privacy was preserved.
- A reservation was cancelled, retained and rebooked by a different Student. Twelve concurrent reservations for seven Pods returned seven HTTP 302 responses and five HTTP 409 responses with distinct accepted bookings. Duplicate submission of a single confirmation returned two HTTP 302 responses to the same booking.
- The early and cutoff check-in attempts returned HTTP 409. The first Pod owner checked in at 10:05. At 10:15 Staff released the second Pod after vacancy confirmation and reason validation. Its original Student was ineligible to claim. At 10:20 two other Students competed, one succeeded and one received HTTP 409. The original Released and replacement Checked In bookings share the slot and retained 11:00 end. The audit recorded actor, reason and 10:15 time.
- Staff room editing, slot creation, block and reopen were replayed. A forced block of an active reservation returned to the schedule with the rejection message. Browser and JSON availability changed from seven to six Pods and back to seven. Current automated coverage includes creating rooms and competing reserve/block writes. Both role sessions, cross-role and ownership denials and sign-out were verified.
- SQLite integrity returned `ok` and no active slot had duplicate bookings. Container recreation changed the container ID and retained the exact captured 13 booking rows and one release event, 40 rooms, 2,521 slots (one new staff-created slot) and the 10:20 clock. Sign-in returned HTTP 200 after recreation.

The local replay and individual evidence files are retained in the team coursework space. Technical development, the local integrated regression and the team lead's T-19 freeze decision are complete. Other members' evidence and acknowledgement, the scheduled 4 January review, and the later final assessment and independent ZIP delivery checks remain separate work.

## 20 December front-end polish

The frontend polish starts from merged `1e7d62a`. It installs the free ReUI Frame, Badge and Alert registry sources with their MIT license, renders their markup into autoescaped Django partials, and compiles the component stylesheet without a runtime React bundle. A clean npm lockfile install, TypeScript check, repeat generation and comparison of the generated assets passed. The Python-only Docker service served the generated CSS successfully.

The final image passed Django system and migration checks, fresh migrations, seed and same-day repeat seed checks, and all 138 automated tests. The Chrome 159 staged replay on 21 December 2026 covered all six requirements, concurrent submission of the same confirmation, expiry status, native JavaScript-disabled reservation and cancellation, fine-pointer feedback, keyboard-immediate and reduced-motion behavior, and SQLite integrity. Another replay matched 21 grouped browser/JSON comparisons and checked student and staff screens at 320, 390, 768, 900 and 1,440 CSS pixels, including clipping inside the ReUI Frames. Desktop and mobile screenshots were reviewed, and staff row density and mobile booking-history layout were refined. A separate file-backed SQLite contention replay accepted seven of 12 simultaneous requests for seven Pods and one of two requests for the same released slot, with the original audit and database integrity preserved. An independent code review found no critical or important defects; its keyboard summary-motion observation was corrected and replayed.

No new shared booking requirements were introduced. The independent T-19 handoff and formal team review remain outstanding.

### Final approved UI and deployment verification

Nur reviewed and accepted the final design in the local Django preview. The reviewed branch extends the Time Finder frontend work from PR #35. The latest options and copy include original room-type artwork, the editorial student dashboard, academic sign-in, and shorter booking guidance. Checked-in bookings retain their original-end countdown.

A clean Docker database passed system and migration drift checks, fresh migrations and a two-run seed check. The first seed added 40 rooms and 2,520 slots. The second added zero rooms or slots and skipped 2,520 existing slots. All 143 Django tests passed in 20.520 seconds. A clean npm install, TypeScript check, reproducible ReUI component generation and npm audit passed with zero vulnerabilities. A disposable production settings check with full HTTPS and HSTS configuration reported zero issues. Static collection included all three WebP illustrations and the student stylesheet.

The final local Chromium smoke verified login, the student dashboard, Melbourne and Sydney room searches, room-type confirmation, booking history and details, the staff workspace, room management form, cross-role denials and sign-out. These screens fit 320, 390, 768 and 1,440 CSS px. It also checked reduced motion, room artwork, short bullet guidance, and absence of a displayed room code before confirmation. This final replay did not change bookings or staff room data. The full Django suite covers the reservation, cancellation, check-in, release, claim, availability and contention behavior. Sustained animation frame rate still needs physical-device measurement.

## 19 December Sprint 2 audit fixes

The review of merged `217de39` reproduced three issues: identical confirmation submissions created separate bookings; the same overdue or completed booking was labelled differently in history and detail; and simultaneous registration of a missing room returned HTTP 500 for one staff member. The new regression tests reproduced those failures before the corrections. A new nullable, student-scoped confirmation token in `bookings.0003` prevents a repeated submission from consuming another room. Time-derived presentation labels are shared, including the live countdown completion state. Concurrent duplicate room registration preserves the original room and reports validation on the losing form.

The corrected implementation passed a fresh Docker startup, Django checks, migrations, repeat seeding of 40 rooms and 2,520 slots, and 135 automated tests. File-backed SQLite tests verified the single-room reserve and claim races (HTTP 302 and 409), same-token concurrent submission (two HTTP 302 responses to the same booking), duplicate room registration (HTTP 302 and 200 with one room), and legacy record preservation. A separate contention replay submitted 12 concurrent confirmations for seven Pods and obtained seven HTTP 302 and five HTTP 409 responses, with seven distinct booked slots. Two simultaneous claims returned HTTP 302 and 409 with the release audit intact. The Chrome replay used fictional accounts and the staged 20 December Melbourne date. It passed all six workflows, including two simultaneous submissions of the actual confirmation form, matching overdue labels and live countdown completion, and an integrity check of `ok`. An additional browser pass matched 21 grouped JSON searches and checked student and staff controls at 320, 390 and 1,440 CSS pixels.

Independent T-19 evidence and the team freeze remain separate outstanding items.

## Time Finder implementation verification

The Time Finder branch starts from merged main `10eeccc`. A freshly built Docker image passed the Django system check, migration-drift check, fresh SQLite migrations, and all 128 Django tests. The fictional seed created 40 rooms and 2,520 hourly slots. No model changes were required for the new flow.

The new regression checks cover category/time confirmation, server-side allocation despite a forged room preference, stale availability, small-party Squad fallback revalidation, the final-hour claim, aggregate JSON privacy, and staff selection continuity. Existing tests continue to cover slot contention, cancellation, check-in cutoffs, release, ownership and role restrictions.

A loopback Chrome walkthrough used a disposable Docker service, fictional accounts, and the existing staged demonstration clock. Two students booked Pods at the same time and received ML-01 and ML-02. One checked in, staff reviewed and released the vacant second room, and a third student claimed its remaining time. The database contained two Checked In bookings, the original Released booking and one release event. Browser and JSON counts agreed after blocking and reopening a future slot. The walkthrough also checked Student/Staff route restrictions, absence of physical room identifiers before confirmation, the owner countdown, and student and staff layouts at 1,440 and 390 CSS pixels.

This verification is local development evidence. Independent teammate review and assessment submission evidence remain separate.

## Library study room verification

The library feature at `5bcd2ea` passed the Django system and migration-drift checks, a fresh migration, and all 119 tests. The migration regression preserved legacy room, slot, booking and release records. The first sample seed created forty rooms and 2,520 slots across two libraries. A same-day rerun added no rows.

Chrome replayed FR-01 through FR-06 on a fresh, loopback-only Docker service using fictional records and a staged 18 December 2026 date. The browser and JSON agreed on room identity, time and eligibility. A small-party Squad was offered only after the same-campus Pods were seeded as booked for that exact hour. The replay also verified a stale reservation, cancellation, staff block and reopen, role and ownership protection, check-in and countdown, staff release audit, and two competing claims. The claims returned HTTP 302 and 409. SQLite reported integrity `ok` and retained one release audit and the original slot end. A file-backed SQLite regression separately verified that a Pod cancellation committed before a Squad request invalidates its previously offered fallback.

Local screenshots and logs are in the coursework evidence space.

## 17 December proposal audit

Reviewed merged `02e041c` against the campus study room booking proposal, assignment brief and marking rubric. The six requirements in the table map to the implemented `accounts`, `rooms` and `bookings` modules. The proposal's Student availability JSON is implemented in DRF. The [system design](SYSTEM_DESIGN.md) and [ERD](ERD.md) describe the routes, roles and SQLite constraints used by the prototype.

- On `02e041c`, a clean source export started with the standard Docker setup. The sample command created five fictional rooms and 280 slots. After container recreation, the same-day seed found all 280 slots and created no duplicates.
- The audit fixed the return link after a reservation becomes unavailable. A stale browser submission returned HTTP 409, and the return link restored the selected Melbourne date and capacity filter. The Django regression test reproduced the capacity reset on `02e041c` and passed with the fix.
- On the audit changes, Django passed the system check, migration drift check and all 107 tests. Chrome replayed FR-01 through FR-06 with a staged Melbourne date of 18 December. All 14 browser/JSON comparisons passed. The competing claims returned HTTP 302 and HTTP 409. SQLite integrity passed and the slot kept one active booking, the original release audit and the 11:00 end.

The staff-confirmed release and audited same-slot claim are the implemented features to demonstrate for the innovation criterion. The screenshots and logs belong with the coursework evidence. The assessment still requires the group report with its SRS, design, implementation and test evidence, at least five qualifying references in IEEE style, the final code ZIP and its T-25 extraction check, and the slides and live demonstration. Review of the [independent T-19 evidence](SPRINT_1_CLOSEOUT.md#t-19-independent-walkthrough-and-freeze) and the team freeze decision remain pending.

## T-12 availability JSON

T-12 passed browser and JSON parity and privacy locally before PR #9 merged. The shared SRS v6 calls this TC-01-04. The product backlog calls it US-01-AC04 and links it to TC-01-03 and QR-02 in its planning references. The same Student account and filters returned the same slots and availability statuses in the browser and JSON. The API suite also verified Melbourne date and offset handling across daylight saving, missing and invalid filters, empty results, role enforcement, read-only requests, and the absence of booking-holder data. All 50 Django tests passed locally, including seven API tests. T-17 extends parity to claim eligibility. Verify hosted behaviour if a separate lab requires deployment.

## T-08 role and ownership checks

The T-08 revision passed 57 local Django tests, including seven new booking access tests.

| Acceptance check | Observed local result |
| --- | --- |
| TC-06-01 | Existing Student and Staff sign-in and dashboard tests passed. The booking access suite also verified invalid credentials create no authenticated session. |
| TC-06-02 | A Student received 403 for the Staff dashboard. Another student's booking was absent from history. Direct detail and cancellation requests returned 404 and left the record unchanged. The owner could cancel a future reservation once through a CSRF-protected POST. |
| TC-06-03 | After sign-out, browser booking requests redirected to sign-in and availability JSON returned 403. A signed-out cancellation request left the record unchanged. |

See V-08 in the [T-19 results](#t-19-core-integration-and-freeze) for the integrated access retest.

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

## T-13 integrated workflow

On 12 December 2026 (Melbourne time), the merged baseline `555d2c1` passed the Django system check, migration drift check and all 100 tests. Chrome 158.0.8127.109 ran on Windows with Python 3.13.14 and Django 5.2.20 against a freshly migrated file-backed SQLite database. The run used one fictional Staff account and two fictional Student accounts. SQLite reported `ok` for the integrity check.

| Acceptance check | Observed local result |
| --- | --- |
| TC-01-02 / TC-05-02 / US-01-AC04 | Browser and JSON agreed across Blocked, Available after reopening, Taken after reservation and Available after cancellation. Both Student sessions saw the Book action and `reserve` eligibility after reopening. The JSON fields exposed no booking-holder information. |
| TC-02-01 / TC-02-03 | The owner booked from search, saw the reservation in history and cancelled it. The second Student's stale booking request received HTTP 409. After cancellation, the second Student rebooked the same slot. SQLite retained the original Cancelled record with its cancellation timestamp and exactly one active Reserved record owned by the second Student. |
| TC-06-02 / TC-06-03 | The second Student received HTTP 404 on direct detail and cancellation requests for the owner's booking and HTTP 403 on Staff Schedule and block requests. After sign-out, booking history redirected to sign-in and the JSON endpoint returned HTTP 403. |
| V-03 / TC-02-02 / AC-18 | Eight Student request pairs contended for the same slot through the reservation route. Each produced one HTTP 302, one HTTP 409 and exactly one active Reserved booking owned by the successful Student. |
| V-04 / TC-05-03 / US-09-AC03 / AC-20 | Twelve Student reservation and Staff block request pairs produced four open slots with one active reservation each (Student HTTP 302) and eight blocked slots with no active reservation (Student HTTP 409). The Staff request returned HTTP 302 in both outcomes. The redirected Schedule confirmed the block when Staff won and showed the active-booking rejection when the reservation won. |

The request pairs used separate authenticated sessions and CSRF-protected POSTs. Both writes reached the SQLite lock boundary in each race. The V-04 run included ten unstaged pairs and one controlled pass for each first-writer order. The private T-13 evidence includes browser screenshots, JSON payloads, both responses and the persisted state for each request pair, and the run log. [PR #17](https://github.com/ed1thub/cram-space/pull/17) merged the results at `767346c` on 12 December 2026.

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

## T-16 local Docker setup

On 12 December 2026 (Melbourne time), Docker Compose built and started the app from an extracted trial source ZIP. The Python 3.14.3 container applied fresh migrations. The system check, migration drift check and all 102 Django tests passed. Seeding created five fictional rooms, 280 slots and four demo accounts.

Chrome signed in under both roles and reserved a slot as a Student. After `docker compose down` and a new `docker compose up`, the container ID changed and the same named SQLite volume was mounted. Chrome verified that the same accounts and reservation remained available. Django confirmed the stored booking and SQLite integrity. The private T-16 evidence includes the run logs and before and after screenshots. T-25 still covers a clean extraction of the final submission ZIP.

## T-17 remaining-time claims

| Acceptance check | Observed local result |
| --- | --- |
| TC-04-03 / AC-11 to AC-13 | After Staff released a 10:00–11:00 booking, a different Student claimed at 10:20. The new Checked In record referred to the same slot and ended at 11:00. The original owner, missing or premature release, blocked slot, active booking and expired slot cases were rejected. |
| TC-04-04 / QR-01 | Two eligible Student sessions sent concurrent claims to the same slot in Chrome. One returned HTTP 302 and one returned HTTP 409. File-backed SQLite contained one active claim and the preserved original release event. |
| TC-01-02 / QR-02 | Search and JSON offered a claim only to the eligible Student. JSON returned `["claim"]` and kept the existing public field set. |

The Chrome run used fictional accounts, a staged Melbourne clock and a disposable SQLite database. The private T-17 evidence includes the browser screenshots, the eligible JSON response and the run log. See the [T-19 results](#t-19-core-integration-and-freeze) for the cross-environment rerun.

## T-18 Week 6 implementation and JSON evidence

On 12 December 2026 (Melbourne time), merged PR #20 revision `72027f0` passed the Django system check, migration drift check and all 103 tests in Docker Compose. A separate Windows Chrome run with a fresh SQLite database and a staged Melbourne clock passed all six workflows. The run confirmed seven booking rows, two release audit records and SQLite integrity.

For the Student-only availability API, the browser replay recorded matching Student browser and JSON availability, invalid filters (HTTP 400), an empty `slots` array (HTTP 200), denied Staff and signed-out requests (HTTP 403) and a rejected POST with valid CSRF (HTTP 405). The private closeout evidence contains the captured responses, screenshots and logs. See the [Sprint 1 closeout](SPRINT_1_CLOSEOUT.md#t-18-week-6-implementation-evidence) for module and requirement mapping. Weeks 7–8 lab evidence belongs to individual coursework.

## T-19 core integration and freeze

On 12 December 2026 (Melbourne time), the same browser walkthrough passed on Windows 11 (Python 3.13.14, Chrome 158.0.8127.109, SQLite 3.50.4) and a separate GitHub-hosted Ubuntu 24.04 runner (Python 3.14.3, Chrome 158.0.8127.88, SQLite 3.45.1). Both used Django 5.2.20, fresh file-backed SQLite databases, seeded fictional accounts and a staged Melbourne clock. Windows ran merged commit `767346c`. The [Linux run](https://github.com/ed1thub/cram-space/actions/runs/48918084702) used `291eeaf`, which added only the walkthrough and its one-off workflow to `767346c`. System and migration drift checks passed in both environments, and all 100 Django tests passed on Windows.

| Requirement and scenario | Observed result (Windows and Linux) |
| --- | --- |
| FR-01 · search and availability | Capacity and date filters located the new room. Browser availability and JSON agreed on block, reservation and cancellation. During the release window, only the eligible Student saw the claim action. The JSON kept its public field set. |
| FR-02 · reserve and cancel | The owner reserved and cancelled a future slot. A second Student's attempt while it was taken returned HTTP 409. After cancellation, that Student could book it. SQLite kept the original cancellation and one active reservation. |
| FR-03 · V-05 | The owner checked in at 10:14:59.999 for a 10:00 slot. Early and cutoff attempts returned HTTP 409 and a non-owner attempt returned HTTP 404. SQLite preserved the check-in timestamp. |
| FR-04 · V-06 / TC-04-01 and TC-04-02 | Early release and release of the checked-in booking returned HTTP 409. Missing vacancy confirmation returned HTTP 400. Staff released the two unchecked reservations at 10:15. Both audit records retained the Staff actor, timestamp and reason. |
| FR-04 · V-07 / TC-04-03 and TC-04-04 | At 10:20 a different Student claimed and checked in through the original 11:00 end. The original owner's claim returned HTTP 409. Two competing claims on a second released slot returned HTTP 302 and 409. SQLite held one active claim per slot and each original release record. |
| FR-05 · room and slot controls | Staff added a room, edited its capacity, added an hourly slot, blocked it and reopened it. The blocked slot rejected a reservation with HTTP 409. |
| FR-06 · V-08 / TC-06-01 to TC-06-03 | Both roles signed in. Cross-Student booking reads and writes returned HTTP 404. Student requests for Staff Schedule and release returned HTTP 403. After sign-out, booking history redirected to sign-in and availability JSON returned HTTP 403. |
| V-11 · timed demo | Fresh sample data supported a future 11:00 reservation, in-window check-in on a 10:00 reservation, and Staff release followed by another Student's claim. Both databases passed integrity checks and held seven booking rows and two release audit records. |

Windows verified keyboard completion of the Student and Staff forms, including native date entry, room selection and vacancy confirmation (QR-03). The Linux run filled native date fields through browser automation. The private T-19 evidence includes screenshots, browser and database results, and both run logs.

The table records the checks actually repeated in T-19. The T-14 checks above cover check-in at the exact start and repeated submission. The T-15 and T-17 checks above cover release and claim at the original end time, repeated release and premature claim.

`767346c` was the original T-19 test baseline. The [independent T-19 handoff](SPRINT_1_CLOSEOUT.md#t-19-independent-walkthrough-and-freeze) records the current `ad8d804` baseline, teammate evidence status and freeze decision. The shared SRS v6 defines QR-04 as the second team member's clean extraction and smoke test of the final ZIP under T-25.

## Timed integration audit

The 12 December audit used T-15's PR #15 branch on the merged T-14 baseline `96bc265`. The system check, migration drift check and all 94 Django tests passed. The audit adds regression tests for same-name room labels and a real check-in followed by an attempted Staff release of that same booking.

Chrome 158 with staged Melbourne time and fictional accounts verified booking both rooms, checking in to Wing A at 10:14:59.999, rejection of release for that booking and vacancy-confirmed release in Wing B at 10:15. Keyboard navigation reached the reservation, check-in and release controls. The owner saw Released, and Student availability JSON showed Unavailable with an empty action list for the started slot. The private timed integration evidence includes the screenshots, the SQLite query and its results, and the run log. `PRAGMA integrity_check` returned `ok` through Django's SQLite connection, which registers the functions used by the slot constraints.

The earlier T-11 browser and contention checks also passed on this branch. The rerun covered Staff block and reopen, Student reserve and cancel, JSON parity, eight competing Student pairs and twelve Staff block versus Student reserve pairs.

## Proposal and rubric audit

The audit run started from merged revision `0989ec7` and includes the seeding correction. On Windows with Python 3.13.14 and Django 5.2.20, the system check, migration drift check and all 74 tests passed. Fresh SQLite migrations applied, seeding created five rooms and 280 slots, a same-day rerun skipped all 280, and SQLite reported database integrity as OK.

Chrome 158 verified Student search, reservation, history and cancellation, Staff block and reopen, a rejected stale reservation and JSON parity. Keyboard activation was exercised for booking, cancellation and blocking. Screenshots, a JSON response and the run log are in the private audit evidence folder. The file-backed SQLite rerun produced eight Student races with exactly one active booking each. Twelve Staff block versus Student reserve races preserved the invariant and exercised both winning outcomes. See the [T-13 integrated workflow](#t-13-integrated-workflow) for the later run on merged T-17.

| Rubric criterion | Evidence available and still needed |
| --- | --- |
| SRS (3) | The planning SRS has six requirements, a data dictionary, system context, use cases, activity diagrams and acceptance checks. Use the SRS and product backlog IDs in the traceability record. |
| Design (3) | The [implemented system design](SYSTEM_DESIGN.md) contains the component and navigation diagrams, and the [ERD](ERD.md) describes the database. The Student and Staff dashboards lead to the release and claim flows verified locally under T-15 and T-17. |
| Implementation (4) | The local audits captured interface evidence, observed SRS-linked results and SQLite query output. T-22 assembles the final evidence, including T-17 claim screenshots. |
| Code structure (5) | The tracked source contains the `accounts`, `rooms` and `bookings` apps, settings, templates, migrations and tests. Verify the final ZIP from a clean extraction under T-25. |
| Correctness (20) | T-19 covers the six workflows on Windows and Linux and records a full local keyboard walkthrough for QR-03. The Sprint 1 freeze needs a current second-team-member run, and QR-04 needs the same independent check on the final ZIP under T-25. |
| Innovation (5) | Official university policies support the no-show comparison. Staff vacancy confirmation, audit recording and the same-slot claim have local browser and database evidence. |
| Demonstration (10) | The local evidence covers the available workflows. The assignment calls for a live test of all six requirements, including the timed flows, using fictional data. |

The assessed report requires at least five qualifying scholarly or technical references in IEEE style, with working links and acknowledgement of assistance. The [comparative review](T02_COMPARATIVE_REVIEW.md) links the university policy pages used as design precedents. The final reference list, team contribution evidence and submission receipt remain open. Record hosted results if a separate lab requires them.

## Sprint 1 revision audit

The audit rechecked the proposal's six requirements against the implementation, the matching SRS and design copies, the rubric and the recorded T-13 and T-19 results. The T-13 CSV confirms eight reservation races with one active booking each, and twelve reserve-versus-block races with eight blocked slots and four active reservations. The T-19 SQLite export records seven fictional bookings and two Staff release events. The published comparison supports a 15-minute no-show window. Staff vacancy confirmation, the retained audit and immediate same-slot check-in are implemented project decisions. [RMIT booking conditions](https://www.rmit.edu.au/library/about-and-contacts/computers-and-study-spaces/study-rooms) · [UNSW booking terms](https://www.library.unsw.edu.au/using-the-library/study-space-bookings)

Staff could create a slot against the wrong room when rooms in different locations had the same name. The same ambiguity affected the accessible names of the room editor and booking controls, and entries in My bookings. The audit adds the location to those displays. The related regression assertions failed on the previous rendering and passed with the changes. The system check, migration drift check and all 102 Windows Django tests passed. The Windows Chrome replay used a fresh SQLite database and passed the keyboard walkthrough, role checks, staged timing, competing claims and database integrity checks.

The proposal and design describe the intended screens and navigation. The implemented sign-in goes through role dashboards before Room Search or Staff Schedule. Use the running app and actual module tree for the final diagrams and screenshots. The marked live demonstration, independent team repeat, final references and packaged submission still need their own evidence. Hosted checks apply if a separate lab requires deployment.

## 12 December main audit

A clean export of merged `e27c6af` passed all 102 pre-existing tests. The new repeated-hour regression failed on that export because Student search and booking details displayed both ends of the same 60-minute slot as 2:00 am, without timezone labels. The updated views display AEDT at the start and AEST at the end. The regression also verifies Staff Schedule and the start time shown in My bookings. The system and migration checks, fresh SQLite migration, five-room and 280-slot seed, same-day seed rerun and all 103 Django tests passed locally on Windows with Python 3.14.3 and Django 5.2.20.

The audit checked the original T-13 CSV and the two T-19 SQLite exports. V-03 contains eight tests with one active booking each. V-04 contains twelve tests, with eight blocked slots and four active reservations. The original and revised exports each contain seven fictional bookings and two release events and report SQLite integrity as OK. The [original Linux replay](https://github.com/ed1thub/cram-space/actions/runs/48918084702) and the [revised Linux replay](https://github.com/ed1thub/cram-space/actions/runs/48919583015) both completed successfully. The latter used `f6f60d9`, the one-off verification files on top of `2836e3c`.

The trial Docker persistence log records different container IDs, the same named SQLite volume and the preserved demo reservation. Compose configuration validation passed during this audit. The runtime result comes from the earlier T-16 run. The local Docker setup supports the required class demonstration. The sprint review treated hosting as conditional. The project lead confirmed local Docker for the major assignment. Each member keeps their JSON lab evidence with their individual coursework.

## 15 December proposal and repository review

The review used the supplied project proposal, assignment brief, rubric and sprint-plans review. The component and navigation diagrams in [implemented system design](SYSTEM_DESIGN.md) follow the current routes and Docker deployment. The [task map](TASK_MAP.md) identifies which planning source supplied the original T-10 allocation and why the T-17 dependency entries differ. The [comparative review](T02_COMPARATIVE_REVIEW.md) separates published library policies from Cram Space's own workflow.

The regression checks reproduced a slot that could pass validation before its start and still be saved at the start, and missing no-store headers on both authenticated dashboards. The slot creation path now checks the start again after acquiring the SQLite write lock. Both dashboards now send the same no-store policy as the other signed-in screens. The three targeted checks passed after the fixes.

A clean export of the reviewed changes based on `d2cc20d` passed the Django system check, migration drift check, startup migration check and all 106 tests in standard Docker Compose. Fresh seeding created five fictional rooms and 280 slots. A same-day rerun skipped all 280. A separate T-19 Docker project replayed all six requirements in Chrome. The run exercised competing reserve, block and claim requests, the 10:05 check-in, 10:15 release and 10:20 claim. SQLite returned `ok`, retained nine fictional booking rows and two release records, and had no duplicate active slots.

The earlier results above retain their original revision and scope. This rerun verifies the reviewed implementation. The sprint plan still calls for an independent teammate walkthrough on the agreed baseline and a recorded team freeze. Final report evidence, the live assessment demonstration and the final ZIP extraction check are separate deliverables.

## Sprint 2 proposal cross-check

The 15 December 2026 audit used the proposal's objectives, scope and deliverables, the assignment brief and the marking rubric. The Docker walkthrough ran scripted HTTP requests on the audit changes based on merged `ad8d804`, with a fresh SQLite volume, fictional accounts and rooms, and a staged Melbourne clock for 16 December. Both rendered dashboards contained the mobile viewport setting. Django reported no system issues or migration drift, and all 106 tests passed.

| Proposal objective | Observed result |
| --- | --- |
| FR-01 Room search | For the staged date and minimum capacity 6, the HTML and JSON agreed on 21 reservable slots from 24 matching slots. An unmatched capacity returned an empty list. |
| FR-02 Reservations | A competing request was rejected. Cancellation remained in the owner's history, and another student could reserve the same slot. SQLite retained one active booking. |
| FR-03 Check-in | The owner checked in to Room A at 10:05. Attempts before the slot start and on an unchecked booking at the 10:15 cutoff were rejected. |
| FR-04 Release and reclaim | Staff's vacancy confirmation and reason were required. The 10:15 release audit remained in SQLite. A different student claimed at 10:20, and the original 11:00 end was retained. |
| FR-05 Staff controls | Staff added and edited a fictional room and added a slot. Student search reflected a block and reopen. An active reservation prevented blocking. |
| FR-06 Access | Student and Staff sessions opened their own dashboards. Student access to the Staff Schedule and to another student's booking was denied. Protected dashboard access redirected to sign-in after logout. |

SQLite integrity returned `ok` and no slots had duplicate active bookings. The earlier private fallback pack at `d2cc20d` records 105 tests, 14 screenshots, nine fictional bookings and two release events. Those results retain their original revision. Earlier SRS and team agreements remain attributed to their recorded reviews and the team lead's confirmation. The private SRS and older raw evidence were unavailable for this audit.

The component and navigation diagrams and [ERD](ERD.md) cover the design criterion. The audited code and results support the structure and correctness criteria. The vacancy-confirmed release, retained audit and claim of the remainder are demonstrated project features. The group report, its qualifying IEEE references, the final source ZIP extraction and the assessed live demonstration still need their own evidence. The T-19 independent walkthrough and the team's freeze decision remain pending.

## T-21 Week 1 keyboard and timing check

The 15 December 2026 check used Chrome 158 against a fresh Docker walkthrough based on merged `0163fd3`. At 09:55, the Student saw when check-in would open. At 10:05, a keyboard submission recorded check-in for Room A. After the 10:15 cutoff, the unchecked Room B booking showed the closed state. An invalid staff release returned HTTP 400 and retained the vacancy confirmation. On the baseline, focus reset to the page. The revised form focused the invalid reason field so staff could correct it immediately with the keyboard. The validation test checks that only the first invalid field gets focus.

Staff released Room B at 10:15 using the keyboard. A different student claimed it at 10:20 using the keyboard. The release audit and original 11:00 end were visible. Check-in, release, audit and claim pages fit viewports of 320, 390 and 1440 px in Chrome. The Django system check, migration drift check and all 106 tests passed in Docker. The Week 2–3 integrated regression remains dependent on the T-19 handoff.

## T-18 Sprint 2 shared project verification

On 16 December 2026, Chrome 158 replayed all six proposal workflows in local Docker on merged `2ffb632`. The run used fictional data, fresh SQLite and a staged Melbourne date of 17 December.

| Check | Observed result |
| --- | --- |
| FR-01 | Browser search and the Student availability endpoint matched on dates, capacity, timestamps, states and action controls. The capacity-six result had 24 slots and 21 reserve actions. The next date matched, valid empty results returned zero, and invalid JSON filters returned HTTP 400. The JSON fields omitted booking-holder identity. |
| FR-02 and FR-05 | Reservation, cancellation and rebooking changed both views consistently. Staff added a room, edited its capacity, added a slot, and blocked and reopened it. Student browser and JSON results reflected the changes. |
| FR-03 and FR-04 | Room A check-in recorded 10:05. Room B check-in was closed at 10:15, and the invalid release form focused its reason field. Staff released Room B at 10:15. At 10:20 only the eligible Student was offered the claim. SQLite retained both bookings on the same slot, the release audit and the original 11:00 end. |
| FR-06 | Student Staff Schedule access, another student's booking, Staff availability JSON and signed-out availability JSON were denied. The protected dashboard redirected after logout. |

All 13 browser/JSON comparisons passed. SQLite integrity returned `ok`, Django system and migration drift checks passed, and all 106 tests passed. The screenshots, HTTP and SQLite results, and test log are in the coursework evidence space. The independent T-19 walkthrough and T-21 contention retest are tracked separately.

## T-21 local timing and contention regression

On 17 December 2026, Chrome 159 replayed all six proposal workflows on merged `02e041c` using fresh Docker SQLite data, fictional accounts and a staged Melbourne date of 18 December. All 14 browser/JSON comparisons passed. The Django system check, migration drift check and all 106 tests passed.

Early check-in and check-in at the 10:15 cutoff returned HTTP 409. The Room A owner checked in at 10:05. Early release and release of the checked-in booking returned HTTP 409. A whitespace-only release reason returned HTTP 400 and moved focus to the reason field. Staff released Room B at 10:15. The original student had no claim action.

Two eligible students submitted overlapping claims at 10:20. The responses were HTTP 302 and HTTP 409. SQLite integrity returned `ok` and the slot retained one active Checked In booking, the original Released booking, one release audit and the original 11:00 end.

The screenshots and logs are in the coursework evidence space. Gagan reported completing the independent T-19 walkthrough on `ad8d804`. Review of that evidence and the team freeze decision remain pending.

## Sprint 3 library circulation development verification

Section 5.4 development begins with the verified Sprint 2 baseline `5bb9467` (143 automated tests). The dedicated Sprint 3 branch implements the five additional circulation requirements alongside the six room requirements. The 56 h allocation is the planned backlog estimate.

| Development task | Observed result |
| --- | --- |
| T-28 | Fresh and upgraded SQLite migration, seed replay, model, policy and clock tests. 152 total tests passed. |
| T-29 | Campus catalogue and inventory moderation, role navigation, 390/1440 px browser check and keyboard search. 161 tests passed. |
| T-30 | Ordinary request, exact-copy readiness, checkout, renewal and return with borrower privacy and audit. 175 tests passed. |
| T-31 | Session eligibility, cutoff, expiry, room closure rollback and normal queue handoff. 188 tests passed. |
| T-32 | 52 circulation tests and 195 total tests passed. System and migration drift checks passed. Final staged Chrome replay, file-backed contention and persistent SQLite checks successful. |

### Acceptance results

| Requirement | Verified behavior |
| --- | --- |
| FR-01 | 29 browser/JSON comparisons matched across both campuses, party sizes, hour filters, changing inventory and claims. Invalid input and privacy checks passed. |
| FR-02 | Reservation, cancellation history and rebooking by another Student, replay and contention tests. |
| FR-03 | Check-in at 10:05, denial before start and at minute 15, exact original room end preserved. |
| FR-04 | Staff vacancy-confirmed release at 10:15 followed by a different Student's same-slot claim at 10:20. Original student denied claim. |
| FR-05 | Staff registered SL-20, edited its metadata, created its slot, blocked/reopened it. Sydney Max availability changed 5 → 4 → 5. |
| FR-06 | Sign-in, sign-out, role/owner boundary, CSRF and protected Student JSON. |
| FR-07 | Fictional title/copy fixture (4 titles, 16 copies), campus-specific search/counts and Staff metadata/availability changes. |
| FR-08 | FIFO within title/campus, exact copy readiness, independent hold expiry, cancellation and token replay. |
| FR-09 | Staff physical checkout/return, 14-day local-calendar deadlines, renewal, five-loan limit across campuses and renewed/returned audits. |
| FR-10 | Optional eligible room linkage, no new link/allocation past cutoff, cancellation/no-show cleanup and rollback, loan and independent hold protection. |
| FR-11 | Student own library records, Staff-only inventory, custody and audit controls, privacy, method/CSRF and mixed-role denials. |

The final browser run used the dedicated demonstration clock on 23 December 2026, starting at 09:55 Melbourne time and advancing to 10:05, 10:15 and 10:20. Room and circulation pages were checked at 390 and 1440 CSS pixels. The Docker Engine was 29.9.3, Compose 5.7.0, Python 3.14.3 and Django 5.2.20. The separate-file SQLite race probes exercised competing checkouts/readiness, the cross-campus five-loan cap, checkout versus room release, return versus FIFO allocation and repeated request/checkout confirmation. An injected linked audit failure rolled back the room and circulation writes together.

### Controlled innovation comparison

Both pickups were confirmed READY at 09:55. At 10:15 a Staff member confirmed the student's vacant room and released it. The session-linked copy became allocatable 20 minutes after readiness; a different Student obtained it at 10:20 through the normal queue and staff checkout. The independently held copy and collected loan remained unchanged. A deterministic clock-controlled test processed the ordinary pickup's 48-hour deadline, observed its copy return to AVAILABLE exactly at that simulated boundary and checked that repeated processing did not duplicate audit events. This is a controlled fictional scenario using the selected policy, not a measured real-library efficiency claim.

Container recreation preserved the staged clock at 10:20 and the exact 5 booking rows, 1 room release, 4 holds, 2 loans, 11 circulation events, 4 titles, 16 copies, 40 rooms and 2,458 slots. SQLite integrity returned `ok` with zero foreign-key violations. Login returned HTTP 200 after startup. The final team review and second-member test of the assessed source ZIP remain part of the later sprint delivery work.

A local clean-source ZIP export and extraction rebuilt in a fresh Docker project and volume. Fresh migrations, repeatable room and book seeds (40 rooms, 2,520 slots, 4 titles and 16 copies, then zero duplicate rows), expiry command and all 195 tests passed. Chrome from the extracted source confirmed the ordinary request, exact-copy readiness, checkout, owner privacy, renewal and physical return at 390/1440 px. The local source replay evidence accompanies the development handoff.

## Conceptual sketch frontend regression

The shadcn/ui Card, Button, Separator and Sidebar menu component sources are integrated through the existing build-time markup generation. The Student navigation groups My bookings and My library under the common My workspace page shell; both routes retain their existing views and ownership checks. The Staff interface retains the original schedule and circulation routes and uses compact ledger rows.

- Node build and TypeScript checks passed. Django system and migration drift checks passed; all 196 tests passed, including a new shared-workspace navigation test.
- Chrome inspected sign-in, Student overview, booking and library tabs, catalogue, room finder, staff schedule and staff circulation at 1440, 1024, 390 and 320 px, with no horizontal overflow. Mobile navigation opened by keyboard, Escape closed it and focus returned to the trigger.
- In a separate staged Docker project, 29 browser/JSON comparisons matched. Staff registration/edit, slot controls, cancellation/history/rebooking, early and cutoff denial, check-in, release, claim, linked pickup recovery, ordinary hold and collected loan preservation, FIFO checkout, renewal, return and privacy passed through the redesigned interface.

## Circulation usability review

The eight preview annotations led to a single-line desktop overview description, removed decorative captions, campus-scoped catalogue autocomplete and five independently rendered Staff circulation tabs. The inventory groups by book title with campus and custody counts, while exact copies remain individually manageable. Staff can register a title with an initial copy batch, register more copies at either campus, filter and sort active loans, and search a title-specific circulation audit. Existing requests, available stock and FIFO readiness now have explicit interface cues.

Chrome verified all eight annotated changes at desktop and mobile sizes, including keyboard autocomplete, a 2-copy Melbourne registration and 3-copy Sydney addition, separate copy management and book audit, overdue status, tooltip controls and loan filter/sort state. Layout checks passed at 1679, 1024, 390 and 320 CSS pixels. The isolated staged replay again matched 29 browser/JSON comparisons covering FR-01–11. Django system and migration drift checks and all 205 regression tests passed.

## Final student and staff handover review

Section 5.4 of the revised Sprint 3 plan was reconciled against the implemented T-28–T-32 commits and their recorded evidence. All five development tasks are locally complete. The 56 hours are the planned effort estimate.

- Students can now view paginated returned books and closed requests in their own library history, request a title again after pickup expiry, and see why a renewal is unavailable. Expired pickups no longer show collection instructions. The booking detail and history update when the check-in window changes, and the detail explains the effect of cancellation on linked pickups.
- Staff can scope holds and loans to a campus and see renewal eligibility before acting. A durable registration token prevents repeated bulk submissions from duplicating physical inventory. Single-copy registration is included in the copy audit. Migration `circulation.0002_copyregistration` adds the token record.
- The rebuilt image passed the Django system and migration drift checks and all 212 automated tests. Chrome matched 29 browser/JSON comparisons with the full FR-01–11 staged workflow. A second Chrome replay verified history ownership, expired pickup re-requesting, duplicate registration, campus filters, renewal eligibility and the timed automatic check-in refresh at 1440, 1024, 390 and 320 px.
- Container recreation preserved the staged clock and identical hashes for 40 rooms, 2,458 slots, five bookings, one room release, four titles, 18 copies, eight holds, two loans, 21 circulation events and one copy registration. SQLite integrity returned `ok`, with zero foreign-key violations.

The approved room policy allows a student to make another eligible reservation with a fresh confirmation, including a different room in the same hour. The current circulation policy caps active loans across campuses and permits more than one copy of a title. Any tighter per-student booking or per-title borrowing limits require a team policy decision. Expiry processing is available during writes, through the Staff workspace and as a management command. Unattended production scheduling and independent team review of the final assessment source archive remain outside the locally completed development scope.

## MIT colour and illustration refresh

The sign-in and Student overview use new original, generated illustrations of study equipment and planner stationery. Both contain only objects. The old graphite illustration was replaced by two 1536 × 1024 transparent WebP assets with complete silhouettes and margins, jointly about 303 KB. Subtle entry and hover motion use CSS transforms and opacity, with touch-aware hover behaviour and reduced-motion support.

The shared application palette uses Melbourne Institute of Technology's published [design tokens](https://www.mit.edu.au/themes/MITSubtheme/css/base/tokens.css), including red `#e31937`, aqua `#60c0c4`, deep aqua `#245b60`, and charcoal `#2f2f2f`. Chrome verified the exact colour tokens, image loading and containment, desktop hover motion, reduced motion, the single-line desktop overview description, and no horizontal overflow across 12 Student and Staff pages at 1679, 1440, 1024, 869, 768, 390 and 320 CSS pixels.

The rebuilt Docker image passed the system and migration drift checks and all 212 regression tests.

The site-wide colour refinement extends the saturated MIT palette to the navigation, student and staff page headings, active tabs, catalogue and staff search controls, schedule tables, booking summaries and inventory forms. Chrome verified 20 student and staff pages at the same seven viewport widths, including room booking confirmation, checkout, title and copy registration and room and slot forms. The exact shared sidebar and heading colours, active tab state, image containment and responsive layout were checked on the rendered pages.

Django's system check and all 212 automated regression tests passed on the site-wide theme build.

## Simplified book management and illustration refinement

Staff circulation now offers a single Books tab to search for a book by title, author, ISBN, reference or copy code. Each record shows availability totals, per-library figures, physical copy management and book-specific activity history. Existing title/copy forms and legacy tab URLs remain functional. New book references can be generated automatically; optional identifiers and copy filters are collapsed by default. The Student dashboard illustration has been replaced with a lossless 1536 × 1024 transparent 3D study-object asset with full margins and retained responsive containment and motion.

The rebuilt candidate passed Django checks and the 213-test regression suite. The staged FR-01–11 walkthrough again matched 29 browser/JSON comparisons. An isolated browser review exercised book search, optional references, initial and additional copies, registration replay, custom inventory codes, campus availability, copy status, book-specific activity, metadata editing and the student's catalogue at seven viewport sizes.

## Signed-in palette and artwork refinement

Student and Staff screens use a white sidebar, neutral page and card backgrounds, charcoal headings, MIT red primary actions and restrained deep aqua accents. The Student overview now uses a 1536 × 1024 transparent, lossless illustration in the same outlined editorial style as the sign-in artwork. The generated asset contains only study objects and retains full margins, responsive containment and reduced-motion support.

Chrome passed the visual review of 20 pages at seven viewport widths from 320 to 1679 CSS pixels. Sign-in screenshot comparison at four viewport sizes confirmed identical mobile renders and only small cursor or focus-state differences on desktop. Django's system check, migration drift check and all 213 regression tests passed.

## Final UI/UX review

The final student and staff usability review used the unslop approach by Damir Sokolovsky, focused on restraint and the agreed campus-study design. The signed-in pages now use task-specific headings, shorter mobile room search, clearer tab hierarchy and stock labels, and visibly differentiated pickup expiry and due dates. Student cancellation and renewal buttons and staff physical return and renewal buttons request confirmation. Staff can retain their filtered book list when managing copies, and checkout Back and Cancel retain the originating hold or loan filters. Copy-location editing identifies the exact book, campus and copy.

- Chrome reviewed 31 rendered pages and states at 320, 390, 768, 869, 1024, 1440 and 1679 CSS pixels. No horizontal overflow or unlabelled visible form fields were observed. The login screenshots were pixel-identical at 1440 and 390 px.
- The focused Chrome interaction check confirmed that dismissing booking and pickup cancellations, renewal and physical return prompts submits no POST. It also checked filtered checkout and book navigation, copy identity, keyboard search and mobile navigation with account identity, and campus-preserving clear search.
- A fresh isolated staged workflow passed all 29 browser/JSON comparisons and FR-01–11, including booking cancellation, timed check-in, release and claim, linked pickup, renewal and physical return. The browser accepted the new prompts during the intended state changes.
- The final rebuilt application passed the system and migration drift checks and all 216 Django tests. The three added tests cover book context, checkout context after validation errors, and the clear expired-pickup state.

## Supervisor-perspective repository audit

Reviewed the Sprint 3 branch at `709ef41` against the original six proposal objectives, the team-selected circulation design, Sprint 3 backlog, assignment brief and marking rubric. The initial fresh Docker build passed 216 tests, the system check and migration drift check. The review found that a repeated new-title form without a custom reference could create duplicate titles and initial copies, catalogue queue counts could include currently ineligible linked requests, and the optional ISBN field accepted invalid identifiers. The corrections use a stable form token for automatic references and initial batch custody records, share the authoritative eligible queue when presenting catalogue counts, and check ISBN format and checksum. Fictional catalogue data is identified in the student interface.

The corrected Docker image passed the system check, migration drift check, all migrations from an empty database and all 218 automated tests. First seed created 40 rooms, 2,520 slots, four fictional titles and 16 physical copies; repeating both seed commands created zero additional rows. The added checks cover repeated title and initial inventory submission, valid and invalid ISBN entries, and the existing timed test now checks eligible queue counts before and at the cutoff while preserving the stored waiting request on GET.

The fresh staged Chrome rehearsal matched 29 browser/JSON comparisons and passed all eleven workflows, including staff room registration/edit and availability controls, cancellation/rebooking, timed check-in and no-show release, remaining-time claim, FIFO and linked pickup recovery, protection of ordinary holds and collected loans, renewal, physical return and role privacy. Recreating the isolated staged container retained the clock and identical row hashes for the room, slot, booking, release, title, copy, hold, loan, registration and circulation-event tables. SQLite integrity returned `ok` and the foreign-key check returned no violations. A focused Chrome replay verified the initial registration retry with one title and two physical copies, and confirmed the new reference fits the catalogue at 1440, 390 and 320 CSS pixels. TypeScript checks and UI component regeneration passed, with generated tracked assets unchanged. The local evidence folder records the browser logs, screenshots, persistence snapshots and test output.

The proposed single-campus minimum-capacity search has evolved into the team's two-campus exact-party-size catalogue. Room/time-slot exclusivity, the original 15-minute check-in and Staff-confirmed vacancy rules, ownership restrictions and availability JSON remain required. FR-07–11 are the documented extension. The [current requirements](LIBRARY_CIRCULATION.md) and [task map](TASK_MAP.md) trace the original and new scope to the final verification and delivery backlog.

| Rubric criterion | Marks | Evidence and remaining work |
| --- | ---: | --- |
| SRS | 3 | Consolidate information, functional and quality requirements, proposal changes, and expected results in the assessed report (T-22/23). |
| System design | 3 | Use the implemented architecture, ERD and navigation in T-23, matching the final source. |
| Implementation | 4 | Include module/file structure, database and interface screenshots, and SRS test results from the final revision (T-22/23). |
| Code structure | 5 | Verify all source, dependencies, migrations, assets, tests and README in the assessed ZIP (T-25). |
| Correctness | 20 | Record expected and observed results for all eleven requirements, module tests, role boundaries, timing, contention and persistence (T-22/25/32). |
| Innovation | 5 | Present the controlled linked versus independent pickup comparison, with custody, queue and audit invariants, supported by the comparative research (T-23/31/32). |
| Class demonstration | 10 | Rehearse the independently verified ZIP and demonstrate all eleven requirements to target the HD rubric (T-24/27). |

The 50-mark assessment is due 7 February 2027 at 23:59. The team report requires the learning outcomes and graduate attributes, actual contributions, acknowledgement of assistance, and at least five qualifying references in IEEE style with working links. The group must still complete the assessed report, independent archive extraction (by a member who did not prepare it), slides, actual class demonstration, and submission. Development test passes do not establish an assessed mark or independent teammate acceptance. The 105 team hours in the revised Sprint 3 plan are estimates.

## Sprint 3 technical documentation handoff

The merged implementation `a59598f` and audited PR head `e88db4e` have the identical Git tree `12833edbfe06d9f0d95e9b6294a537c347493327`. Rebuilding a fresh merged-main archive passed all 218 automated tests, migration and system checks, and repeatable room/book seed checks. A supplemental T-22 probe first verified 145 archived runtime-file hashes against the image and passed six overlapping Student reservation versus Staff block requests. Five reservations succeeded with unblocked slots, and one Staff block succeeded with no active booking. SQLite integrity was `ok` with no foreign-key violations.

A separate clean local browser replay on the merged-main image passed all eleven FRs and 30 HTML/JSON comparisons with 43 final-state screenshots at 390 and 1440 CSS pixels. The HTTP 404 response when a different Student attempted to access another's booking remained correct. The local Django diagnostic page overflowed at 390 px; normal captured Student and Staff workflow pages fit both tested widths, including the circulation cutoff error. The production settings profile keeps debug disabled. The final fresh offline regression on the merged image passed system and migration-drift checks and all 218 tests in 44.315 seconds. The shared application logic was unchanged during evidence documentation.

The read-only supervisor-stage database inspection captured SQL query outputs for tables, unique indexes, original booking and release audit, linked holds, physical loans and circulation events. It verified the later inventory replay (one additional title, two copies and one registration) and the original five bookings, one release event, four holds and two loans. SQLite integrity was `ok` and the foreign-key query returned zero rows. Screenshots and raw query output are in the private coursework evidence area.

The [integrated SRS](SRS.md), [system design](SYSTEM_DESIGN.md) and [ERD](ERD.md) consolidate current requirements, data, architecture and navigation. The team lead clarified that Sprint 3 covers development, technical documentation and evidence collection. The assessed report and slides will be prepared after sprint closure. Independent ZIP verification (QR-04), actual team review and class demonstration still require their own observed records.

## Sprint 3 responsive access-denial correction

The T-22 mobile review reproduced a horizontal overflow at 390 px on a local Django diagnostic 404 shown when a Student attempted another's booking. The response also exposed routing diagnostics. The new regression test initially failed on both another owner's booking and an unknown booking. The room, booking and circulation view-raised 404 responses now use a generic application-styled error page with no-store caching headers and retain HTTP 404. The original authorization/ownership queries and JSON endpoint remain unchanged. Tests also verify that unauthorized hold cancellation and loan renewal render the same response.

The corrected Docker image passed the 13 targeted booking/circulation access tests, migration and system checks, and all 219 automated tests in 53.561 seconds. A fresh isolated Chrome review successfully completed all eleven FRs, 30 browser/JSON comparisons, keyboard room search, direct grouped JSON capture and the corrected owner denial at 390/1440 px with no horizontal overflow. Signed-out and Staff availability JSON returned 403. A recreated local stage retained the same 10:20 clock and exact ten domain table row hashes, with SQLite integrity `ok` and zero foreign-key violations. The private technical evidence records the screenshots, actual parity results and matching persistence snapshots. These checks support the final source handoff; independent QR-04 review remains pending.

## Final merged source and technical closure

PR #40 merged at `d9193de32fbdd6cc16a61b65201e2f2b1a247332`, tree `c5cdd28b29ed3e8e5e32c0cdc68dec4c51b35f8d`. Both required CI checks succeeded. The frozen 190-file source ZIP was validated against its per-file SHA-256 manifest and extracted in a fresh isolated local Docker project. Its contents match the merged source after normalising text line endings (19 exact Git-blob matches and 171 CRLF/LF-only differences). The final ZIP test run passed 219 tests, all eleven functional requirements, 30 HTML/JSON comparisons, six reserve/block races, keyboard/mobile checks, duplicate registration protection, and ten-table SQLite persistence and integrity. The separate full-project audit reran system and migration-drift checks, fresh migrations, repeat seed, all 219 tests, the 30-comparison browser walkthrough, registration and persistence from the same frozen ZIP; all passed. The archived logs and screenshots remain in the coursework evidence folder.

The team lead authorised single-member technical verification, with testing and evidence collection performed with assistant support. This closes the technical sprint under that decision. The original QR-04 requirement stipulated a different teammate's source extraction; no independent teammate result has been received for the final ZIP. Preserve this limitation when applying the SRS and rubric. Earlier pending-extraction statements describe their historical revisions. The report, slides and assessed presentation are post-sprint deliverables; actual team participation, individual submissions and class/demo results require their own records.

## 24 December 2026 public membership and book shop

Branch `feature/public-membership`. The migration, browser walk and width checks below ran against the code at `95f77bf`. Run on Windows 11 with Python 3.13.14 and Node 24.15.0. All accounts, books and card numbers were made up.

**Automated checks**

- Each app ran in its own process: `accounts` 41, `rooms` 65, `bookings` 71, `circulation` 91, `shop` 76 and `config` 10 tests, 354 in total. 353 passed. The one failure is the known Windows failure `circulation.test_models.PolicyTests.test_guarded_clock`.
- On a fresh temporary database, `seed_shop` created 8 sale items and a rerun created 0; `seed_accounts` created 4 accounts and a rerun skipped all 4.
- `python manage.py check` reported no issues. `python manage.py makemigrations --check --dry-run` detected no changes.
- `npm run typecheck --prefix frontend` and `npm run build:reui --prefix frontend` passed. The rebuild left no content change; only line endings differed in the generated templates.

**Migration of an existing database**

A temporary database was built with the code of `origin/main` (`825ab78`): one booking, one loan from a fulfilled request, one self-signed-up account with an email (set through the model, because the old sign-up form had no email field), three `seed_accounts` Student accounts and one Staff account. This branch's `migrate` ran on a copy.

- Before and after: 5 users, 2 groups, 1 booking, 1 loan, 1 request, 3 circulation events, 16 copies, 40 rooms and 2,520 slots. The booking and loan rows were unchanged, and password hashes were unchanged.
- Student became Member. Each account had one role and an 8-digit number. Accounts without an email received one; the existing email was kept.
- Through the login view, all 5 accounts signed in with the old password by member number, by number with a space, and by email as stored and in upper case. Old usernames were refused. SQLite integrity was `ok` with no foreign-key violations.
- A session opened on the old code was signed out on the new code.
- With two accounts sharing an email in different case, `accounts/0003` stopped with `IntegrityError: UNIQUE constraint failed: index 'accounts_user_email_ci'`. The two earlier `accounts` migrations stayed applied and usernames were unchanged. After changing one email, `migrate` completed.

**Browser walk**

Headless Chrome 159.0.8154.113 against the local development server with `CRAM_SPACE_DEBUG=0` and a fresh temporary database. The Staff account was a second sign-up changed to Staff in that database.

- Passed: visitor home, shop, **Buy**, join, member number, return to the checkout, expired-card failure (card number and CVC not sent back), receipt, log out, log in by number, three bookings and the refusal of a fourth, a book request, Staff collection and Staff refund, the member seeing the refunded order, and the member refunding their own order. Staff logged in with a capitalised email.
- Passed: checkout by Tab, typing and Enter with visible focus on the card fields and **Pay**; dismissing the cancel-request, collect and member-refund confirmations; and quantity update and payment with JavaScript off.
- The only console errors were the missing `favicon.ico` (404) and the expected 400 and 409 responses.

**Width checks**

A separate run of headless Chrome on a second fresh temporary database with one Paid, one Collected and one Refunded order. No page had horizontal overflow at 320, 390, 768 or 1440 px: home, shop list, sign-up, login, welcome, account, My orders, checkout, failed checkout, receipt, booking limit, Staff orders (to collect, collected and refunded) and Staff stock. Width was measured against the page area beside the reserved scrollbar space, and a deliberately wide element was reported as overflow. Screenshots of each page were looked at at 320 and 1440 px. On the account page at 320 px a long email address wraps in the middle of a word.

**Not checked:** Docker, Python 3.14.3, Linux, Safari, Firefox, a physical phone, a screen reader, the production settings check, the staged T-19 replay, screenshots at 390 and 768 px in the width checks, submitting the account and Staff stock forms, Staff circulation checkout and return in the browser, and keyboard-only use outside the checkout.

**Rechecked after later fixes**

The later fixes cover requests while overdue, staff contact details on overdue loans, the missing-name message, the checkout total message after a card error, repeated sign-up clicks and Buy link names. Rerun after them: all automated tests (counts above), `check` and `makemigrations --check --dry-run`. The migration, width checks, TypeScript and ReUI builds and the seed commands were not rerun.

A separate headless Chrome run on a new temporary database passed:

- An overdue member's book request was refused with the overdue message.
- The overdue loan row showed email, phone and address at 320 and 1440 px.
- The dashboard asked a member with no name to add it, at 320 and 1440 px.
- A double click on **Create free account** sent one request and reached the welcome page. With the new script blocked, the same clicks sent two and showed the false email error.
- A double click on **Pay** created one order.
- An expired card after a price change showed both the card error and the new price.

## 25 December 2026 membership and shop follow-up

Follow-up to the review points left open on 24 December, on the same branch, starting from `7e1e02d`. Run on Windows 11 with Python 3.13.14 and Node 24.15.0. All accounts, books and card numbers were made up.

**Changes**

| Area | Change |
| --- | --- |
| Accounts | Members can change their email with their current password. Invalid fields have a red border. A phone number needs at least 8 digits. Email login ignores case beyond plain English letters. Only a real duplicate is reported as a used email. |
| Staff circulation | Member suggestions put matching names first and share the list with books. A search of only brackets finds nobody. Checkout from a hold reads the hold once. |
| Shop | Restocking from an old page keeps a newer price. Focus moves to the checkout error. A sold-out book returns 409 even with a bad card. A refund error highlights **My workspace**. Direct stock calls reject prices that are not numbers and stock changes that are not whole numbers from -10,000 to 10,000. |
| Database | `shop/0003` stops a collected order from also carrying a refund time. |
| Pages | The three **My workspace** tabs fit on one row at 320 px. A button pressed after the session ended leads, after login, to a page that says nothing was changed. It was a blank page before. |

**Automated checks**

- Each app ran in its own process: `accounts` 44, `rooms` 65, `bookings` 71, `circulation` 92, `shop` 79 and `config` 11 tests, 362 in total. 361 passed. The one failure is the known Windows failure `circulation.test_models.PolicyTests.test_guarded_clock`.
- `python manage.py check` reported no issues. `python manage.py makemigrations --check --dry-run` detected no changes.
- `npm run typecheck --prefix frontend` and `npm run build:reui --prefix frontend` passed. The rebuild changed line endings only.
- With temporary production values, `check --deploy` gave only the two optional HSTS warnings (`security.W005` and `security.W021`), and a `collectstatic` dry run completed.

**Migration**

- `shop/0003` applied to a database that already held demonstration data.
- On a temporary database with two emails differing only in case, `accounts/0003` stopped with the same `IntegrityError` as before. The two repair commands in the [README](../README.md#upgrading-an-existing-database) listed the accounts and fixed one, and `migrate` then completed.

**Browser walk**

Headless Chromium against the local development server with `CRAM_SPACE_DEBUG=0` and a temporary copy of the demonstration database. The Staff session was created directly in that database.

- Passed: sign-up with a refused phone number and a red border on that field only; an email change refused without the password, then saved with it; saving a new address; login with the new email in upper case.
- Passed: focus on the checkout error; payment; Back after a payment, with **Pay** enabled and the card number and CVC empty.
- Passed: a refund of an order that Staff had just collected, with **My workspace** highlighted on the error page; a request button pressed after the session ended.
- Passed as Staff: a price change in one tab followed by a restock from an older tab, which kept the new price; checkout by member email, a member suggestion and a physical return.
- No horizontal overflow at 320, 390, 768 or 1440 px on My account, My orders and Staff stock, or at 320 and 1440 px on the new error page. The workspace tabs stayed on one row at all four widths. My account and My workspace were looked at at 320 px.
- After a failed payment followed by a successful one, Back reaches the failed form and Chromium shows its own resubmission page. This is normal browser behaviour, and the first order is kept.
- One script reading of the email field straight after a save did not match the new address. Login with the new address worked, and five repeats matched, so this is recorded as a fault in the timing of the script.

### Docker, Linux, browsers and staged replay

Run later the same day with software already on the computer: Docker Desktop, Python 3.14.3 on Debian 13, Chrome and Edge 159, and Playwright 1.66.1 with Firefox 162.0.1 and WebKit 27.2, the engine Safari uses.

**Faults found and fixed**

- Docker could not start the application: `No module named 'shop'`. `.dockerignore` lists what enters the image and did not name the new app. It does now, and a test fails if any project app is missing from it.
- On phones, the **My workspace** label in the bottom bar touched the right edge of the screen in WebKit. The labels are now evenly spaced from 320 to 600 px in Chrome, Firefox and WebKit.

**Results**

- The image was built without a network from the project's `Dockerfile`. The Python base came from an earlier project image with the same pinned packages, so downloading the official base image was not repeated.
- On Linux with Python 3.14.3, all tests passed, including `test_guarded_clock`, which fails only on Windows. The new `.dockerignore` test runs from a checkout and is skipped inside the image. The system check and migration drift check passed.
- Compose: a database with two emails differing only in case stopped the `web` container. The README's Compose commands repaired it and the application started. The seeds created 40 rooms, 2,520 slots, 4 titles, 16 copies and 8 sale items, then nothing on a second run. The data was the same after the container was recreated.
- Staged T-19 replay: FR-01 to FR-11 passed with 30 of 30 browser and JSON comparisons. Row hashes for 15 tables were identical after the container was recreated. The replay script was updated for email login, the two-step room choice, new labels and the public catalogue.
- Browser walk: Chrome, Edge, Firefox, WebKit, an emulated iPhone 13 (WebKit) and an emulated Pixel 7 (Chrome) all passed sign-up and its errors, email change, room booking, book suggestions and request, checkout error focus, payment, Back after paying, My orders, the ended-session page, log out, and login by email and by member number. Chrome also passed sold-out focus and pasting a card number.
- Accessibility: axe-core found no violations on 22 visitor, Member and Staff pages in Chrome. The names, roles and states that Chrome gives a screen reader were saved. The phone error is attached to its field, the chosen room time is announced as pressed, and the checkout error is an alert that takes focus.
- Keyboard: opening the account menu and logging out worked in Chrome, Firefox and WebKit.

The scripts, logs and new report screenshots are in the coursework evidence space.

**Not checked:** Safari on a Mac or iPhone, a physical phone, speech from a real screen reader, and a deployed production service. WebKit, emulation and the saved accessibility tree are the nearest checks available on this computer.

## 25 December 2026 independent review corrections

An independent review of PR #45 at `e28a794` reported five points. They are corrected at application revision `2002564`. Lead-led, assistant-executed technical verification with fictional data; no teammate has run or approved it. The [traceability index](TRACEABILITY.md) gives the result for each requirement.

**Corrections**

| Point | Fault | Correction |
| --- | --- | --- |
| R1 | `legacy@MÜNICH.example` could not log in after the upgrade, and a second spelling of an international email could open another account. | One stored form of every email, applied whenever an account is saved. `accounts/0004` converts existing databases. |
| R2 | A waiting member with an overdue loan stopped everyone behind them. | They are skipped, keep their place and are served in the original order after the return. |
| R3 | A refund replaced the name of the staff member who collected the order. | `shop/0004` adds `collected_by`. Names already lost stay unknown. |
| R4 | SRS and ERD did not mention that a claim is allowed with three active bookings. | All documents now use the same rule. The code was already right; its test now also checks that the claim counts afterwards. |
| R5 | FR-12 and FR-13 were missing from the scope and evidence records. | Final scope recorded, and the traceability index added. |

**Also found and corrected**

- Some pages asked the database about the book queue once per row. With 30 titles and 90 requests: catalogue 48 queries, now 10; Active loans 56, now 8; Hold queue 35, now 11; My library 17, now 9. A test now checks that the count does not grow.
- Staff search missed an international email typed in another spelling.
- `test_guarded_clock` failed on Windows because of a path in the test. The application was right.

**Automated checks**

- New tests for R1 sign-up, R2 and R3 were run before the corrections and failed as expected. The R1 migration tests need the new migration, so they were not run on the old code; the reviewer had reproduced that fault.
- 380 tests: all passed on Windows with Python 3.13.14. On Linux in Docker with Python 3.14.3, 379 passed and one was skipped, because the `.dockerignore` test needs a checkout.
- `check`, `makemigrations --check --dry-run`, `pip check`, the TypeScript check and the component rebuild passed. The rebuild changed line endings only.

**Real database upgrades**

- Databases made by the code at `825ab78` and `e28a794` were filled with fictional accounts, a booking, a loan and, for the second, orders in each state. After the upgrade, account keys, password hashes, roles, ownership and order history were kept. Each account logged in by number and by the spellings tried. Integrity and foreign key checks were clean.
- With two spellings of one email, both upgrades stopped, named the accounts and changed no usernames. The README command repaired them. The same worked under Compose.
- An account that already had an 8-digit number and no email kept both as they were and logged in by number.

**Docker, replay and browsers**

- The image was built without a network from an export of `2002564`, using a Python base from an earlier local build. Compose started, the seeds created nothing on a second run, and all 25 tables were identical after the container was recreated.
- Staged T-19 replay: FR-01 to FR-11 passed with 30 of 30 page and JSON comparisons. Its 15 tables were identical after the container was recreated.
- Chrome, Edge, Firefox, WebKit, an emulated iPhone 13 and an emulated Pixel 7 passed the FR-12 and FR-13 walk. axe-core found nothing on 22 pages.
- A further Chrome walk passed R1 to R3 with two members, two staff and a real queue, at 1440 and 390 px.

**Not run:** the independent teammate QR-04 check, Safari on a Mac or iPhone, a physical phone, speech from a real screen reader, a download of the official Python base image, and a deployed production service. The claim at the booking limit was tested automatically but not in a browser.
