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
    Rooms --> Availability[Shared slot availability]
    Bookings --> Availability
    Accounts --> ORM[Django ORM]
    Rooms --> ORM
    Bookings --> ORM
    ORM --> SQLite[(SQLite)]
```

- `accounts` manages sign-in, sign-out and the Student and Staff dashboards. Django stores password hashes and checks application groups on protected routes.
- `rooms` handles campus, date and party-size search, the read-only Student availability endpoint, and staff room and slot management. The browser and JSON use the same filter and eligibility rules. The room code determines campus and room type. The booking transaction reuses the party rules, including a count of booked Pods for the same campus and hour.
- `bookings` handles ownership, reservations, cancellation, check-in, staff vacancy-confirmed release and remaining-time claims. SQLite enforces one active booking per slot. A release and its audit record are written in one transaction.
- The [ERD](ERD.md) shows the stored information, relationships and booking transitions. The [booking rules](BOOKING_RULES.md) and [verification record](VERIFICATION_STATUS.md) map the behavior to acceptance checks.

## User navigation

```mermaid
flowchart TD
    Login[Sign in] --> Role{Application role}
    Role -->|Student| Student[Student Dashboard]
    Role -->|Staff| Staff[Staff Dashboard]
    Student --> Search[Find a study room]
    Student --> History[My bookings]
    Search -->|Book or claim| Detail[Booking detail]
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
