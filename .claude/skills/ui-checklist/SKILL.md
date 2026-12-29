---
name: ui-checklist
description: Use before and after changing any Adequate screen, dialog, list, form or shared component, or when asked to audit, critique, clarify, adapt or polish one, to check the rendered result against the 18 UI rules.
---

# UI checklist

A check of the rendered page. `ui-lint` reads code and runs only when asked; `motion-patterns` covers motion. Don't repeat them here.

For an audit, critique, copy, phone or polish pass, or when a change touches forms, touch, keyboard use, loading or saved state, also read `references/passes.md`. It holds the stress cases and the evidence format. Credits are in `references/sources.md`.

1. Read `DESIGN.md` (including "UI checklist exceptions") and `docs/claude/design-knowledge.md`. They win over this list.
2. Scope: only the screens the task touches. This is not a redesign or a site-wide audit.
3. Capture before: 320, 360, 375, 390 and 1440px, light and dark, real fonts, synthetic league.
4. Check each item:
   1. Text is left-aligned; numbers are right-aligned or in columns.
   2. Icons come from the shared set (`ICON`).
   3. Content is real, or marked `[NEED: ...]`.
   4. Meaning survives grayscale.
   5. Titles are one line and static.
   6. Labels are short and still clear.
   7. Spacing uses the `--sp-*` scale (table rows keep their density).
   8. No bordered box inside a bordered box.
   9. 40-character names stay inside their space, move no control, and can be opened in full.
   10. Text sits on a solid background.
   11. Cards and overlays use the shared pattern.
   12. Player photos share one crop.
   13. The browser theme color matches the page.
   14. With the keyboard open, the field and the main action stay visible; pinch zoom works.
   15. Settings are in groups of three to five, with destructive actions apart.
   16. Dates are readable.
   17. Press, disabled and loading states exist.
   18. The app icon reads at 60px.
5. Measure only visible elements. Skip `[hidden]` and `content-visibility` panels, or the Rankings board skews every count.
6. Keep dense tables, number alignment, position colors, logos, focus rings and reduced motion.
7. Score each item Pass, Partial, Fail, N/A or Unverified, and list what was skipped. Repeat step 3 and compare.
8. Run `tests/ui_consistency_check.py`, `tests/phone_value_fit_check.py` and, for the player drawer, `tests/player_details_fit_check.py`. Real iPhone Safari stays Unverified until a person checks it.
