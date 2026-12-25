# Requirement and evidence index

FR-01 to FR-13 are the final scope. The later [queue limit and error page corrections](VERIFICATION_STATUS.md#25-december-2026-queue-limit-and-error-page-corrections) have their own results. Results below are for application revision `2002564`, run on 25 December 2026 with fictional data. It was merged into `main` as `c10b9c3`; the commits from there to `6b49c41` change documents only.

**Who ran the checks:** lead-led, assistant-executed technical verification under Nur Hasan. No teammate has run or approved them.

**Where the checks ran**

- **Tests:** Windows 11 with Python 3.13.14, and Linux in Docker with Python 3.14.3.
- **Staged replay:** the timed T-19 Compose project, Chrome 159.
- **Browser walk:** the normal Compose project, in Chrome, Edge, Firefox, WebKit, an emulated iPhone 13 and an emulated Pixel 7.

Evidence paths are inside `4 Report Evidence/` in the coursework evidence space, which is not in Git.

## Stories, code and data

The stories for FR-01 to FR-11 summarise the agreed requirements. Those for FR-12 and FR-13 were written with this index and are not in the original backlog.

| ID | Story | Code | Tables |
| --- | --- | --- | --- |
| FR-01 | As a member, I find a free room by library, date, party size and hour. | `rooms/availability.py`, `rooms/views.py`, `rooms/api.py` | `rooms_room`, `rooms_slot` |
| FR-02 | As a member, I reserve a room, see my bookings and cancel before the start. | `bookings/views.py` | `bookings_booking` |
| FR-03 | As a member, I check in during the first 15 minutes. | `bookings/views.py` | `bookings_booking` |
| FR-04 | As staff, I release an empty room; as another member, I use the time left. | `bookings/views.py` | `bookings_booking`, `bookings_releaseevent` |
| FR-05 | As staff, I manage rooms and slots. | `rooms/views.py` | `rooms_room`, `rooms_slot` |
| FR-06 | As a user, only I and authorised staff can act on my records. | `accounts/roles.py` | `auth_user`, `auth_group` |
| FR-07 | As a member, I find a book and see how many copies are free. | `circulation/catalogue.py`, `circulation/views.py` | `circulation_booktitle`, `circulation_bookcopy` |
| FR-08 | As a member, I request a book and wait in a fair queue. | `circulation/services.py` | `circulation_bookhold` |
| FR-09 | As staff, I lend, renew and take back books. | `circulation/services.py` | `circulation_bookloan` |
| FR-10 | As a member, I collect a book with my room booking. | `circulation/services.py`, `bookings/views.py` | `circulation_bookhold`, `bookings_booking` |
| FR-11 | As a member, my borrowing stays private. | `accounts/roles.py`, `circulation/views.py` | `circulation_circulationevent` |
| FR-12 | As a visitor, I join for free and log in by member number or email. | `accounts/views.py`, `accounts/identity.py`, `accounts/emails.py` | `auth_user`, `accounts_memberprofile` |
| FR-13 | As a member, I buy a book and collect it from the library. | `shop/services.py`, `shop/views.py` | `shop_saleitem`, `shop_order`, `shop_stocksubmission` |

## Acceptance and results

| ID | Accepted when | Refused when | Tests | Result | Browser evidence |
| --- | --- | --- | --- | --- | --- |
| FR-01 | Page and JSON show the same free rooms | Bad party size or date; staff and signed-out users | `rooms.test_search`, `rooms.test_availability_api`, `rooms.test_library_booking_policy` | PASS | `staged-replay/FR01-*`; 30 of 30 page and JSON comparisons |
| FR-02 | Reserve, repeat safely, cancel, book again | Fourth booking, same start time, blocked or taken slot, another member's booking | `bookings.test_reservations`, `bookings.test_type_booking`, `bookings.test_limits`, `bookings.test_access` | PASS | `staged-replay/FR02-*` |
| FR-03 | Check in from the start until minute 15 | Early, late, not the owner, no CSRF token | `bookings.test_check_in` | PASS | `staged-replay/FR03-*` |
| FR-04 | Release with a reason, then claim; allowed with three bookings | Checked-in room, no reason, second claim, claim at the time of another booking | `bookings.test_staff_release`, `bookings.test_claims`, `bookings.test_limits.BookingLimitTests.test_claim_is_allowed_at_the_limit` | PASS | `staged-replay/UX-release-*`, `UX-remaining-time-claim-*`; the claim at the limit passed in Chrome on 25 December 2026 |
| FR-05 | Add and edit rooms and slots, block, reopen | Booked or started slot, overlap, member access | `rooms.test_staff_schedule`, `rooms.test_library_booking_contention` | PASS | `staged-replay/UX-staff-room-controls-*` |
| FR-06 | Each role reaches its own pages | Wrong role, wrong owner, wrong method, no CSRF token | `accounts.tests.AuthenticationTests`, `bookings.test_access`, `config.test_middleware` | PASS | `staged-replay/FR06-*`, `browser-walk/*-nothing-changed.png` |
| FR-07 | Search and correct counts; staff manage copies | Duplicate code or ISBN, change to a copy on loan | `circulation.test_catalogue`, `circulation.test_staff_workspace` | PASS | `staged-replay/FR07-*` |
| FR-08 | Oldest eligible request is served; 48-hour pickup | Overdue member or member with five loans skipped, out-of-order allocation, expired pickup | `circulation.test_holds`, `circulation.test_contention` | PASS | `staged-replay/FR08-*`, `review-fixes/R2-*` |
| FR-09 | Lend, renew once, return | Sixth loan, overdue member, second renewal, another member waiting | `circulation.test_loans`, `circulation.test_contention` | PASS | `staged-replay/FR09-*` |
| FR-10 | Linked pickup; cancelling the room closes it | Link after minute 15, other library or owner | `circulation.test_session_pickup` | PASS | `staged-replay/FR10-*`, `UX-linked-form-*`, `UX-after-release-*` |
| FR-11 | Members see only their own records | Member opens staff pages or actions | `circulation.test_access`, `circulation.test_staff_workspace` | PASS | `staged-replay/UX-after-release-*` |
| FR-12 | Join, get a number, log in by number or email | Used email in any spelling, wrong password for an email change | `accounts.tests`, `accounts.test_identity`, `accounts.test_migrations` | PASS | `browser-walk/*-welcome.png`, `review-fixes/R1-*` |
| FR-13 | Pay once, collect, refund; both staff names are kept | Expired card, sold out, changed price, member refund after collection | all `shop` tests | PASS | `browser-walk/*-receipt.png`, `review-fixes/R3-*` |

| ID | Check | Result |
| --- | --- | --- |
| QR-01 | Competing requests on real SQLite files; integrity and foreign keys after upgrades, seeding and the staged replay | PASS |
| QR-02 | 30 page and JSON comparisons; privacy tests | PASS |
| QR-03 | 320 to 1440 px, keyboard use, axe-core on 22 pages | PASS. NOT RUN on a Mac, a real phone or with a screen reader's speech |
| QR-04 | Clean copy of the source built and tested in Docker | PASS as a lead-led check. The independent teammate run is NOT RUN. The Python base image came from an earlier local build, because nothing was downloaded |

Raw results: `upgrade/` (real databases from `825ab78` and `e28a794`, and Compose), `staged-replay/replay.txt`, `browser-walk/result-*.txt`, `review-fixes/result.txt` and `accessibility/result.txt`. A summary is in the [verification status](VERIFICATION_STATUS.md#25-december-2026-review-corrections).
