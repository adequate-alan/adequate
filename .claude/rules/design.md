---
paths:
  - "index.html"
  - "legal.html"
  - "**/*.css"
---

# UI changes

Before changing the interface, read `DESIGN.md` (tokens, motion standard, checklist exceptions and the six-step design workflow) and the matching `docs/claude/10-features/` file. For anything that moves (transitions, animations, toasts, swipes, drag), also read `DESIGN.md` → "Ten motion patterns" and `docs/claude/design-knowledge.md` §4a, or run the `motion-patterns` skill. For the rendered page, use the `ui-checklist` skill; its `references/passes.md` has the audit, critique, clarify, adapt and polish passes. Review the changed files by following `.claude/skills/ui-lint/SKILL.md` directly (`/ui-lint` itself is manual: only Alan runs it), and attach before/after screenshots to the PR.
