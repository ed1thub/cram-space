# Cram Space

Cram Space is the BN332 G1_Mel campus study room booking project. Students will search, reserve and check in to fixed study-room slots. Staff will manage slots and release vacant rooms after the check-in window closes.

[Sprint 1 project context](PROJECT_CONTEXT.md)

## Start here

```sh
git clone https://github.com/ed1thub/cram-space.git
cd cram-space
git switch -c sprint1/t07-django-baseline
```

Use the example branch for T-07. For other tasks, use `sprint1/t<task-number>-<short-name>` and branch from the latest `main`.

The first Django PR (T-07/T-08) will add the runnable project, local setup commands, migrations, fictional sample data and initial student/staff sign-in. Start with the agreed `accounts`, `rooms` and `bookings` apps, Django templates and local SQLite. Keep the database, credentials and virtual environment out of Git.

## Pull requests

1. Open one PR per task or closely related set of tasks. Include the task and requirement IDs, what changed and how you verified it.
2. Update [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) in the same PR. Record the changes a teammate needs for the next task, any migration or setup steps, actual verification results and remaining blockers. For a small change, add a short entry in the merge log.
3. Have a teammate review the PR. Ask Gagan to review shared model and migration changes when available. Resolve review comments before merging into `main`.
4. After merging, pull `main` before starting the next branch. Keep assignment evidence and personal data in the team's private coursework space.
