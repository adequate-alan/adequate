# Design passes

Five ways to look at a screen, plus shared checks. Run only the pass the task needs, on the screens it touches. `DESIGN.md` wins over anything here. Sources and what was left out: `sources.md`.

## Pick a pass

| Pass | Question | When | Output |
| --- | --- | --- | --- |
| Audit | Does it work, measurably? | Before and after a significant UI change | Findings with measurements; no fixes |
| Critique | Does the layout serve the decision the user is making? | New screen, restructure, or a choice between layouts | Ranked problems and one recommendation |
| Clarify | Will the user understand the words? | Labels, errors, empty states, confirmations | Before and after text |
| Adapt | Does it work with this width and input? | Phone, tablet or touch work | Results per width and input |
| Polish | Is the finished thing consistent? | After behavior is settled | Small fixes inside the task's scope |

- **Audit:** accessibility, performance, both themes, responsive behavior, use of tokens and shared components.
- **Critique:** write your own view before looking at any tool output, so the tool doesn't steer it. Walk one real task, such as "is this trade fair?" or "who do I start?", and name where it slows down. Density is intended, so it is never a finding by itself.
- **Clarify:**
  - An error says what failed, why if known, and what to do next. An empty state says which kind it is: nothing yet, no match, filtered out, or failed to load.
  - A button names its action. One term per concept (AM value, League-adjusted, Package-adjusted).
  - Never change a number, a verdict's meaning or a player status to make the text shorter.
- **Adapt:** decide what moves to a sub-line or the drawer. Nothing essential disappears. Check input by capability (`hover`, `pointer`), not by screen width.
- **Polish:** broken or misleading things first, then missing states, then drift, then looks. If the concept is wrong, say so instead of polishing it.

Severity: **P0** blocks the task or shows wrong data. **P1** is a serious difficulty or a WCAG AA failure. **P2** has a workaround. **P3** is cosmetic; keep these few.

The Impeccable detector is optional and only for reference. Use it only if it is already installed; never install or download it for a task. It reads markup, not the finished screen, so check each hit on the rendered page. "No findings" proves nothing.

## Stress cases

Use synthetic leagues and the frozen test board, never a real league. Change the data, not the markup.

| Case | Must hold | Existing check |
| --- | --- | --- |
| 40-character player, team and manager names | Two lines, then an ellipsis; no control or number moves; full name reachable by touch and keyboard | `ui_consistency_check.py` |
| Value of 10,000 beside a position badge such as RB1 | At least 8px between them; nothing clipped | `phone_value_fit_check.py` |
| Player drawer sections, 320 to 1920px | No text or logo drawn over another, no sideways scroll, a whole focus ring on the section tabs | `player_details_fit_check.py` |
| 320, 390 and 1440px, light and dark | No sideways page scroll, nothing clipped, text at 4.5:1 | `ui_consistency_check.py`, `contrast_check.py` |
| Zero, one and many items; missing photo, team, projection or value | A clear state, correct plural, never `NaN` or `undefined` | None shared; add to the feature's suite |
| 200% zoom | Text and actions still usable | None; check by hand |

## State preservation

Do the action, then compare before and after: filters, sort, search text, scroll position, open drawer section, selected league, a trade in progress, unsaved ranking edits, and keyboard focus. Try a theme switch, a tab change and Back, a data refresh, and a phone rotation. A UI change never alters a rank, tier, value, verdict or saved `spm_*` data.

## Phone and touch

- Inputs that can take focus on a phone are 16px or larger, which prevents Safari's zoom on focus. Never block pinch zoom to get the same result.
- Touch targets are 44px, using an invisible margin where rows are dense. WCAG 2.2 AA asks for 24px or enough spacing; that is the floor, not the goal. Hit margins must not overlap.
- Hover styles sit behind `(hover: hover)`, so a tap doesn't leave them stuck. Press feedback shows on touch-down.
- Full-height surfaces use `dvh` or `svh`, not `100vh` alone. Fixed bars respect `env(safe-area-inset-*)`.
- With the keyboard open, the field, its error and the main button stay visible.
- `touch-action` leaves the browser every direction the gesture doesn't need. A swipe that starts on the control still scrolls the page in the other direction.
- Text the user may copy stays selectable; only controls and drag handles opt out.

## Keyboard and screen reader (WCAG 2.2 AA)

- Every action works without a pointer, and dragging has a button alternative (2.5.7). Focus is visible, follows reading order, and is never hidden under a sticky bar (2.4.11).
- Dialogs keep focus inside, close on Escape and return focus to the control that opened them.
- The accessible name includes the visible label (2.5.3). Errors are linked to their field and announced. Status changes are announced without moving focus.
- Color never carries meaning alone (1.4.1). Control edges and meaningful graphics reach 3:1 (1.4.11).

## Layout shift and speed

- Test with a cold cache, a slow connection and 4x CPU, at 390 and 1440px. Record `layout-shift` entries, then watch the page: the API misses transforms and off-screen content.
- Look after load too: an error pushing a button down, a label resizing its button, a count going from 9 to 10, a late banner.
- Fix the cause by reserving the final size. Never hide, fade or delay content to cover a shift. Movement the user asked for, such as opening a section, is not a shift.
- Batch layout reads before writes, and do neither in a loop over board rows.
- Name the cause of a slow frame before changing code, and measure before and after under the same conditions.

## Evidence

Report each finding as:

`P1 | League → Rosters | 390px, light, touch | what happens, with the measurement | cause (file:line) | fix | how it was checked`

- Say which kind of evidence it is: read from code, rendered in Chromium, simulated touch or keyboard, or a real device. A resized window proves layout, never a gesture.
- List what held up and what was not tested. "Not tested" is a valid result; a guess is not.
- **Real iPhone Safari is Unverified** until a person reports checking it on a phone.
