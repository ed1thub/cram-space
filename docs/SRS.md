# System requirements specification

## 1. Purpose and scope

Cram Space is a web application for a not-for-profit library in Melbourne and Sydney. Members of the public join for free, find and reserve hourly study rooms, borrow books and buy books. Staff manage available rooms, confirm vacancy, release unused reservations and hand over shop orders. The library also supports optional study-session-linked pickups. All workflows share Member and Staff accounts and can recover uncollected linked resources through an audited room action.

The original proposal specified one campus, date/minimum-capacity search and six room objectives. The two-campus exact-party-size room catalogue and the circulation extension, both chosen by Nur as team lead, retain those objectives under FR-01–06 and add FR-07–11. Public membership and the book shop add FR-12–13. The application is demonstrated with fictional Melbourne and Sydney room and book data in local Docker with SQLite. The book shop takes a mock card payment: nothing is charged and only the last 4 card digits are stored. Real payment processing, fines and late fees, email sending or verification, login rate limiting, child accounts and guardian consent, delivery, production library records, e-book licensing, RFID and transfers between campuses are outside the current scope.

### Changes from the proposal

All six proposal objectives are kept as FR-01 to FR-06. These parts differ:

| Proposal | Delivered | Who decided |
| --- | --- | --- |
| One campus | Two fictional libraries, Melbourne and Sydney | Chosen by Nur, December 2026 |
| Search by minimum capacity | Search by party size, matched to Pod, Squad or Max rooms | Chosen by Nur with the two-library room catalogue |
| Six room objectives | Book lending and linked pickup added (FR-07 to FR-11) | Chosen by Nur, who reports that the lecturer suggested book borrowing |
| University students | Public library members; the Student role is now Member. Book shop added (FR-12, FR-13) | Nur reports that the supervisor suggested both on 21 December 2026 |
| Django templates, HTML, CSS and basic JavaScript | The same at run time. React and TypeScript generate some template parts before release | Chosen by Nur, 20 December 2026. No separate frontend server is needed |

No written approval of these changes is held.

| Actor | Information and actions needed |
| --- | --- |
| Visitor | See the home page, lending catalogue and shop prices without an account. Walk in to read and study. |
| Member | Join for free, buy books, search aggregate availability and books, create and manage owned reservations and requests, check in, claim eligible released time, see own deadlines, history and renewal eligibility. |
| Staff | Maintain room/slot and physical inventory records, verify vacancies and physical custody, release no-shows, process holds/loans and expiry, review operational audit records, manage sale stock, collect and refund orders. |

## 2. Informational requirements

The IR identifiers consolidate information requirements for the integrated system. Attributes, relationships and constraints are detailed in the [database design](ERD.md).

| ID | Information required and integrity | Access |
| --- | --- | --- |
| IR-01 | User identity, authentication and application role. Unique 8-digit member number and unique email. Email has one stored form: lower case, with an international domain in Unicode, so every spelling of an address reaches the same account. An account that already had an 8-digit number and no email keeps an empty email and logs in by number. A member profile holds address and optional phone. One effective Member or Staff role is required for protected actions. | Authenticated role gates; users see their own session identity. |
| IR-02 | Room code, campus, name/location and capacity; hourly slot start, end and blocked status. Unique campus room codes and room/start pairs. | Member sees aggregate eligible time/category counts before assignment; Staff manages physical rooms and slots. |
| IR-03 | Booking owner, assigned slot, party size, status, confirmation token and creation, check-in and cancellation times. At most one active booking per slot. | Owner sees their reservation and history; Staff sees necessary operational records. |
| IR-04 | Release event identifies original booking, Staff actor, timestamp and vacancy reason. One event per released booking; original slot and history retained. | Staff audit view. |
| IR-05 | Book title reference, title, author, subject, optional ISBN; copy code, campus, location and custody status. Physical copy identity and title/campus remain stable. | Member catalogue shows metadata and counts; Staff manages inventory and copy batches. |
| IR-06 | Book request owner, title, campus, optional booking/copy, status, request/readiness/expiry/closure timestamps and replay token. Unique active request per owner/title/campus and unique READY allocation per copy. | Owner sees own requests/history; Staff views queue and custody data. |
| IR-07 | Loan borrower, physical copy, optional fulfilled hold, checkout/due/return timestamps, renewal count and confirmation token. At most one unreturned loan per copy. | Owner sees own loans/history; Staff records physical handoffs. |
| IR-08 | Circulation events record kind, instant, actor where applicable, relevant hold/copy/loan and reason; copy registration retains batch token, Staff actor and submitted details. | Staff operational audit; member sees own permitted history. |
| IR-09 | Sale item per title and campus with price and stock, separate from lending copies; one-use stock form token. | Visitors and Members see price and stock; Staff manages them. |
| IR-10 | Order owner, title, campus, unit price, quantity, last 4 card digits, checkout token, status (Paid, Collected, Refunded), timestamps, refund reason, the Staff member who collected it (`collected_by`) and the Staff member who acted last (`handled_by`, empty when the member refunded). A collection whose Staff member was not kept by an earlier version is shown as not recorded. | Owner sees own orders; Staff sees all. |

## 3. Functional requirements and acceptance criteria

FR-01 to FR-13 are the final scope and are all mandatory for the integrated demonstration. The first six trace directly to the original proposal objectives. The five circulation objectives trace to the circulation extension. FR-12 and FR-13 come from the public membership extension, which the team lead reports the supervisor suggested at the demonstration on 21 December 2026; no written approval is held. The [traceability index](TRACEABILITY.md) links each requirement to its code, tests and results. [Booking rules](BOOKING_RULES.md) and [circulation policy](LIBRARY_CIRCULATION.md) define the detailed boundaries and failure cases.

| ID | Requirement and acceptance | Information | Implementing modules |
| --- | --- | --- | --- |
| FR-01 | Show eligible campus-local room availability by date, party size and optional hour, with Pod/Squad/Max eligibility, matching browser/JSON results and pre-assignment privacy. Valid empty searches return no results and invalid inputs are rejected. | IR-02, IR-03 | `rooms` |
| FR-02 | Member confirms an eligible future reservation, sees own history, and may cancel an unstarted reservation. Another Member can rebook the availability made free by cancellation. A standard reservation is refused when the member already has three active bookings that have not ended. A remaining-time claim is allowed at that limit and counts towards it afterwards. No two of a member's active bookings may start at the same time, including a claim. Transaction and replay rules preserve one active booking per slot and return the original booking for the same confirmation. | IR-01–03 | `bookings`, `rooms` |
| FR-03 | Owner with Member role may check in from the original slot start inclusive until minute 15 exclusive. Reject early, late and unauthorized requests and preserve the first successful check-in timestamp. Countdown ends at the original slot end. | IR-01–03 | `bookings` |
| FR-04 | Staff only can confirm actual vacancy and give a reason for releasing an unchecked reservation from minute 15 inclusive until slot end exclusive. A different eligible Member may claim remaining time, automatically checking in on the same slot, even when they already have three active bookings (see FR-02). Preserve original booking, release audit and original end; prevent competing successful claims. | IR-01–04 | `bookings`, `rooms` |
| FR-05 | Staff registers or edits room details, creates valid future hourly slots and blocks/reopens eligible unreserved slots. Browser/JSON counts update; competing reservation and block maintain consistent persisted state. | IR-01–03 | `rooms`, `bookings` |
| FR-06 | Sign in/out with exact application roles. Member can access only owned booking records and Member availability JSON. Staff-only actions, unauthenticated access and protected writes enforce role, ownership, HTTP method and CSRF checks. | IR-01–04 | `accounts`, `rooms`, `bookings` |
| FR-07 | Member filters catalogue by title, author, subject and campus and sees custody/eligible queue totals. Staff registers and edits title/copy metadata and manages available copy status. Duplicate references/copy registration and invalid ISBNs are controlled; held/loaned copies remain protected. | IR-05–08 | `circulation` |
| FR-08 | Member requests/cancels owned uncollected holds. Staff readies exact available copy for oldest eligible title/campus request. Ordinary READY pickup expires after 48 elapsed hours. A waiting Member with an overdue loan or five active loans is skipped but keeps their place, and is served in the original order after a return. Request replay, expiry and next allocation maintain queue order and record history. | IR-05, IR-06, IR-08 | `circulation` |
| FR-09 | Staff confirms physical checkout and return. Loan due after 14 calendar days at lending campus; maximum five active loans across campuses, including overdue. A Member with five active loans can still request, but receives no allocation until one is returned. No new request, allocation or loan while one is overdue; a copy already READY stays reserved until its deadline and can be collected once the overdue book, or one of the five, is returned. Staff see the member's email, phone and address on overdue loans. One 14-calendar-day renewal before due when no other eligible waiting member. Same checkout token returns original loan; overdue copies stay in custody state. | IR-05–08 | `circulation` |
| FR-10 | Member explicitly opts in to an owned, eligible same-campus booking from 24h before start until original slot end. An unchecked booking at/after minute 15 rejects new linking and READY allocation; an existing READY hold can be collected until actual closure/deadline. Valid cancellation/release atomically closes only uncollected linked holds; expiry closes them by deadline. Ordinary holds and collected loans remain protected. Retain FIFO and audit. | IR-02–08 | `bookings`, `circulation` |
| FR-11 | Member sees own holds, loans and history. Staff-only inventory, checkout, returns and audit enforce exact roles, with protected POST/CSRF writes. The Member-facing catalogue omits borrower identities and reading records. | IR-01, IR-05–08 | `accounts`, `circulation` |
| FR-12 | A visitor joins free with first name, last name, email, address, optional phone and password, and receives a unique 8-digit member number. Members and Staff log in with number or email. The account page edits email, address and phone; a new email must be unused and needs the current password. Visitors see the home page, catalogue and shop without an account; rooms, requests and checkout require membership. | IR-01 | `accounts` |
| FR-13 | Member buys 1 to 5 copies of one title for pickup at one campus by mock card payment (16 digits, name, expiry `MM/YY` not past, 3-digit CVC). Stock check and reduction share the payment transaction; a repeated submission returns the first order; a changed price takes no payment. Staff restocking from an out-of-date page keeps the newer price. Full card details are never stored. Member refunds an uncollected order; Staff collects, or refunds any order with a reason. A refunded order still shows who collected it. A paid order older than 14 days is labelled Not collected, with no automatic refund. | IR-05, IR-09, IR-10 | `shop` |

## 4. Quality requirements

The established QR identifiers retain their earlier verification intent. Each is tested against the implemented requirements rather than a hypothetical production deployment.

| ID | Requirement | Acceptance method |
| --- | --- | --- |
| QR-01 | Consistency, timing and transaction safety. | Test one active room reservation/claim per slot, reserve/block contention, one READY/loan per physical copy, queue and loan-cap races, expiry and linked cleanup rollback. Verify SQLite integrity and foreign keys. |
| QR-02 | Availability parity and privacy. | Compare the same Member HTML and JSON filters/actions; reject role/owner violations and verify catalogue and availability exclude other users' records. |
| QR-03 | Responsive and keyboard-operable workflows. | Complete required Member and Staff workflows using keyboard and phone/desktop viewport checks, visible focus and validation feedback; avoid horizontal overflow. |
| QR-04 | Reproducible deployment and independent source verification. | Extract the final source ZIP independently of its exporter. Build in fresh Docker, apply migrations, repeat seed, run tests and all FRs, recreate container and check persisted records. Record revision and SHA-256. |

Security controls are specified by FR-06, FR-11, FR-12, FR-13 and QR-02. Production settings are documented for a future configured deployment. The local assessed environment uses fictional users and HTTP on loopback. Continuous real-world occupancy sensing, usability studies and live institutional circulation are outside the demonstrated system.

## 5. Traceability and change control

- [Implemented architecture and navigation](SYSTEM_DESIGN.md) and [ERD](ERD.md) describe the implementation of IR-01–10.
- [Task map](TASK_MAP.md) traces development and verification responsibilities; [verification status](VERIFICATION_STATUS.md) records actual tests and limitations for the FRs and QRs.
- The integrated requirements were verified on the Sprint 3 source audited at `e88db4e` and merged into `a59598f`. The Sprint 3 source `d9193de` was verified again from the assessed-source candidate with 219 tests and all eleven workflows. The originally specified independent QR-04 reviewer condition remains a documented limitation. The lead approved a single responsible member's assistant-executed clean-extraction, Docker and persistence verification as the technical T-25 closure evidence; a separate independent teammate run has not been recorded. FR-01 to FR-13 were verified again at `2002564` on 25 December 2026 and merged into `main` as `c10b9c3`; see the [verification status](VERIFICATION_STATUS.md). Changes to requirements, policy or deployment need an updated task and affected acceptance checks.
