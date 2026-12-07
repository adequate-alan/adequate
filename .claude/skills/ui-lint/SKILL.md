---
name: ui-lint
description: Check changed UI files against the pinned Vercel Web Interface Guidelines and report terse file:line findings. Run only when asked, as /ui-lint <files>.
disable-model-invocation: true
argument-hint: <file-or-pattern>
---

# UI lint

A code-level checklist pass for step 5 of the design workflow in `DESIGN.md`. It reads code, not the rendered page, so it complements the browser checks and never replaces them.

1. Read `references/command.md`: the Vercel Web Interface Guidelines, copied unchanged from `vercel-labs/web-interface-guidelines` at commit `434b7f91364665f2f733b310ec54809bf8f37937` (SHA-256 `d246b026f4f29b5823a9cc857f9edf3d2507002e055e32040cadeaf3b38e0234`, MIT, license beside it). Never fetch rules from the network.
2. Read only the files in `$ARGUMENTS`. With no argument, use the UI files changed on this branch: `git diff --name-only origin/main...HEAD`.
3. Check them against every rule, then drop any finding that the "UI checklist exceptions" section of `DESIGN.md` covers.
4. Output the guidelines' terse `file:line` format, grouped by file. Report only; change nothing unless asked.

To update the rules: fetch a newer `command.md` from that repo at a named commit, compare it with this copy, and update the commit and hash above in the same PR.
