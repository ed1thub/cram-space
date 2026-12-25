# Contributing to Cram Space

## Start a task

1. Read [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) for the current implementation, verified results and open gaps.
2. Identify the task ID, owner, requirement and prerequisites in [docs/TASK_MAP.md](docs/TASK_MAP.md). Check the current team backlog or open pull requests when task status is relevant.
3. Open the relevant module, its tests and the applicable booking rules. The [history](docs/PROJECT_HISTORY.md) records why earlier decisions were made and which revisions were verified.
4. Start work from the current `main` on a branch named for the task. Continue on the existing branch if the work already has an open pull request.

## Where to work

| Path | Responsibility |
| --- | --- |
| `accounts/` | Member sign-up, login by member number or email, sign-out, roles, account page and dashboards. |
| `rooms/` | Room and slot models, availability and staff room/slot management. |
| `bookings/` | Reservations, ownership, cancellation, check-in, staff release, claims and audit history. |
| `circulation/` | Catalogue, copy inventory, hold and loan policy, physical custody, session linkage and operational audit. |
| `shop/` | Sale stock, mock checkout, orders, refunds and staff collection. Sale stock is separate from lending copies. |
| `templates/` and `static/` | Browser views and assets. |
| `config/` | Django application settings, root URL routing and error pages. Name every new app in `.dockerignore`, or Docker leaves it out. |

[Booking rules](docs/BOOKING_RULES.md) define timing, eligibility and privacy. The [ERD](docs/ERD.md) identifies shared models and constraints. Preserve the original slot and audit history across release and claim, use aware campus-local timestamps, and keep role and ownership enforcement on the server. Treat planned features and worked examples as such. Follow the unit’s rules for assisted coursework.

## Verify and hand off

Use the [README](README.md) for local Python, SQLite and fictional demo setup. From an active project environment:

```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test -v 2
```

The mock checkout takes no payment. Never store or log a card number, name, expiry or CVC; only the last 4 digits are kept.

When changing models, include and verify the related migrations against a local SQLite database. For workflow changes, run the applicable acceptance checks with the relevant roles and record actual results.

Open one pull request per task or closely related set of tasks. Have a teammate review the change and ask Gagan to review shared model and migration changes.

Every pull request targeting `main` updates [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) with the task or requirement, implementation or decision, checks actually run and remaining gaps. Keep earlier results in [project history](docs/PROJECT_HISTORY.md). Keep credentials, local SQLite databases, virtual environments and personal coursework evidence outside Git.
