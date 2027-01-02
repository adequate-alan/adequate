---
name: motion-patterns
description: Use before adding or changing any motion in Adequate (transitions, animations, toasts, swipes, drag, counters, theme switch), to reuse the ten approved motion patterns and their guardrails and tests.
---

# Motion patterns (Adequate)

Alan approved ten motion patterns on Dec 18, 2026. This skill is the checklist for reusing them; the rules themselves live in the repo docs, not here.

1. Read `DESIGN.md` → "Motion and interaction standard", "Motion guideline for contributors" and "Ten motion patterns" (the table says where each pattern lives, its trigger and its code), then `docs/claude/design-knowledge.md` §4a (when to reuse each one, the guardrails, the decisions and the triggers).
2. Pick the existing pattern that fits before writing new motion: `fbBtn` / `fbSet` (outcome + drawn check), `toast` / `toastAct` (stacked messages, Undo), `numRoll` (odometer figures, never table cells), `tcCollapse` (removal: state first, inert copy, rows below slide), the trade-row swipe (touch shortcut for a visible button), `verdictDecode` (a one-off computed verdict only), `sortMotion` (explicit sorts and the editor drop), `tfDepthPaint` (forward / recede on an opened card), the theme wipe in `setTheme`. Reuse the motion tokens in `:root` (`--dur-*`, `--ease-*`); add none without a reason recorded in `DESIGN.md`.
   Since Jan 2, 2027 also read `DESIGN.md` → "Motion system pass": hover rules go inside `@media (hover: hover) and (pointer: fine)`, short timings use `--dur-hover` / `--dur-ctl` / `--dur-state`, a surface that takes focus opens at full opacity and only moves, and the "left out on purpose" table lists what not to re-propose (`tests/motion_system_check.py`).
3. Hold the guardrails: the state, data, ARIA and focus change in the same task; motion is transform / opacity (or a mask or stroke on an inert, aria-hidden copy); the latest input cancels and retargets; reduced motion shows the final state; success animates only after a real success; nothing autoplays; nothing destructive happens without a tap, and Undo follows; no new dependencies. If no safe fit exists, say so instead of adding a decorative or destructive control.
4. Check that it can be interrupted and dragged (ideas from Emil Kowalski's skills, pinned in `.claude/skills/ui-checklist/references/sources.md`):
   - Say what the motion is for: feedback, showing a state, or showing where something went. If it has no purpose, or the action is repeated constantly or comes from a keyboard shortcut, leave it out.
   - Interrupt it at about 30% and 70%, reverse it, repeat it five times in a second, and press Escape halfway. Sample `transform` and `opacity` each frame: it turns around from where it is drawn, the last input wins, and no click is lost. A closing layer stops catching clicks at once.
   - Dragging: the item follows the pointer 1:1 with no transition on it. It survives leaving the row, ignores a second finger, and cleans up on `pointercancel`, Escape and lost focus. Nothing is written until the drop, and a cancelled drag changes nothing. Buttons do the same job.
   - Speed: set `transform` on the moving element, not through a variable on its parent. Add `will-change` only for a problem you measured.
5. Test: extend `tests/motion_patterns_check.py` (final state at once, aria-hidden copies, rapid repeats and reversals, reduced motion, touch via CDP touch events, keyboard, 320 / 390 / desktop, both themes, failure paths). Record frames to show the effect is perceptible. State emulation and real iPhone Safari separately.
6. Keep the private references private: `transitions.mp4`, `Frames.jpg` and `Start-here.md` are in the project's Library only. Never commit, publish or link them.
7. When a pattern's placement or rule changes, update the `DESIGN.md` table, `design-knowledge.md` §4a and the feature file in `docs/claude/10-features/` in the same commit.
