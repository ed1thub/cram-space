# Project context

Start with [Contributing](CONTRIBUTING.md) for the working instructions, [Task map](docs/TASK_MAP.md) for dependencies, and [Project history](docs/PROJECT_HISTORY.md) for earlier decisions, merges and verification.

## Public membership and book shop (24 December 2026)

FR-12 and FR-13, with changes to FR-02 and FR-09: the university-only application is now a not-for-profit public library in Melbourne and Sydney. This entry describes the current application; earlier entries keep the wording of their revisions.

- Visitors see the home page, lending catalogue and shop. Joining is free. The Student role is now Member.
- Accounts have an 8-digit member number and a unique email, and log in with either. Migration converts existing accounts; see [upgrading](README.md#upgrading-an-existing-database).
- Members hold at most 3 upcoming bookings, never two at the same time, and cannot borrow while a loan is overdue.
- A new `shop` app sells books for pickup from stock kept apart from lending copies. Payment is a mock: nothing is charged and only the last 4 card digits are stored. Staff collect and refund orders and manage stock.

Checks run for this entry are listed in the [verification status](docs/VERIFICATION_STATUS.md#24-december-2026-public-membership-and-book-shop).

Follow-up: no email verification, forgotten-password email or login rate limit, and no child accounts or guardian consent. These are needed before a real launch. Update the report screenshots and export a new source ZIP after merge. The staged FR-01 to FR-11 replay was not rerun.

## Interface redesign, search predictions and student sign-up

T-21/T-22, FR-01, FR-02 and FR-05 to FR-11: the browser interface is redesigned, and two features are added.

- A top bar replaces the side rail, with a bottom bar on phones. The account circle opens a menu with the username, role and log out.
- Student home shows the next booking, a room search and free room types. Room pages use the room type photos. The font is Figtree, stored locally with its licence.
- The student catalogue and the staff Hold queue, Active loans and Books searches predict queries while typing. The staff predictions come from `/library/staff/suggestions/`, which only Staff can read and which follows the open tab, library and loan filter.
- The login page has Log in and Sign up tabs. Sign-up always creates a Student account. Staff accounts still come only from `seed_accounts`.
- The sketch artwork, its fonts and the unused side rail components are removed.

No model or migration changes. 237 of 238 automated tests passed on Windows. `test_guarded_clock` fails there and was already failing before this work. The component typecheck, regeneration and migration drift checks passed. Pages were checked in Chromium at 320, 390, 768 and 1440 px, along with keyboard use of the search predictions and account menu.

Follow-up: sign-up has no email verification, password reset or rate limit, so it suits the demonstration only. Safari, Firefox and a physical phone are not checked. The staged FR-01 to FR-11 replay was not rerun, and its scripts may need the new labels. Update the screenshots in the report and export a new source ZIP after merge.

## QA low-severity corrections

T-21/T-22 and FR-01 to FR-04, FR-06 to FR-09, QR-02 and QR-04: the ten Low findings from the AI-assisted QA audit are corrected.

- Room search opens on the next day with an open slot. Past bookings are paged 15 at a time.
- The unused `/bookings/slots/<id>/reserve/` and `/claim/` routes are removed. Every booking now goes through the confirmation route and its replay token.
- Repeating a completed cancellation, check-in, pickup cancellation or book return shows the saved result instead of an error, without a second event.
- An ISBN can belong to only one title, in either its 10 or 13 digit form. New inventory codes are stored in upper case, and checkout ignores case. Existing records are not changed.
- No-show reasons are limited to 500 characters. Catalogue queries no longer grow with the waiting list.
- Compose runs with Django's debug pages off by default (`CRAM_SPACE_DEBUG`). The unused `/admin/` route is removed.
- CI also runs on pushes to `main` and seeds the sample books.

All 231 automated tests passed, along with the Django system and migration drift checks. The staged replay passed all eleven FRs and 30 browser/JSON comparisons with debug off. No model or migration changes.

## QA error handling and README corrections

T-21/T-22, QR-01, FR-06 and FR-11: an AI-assisted QA audit of `a94ac6b` found three Medium issues, corrected here. A write that outlasts SQLite's lock timeout now returns a styled HTTP 503 retry page instead of HTTP 500. Denied access returns a styled, non-cacheable HTTP 403 page with a dashboard link, or sign-out for accounts without exactly one role. The README now documents the `circulation` app and its tests.

All 223 automated tests passed, including four new error-page tests, along with the Django system and migration drift checks. The staged replay passed all eleven FRs and 30 browser/JSON comparisons. A real eight-second database lock returned HTTP 503 for cancellation, a book request and staff expiry. Check-in and staff release were tested with a simulated lock.

Follow-up: the ten Low findings are corrected in the entry above. Export and verify a new source ZIP after merge, because the frozen archive predates these corrections. Independent teammate QR-04 verification is still outstanding.

## Current technical handoff (23 December 2026)

PRs #37–40 are merged. The frozen application baseline is `d9193de32fbdd6cc16a61b65201e2f2b1a247332`. The final assessed-source candidate was exported from that revision and verified from a clean extraction: 219 tests, 30 browser/JSON comparisons, all eleven FRs, frontend regeneration, fresh migrations, repeat seed, six reserve/block probes and SQLite persistence/integrity passed. A subsequent local full-project audit rebuilt the same frozen archive and again passed 219 tests, 30 browser/JSON comparisons and the staged persistence checks. See [final technical verification](docs/VERIFICATION_STATUS.md#final-merged-source-and-technical-closure).

The team lead approved single-member, assistant-executed technical verification for the final source handoff. The original independent teammate QR-04 check remains a recorded limitation; no independent run is attributed to another member. T-21–25 and T-28–32 are technically complete under that decision; T-26 individual confirmations and actual team review records remain separate. T-27 technical readiness is recorded. The assessed Word report, presentation, class demonstration and submission are subsequent work. Historical entries below retain the status of each tested revision and are superseded by this current handoff where applicable.

## Sprint 3 QR-03 access-denial correction

The recorded local diagnostic 404 overflow for another student's booking is corrected through an application-styled, non-cacheable HTTP 404 response for view-raised missing resources in the room, booking and circulation routes. Other-owner and missing records display the same generic message without diagnostic routing details. The ownership checks, role/CSRF protection and API JSON contract continue to use their original code paths. The regression reproduced the old diagnostic response before the fix. After correction, 13 targeted access tests and all 219 automated tests passed; the new isolated browser review passed all eleven FRs and 30 HTML/JSON comparisons, including keyboard search and the owner-denial page without overflow at 390 and 1440 px. Container recreation retained the clock and all ten domain table row hashes with SQLite integrity ok and zero foreign-key violations. Independent assessed ZIP review remains a separate team handoff.

## Sprint 3 technical documentation and evidence handoff

The merged implementation `a59598f` has the same source tree as supervisor-audited `e88db4e`. The fresh merged-source Docker verification recorded all 218 automated tests passing, successful first and repeat seeds, and the identical-source browser rehearsal covered FR-01–11 and 29 HTML/JSON comparisons. A further fresh isolated browser replay on the merged image passed all eleven workflows and 30 HTML/JSON comparisons, capturing the final interface at 390/1440 px. The local Django debug 404 page displayed horizontal overflow at 390 px; access denial correctly returned HTTP 404. The [integrated SRS](docs/SRS.md) consolidates informational, functional and quality requirements. [System design](docs/SYSTEM_DESIGN.md) and [ERD](docs/ERD.md) reflect the final workspace navigation, copy registration and circulation state transitions. Six overlapping reserve/block probes passed with consistent SQLite state, and a read-only query of the final supervisor-audit database confirmed the real schema and retained workflow records, including zero foreign-key violations. The private evidence accompanies the T-22 acceptance matrix. These documentation updates prepare the sprint handoff. Independent assessed ZIP verification and actual team review remain outstanding activities.

## Sprint 3 · Library circulation development

Development starts from merged Sprint 2 revision `5bb9467`. The selected scope adds FR-07–11 and protects FR-01–06. See [circulation requirements](docs/LIBRARY_CIRCULATION.md).

T-28 adds the circulation models, initial migration, campus-local policy, guarded demo clock and repeatable fictional inventory seed. Docker passed the 143-test baseline, then passed all 152 tests, including nine new model/policy tests. Fresh and upgraded baseline databases migrated successfully; seeding created four titles and 16 copies, then zero additional rows.

T-29 added campus catalogue search and count summaries, Staff title/copy moderation and role-aware navigation. All 161 tests passed, including nine catalogue/inventory/access tests. Headless Chrome exercised Sydney search, keyboard submission, Staff copy availability, access denial, logout and 390/1440 px layouts.

T-30 implemented FIFO ordinary requests, physical readiness, checkout and return, 14-day loan deadlines, one renewal, five-loan cap, expiry and replay-safe tokens. Docker system and migration checks passed with all 175 tests. Headless Chrome completed the normal Student/Staff circulation sequence, confirmed owner privacy, one renewal, return and 390/1440 px layouts. SQLite integrity was ok, with one checkout, renewal and return audit for the rehearsed copy.

T-31 integrates optional same-campus linked pickup and success-only room cancellation/no-show cleanup inside the existing SQLite writer transactions. The 41 targeted linked/room tests and all 188 tests passed. In an isolated staged Chrome run, 29 browser/JSON comparisons matched; at 09:55 a linked pickup entered READY, at 10:15 Staff released its uncollected copy and retained the checked-out loan and independent READY hold, and at 10:20 a different Student claimed the room and obtained that copy through the normal queue and checkout.

T-32 added file-backed circulation race probes, expiry-on-rejected-action coverage and a Staff circulation audit. Docker system/migration checks passed with 52 circulation tests and all 195 tests (the original 143 preserved). The 23 December staged replay matched 29 browser/JSON comparisons and covered all original room requirements with the linked pickup, queue and loan invariants. Container recreation retained the complete fictional booking, release, hold, loan, copy and audit snapshot, and SQLite integrity was ok with no foreign-key violations. In the fictional demonstration clock, linked copy recovery occurred 20 minutes after readiness at room release. A separate clock-controlled test observed ordinary expiry at the configured 48-hour boundary. The development branch is locally verified for Nur’s review. The [verification record](docs/VERIFICATION_STATUS.md#sprint-3-library-circulation-development-verification) covers the acceptance evidence. Team review, final assessed report, presentation and independent source ZIP verification follow the development handoff.

### Conceptual sketch frontend refinement

Nur requested a cleaner interface with a Student side rail, a shared My workspace for booking and library records, and shadcn/ui components with a conceptual sketch aesthetic. The local candidate uses a paper and graphite palette, handwritten notes, original study artwork, shadcn/ui base-nova cards and navigation components and responsive native forms. The existing room and library record routes are grouped via shared linked tabs. Staff retain room schedules and circulation operations with compact ledger rows. The build-only React component generation and type check passed, Django system and migration checks passed, and all 196 tests passed. Chrome verified student/staff screens at 1440, 1024, 390 and 320 px, keyboard mobile navigation and tab selection. A separate staged browser replay matched 29 room availability HTML/JSON comparisons and replayed original room booking, check-in, no-show, linked pickup, checkout, renewal and physical return. The local preview is ready for Nur's design review.

### Circulation usability review

The Student catalogue provides campus-scoped title suggestions, existing-request and waitlist cues. Staff circulation now uses separate tabs, grouped inventory counts, batch copy registration, overdue filters, case-insensitive title sorting and title-specific audit history. Individual copy management, role checks and all circulation policy constraints remain available. All 205 Django tests and the eight-annotation Chrome walkthrough passed. The staged replay matched 29 browser/JSON comparisons across the original booking and circulation workflows. See the [verification record](docs/VERIFICATION_STATUS.md#circulation-usability-review).

### Final handover review

The final Student and Staff review added private library history, expiry recovery, renewal eligibility cues, timed check-in refresh, campus filtering and replay-safe batch inventory registration. Migration `circulation.0002_copyregistration` records batch submission tokens. All 212 automated tests passed, the full FR-01–11 browser replay matched 29 HTML/JSON states and the focused usability replay passed at four viewport sizes. Container recreation retained the complete fictional snapshot and the SQLite integrity and foreign-key checks passed. All five §5.4 development tasks are complete locally, subject to team handover and independent review. See the [final review evidence](docs/VERIFICATION_STATUS.md#final-student-and-staff-handover-review).

The subsequent visual refinement uses MIT's published red, aqua and charcoal design tokens across Student and Staff screens, and two original object-only study illustrations on sign-in and the Student overview. The assets have transparent margins, responsive containment, lightweight WebP encoding and motion that respects reduced-motion preferences. See the [colour refresh verification](docs/VERIFICATION_STATUS.md#mit-colour-and-illustration-refresh).

The site-wide colour pass gives the shared navigation a deep-aqua surface, primary page and form headings a full aqua background, and the application consistent branded tabs, table headers, controls and selected states. The object artwork and current application workflows are retained.

The Staff circulation Books workspace now combines finding books, managing their physical copies and reviewing book-specific activity. Staff can register an initial quantity while adding a book, receive an automatic book reference, and add copies or edit details from the book record. The existing title/copy action routes and previous tab links remain compatible. Signed-in screens use neutral surfaces, MIT red primary actions and restrained deep aqua accents. The dashboard uses a sharp, lossless study-object illustration matching the sign-in artwork's outlined editorial style.

The final UI/UX review applied focused improvements to student and staff workflows: task-specific headings, clearer pickup and loan states, compact nested navigation, explicit confirmation of cancellations, renewals and physical returns, and preservation of filtered staff book and loan contexts. All 216 automated tests passed, and Chrome reviewed 31 rendered pages at seven widths with no horizontal overflow or unlabelled visible form fields. The 29-comparison FR-01–11 staged replay and focused keyboard, confirmation and navigation checks passed. The login captures were pixel-identical at 1440 and 390 px. See the [final UI/UX verification](docs/VERIFICATION_STATUS.md#final-uiux-review).

### Supervisor-perspective repository audit

The review of `709ef41` corrected duplicate initial title/copy registration, catalogue queue eligibility and invalid ISBN handling. The corrected fresh Docker image passed system and migration checks, repeat room/book seed checks and all 218 tests. The staged Chrome replay passed all eleven workflows and matched 29 browser/JSON comparisons. Container recreation preserved the staged database and clock, with SQLite integrity and foreign-key checks passing. The focused Chrome registration replay and frontend generation checks passed. The student catalogue identifies the fictional holdings. The original six proposal objectives and five circulation requirements are linked to the revised delivery task map and all seven assessment criteria. See the [audit and remaining delivery evidence](docs/VERIFICATION_STATUS.md#supervisor-perspective-repository-audit).

## Sprint 2 · 14 December 2026–3 January 2027

The revised sprint plan uses merged revision `ad8d804` for the local Docker handoff and schedules the sprint review for 4 January 2027. On 21 December, Nur reviewed Gagan's independent Windows walkthrough evidence, including 22 screenshots and two passing runs of 106 tests. Nur approved the historical freeze of `ad8d804` as team lead with the [documented evidence limitations](docs/SPRINT_1_CLOSEOUT.md#t-19-independent-walkthrough-and-freeze). Team acknowledgement can be recorded at the sprint review. The team develops the shared project from the proposal and team backlog. Sprint 2 verifies the Student availability API and the six browser workflows. Weeks 7–8 JSON lab evidence belongs to individual coursework.

The final development revision is merged [`d710131`](https://github.com/ed1thub/cram-space/commit/d710131d2f358563392d421623901b6a5e415a3c) from [PR #35](https://github.com/ed1thub/cram-space/pull/35). The 21 December local closeout rehearsal on that revision passed all six workflows, 143 automated tests, 23 browser and JSON comparisons, competing reservation and claim requests, duplicate confirmation and Docker persistence with identical captured booking and release rows. The fresh [verification record](docs/VERIFICATION_STATUS.md#21-december-sprint-2-closeout-verification) is available. The remaining Sprint 2 review and members' individual evidence acknowledgement are coordination activities. The final source ZIP extraction, group report and assessed class demonstration belong to the later assessment delivery work.

### Approved library study room scope

Nur approved the Melbourne and Sydney library catalogue for implementation. The configured catalogue has 20 rooms per campus (`ML-01`–`ML-20` and `SL-01`–`SL-20`), split into seven Pods, eight Squads and five Max rooms. Pods take 1–2 people. Squads take 3–4 and accept 1–2 only when all seven Pods are booked for that campus and hour. Max takes 3–6, with Squad displayed first for groups of 3–4. A blocked, missing or released Pod does not count as booked.

Use one-hour slots from 9:00 am to 6:00 pm campus-local time. The final regular slot starts at 5:00 pm. Preserve the 15-minute check-in window, staff-confirmed release and remaining-time claims through the original end. Each new reservation or claim records its party size. The checked-in booking view shows time remaining to the original end.

The submitted proposal and historical evidence describe the original single-campus scope. The application now supports both library catalogues, with Melbourne as the default. The development catalogue is configured for verification; live campus operations require verified room and user records. See the [approved specification](docs/superpowers/specs/2026-12-17-library-study-rooms-design.md) and [implementation plan](docs/superpowers/plans/2026-12-17-library-study-rooms.md).

### Approved Time Finder booking and staff interface

Nur selected the Time Finder prototype as the production UI direction. Students search by library, date, party size and optional hourly start time. Time Finder groups availability by start time and eligible room category, counts matching open rooms or claimable slots, and allows the student to choose a room type. The chosen campus, hour, category and party size are confirmed before the server assigns an eligible available room. Reveal the assigned room number only after a successful booking. Re-evaluate all capacity, Pod fallback, timing, release and availability rules at confirmation within the database transaction. Retain owner-scoped booking history, cancellation, the 15-minute check-in window and the original slot end. Display current/upcoming bookings separately from history and show time remaining for a checked-in booking.

Staff choose a library and date and see reserved, checked-in, blocked and overdue slot counts, with an actionable no-show review queue. The room category and room-number selectors lead to the individual room's daily booking log, current slot, slot controls and release audit. Preserve the existing staff room-edit and slot-creation routes and server-side role enforcement. The approved search and staff workspace use an image-free, crimson-accent interface with chronological student results, an accessible confirmation flow and responsive staff controls. Calculate application data from persisted bookings and server time.

### 19 December Sprint 2 audit fixes

The audit of merged `217de39` reproduced duplicate Time Finder submissions, conflicting time-derived booking labels and a concurrent staff room registration failure. A student-specific confirmation token now identifies each successful reservation or claim. Retrying the same confirmation opens its original booking, including after cancellation; fresh confirmations remain available for intentional bookings. Migration `bookings.0003` preserves existing records with a null token. Details, history and the countdown use consistent display status without changing the stored lifecycle history. Concurrent registration of a missing library code yields a field validation error for the losing request. Removed the superseded staff dashboard template, its stylesheet, the unused booking stylesheet and an uncalled availability helper. The file-backed SQLite regression tests exercise competing reservations, same-confirmation retries, claims and room registration. See the [audit verification](docs/VERIFICATION_STATUS.md#19-december-sprint-2-audit-fixes). The T-19 independent evidence and team freeze decision remain pending.

### 20 December Time Finder frontend polish

Nur approved a further image-free Time Finder polish on merged `1e7d62a`, using actual free ReUI Frame, Badge and Alert components rendered into Django partials at build time. The new visual hierarchy covers student search, confirmation, booking details/history and sign-in, staff metrics, overdue queue, room selector, log and management forms. Use semantic state colours, responsive native controls, visible keyboard focus and short pointer feedback. Keep keyboard and reduced-motion state changes immediate. Native Django forms, grouped JSON, authorization and booking transactions remain the normal application entry points. Committed generated markup/CSS allows Python-only Docker startup. The [approved plan](docs/superpowers/plans/2026-12-20-time-finder-ui-polish.md) and [verification](docs/VERIFICATION_STATUS.md#20-december-front-end-polish) record the work.

### Student study theme and production settings

Nur approved the modern campus library theme following the local design review. Use the rose-tinted page surface, burgundy study header, horizontal search filters with responsive stacking, chronological room-type results and the Pod, Squad and Max capacity guide. The staff workspace shares the palette and keeps the operational log and no-show controls accessible. The sign-in page uses original academic desk artwork to convey the study environment. Nur removed the optional Focus Mode following the review; checked-in booking details and history continue to show the countdown to the original slot end. Preserve reservation, cancellation, check-in and claim rules.

The previous local review identified seven deployment configuration warnings. The production settings profile requires a unique environment-provided secret and explicit hostnames, disables debug, redirects HTTP to HTTPS, applies secure authentication cookies and enables HSTS. Subdomain and preload policies are explicitly configurable after domain verification. The local development profile continues to support HTTP on localhost. See the [production settings guide](README.md#production-settings).

Local verification passed 142 Django tests, Django system and migration checks, ReUI type checking and reproducible component generation. The production check with a disposable test hostname and complete HTTPS/HSTS policy reported zero issues; tests verified required configuration, HTTPS redirects, HSTS, allowed hosts and secure session and CSRF cookies. The login page was inspected at desktop and phone widths. Browser sign-in, booking details/history and the existing countdown passed. The application awaited Nur's local review at this stage.

### Student room showcase and motion

Nur approved an editorial student dashboard with a featured Pod and supporting Squad and Max tiles, direct links to Time Finder and My bookings, and library opening hours. The original room-type illustrations show two, four and six seats respectively. Each WebP is 1200 × 800 pixels and approximately 80–97 KB. The room images are explanatory illustrations. Booking eligibility, room assignment and all reservation controls continue through Time Finder. The image-free search results and staff operational workspace remain the approved direction.

The sign-in artwork enters over 240 ms and the room illustrations over 220 ms with 40 ms stagger, using opacity and transform. Failed sign-in and reduced-motion settings suppress the decorative entrance. The [approved showcase plan](docs/superpowers/plans/2026-12-20-student-room-showcase-motion.md) records the design and verification.

Local Docker verification passed all 143 Django tests in 26.344 seconds, the Django system check, migration drift check, production deployment check (zero warnings), ReUI type checking and reproducible component generation. Chrome verified the gallery at 1440, 1024, 768, 390 and 320 px, including image failure, keyboard navigation, both sign-in roles, reduced motion, booking history and a four-person search returning Squad and Max. A headless frame sample confirmed the configured animation durations but showed irregular frame intervals, so sustained 60 fps needs real-device measurement. The sign-in design detector reported zero anti-patterns, with one advisory on the existing notebook-style stripe artwork. The isolated local preview was available for Nur's acceptance.

Following Nur's request for a less bulky student dashboard, the revised editorial layout uses a compact welcome, a featured Pod image and two smaller horizontal Squad and Max entries on a pale rose surface. It uses flat image-and-text compositions, lighter headings, capacity labels beside room names and unobtrusive dividing rules. Tablet widths use a compact horizontal list and phones stack imagery and text. Dashboard styles are loaded only on the student route. The room illustrations, eligibility copy, booking actions and reduced-motion behavior are retained.

The revised dashboard passed all 143 Django tests in 20.669 seconds and the system and migration checks. The live preview was inspected across phone, tablet and desktop widths, with the room images loading and both Time Finder and My bookings links verified. Hallmark's scoped stylesheet check reported zero failures, reflex findings or warnings. The full-page comparison still flags the shared generated ReUI styles, existing shared styling, numeric capacity ranges and changing CSRF hidden-field values. These results are recorded separately from the scoped check. Nur accepted the revised design after the final copy corrections.

Nur requested concise booking guidance, removal of the student gallery caption and avoidance of em dashes throughout the project. The Before you book disclosure now lists six essential booking rules without inventory counts. The dashboard retains the three room visuals with descriptive alternative text. The staff schedule uses a readable No booking label for an empty booking cell. The tracked-text scan found no remaining em dashes. All 143 Django tests passed in 20.262 seconds, the system and migration checks passed, and the two revised screens were inspected in the local preview.

Nur reviewed and approved the final UI locally. The final review of the complete frontend change set against main passed 143 Django tests in 20.520 seconds, system and migration drift checks, fresh migrations and a duplicate-free seed rerun (40 rooms and 2,520 slots). A clean npm install, TypeScript check, reproducible ReUI build and npm audit passed. The production deployment check reported zero warnings with a disposable hostname and full HTTPS/HSTS policy, and collected static files included all room artwork and the dashboard stylesheet. The final Chromium smoke test verified fit at 320, 390, 768 and 1,440 px across student and staff screens, booking confirmation, both campus searches, role denial, sign-in and sign-out. Local acceptance is complete. PR #35 contains the frontend and production settings work prepared for merge.

## Sprint 1 · 30 November–18 December 2026

The 18 December target is to integrate FR-01 to FR-06 locally and demonstrate the full workflow on two machines. See the [verification status](docs/VERIFICATION_STATUS.md) for observed results and evidence still needed.

| Owner | Requirements | Sprint 1 work |
| --- | --- | --- |
| Gagan | FR-05, FR-06 | T-07/T-08 Django baseline, shared migrations, sample data and student/staff sign-in. Extend this with room and slot controls and access enforcement. |
| Daksh | FR-02 and FR-01 JSON | Reservation, booking history and cancellation in T-11. Add the authenticated availability JSON response in T-12. |
| Nur | FR-01 browser search, FR-03, FR-04 | Room search and availability in T-10. Check-in, staff no-show release, remaining-time claim and integration. |

### T-01 team agreement

The team agreed on requirement ownership, the booking rules below and the SRS acceptance checks. The agreement was recorded on 5 December 2026 (Melbourne time). T-06 tracks the shared ERD and navigation sign-off.

### T-02 comparative review

On 5 December 2026 (Melbourne time), the team confirmed the [benchmark comparison and SRS Figures 1–2](docs/T02_COMPARATIVE_REVIEW.md). The review records the 15-minute rule and the roles for vacancy-confirmed release and remaining-time claims.

**Week 4**. Confirm the ERD and booking rules together. Gagan opens the Django baseline PR. Everyone runs the project locally and captures their individual setup evidence.

**Week 5**. Complete access and room controls early. Get Daksh's reservation flow working so Nur can integrate check-in and release.

**Week 6**. Connect remaining-time claims to search and history. Test all six flows on two machines and capture the results.

## Shared rules

- Use Django apps `accounts`, `rooms`, `bookings` and `circulation`, templates for browser pages, and SQLite. Run the major assignment and class demonstration locally in Docker Compose. Use the proposal and team backlog to scope shared work.
- Use fixed 60-minute slots in the selected campus's local time with timezone-aware timestamps. Keep at most one active booking per slot. Reserved and Checked In are the active statuses.
- Before a slot starts, a student can reserve an open, unreserved slot and cancel their own Reserved booking. Staff can block or reopen eligible unreserved future slots.
- The booking owner can check in from the slot start up to, but excluding, 15 minutes after the start.
- Once 15 minutes have elapsed and before the slot ends, staff can release an unchecked reservation after confirming vacancy. Store the staff actor, timestamp and reason.
- After staff release, a different eligible student can claim and check in before the original slot ends when there is no active booking. Preserve the original booking and release event in history.
- Enforce role and ownership on the server. Shared browser and JSON availability responses omit booking-holder identity.
- Review the SRS, design and roadmap together before feature branches depend on the shared model.

## Local handoff

Capture your own Week 4 screenshot after running Django locally. For implementation tests, record the requirement or test ID, environment, expected and actual result, pass/fail and an evidence location. Keep evidence files in the team coursework space.

## Historical Sprint 1 and Sprint 2 implementation milestones

The following entries retain the status at each historical verification. The later Sprint 2 closeout above records the accepted T-19 evidence and team-lead freeze; it supersedes earlier pending-freeze statements.

- The Time Finder implementation integrates grouped student availability, type/time confirmation and transactional room assignment, current/upcoming booking history, and the selected staff dashboard. Fresh Docker setup and all 128 Django tests passed, along with the timed Chrome walkthrough of booking, check-in, release, claim, staff slot controls, privacy and responsive layouts. See the [Time Finder verification](docs/VERIFICATION_STATUS.md#time-finder-implementation-verification).

- The library pilot adds Melbourne and Sydney room catalogues, exact party-size search and booking checks, and a countdown to the original end. The implementation at `5bcd2ea` passed 119 tests and the local six-workflow Chrome replay. See the [library verification record](docs/VERIFICATION_STATUS.md#library-study-room-verification).

- The repository records the reported team agreement on T-01, T-02 and T-06. See the [booking rules](docs/BOOKING_RULES.md), [comparative review](docs/T02_COMPARATIVE_REVIEW.md) and [ERD sign-off](docs/ERD.md#sign-off-status).
- [PR #2](https://github.com/ed1thub/cram-space/pull/2) merged the T-07 Django baseline and the T-08 sign-in, sign-out and dashboard checks on 6 December 2026. The T-08 follow-up shares role checks across the dashboards, room search, availability API and Student booking routes. DRF supports the T-12 availability endpoint.
- The [Sprint 1 closeout](docs/SPRINT_1_CLOSEOUT.md) records the shared T-03 and T-05 use-case and activity-diagram reviews. The [implemented design](docs/SYSTEM_DESIGN.md) links the component, navigation and database diagrams. The earlier handoff reports local T-04 and Weeks 3–4 artefacts. T-26 tracks individual submissions and receipts.
- The [second local V-01 record](docs/V01_WINDOWS_VERIFICATION.md) covers the Windows setup on PR revision `5996419`.
- T-10 is complete. [PR #7](https://github.com/ed1thub/cram-space/pull/7) merged signed-in Student room search from the dashboard. It filters by Melbourne date and minimum capacity and displays slot availability without exposing another student's identity.
- [PR #9](https://github.com/ed1thub/cram-space/pull/9) merged T-12 into `main` at `63d22ad` on 10 December 2026. The Student-only [availability API](README.md#availability-json) shares browser filters and slot rules. Browser and JSON parity covers TC-01-04 in the shared SRS v6 and US-01-AC04 in the product backlog.
- [PR #10](https://github.com/ed1thub/cram-space/pull/10) merged the T-08 follow-up on 11 December 2026. **My bookings** provides Student-only details and owner-only cancellation of future reservations.
- [PR #11](https://github.com/ed1thub/cram-space/pull/11) merged T-09 at `e2603d2` on 12 December 2026. **Staff Schedule** supports room edits, fixed hourly slot creation, and blocking or reopening future slots without an active booking. Student browser and JSON availability reflect the changes.
- [PR #12](https://github.com/ed1thub/cram-space/pull/12) merged T-11 at `0989ec7` on 12 December 2026. **Book** creates a Reserved booking in eligible Student search results. Owner cancellation keeps the booking in history and frees the slot for another Student.
- [PR #14](https://github.com/ed1thub/cram-space/pull/14) merged T-14 at `96bc265` on 12 December 2026. **Check in** saves Checked In and the server timestamp for the owner's Reserved booking within the 15-minute window.
- [PR #15](https://github.com/ed1thub/cram-space/pull/15) merged T-15 at `3143744` on 12 December 2026. Staff can review overdue reservations, confirm vacancy and record the release. The booking status and audit event save in the same transaction.
- [PR #16](https://github.com/ed1thub/cram-space/pull/16) merged T-17 at `555d2c1` on 12 December 2026. **Book and check in** gives a different eligible Student the remainder of the original slot after Staff release. Search and JSON share eligibility checks, and the new Checked In booking retains the original slot and release history.
- [PR #17](https://github.com/ed1thub/cram-space/pull/17) merged the T-13 integration verification at `767346c` on 12 December 2026. The integrated Chrome workflow, search and JSON parity, and both SQLite contention checks passed locally. See the [T-13 results](docs/VERIFICATION_STATUS.md#t-13-integrated-workflow).
- [PR #19](https://github.com/ed1thub/cram-space/pull/19) merged the T-16 [local Docker Compose setup](README.md#docker-compose) at `e27c6af` on 12 December 2026. One Django service applies migrations at startup and stores SQLite on a named volume. The trial-archive and persistence results are recorded. T-25 still covers the second team member's clean extraction of the final ZIP under QR-04.
- T-19 verified FR-01 to FR-06 on Windows and a separate GitHub-hosted Linux runner against `767346c`. PR #18 records that run and the audit fixes. The Sprint 1 freeze is on hold pending a second-team-member walkthrough on the revised baseline and the team's decision. See the [T-19 results](docs/VERIFICATION_STATUS.md#t-19-core-integration-and-freeze) and [independent walkthrough](docs/SPRINT_1_CLOSEOUT.md#t-19-independent-walkthrough-and-freeze).
- The PR #7 audit adds database checks for a whole-hour start and exactly 60 elapsed minutes. Together with unique room/start, these prevent same-room overlaps on the hourly grid. T-09 uses these constraints and the existing slot validation.

- T-18's [Week 6 implementation and JSON evidence](docs/SPRINT_1_CLOSEOUT.md#t-18-week-6-implementation-evidence) covers all six requirements on the merged PR #20 baseline. The Weeks 7–8 JSON lab uses its own individual submission.
- T-21 covers the FR-03 and FR-04 browser walkthrough. The booking page labels the current check-in phase, the staff release page shows the deadline beside the vacancy and reason fields, and the claim flow shows the original end time. A rejected claim links back to current availability with the same date and valid capacity filter. Use TC-03-01 through TC-03-03 and TC-04-01 through TC-04-04 for the workflow and QR-03 for usability.
- [PR #29](https://github.com/ed1thub/cram-space/pull/29) merged Gagan's T-21 frontend polish for FR-05 and FR-06 at `02e041c`. The Staff Dashboard, Staff Schedule, room and slot forms, and shared login page use consistent styling, responsive layouts, visible keyboard focus indicators and readable availability labels. Existing server-side permissions, booking rules and database models remain unchanged.

## Merge log

Historical entries describe the status at the time of each change. Refer to the Sprint 3 and Sprint 2 closeout sections for current readiness.

Add a short entry to this section in every PR targeting `main`. Include the task or PR reference, what changed, the checks actually run and any follow-up. See Current state for later status updates. Move older entries to [Project history](docs/PROJECT_HISTORY.md) as this section grows.

- Time Finder integrates the approved booking-by-category interface and staff dashboard above main `10eeccc`. The browser and authenticated JSON availability now group by time and category without physical room or slot identifiers. Existing slot reservation routes delegate to the same category allocator. The fresh Docker build, system check, migration-drift check, fresh SQLite migrations and seed of 40 rooms and 2,520 slots, all 128 Django tests and the local timed Chrome walkthrough passed. Teammate review and the independent team freeze decision remain pending.
- The library scenario preserves existing booking and release history while applying the approved catalogue and Pod fallback to new reservations and claims. See the [verified behavior](docs/VERIFICATION_STATUS.md#library-study-room-verification).
- The [17 December proposal audit](docs/VERIFICATION_STATUS.md#17-december-proposal-audit) cross-checked the six proposal requirements and assessment evidence on merged `02e041c`. Rejected reservations now return to the selected availability filters. All six Chrome workflows and 107 Django tests passed after the fix. Review of the independent T-19 evidence and the team freeze decision are pending.

- PR #6 separates the current handoff from project history, adds the task dependency map and repository instructions, records the lab evidence, and points setup instructions to the merged baseline.
- PR #7 merged on 7 December 2026 (Melbourne time) at `177b50b`. It completes Nur's T-10 browser search and adds hourly slot database checks. Before merging, the updated revision passed the system check, migration drift check, 43 local Django tests and both GitHub workflows. A local upgrade from the earlier schema retained 5 fictional rooms, 280 slots and 1 linked test booking. A same-day rerun added zero rooms and slots. The grader evidence scope is recorded in [docs/VERIFICATION_STATUS.md](docs/VERIFICATION_STATUS.md).
- T-12 adds `GET /api/availability/` with session authentication, date and capacity filters, room and slot fields, and standard reservation eligibility. The system check, migration drift check and all 50 local tests passed, including seven API tests. Individual JSON lab evidence belongs in the coursework space.
- T-08 adds Student booking history, owner-scoped details and conditional cancellation, with the same application role policy used across browser and JSON routes. The system check, migration drift check and 57 Django tests passed locally, including seven new access tests. Re-run the role and ownership checks during T-19.
- T-09 implements FR-05 room and slot controls with the existing schema. The system check, migration drift check and 66 Django tests passed locally. See the [T-09 verification](docs/VERIFICATION_STATUS.md#t-09-staff-room-and-slot-management) for acceptance results and the T-13 follow-up.
- T-11 implements FR-02 reservation, history and cancellation from Student search. The system check, migration drift check and 73 Django tests passed locally. Separate SQLite connections verified competing Student requests and competing Staff block and Student reservation requests. T-13 tracks the team integration review. See the [T-11 verification](docs/VERIFICATION_STATUS.md#t-11-student-reservations).
- The proposal and rubric audit corrected acceptance IDs and merge status, and fixed a seed rerun failure when multiple rooms share a name and location. All 74 Django tests, the migration drift check, fresh SQLite setup, the Chrome smoke test and both local contention checks passed. See [audit evidence and open rubric items](docs/VERIFICATION_STATUS.md#proposal-and-rubric-audit).
- T-14 implements FR-03 standard check-in. The system check, migration drift check and all 81 local tests passed. The Chrome smoke test on staged Melbourne time and the SQLite timestamp check passed. See [TC-03-01 to TC-03-03 results](docs/VERIFICATION_STATUS.md#t-14-student-check-in).
- T-15 implements the staff release part of FR-04. The system check, migration drift check, all 92 local tests and the staged Chrome and SQLite smoke test passed. See [TC-04-01, TC-04-02 and V-06 results](docs/VERIFICATION_STATUS.md#t-15-staff-no-show-release).
- The timed integration audit corrected ambiguous Staff Schedule labels for rooms with the same name. All 94 tests passed. A staged Chrome run verified check-in and vacancy-confirmed release across the same cutoff, and the SQLite query captured the resulting booking and audit rows. See the [timed integration audit](docs/VERIFICATION_STATUS.md#timed-integration-audit).
- T-17 implements FR-04 remaining-time claims with shared browser and JSON eligibility. The system check, migration drift check and all 100 local tests passed. Chrome and SQLite verified the original end time, release history, and one successful claim under contention. See [TC-04-03 and TC-04-04 results](docs/VERIFICATION_STATUS.md#t-17-remaining-time-claims).
- T-13 records the integrated Chrome and file-backed SQLite results for room search, reservation, cancellation, Staff slot controls and access. The system check, migration drift check and all 100 Django tests passed. Eight Student reservation pairs and twelve Staff block and Student reservation pairs preserved a consistent slot state. See the [T-13 verification](docs/VERIFICATION_STATUS.md#t-13-integrated-workflow).
- T-19 records the Windows and Linux browser walkthroughs, SQLite results and timed rehearsals V-05 to V-08 and V-11. The Windows system check, migration drift check and all 100 tests passed. The team walkthrough and freeze approval remain open. See the [T-19 verification](docs/VERIFICATION_STATUS.md#t-19-core-integration-and-freeze).
- The Sprint 1 revision audit added locations to room choices, reservation controls and booking history, and checked the recorded claims against the proposal, SRS, design, rubric and original evidence. The system check, migration drift check, all 102 Django tests and the Windows browser replay passed. The audited code still needs the second-team-member walkthrough and team freeze approval. See the [revision audit](docs/VERIFICATION_STATUS.md#sprint-1-revision-audit).
- T-16 verified a Docker build and startup from an extracted source archive. The system check, migration drift check and all 102 Django tests passed in the container. Chrome verified both demo roles and a reservation that survived container recreation. This was a trial archive. T-25 covers the final source ZIP.
- The 12 December follow-up audit checked merged baseline `e27c6af` against the proposal and assignment description, reconciled the SRS and workbook references, and distinguished the Sprint 1 walkthrough from final QR-04 package verification. Student and Staff views now label both ends of the repeated Melbourne hour, with a regression test covering Student search, booking details, My bookings and Staff Schedule. The system check, migration drift check, fresh SQLite migration, sample seed and seed rerun, and all 103 local Django tests passed. See the [audit evidence](docs/VERIFICATION_STATUS.md#12-december-main-audit).
- The [Sprint 1 closeout](docs/SPRINT_1_CLOSEOUT.md) records T-03, T-05 and T-18 Week 6 on merged `72027f0`. Docker passed the system check, migration drift check and all 103 tests. The Windows Chrome walkthrough and JSON access and validation checks passed. Individual coursework and the formal team freeze remain separate.
- T-21 updates the FR-03 and FR-04 check-in, release and claim screens. The system check, migration drift check and all 104 Django tests passed locally over baseline `4038f29`. A staged Windows Chrome run replayed all six requirements with fictional records and confirmed SQLite integrity. The updated timed workflow passed keyboard action checks and fit 1440 px and 390 px viewports without horizontal overflow. Competing claims returned HTTP 302 and 409, and the original slot end and Staff release audit remained intact.
- T-19 repository cleanup puts Docker first in the README, records the independent walkthrough steps, and removes unused scaffolding. The clean Docker export passed the system check, migration drift check, all 104 Django tests and HTTP checks for all six requirements with staged timing for FR-03 and FR-04. The independent team walkthrough and formal freeze decision remain pending.
- T-19 adds a dedicated Docker walkthrough and reviewer checklist for all six requirements. The isolated service uses staged Melbourne time, fictional rooms and a separate SQLite volume. The clean Docker export passed the system check, migration drift check, all 105 Django tests, and HTTP checks for FR-01 through FR-06. A recreated container preserved the clock and audit, and a new project started clean at 09:55. The second-team-member walkthrough and team freeze decision remain pending.
- The 15 December proposal review adds diagrams for the implemented components and routes, reconciles planning attributions and fixes the staff slot start check and dashboard cache headers. Fresh Docker migrations and seed rerun passed. All 106 Django tests passed, and the staged Chrome walkthrough passed all six requirements. See the [review record](docs/VERIFICATION_STATUS.md#15-december-proposal-and-repository-review).
- The [Sprint 2 proposal cross-check](docs/VERIFICATION_STATUS.md#sprint-2-proposal-cross-check) reviewed merged `ad8d804`, clarified the second-machine handoff, and added mobile viewport settings to both dashboards. A fresh Docker run passed all six scripted HTTP workflows, SQLite integrity, system and migration checks, and all 106 tests. The independent team walkthrough, freeze decision and final assessment evidence remain open.
- The [T-21 Week 1 check](docs/VERIFICATION_STATUS.md#t-21-week-1-keyboard-and-timing-check) verified FR-03 and FR-04 timing, keyboard actions and viewport fit. Invalid Staff release submissions now focus the first invalid field. The staged Chrome replay, Django system check, migration drift check and all 106 tests passed in Docker.
- Clarified Sprint 2 scope from the project proposal and team backlog. The shared T-18 checks cover the Student availability API and the browser workflows. The Django system check, migration drift check, seven focused availability API tests and all 106 tests passed on the `d1e9860` baseline.
- The [T-18 Sprint 2 project verification](docs/VERIFICATION_STATUS.md#t-18-sprint-2-shared-project-verification) passed on merged `2ffb632`. Chrome replayed all six proposal workflows and matched 13 browser and JSON states. SQLite retained the staff release audit and original slot end, and all 106 tests passed in Docker.
- T-21 extends frontend polish to FR-05 and FR-06 over baseline `2ffb632`. Added a shared stylesheet and improved the login, Staff Dashboard, Staff Schedule and room and slot forms. Local Windows Docker verification passed the Django system check, migration drift check and all 106 regression tests in 9.936 seconds. Manual browser, form validation, slot status, responsive layout and keyboard checks were reported satisfactory by Gagan. PR #29 merged into `main` at `02e041c`.
- The [T-21 local timing and contention regression](docs/VERIFICATION_STATUS.md#t-21-local-timing-and-contention-regression) passed on merged `02e041c`. Docker passed all 106 tests. Competing claims returned HTTP 302 and HTTP 409 and preserved one active booking, the release audit and the original slot end. The independent T-19 evidence review and team freeze decision remain pending.
