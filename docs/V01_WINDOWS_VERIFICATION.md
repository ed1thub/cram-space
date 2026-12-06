# BN332 Sprint 1 · V-01 Windows verification

**Project** Cram Space · Campus Study Room Booking System · G1_Mel  
**V-01 owner** Nur Siamul Hasan  
**Run date** 6 December 2026 (Melbourne time)  
**Pull request** [PR #2](https://github.com/ed1thub/cram-space/pull/2)  
**Verified revision** `59964191f288f8ca2ebae2a4eeb44da4529581e7` on `sprint1/t07-django-baseline`  

The verification was run on Nur’s Windows workstation at his request using a fresh copy of the PR source, a new virtual environment, and a new SQLite database. The 52 tracked files were read from the Git tree for the exact PR revision. Each copied file matched its published Git blob hash. The run used a byte-verified source copy because the session could not create Git metadata for a fresh clone.

| Check | Observed result |
| --- | --- |
| Runtime and installation | Python 3.14.3, Django 5.2.20, Django REST Framework 3.18.3 and SQLite 3.50.4. All five pinned dependencies installed. `pip check` found no broken requirements. |
| Django checks | `manage.py check` reported zero issues. `makemigrations --check --dry-run` reported no changes. |
| Fresh SQLite migrations | All migrations applied, including the rooms and bookings initial migrations. `PRAGMA integrity_check` returned `ok`. |
| First seed | Three Student accounts, one Staff account, five rooms and 280 slots. |
| Same-day seed reruns | Four eligible accounts and five rooms retained. No duplicate accounts, rooms or slots. All 280 existing slots skipped. |
| Authentication and roles | Each of the four seeded accounts signed in and reached its own dashboard. The other role’s dashboard returned HTTP 403. Logout cleared the session and protected routes returned the user to login. |
| Automated tests | `manage.py test -v 2` completed successfully. All 33 tests passed in 18.869 seconds. |

The authentication checks used Django’s request client with CSRF checks enabled against the fresh seeded database. This session could not connect to its local development server over HTTP loopback. This record documents the delegated Windows run. Each student’s separately captured evidence and final peer approval are tracked independently.
