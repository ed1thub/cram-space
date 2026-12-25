# Project verification status

The newest result comes first. The [traceability index](TRACEABILITY.md) gives the result for each requirement. All checks used fictional data. Full records of earlier runs are in the Git history of this file up to `790189b`.

## 25 December 2026 queue limit and error page corrections

Changes on top of `6b49c41`. Lead-led, assistant-executed technical verification with fictional data; no teammate has run or approved it.

| Fault | Correction |
| --- | --- |
| A waiting member with five active loans could be given a ready copy that checkout then refused, which held up the queue. | They are skipped, keep their place and are served in the original order after a return. Staff and the member see the reason. |
| The selection card showed the full hour for a remaining-time claim. | It shows "Now until" and the end time. |
| A form sent from an out-of-date page showed Django's plain error page. | It shows the project's page, which says nothing was changed. |

- New tests were run before the corrections and failed as expected.
- 386 tests: all passed on Windows with Python 3.13.14. On Linux in Docker with Python 3.14.3, 385 passed and the `.dockerignore` test was skipped. `makemigrations --check` found no change.
- The staged replay passed FR-01 to FR-11 with 30 of 30 page and JSON comparisons. A Chrome walk of FR-01 to FR-13 passed, including the three corrections and a claim with three active bookings. axe-core found nothing on 34 pages. Both used the demonstration clock, set to 26 December 2026.
- **Not run again:** Edge, Firefox, WebKit, the emulated phones, and database upgrades. No model or migration changed.

## 25 December 2026 review corrections

A follow-up review of PR #45 at `e28a794` reported five points. It was not a teammate or supervisor review. They are corrected at application revision `2002564`. Lead-led, assistant-executed technical verification with fictional data; no teammate has run or approved it. The [traceability index](TRACEABILITY.md) gives the result for each requirement.

**Corrections**

| Point | Fault | Correction |
| --- | --- | --- |
| R1 | `legacy@MÜNICH.example` could not log in after the upgrade, and a second spelling of an international email could open another account. | One stored form of every email, applied whenever an account is saved. `accounts/0004` converts existing databases. |
| R2 | A waiting member with an overdue loan stopped everyone behind them. | They are skipped, keep their place and are served in the original order after the return. |
| R3 | A refund replaced the name of the staff member who collected the order. | `shop/0004` adds `collected_by`. Names already lost stay unknown. |
| R4 | SRS and ERD did not mention that a claim is allowed with three active bookings. | All documents now use the same rule. The code was already right; its test now also checks that the claim counts afterwards. |
| R5 | FR-12 and FR-13 were missing from the scope and evidence records. | Final scope recorded, and the traceability index added. |

**Also found and corrected**

- Some pages asked the database about the book queue once per row. With 30 titles and 90 requests: catalogue 48 queries, now 10; Active loans 56, now 8; Hold queue 35, now 11; My library 17, now 9. A test now checks that the count does not grow.
- Staff search missed an international email typed in another spelling.
- `test_guarded_clock` failed on Windows because of a path in the test. The application was right.

**Automated checks**

- New tests for R1 sign-up, R2 and R3 were run before the corrections and failed as expected. The R1 migration tests need the new migration, so they were not run on the old code; the reviewer had reproduced that fault.
- 380 tests: all passed on Windows with Python 3.13.14. On Linux in Docker with Python 3.14.3, 379 passed and one was skipped, because the `.dockerignore` test needs a checkout.
- `check`, `makemigrations --check --dry-run`, `pip check`, the TypeScript check and the component rebuild passed. The rebuild changed line endings only.

**Real database upgrades**

- Databases made by the code at `825ab78` and `e28a794` were filled with fictional accounts, a booking, a loan and, for the second, orders in each state. After the upgrade, account keys, password hashes, roles, ownership and order history were kept. Each account logged in by number and by the spellings tried. Integrity and foreign key checks were clean.
- With two spellings of one email, both upgrades stopped, named the accounts and changed no usernames. The README command repaired them. The same worked under Compose.
- An account that already had an 8-digit number and no email kept both as they were and logged in by number.

**Docker, replay and browsers**

- The image was built without a network from an export of `2002564`, using a Python base from an earlier local build. Compose started, the seeds created nothing on a second run, and all 25 tables were identical after the container was recreated.
- Staged T-19 replay: FR-01 to FR-11 passed with 30 of 30 page and JSON comparisons. The demonstration clock was set to 26 December 2026, so its screens and records show that date although the run was on 25 December. Its 15 tables were identical after the container was recreated.
- Chrome, Edge, Firefox, WebKit, an emulated iPhone 13 and an emulated Pixel 7 passed the FR-12 and FR-13 walk. axe-core found nothing on 22 pages.
- A further Chrome walk passed R1 to R3 with two members, two staff and a real queue, at 1440 and 390 px.

**Not run:** the independent teammate QR-04 check, Safari on a Mac or iPhone, a physical phone, speech from a real screen reader, a download of the official Python base image, and a deployed production service. The claim at the booking limit was tested automatically only in this run; a later run did it in Chrome.

## 25 December 2026 membership and shop follow-up

Follow-up to the review points left open on 24 December, on the same branch, starting from `7e1e02d`. Run on Windows 11 with Python 3.13.14 and Node 24.15.0. All accounts, books and card numbers were made up.

**Changes**

| Area | Change |
| --- | --- |
| Accounts | Members can change their email with their current password. Invalid fields have a red border. A phone number needs at least 8 digits. Email login ignores case beyond plain English letters. Only a real duplicate is reported as a used email. |
| Staff circulation | Member suggestions put matching names first and share the list with books. A search of only brackets finds nobody. Checkout from a hold reads the hold once. |
| Shop | Restocking from an old page keeps a newer price. Focus moves to the checkout error. A sold-out book returns 409 even with a bad card. A refund error highlights **My workspace**. Direct stock calls reject prices that are not numbers and stock changes that are not whole numbers from -10,000 to 10,000. |
| Database | `shop/0003` stops a collected order from also carrying a refund time. |
| Pages | The three **My workspace** tabs fit on one row at 320 px. A button pressed after the session ended leads, after login, to a page that says nothing was changed. It was a blank page before. |

**Automated checks**

- Each app ran in its own process: `accounts` 44, `rooms` 65, `bookings` 71, `circulation` 92, `shop` 79 and `config` 11 tests, 362 in total. 361 passed. The one failure is the known Windows failure `circulation.test_models.PolicyTests.test_guarded_clock`.
- `python manage.py check` reported no issues. `python manage.py makemigrations --check --dry-run` detected no changes.
- `npm run typecheck --prefix frontend` and `npm run build:reui --prefix frontend` passed. The rebuild changed line endings only.
- With temporary production values, `check --deploy` gave only the two optional HSTS warnings (`security.W005` and `security.W021`), and a `collectstatic` dry run completed.

**Migration**

- `shop/0003` applied to a database that already held demonstration data.
- On a temporary database with two emails differing only in case, `accounts/0003` stopped with the same `IntegrityError` as before. The two repair commands in the [README](../README.md#upgrading-an-existing-database) listed the accounts and fixed one, and `migrate` then completed.

**Browser walk**

Headless Chromium against the local development server with `CRAM_SPACE_DEBUG=0` and a temporary copy of the demonstration database. The Staff session was created directly in that database.

- Passed: sign-up with a refused phone number and a red border on that field only; an email change refused without the password, then saved with it; saving a new address; login with the new email in upper case.
- Passed: focus on the checkout error; payment; Back after a payment, with **Pay** enabled and the card number and CVC empty.
- Passed: a refund of an order that Staff had just collected, with **My workspace** highlighted on the error page; a request button pressed after the session ended.
- Passed as Staff: a price change in one tab followed by a restock from an older tab, which kept the new price; checkout by member email, a member suggestion and a physical return.
- No horizontal overflow at 320, 390, 768 or 1440 px on My account, My orders and Staff stock, or at 320 and 1440 px on the new error page. The workspace tabs stayed on one row at all four widths. My account and My workspace were looked at at 320 px.
- After a failed payment followed by a successful one, Back reaches the failed form and Chromium shows its own resubmission page. This is normal browser behaviour, and the first order is kept.
- One script reading of the email field straight after a save did not match the new address. Login with the new address worked, and five repeats matched, so this is recorded as a fault in the timing of the script.

### Docker, Linux, browsers and staged replay

Run later the same day with software already on the computer: Docker Desktop, Python 3.14.3 on Debian 13, Chrome and Edge 159, and Playwright 1.66.1 with Firefox 162.0.1 and WebKit 27.2, the engine Safari uses.

**Faults found and fixed**

- Docker could not start the application: `No module named 'shop'`. `.dockerignore` lists what enters the image and did not name the new app. It does now, and a test fails if any project app is missing from it.
- On phones, the **My workspace** label in the bottom bar touched the right edge of the screen in WebKit. The labels are now evenly spaced from 320 to 600 px in Chrome, Firefox and WebKit.

**Results**

- The image was built without a network from the project's `Dockerfile`. The Python base came from an earlier project image with the same pinned packages, so downloading the official base image was not repeated.
- On Linux with Python 3.14.3, all tests passed, including `test_guarded_clock`, which fails only on Windows. The new `.dockerignore` test runs from a checkout and is skipped inside the image. The system check and migration drift check passed.
- Compose: a database with two emails differing only in case stopped the `web` container. The README's Compose commands repaired it and the application started. The seeds created 40 rooms, 2,520 slots, 4 titles, 16 copies and 8 sale items, then nothing on a second run. The data was the same after the container was recreated.
- Staged T-19 replay: FR-01 to FR-11 passed with 30 of 30 browser and JSON comparisons. Row hashes for 15 tables were identical after the container was recreated. The replay script was updated for email login, the two-step room choice, new labels and the public catalogue.
- Browser walk: Chrome, Edge, Firefox, WebKit, an emulated iPhone 13 (WebKit) and an emulated Pixel 7 (Chrome) all passed sign-up and its errors, email change, room booking, book suggestions and request, checkout error focus, payment, Back after paying, My orders, the ended-session page, log out, and login by email and by member number. Chrome also passed sold-out focus and pasting a card number.
- Accessibility: axe-core found no violations on 22 visitor, Member and Staff pages in Chrome. The names, roles and states that Chrome gives a screen reader were saved. The phone error is attached to its field, the chosen room time is announced as pressed, and the checkout error is an alert that takes focus.
- Keyboard: opening the account menu and logging out worked in Chrome, Firefox and WebKit.

The scripts, logs and new report screenshots are in the coursework evidence space.

**Not checked:** Safari on a Mac or iPhone, a physical phone, speech from a real screen reader, and a deployed production service. WebKit, emulation and the saved accessibility tree are the nearest checks available on this computer.

## Controlled innovation comparison

Both pickups were confirmed READY at 09:55. At 10:15 a Staff member confirmed the student's vacant room and released it. The session-linked copy became allocatable 20 minutes after readiness; a different Student obtained it at 10:20 through the normal queue and staff checkout. The independently held copy and collected loan remained unchanged. A deterministic clock-controlled test processed the ordinary pickup's 48-hour deadline, observed its copy return to AVAILABLE exactly at that simulated boundary and checked that repeated processing did not duplicate audit events. This is a controlled fictional scenario using the selected policy, not a measured real-library efficiency claim.

This comparison was recorded on 23 December 2026. The staged replay of the current version repeats the release at 10:15 and the claim at 10:20, and the tests repeat the 48-hour deadline.

## Earlier results

Each line describes its own version. The checks were run with assistance under the team lead, except the T-19 walkthrough.

| Date (2026) | Version | Automated tests | Other checks |
| --- | --- | --- | --- |
| 6 December | PR #2 | 33 passed | Clean Windows setup, migrations and repeated seeds |
| 16–17 December | `ad8d804` | 106 passed, twice | Independent T-19 walkthrough of FR-01 to FR-06 by Gagan on a second Windows computer, accepted with limits |
| 19 December | `217de39` | 128 passed | 21 page and JSON comparisons |
| 21 December | `d710131` | 143 passed | FR-01 to FR-06, 23 page and JSON comparisons, competing requests, saved data |
| 22 December | `a59598f` | 218 passed | FR-01 to FR-11, 29 page and JSON comparisons |
| 23 December | `d9193de` | 219 passed | FR-01 to FR-11 from the extracted source ZIP, 30 page and JSON comparisons, six room block races |
| 24 December | `5268599` | 231 passed | All 13 findings of a quality audit corrected; FR-01 to FR-11 from the extracted source ZIP |
| 24 December | PR #44 | 237 of 238 passed | New interface at four widths. The failure was a Windows path fault in the test, since corrected |
| 24 December | `7e1e02d` | 353 of 354 passed | First membership and shop checks, with the same known failure |
