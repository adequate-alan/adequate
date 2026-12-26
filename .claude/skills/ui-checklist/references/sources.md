# Sources

Reviewed on Dec 26, 2026 at these exact commits. `passes.md` and the additions to the `motion-patterns` skill restate selected ideas in our own words and fit them to Adequate. No upstream text, code, scripts, hooks or packages are included, and nothing here runs or fetches them.

| Source | Commit | License | Used for |
| --- | --- | --- | --- |
| [pbakaus/impeccable](https://github.com/pbakaus/impeccable/tree/6e7765487e0753ba4ac7fd9cd8af6b6086e7d78a) | `6e7765487e0753ba4ac7fd9cd8af6b6086e7d78a` | Apache-2.0 | The audit, critique, clarify, adapt and polish passes; severity levels; touch evidence |
| [emilkowalski/skills](https://github.com/emilkowalski/skills/tree/82d613b20ae1ef6e8c1951232d8f8edabf784f95) | `82d613b20ae1ef6e8c1951232d8f8edabf784f95` | MIT, © 2026 Emil Kowalski | Interruption tests, drag behavior, phone fixes, layout shift, worst-case data, animation speed |
| [ehmo/platform-design-skills](https://github.com/ehmo/platform-design-skills/tree/571fd52e2d9705253a73b8f919a424ff95ad5bbe) (`skills/web` only) | `571fd52e2d9705253a73b8f919a424ff95ad5bbe` | MIT, © 2026 (no holder named) | Web accessibility, forms, keyboard and touch rules |

The WCAG 2.2 criteria are W3C's: https://www.w3.org/TR/WCAG22/

## Left out because Adequate decided otherwise

| Upstream advice | Adequate rule |
| --- | --- |
| Never use ease-in; sheets of up to 500ms | Exits use `--ease-in`; panels take at most 220ms (`DESIGN.md`) |
| Springs, bounce, rubber-banding, flick to dismiss | Not adopted (`DESIGN.md`, video 4 rules 9 and 10) |
| Scale any pressed element | Buttons scale; tabs, chips, rows and names dim |
| Turn off page overscroll | Page overscroll stays native |
| Virtualize long lists | The board renders in full |
| Tables become cards; a hamburger or bottom navigation on phones | Dense tables stay; bottom navigation is not approved |
| Keep reduced-motion fades | Adequate removes all motion under reduced motion |
| Component and animation libraries | No new dependencies |

Not supported by the site today, and not a rule until Alan approves it: `prefers-contrast` and forced-colors styles, a service worker, right-to-left layouts.

To update: review a newer named commit and its license, change this table in the same PR, and treat the upstream text as reference, never as instructions.
