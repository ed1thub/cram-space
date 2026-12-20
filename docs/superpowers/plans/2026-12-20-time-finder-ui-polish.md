# Time Finder Frontend Polish Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Polish the approved Time Finder student and staff UI with authentic ReUI visual primitives, clearer information hierarchy and responsive, restrained feedback.

**Architecture:** Install ReUI's Frame, Badge and Alert components in a small build-only frontend source directory. Render their static markup into reusable Django template partials and compile only necessary Tailwind utilities. Commit the generated partials and stylesheet with their locked build source; retain existing Django forms, controls, endpoints and server-derived state.

**Tech Stack:** Django 5.2, SQLite, HTML templates, CSS, existing vanilla countdown JavaScript, build-only Node 22+, React DOM static renderer, Tailwind CSS v4, ReUI `base-nova` registry.

**Spec:** `docs/superpowers/specs/2026-12-20-time-finder-ui-polish.md`

## Global Constraints

- Preserve all existing booking and staff policy, fields, routes, authentication, allocation privacy, database history and local Docker handoff. No model or migration changes.
- Use actual free ReUI components and existing Cram Space crimson palette. Keep Familjen Grotesk, image-free design and native control semantics. No React browser bundle or external runtime assets.
- Build generates trusted Django markup from installed components with explicit text placeholders that Django autoescapes. CSS uses the ReUI theme variables, only generated utilities, and no global preflight/reset. Track generated assets, source and lockfile; keep node_modules and environment files out of Git.
- Keep native keyboard and touch functionality, focus-visible states and reduced-motion support. Do not animate the page load, schedule rows, or keyboard navigation. Use a short color transition and subtle pointer press feedback on custom controls. ReUI owns its installed appearance and motion.
- Verify 320, 390, 768 and 1440 px, real empty/invalid states and the existing end-to-end behavior. No fabricated data.

## Review Focus

- Dynamic labels and user-entered release reasons must remain HTML-escaped when rendered in ReUI components (Task 1).
- Generated assets must load with local Docker and native Python, and forms must still work with JavaScript disabled (Tasks 1 and 2).
- Duplicate or stale confirmation, including competing claims, must preserve token/CSRF, eligible room allocation and original end (Tasks 2 and 4).
- Invalid or empty search, category fallback, selected room, overdue queue and slot controls must remain accurate when filters change (Tasks 2 and 3).
- At 320 px and with keyboard/reduced motion, controls must remain reachable and status must remain legible; countdown expiry updates the real badge (Tasks 3 and 4).

## File map

| Path | Responsibility |
| --- | --- |
| `frontend/package.json`, `package-lock.json`, `components.json`, `tsconfig.json` | Locked build-only registry and scripts |
| `frontend/src/components/reui/{frame,badge,alert}.tsx`, required registry dependencies and license | Installed, unmodified ReUI primitives |
| `frontend/src/render-components.tsx`, `frontend/src/reui.css` | Deterministic server-template generation and semantic theme build |
| `templates/components/reui/{badge,alert,frame_start,frame_end}.html`, `static/timefinder/reui.css` | Generated, checked-in runtime assets |
| `templates/base.html`, `static/timefinder/timefinder.css` | Common layout, theme, native control interaction and breakpoints |
| `templates/rooms/{search,offer_action,staff_schedule,staff_form}.html` | Search, filters, staff workspace and controls |
| `templates/bookings/{confirm_type,detail,history,history_record,reservation_unavailable,staff_release}.html` | Booking flows, status and feedback |
| `templates/accounts/{login,student_dashboard}.html`, `static/bookings/countdown.js` | Other entry screens and expiry status |
| `bookings/test_ui_polish.py`, `README.md`, `.gitignore`, `.github/workflows/django-baseline.yml`, `PROJECT_CONTEXT.md` | Escaping/component regression, rebuild instructions, frontend reproducibility, handoff |

### Task 1: Build and integrate static ReUI primitives

**Files:** `frontend/`, `templates/components/reui/`, `static/timefinder/reui.css`, `templates/base.html`, `.gitignore`, `bookings/test_ui_polish.py`, `README.md`, `.github/workflows/django-baseline.yml`.

**Interfaces:** `badge.html` accepts `state` and `label`, emits `.availability` plus `data-status`, semantic light Badge variants (`available/checked_in/checked-in/completed → success-light`, `reserved → warning-light`, `overdue/missed/missed-check-in → destructive-light`, `released → info-light`, other → outline). `alert.html` accepts `tone` (`success`, `warning`, `destructive`, `default`) and escaped `message`, with success/nonurgent `role=status` and error/warning `role=alert`. `frame_start.html` and `frame_end.html` pair the exact rendered Frame/FramePanel markup. The generated files are included by regular Django templates.

- [x] Write `test_reui_badge_variants_escape_labels` and `test_reui_alert_escapes_messages` in `bookings/test_ui_polish.py` using `SimpleTestCase` and `render_to_string`. Assert `data-status="reserved"`, semantic warning-light classes and `&lt;script&gt;`, never literal injected script. Assert success/status and error/alert roles, and escaped content. Add a test that both paired Frame partials render and contain installed `data-slot` attributes after checking actual registry markup.
- [x] Run `python manage.py test bookings.test_ui_polish -v 2` in clean Docker. Expect missing-partial failures before implementation.
- [x] Initialize the minimal npm source folder with `base-nova` and registry `@reui: https://reui.io/r/{style}/{name}.json`; use the verified shadcn CLI installs `npx shadcn@latest add @reui/frame @reui/badge @reui/alert --yes`. Preserve the actual registry component files and their license. Install only dependencies required to render and compile these components. Use React DOM `renderToStaticMarkup` in `render-components.tsx` with unique literal markers for label, state, message and Frame body; replace only known markers with Django template syntax. Output the four partials deterministically. Use a static list of state variants and explicit role props; no user text enters the Node build. Tailwind `theme.css` and `utilities.css` only, explicit source scanning for registry files and generated markup, palette mapped to existing crimson/surface/foreground tokens. Import generated CSS in `base.html` and keep the existing app CSS responsible for layout. Add `npm run build:reui`, document rebuild, ignore node_modules, and add CI check `npm ci --prefix frontend && npm run build:reui --prefix frontend && git diff --exit-code -- templates/components/reui static/timefinder/reui.css`.
- [x] Verify the targeted test passes and a second build produces identical generated files. Open the Docker app without Node installed and confirm generated resources return 200. Test ReUI component usage via registry's validate/audit tools.
- [x] Commit the build-only component integration.

### Task 2: Refine the student and booking flow

**Files:** `templates/rooms/search.html`, `templates/rooms/offer_action.html`, `templates/bookings/{confirm_type,detail,history,history_record,reservation_unavailable}.html`, `templates/accounts/{login,student_dashboard}.html`, `templates/base.html`, `static/timefinder/timefinder.css`, `static/bookings/countdown.js`.

**Interfaces:** Existing form query names `campus`, `date`, `party_size`, `start_hour`, `room_type`, `action` and POST `confirmation_token` preserved, as are `{% csrf_token %}`, assigned-room and countdown data attributes, `.offer-action` and `.offer-count` parity selectors.

- [x] Record baseline desktop and mobile screenshots from verified `1e7d62a`. Review the existing six-workflow and 21-parity browser scripts. Add one browser assertion for same booking on two confirmation POSTs and a native JavaScript-disabled successful reserve/cancel path; assert the pre-confirmation DOM contains no `ML-` or `SL-` room codes.
- [x] Refine `timefinder.css` and actual page markup. Use the ReUI Frame around results and summary surfaces, Badge for lifecycle state and Alert for actionable validation/confirmation feedback. Keep the search sidebar compact, tighten redundant summary text, make time/count and room-type labels visually stronger, and make offered actions easier to scan. Use the same visual hierarchy in sign-in, student dashboard and booking flows. Keep a single primary action per confirmation, preserve all form and action names, and use semantic HTML. Update countdown selectors only if necessary to keep `Completed`, `data-status` and the correct success badge after expiry.
- [x] Run `python manage.py test bookings rooms accounts -v 2`; expect all applicable tests passing. Replay search filters, category counts, validation, empty results, confirmation, cancellation, retry and check-in/claim using current data. Verify no-JS reserve/cancel and screenshot 320/390/768/1440 px. No change to the JSON response.
- [x] Commit student/booking polish.

### Task 3: Refine the staff operational workspace

**Files:** `templates/rooms/staff_schedule.html`, `templates/rooms/staff_form.html`, `templates/bookings/staff_release.html`, `static/timefinder/timefinder.css`.

**Interfaces:** Existing campus/date form, `category` and `room` navigation, `slot-<pk>` log anchors, release/detail links, `action=block|reopen`, all form names and protected routes. Use the same generated partials from Task 1.

- [x] Extend browser checks for all three categories, both campus selectors, overdue queue, 0/positive counts, room log labels, available/blocked/reserved/current/released states and native form actions. Assert a reserved slot has no block action, and 320/390/768/1440 px controls and table fit.
- [x] Polish the four factual metric totals, selected category and room navigation, overdue queue and daily log. Use compact Frame surfaces, actual state Badges and inline Alerts with the semantic variants. Keep a single actionable no-show row button, readable row alignment, clear current slot and mobile order. Apply the same system to staff forms and release audit, with visible errors and field focus. Keep navigation/keyboard actions instant and hover transitions fine-pointer gated.
- [x] Run `python manage.py test rooms.test_staff_schedule bookings.test_staff_release -v 2` and replay keyboard room selection, staff add/edit form, slot creation, invalid time, block/reopen, no-show review and release audit. Confirm student requests to staff remain 403 and staff/signed-out requests to Student JSON remain 403.
- [x] Commit staff UI polish.

### Task 4: End-to-end visual, interaction and regression verification

**Files:** `PROJECT_CONTEXT.md`, `docs/VERIFICATION_STATUS.md`; existing tests and local evidence outside Git.

- [x] Inspect `git diff` and verify generated asset determinism, no stale selectors, no remote assets, no model/route/API changes, and preserved CSS focus, native keyboard control order and reduced-motion behavior. Check ReUI audit checklist, actual component variants and no full page animations. Use the Animate/Emil checklist: only explicit properties, short hover/press durations, no transform motion on keyboard or reduced motion.
- [x] Build Docker and run `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `python manage.py migrate --noinput`, `python manage.py seed_rooms` twice and `python manage.py test --noinput -v 2`. Expect 40 rooms, 2520 slots, zero duplicate seed rows, existing 135 tests plus new template regressions passing.
- [x] Replay all six real workflows and 21 browser/JSON comparisons including two duplicate confirmation posts, concurrent competing claims, release audit/original end, ownership, logout and SQLite integrity. Verify native-JS-off path and live expiry, keyboard use, mobile controls, visual screenshots and reduced-motion preference. Inspect images at desktop and mobile scale, fix concrete defects and rerun affected checks plus the full suite.
- [x] Update `PROJECT_CONTEXT.md` and `docs/VERIFICATION_STATUS.md` with observed results, link local screenshots/test logs in the coursework evidence space, commit and open one reviewed PR for user merge. Monitor CI and prepare concise approval comment.

## Execution record

Completed on 20 December 2026. The two UI tasks share one cohesive stylesheet and were committed together after the complete browser and Django regression. The final 138-test run, 21 browser/JSON comparisons, five responsive widths, no-JavaScript booking, pointer/keyboard/reduced-motion checks and contention replay passed. The independent review's keyboard-summary transition observation was corrected. GitHub CI and approval are tracked on the pull request.
