# Task map

This maps the BN332 backlog task IDs to planned owners, requirements and dependencies. A planned owner is who was meant to lead a task, not proof of who did it. On GitHub, Gagan submitted PRs #2 and #29 and Nur submitted the others, including those for tasks planned for Daksh and Gagan. A pull request shows who submitted the work, not everyone who contributed. The proposal defines scope. The sprint roadmap and backlog supply planned owners, timing and acceptance checks. The sprint-plans review lists Daksh in the original T-10 allocation, and [PR #7](https://github.com/ed1thub/cram-space/pull/7) records the browser-search handoff to Nur. The table uses the task backlog’s T-17 dependencies, T-12 and T-15. The roadmap listed T-15 alone. Use [Project context](../PROJECT_CONTEXT.md) and actual contribution evidence when preparing the report.

## Public membership and book shop

A later extension opens the library to the public: free membership, login by member number or email, booking limits, an overdue block and a book shop with mock payment and library pickup (FR-12–13 in the [SRS](SRS.md), with changes to FR-02 and FR-09). FR-01 to FR-13 are the final scope.

- **Source:** the team lead reports that the supervisor suggested both parts at the demonstration on Monday 21 December 2026. No written approval is held.
- **Planned owner, estimate and dates:** none. The work was added after the backlog below was agreed, so it has no task IDs, and none have been made up for it.
- **Actual work:** led by Nur, with assistant-executed technical verification, on `feature/public-membership` from 24 December 2026 ([PR #45](https://github.com/ed1thub/cram-space/pull/45)). No teammate review or test run is recorded.
- **Status:** implemented, tested and merged into `main` as `c10b9c3` on 25 December 2026, with no review recorded on GitHub. See the [traceability index](TRACEABILITY.md).

The tables below record the earlier plan and keep its wording; the Student role is now named Member.

## Sprint 1 · Local baseline and core workflows

T-07 through T-12, T-14, T-15 and T-17 have merged implementation. T-13's browser, JSON and contention verification merged in PR #17. PR #18 records the T-19 Windows and Linux results and the Sprint 1 audit fixes. PR #19 merged the T-16 local Docker setup. The T-03 and T-05 reviews and the T-18 Week 6 evidence were recorded on 12 December. Gagan's independent T-19 Windows walkthrough on `ad8d804` was reviewed and accepted with documented limitations. Nur approved the [historical freeze](PROJECT_HISTORY.md#decisions) as team lead on 21 December 2026.

| Task | Week | Planned owner | Requirements | Work | Depends on |
| --- | --- | --- | --- | --- | --- |
| T-01 | 4 | All | FR-01 to FR-06 | Confirm owners, booking rules and acceptance checks | None |
| T-02 | 4 | Nur | FR-01 to FR-06 | Review comparative research and shared context | T-01 |
| T-03 | 4 | Daksh | FR-01, FR-02 | Review student booking use cases | T-01 |
| T-04 | 4 | Nur | FR-03, FR-04 | Review check-in and release use cases | T-01 |
| T-05 | 4 | Gagan | FR-05, FR-06 | Review staff and access use cases | T-01 |
| T-06 | 4 | All | FR-01 to FR-06 | Agree on ERD, module responsibilities and navigation | T-02, T-03, T-04, T-05 |
| T-07 | 4 | Gagan | FR-01 to FR-06 | Set up shared Django project and sample data | T-06 |
| T-08 | 4–5 | Gagan | FR-06 | Implement roles, sign-in and ownership checks | T-07 |
| T-09 | 5 | Gagan | FR-05 | Implement rooms and fixed slots | T-07, T-08 |
| T-10 | 4 | Nur | FR-01 | Show room search and availability | T-07, T-08 baseline sign-in |
| T-11 | 5 | Daksh | FR-02 | Implement reserve, view and cancel | T-08, T-09, T-10 |
| T-12 | 5–7 | Daksh | FR-01 | Add DRF availability response | T-08, T-10 |
| T-13 | 5–6 | All | FR-01, FR-02, FR-05, FR-06 | Review first integrated workflow | T-08, T-09, T-11, T-12 |
| T-14 | 5 | Nur | FR-03 | Implement standard check-in | T-08, T-11 |
| T-15 | 5 | Nur | FR-04 | Implement staff no-show release and release record | T-08, T-11, T-14 |
| T-16 | 5 | Gagan | FR-01 to FR-06 | Provide local Docker Compose with persistent SQLite for testing and demonstration | T-07 |
| T-17 | 6 | Nur | FR-04 | Implement booking and check-in for the remainder | T-12, T-15 |
| T-18 | 6–8 | All | FR-01 to FR-06 | Capture implementation evidence and verify the proposal’s Student availability API. Collect Weeks 7–8 JSON lab evidence individually | T-12 starter, T-14, T-15, T-17 |
| T-19 | 6 | All | FR-01 to FR-06 | Integrate and freeze core workflows | T-13, T-14, T-15, T-17 |

## Sprint 2 and beyond · Verification and delivery

PR #35 merged the completed UI and production settings into `d710131`. The [21 December integrated regression](VERIFICATION_STATUS.md#earlier-results) passed the six requirements and 143 tests. The T-19 historical freeze and T-21 technical regression are recorded. Nur reported team acknowledgement of the freeze on 22 December; individual evidence and the scheduled 4 January team review remain coordination tasks. The team lead clarified that sprint work covers development, technical documentation and evidence collection. The group composes the assessed report and presentation after the sprint work closes.

The [two-library scenario](BOOKING_RULES.md#library-study-rooms), chosen by Nur as team lead in December 2026, extends FR-01, FR-02 and FR-05 with campus and party-size rules, and applies the same rules to FR-04 claims. FR-03 displays the original end and remaining time. FR-06 retains the established role checks. Use the library catalogue for new verification. The T-19 baseline remains a separate historical handoff.

| Task | Week | Planned owner | Requirements | Work | Depends on |
| --- | --- | --- | --- | --- | --- |
| T-20 | 8–9 | Gagan | FR-01 to FR-06 | Historical hosting option. The major assignment uses local Docker | Host and persistent storage if the team adds hosting to its backlog |
| T-21 | 9–10 | All | FR-01 to FR-06 | Polish existing pages and run local regression checks | Existing pages and requirement checks for polish. Sprint 1 handoff and T-17 for integrated regression |
| T-22 | 10 | All | FR-01 to FR-11 | Link screenshots to test results and requirements; close after integrated verification | T-19, T-21, T-32 |
| T-23 | 11 | Nur | FR-01 to FR-11 | Consolidate technical requirements, design, implementation and reference evidence; compose assessed report after sprint closeout | T-21, T-22 |
| T-24 | 11 | All | FR-01 to FR-11 | Prepare technical workflow checklist and rehearse verified ZIP; compose assessed slides after sprint closeout | T-21, T-22, T-25 |
| T-25 | 11 | Daksh (archive), Gagan (independent review) | FR-01 to FR-11 | Extract and smoke-test the final ZIP (QR-04); record source revision and archive hash | T-21, T-22, T-32 |
| T-26 | 4–12 | All | FR-01 to FR-06 | Maintain individual lab and forum evidence | None |
| T-27 | 12 | All; group upload by confirmed leader | FR-01 to FR-11 | Record sprint readiness, then present and submit major assignment after final assessment preparation | T-23, T-24, T-25 |

## Sprint 3 · Library circulation extension

The revised backlog adds 56 estimated development hours. It was planned for 4 to 24 January 2027; the development was finished early and merged on 22 and 23 December 2026. The planned review dates have not passed yet. Original room requirements remain in scope. See [circulation requirements](LIBRARY_CIRCULATION.md).

| Task | Owner (planned) | Requirements | Work | Depends on |
| --- | --- | --- | --- | --- |
| T-28 | Gagan, Nur | FR-07–11 | Scope, models, migration, clock and seed (10 h) | Design, verified baseline |
| T-29 | Daksh, Gagan | FR-07, FR-11 | Catalogue, staff inventory and navigation (9 h) | T-28 |
| T-30 | Gagan, Daksh | FR-08–09, FR-11 | Holds, checkout, returns, renewal, role/privacy (17 h) | T-28, T-29 |
| T-31 | Nur, Daksh | FR-10, FR-11 | Linked pickup and transactional room recovery (13 h) | T-30, T-17 |
| T-32 | All | FR-01–11 | Integrated verification and comparative innovation evidence (7 h) | T-29–31 |

The five development slices are implemented, locally verified and merged. See the [Sprint 3 verification record](VERIFICATION_STATUS.md#earlier-results). Planned owners and estimates above record the original allocation; actual contributions and team acceptance are established at handoff.

### Current closure status

This section describes FR-01 to FR-11 at `d9193de`. FR-12 and FR-13 are covered [above](#public-membership-and-book-shop). The planned allocations above are preserved. PRs #37–40 have merged, with final source `d9193de`. [Final verification](VERIFICATION_STATUS.md#earlier-results) records T-21/T-22, technical T-23/T-24, T-25 under the lead-approved single-member verification approach, T-27 technical readiness, and T-28–32 as technically complete. Independent QR-04 teammate reproduction, individual T-26 confirmations, actual review attendance, and later assessed-report, slides, class demonstration and submission evidence are separate. The historical task dependencies remain the intended sequence.
