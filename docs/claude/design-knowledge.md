# Design knowledge: Adequate

Read this with `DESIGN.md` before any UI work. `DESIGN.md` holds the established look, tokens and motion standard; this file adds Alan's standing design preferences, the open recommendations, and lessons that aren't written there yet. It doesn't repeat `DESIGN.md`. Where the two differ, `DESIGN.md` is the established rule until Alan approves a change; then the change goes into `DESIGN.md`.

Source: the design knowledge base Alan built in his portfolio project (five files, Dec 8, 2026: principles, UI patterns, QA, references, project handoff), reconciled against this repo on Dec 8 with Alan's corrections. Only the Adequate parts are kept. The portfolio and Draft Assistant share principles with Adequate, not a look: never move Adequate toward their styling.

**Labels.** **RULE**: established, in `DESIGN.md` or merged code. **PREF**: Alan's preference in his own words; follow it, and where it conflicts with a RULE, ask. **REC**: recommended, not built; offer it, don't build it without Alan's OK. **REJECTED**: don't propose again without a new reason.

## 1. What Adequate is

A fantasy football analytics platform for many league formats (redraft first, 1QB and Superflex, any scoring, from Sleeper, ESPN or Yahoo leagues), not a dynasty tool. See `PRODUCT.md`.

## 2. Alan's standing preferences (PREF, Dec 8, 2026)

- The existing design system is the starting point, not the ceiling. Challenge a rule when there is a real usability or design reason, as a recommendation with evidence, never silently.
- Preserve Adequate's identity and data-first design, every player photo, team logo, feature, analytic, valuation and scoring rule.
- No unnecessary animation, no performance regressions, no interaction delays. Fix real speed before adding perceived speed: animation never hides a slow action.
- Motion restraint is never a reason to drop useful feedback. "Instant" means the state changes at once, not that nothing tells you it did.
- **Buttons with an otherwise invisible outcome say what happened**: loading, success, unchanged, error and unavailable states, with semantic green (`--ok`) and brick (`--neg`), never the brand red. Approved as a rule on Dec 8: `DESIGN.md` → "Button feedback states".
- Don't copy the portfolio's styling (its neo-brutalist type, colors, borders and shadows are its own).

## 3. Cross-site principles not yet in DESIGN.md

These came out of the Dec 7 audits and fit Adequate's existing rules. Treat them as RULE for new work.

- Every interaction acknowledges what the user did. That doesn't always mean more animation: noticeable when you use it, not distracting when you look at it.
- A disabled control says why (prefer `aria-disabled` so the reason is reachable).
- Undo after the fact beats a confirmation dialog or hold-to-confirm.
- An empty state says what to do next in one line, with no illustration.
- Show each number once per view; repeating a metric weakens it.
- Check that an effect is perceptible at normal speed (record frames), not only that it exists: a 140ms pulse on another site was counted as shipped and nobody could see it.
- A global transition rule can freeze a page (another site's theme switch: 37,104 transitions, 3.3s freeze). Never transition `*`.
- `interpolate-size` animates `height: auto` only in Chromium; use `grid-template-rows: 0fr → 1fr` or the existing `grow` script.

## 4. Open recommendations (REC, not built, verified Dec 8 on main a31e93d)

From the Dec 7 microinteraction audit (claude.ai artifact `Jyd4ctue23NdJCREzERQsZ`, opens only for Alan). None is approved. Each would be its own small PR.

| # | Recommendation | State in the code today |
| --- | --- | --- |
| A1 | Explain disabled buttons | Trade Value "Find trades for this player" (`.tv-find`), Trade History "Analyze trade" with 4+ teams (`data-th-analyze`) and the drawer's "Add to trade" with no value (`data-pm-add`) are disabled with no reason. The drawer's "Find trades" already shows `.pp-hint`. |
| A2 | League refresh: spinner, then a check on the league chip | No `aria-busy` anywhere. "Refresh scores" (Matchups, Playoff Scenarios) only shows "Loading…" disabled, then returns with no success or unchanged state. |
| A3 | Trade Clear → "Trade cleared · Undo" | `#clear-btn` empties every side at once, no undo (Balance already has an Undo, `#bal-undo`). |
| A4 | Publish ends as "Published" on the button | Ends with a toast ("Published and confirmed…"). |
| A5 | Shake the Sleeper username on a failed lookup | `#sd-error` text only. `shakeEl` exists (Move to rank, sign-in). |
| A6 | Disconnect league → "Disconnected · Undo" for 8s | Toast "League disconnected." only. |
| A7 | Copy report confirms on the button | Toast "Report copied". |
| A8 | Flock "Discard draft" uses the click-twice guard | Discards at once (`data-mk-clear`). `discardLocal` has the guard. |
| A9 | Spinner in a league row while it connects | Not built. |
| S1 | Temporary labels hold about 1.5s, Undo over confirmation | The label part is now a rule (`DESIGN.md` → Button feedback states, Dec 8); Undo over confirmation is in section 3. No button uses it yet. |

Other offers: a 10px floor for small caps labels (38 declarations under 10px reported, not recounted; risky, offer only); theme icon crossfade with blur (O1); calculator total pulse after Balance (O3); swipe to close (video 4 rule 9; conflicts with inner scrolling on iOS).

## 5. Rejected for Adequate

A scrim or a close animation on the player drawer (Compare and swap flows depend on it staying open and closing instantly); stagger on rankings or tables; animated removals; the brand red for success; list virtualization; glows, gradients, glass; hold or slide to confirm; speed-dial menus; bouncy switches; a "favorite" pop; a button morphing into the drawer; squash, anticipation, arcs; rubber banding; scroll-triggered reveals, parallax, marquees, custom cursors, loaders, sound.

## 6. QA additions to DESIGN.md step 6

- Rapid repeated clicks (double toggles, open/close spam).
- Keyboard only: Tab order, Enter / Escape, focus returns to the trigger after a surface closes.
- Layout shift on first paint (CLS ~0.01; ~0.1 remains at 600–768px from the header's format chip).
- Local tests use Arial: Proxima Nova comes from Alan's Adobe Fonts kit. Say when a screenshot used the fallback.
- Check the Pages run before saying a change is live.

## 7. References

- Five short UI videos (interaction, visual precision, motion, ten animation rules, eleven microinteractions) known only from Alan's transcriptions. Video 1's tip 10 ("in the comments") was never seen: leave it unknown until the source is found.
- Product references: Linear, Stripe, Vercel, GitHub (via Awesome Design MD). Borrow principles, never the look.
- What shipped from them on Dec 7 (#159, #160, #162, #166, #167, #168, #170, #171) is recorded in `docs/claude/10-features/themes.md`.
