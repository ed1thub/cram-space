# Implemented system design

Cram Space models two fictional library catalogues, with Melbourne preselected for the assessed demonstration. Its three logical layers run locally in Docker Compose. The browser communicates with a Django service, and Django reads and writes SQLite through its ORM. The default Compose service stores the database on the `sqlite_data` volume. The T-19 walkthrough uses a separate service configuration and its own volume for fictional data.

## Components

```mermaid
flowchart LR
    Student[Student] --> Browser[Browser]
    Staff[Campus staff] --> Browser
    Browser -->|HTML forms and availability JSON| Routes[Django URL routing, session and CSRF middleware]
    Routes --> Accounts[accounts]
    Routes --> Rooms[rooms]
    Routes --> Bookings[bookings]
    Routes --> Circulation[circulation]
    Rooms --> Availability[Shared slot availability]
    Bookings --> Availability
    Accounts --> ORM[Django ORM]
    Rooms --> ORM
    Bookings -->|Valid cancellation or release| Circulation
    Circulation -->|Owned room eligibility| Bookings
    Circulation --> ORM
    Bookings --> ORM
    ORM --> SQLite[(SQLite)]
```

- `accounts` manages sign-in, sign-out and the Student and Staff dashboards. Django stores password hashes and checks application groups on protected routes.
- `rooms` handles campus, date, party-size and optional start-time search, the read-only grouped Student availability endpoint, and staff room and slot management. The browser and JSON use the same eligibility rules and return room-type counts without physical room identifiers. Staff retain individual room logs and review overdue reservations.
- `bookings` handles confirmation, server-side room assignment, ownership, cancellation, check-in, staff vacancy-confirmed release and remaining-time claims. The allocation transaction rechecks availability and the count of booked Pods for the exact campus and hour. SQLite enforces one active booking per slot. A release and its audit record are written in one transaction.
- `circulation` manages the physical-book catalogue, per-campus inventory, fair hold queue, loans and audit. It uses the shared exact-role gates and campus timezone policy. Inventory, readiness, checkout, return, renewal and expiry recheck state inside SQLite IMMEDIATE transactions. A successful room cancellation or no-show release closes only active session-linked holds in the caller transaction.
- The [ERD](ERD.md) shows the stored information, relationships and booking transitions. The [booking rules](BOOKING_RULES.md) and [verification record](VERIFICATION_STATUS.md) map the behavior to acceptance checks.

## User navigation

```mermaid
flowchart TD
    Login[Sign in] --> Role{Application role}
    Role -->|Student| Student[Student Dashboard]
    Role -->|Staff| Staff[Staff Dashboard]
    Student --> Search[Find a study room]
    Student --> History[My bookings]
    Search -->|Choose time and type| Confirm[Confirm booking or claim]
    Confirm -->|Assign eligible room| Detail[Booking details and assigned room]
    History --> Detail
    Detail -->|Cancel or check in when eligible| Detail
    Staff --> Schedule[Staff Schedule]
    Schedule -->|Add or edit room or add slot| Form[Room or slot form]
    Form -->|Save| Schedule
    Schedule -->|Block or reopen future slot| Schedule
    Schedule -->|Review overdue reservation| Release[Confirm vacancy and record reason]
    Release --> Audit[View release record]
    Audit --> Schedule
    Student --> Logout[Sign out]
    Staff --> Logout
    Logout --> Login
```

Staff release and another student's claim operate on the same slot. The system preserves the initial booking, release event and original end time. The final report can pair these diagrams with the project proposal, the SRS and evidence from the tested revision.

## Circulation navigation

```mermaid
flowchart TD
    Student[Student dashboard] --> Catalogue[Find books]
    Student --> Library[My library]
    Catalogue --> Request[Request book]
    Room[Owned eligible booking detail] --> Link[Opt in to linked pickup]
    Request --> Library
    Link --> Library
    Library --> Cancel[Cancel uncollected request]
    Library --> Renew[Renew eligible loan]
    Staff[Staff dashboard] --> Circulation[Staff circulation]
    Circulation --> Inventory[Title and copy inventory]
    Circulation --> Queue[Hold queue and readiness]
    Circulation --> Loan[Checkout and return]
    Circulation --> Audit[Operational audit and expiry]
    Queue --> Loan
```

The protected catalogue exposes aggregate counts. Student holds and loans are owner-scoped, while the Staff workspace exposes operational data to exact Staff accounts. Writes require POST and CSRF. Both room closure and its linked cleanup use the same atomic transaction. The guarded local demonstration clock fails closed when its isolated data is invalid or missing.
