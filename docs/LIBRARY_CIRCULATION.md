# Sprint 3 library circulation requirements

## Scope

See the [integrated SRS](SRS.md) for the informational and quality requirements across both modules and the full FR-01–13 [traceability](TRACEABILITY.md).

The original proposal describes six objectives for one campus and date/minimum-capacity search. The two-campus, exact-party-size scenario, chosen by Nur as team lead, extends that design while retaining those objectives, the one-active-reservation-per-room-and-slot constraint, and the availability API. The 21 December Sprint 3 design uses Option B, also chosen by Nur: physical-book borrowing with optional study-session-linked pickup, as a further scope extension following lecturer feedback that Nur reports. No written approval is held. FR-07–11 are the team's new requirements.

| Requirement | Acceptance |
| --- | --- |
| FR-01 Room search | Existing campus, date, hour, capacity, privacy and browser/JSON parity checks pass. |
| FR-02 Reservation | Owner can book within the [fair-use limits](BOOKING_RULES.md#current-roles-and-fair-use-limits), view and cancel before start. Cancellation history, confirmation replay and race protection hold. |
| FR-03 Check-in | Owner checks in from start to before minute 15. Countdown uses original end. |
| FR-04 No-show recovery | Staff confirm vacancy and reason. Eligible member claims the remaining time, even with three active bookings, with original end and release history preserved. |
| FR-05 Staff room controls | Staff register/edit rooms, add hourly slots, block and reopen. Competing writes preserve eligibility. |
| FR-06 Access | Exact role, ownership, sign-out, CSRF and JSON protections continue. |
| FR-07 Catalogue | Filter title, author, subject and campus. Show per-campus custody counts and eligible waiting requests. Staff maintain stable title/copy codes, metadata and unencumbered copy status. Form-level ISBN checks validate format and checksum; bibliographic accuracy requires operator verification. |
| FR-08 Holds | Per-title/campus FIFO among eligible requests; a member with an overdue loan or five active loans is skipped and keeps their place; staff confirm exact copy and readiness. Owner cancels, ordinary READY expires after 48 hours, retries are safe. |
| FR-09 Loans | Staff confirm physical checkout/return. Calendar-day due dates, five active loans, no new request or loan while one is overdue, contact details on overdue loans for staff, one eligible renewal, overdue custody and confirmation replay. |
| FR-10 Linked pickup | Explicit opt-in for own same-campus eligible room, at most 24 hours before start until end. Cancellation/no-show closes only uncollected associated requests. |
| FR-11 Circulation access | Exact Member/Staff roles, owner-only records, POST/CSRF protection, staff-only custody and moderation. No borrower identity in catalogue. Visitors may view the catalogue but cannot request. |

## Selected policy

Loan length is 14 calendar days in the lending campus timezone. The active loan limit is five across both campuses. A member with an overdue loan cannot request or borrow another book, and staff see their email, phone and address on that loan. A member with five active loans can still request, but cannot borrow until one is returned. In both cases their waiting requests stay in the queue but are skipped, so the next eligible member can be served. After the return they are served in the original order. A copy already ready for them stays reserved until its pickup deadline. A single 14-day renewal extends the original due date before it arrives, provided no other eligible member is waiting for the title/campus. Ordinary ready pickup lasts 48 elapsed hours. Linked requests may begin 24 hours before the room starts and expire by its original end. An unchecked reservation at or after minute 15 cannot receive new linked requests or new ready allocations. An already READY pickup remains collectible until actual closure or pickup expiry.

Fictional titles and copies use stable catalogue and inventory identifiers. A hold and a physical checkout are distinct transitions. Circulation records retain operational audit history. The development catalogue contains synthetic bibliography and holdings, identified as demonstration data in the catalogue. Its optional ISBN field is blank for the seeded titles. A member may view their own paginated closed-request and returned-loan history. A future production deployment would require a retention/anonymisation policy.

Search ignores case for plain English letters only, because SQLite does. A search for `école` does not find `ÉCOLE`. The sample catalogue is in English.

Books for sale are not lending copies. The book shop keeps its own stock, so a sale never changes what can be borrowed.

## Dependency order

T-28 models, policy, migrations and fixture; T-29 catalogue and inventory; T-30 ordinary circulation; T-31 linked pickup; T-32 integrated verification. The planned 56 hours are estimates. The original six requirements are regression gates at each slice. See [task map](TASK_MAP.md) and [verification status](VERIFICATION_STATUS.md) for observed results.
