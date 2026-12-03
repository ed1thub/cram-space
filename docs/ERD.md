# Cram Space – Entity Relationship Diagram

## Task T-06 – Shared Database Design

The original database relationships have been retained.
The ERD has been expanded to include attributes,
primary keys, foreign keys and cardinalities.

```mermaid
erDiagram
    USER ||--o{ BOOKING : makes
    USER ||--o{ RELEASE_EVENT : records
    USER }o--o{ GROUP : belongs_to
    ROOM ||--o{ SLOT : contains
    SLOT ||--o{ BOOKING : has
    BOOKING ||--o| RELEASE_EVENT : generates

    USER {
        int id PK
        string username
        string password
        boolean is_active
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
- Room capacity must be greater than zero.

### Slot
- Each slot belongs to one room.
- Each slot has a fixed duration of 60 minutes.
- The combination of room and starts_at must be unique.
- The end time must be later than the start time.
- Staff can only block future slots without active bookings.

### Booking
- Each booking belongs to one student and one slot.
- A slot can have only one active booking at a time.
- Reserved and Checked In are active booking statuses.
- Cancelled and Released bookings must remain in the database for history.
- Students can only manage their own bookings.
- Booking and slot-blocking operations must use coordinated transactions.

### ReleaseEvent
- Each released booking can have only one release event.
- Only authorised staff can release a booking.
- The release timestamp, responsible staff member and reason must be recorded.

### Authentication and Authorisation
- Use Django's built-in User and Group models.
- Each application user must have exactly one role: Student or Staff.
- Role permissions must be enforced on the server.

### Timezone
- All timestamps must be timezone-aware.
- The application uses Australia/Melbourne as its local timezone.

## Booking State Transition Diagram

```mermaid
stateDiagram-v2
    [*] --> Reserved : Student books available slot
    Reserved --> Cancelled : Student cancels before start
    Reserved --> CheckedIn : Student checks in within 15 minutes
    Reserved --> Released : Staff confirms no-show
    Cancelled --> [*]
    CheckedIn --> [*] : Slot ends
    Released --> [*]
```

### Booking Status Values

| Display Status | Database Value |
|---|---|
| Reserved | reserved |
| Checked In | checked_in |
| Cancelled | cancelled |
| Released | released |

### Booking Transition Rules

- Students can reserve available and unblocked future slots.
- Students can cancel their own reserved bookings before the slot starts.
- Students can check in from the slot start time until, but not including, 15 minutes after the start.
- Staff can release an unchecked reservation after the 15-minute grace period and before the slot ends, following confirmation that the room is vacant.
- A different student can claim the remaining time of a released slot.
- Rebooking creates a new booking with checked_in status.
- Rebooking must retain the original slot end time.
- The original released booking and its release event must remain in the database.
- Cancelled and released bookings must not be deleted.
- Only one active booking is permitted per slot.

### Concurrency Rules

- Booking, cancellation, release, rebooking and slot-blocking operations must preserve database consistency.
- Use coordinated SQLite write transactions.
- Enforce a conditional unique constraint for active bookings.
- Revalidate slot availability before completing a booking.

### Implementation Ownership

- Gagan: Shared database models, migrations, authentication and staff room and slot management.
- Daksh: Room search, availability, reservations, cancellation and booking history.
- Nur: Student check-in, staff release and rebooking.
