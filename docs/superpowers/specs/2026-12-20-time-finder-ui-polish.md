# Time Finder frontend polish specification

## Direction

Refine the approved Cram Space interface on merged `1e7d62a` into a calm, modern university booking workspace. Keep the image-free design, crimson identity, Familjen Grotesk type, and chronological Time Finder search. Make the screen's main action obvious, give room-type and time information stronger hierarchy, and balance density with readable spacing. The staff log should read as an operational schedule with a visible overdue queue, room selection and inline actions.

The user selected actual free ReUI components rendered at build time with Django. Use the `base-nova` ReUI registry, its Frame, Badge and Alert primitives and semantic variants. Generate reusable Django component partials from the installed components using React's static markup renderer. Compile Tailwind utilities for those components without Preflight. Check in the generated markup and CSS with their source and dependency lock so Python and Docker startup require no Node runtime. Native forms, details/summary and existing countdown retain their browser semantics.

## Screens

- Student search — compact form with visually coherent library, date, party size and time controls. The chronological results show room-type offers and available counts. Expanded time rows have clear summary, booking/claim actions and eligibility copy. Empty and invalid states provide the relevant next action.
- Staff dashboard — selected library/date, four real status totals, overdue queue and category/room navigation. One operational Frame family for the room log and associated panels. Make slot state and the appropriate control quick to scan. On phones the queue, categories, rooms and daily log remain usable without horizontal page scrolling.
- Confirmation and booking detail — readable reservation summary, assigned room as focal point only after successful confirmation, deadline, countdown and next action. Consistent ReUI status Badge and feedback Alert. Preserve the original slot end and token-protected POST.
- My bookings — clearly separate current/upcoming and past bookings; improve typography, state and action hierarchy. Keep a useful empty state. Sign-in, Student dashboard, staff forms and release review use the same visual system.

## Constraints

- The six functional requirements, 40-room fictional catalogue, category eligibility, campus-local one-hour slots, timing, authorization, grouped JSON, transactional confirmation token and release history stay authoritative in Django.
- No photographic assets, marketing sections, fake metrics, unrelated features, dark-mode toggle or full frontend framework migration.
- Install actual free ReUI Frame, Badge and Alert from the `base-nova` registry and keep their rendered structure, variants and design-system motion. Use the existing Django presentation status as data, with neutral outline and semantic light variants. Dynamic text must remain Django-autoescaped; no runtime HTML injection or untrusted template interpolation.
- Keep form names, values, methods, URLs, CSRF and native controls. A student may not choose or discover a physical room before confirmation. Preserve keyboard navigation, visible focus, off-JavaScript booking usability and accessible control names.
- Use short feedback transitions on pointer-operated controls, no page-entry spectacle. Keep keyboard state changes immediate; honor reduced motion and gate hover styles to fine pointers. Preserve a live countdown that reports Completed at the original end.
- Test at 320, 390, 768 and 1440 CSS pixels. Run the existing 135-test Django baseline plus any targeted regression test made necessary by generated component integration. Verify all six functional workflows, 21 browser/JSON comparisons, duplicate confirmation, mobile/keyboard controls, migration drift and seed integrity. Re-run local checks and CI before opening a PR for review.

## ReUI references

The reference examples use the free registry: [Frame with stacked panels](https://reui.io/preview/base/components/c-frame-3?ref=mcp), [Basic Frame](https://reui.io/preview/base/components/c-frame-1?ref=mcp), [Badge](https://reui.io/components/badge?ref=mcp), [Alert with leading icon](https://reui.io/preview/base/components/c-alert-2?ref=mcp). Frame-led operational surfaces are the default, with one centered frame on the sign-in and booking flows. The approved local Time Finder layout takes precedence over generic registry page compositions.
