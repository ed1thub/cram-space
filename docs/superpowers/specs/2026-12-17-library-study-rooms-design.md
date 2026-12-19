# Cram Space library study rooms specification

**Status** Approved for implementation

**Scope** Hypothetical study-room inventory for the Melbourne and Sydney libraries

## Room inventory

Each campus library has 20 study rooms in the project scenario. Students may use them for solo study, online meetings, and group study for assignments, projects and exams. A student can include a classmate, teacher or counsellor in their group. The signed-in student makes the booking and counts in the declared party size.

| Type | Rooms per campus | Melbourne codes | Sydney codes | Eligible party |
| --- | ---: | --- | --- | --- |
| Pod | 7 | `ML-01` to `ML-07` | `SL-01` to `SL-07` | 1–2 people |
| Squad | 8 | `ML-08` to `ML-15` | `SL-08` to `SL-15` | 3–4 people. A party of 1–2 may book only when all seven Pods at the same campus and time already have active bookings. |
| Max | 5 | `ML-16` to `ML-20` | `SL-16` to `SL-20` | 3–6 people. Groups of 3–4 see Squad rooms first. Groups of 1–2 cannot book Max. |

The room number ranges by type are proposed assignments. The room code identifies the campus and library room. The exercise uses fictional rooms and schedule data. The submitted proposal describes one campus. This draft covers both libraries in the app with Melbourne preselected and recommends using Melbourne in the assessed demo until the group has recorded the scope expansion.

## Booking policy

- **A full Pod set.** Count Pods for the exact slot start and selected campus. Seven distinct Pods must have either a Reserved or Checked In booking when the student requests a Squad slot. A cancelled, released, blocked or missing Pod slot does not count as an active booking. A later Pod cancellation does not invalidate an existing Squad booking.
- **Party size.** Search and booking use an exact headcount from 1 to 6. A no-show claimant declares their own size and follows the same room rules. The declared count is stored on the new booking and shown to its owner. The public availability response omits booking holder and party size.
- **Hours.** Carry forward 9:00 am–6:00 pm, local to the selected campus. Keep one-hour slots. 5:00 pm is the last regular slot start and advance reservation closes when the slot starts. A staff-released 5:00–6:00 pm slot can still be claimed after release and before 6:00 pm. The original end is the hard stop.
- **Check-in and reclaim.** Keep the 15-minute check-in window, staff vacancy confirmation, one active reservation per slot, and retained cancellation and release history. The new claimant gets only the original remaining time.
- **Library availability.** Use the existing staff schedule to create future slots and block or reopen them. A missing slot is unavailable. The example schedule for the demo is fictional. Confirm actual days and closures before depicting live availability.

## Screens

Nur subsequently selected Time Finder. Students choose campus, date, number of people and optionally a start time. Search displays category, capacity, start and end times, and available or claimable counts. Students select a category and time and confirm. The server assigns an eligible physical room transactionally and reveals its room number only after success. Browser and JSON availability omit physical room and slot identifiers. If a Squad slot is offered to a small party, explain that every Pod is booked for that time. My bookings separates current and upcoming reservations from history and shows party size, check-in deadline, and original end. After check-in, display time remaining and show **Booking ended** at the end. Static local timestamps remain visible if scripting is disabled.

Staff choose a campus and date, review daily status totals and the overdue queue, and select a category and physical room for its booking log. They can update room display details and use the existing slot and no-show actions. The seeded library codes, categories and capacity rules define the fixed roster. The approved Time Finder visual direction is compact, responsive, crimson-accented and image-free.

## Global constraints

- Keep Django, SQLite, the current Student and Staff roles, ownership checks and booking audit history.
- The catalogue has 7 Pod, 8 Squad and 5 Max rooms per campus.
- Use campus-local 9:00 am–6:00 pm hours and one-hour slots.
- Apply the same party rules to HTML, JSON, reservations and remaining-time claims.
- Keep existing room, slot, booking and release IDs and retain unknown legacy data without inventing values.

## Approved decisions

1. A 3–4 person group may use Max, with Squad listed first.
2. A blocked Pod does not count toward the seven booked Pods.
3. Keep the existing one-hour and 15-minute policies, carry forward the proposed hours, and allow the final released slot to be claimed until 6:00 pm.
