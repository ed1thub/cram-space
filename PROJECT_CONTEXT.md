# Project context

The current state of the project. Start with [Contributing](CONTRIBUTING.md) for the working instructions.

| To find | Open |
| --- | --- |
| Requirements | [SRS](docs/SRS.md), [booking rules](docs/BOOKING_RULES.md), [circulation rules](docs/LIBRARY_CIRCULATION.md) |
| Design | [System design](docs/SYSTEM_DESIGN.md), [database design](docs/ERD.md) |
| Code, tests and evidence for each requirement | [Traceability index](docs/TRACEABILITY.md) |
| Test results | [Verification status](docs/VERIFICATION_STATUS.md) |
| Tasks, owners and dependencies | [Task map](docs/TASK_MAP.md) |
| Earlier decisions and merges | [Project history](docs/PROJECT_HISTORY.md) |

## Queue limit and error page corrections (25 December 2026)

FR-04, FR-06, FR-08 and FR-09. A waiting member with five active loans is now skipped and keeps their place, as an overdue member already was. The selection card shows the remaining time for a claim. A form sent from an out-of-date page gets the project's own error page. No model or migration changed. All 386 tests, the staged replay and a Chrome walk passed; see the [verification status](docs/VERIFICATION_STATUS.md#25-december-2026-queue-limit-and-error-page-corrections). Follow-up: export the source ZIP again after merging. Search does not ignore the case of accented letters; this is a [known limit](docs/LIBRARY_CIRCULATION.md#selected-policy).

## Document audit (25 December 2026)

T-23: every document was checked against the code, Git, GitHub and the original proposal. No code, requirement or test changed. Corrected: PR #45 was still described as not merged, planned owners read as if they were the people who did the work, scope choices did not say who made them, and generated room pictures were called photos. The SRS now has a [comparison with the proposal](docs/SRS.md#changes-from-the-proposal). Follow-up: export the source ZIP again after these changes are merged.

## Documents tidied (25 December 2026)

T-23: finished plans, early sprint records and repeated test logs are removed, so each topic has one current document. No code, requirement or test changed. The removed text is in Git history up to `790189b`. All links between documents were checked.

## Public membership and book shop (24 December 2026)

FR-01 to FR-13 are the final scope. The team lead reports that the supervisor suggested public membership and the book shop at the demonstration on 21 December 2026; no written approval is held. FR-12 and FR-13, with changes to FR-02, FR-08 and FR-09: the university-only application is now a not-for-profit public library in Melbourne and Sydney. [PR #45](https://github.com/ed1thub/cram-space/pull/45) merged into `main` as `c10b9c3` on 25 December 2026, with no review recorded on GitHub.

- Visitors see the home page, lending catalogue and shop. Joining is free. The Student role is now Member.
- Accounts have an 8-digit member number and a unique email, and log in with either. Members edit their email, address and phone; a new email needs the current password. Migration converts existing accounts; see [upgrading](README.md#upgrading-an-existing-database).
- A standard reservation is refused when the member already has three active bookings that have not ended. A remaining-time claim is allowed at that limit and counts towards it afterwards. No two of a member's active bookings may start at the same time, including a claim.
- Members cannot request or borrow a book while a loan is overdue. Their waiting requests are skipped and keep their place.
- A new `shop` app sells books for pickup from stock kept apart from lending copies. Payment is a mock: nothing is charged and only the last 4 card digits are stored. Staff collect and refund orders and manage stock. Restocking from an old page keeps a newer price.
- A button pressed after the session ended leads to login and then to a page that says nothing was changed.

A follow-up review of `e28a794` on 25 December found four faults, now fixed: two spellings of an international email could open two accounts, an overdue member blocked the book queue, a refund replaced the name of the collector, and the documents disagreed on claims at the booking limit. Migrations `accounts/0004` and `shop/0004` are new. See the [corrections](docs/VERIFICATION_STATUS.md#25-december-2026-review-corrections) and the [traceability index](docs/TRACEABILITY.md).

Docker, the staged FR-01 to FR-11 replay, and Chrome, Edge, Firefox and WebKit passed. All results are in the [verification status](docs/VERIFICATION_STATUS.md).

Follow-up: no email verification, forgotten-password email, page to change a password or login rate limit, and no child accounts or guardian consent. These are needed before a real launch. Safari on a Mac or iPhone, a physical phone and speech from a screen reader are not checked. The report screenshots and the source ZIP of `c10b9c3` are in the coursework evidence space. An independent teammate check of the ZIP (QR-04) has not been done.
