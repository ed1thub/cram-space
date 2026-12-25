# Cram Space

Cram Space is a web application for a not-for-profit library in Melbourne and Sydney with free public membership and a member book shop. Members find and reserve hourly study rooms, check in and see their remaining booking time. Staff manage schedules and release vacant rooms after the check-in window closes. Members also search a fictional book catalogue, request pickups, manage their loans and buy books, and Staff confirm physical checkout, return and order collection. Optional session-linked pickups coordinate uncollected books with room cancellation or no-show recovery. Developed for BN332 by G1_Mel.

The supplied room and book catalogues, inventory and demo accounts are fictional and support local demonstration and verification. A live deployment requires operator-verified room and book records, real user provisioning and deployment configuration.

[Project status](PROJECT_CONTEXT.md) · [Contributing](CONTRIBUTING.md) · [SRS](docs/SRS.md) · [Booking rules](docs/BOOKING_RULES.md) · [System design](docs/SYSTEM_DESIGN.md) · [Database design](docs/ERD.md)

## Who can do what

| Who | What they can do |
| --- | --- |
| Visitor, no account | Walk in, read and study. Online: see the home page, the lending catalogue and shop prices. |
| Member (free) | Everything above, plus book rooms, borrow books and buy books. |
| Staff | Run rooms, lending, shop stock and order collection. |

**Join** on the site creates a Member account. It asks for first name, last name, email, address, an optional phone number and a password. Each account gets an 8-digit member number and logs in with that number or its email. **My account** shows the number and edits the email, address and phone. Changing the email needs the current password. Staff accounts come only from `seed_accounts`. There is no email verification, forgotten-password email or login rate limit.

## Fair-use limits

- A standard reservation is refused when the member already has three active bookings that have not ended. A remaining-time claim is allowed at that limit and counts towards it afterwards. No two of a member's active bookings may start at the same time, including a claim.
- A member with an overdue loan cannot request or borrow another book until it is returned. Requests already waiting keep their place but are skipped until then.
- A member with five active loans can still request a book. The request keeps its place but is skipped until one loan is returned.
- A member can have at most five active loans.

## Book shop

- **Payment is a mock. Nothing is charged. Do not enter a real card.** Checkout accepts any 16 digits, a name, an expiry date in `MM/YY` that is not past and any 3-digit CVC.
- Only the last 4 card digits are stored. The full number, name, expiry and CVC are never saved.
- One order is one title, 1 to 5 copies, from one library. Prices are in AUD and include GST.
- Pickup only, from the Melbourne or Sydney library that holds the stock. There is no delivery. Staff check photo ID before handing over a book.
- Stock for sale is separate from the lending copies. Selling a book never reduces what can be borrowed.
- An order is **Paid**, then **Collected** or **Refunded**. A member can refund their own order before collecting it. Staff can refund any order and must give a reason. The Staff list shows who collected and who refunded. Refunding an uncollected order returns its copies to stock; refunding a collected order does not.
- A paid order older than 14 days is labelled **Not collected** in the Staff list. It is not refunded automatically.

Staff use **Book shop** to work through **Orders to collect** and to add titles, prices and copies under **Stock**. Adding copies from a page opened before a price change keeps the newer price.

## Upgrading an existing database

Back up the database, then run `python manage.py migrate` (Compose does this on startup).

- Existing accounts, except superusers, get an 8-digit member number. Passwords, bookings, loans and history stay. Old usernames no longer work.
- Members and Staff log in with their email and old password. An account that had no email is given one made from the old username at `@cramspace.example`, with `student` changed to `member`: `student_demo` becomes `member_demo@cramspace.example`. An account whose username was already an 8-digit number keeps it. If it had no email, it still has none: the person logs in with the number and can add an email in **My account**.
- The Student role is renamed Member.
- Everyone is signed out once, because the login method changed.
- Emails are saved in one form: lower case, with an international domain in Unicode. `Ana@xn--mnich-kva.example` becomes `ana@münich.example`. Either spelling still logs in.
- Orders record who collected them. For an order refunded after collection by an earlier version, that name was not kept and is shown as not recorded.
- Migration `accounts/0003` or `accounts/0004` stops with an `IntegrityError` if two accounts share an email once written in that form. The message gives the accounts' primary keys. Nothing in that step is saved. Fix the duplicate as shown below.

If two accounts share an email, list the accounts:

```sh
python manage.py shell -c "from django.contrib.auth.models import User; print(*User.objects.exclude(email='').values_list('pk', 'username', 'email'), sep='\n')"
```

Give one of them its own address, using its primary key from the first column in place of `2`, then run `python manage.py migrate` again:

```sh
python manage.py shell -c "from django.contrib.auth.models import User; User.objects.filter(pk=2).update(email='new@example.com')"
```

Under Compose the `web` container stops when the migration fails. Put `docker compose run --rm web` before each `python manage.py shell` command, then start it again with `docker compose up -d`.

## Quick start

### Docker Compose

Start Docker Desktop or another Docker engine with Compose. From the source folder or an extracted source ZIP, run:

```sh
docker compose up --build -d
```

The service applies migrations on startup. Once [http://127.0.0.1:8000/](http://127.0.0.1:8000/) shows the home page, load demo data:

```sh
docker compose exec web python manage.py seed_rooms
docker compose exec web python manage.py seed_books
docker compose exec web python manage.py seed_shop
docker compose exec web python manage.py seed_accounts
```

`seed_accounts` prompts for passwords for the local test accounts listed under [Local Test Accounts](#local-test-accounts).

```sh
docker compose exec web python manage.py test -v 2
docker compose down
```

The `sqlite_data` volume keeps bookings and demo accounts across container recreation and `docker compose down`. Use `CRAM_SPACE_PORT` to choose a different localhost port if 8000 is in use. For example, run `$env:CRAM_SPACE_PORT = '8001'` in PowerShell before starting Compose. Compose turns Django's debug pages off, so errors show the application's own pages. To see diagnostics while developing, set `CRAM_SPACE_DEBUG` to `1` before starting Compose. This setup is for local testing and demonstrations.

To rehearse the current library workflow with staged Melbourne time, start a fresh isolated project with `docker compose -p cram-library-demo -f compose.t19.yaml up --build -d`. Use the same project and Compose file for `exec web python manage.py seed_accounts`, `exec web python manage.py seed_books` and `exec web python -m config.t19_demo status`. Use the printed date on localhost port 8001. Confirm two Pod reservations at 10:00 am with parties of one, note their assigned room numbers, then advance through `check-in`, `release` and `claim` with the same clock command.

## Library circulation

Visitors and members use **Find books** to filter the fictional catalogue by title, author, subject and library, and members use **My library** to view current requests, active loans and their own request and return history. In Staff **Circulation**, choose **Books** to find and manage a book's information, physical copies, or activity history. Add a book with its initial copies or add more copies later. Automatically assigned book references are stable across repeated submissions; a repeated new-title submission is rejected, while repeat submissions of additional copy batches return the original registration. ISBN format and checksum are validated when entered. Use the hold queue and active loans tabs to confirm pickups, checkout, return and eligible renewals; each can filter by library. Overdue loans also show the member's email, phone and address so staff can contact them.

A loan lasts 14 calendar days in the lending campus timezone, with at most five active loans across both campuses and one 14-day renewal when no other eligible member is waiting. A member with an overdue loan cannot request or borrow another book. Ordinary ready pickups expire after 48 elapsed hours. From a confirmed eligible study booking, a Member may opt in to a same-campus pickup within 24 hours of the start. Uncollected linked pickups end by the original slot end or when the room reservation is cancelled or released after a confirmed no-show. Physical loans remain outstanding until staff record their return.

The fictional bibliography and 16 copies are loaded with `seed_books`; repeat runs preserve existing metadata and status. Expiry is reconciled during circulation writes or through the Staff workspace. For explicit processing in Docker, run:

```sh
docker compose exec web python manage.py expire_book_holds
```

For the staged walkthrough, use the dedicated T-19 Compose project and clock commands above. Link one Member's pickup before the room starts, confirm it ready, and release the unchecked room at 10:15. The ready copy becomes eligible for the normal queue. See [the circulation acceptance checks](docs/LIBRARY_CIRCULATION.md).

## Production settings

Local Compose uses the development settings for HTTP on localhost. A public deployment must use `config.settings_production` with a production WSGI/ASGI server, HTTPS and an operator-verified room catalogue.

Provide the following values through your deployment environment or secret manager:

| Environment variable | Configuration |
| --- | --- |
| `DJANGO_SETTINGS_MODULE` | `config.settings_production` |
| `CRAM_SPACE_SECRET_KEY` | A unique randomly generated secret of at least 50 characters; keep outside source control. |
| `CRAM_SPACE_ALLOWED_HOSTS` | Comma-separated exact deployment hostnames, without schemes, paths or wildcards. |
| `CRAM_SPACE_HSTS_SECONDS` | Positive duration in seconds; begins at 3600 for HTTPS verification. |
| `CRAM_SPACE_HSTS_INCLUDE_SUBDOMAINS` | Set to `1` after verifying HTTPS for all subdomains. |
| `CRAM_SPACE_HSTS_PRELOAD` | Set to `1` only if the domain meets preload requirements and the operator intends to enable preload. Requires at least 31536000 seconds and subdomain HTTPS. |
| `CRAM_SPACE_TRUST_PROXY_SSL_HEADER` | Set to `1` only behind a controlled reverse proxy that strips incoming and sets its own `X-Forwarded-Proto` header. |

With the intended production values loaded, run:

```sh
python manage.py check --deploy --settings=config.settings_production
python manage.py collectstatic --settings=config.settings_production --noinput
```

This profile disables debug, requires an explicitly configured host and secret, redirects HTTP to HTTPS, sets secure session and CSRF cookies, and enables HSTS. Django reports the optional subdomain and preload checks until those policies are enabled for a verified HTTPS domain. Serve the collected static files through the deployment web server and configure backups, logging and user provisioning before launch.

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

### Rebuild the frontend components

The interface uses shadcn/ui base-nova Card, Button and Sidebar menu source, rendered into Django partials at build time. ReUI Badge and Alert components provide semantic workflow states. Native links and forms carry the application interactions; My workspace groups booking, library and order records with three linked tabs. The committed Django partials and CSS are ready to serve in Docker or native Python. To regenerate them when modifying the UI package, use Node 24.15.0 (npm) and run:

```sh
npm ci --prefix frontend
npm run typecheck --prefix frontend
npm run build:reui --prefix frontend
```

Commit regenerated `templates/components/reui/`, `templates/components/shadcn/` and `static/timefinder/reui.css` alongside the build source. CI verifies that regeneration produces identical assets. The [shadcn/ui](https://github.com/shadcn-ui/ui) component source and MIT license, and ReUI source and license, are included in `frontend/`. The room pictures, which are generated illustrations of fictional rooms, and the Figtree font with its licence are served locally from `static/timefinder/`.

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
python manage.py showmigrations accounts rooms bookings circulation shop
```

All listed migrations should be marked as applied, including the rooms migration for hourly slot constraints.

Do not generate new migrations unless you have changed the database models as part of an assigned task.

## Local Test Accounts

Create three local Member test accounts and one local Staff test account:

```sh
python manage.py seed_accounts
```

The command prompts for passwords when creating new accounts.

Local test accounts:

| Email | Application Role |
|---|---|
| member_demo@cramspace.example | Member |
| member_demo_2@cramspace.example | Member |
| member_demo_3@cramspace.example | Member |
| staff_demo@cramspace.example | Staff |

The command prints each account's member number. Log in with the number or the email.

Choose strong local passwords. Do not commit or share real credentials.

The **Sign up** tab on the login page also creates accounts. These are always Member accounts; Staff accounts come only from `seed_accounts`.

The command is safe to rerun sequentially. Existing compatible accounts are skipped without modifying their passwords or roles. Unexpected email collisions are reported, and existing accounts are left unchanged.

## Sample Rooms, Slots, Books and Shop Stock

Populate the local database:

```sh
python manage.py seed_rooms
python manage.py seed_books
python manage.py seed_shop
```

`seed_shop` puts the four demonstration titles on sale at both libraries. Run it after `seed_books`; reruns leave existing prices and stock unchanged.

`seed_rooms` provisions the configured development catalogue of 20 rooms per library, using `ML-01`–`ML-20` in Melbourne and `SL-01`–`SL-20` in Sydney.

| Room type | Numbers in each library | Party size |
| --- | --- | --- |
| Pod | 01–07 | 1–2 |
| Squad | 08–15 | 3–4. Parties of 1–2 may book when all seven Pods are booked at that campus and hour. |
| Max | 16–20 | 3–6. Squad results appear first for parties of 3–4. |

On an empty database the seed command creates 2,520 development slots across seven days starting tomorrow at each campus. Slots run hourly from 9:00 am to 6:00 pm local time, with 5:00 pm as the final start. Same-day reruns match by room code and preserve existing names, locations and blocked slots. Use this schedule for local verification.

## Run the Development Server

```sh
python manage.py runserver
```

Open:

http://127.0.0.1:8000/

Log in using one of the local test accounts, or select **Join** to create a member account.

Members and Staff are redirected to their respective dashboards. Server-side role checks prevent unauthorised dashboard access.

From the member home page, select **Find a study room**. Choose a campus, date, party size and an optional hourly start time. Time Finder shows available times and counts by room type. Select **Book** for an eligible type and confirm the selection. The server assigns an available room and displays its room number in your **Reserved** booking. Repeating the same confirmation opens the original booking. You can also open it from **My bookings**. Select **Cancel booking** before the slot starts to free it. The cancelled booking stays in your history.

For check-in, open your Reserved booking from **My bookings**. Select **Check in** from the slot start until 15 minutes after it starts, exclusive. The booking detail shows the recorded campus-local time and a countdown to the original end. Booking details and history display **Checked In** during the slot, **Completed** at the end, and **Overdue** or **Missed check-in** if the reservation's check-in deadline passes.

Open the Staff Dashboard and choose a library and date. The dashboard shows daily slot counts and no-shows awaiting review. Select a category and room number to open its booking log. **Add room** registers a missing library code and derives its capacity; **Edit** updates the selected room's display details. In **Add slot**, enter a future campus-local start on the hour. The system sets the end 60 minutes later. For seeded slots, use tomorrow's date. Eligible slots show **Block slot** or **Reopen slot**. Member search and JSON show the updated availability.

From minute 15 until the slot ends, **Review overdue reservation** opens the release form for a Reserved booking. Staff Schedule identifies each slot by room name, location and start time. Confirm the room is vacant, enter the no-show reason and select **Release reservation**. **View release record** shows who released it, when and why. The original booking appears as **Released** in the member's history.

After release, sign in as a different Member and search for the same campus and date with the claimant's party size. If a slot still has time remaining and no active booking, select **Claim** for the eligible room type and confirm. The server assigns an eligible released room and the new **Checked In** booking ends at the original slot end time.

## Availability JSON

While signed in with a Member account, open `/api/availability/?date=YYYY-MM-DD&campus=M&party_size=4` using a date with seeded slots. The endpoint uses the same Django session and campus, date and party-size filters as **Find a study room**. Campus defaults to `M`. The previous `min_capacity` parameter is accepted as an alias for exact party size. Optional `start_hour` accepts integer hours from 9 through 17 in the selected campus's local time.

The response is a JSON object with a `slots` list. Each row groups eligible rooms by exact start time and `room_type` (`pod`, `squad` or `max`) and includes `capacity`, `starts_at`, `ends_at`, `counts` by availability status, `reserve_count`, `claim_count` and `eligible_actions`. Timestamps include offsets for the selected campus. A positive reserve or claim count permits the corresponding action. Submit the category and time through Member room search and confirm to obtain the assigned room number.

Time Finder changes the previous per-room JSON contract to aggregate rows. Member JSON and the search page intentionally omit individual room and slot IDs, names, codes and locations until a booking is assigned.

A valid search without matches returns an empty list. Missing or invalid filters return HTTP 400 with field errors. Signed-out requests and accounts without exclusive Member access receive HTTP 403. Responses omit booking and member identifiers and the party size of any current booking.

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
python manage.py test circulation -v 2
python manage.py test shop -v 2
python manage.py test config -v 2
```

The suite covers authentication, role and ownership checks, room and slot validation, reservation and cancellation, timed check-in, staff release, remaining-time claims, browser/JSON availability parity, the book catalogue, holds, loans and linked pickups, membership and fair-use limits, the book shop and mock checkout, and the production and demonstration settings. See the [verification record](docs/VERIFICATION_STATUS.md) for results tied to specific revisions.

## Project structure

| Path | Responsibility |
| --- | --- |
| `accounts/` | Sign-up, login by member number or email, roles, dashboards and test-account provisioning |
| `rooms/` | Rooms, slots, availability search, JSON and staff controls |
| `bookings/` | Reservations, check-in, release, claims and audit history |
| `circulation/` | Book catalogue, inventory, holds, loans, linked pickups and circulation history |
| `shop/` | Sale stock, mock checkout, orders, refunds and staff collection |
| `config/` | Django settings, URL routing, error pages and the staged demonstration clock |
| `templates/` and `static/` | Browser templates and styles |
| `frontend/` | Build-time source for the generated interface components |
| `docs/` | Design, booking rules, task dependencies and verification evidence |
| `compose.yaml` and `Dockerfile` | Local Docker setup with persistent SQLite |

## Shared Database Design

The shared database foundation contains:

- Django User and Group models
- Room
- Slot
- Booking
- ReleaseEvent
- BookTitle, BookCopy and CopyRegistration
- BookHold and BookLoan
- CirculationEvent
- MemberProfile
- SaleItem, StockSubmission and Order

Refer to [docs/ERD.md](docs/ERD.md) for database relationships, attributes, constraints, booking status transitions and shared business rules.
