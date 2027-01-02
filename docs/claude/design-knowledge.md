# Design knowledge: Adequate

Read this with `DESIGN.md` before any UI work. `DESIGN.md` holds the established look, tokens and motion standard; this file adds Alan's standing design preferences, the open recommendations, and lessons that aren't written there yet. It doesn't repeat `DESIGN.md`. Where the two differ, `DESIGN.md` is the established rule until Alan approves a change; then the change goes into `DESIGN.md`.

Source: the design knowledge base Alan built in his portfolio project (Dec 8, 2026; final revision 3: principles, UI patterns, QA, references, project handoff, changelog), reconciled against this repo on Dec 8 with Alan's corrections. Where the KB still says otherwise, this file wins: Adequate is not a dynasty tool, cards are 8px (not 10px), success has its own `--success` token at today's RB green value (Alan, Dec 8), and temporary labels may ease subtly. Only the Adequate parts are kept. The portfolio and Draft Assistant share principles with Adequate, not a look: never move Adequate toward their styling.

**Labels.** **RULE**: established, in `DESIGN.md` or merged code. **PREF**: Alan's preference in his own words; follow it, and where it conflicts with a RULE, ask. **REC**: recommended, not built; offer it, don't build it without Alan's OK. **REJECTED**: don't propose again without a new reason.

## 1. What Adequate is

A fantasy football analytics platform for many league formats (redraft first, 1QB and Superflex, any scoring, from Sleeper, ESPN or Yahoo leagues), not a dynasty tool. See `PRODUCT.md`.

## 2. Alan's standing preferences (PREF, Dec 8, 2026)

- The existing design system is the starting point, not the ceiling. Challenge a rule when there is a real usability or design reason, as a recommendation with evidence, never silently.
- Preserve Adequate's identity and data-first design, every player photo, team logo, feature, analytic, valuation and scoring rule.
- No unnecessary animation, no performance regressions, no interaction delays. Fix real speed before adding perceived speed: animation never hides a slow action.
- Motion restraint is never a reason to drop useful feedback. "Instant" means the state changes at once, not that nothing tells you it did.
- **Buttons with an otherwise invisible outcome say what happened**: loading, success, unchanged, error and unavailable states, with a green check (`--success`, today's RB green value) and brick (`--accent-secondary`), never the brand red. Approved as a rule on Dec 8: `DESIGN.md` → "Button feedback states".
- Don't copy the portfolio's styling (its neo-brutalist type, colors, borders and shadows are its own).
- Triage before changing a screen: heavily off, lightly off, or already good? A good screen gets two or three small, exact refinements at most, and is never changed just to be different (guidance, not a limit).
- **The site-wide design cycle is closed (Alan, Dec 9, 2026).** The Dec 8 UI/UX audit (40 findings) shipped in #193–#235. Don't start another site-wide audit or redesign: apply this file and `DESIGN.md` during feature work and fix concrete issues as they come up. Never give up readability, player imagery or analytical detail to hit a density target.
- External tools and their house rules never override Adequate's identity. Where a tool's rule conflicts with an approved decision, record the conflict instead of applying it.

## 3. Cross-site principles not yet in DESIGN.md

These came out of the Dec 7 audits and the Dec 8 round-2 tool review (approved by Alan) and fit Adequate's existing rules. Treat them as RULE for new work.

- Every interaction acknowledges what the user did. That doesn't always mean more animation: noticeable when you use it, not distracting when you look at it.
- A disabled control says why (prefer `aria-disabled` so the reason is reachable).
- Undo after the fact beats a confirmation dialog or hold-to-confirm.
- An empty state says what to do next in one line, with no illustration.
- Show each number once per view; repeating a metric weakens it.
- Check that an effect is perceptible at normal speed (record frames), not only that it exists: a 140ms pulse on another site was counted as shipped and nobody could see it.
- A global transition rule can freeze a page (another site's theme switch: 37,104 transitions, 3.3s freeze). Never transition `*`.
- Hit areas don't move: hover and press are tested against the control's resting shape, so nothing flickers under a still pointer (the .97 button press stays).
- Interaction states read apart, in tables too: hover, selection, keyboard focus, active sort column and highlighted values are each recognizable on their own and never rely on color alone.
- A button keeps its width and height through every feedback state (reserve the widest label; `fbBtn` stacks all labels in one grid cell).
- Zero unnecessary layout shift: loading, busy and placeholder states reserve the space of what they replace.
- Charts: one accent marks what matters most, the rest sits in neutral steps; semantic colors (gain / loss) and several meaningful series are allowed, one leading. One main chart is clearly the largest. A change says what it compares to ("+12% vs last week").
- Ambient loops sleep offscreen. Pointer-driven values (none on Adequate today) would use a spring; everything else stays on the motion tokens.
- `interpolate-size` animates `height: auto` only in Chromium; use `grid-template-rows: 0fr → 1fr` or the existing `grow` script.

## 4. Recommendations and their state (REC, updated Dec 9, 2026)

From the Dec 7 microinteraction audit (claude.ai artifact `Jyd4ctue23NdJCREzERQsZ`, opens only for Alan) and the Dec 8 tool review. All but F4 and X1 are built.

| # | Recommendation | State in the code today |
| --- | --- | --- |
| A1 | Explain disabled buttons | **Built Dec 8** (#208): the reason shows beside the disabled button. |
| A2 | League refresh: spinner, then a check on the league chip | **Built Dec 8** (#180–#183, `fbBtn` / `fbRun`): Refresh scores on Playoff Scenarios and Matchups, Update rosters on the league chip, Transactions refresh. See `10-features/league-hub.md`. |
| A3 | Trade Clear → "Trade cleared · Undo" | **Built Dec 8** (#210): Undo stays until a new trade starts, no timer. |
| A4 | Publish ends as "Published" on the button | **Built** (e92e7cc): success only after the confirmed publish. |
| A5 | Shake the Sleeper username on a failed lookup | **Built Dec 8** (#213): shake, select and refocus. |
| A6 | Disconnect league → "Disconnected · Undo" for 8s | **Built Dec 8** (#212). |
| A7 | Copy report confirms on the button | **Built** (9111d5d): success only after the clipboard write. |
| A8 | Flock "Discard draft" uses the click-twice guard | **Built Dec 8** (#215). |
| A9 | Spinner in a league row while it connects | **Built Dec 8** (#209): shown for the real load only. |
| S1 | Temporary labels, Undo over confirmation | The label part is a rule (`DESIGN.md` → Button feedback states) and the four refresh buttons use it (2 s, failure 4 s). Undo over confirmation is in section 3. |
| F4 | Failure reasons reachable on touch: the refresh buttons keep the reason only in `title`, which phones never show | Not built. |
| T1 | Tooltip delay starts on the first pointer movement over the trigger, so a row re-rendered under a still cursor (`patchRows`) opens no card; focus still opens at once, touch unchanged | **Built Dec 8** (#211). |
| X1 | Start Web Animations fade-ins at opacity 0.001, not 0 (photo fade) | Skipped by Alan (Dec 8). EXPERIMENT only, until Chromium, WebKit and Firefox testing shows a benefit. |

Other offers: a 10px floor for small caps labels (38 declarations under 10px reported, not recounted; risky, offer only); theme icon crossfade with blur (O1); calculator total pulse after Balance (O3); swipe to close (video 4 rule 9; conflicts with inner scrolling on iOS).

## 4a. Ten motion patterns (Alan, Dec 18, 2026)

**Read this before any UI or motion work, with `DESIGN.md` → "Ten motion patterns".** Alan sent a 46-second clip of ten transitions and asked for all ten wherever they fit Adequate (and, separately, Draft Assistant, which keeps its own look). Private references, never committed or published: `transitions.mp4` (the creator's clip), `Frames.jpg` (a frame sheet) and `Start-here.md` (his brief), in the project's Library. The rule, the placements and the tests are in `DESIGN.md`; this section is the reusable how-to.

- **Where each one lives:** 1 theme wipe (header toggle) · 2 odometer (trade totals, gap) · 3 text decode (verdict heading, first verdict only) · 4 drag lift and live reorder (editor rows; rows step aside live, empty slot, live numbers, Dec 19) · 5 portrait fan-out (Power Rankings stars) · 6 toast stack (every toast) · 7 swipe Remove (trade rows, touch) · 8 checkmark draw (every `fbBtn` success) · 9 offer depth (Trade Finder Details) · 10 remove collapse (trade rows).
- **When to reuse one:** a new committed outcome button gets `fbBtn` (and so the drawn check); a new message goes through `toast` / `toastAct` (and so the stack); a changing headline figure that is not in a table can use `numRoll`; a removable list item can reuse the `tcCollapse` shape (state first, inert copy, transform the rows below); a row action on touch can reuse the swipe shape only where a visible button already does the same thing. The decode is for one-off reveals of a computed verdict, never for data, names or anything typed.
- **Guardrails (Alan's brief):** state updates are immediate; presentation is subtle and cancellable; reduced motion shows the final state; success animates only after a real success; nothing autoplays; no accidental destructive swipe (a tap is required, Undo follows); no new dependencies; labels, rankings, focus, scroll position and phone behaviour are preserved. A pattern that has no safe fit is explained, never forced with a decorative or destructive control.
- **Decisions made with it (Dec 18):** removal animation and the theme wipe override the older "removing never animates" and "theme is one crossfade" rules for these two places only (`DESIGN.md` records both). Drag lift was already there (overlay shadow, drop settle); a scale-up moved the grab point off the pointer, so none. Dec 19 (Alan, "like a Spotify playlist"): rows now part live around an empty slot with the numbers they will have, WAAPI per changed row (`DESIGN.md` row 4). Trade Finder keeps its full list: "carousel depth" became a forward / recede depth on the opened idea, never a carousel. No trade-package portraits overlap anywhere, so the fan-out went to the Power Rankings stars, the one overlapping portrait group.
- **How to test:** `tests/motion_patterns_check.py` (all ten: final state at once, aria-hidden copies, rapid repeats, reduced motion, touch swipes through CDP touch events, 320 / 390 / desktop, both themes), plus `tests/refresh_feedback_check.py` (8, real success and failure) and `tests/trade_count_check.py` (2). Record frames to prove an effect is perceptible. Emulation is not iPhone Safari: say which one you used.
- **Triggers that mean "read this first":** any change to `setTheme`, `numRoll`, `renderTrade`'s verdict, the editor drag, Power Rankings rows, `toast` / `toastAct`, trade calculator rows, `fbBtn` / `fbSet`, Trade Finder cards, or any new animation, transition, toast or swipe.

## 4b. Motion system pass (Alan, Jan 2, 2027)

The rule text is in `DESIGN.md` → "Motion system pass". What to carry into later work:

- New `:hover` rules go inside `@media (hover: hover) and (pointer: fine)`; anything a hover reveals needs a touch and keyboard path.
- Use `--dur-hover`, `--dur-ctl` and `--dur-state` for hover and control transitions; the longer tokens are unchanged.
- A surface that takes focus (drawer, dialog, sheet) opens at full opacity and only moves; a section may ease in from .35, never from 0.
- Chart points are labelled, keyboard-reachable graphics (`chartKeys`); a new chart emits `.hit[data-tip]` areas and gets the rest for free. Emphasis never changes geometry.
- A card that can sit in a multi-column list sizes by its own width (`@container`), not the page's.
- A contextual hint toast is scoped to its section (`rkKeysDrop`); it never dismisses another message.
- The "left out on purpose" table in `DESIGN.md` is the answer to parallax, scroll reveals, cursor effects, carousels, counting table cells and animated filters; don't re-propose them without new evidence.
- Test: `tests/motion_system_check.py`. Emulated only; no physical iPhone check was made.

## 5. Rejected for Adequate

A scrim or a close animation on the player drawer (Compare and swap flows depend on it staying open and closing instantly); stagger on rankings or tables; animated removals (except the trade calculator's remove collapse, section 4a); the brand red for success; list virtualization; glows, gradients, glass; hold or slide to confirm; speed-dial menus; bouncy switches; a "favorite" pop; a button morphing into the drawer; squash, anticipation, arcs; rubber banding; scroll-triggered reveals, parallax, marquees, custom cursors, loaders, sound.

## 6. QA additions to DESIGN.md step 6

- Rapid repeated clicks (double toggles, open/close spam).
- Keyboard only: Tab order, Enter / Escape, focus returns to the trigger after a surface closes.
- Layout shift on first paint (CLS ~0.01; ~0.1 remains at 600–768px from the header's format chip).
- Local tests use Arial: Proxima Nova comes from Alan's Adobe Fonts kit. Say when a screenshot used the fallback.
- Check the Pages run before saying a change is live.
- Rendered checks (Playwright at every width, both themes; source greps only find candidates): sticky elements (board header, toolbar, drawers) never collide; no text painted under another element; boxed text keeps its padding (at least max(8px, .5em) sides, max(4px, .3em) top and bottom) and a heading sits closer to what it heads; button labels and main nav never wrap from 320 to 1920px; inputs keep border width and height across states (focus is an outline); buttons keep their size across loading, success and error; a re-render under a still pointer opens no tooltip.
- Static checks: no `transition: all`, no transitions on width, height, top, left or margins (disclosure height excepted), no transition on `outline`.

## 7. References

- Five short UI videos (interaction, visual precision, motion, ten animation rules, eleven microinteractions) known only from Alan's transcriptions. Video 1's tip 10 ("in the comments") was never seen: leave it unknown until the source is found.
- Product references: Linear, Stripe, Vercel, GitHub (via Awesome Design MD). Borrow principles, never the look.
- Round-2 tools (Dec 8, review artifact `QWY7sj3EmtGytYiLQUFV2R`; none installed; Alan: no new dependencies, skills or tool rounds unless the current workflow can't solve a problem): Hallmark (its rendered checks only; its house rules conflict), Unslop (triage, chart and table-state rules), Astryx (component state and motion reference), 21st.dev and Hairline (skipped; three Hairline rules kept).
- What shipped from them on Dec 7 (#159, #160, #162, #166, #167, #168, #170, #171) is recorded in `docs/claude/10-features/themes.md`.
- Design skill sources (Alan, Dec 26, 2026; none installed by this change): Impeccable, Emil Kowalski's skills and ehmo's platform design skills. Selected ideas are restated in the `ui-checklist` and `motion-patterns` skills; pinned commits, licenses and what was left out are in `.claude/skills/ui-checklist/references/sources.md`.
