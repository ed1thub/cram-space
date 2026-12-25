# Cram Space – Booking Rules and Acceptance Checks

## T-01 – Shared Requirements Agreement

Initial review: 3 December 2026

**Status:** Complete. Team agreement recorded on 5 December 2026.

## Library study rooms

The configured room catalogue for each campus has seven Pods, eight Squads and five Max rooms under codes `ML-01`–`ML-20` or `SL-01`–`SL-20`. Pods admit parties of 1–2. Squads admit 3–4, or 1–2 when all seven Pods at the same campus and exact start time have a Reserved or Checked In booking. A blocked or missing Pod does not contribute to this count. Max admits 3–6, and Squad results appear first for parties of 3–4.

Library slots start on the hour from 9:00 am to 5:00 pm campus-local time and last one hour. Booking actions use the declared party size. The server rechecks eligibility before each reservation or remaining-time claim. A subsequent cancellation does not invalidate a confirmed Squad booking. Each booking retains the original end even when a different member claims the remainder.

The Time Finder interface searches grouped room-type availability by campus, date, party size and optional hourly start. Member browser and JSON results disclose category counts and availability states. They omit physical room and slot identifiers. On confirmation the transaction selects an eligible available room from the requested category and hour. The booking owner sees the assigned room number after the reservation or claim succeeds. Repeating the same confirmation returns the original booking, including after cancellation or release. A new confirmation can create another eligible booking. Staff retain individual room and slot controls and release records.

The T-01 record below describes the original agreement. The rules above are the current library rules.

## Current roles and fair-use limits

Rooms are booked by members. Membership is free, and the Student role is now named Member. Visitors without an account cannot search or book rooms.

- A standard reservation is refused when the member already has three active bookings (Reserved or Checked In) that have not ended.
- A remaining-time claim is allowed at that limit and counts towards it afterwards.
- No two of a member's active bookings may start at the same time, including a claim.
- A refused booking shows the reason.

The sections below are the original team agreement and keep its wording. Read "Student" as "Member".

## 1. Agreed Booking Rules

### Room and Slot Management
- Room capacity must be greater than zero.
- Slots start on the hourly grid and last 60 elapsed minutes.
- Slots for the same room must not overlap.
- Staff can block or reopen future slots without active bookings.

### Reservations and Cancellation
- Students can reserve available, unblocked future slots.
- Only one active booking is permitted per slot.
- Students can manage only their own bookings.
- Reserved bookings can be cancelled before the slot starts.
- Cancelled bookings remain in the booking history.

### Student Check-in
- Check-in opens at the slot start time.
- Check-in closes at the 15-minute mark.
- Only the student who owns the reservation can check in.

### Staff Release
- Staff release opens at the 15-minute mark.
- Staff must confirm the room is vacant.
- Release must occur before the original slot ends.
- A release event records the staff member, timestamp and reason.
- The original released booking remains in the database.

### Remaining-Time Claim
- A different student can claim the remaining time after staff releases the slot and when no active booking exists.
- The claim creates a new booking with checked_in status.
- The new booking uses the same slot.
- The original slot end time remains unchanged.
- Claims close when the original slot ends.

### Authentication and Permissions
- Student and Staff roles use Django Groups.
- Users must have exactly one application role.
- Permissions and booking ownership must be enforced server-side.

### Database Consistency
- Only reserved and checked_in bookings are considered active.
- Booking history must be preserved.
- Booking and slot-blocking operations require coordinated transactions.
- All timestamps must be timezone-aware.

## 2. Acceptance Checks

| ID | Acceptance Check | Expected Result |
|---|---|---|
| AC-01 | Search for available study rooms | Available rooms and slots displayed |
| AC-02 | Reserve an available future slot | Booking created |
| AC-03 | Reserve an already booked slot | Request rejected |
| AC-04 | Reserve a blocked slot | Request rejected |
| AC-05 | Cancel own booking before start | Status becomes cancelled |
| AC-06 | Modify another student's booking | Access denied |
| AC-07 | Check in during the grace period | Status becomes checked_in |
| AC-08 | Check in at or after 15 minutes | Request rejected |
| AC-09 | Staff attempts release before 15 minutes | Request rejected |
| AC-10 | Staff confirms no-show at or after 15 minutes, before slot ends | Booking released |
| AC-11 | Different student claims released slot before end | New checked_in booking created |
| AC-12 | Original student attempts remaining-time claim | Request rejected |
| AC-13 | Claim at or after slot end | Request rejected |
| AC-14 | Student accesses staff functionality | Access denied |
| AC-15 | Staff blocks a future unreserved slot | Slot blocked |
| AC-16 | Staff blocks an actively booked slot | Request rejected |
| AC-17 | Create overlapping slots | Validation rejects the request |
| AC-18 | Simultaneous booking requests | At most one active booking succeeds |
| AC-19 | Review booking history after rebooking | Original booking and release event retained |
| AC-20 | Simultaneous blocking and booking | Database consistency preserved |

## 3. Planned Responsibilities

This is the split the team agreed on 5 December 2026, before most of the code was written. It is not a record of who did the work; see the [task map](TASK_MAP.md).

### Gagan
- Shared database foundation and migrations.
- Authentication and role-based permissions.
- FR-05: Staff room and slot management.
- FR-06: Access control.

### Daksh
- FR-01: Authenticated availability JSON in T-12.
- FR-02: Reservations, cancellation and booking history.

### Nur
- FR-01: Browser room search and availability in T-10.
- FR-03: Student check-in.
- FR-04: Staff release and remaining-time claims.

## 4. Verification Status

See the [verification status](VERIFICATION_STATUS.md) for actual results and pending SRS checks. The scenarios above describe the agreed behaviour.

## 5. Team Confirmation

The team agreed on requirement ownership, booking rules and acceptance checks. Nur recorded the team's confirmation on 5 December 2026 (Melbourne time). T-01 is complete.

The shared ERD sign-off is tracked under T-06.

## Library circulation rules (FR-07–11)

See [circulation requirements](LIBRARY_CIRCULATION.md) for the acceptance matrix and scope. The normal hold queue orders eligible requests by request timestamp and primary key within a title and campus. Staff confirm the exact copy in custody. The five active-loan limit applies across campuses, including overdue loans. A member with an overdue loan cannot request or check out another book until it is returned. Staff see that member's email, phone and address on the overdue loan. One renewal is permitted before the due instant when no other eligible member is waiting; another READY hold alone does not block renewal. A waiting member with an overdue loan or five active loans is skipped but keeps their place, so they do not block another member's allocation, checkout or renewal. A copy already READY for them stays reserved until its deadline.

Room linkage requires explicit Member consent and an owned, eligible booking at the same campus. An unchecked reservation at minute 15 cannot receive a new request or ready allocation. A previously READY linked pickup may still be collected until the room is actually released or its pickup deadline arrives. Valid room cancellation and staff-confirmed no-show release atomically close only WAITING or READY linked holds. Release and loan audits are retained; checkout, return and loan due dates are independent of room status.
