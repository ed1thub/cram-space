# Cram Space – Entity Relationship Diagram

## Task T-06 – Shared Database Design

The original database relationships have been retained.
The ERD has been expanded to include attributes,
primary keys, foreign keys and cardinalities.

```mermaid
erDiagram
    USER ||--o{ BOOKING : makes
    USER ||--o{ RELEASE_EVENT : records
    USER ||--o| MEMBER_PROFILE : has
    USER }o--o{ GROUP : belongs_to
    ROOM ||--o{ SLOT : contains
    SLOT ||--o{ BOOKING : has
    BOOKING ||--o| RELEASE_EVENT : generates

    USER {
        int id PK
        string username UK "8-digit member number"
        string first_name
        string last_name
        string email UK "unique ignoring case"
        string password
        boolean is_active
    }

    MEMBER_PROFILE {
        int id PK
        int user_id FK, UK
        string address
        string phone "optional"
    }

    GROUP {
        int id PK
        string name UK
    }

    ROOM {
        int id PK
        string name
        string location
        int capacity
        string library_code UK
    }

    SLOT {
        int id PK
        int room_id FK
        datetime starts_at
        datetime ends_at
        boolean is_blocked
    }

    BOOKING {
        int id PK
        int slot_id FK
        int student_id FK
        string status
        int party_size
        uuid confirmation_token
        datetime created_at
        datetime checked_in_at
        datetime cancelled_at
    }

    RELEASE_EVENT {
        int id PK
        int booking_id FK, UK
        int released_by_id FK
        datetime released_at
        string reason
    }
```
## Database Constraints and Business Rules

### Room
- Room capacity must be greater than zero. A coded library room has the fixed capacity of its Pod, Squad or Max category. Legacy rows may omit the library code.

### Slot
- Each slot belongs to one room.
- Database checks enforce whole-hour starts, a duration of 60 elapsed minutes and unique room/start pairs. These prevent overlapping slots within a room on the hourly grid.
- Staff can block or reopen future slots without active bookings. The T-09 write checks both conditions in the same update that changes the block flag.

### Booking
- Each booking belongs to one member and one slot. The column keeps its original name, `student_id`, as do the hold and loan tables.
- A standard reservation is refused when the member already has three active bookings that have not ended. A remaining-time claim is allowed at that limit and counts towards it afterwards. No two of a member's active bookings may start at the same time, including a claim. The application checks this inside the booking transaction.
- A slot can have only one active booking at a time.
- Reserved and Checked In are active booking statuses.
- Cancelled and Released bookings must remain in the database for history.
- Members can only manage their own bookings. New bookings store a party size of 1–6. Legacy bookings may omit it.
- Each Time Finder confirmation has a unique token for that member. Repeated submissions reuse the original booking. Bookings created before tokens were introduced can omit it.
- Booking and slot-blocking operations must use coordinated transactions.

### ReleaseEvent
- Each released booking can have only one release event.
- Only authorised staff can release a booking.
- The release timestamp, responsible staff member and reason must be recorded.

### Authentication and Authorisation
- Use Django's built-in User and Group models.
- Each application user must have exactly one role: Member or Staff.
- `username` holds a random member number from 10000000 to 99999999. Members and Staff log in with it or with their email. A non-empty email is unique. The application stores one form of it: trimmed, lower case, with an `xn--` domain written in Unicode. A database index also refuses two emails that differ only in the case of plain English letters. Migration `accounts/0004` converts existing emails and stops, naming the primary keys, if two accounts would share one.
- Role permissions must be enforced on the server.

### Timezone
- All timestamps must be timezone-aware.
- Library slots use Australia/Melbourne or Australia/Sydney for local dates and hours. The historical baseline uses Melbourne.

## Booking State Transition Diagram

```mermaid
stateDiagram-v2
    [*] --> Reserved : Member reserves future slot

    Reserved --> Cancelled : Cancel before slot starts
    Reserved --> CheckedIn : Check in before 15-minute deadline
    Reserved --> Released : Staff confirms no-show at or after 15 minutes

    Released --> [*]

    [*] --> CheckedIn : New booking via remaining-time claim

    note right of Released
        Original booking remains in history.
        Staff release must occur before slot ends.
    end note

    note right of CheckedIn
        Remaining-time claim creates a new booking
        for a different member on the same slot.
        Claim must occur before original slot ends
        while no active booking exists.
        Original slot end time is unchanged.
    end note

    Cancelled --> [*]
```

At slot end, the booking retains its stored status. The server closes timed actions using the slot end timestamp.

### Booking Status Values

| Display Status | Database Value |
|---|---|
| Reserved | reserved |
| Checked In | checked_in |
| Cancelled | cancelled |
| Released | released |

### Booking Transition Rules

- Members can reserve available and unblocked future slots, within the fair-use limits.
- Members can cancel their own reserved bookings before the slot starts.
- Members can check in from the slot start time until, but not including, 15 minutes after the start.
- Staff can release a still-Reserved booking from the 15-minute mark inclusive until the slot end exclusive, after confirming that the room is vacant.
- After staff release, a different eligible member can claim the remaining time before the original slot ends when no active booking exists.
- Rebooking creates a new booking with checked_in status.
- Rebooking must retain the original slot end time.
- The original released booking and its release event must remain in the database.
- Cancelled and released bookings must not be deleted.
- Only one active booking is permitted per slot.

### Concurrency Rules

- Booking, cancellation, release, rebooking and slot-blocking operations must preserve database consistency.
- Use coordinated SQLite write transactions.
- T-11 acquires the SQLite write lock before rechecking slot eligibility and inserting a reservation. T-09 checks the slot and active bookings within its block or reopen update.
- T-15 checks the release window and Reserved status in the update that marks a booking Released. The release event is written in the same transaction. An audit failure rolls back the status change.
- T-17 acquires the SQLite write lock before rechecking claim eligibility and inserting a Checked In booking on the original slot. The partial unique constraint limits the slot to one active booking.
- Enforce a conditional unique constraint for active bookings.
- Revalidate slot availability before completing a booking.

### Implementation Ownership

- Gagan: Shared database models, migrations, authentication and staff room and slot management.
- Daksh: Reservations, cancellation, booking history and availability JSON.
- Nur: Browser room search, student check-in, staff release and rebooking.

## T-06 – ERD Review and Sign-off

Initial review: 3 December 2026

### Design Decisions

- Retained the original entities and database relationships.
- Added detailed attributes, primary keys and foreign keys.
- Retained Django's built-in User and Group models.
- Defined shared database constraints.
- Standardised booking status values.
- Documented remaining-time claims as new Checked In bookings.
- Confirmed that remaining-time claims use the original slot.
- Clarified the 15-minute staff release boundary.
- Confirmed that claims close at the original slot end time.

### Peer Review Feedback

- The initial Django and authentication setup was reviewed positively.
- No additional database fields were requested for FR-03 or FR-04.
- The requested remaining-time claim update has been incorporated.
- The second local V-01 setup passed. [PR #2](https://github.com/ed1thub/cram-space/pull/2) merged the baseline on 6 December 2026. Keep individual setup evidence with the Week 4 coursework.

### Original baseline verification

- All four shared database models implemented.
- Initial database migrations generated and applied.
- Database constraints tested.
- All 33 automated tests passed.
- Sample rooms and slots created successfully.
- Repeated sample data seeding verified.

### Sign-off Status

Nur confirmed on 5 December 2026 (Melbourne time) that Nur, Daksh and Gagan agreed on the ERD and release/claim model.

The team also confirmed the existing module split and screen navigation on 5 December 2026 (Melbourne time), as reported by Nur. T-06 is complete. The table is that plan, not a record of who did the work; see the [task map](TASK_MAP.md).

| Module | Planned responsibilities |
| --- | --- |
| `accounts` | Gagan owns sign-in, sign-out and role checks. |
| `rooms` | Nur owns T-10 browser search, Daksh owns T-12 availability JSON, and Gagan owns staff room and slot management. |
| `bookings` | Daksh owns reservations, cancellation and booking history. Nur owns check-in, staff release and remaining-time claims. |

## Implemented screen navigation

| Role | Path after sign-in | Actions and results |
| --- | --- | --- |
| Visitor | Home → Find books, Shop or Join | Browse the lending catalogue and shop prices. Joining gives a member number. |
| Member | Home → Find rooms | Filter by campus, date, party size and optional hour. Book a future slot or claim released time, then see the assigned room. The Member-only availability endpoint uses the same filters and eligibility rules. |
| Member | My workspace → My bookings → booking detail | View owned bookings. Eligible cancellation or check-in returns to the booking detail with the new status. An eligible member may opt in to a linked book pickup from the booking detail. |
| Member | Find books → request; My workspace → My library | Request a title/campus, view own requests and loans, cancel uncollected pickups or renew eligible loans. View own closed request and return history. |
| Member | Shop → checkout → receipt; My workspace → My orders; account menu → My account | Buy 1 to 5 copies with the mock card payment, refund an uncollected order, edit email, address and phone. |
| Staff | Book shop → Orders to collect, Stock | Collect or refund orders; put titles on sale and change price and stock. |
| Staff | Room schedule | Add and edit rooms, add slots, and block or reopen eligible slots. Updates return to the schedule with a status message. |
| Staff | Room schedule → overdue reservation or release record | Confirm vacancy and release an eligible booking. The release screen shows staff actor, release time, reason and affected linked pickups. |
| Staff | Circulation → Books, Holds, Loans | Maintain book metadata and copy custody, confirm readiness, checkout and return, and review operational audit/expiry. |

See the [verification status](VERIFICATION_STATUS.md) for observed results.

## Sprint 3 circulation extension

```mermaid
erDiagram
    USER ||--o{ BOOK_HOLD : requests
    USER ||--o{ BOOK_LOAN : borrows
    USER |o--o{ CIRCULATION_EVENT : acts
    BOOKING |o--o{ BOOK_HOLD : optional_link
    BOOK_TITLE ||--o{ BOOK_COPY : inventory
    BOOK_TITLE ||--o{ COPY_REGISTRATION : registers
    USER ||--o{ COPY_REGISTRATION : submits
    BOOK_TITLE ||--o{ BOOK_HOLD : requested
    BOOK_COPY |o--o{ BOOK_HOLD : allocated
    BOOK_COPY ||--o{ BOOK_LOAN : lent
    BOOK_HOLD |o--o| BOOK_LOAN : fulfilled_by
    BOOK_HOLD |o--o{ CIRCULATION_EVENT : concerns
    BOOK_LOAN |o--o{ CIRCULATION_EVENT : concerns
    BOOK_COPY |o--o{ CIRCULATION_EVENT : concerns
    BOOK_TITLE {
        int id PK
        string catalogue_code UK
        string title
        string author
        string subject
        string isbn
    }
    BOOK_COPY {
        int id PK
        int title_id FK
        string code UK
        string campus
        string location
        string status
    }
    COPY_REGISTRATION {
        uuid token PK
        int title_id FK
        int staff_id FK
        string campus
        string location
        int quantity
    }
    BOOK_HOLD {
        int id PK
        int student_id FK
        int title_id FK
        int booking_id FK
        int copy_id FK
        string campus
        string status
        datetime requested_at
        datetime ready_at
        datetime expires_at
        datetime closed_at
        uuid request_token
    }
    BOOK_LOAN {
        int id PK
        int student_id FK
        int copy_id FK
        int hold_id FK
        datetime checked_out_at
        datetime due_at
        datetime returned_at
        int renewal_count
        uuid confirmation_token UK
    }
    CIRCULATION_EVENT {
        int id PK
        string kind
        datetime at
        int actor_id FK
        int hold_id FK
        int copy_id FK
        int loan_id FK
        string reason
    }
```

Partial unique constraints allow one active hold per student/title/campus, one READY hold per copy and one unreturned loan per copy. The hold request UUID is unique per student; the checkout confirmation UUID is unique across loans. A copy registration token records the original batch input so a repeated submission cannot create additional physical copies. Choices, lifecycle timestamps, quantity and renewal bounds have database checks. Relationships are protected from deletion. The circulation services enforce matching title, campus, borrower, queue eligibility and physical custody across tables in the same SQLite writer transaction.

### Circulation state transitions

```mermaid
stateDiagram-v2
    [*] --> Waiting: Eligible Member request
    Waiting --> Ready: Staff assigns exact available copy in FIFO order
    Waiting --> Cancelled: Owner cancels or linked room closes
    Waiting --> Expired: Linked session deadline
    Ready --> Fulfilled: Staff physically checks out copy
    Ready --> Cancelled: Owner cancels or linked room closes
    Ready --> Expired: Pickup deadline
    Fulfilled --> [*]
    Cancelled --> [*]
    Expired --> [*]
```

Checkout creates a loan and changes the copy from HELD or AVAILABLE to ON_LOAN. A physical return records `returned_at` and restores availability for the normal queue; eligible renewal changes the loan's due date once. Cancellation or expiry of a READY hold releases its held copy. Room cancellation/no-show release closes uncollected linked holds in the booking transaction and preserves fulfilled holds, outstanding physical loans and independent requests.

## Book shop

```mermaid
erDiagram
    BOOK_TITLE ||--o{ SALE_ITEM : sold_as
    SALE_ITEM ||--o{ STOCK_SUBMISSION : changed_by
    SALE_ITEM ||--o{ ORDER : ordered
    USER ||--o{ ORDER : buys
    USER |o--o{ ORDER : collects
    USER |o--o{ ORDER : handles
    SALE_ITEM {
        int id PK
        int title_id FK
        string campus
        decimal price
        int stock
    }
    STOCK_SUBMISSION {
        uuid token PK
        int item_id FK
        decimal price
        int stock_change
    }
    ORDER {
        int id PK
        int member_id FK
        int item_id FK
        string book_title
        string campus
        decimal unit_price
        int quantity
        string status
        string card_last4
        uuid checkout_token
        datetime paid_at
        datetime collected_at
        datetime refunded_at
        int collected_by_id FK
        int handled_by_id FK
        string refund_reason
    }
```

- One sale item per title and campus. Price is above zero and stock is never negative. Sale stock is separate from `BOOK_COPY`, so a sale never changes what can be borrowed.
- A stock submission token stops a repeated form from adding stock twice.
- An order keeps the title, campus and unit price as paid. Quantity is 1 to 5. The checkout token is unique per member.
- Status is `paid`, then `collected` or `refunded`; a collected order can still be refunded by Staff. The database accepts only matching timestamps: none for `paid`, only `collected_at` for `collected`, and `refunded_at` for `refunded`. Refunding an uncollected order returns its copies to stock.
- `collected_by_id` is the Staff member who handed over the order and is never changed by a refund. `handled_by_id` is the Staff member who acted last, and is empty when the member refunded. Migration `shop/0004` copies the collector for orders still `collected`. For orders refunded after collection the earlier version had already replaced the collector, so it stays empty.
- Only the last 4 card digits are stored. Payment is a mock and nothing is charged.
