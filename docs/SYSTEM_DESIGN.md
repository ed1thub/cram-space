# Implemented system design

Cram Space models two fictional library catalogues, with Melbourne preselected for the assessed demonstration. Its three logical layers run locally in Docker Compose. The browser communicates with a Django service, and Django reads and writes SQLite through its ORM. The default Compose service stores the database on the `sqlite_data` volume. The T-19 walkthrough uses a separate service configuration and its own volume for fictional data.

## Components

```mermaid
flowchart LR
    Member[Member] --> Browser[Browser]
    Staff[Library staff] --> Browser
    Visitor[Visitor] --> Browser
    Browser -->|HTML forms and availability JSON| Routes[Django URL routing, session and CSRF middleware]
    Routes --> Accounts[accounts]
    Routes --> Rooms[rooms]
    Routes --> Bookings[bookings]
    Routes --> Circulation[circulation]
    Routes --> Shop[shop]
    Shop --> ORM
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

- `accounts` manages sign-up, sign-in, sign-out, the account page and the Member and Staff dashboards. Django's `username` column holds the 8-digit member number, `MemberProfile` holds address and phone, and a small authentication backend accepts the number or the email. `accounts/emails.py` defines the one stored form of an email, used by sign-up, login, the account page, seeding and the migrations. Django stores password hashes and checks application groups on protected routes. Visitors can open the home page, lending catalogue and shop list.
- `rooms` handles campus, date, party-size and optional start-time search, the read-only grouped Member availability endpoint, and staff room and slot management. The browser and JSON use the same eligibility rules and return room-type counts without physical room identifiers. Staff retain individual room logs and review overdue reservations.
- `bookings` handles confirmation, server-side room assignment, ownership, cancellation, check-in, staff vacancy-confirmed release and remaining-time claims. The allocation transaction rechecks availability and the count of booked Pods for the exact campus and hour. SQLite enforces one active booking per slot. A release and its audit record are written in one transaction.
- `circulation` manages the physical-book catalogue, per-campus inventory, fair hold queue, loans and audit. One shared rule decides which waiting requests can be served, and pages look it up once for all their titles. It uses the shared exact-role gates and campus timezone policy. Inventory, readiness, checkout, return, renewal and expiry recheck state inside SQLite IMMEDIATE transactions. A successful room cancellation or no-show release closes only active session-linked holds in the caller transaction.
- `shop` manages sale stock and orders, apart from the lending copies in `circulation`. Checkout is a mock: it validates the card form, keeps only the last 4 digits and charges nothing. The price check, stock reduction and order are one SQLite transaction, and a one-use token makes a repeated submission return the first order. The Staff stock form carries the price it showed, so an unchanged price never overwrites a newer one. Orders are picked up at the library that holds the stock. An order keeps who collected it separately from who acted last.
- `config` holds the settings, URL routing and the middleware that shows the application's own pages for denied access, missing records, a busy database and a button's address opened without pressing the button, as happens after logging in again.
- The [SRS](SRS.md) defines the informational, functional and quality requirements. The [ERD](ERD.md) shows stored information, relationships and state transitions. The [booking rules](BOOKING_RULES.md) and [verification record](VERIFICATION_STATUS.md) map behavior to acceptance checks.

The deployed browser interface uses Django templates, HTML, CSS and JavaScript. The frontend directory holds the React/TypeScript components and CSS generation sources used at build time. The generated template partials and static assets are committed, enabling the normal Docker application to run without a separate frontend server. The JSON availability endpoint is read-only and uses the same server-side room eligibility logic as the browser interface.

## User navigation

```mermaid
flowchart TD
    Visitor[Visitor home] --> Public[Find books and shop]
    Visitor --> Join[Join] --> Welcome[Member number]
    Visitor --> Login[Log in by number or email]
    Login --> Role{Application role}
    Welcome --> Member[Member home]
    Role -->|Member| Member
    Role -->|Staff| Staff[Staff dashboard]
    Member --> Search[Find rooms]
    Member --> Workspace[My workspace]
    Member --> Shop[Shop]
    Member --> Account[My account]
    Shop --> Checkout[Mock checkout] --> Receipt[Demo receipt]
    Workspace --> Orders[My orders tab]
    Orders --> Receipt
    Staff --> BookShop[Book shop]
    BookShop --> Collect[Collect or refund orders]
    BookShop --> Stock[Sale stock]
    Workspace --> History[My bookings tab]
    Workspace --> Library[My library tab]
    Member --> Catalogue[Find books]
    Search -->|Choose time and type| Confirm[Confirm booking or claim]
    Confirm -->|Assign eligible room| Detail[Booking details and assigned room]
    History --> Detail
    Detail -->|Cancel or check in when eligible| Detail
    Staff --> Schedule[Room schedule]
    Staff --> Circulation[Circulation]
    Schedule -->|Add or edit room or add slot| Form[Room or slot form]
    Form -->|Save| Schedule
    Schedule -->|Block or reopen future slot| Schedule
    Schedule -->|Review overdue reservation| Release[Confirm vacancy and record reason]
    Release --> Audit[View release record]
    Audit --> Schedule
    Member --> Logout[Log out]
    Staff --> Logout
    Logout --> Login
```

Staff release and another member's claim operate on the same slot. The system preserves the initial booking, release event and original end time. The final report can pair these diagrams with the project proposal, the SRS and evidence from the tested revision.

## Circulation navigation

```mermaid
flowchart TD
    Member[Member home] --> Catalogue[Find books]
    Member --> Workspace[My workspace]
    Workspace --> Library[My library tab]
    Workspace --> Bookings[My bookings tab]
    Bookings --> Room[Owned eligible booking detail]
    Catalogue --> Request[Request book]
    Room --> Link[Opt in to linked pickup]
    Request --> Library
    Link --> Library
    Library --> Cancel[Cancel uncollected request]
    Library --> Renew[Renew eligible loan]
    Library --> History[Own closed requests and returned loans]
    Staff[Staff dashboard] --> Circulation[Circulation]
    Circulation --> Inventory[Books tab]
    Inventory --> Details[Book details, copy controls and activity history]
    Circulation --> Queue[Holds tab and readiness]
    Circulation --> Loan[Loans tab, checkout and return]
    Circulation --> Audit[Operational audit and expiry]
    Queue --> Loan
```

The catalogue is public and shows copy counts only, never who holds a book. Requesting a book needs a Member account. Member holds and loans are owner-scoped, while the Staff workspace exposes operational data to exact Staff accounts. Writes require POST and CSRF. Both room closure and its linked cleanup use the same atomic transaction. The guarded local demonstration clock fails closed when its isolated data is invalid or missing.
