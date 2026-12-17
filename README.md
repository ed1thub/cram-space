# Cram Space

Cram Space is the BN332 G1_Mel campus study room booking project. Students search the fictional Melbourne and Sydney library catalogues and reserve hourly study rooms. Staff manage slots and release vacant rooms after the check-in window closes.

[Project status](PROJECT_CONTEXT.md) · [Contributing](CONTRIBUTING.md) · [Booking rules](docs/BOOKING_RULES.md) · [System design](docs/SYSTEM_DESIGN.md) · [Database design](docs/ERD.md)

## Quick start

### Docker Compose

Start Docker Desktop or another Docker engine with Compose. From the source folder or an extracted source ZIP, run:

```sh
docker compose up --build -d
```

The service applies migrations on startup. Once [http://127.0.0.1:8000/](http://127.0.0.1:8000/) shows the sign-in page, load demo data:

```sh
docker compose exec web python manage.py seed_rooms
docker compose exec web python manage.py seed_accounts
```

`seed_accounts` prompts for passwords for the fictional roles listed under [Demo Accounts](#demo-accounts).

```sh
docker compose exec web python manage.py test -v 2
docker compose down
```

The `sqlite_data` volume keeps bookings and demo accounts across container recreation and `docker compose down`. Use `CRAM_SPACE_PORT` to choose a different localhost port if 8000 is in use. For example, run `$env:CRAM_SPACE_PORT = '8001'` in PowerShell before starting Compose. This setup is for local testing and demonstrations.

The [T-19 results](docs/SPRINT_1_CLOSEOUT.md#t-19-independent-walkthrough-and-freeze) refer to the pinned Sprint 1 revision. To rehearse the current library workflow with staged Melbourne time, start a fresh isolated project with `docker compose -p cram-library-demo -f compose.t19.yaml up --build -d`. Use the same project and Compose file for `exec web python manage.py seed_accounts` and `exec web python -m config.t19_demo status`. Use the printed date on localhost port 8001. Book `ML-01` and `ML-02` at 10:00 am with a party of one, then advance through `check-in`, `release` and `claim` with the same clock command.

## Native Python setup

The native setup uses Python 3.14.3 and the versions pinned in `requirements.txt`.

### Windows (PowerShell)

Create a virtual environment:

```powershell
python -m venv .venv
```

Activate the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks the activation script, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

The execution policy change applies only to the current PowerShell session.

### macOS and Linux

```sh
python3 -m venv .venv
source .venv/bin/activate
```

### Install Dependencies

```sh
python -m pip install -r requirements.txt
```

The project dependencies are pinned in requirements.txt.

### Verify Installation

```sh
python --version
python -m django --version
python manage.py check
```

Expected Django system check:

```text
System check identified no issues (0 silenced).
```

## Database Setup

The application uses SQLite for local development.

Apply all committed database migrations:

```sh
python manage.py migrate
```

Verify the shared migrations:

```sh
python manage.py showmigrations rooms bookings
```

All listed migrations should be marked as applied, including the rooms migration for hourly slot constraints.

Do not generate new migrations unless you have changed the database models as part of an assigned task.

## Demo Accounts

Create three fictional Student accounts and one fictional Staff account:

```sh
python manage.py seed_accounts
```

The command prompts for passwords when creating new accounts.

Available demo usernames:

| Username | Application Role |
|---|---|
| student_demo | Student |
| student_demo_2 | Student |
| student_demo_3 | Student |
| staff_demo | Staff |

Choose strong local passwords. Do not commit or share real credentials.

The command is safe to rerun sequentially. Existing compatible accounts are skipped without modifying their passwords or roles. Unexpected username collisions are reported, and existing accounts are left unchanged.

## Sample Rooms and Slots

Populate the local database:

```sh
python manage.py seed_rooms
```

The command creates 20 fictional rooms per library, using `ML-01`–`ML-20` in Melbourne and `SL-01`–`SL-20` in Sydney.

| Room type | Numbers in each library | Party size |
| --- | --- | --- |
| Pod | 01–07 | 1–2 |
| Squad | 08–15 | 3–4. Parties of 1–2 may book when all seven Pods are booked at that campus and hour. |
| Max | 16–20 | 3–6. Squad results appear first for parties of 3–4. |

On an empty database the sample command creates 2,520 fictional slots across seven days starting tomorrow at each campus. Slots run hourly from 9:00 am to 6:00 pm local time, with 5:00 pm as the final start. Same-day reruns match by room code and preserve existing names, locations and blocked slots. Use the demo schedule for local development and demonstrations.

## Run the Development Server

```sh
python manage.py runserver
```

Open:

http://127.0.0.1:8000/

Log in using one of the fictional demo accounts.

Students and Staff are redirected to their respective dashboards. Server-side role checks prevent unauthorised dashboard access.

From the Student Dashboard, select **Find a study room**. Choose a campus, date and party size, then select **Book** on an available future slot. The booking opens with the status **Reserved**. You can also open it from **My bookings**. Select **Cancel booking** before the slot starts to free it. The cancelled booking stays in your history.

For check-in, open your Reserved booking from **My bookings**. Select **Check in** from the slot start until 15 minutes after it starts, exclusive. The booking detail shows the recorded campus-local time and a countdown to the original end. History shows **Checked In**.

From the Staff Dashboard, select **Staff Schedule**. Choose a campus and edit room display details from the directory. **Add room** registers a missing library code and derives its capacity. In **Add slot**, select the room by code and location and enter a future campus-local start on the hour. The system sets the end 60 minutes later. Choose a date to view its schedule. For seeded slots, use tomorrow's date. Eligible slots show **Block slot** or **Reopen slot**. The Student browser search and JSON show the updated availability.

From minute 15 until the slot ends, **Review overdue reservation** opens the release form for a Reserved booking. Staff Schedule identifies each slot by room name, location and start time. Confirm the room is vacant, enter the no-show reason and select **Release reservation**. **View release record** shows who released it, when and why. The original booking appears as **Released** in the student's history.

After release, sign in as a different Student and search for the same campus and date with the claimant's party size. If the slot still has time remaining and no active booking, select **Book and check in**. The new **Checked In** booking ends at the original slot end time.

## Availability JSON

While signed in with a Student account, open `/api/availability/?date=YYYY-MM-DD&campus=M&party_size=4` using a date with seeded slots. The endpoint uses the same Django session and campus, date and party-size filters as **Find a study room**. Campus defaults to `M`. The previous `min_capacity` parameter is accepted as an alias for exact party size.

The response is a JSON object with a `slots` list. Each slot has its ID, a `room` object with ID, name, location and capacity, start and end timestamps with offsets for the selected campus, the browser availability label and an `eligible_actions` list. An available future slot returns `["reserve"]`. A released slot that the signed-in Student can claim returns `["claim"]` and **Available to claim**. Submit either action through Student room search.

A valid search without matches returns an empty list. Missing or invalid filters return HTTP 400 with field errors. Signed-out requests and accounts without exclusive Student access receive HTTP 403. Responses omit booking and student identifiers and the party size of any current booking.

## Automated Testing

Run the complete test suite:

```sh
python manage.py test -v 2
```

Run tests for individual applications:

```sh
python manage.py test accounts -v 2
python manage.py test rooms -v 2
python manage.py test bookings -v 2
```

The suite covers authentication, role and ownership checks, room and slot validation, reservation and cancellation, timed check-in, staff release, remaining-time claims, and browser/JSON availability parity. See the [verification record](docs/VERIFICATION_STATUS.md) for results tied to specific revisions.

## Project structure

| Path | Responsibility |
| --- | --- |
| `accounts/` | Sign-in, roles, dashboards and fictional demo accounts |
| `rooms/` | Rooms, slots, availability search, JSON and staff controls |
| `bookings/` | Reservations, check-in, release, claims and audit history |
| `config/` | Django settings and URL routing |
| `templates/` and `static/` | Browser templates and styles |
| `docs/` | Design, booking rules, task dependencies and verification evidence |
| `compose.yaml` and `Dockerfile` | Local Docker setup with persistent SQLite |

## Shared Database Design

The shared database foundation contains:

- Django User and Group models
- Room
- Slot
- Booking
- ReleaseEvent

Refer to [docs/ERD.md](docs/ERD.md) for database relationships, attributes, constraints, booking status transitions and shared business rules.
