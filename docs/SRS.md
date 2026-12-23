# System requirements specification

## 1. Purpose and scope

Cram Space is a web application for students to find and reserve hourly campus study rooms and for Staff to manage available rooms, confirm vacancy and release unused reservations. It also supports physical-book borrowing and optional study-session-linked pickups. The two workflows share Student and Staff accounts and can recover uncollected linked resources through an audited room action.

The original proposal specified one campus, date/minimum-capacity search and six room objectives. The agreed two-campus exact-party-size room catalogue and selected Sprint 3 circulation extension retain those objectives under FR-01–06 and add FR-07–11. The application is demonstrated with fictional Melbourne and Sydney room and book data in local Docker with SQLite. Real institutional identity integration, production library records, payments/fines, e-book licensing, RFID and transfers between campuses are outside the current scope.

| Actor | Information and actions needed |
| --- | --- |
| Student | Search aggregate availability and books, create and manage owned reservations and requests, check in, claim eligible released time, see own deadlines, history and renewal eligibility. |
| Staff | Maintain room/slot and physical inventory records, verify vacancies and physical custody, release no-shows, process holds/loans and expiry, review operational audit records. |

## 2. Informational requirements

The IR identifiers consolidate information requirements for the integrated system. Attributes, relationships and constraints are detailed in the [database design](ERD.md).

| ID | Information required and integrity | Access |
| --- | --- | --- |
| IR-01 | User identity, authentication and application role. One effective Student or Staff role is required for protected actions. | Authenticated role gates; users see their own session identity. |
| IR-02 | Room code, campus, name/location and capacity; hourly slot start, end and blocked status. Unique campus room codes and room/start pairs. | Student sees aggregate eligible time/category counts before assignment; Staff manages physical rooms and slots. |
| IR-03 | Booking owner, assigned slot, party size, status, confirmation token and creation, check-in and cancellation times. At most one active booking per slot. | Owner sees their reservation and history; Staff sees necessary operational records. |
| IR-04 | Release event identifies original booking, Staff actor, timestamp and vacancy reason. One event per released booking; original slot and history retained. | Staff audit view. |
| IR-05 | Book title reference, title, author, subject, optional ISBN; copy code, campus, location and custody status. Physical copy identity and title/campus remain stable. | Student catalogue shows metadata and counts; Staff manages inventory and copy batches. |
| IR-06 | Book request owner, title, campus, optional booking/copy, status, request/readiness/expiry/closure timestamps and replay token. Unique active request per owner/title/campus and unique READY allocation per copy. | Owner sees own requests/history; Staff views queue and custody data. |
| IR-07 | Loan borrower, physical copy, optional fulfilled hold, checkout/due/return timestamps, renewal count and confirmation token. At most one unreturned loan per copy. | Owner sees own loans/history; Staff records physical handoffs. |
| IR-08 | Circulation events record kind, instant, actor where applicable, relevant hold/copy/loan and reason; copy registration retains batch token, Staff actor and submitted details. | Staff operational audit; student sees own permitted history. |

## 3. Functional requirements and acceptance criteria

All eleven requirements are mandatory for the integrated demonstration. The first six trace directly to the original proposal objectives. The five new objectives trace to the selected circulation extension. [Booking rules](BOOKING_RULES.md) and [circulation policy](LIBRARY_CIRCULATION.md) define the detailed boundaries and failure cases.

| ID | Requirement and acceptance | Information | Implementing modules |
| --- | --- | --- | --- |
| FR-01 | Show eligible campus-local room availability by date, party size and optional hour, with Pod/Squad/Max eligibility, matching browser/JSON results and pre-assignment privacy. Valid empty searches return no results and invalid inputs are rejected. | IR-02, IR-03 | `rooms` |
| FR-02 | Student confirms an eligible future reservation, sees own history, and may cancel an unstarted reservation. Another Student can rebook the availability made free by cancellation. Transaction and replay rules preserve one active booking per slot and return the original booking for the same confirmation. | IR-01–03 | `bookings`, `rooms` |
| FR-03 | Owner with Student role may check in from the original slot start inclusive until minute 15 exclusive. Reject early, late and unauthorized requests and preserve the first successful check-in timestamp. Countdown ends at the original slot end. | IR-01–03 | `bookings` |
| FR-04 | Staff only can confirm actual vacancy and give a reason for releasing an unchecked reservation from minute 15 inclusive until slot end exclusive. A different eligible Student may claim remaining time, automatically checking in on the same slot. Preserve original booking, release audit and original end; prevent competing successful claims. | IR-01–04 | `bookings`, `rooms` |
| FR-05 | Staff registers or edits room details, creates valid future hourly slots and blocks/reopens eligible unreserved slots. Browser/JSON counts update; competing reservation and block maintain consistent persisted state. | IR-01–03 | `rooms`, `bookings` |
| FR-06 | Sign in/out with exact application roles. Student can access only owned booking records and Student availability JSON. Staff-only actions, unauthenticated access and protected writes enforce role, ownership, HTTP method and CSRF checks. | IR-01–04 | `accounts`, `rooms`, `bookings` |
| FR-07 | Student filters catalogue by title, author, subject and campus and sees custody/eligible queue totals. Staff registers and edits title/copy metadata and manages available copy status. Duplicate references/copy registration and invalid ISBNs are controlled; held/loaned copies remain protected. | IR-05–08 | `circulation` |
| FR-08 | Student requests/cancels owned uncollected holds. Staff readies exact available copy for oldest eligible title/campus request. Ordinary READY pickup expires after 48 elapsed hours. Request replay, expiry and next allocation maintain queue order and record history. | IR-05, IR-06, IR-08 | `circulation` |
| FR-09 | Staff confirms physical checkout and return. Loan due after 14 calendar days at lending campus; maximum five active loans across campuses, including overdue. One 14-calendar-day renewal before due when no other eligible waiting student. Same checkout token returns original loan; overdue copies stay in custody state. | IR-05–08 | `circulation` |
| FR-10 | Student explicitly opts in to an owned, eligible same-campus booking from 24h before start until original slot end. An unchecked booking at/after minute 15 rejects new linking and READY allocation; an existing READY hold can be collected until actual closure/deadline. Valid cancellation/release atomically closes only uncollected linked holds; expiry closes them by deadline. Ordinary holds and collected loans remain protected. Retain FIFO and audit. | IR-02–08 | `bookings`, `circulation` |
| FR-11 | Student sees own holds, loans and history. Staff-only inventory, checkout, returns and audit enforce exact roles, with protected POST/CSRF writes. The Student-facing catalogue omits borrower identities and reading records. | IR-01, IR-05–08 | `accounts`, `circulation` |

## 4. Quality requirements

The established QR identifiers retain their earlier verification intent. Each is tested against the implemented requirements rather than a hypothetical production deployment.

| ID | Requirement | Acceptance method |
| --- | --- | --- |
| QR-01 | Consistency, timing and transaction safety. | Test one active room reservation/claim per slot, reserve/block contention, one READY/loan per physical copy, queue and loan-cap races, expiry and linked cleanup rollback. Verify SQLite integrity and foreign keys. |
| QR-02 | Availability parity and privacy. | Compare the same Student HTML and JSON filters/actions; reject role/owner violations and verify catalogue and availability exclude other users' records. |
| QR-03 | Responsive and keyboard-operable workflows. | Complete required Student and Staff workflows using keyboard and phone/desktop viewport checks, visible focus and validation feedback; avoid horizontal overflow. |
| QR-04 | Reproducible deployment and independent source verification. | Extract the final source ZIP independently of its exporter. Build in fresh Docker, apply migrations, repeat seed, run tests and all FRs, recreate container and check persisted records. Record revision and SHA-256. |

Security controls are specified by FR-06, FR-11 and QR-02. Production settings are documented for a future configured deployment. The local assessed environment uses fictional users and HTTP on loopback. Continuous real-world occupancy sensing, usability studies and live institutional circulation are outside the demonstrated system.

## 5. Traceability and change control

- [Implemented architecture and navigation](SYSTEM_DESIGN.md) and [ERD](ERD.md) describe the implementation of IR-01–08.
- [Task map](TASK_MAP.md) traces development and verification responsibilities; [verification status](VERIFICATION_STATUS.md) records actual tests and limitations for the FRs and QRs.
- The integrated requirements were verified on the Sprint 3 source audited at `e88db4e` and merged into `a59598f`. The final source `d9193de` was verified again from the assessed-source candidate with 219 tests and all eleven workflows. The originally specified independent QR-04 reviewer condition remains a documented limitation. The lead approved a single responsible member's assistant-executed clean-extraction, Docker and persistence verification as the technical T-25 closure evidence; a separate independent teammate run has not been recorded. Changes to requirements, policy or deployment need an updated task and affected acceptance checks.
