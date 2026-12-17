# Cram Space Library Study Rooms Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let students at either fictional MIT library book an appropriately sized study room according to campus availability and the Pod fallback rule.

**Architecture:** Extend the existing room catalogue and booking model using the current Django application and SQLite. Use the canonical room code to derive its campus and type. Apply one admission rule in search and within the existing reservation and claim transactions.

**Tech Stack:** Django 5.2, Django REST Framework, Python `zoneinfo`, SQLite, Django templates, CSS, browser JavaScript and Docker Compose.

**Spec:** [Library study rooms specification](../specs/2026-12-17-library-study-rooms-design.md)

## Global Constraints

- Keep Django, SQLite, the current Student and Staff roles, ownership checks and booking audit history.
- The catalogue has 7 Pod, 8 Squad and 5 Max rooms per campus.
- Use campus-local 9:00 am–6:00 pm hours and one-hour slots.
- Apply the same party rules to HTML, JSON, reservations and remaining-time claims.
- Keep existing room, slot, booking and release IDs and retain unknown legacy data without inventing values.

## Review Focus

- Six Pods are booked and one is blocked, missing or released. A small group cannot book Squad under the draft strict rule. Task 3.
- All Melbourne Pods are booked at 2:00 pm. The count does not enable Sydney or the next hour. Task 3.
- A Pod cancellation races a small-party Squad reservation. Recompute inside the write transaction and honour an already confirmed reservation. Task 3.
- A direct reserve or claim POST submits a missing, invalid or incompatible party size. Reject it without changing either booking history or availability. Task 3.
- A 5:00 pm slot ends at 6:00 pm after a remaining-time claim. The server rejects a new action at cutoff and a resumed browser shows the slot ended. Tasks 2, 3 and 4.

---

### Task 0: Record approved scope

**Files:** `PROJECT_CONTEXT.md` and this spec/plan. The final verification task updates `docs/BOOKING_RULES.md`, `docs/SYSTEM_DESIGN.md`, `docs/TASK_MAP.md` and `README.md` for delivered behavior.

- [ ] Confirm the Max minimum headcount, the blocked-Pod fallback and the hours and final-slot claim rule from the spec.
- [ ] Fetch current `main` and verify its baseline with `python manage.py check`, `python manage.py makemigrations --check --dry-run` and `python manage.py test` in Docker.
- [ ] After user approval, update `PROJECT_CONTEXT.md` with the fictional library scenario, the approved roster and rules, and the intended assessed demo scope. Mark changes as planned until they ship. Keep the original proposal and past evidence as historical records.
- [ ] Commit `Record approved library study room scope`.

### Task 1: Install the fixed room inventory

**Files:** Create `rooms/library_policy.py` and `rooms/migrations/0003_library_room_code.py`. Modify `rooms/models.py`, `rooms/forms.py`, `rooms/management/commands/seed_rooms.py`, `rooms/tests.py` and `rooms/test_staff_schedule.py`.

**Interfaces:** `Room.library_code` is nullable, unique and five characters. `library_room_type(code: str) -> str` returns `pod`, `squad` or `max` for a valid code. `library_campus(code: str) -> str` returns `M` or `S`. `library_room_capacity(code: str) -> int` maps the approved ranges to 2, 4 or 6. The current `Room.capacity` remains the stored public capacity.

- [ ] Add `test_library_catalogue_is_exact_and_seed_is_repeatable`, asserting two sets of 20 unique canonical codes and exact 7/8/5 counts and capacities after two seed runs. Include invalid codes `ML-00`, `SL-21` and `M3.01`. Add `test_library_inventory_migration_preserves_legacy_rows`, asserting existing room and slot IDs survive and a legacy code stays null.
- [ ] Run the focused inventory tests and confirm they fail on the current catalogue.
- [ ] Add the field and validate the fixed code ranges and capacity. Extend the existing sample seeder to create the 40 fictional library rooms by canonical code. Keep the code, type and capacity fixed once registered. Staff can edit display details and manage slots. Preserve existing rows as legacy records.
- [ ] Run `python manage.py test rooms.tests rooms.test_staff_schedule` and the migration drift check. Verify twice-seeded data. Commit `Add Melbourne and Sydney library catalogues`.

### Task 2: Apply campus-local operating hours

**Files:** `rooms/library_policy.py`, `rooms/forms.py`, `rooms/views.py`, `rooms/availability.py`, `rooms/management/commands/seed_rooms.py`, `rooms/templatetags/slot_times.py`, `rooms/test_staff_schedule.py` and `rooms/test_search.py`.

**Interfaces:** `library_timezone(campus: str) -> ZoneInfo` returns `Australia/Melbourne` or `Australia/Sydney`. `library_day_bounds(day: date, campus: str) -> tuple[datetime, datetime]` returns aware same-day 09:00 and 18:00 bounds. `is_library_slot(slot: Slot) -> bool` checks canonical inventory, the campus-local hourly grid, exact one-hour duration and inclusion in those bounds.

- [ ] Add `test_library_hours_in_each_campus_and_season`. On a winter and summer date in each campus, reject 08:00 and 18:00 starts, accept 09:00 and 17:00 starts and assert the final slot ends at 18:00 local. Add `test_legacy_or_out_of_hours_slot_is_not_offered`.
- [ ] Run the focused hours tests and observe failures for the missing campus hours policy.
- [ ] Use the selected room's campus when interpreting staff slot input and rendering times. Seed only the nine daily hours in test schedules. Add a shared current-catalogue/day filter for student search. Keep existing staff block/reopen behavior. Retain legacy booking details and cancellations, with search and new access restricted to valid library slots.
- [ ] Run `python manage.py test rooms.test_staff_schedule rooms.test_search`. Commit `Apply campus library booking hours`.

### Task 3: Enforce party sizes in search and writes

**Files:** Create `bookings/migrations/0002_booking_party_size.py`. Modify `rooms/library_policy.py`, `rooms/forms.py`, `rooms/availability.py`, `rooms/api.py`, `rooms/views.py`, `bookings/models.py`, `bookings/views.py`, `templates/rooms/search.html`, `templates/bookings/reservation_unavailable.html`, `rooms/test_search.py`, `rooms/test_availability_api.py`, `bookings/test_reservations.py` and `bookings/test_claims.py`.

**Interfaces:** `search_slots(date, party_size, *, campus="M", student=None)` returns same-campus slot results with the existing availability states and permitted action set. `allows_party(slot: Slot, party_size: int) -> bool` uses the chosen room rule and checks the seven canonical Pod codes for that slot's campus and start. New requests supply `party_size` from 1 to 6. `Booking.party_size` is nullable for legacy rows. Keep the existing availability JSON fields. Accept legacy `min_capacity` as an input alias for headcount when `party_size` is omitted, with a validation error if both differ.

- [ ] Add `test_party_size_matrix_matches_html_and_json` covering 1, 2, 3, 4, 5 and 6, plus invalid 0 and 7. For small groups verify six active Pods plus one free, blocked, released or missing keeps Squad ineligible, seven active makes Squad eligible, and neither another campus nor another hour satisfies the rule. Include Max rejection for parties of 1–2.
- [ ] Add `test_small_party_fallback_rechecks_before_write`. Search when all seven Pods are booked, cancel one Pod before submitting the Squad request, expect HTTP 409 and no booking. Reverse the order and verify the confirmed Squad booking remains valid. Use file-backed SQLite connections for the contention case. Add `test_claim_uses_new_party_size_and_respects_final_end` with a valid match before 18:00, an invalid size, and rejection at exactly 18:00.
- [ ] Run the focused tests and observe the old capacity-only rules fail the new assertions.
- [ ] Extend search and forms with campus and exact headcount. On reserve and claim, validate headcount and recompute the rule within the existing SQLite writer transaction using the actual room and slot. Store the accepted count. Preserve filters on a stale result and prevent new writes to legacy rooms. Show a small-group Squad explanation only where its rule passes.
- [ ] Run `python manage.py test rooms.test_search rooms.test_availability_api bookings`. Commit `Enforce party size and Pod fallback rules`.

### Task 4: Present booking status, party size and end time

**Files:** `templates/rooms/search.html`, `templates/rooms/staff_schedule.html`, `templates/bookings/detail.html`, `templates/bookings/history.html`, `bookings/views.py`, `bookings/test_check_in.py`, new `static/bookings/countdown.js`.

**Interfaces:** Owner views show `booking.party_size` where known. Checked-in detail renders `data-booking-end` and `data-server-now` using aware ISO times. Continue to use the slot end as the authoritative deadline.

- [ ] Add `test_booking_detail_keeps_original_end_and_declared_party_size`. Check a regular booking and the remaining-time booking on the same slot render the same end. In Chrome start at 17:59:58, advance to 18:00 and verify **Booking ended**, including when the tab is resumed after expiry.
- [ ] Run the focused checks and observe the missing detail and end-state output.
- [ ] Display the room code and type in student and staff views. Show party size to the owner. Use a countdown only for a checked-in booking and show the static local deadline with JavaScript disabled. Keep existing check-in, sign-out and staff vacancy controls. Apply the selected visual styling once the user chooses a prototype.
- [ ] Run `python manage.py test bookings.test_check_in bookings.test_claims` and the browser cases. Commit `Show library booking details and remaining time`.

### Task 5: Verify the integrated application

**Files:** `PROJECT_CONTEXT.md`, `README.md`, `docs/BOOKING_RULES.md`, `docs/SYSTEM_DESIGN.md`, `docs/TASK_MAP.md` and `docs/VERIFICATION_STATUS.md`.

- [ ] Run Django system, migration drift and full suite checks on a fresh Docker database. Also migrate a copy of legacy test data and confirm IDs, timestamps and ownership and release relationships survive.
- [ ] Replay FR-01 through FR-06. Use a solo Pod booking, a two-person Squad fallback, a group of four in Squad and a group of six in Max. Show campus isolation, competing writes, cancellation, staff control and the 18:00 cutoff with fictional data. Compare browser and JSON and check SQLite integrity.
- [ ] Update the documented room catalogue, timing, booking policy and observed results. Preserve old test evidence under its tested revision. Commit the verified branch, open a PR to `main`, check CI and provide a paste-ready approval comment after successful review.

## Integration order

Land the catalogue interfaces first. Staff hours work and party-rule test development can run in parallel after that. Meet on the single booking policy before wiring up the screens and timer. Use the user's previously authorised parallel approach after plan approval and finish with one integrated review.
