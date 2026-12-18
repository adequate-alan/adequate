---
name: motion-patterns
description: Use before adding or changing any motion in Adequate (transitions, animations, toasts, swipes, drag, counters, theme switch), to reuse the ten approved motion patterns and their guardrails and tests.
---

# Motion patterns (Adequate)

Alan approved ten motion patterns on Dec 18, 2026. This skill is the checklist for reusing them; the rules themselves live in the repo docs, not here.

1. Read `DESIGN.md` → "Motion and interaction standard", "Motion guideline for contributors" and "Ten motion patterns" (the table says where each pattern lives, its trigger and its code), then `docs/claude/design-knowledge.md` §4a (when to reuse each one, the guardrails, the decisions and the triggers).
2. Pick the existing pattern that fits before writing new motion: `fbBtn` / `fbSet` (outcome + drawn check), `toast` / `toastAct` (stacked messages, Undo), `numRoll` (odometer figures, never table cells), `tcCollapse` (removal: state first, inert copy, rows below slide), the trade-row swipe (touch shortcut for a visible button), `verdictDecode` (a one-off computed verdict only), `sortMotion` (explicit sorts and the editor drop), `tfDepthPaint` (forward / recede on an opened card), the theme wipe in `setTheme`. Reuse the motion tokens in `:root` (`--dur-*`, `--ease-*`); add none without a reason recorded in `DESIGN.md`.
3. Hold the guardrails: the state, data, ARIA and focus change in the same task; motion is transform / opacity (or a mask or stroke on an inert, aria-hidden copy); the latest input cancels and retargets; reduced motion shows the final state; success animates only after a real success; nothing autoplays; nothing destructive happens without a tap, and Undo follows; no new dependencies. If no safe fit exists, say so instead of adding a decorative or destructive control.
4. Test: extend `tests/motion_patterns_check.py` (final state at once, aria-hidden copies, rapid repeats and reversals, reduced motion, touch via CDP touch events, keyboard, 320 / 390 / desktop, both themes, failure paths). Record frames to show the effect is perceptible. State emulation and real iPhone Safari separately.
5. Keep the private references private: `transitions.mp4`, `Frames.jpg` and `Start-here.md` are in the project's Library only. Never commit, publish or link them.
6. When a pattern's placement or rule changes, update the `DESIGN.md` table, `design-knowledge.md` §4a and the feature file in `docs/claude/10-features/` in the same commit.
