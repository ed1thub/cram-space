# Cram Space

Cram Space is the BN332 G1_Mel campus study room booking project. Students search, reserve and check in to fixed study-room slots. Staff manage slots and release vacant rooms after the check-in window closes.

[Sprint 1 project context](PROJECT_CONTEXT.md)

[Entity Relationship Diagram and Booking Rules](docs/ERD.md)

[Booking Rules and Acceptance Checks](docs/BOOKING_RULES.md)

## Technology Stack

- Python 3.14.3
- Django 5.2.20
- Django REST Framework 3.18.3
- SQLite
- Django Templates
- HTML and CSS
- Git and GitHub

## Prerequisites

The baseline has been developed and tested using:

- Python 3.14.3
- pip 25.3
- Git
- Visual Studio Code (recommended)

## Start Here

Clone the repository:

```sh
git clone https://github.com/ed1thub/cram-space.git
cd cram-space
```

For development, create a task branch from the latest main:

```sh
git switch main
git pull origin main
git switch -c sprint1/t<task-number>-<short-name>
```

Replace the task number and short name with your assigned task.

The T-07/T-08 baseline is on `main`. See [PR #2](https://github.com/ed1thub/cram-space/pull/2) for the merge and verification record.

## Local Development Setup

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

The command creates five fictional study rooms:

| Room | Location | Capacity |
|---|---|---:|
| Study Room A | Library - Level 1 | 4 |
| Study Room B | Library - Level 1 | 6 |
| Study Room C | Library - Level 2 | 8 |
| Collaboration Room | Building B - Level 1 | 12 |
| Quiet Study Room | Building C - Level 2 | 2 |

The command generates:

- Seven days of future availability, starting tomorrow.
- Eight 60-minute slots per room per day.
- Daily availability from 9:00 am to 5:00 pm.
- 280 slots on an initially empty database.

Run the command again on the same day to verify that existing sample data is not duplicated.

Existing room capacities and blocked-slot settings are preserved. A later run extends the future schedule. Seeding matches fictional rooms by name and location and uses the lowest room ID if several match. Renaming or moving a sample room may cause a later seed run to recreate it under the original details.

These commands are intended for local development, not production deployment.

## Run the Development Server

```sh
python manage.py runserver
```

Open:

http://127.0.0.1:8000/

Log in using one of the fictional demo accounts.

Students and Staff are redirected to their respective dashboards. Server-side role checks prevent unauthorised dashboard access.

From the Student Dashboard, select **Find a study room**. Choose a Melbourne date and minimum capacity, then select **Book** on an available future slot. The booking opens with the status **Reserved**. You can also open it from **My bookings**. Select **Cancel booking** before the slot starts to free it. The cancelled booking stays in your history.

For check-in, open your Reserved booking from **My bookings**. Select **Check in** from the slot start until 15 minutes after it starts, exclusive. The booking detail shows the recorded Melbourne time and the history shows **Checked In**.

From the Staff Dashboard, select **Staff Schedule**. Use **Add room** or edit a room from the directory. In **Add slot**, choose the room by name and location and enter a future Melbourne start time on the hour. The system sets the end 60 minutes later. Choose a date to view its schedule. For seeded slots, use tomorrow's date. Eligible slots show **Block slot** or **Reopen slot**. The Student browser search and JSON show the updated availability.

From minute 15 until the slot ends, **Review overdue reservation** opens the release form for a Reserved booking. Staff Schedule identifies each slot by room name, location and start time. Confirm the room is vacant, enter the no-show reason and select **Release reservation**. **View release record** shows who released it, when and why. The original booking appears as **Released** in the student's history.

After release, sign in as a different Student and search for the same date. If the slot still has time remaining and no active booking, select **Book and check in**. The new **Checked In** booking ends at the original slot end time.

## Availability JSON

While signed in with a Student account, open `/api/availability/?date=YYYY-MM-DD&min_capacity=4` using a date with seeded slots. The endpoint uses the same Django session and Melbourne date and capacity filters as **Find a study room**.

The response is a JSON object with a `slots` list. Each slot has its ID, a `room` object with ID, name, location and capacity, start and end timestamps with Melbourne offsets, the browser availability label and an `eligible_actions` list. An available future slot returns `["reserve"]`. A released slot that the signed-in Student can claim returns `["claim"]` and **Available to claim**. Submit either action through Student room search.

A valid search without matches returns an empty list. Missing or invalid filters return HTTP 400 with field errors. Signed-out requests and accounts without exclusive Student access receive HTTP 403. Responses omit booking and student identifiers.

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

### Current Test Coverage

| Test Category | Tests |
|---|---:|
| Authentication | 8 |
| Account seeding | 3 |
| Room model | 3 |
| Slot model | 9 |
| Booking model | 6 |
| ReleaseEvent model | 3 |
| Sample room seeding | 4 |
| Student room search | 10 |
| Availability JSON | 7 |
| Booking role and ownership | 7 |
| Staff room and slot management | 10 |
| Student reservation workflow | 7 |
| Student check-in | 7 |
| Staff no-show release and integration | 13 |
| Remaining-time claims | 6 |
| Total | 103 |

Local verification of the original baseline on 3 December 2026 (commit `1bc570c`):

- All 33 automated tests passed.
- Django system check reported zero issues.
- Shared database migrations applied successfully.
- Sample account creation, reruns and username collisions tested.
- Sample room creation and repeated execution tested.

The [second local V-01 verification](docs/V01_WINDOWS_VERIFICATION.md) records the 6 December 2026 Windows setup, migrations, seed reruns, four demo account checks and 33 passing tests on PR revision `5996419`.

The room search tests cover student access, Melbourne date and capacity filters, availability, privacy, invalid and empty results, and read-only requests. Slot tests cover rejection of invalid direct writes and elapsed duration across the end of daylight saving. See [verification status](docs/VERIFICATION_STATUS.md) for current evidence and remaining integration work.

## Project Structure

```text
cram-space/
├── accounts/
├── rooms/
├── bookings/
├── config/
├── templates/
├── static/
├── docs/
│   └── ERD.md
├── manage.py
├── requirements.txt
├── PROJECT_CONTEXT.md
└── README.md
```

## Shared Database Design

The shared database foundation contains:

- Django User and Group models
- Room
- Slot
- Booking
- ReleaseEvent

Refer to [docs/ERD.md](docs/ERD.md) for database relationships, attributes, constraints, booking status transitions and shared business rules.

## Development Guidelines

- Use the agreed accounts, rooms and bookings applications.
- Use Django templates and SQLite for local development.
- Preserve the agreed model fields and booking status values.
- Keep database migrations under version control.
- Do not commit db.sqlite3, credentials or virtual environments.
- Keep personal assignment evidence outside the repository.

## Pull Requests

1. Open one PR per task or closely related set of tasks. Include the task and requirement IDs, what changed and how you verified it.

2. Update [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) in the same PR. Record the changes a teammate needs for the next task, any migration or setup steps, actual verification results and remaining blockers. For a small change, add a short entry in the merge log.

3. Have a teammate review the PR. Ask Gagan to review shared model and migration changes when available. Resolve review comments before merging into main.

4. After merging, pull main before starting the next branch. Keep assignment evidence and personal data in the team's private coursework space.
