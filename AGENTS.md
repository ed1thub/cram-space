# Repository instructions

## Start a task

1. Read [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) for the current implementation, verified results and open gaps.
2. Identify the task ID, owner, requirement and prerequisites in [docs/TASK_MAP.md](docs/TASK_MAP.md). Check the current team backlog or open pull requests when task status is relevant.
3. Open the relevant module, its tests and the applicable booking rules. The [history](docs/PROJECT_HISTORY.md) records why earlier decisions were made and which revisions were verified.
4. Start feature work from the current `main` on a task branch. If the work already has an open PR, continue on that branch. Keep unrelated local changes intact.

## Where to work

| Path | Responsibility |
| --- | --- |
| `accounts/` | Student and Staff sign-in, sign-out, roles and dashboards. |
| `rooms/` | Room and slot models, availability and staff room/slot management. |
| `bookings/` | Reservations, ownership, cancellation, check-in, staff release, claims and audit history. |
| `templates/` and `static/` | Browser views and assets. |
| `config/` | Django application settings and root URL routing. |

[Booking rules](docs/BOOKING_RULES.md) define timing, eligibility and privacy. The [ERD](docs/ERD.md) identifies shared models and constraints. Preserve the original slot and audit history across release and claim, use aware Melbourne timestamps, and keep role and ownership enforcement on the server. Treat planned features and worked examples as such. Follow the unit’s rules for assisted coursework.

## Verify and hand off

Use the [README](README.md) for local Python, SQLite and fictional demo setup. From an active project environment:

```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test -v 2
```

When changing models, include and verify the related migrations against a local SQLite database. For workflow changes, run the applicable acceptance checks with the relevant roles and record actual results.

Every PR targeting `main` updates [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) with the task or requirement, implementation or decision, tests actually run, and remaining gaps. Update the current state when a dependency or workflow changes. Keep historical evidence in [docs/PROJECT_HISTORY.md](docs/PROJECT_HISTORY.md). Keep personal coursework evidence and credentials outside Git.
