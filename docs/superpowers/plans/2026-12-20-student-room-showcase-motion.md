# Student Room Showcase and Motion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Turn the signed-in student landing page into an inviting editorial showcase of Pod, Squad and Max rooms and give the approved sign-in page responsive, restrained motion.

**Architecture:** Retain the student-only Django dashboard and the room-search and booking-history routes. Compose the showcase in the existing template with local assets and a scoped stylesheet. Introduce short CSS motion using the existing design tokens, with a reduced-motion fallback and immediate keyboard actions.

**Tech Stack:** Django 5.2, Django templates, existing Familjen Grotesk font, ReUI build-time components, CSS and local WebP room illustrations.

**Spec:** [Visual specification](#visual-specification) in this plan, based on Nur's attached bookable-spaces reference and [approved booking rules](../../BOOKING_RULES.md).

## Global Constraints

- Build on local revision `17e3c6a` of `sprint2/study-theme-focus-mode`.
- Keep the approved MIT-inspired crimson and rose palette, existing typography, and current sign-in layout.
- Student searches continue to use campus, date, party size and optional start time. The server assigns a room number after confirmation.
- Pod: 1–2 people. Squad: 3–4 people, or 1–2 only when all seven Pods are booked for that campus and hour. Max: 3–6 people; Squad appears first in search for parties of 3–4.
- Bookings use 9 AM–6 PM campus-local hours and one-hour slots, with the final regular start at 5 PM.
- Use original room-type illustrations with exactly 2, 4 and 6 visible seats. Label them as illustrations; use no room identifiers, invented availability, or unverified facilities.
- Native controls, links and authentication remain server-controlled. Provide meaningful text alternatives and visible keyboard focus.
- Use CSS transform and opacity for decorative entry effects, the existing `--ease-out` token, and the existing pointer-gated button feedback. Aim for 60 Hz smoothness on supported devices. Reduced-motion users receive immediate content with no spatial entry effects.
- Preserve the existing production security profile and original booking countdown. Focus Mode remains removed.
- Run the complete test suite and a separate production-profile check. Leave the final app running at `http://127.0.0.1:8003/` for Nur's review, and open a pull request after explicit acceptance.

## Visual specification

The current dashboard has a large burgundy welcome banner followed by a small action panel, leaving most of the screen unused. Use the attached bookable-spaces reference's asymmetric editorial composition so the three room categories become the first meaningful content after sign-in.

### Desktop

Use the existing `1248px` page frame. Set up an approximate 28/72 split with a generous 30–36px gutter and a rose page surface.

- Left column: large heading **Find your study space.**, followed by **Solo revision, a quick meeting or a group project — choose a time that works for you.** Primary crimson **Find study times** button and secondary **My bookings** link. Below, the useful campus and booking-hours information.
- Right gallery: lead with Pod as a horizontal featured article, with a large illustration on the left and text on the right. Two balanced vertical articles for Squad and Max sit below. Use white surfaces, editorial cropping, understated borders and real text hierarchy. Aim to reveal all three categories in the opening viewport at 1440 × 900.
- On each article show the name, capacity, use case and the applicable policy where necessary. The articles are informational. The single search action takes the student to the existing requirements-based room finder.

| Room | Gallery heading and capacity | Supporting copy | Visual direction |
| --- | --- | --- | --- |
| Pod | Pod · 1–2 people | Solo study, online meetings and one-to-one sessions. | A small two-seat study table, visually focused on an individual or pair. |
| Squad | Squad · 3–4 people | Group assignments and small-team discussions. Parties of 1–2 may book only when all seven Pods are booked for the selected library and time. | Four seats around a shared study table. |
| Max | Max · 3–6 people | Larger group projects and exam preparation. Squad is shown first in search for groups of 3–4. | Six seats around a larger collaborative study table. |

### Original room visuals

Create a coherent set of editorial architectural illustrations (stylised interiors or cutaways rather than claims about an actual campus room). Use quiet burgundy accents, warm neutral materials, clean proportions and matching camera perspective. The illustrations communicate relative scale and seats, matching the approved catalogue. Show a short accessible gallery caption **Room type illustrations**. Use the reference for composition, with Cram Space's own artwork and identity.

Store the assets as optimised, local WebP files in `static/timefinder/room-types/`, keeping the complete seating arrangement within safe crops. Aim for no more than 180 KB per visual and record the actual measured sizes. Provide descriptive alt text, intrinsic dimensions, and retain the text-led experience when assets fail to load.

### Tablet and mobile

At around 1000px, recompose the introduction above the gallery; the Pod remains wide when there is enough room. Below 650px, stack the intro and all three articles in natural reading order (Pod, Squad, Max). Illustrations appear above article copy on narrow phones. Ensure the main search action is easy to reach immediately, generous 44px controls, and no lateral overflow at 320px and 390px.

### Motion

Treat the sign-in illustration and dashboard art as occasional entry moments. Their purpose is spatial consistency and a subtle sense of arrival. Keep text, sign-in form fields, results, booking timer and all keyboard interactions instantly usable.

| Moment | Implementation |
| --- | --- |
| Sign-in illustration | One CSS entrance, 240ms, existing strong ease-out, opacity from .85 and translateY from 6px. |
| Dashboard room illustrations | One subtle entry, 220ms, same curve, 0/40/80ms stagger ordered Pod, Squad, Max. |
| Existing button hover/press | Continue pointer-gated 150ms hover and 120ms press transitions using the existing transform easing. |
| Reduced motion | Decorative entries appear immediately. Keyboard focus and meaningful state feedback are immediate. |

Use compositor-friendly opacity and transform, no repeated decorative loops or animation libraries. The gallery articles themselves remain stable as students read them. Inspect the animation in the actual browser and record the observed 60 Hz/16.7ms-frame target or any measured limitation, rather than promising a fixed frame rate on every device.

### Reference connections

- The attached bookable-spaces screenshot provides the editorial split, larger featured item and supporting tiles.
- [RMIT study rooms](https://www.rmit.edu.au/library/about-and-contacts/computers-and-study-spaces/study-rooms) connects the room-finding journey to student projects, discussion and online classes.
- [University of Melbourne room booking](https://library.unimelb.edu.au/services/book-a-room-or-computer) demonstrates direct entry points by resource category.
- [Monash Library study spaces](https://www.monash.edu/library/libraries/study-spaces) differentiates quiet study and collaborative uses.

## Review Focus

- A student arriving without reservations must see all three categories and a working search action.
- Room illustrations must show the correct number of seats and clearly communicate that the visuals explain room types.
- A group of 1–2 or 3–4 must still encounter the established room eligibility rules on search and confirmation.
- A narrow screen, large text setting or image failure must preserve readable capacity, copy and navigation.
- Reduced motion, keyboard navigation and failed login attempts must keep content available without motion-related delay or loss of focus.

---

## Task 1: Student room gallery and editorial layout

**Files:**
- Modify: `templates/accounts/student_dashboard.html`
- Modify: `static/timefinder/timefinder.css`
- Create: `static/timefinder/room-types/pod.webp`, `static/timefinder/room-types/squad.webp`, `static/timefinder/room-types/max.webp`
- Test: `accounts/tests.py`

**Interfaces:**
- Consumes: `student_dashboard` in `accounts/views.py`, `rooms:search`, `bookings:history`; existing CSS tokens and font.
- Produces: `.student-showcase`, `.showcase-intro`, `.room-gallery`, `.room-feature`, `.room-visual`; semantic articles with `data-room-type="pod"`, `"squad"`, `"max"`.

- [x] **Step 1: Pin the student dashboard's new content.** Add `AuthenticationTests.test_student_dashboard_showcases_room_types` to the existing class. Force-login as `self.student` and GET `reverse("student_dashboard")`. Assert status 200, `Cache-Control` includes `no-store`, each `data-room-type` appears once, the exact three capacities appear, the seven-Pod fallback text appears, and both existing search/history hrefs are present. Assert no room identifier is displayed (the test account has no bookings). Existing access tests must still deny staff and unauthenticated users.

- [x] **Step 2: Verify the new test fails on the current dashboard.** In the local project container, run `python manage.py test accounts.tests.AuthenticationTests.test_student_dashboard_showcases_room_types -v 2`. Expected: FAIL because the existing page lacks the three articles.

- [x] **Step 3: Produce and inspect the three original illustrations.** Once visual direction is approved, render the interior illustrations with the exact seat counts. Export WebP assets with consistent light, perspective and colour grading. Inspect each full-frame and record dimensions/sizes before implementing HTML. Keep descriptive alt text and the gallery caption.

- [x] **Step 4: Replace the current dashboard welcome panel with the specified layout.** Use the existing Django routes and accessible native links, no change to dashboard view or URL configuration. Implement CSS grid with a lead horizontal Pod article, two supporting articles, and the responsive rules in the visual specification. Preserve existing application colours and booking-rule copy.

- [x] **Step 5: Verify the targeted tests and assets.** Rebuild the review container, run `python manage.py test accounts.tests.AuthenticationTests rooms.test_search.RoomSearchTests bookings.test_access.BookingAccessTests -v 2`. Expect PASS. Verify all three WebP files load from Django static paths and their seat counts match the text. Check image-disabled layout and keyboard access to both actions.

- [x] **Step 6: Record the independently working task in a local commit.**

```bash
git add templates/accounts/student_dashboard.html static/timefinder/timefinder.css static/timefinder/room-types accounts/tests.py
git commit -m "Showcase library study room types on student dashboard"
```

## Task 2: Purposeful motion and responsive refinement

**Files:**
- Modify: `static/timefinder/timefinder.css`
- Modify if needed: `templates/accounts/login.html`

**Interfaces:**
- Consumes: `.study-art`, `.room-visual`, the existing `--ease-out` token, existing `prefers-reduced-motion` and pointer media queries.
- Produces: entry animations for decorative artwork and the room visuals; no new view or JavaScript API.

- [x] **Step 1: Establish the observable baseline.** Inspect the live sign-in and gallery at normal and mobile widths. Verify that the focusable form controls and search actions are present before adding motion.

- [x] **Step 2: Implement the specified composited entries.** Add CSS keyframes with explicit transform/opacity, use `var(--ease-out)` for 240ms login and 220ms gallery entries, and apply the gallery's 40ms stagger. Preserve existing hover gating on actionable controls. Apply the reduced-motion override with no movement; ensure all visuals and text remain visible without scripting.

- [x] **Step 3: Feel-check real motion.** On the running local app, inspect the sign-in illustration and dashboard entrance at normal speed and in DevTools' animation inspection. Interact immediately with keyboard and pointer; failed login must remain usable. Check reduced-motion emulation and widths 1440, 1024, 768, 390 and 320. Check for layout shifts and dropped frames during entries and record what the available browser can measure. Fix clipped text, excessive entrance delay or awkward image crops.

- [x] **Step 4: Verify the unchanged functional paths.** Sign in as student and staff separately. Confirm student navigation to Time Finder and My bookings, correct room category search and existing booking countdown. Verify the staff dashboard and sign-out still work. Inspect the signed-out design on desktop and phone.

- [x] **Step 5: Complete the local motion task.** Commit using `git add static/timefinder/timefinder.css templates/accounts/login.html`, then `git commit -m "Polish study showcase and sign-in motion"` after checks.

## Task 3: Full verification and local handoff

**Files:**
- Modify: `PROJECT_CONTEXT.md`
- This plan: mark completed steps only after observed verification.

**Interfaces:**
- Consumes: the isolated Docker preview project `cram-space-study-theme-preview` on port 8003 and its existing local volume; the existing ReUI frontend build.
- Produces: a working preview, actual test results, and the local review branch awaiting approval.

- [x] **Step 1: Run static-component verification.** Run `npm run typecheck --prefix frontend`, `npm run build:reui --prefix frontend`, then `git diff --exit-code -- templates/components/reui static/timefinder/reui.css`. Expected: all exit 0.

- [x] **Step 2: Rebuild the isolated preview.** Set `CRAM_SPACE_T19_PORT=8003` and run `docker compose -p cram-space-study-theme-preview -f compose.t19.yaml up --build -d`. Preserve existing preview bookings and accounts.

- [x] **Step 3: Run complete Django verification.** In the running preview container, run `python manage.py check`, `python manage.py makemigrations --check --dry-run` and `python manage.py test -v 2`. Expected: zero system issues, no migration drift, all tests pass. Run `check --deploy` with the production settings and a disposable test hostname, generated secret and full HTTPS/HSTS policy. Expected: zero issues; never commit the temporary secret.

- [x] **Step 4: Review and refine rendered design.** Inspect the dashboard and login at desktop and phone widths. Run the design detector against the reachable local login, inspect the student view while signed in, and fix genuine layout, contrast and motion faults. Verify the exact room capacity visuals and the unchanged search flow.

- [x] **Step 5: Document observed results.** Update the existing study-theme section of `PROJECT_CONTEXT.md` with the approved showcase design, actual tests, browser widths, and available animation performance evidence. Commit only the completed development work and its plan, with `git diff --check` and a clean branch.

- [x] **Step 6: Local acceptance.** Leave the student dashboard and sign-in preview available on port 8003. Share the links and actual verification results with Nur. Proceed to a pull request after explicit approval.

### Observed verification

- 143 Django tests passed in 26.344 seconds; system, migration and production deployment checks passed with zero warnings. ReUI typecheck and reproducible build passed.
- Chromium verified desktop and phone, all five viewport widths, exact room type assets, image failure, keyboard navigation, failed sign-in, reduced motion, both roles and a four-person search. CSS animation events reported 240 ms and 220 ms durations; headless frame intervals were irregular, so sustained 60 fps remains unverified.
- Impeccable sign-in detector reported zero anti-patterns and an advisory for existing notebook stripes. Independent code review found no blocking issues.
- The running preview is available on port 8003. Nur's acceptance and any pull request are pending.
