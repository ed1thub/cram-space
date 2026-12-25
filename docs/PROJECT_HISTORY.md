# Project history

A short timeline of decisions and merges. [Project context](../PROJECT_CONTEXT.md) has the current state. Full early records are in the Git history of this repository up to `790189b`.

## Decisions

| Date (2026) | Decision |
| --- | --- |
| 5 December | The team agreed on requirement owners, [booking rules](BOOKING_RULES.md) and acceptance checks (T-01), as recorded by Nur. |
| 5 December | The team confirmed the comparison with RMIT and UNSW room booking policies and the context and use-case diagrams (T-02). It supports the 15-minute no-show rule. |
| 5 December | The team agreed on the [database design](ERD.md#t-06--erd-review-and-sign-off), module responsibilities and navigation (T-06). |
| 12 December | The use cases for members and staff were reviewed against the code (T-03, T-05). |
| 17 December | Two fictional libraries with 20 rooms each, exact party size and room types, chosen by Nur. This changes the proposal's one campus and minimum capacity. |
| 21 December | Nur accepted Gagan's independent T-19 walkthrough of `ad8d804`, with documented limits, and approved that freeze. Nur reported the team's acknowledgement on 22 December. |
| 21 December | Book lending with an optional pickup linked to a room booking (FR-07 to FR-11), chosen by Nur, who reports that the lecturer suggested book borrowing. No written approval is held. |
| 23 December | Nur accepted technical checks led by one member for the sprint closure. An independent teammate check of the source ZIP (QR-04) has not been done. |
| 24 December | Public membership and the book shop (FR-12, FR-13), which the team lead reports the supervisor suggested on 21 December. No written approval is held. |

## Merges

| Date (2026) | Pull requests | Result |
| --- | --- | --- |
| 2–7 December | #1 to #8 | Repository, team agreement, Django baseline by Gagan, room search |
| 10–12 December | #9 to #21 | JSON availability, ownership, staff room controls, reservations, check-in, release, claims, Docker, Sprint 1 checks |
| 14–17 December | #22 to #32 | Interface work, staff pages by Gagan (#29), T-19 preparation, two libraries |
| 19–21 December | #33 to #36 | Room search by type and hour, audit fixes, production settings, Sprint 2 record |
| 22–23 December | #37 to #41 | Book lending and linked pickup, technical documents, own error pages |
| 24 December | #42 to #44 | Quality audit corrections, new interface |
| 25 December | [#45](https://github.com/ed1thub/cram-space/pull/45) | Public membership, book shop, review corrections, tidied documents. No review is recorded on GitHub. |

Gagan submitted #2 and #29; Nur submitted the others. The planned task owners are in the [task map](TASK_MAP.md). A pull request shows who submitted the work, not everyone who contributed.
