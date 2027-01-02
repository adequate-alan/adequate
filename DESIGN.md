---
name: Adequate
description: Fantasy football rankings, values and trade tools. A dense, readable analytics board.
colors:
  am-red: "#C83B4B"
  am-red-hover-dark: "#CB4756"
  am-red-hover-light: "#B63342"
  am-red-text-dark: "#EB5F6F"
  am-red-text-light: "#B83443"
  dark-page: "#08090B"
  dark-surface: "#14161B"
  dark-raised: "#1F2228"
  dark-control: "#1A1C22"
  dark-border: "#2B2F36"
  dark-text: "#F6F7F9"
  dark-text-secondary: "#A7ABB3"
  dark-text-muted: "#878D96"
  light-page: "#ECEEF2"
  light-surface: "#FFFFFF"
  light-table-head: "#F7F8FA"
  light-control: "#E3E6EB"
  light-border: "#D2D6DD"
  light-text: "#101114"
  light-text-secondary: "#50545C"
  light-text-muted: "#62676F"
  pos-qb: "#E8735F"
  pos-rb: "#2FB67E"
  pos-wr: "#4F8EE0"
  pos-te: "#9D7FE0"
  pos-flex: "#DDA23C"
  pos-sf: "#D16C8C"
  negative-dark: "#E0806F"
  negative-light: "#A63A2E"
  focus-ring-dark: "#A7ABB3"
  focus-ring-light: "#50545C"
typography:
  wordmark:
    fontFamily: "Archivo, Arial, sans-serif"
    fontWeight: 900
    letterSpacing: "-0.02em"
  title:
    fontFamily: "proxima-nova, Proxima Nova, Arial, sans-serif"
    fontSize: "1.6rem"
    fontWeight: 600
    letterSpacing: "-0.02em"
  body:
    fontFamily: "proxima-nova, Proxima Nova, Arial, sans-serif"
    fontSize: "0.88rem"
    fontWeight: 500
  data:
    fontFamily: "proxima-nova, Proxima Nova, Arial, sans-serif"
    fontWeight: 700
    fontFeature: "tnum"
  label:
    fontFamily: "proxima-nova, Proxima Nova, Arial, sans-serif"
    fontSize: "0.62rem"
    fontWeight: 600
    letterSpacing: "0.09em"
rounded:
  tag: "4px"
  control: "6px"
  md: "8px"
  card: "8px"
  pill: "999px"
spacing:
  row-desktop: "59px"
  row-tablet: "49px"
  row-phone: "43px"
  gutter-phone: "16px"
components:
  button-primary:
    backgroundColor: "{colors.am-red}"
    textColor: "#FFFFFF"
    rounded: "{rounded.control}"
  button-primary-hover:
    backgroundColor: "{colors.am-red-hover}"
  position-badge:
    rounded: "{rounded.tag}"
    height: "22px"
  segmented-button:
    rounded: "{rounded.control}"
    height: "30px"
---

# Design System: Adequate

## Overview

**Creative North Star: "The Scout's Board"** (a working name; rename freely)

Adequate reads like a well-kept board in a scouting room: a single expert's conviction, laid out densely and plainly so a manager can scan, compare and decide fast.
- **The data is the decoration.** Names and numbers carry the weight. Chrome recedes into neutral grays. One brand red marks what is selected, what is yours, and the main action.
- **The board is the hero.** Tables are compact, rows are even, and numbers line up.

These are explicitly rejected:
- the generic SaaS dashboard look (cards in cards, roomy whitespace, gradients, glows, decorative icons)
- a second accent color
- projections-first hierarchy: worth (AM rank and value) and projected production (ROS PPG) are equal reads, side by side

**Key characteristics:**
- Information density with readable type.
- A strong hierarchy built from weight and size, not from boxes.
- Dark is the flagship theme; light is a polished equal with real surface separation.
- Effects are restrained. Transitions run about 90–160 ms and are off under reduced motion.
- Changes are incremental. Never redesign a page without clear justification.

## Colors

The palette has three kinds of color only: AM red, the semantic colors (positions and states), and grayscale. Every value lives as a CSS token at the top of `index.html`; never hard-code a color.

### Primary
- **AM Red** (muted crimson #C83B4B since Oct 12, was #E4002B; hover #CB4756 dark / #B63342 light; tokens `--am-red`, `--am-red-hover`, `--am-red-text`). Used for:
  - the active nav underline and every selected state (a red underline on a neutral fill)
  - primary buttons
  - the wordmark period
  - "your team" (`--mine-accent`)
  - the selected player row (a faint wash plus a thin left edge)
  - major calls to action

  Red as *text* never uses the fill: it goes through `--am-red-text` (#EB5F6F dark, #B83443 light; `--mine-text` for your team) or `--st-dnp-text` / `--st-out-text`, so it clears 4.5:1 on every surface. White on the fill is 5.0:1.

### Semantic: positions
These colors are one palette shared by badges, value meters and lineup slots: QB coral #E8735F, RB emerald #2FB67E, WR blue #4F8EE0, TE violet #9D7FE0, FLEX amber #DDA23C, SF rose #D16C8C. Bench, IR and draft picks are gray. Light mode uses deeper versions (QB #C24A38, RB #1A8A5A, WR #2E69BD, TE #6E4CC2, FLEX #A06F17, SF #A8486A).

### Semantic: states
- **Warnings** are amber (`--warn` for fills and edges, `--warn-text` when amber is text: light `#7E5311`), never red.
- **Negatives** (fallers, losing sides, destructive actions) use a softer brick: #E0806F in dark, #A63A2E in light. It never reads as the brand. The trade calculator's second side is not a negative: since Dec 8 (Alan, audit M14) side A is the brand red and side B a neutral grey (`--side-b: var(--text-muted)`), fixed whoever is ahead.
- **Success and failure on a button** (Alan, Dec 8): success has its own semantic token, `--success` (text and icon), set to the same value the RB green has today in each theme (dark #2FB67E, light #0A7346), so the shipped look stays but changing the RB color never changes success feedback. Until that CSS change lands, the check uses `--pos-rb-text` (`.fb-ok`, #180). Failure uses the brick above (`--accent-secondary`, `.fb-bad`). Never the brand red; text and icons at 4.5:1 or above in both themes. Only button and action feedback uses them; rows, tables and statistics keep their own colors.
- **Strong performances** (the Game Log's weekly finishes) use the RB emerald at low opacity: an elite finish gets a 15% tint (13% light) and the finish in green; a good finish a 10% tint (8% light) with neutral text (`--gl-elite-*` / `--gl-good-bg`). No left edge: an inset edge means yours / selected / current everywhere else. Two levels only, neutral for everything else, never a red or brick background for a bad game.
- **Practice and injury status:** one `--st-*` system covers FP, LP, DNP, Out, Questionable, Doubtful and IR.
- **NFL team colors** are small accents only (strips, edges, a photo ring). They come from `NFL_TEAMS` through `teamAccent`.

### Neutral
- **Dark theme:**
  - Page #08090B, surface #14161B, raised #1F2228, controls #1A1C22, table head #181A20, border #2B2F36 (Oct 12 refinement: a clearer step off the near-black page).
  - Text #F6F7F9, secondary #A7ABB3, muted #878D96.
- **Light theme:**
  - Page #ECEEF2 and surfaces #FFFFFF with #D2D6DD borders, table head #F7F8FA, controls #E3E6EB.
  - Text #101114, secondary #50545C, muted #62676F.

### Named rules
- **The One Red Rule.** Red means selection, your team, or the main action. Ordinary statistics, borders, labels and bars are never red.
- **The AA Floor Rule.** Muted text stays at 4.5:1 or above on every surface it sits on. No opacity or `color-mix(… transparent)` on text that is already muted or tinted (Dec 8, audit H12: that is where every miss came from). A position or grade color used as text goes through its text token (`--rb-text`, `--qb-text`, `--st-dnp-text`) or is mixed toward `--text-strong` (the Rosters slot chips, 84%); the pure color stays on edges, fills and tints. `tests/contrast_check.py` measures the audited cases on the rendered pages. A free agent who is Out for season carries the neutral owner color, not the green (M16).

## Typography

- **Body and display:** Proxima Nova, from Alan's Adobe Fonts kit, with an Arial fallback. Never bundle the font files.
- **Wordmark:** Archivo. Use it for `ADEQUATE.` only.

**Character:** a sturdy sports sans with tabular figures, built for numbers first.

### Hierarchy
- **Title** (600, 1.6rem; 1.4rem on phones): page and dialog titles.
- **Data** (700, tabular): player names, ranks, values, verdict numbers, key figures.
- **Body** (500–600, 0.8–0.9rem): copy and table cells.
- **Metadata** (500): NFL team, owner, tier text, muted lines.
- **Label** (600, 0.58–0.62rem, uppercase, 0.06–0.1em tracking; muted labels are never heavier than 600): column guides, eyebrows and tags. These are the only uppercase text.

### Named rules
- **The Three Weights Rule.** Use 500, 600 and 700 only. These are the kit's cuts; other weights render synthesized.
- **The Sentence Case Rule.** Headings, tabs and buttons use sentence or title case. Uppercase is reserved for small letter-spaced labels.

## Layout

- **Page:** the content width is 1720px (`.wrap`). On the Rankings board, the board takes about 76% and the rail `clamp(300px, 24%, 390px)` from 1280px. Below 1280px the rail is hidden and its content moves inline.
- **Header:** one row of about 58px (wordmark, nav tabs, theme, league chip). Below 1100px the tabs scroll on a second row.
- **Toolbar:** one borderless row, sticky under the header from 760px.
- **Rows:**
  - Board rows are 59px on desktop, 49px on tablet and 43px on phones; My Team rows stay at 52px or less.
  - Rank, photo, position badge and value share one center line.
- **Board columns:** Rank | Player | Position + Tier | Value. Position + tier (140px) and value form one right-hand cluster, and the player column takes the spare width.
- **Phones:**
  - From 375px with a 16px gutter.
  - No sideways page scroll; nothing essential is hidden or clipped.
  - Secondary information moves (to a sub-line or the player drawer) rather than disappearing.
  - Names wrap between words, never mid-word.
- **Player drawer:** a right-side drawer above 760px (`clamp(440px, 36vw, 520px)`, no backdrop, the board stays usable) and a full-screen sheet on phones. Its layout follows its own container width.

- **Spacing scale (Dec 22):** `--sp-1` to `--sp-6` = 4 / 8 / 12 / 16 / 24 / 32px, for new and touched code. Section headings sit 32px below what came before and 12px above their content; 24 / 8 in the drawer, My Team and the trade analysis. Table rows keep their own density.
- **Names:** wrap between words to at most two lines on phones, then an ellipsis (`nmL`, `.nm-l`); names never push a control or a number, and opening the player or team shows the whole name. A name inside a button is cut on one line (`.btn-nm`).
- **Icons:** one set (`ICON`, `.ic`): 16px, 1.6 stroke, `currentColor`. ▲ and ▼ stay text, because they mean ranking movement.

## Elevation & Depth

The system is flat by default, with tonal layering.
- Surfaces separate by background step and a 1px border, not by shadow.
- A shadow appears only on true overlays: the dragged row, hover cards, dialogs, and a soft lift on Trade Finder cards.
- No glows.

## Shapes

- **Box tags** (position badges, status blocks, rank chips, verdict, role and fit tags): 4px.
- **Controls and segmented buttons:** 6px.
- **Cards and panels:** 8px (`--radius`), with `--card-pad` (12px 16px), one border, `--surface` and no shadow. A box inside a bordered card is a light fill or a divider, not another border.
- **Dialogs, drawers and sheets:** 12px (`--overlay-r`) and the one `--overlay-shadow`. Menus and popovers share that shadow at 8px.
- **Pills** (status, confidence, market, transaction kinds): fully round.
- **Value meters and stat bars:** 2px tall with 2px ends; stat bars (Week view, production sorts) use the position color at 50% so the number leads.
- **Lines:** borders are 1px; underline tabs use a 2px red bar.

## Components

These are the shared primitives (the "Shared components" block at the end of the main stylesheet). Class names stay as they are, because JS and tests use them.
- **Position badge `.pos.QB/RB/WR/TE/FLEX/SF/PICK`:**
  - A filled chip: the color mixed into the surface (30% dark, 16% light), a darker border in the same family, and brighter text.
  - 22px tall, 4px radius, weight 600.
  - Tiers beside it are plain muted text ("Tier 1"); a tag tier like "Out for season" is muted red.
- **Box tag:** a 4px-radius tinted rectangle, weight 700 (or 600 for fit tags). Used for verdicts, roles, injuries and status blocks.
- **Filled pill:** a round tinted pill (`--tag-pad`, `--tag-fs`, weight 600). Used for status, leverage, confidence, grades and history chips.
- **Outline caps pill:** a round pill with a 1px border in uppercase (`--tag-fs-caps`, `--tag-ls-caps`). Used for transaction kinds, bidders, trade-history tags, market tags and freshness.
- **Caps micro-label and eyebrow:** text only, weight 600. Micro-labels are 0.58rem / 0.07em; eyebrows are 0.62rem / 0.09em.
- **Underline tab (`.tab`, `.chip-btn`):** transparent; the selected state is strong text plus a 2px red bar. Used for the main nav, position chips, League sub-tabs, drawer tabs and filter rows. Tablists use `aria-selected`; filter groups use `aria-pressed`.
- **Segmented switch (`.view-toggle` + `.vt-btn`):**
  - A neutral fill container with 30px buttons at 6px radius.
  - The active button gets a raised neutral fill plus a red inset underline.
  - Used for AM Board / League-adjusted, Trade Finder modes, the calculator's AM Value / Roster Impact lens, Power Rankings lenses, Standings view, the Compare lens and the Ranking History metric switch.
- **Dropdowns, checkboxes and radios:** all custom and themed (`SpamSelect`, global CSS). There are no native controls and no native dialogs.
- **Hover cards (`#hc`):** one themed tooltip system site-wide.
  - Rich cards open on hover or focus; on touch, a tap opens a bottom sheet.
  - Plain `title` text moves into the card while it is open.
  - Nothing essential lives only in a tooltip.
- **Focus:** a visible neutral 2px ring (`--focus-ring`), never red.
- **Movement glyphs:** ▲ / ▼ always mean movement over time (since the last update, or a change between two dates). A comparison between two boards, such as League-adjusted vs the AM Board, is a labelled reference ("AM #12"), never an arrow. The same goes for market edge ("AM +3" / "Mkt +2"), Standings ("+2 roster ahead"), the Compare leader (a neutral ●) and trending adds ("+4.2k adds").
- **Verdict headline (Trade Calculator):** neutral type; the words carry the result. A small neutral dot marks that one side is ahead, a hollow ring that it is even or split. Never a side color. The Trade Finder's idea headlines follow the same rule (Dec 8, H10): neutral type, no side color; only the lineup-warning state (`.bad-fit`) is tinted.
- **Player drawer key figures:** two equal blocks, AM rank + value and ROS PPG. Season numbers and production ranks sit on one quieter line beneath them.

## Do's and Don'ts

- **Do** reuse tokens and the shared primitives above before adding a class. Grep before adding a short utility class name: `.pr-*`, `.mv-*`, `.pd-*` and `.tw-*` are each shared by several features.
- **Do** keep numbers tabular and right-aligned in columns, with the strongest weight on the number that answers the screen's question.
- **Do** verify both themes at 1440, 1024, 390 and 375px before shipping a UI change.
- **Don't** add a second accent color, gradients, glows, decorative icons, or cards nested in cards.
- **Don't** use red for ordinary data or warnings.
- **Don't** hide essential information behind hover only, or truncate a name mid-word.
- **Don't** redesign a page wholesale; improve it incrementally and record the decision in its `docs/claude/10-features/` file.

## Motion and interaction standard

Alan's standing design preferences, the open recommendations and the QA additions are in `docs/claude/design-knowledge.md`. This file is the rule; a preference that would change a rule here waits for Alan's approval, then lands here.

From the 30-principle UI/UX audit (Dec 7, 2026). These rules are shared by Adequate, Draft Assistant and the portfolio; the site block after them overrides where it says so.

- **Frequency decides motion.** Actions done many times a session (sort, filter, select, edit, drag, lock) change state instantly. Only arriving surfaces move, and only rare actions (theme, lightbox) may take more than 140ms. Adequate exception (Alan, Dec 11): an explicit sort still changes state instantly, then shows where rows went (see the Adequate block).
- **No artificial delay.** Nothing waits before it responds: no anticipation wind-ups, no stagger on data, no delay on a primary result. A secondary element may finish after the primary one (at most 60ms).
- **Committing actions confirm in place** (Dec 7, action-by-action review). An action that commits something (lock, pin, add to a trade) confirms on the thing that changed, within 600ms (`--dur-confirm`), and the change itself applies at once. Actions that only select, sort, filter or search stay instant. Removing something never animates (Adequate exception, Alan, Dec 18: the trade calculator's remove collapse, pattern 10 below, after the state has changed). No stagger on tables, and no bounce, anticipation, squash or delay. Reduced motion turns every confirmation off.
- **Arrive with a strong ease-out, leave faster with an ease-in.** Arrival `cubic-bezier(.16,1,.3,1)`; exit `cubic-bezier(.4,0,1,1)` at about 70% of the arrival; on-screen moves and crossfades `cubic-bezier(.4,0,.2,1)`.
- **Durations:** hover 100ms, selection 140–180ms (the sliding highlight is 180ms), menus and popovers at most 140ms in and 90ms out, panels at most 220ms in and 160ms out, theme 200ms. Never over 250ms for anything opened repeatedly.
- **Come from somewhere.** A menu, popover or overlay arrives from its trigger and leaves toward it. Nothing scales from 0: start at 0.97 (0.95 reads as a zoom), or at the source element's own size.
- **No bounce, squash, arcs or rubber-banding.** Scroll overscroll stays native. (One exception: the portfolio's lanyard badge, rule 10 below.)
- **The theme switch is one crossfade** through View Transitions, never a transition on every element. Adequate exception (Alan, Dec 18): a switch from the header toggle is the same single View Transition, but the new picture is uncovered from the toggle (the theme wipe, pattern 1 below); the crossfade stays the fallback.
- **Sliding selection**: on tab bars, segmented switches and chip rows, the highlight slides from the old option to the new one (180ms, `--dur-slide`, `cubic-bezier(.16,1,.3,1)`). The state changes at once and only an inert copy of the highlight moves. Section switches (main tabs, sub-tabs, drawer tabs) fade the new section in (160ms, `--dur-swap`, opacity only). Since Dec 12 a main section or League view eases in from opacity .35, never from 0, so no frame is blank and its controls can be used at once; it starts from where a still-running entrance is (interruptible), plays on header tabs, purposeful links (Analyze trade, Find trades, Rosters → Matchups) and Back / Forward alike, and never on the first section at load, a team pick, a filter or a search (`secIn`, `tests/nav_continuity_check.py`). The header never moves. Tables, sorts, filters and search results never fade. Reduced motion: no slide. Since Dec 11 (motion audit #2) the single-choice groups that still snapped slide too: League settings format switches (`.seg`, the option's red border moves with the copy), the Rosters team picker, the editor's Move to rank switch and its Review tool tabs (a bottom-border underline). Multi-select groups never slide. `tests/slide_more_check.py`.
- **Precision:** tabular figures for numbers that compare or change; concentric radii (inner = outer − padding); masked edges on sideways scrollers, never on data tables; `text-wrap: balance` on multi-line headings.
- **Targets:** 44px on touch (visible or an invisible hit margin), unchanged desktop density.
- **Animate `transform` and `opacity` only**, list transitioned properties explicitly (never `transition: all`), and keep animations interruptible.

### Animation rules from video 4 (Dec 7, 2026, shared)

Approved by Alan on Dec 7, 2026 ("Recommended set") for all three sites; each site block below says how it applies them.

1. **Entrance:** menus, popovers and tips grow from `scale(.97)` plus a fade, from the trigger side. In-page reveals don't scale.
2. **Press:** buttons scale to .97, 100ms in and 160ms back. Tabs, chips, rows and tappable names never scale or move; they dim to .8 (Dec 22).
3. **Shake:** only on a failed submit, ±4px over 240ms, once, never while typing. The error message is the signal; the shake is extra.
4. **Steppers:** ‹ › controls slide the new content 14px in the direction of travel over 160ms. Since Dec 11 (motion audit #9, ordered flows only) every way of changing the week on League → Rosters and League → Matchups slides the same way (‹ ›, the Week menu, Current week), once, on the draw that has the new week; a team pick, subtab switch, refresh or the same week never slides.
5. **Disclosure:** a section the user opens grows from 0 to its height over 180ms (`grid-template-rows`, not `interpolate-size`); closing is instant; table rows only fade.
6. **Transform, not layout:** animate `transform` and `opacity`, never `width`, `height`, `top` or `left`, or other layout properties. Two intentional exceptions: the disclosure height in rule 5 (`grid-template-rows`, opening only) and Draft's sidebar marker, where profiling showed no cost.
7. **Theme:** one 200ms View Transition crossfade.
8. **Tooltip warm window:** a tip that opens within 400ms of another closing shows at once, without its delay or entrance.
9. **Velocity springs and swipe-to-close:** not adopted.
10. **Rubber band:** only on the portfolio's lanyard badge; everywhere else overscroll stays native.

Reduced motion keeps fades only (Adequate removes those too, see its block).

### Adequate

- **Tokens** in `:root`: `--ease-out`, `--ease-in`, `--dur-pop` 120ms, `--dur-pop-out` 80ms, `--dur-panel` 180ms. No literal durations in new CSS.
- **Menus:** 120ms in, 3px from the trigger; 80ms fade out. **Drawer:** 180ms in and an instant close, because the Compare and swap flows depend on it. The phone sheet behaves the same.
- **Theme:** the header toggle wipes the new theme in from the toggle (pattern 1, `--dur-theme-wipe` 480ms); a switch from another tab keeps the 200ms View Transition crossfade.
- **Confirmations:** `rowFlash` for edits. In the trade calculator a player new to a side rises 4px and fades in over `--dur-pop`, with a `--fill-2` tint that fades over `--dur-confirm`. A side total that changes after its first draw gets one neutral fill flash; the first draw, an unchanged total and removals never animate. **Counting (Alan, Dec 11, motion audit #3):** a side total and the verdict gap's figures that change after their first draw count from the number on screen to the new one over `--dur-count` (260ms, ease-out) on an aria-hidden copy laid over the figure, whose own text is final at once (screen readers, the live region, copy and tests never see an in-between number); a change mid-count starts from the number shown; only numbers of the same shape count (a sign flip, "even" or another team changes at once). The removed player's row still disappears at once. `numRoll`, `tests/trade_count_check.py`. **Meter glide (Alan, Dec 11: "gradual as u lock in players"):** the trade meter's split eases to each new package-adjusted reading over `--dur-meter` (450ms since Dec 12, an even `(.35,0,.65,1)`, a Web Animation of `transform`) from where the bar is drawn, so a quick add mid-move retargets without a jump; the glide waits, held where the bar is, until the redrawn calculator has been painted (two frames), so the render after a pick never eats the move (Alan, Dec 12: it still read as an instant jump on iPhone); the first lock-in grows from the middle as the sides fade in; clearing returns to the empty track at once; labels, totals, the accessible label and the verdict are final at once. `meterTo`, `tests/meter_glide_check.py`. **Undo a removal (Alan, Dec 11, motion audit #13):** × offers "Removed <name> · Undo" (`toastAct`); Undo puts him back in his place while the trade is unchanged since, and he settles in like any add (details in `docs/claude/10-features/trade-calculator.md`). Neutral colors only, never the brand red.
- **Buttons:** every `.btn` presses to 0.97 (100ms in, 160ms back; since video 4 rule 2, Dec 7); rows, chips, tabs and tappable names never move: they dim to .8 within 100ms while pressed (`press-dim`, Dec 22). Neither runs on a disabled control or under reduced motion. Since Dec 11 (motion audit #1) the button-like controls outside `.btn` press the same way from a pointer, touch or Enter / Space: themed select triggers (`.dd-btn`), Rosters week steppers, the drawer's close, Add third team, the theme switch, the league and format chips, Waiver "see all" (a Web Animation of `scale`, so their own transitions and layout are untouched). A passive `touchstart` listener lets iOS Safari apply `:active`, which it otherwise skips. `tests/press_icon_check.py`.
- **Icon morphs (Dec 11, motion audit #7):** carets whose row is redrawn by its click (Power Rankings teams, Matchups cards) turn from the old angle to the new one over 160ms instead of appearing already turned; `aria-expanded` is final at once.
- **Opening things**: whatever opens fades in over `--dur-pop` (120ms, opacity only): details sections, Power Rankings teams, Rosters rows, Trade Finder full analysis and trade history. Closing stays instant.
- **Toast:** rises in over `--dur-pop`; it still hides at once, and an inert copy fades out over `--dur-pop-out`.
- **Phone Player sections sheet:** rises in over `--dur-panel` while its scrim fades; it closes instantly.
- **Also shipped Dec 7 (video 4 rules 1–6, 8):** menus and hover cards grow from .97 at the trigger side; `shakeEl` on a failed submit (±4px, 240ms, once, never while typing; the message stays); Rosters ‹ › slide 14px over 160ms; opened sections grow over 180ms; the trade meter fills with `scaleX`; a 400ms tooltip warm window (`HC.warmUntil`). Details in `docs/claude/10-features/themes.md`.
- **Animated sorting (Alan, Dec 11, motion audit):** a sort the user picks (Sort menu, direction button, a sortable column header, the week view's stat sort) reorders the board at once; then the rows on screen glide from where they were to their new place (FLIP, `transform` only, `--dur-sort` 200ms, `cubic-bezier(.4,0,.2,1)`), opaque on `--surface` so crossing rows never print over each other; a row arriving from off screen starts just past that edge. A sort mid-glide starts from where each row is drawn. Filters, position chips, search, week changes, data refreshes and edits never glide. `sortMotion` in the page, `tests/sort_motion_check.py`. **Drop settle (Dec 11, motion audit #11):** an editor drop uses the same glide: the dropped row from where it was let go, the passed rows closing up, all done ~200ms after release (`tests/drop_settle_check.py`); the only editor edit that glides.
- **Reduced motion:** removes all transitions and animations, including the sliding selection, the section fade, the opening fades, the toast, the sheet, the sort glide, the counting totals and the meter glide, and every one of the ten patterns below (each shows its final state directly).
- **Never:** stagger on the board, Week view, Waiver Wire, Trade Finder or any table; animation on filters, search or refreshes. The exceptions are button feedback states (below), the explicit sort glide, the trade calculator's counting totals and gap and its meter glide (above), and the ten motion patterns (below); table cells never count or roll.

### Motion guideline for contributors (Alan, Dec 11, 2026, motion audit)

The short version of everything above, for anyone adding motion to Adequate. Motion is feedback, never decoration.

1. **State first, motion second.** Apply the new state (data, order, selection, focus, ARIA) synchronously; then animate from where things *were drawn* to where they now are. Never wait on an animation, never delay a result, never let a test or a screen reader see an in-between value.
2. **Latest input wins.** Every animation must be interruptible: a new input cancels the running one and starts from the element's current rendered position (WAAPI `getComputedTiming().progress` or the slide's live copy), never from the old target. No queues, no `setTimeout` chains, no stale `onfinish` that undoes newer state. Clean up on cancel and on finish.
3. **Vocabulary (existing tokens only):** hover and color 100–160ms; press `.97` 100ms in / 160ms out; menus `--dur-pop` 120 / `--dur-pop-out` 80; sliding selection `--dur-slide` 180; section fade `--dur-swap` 160; drawers and panels `--dur-panel` 180 in, instant close; sort glide `--dur-sort` 200; counting totals `--dur-count` 260; trade meter `--dur-meter` 450; confirmations `--dur-confirm` 600; theme 200 (View Transition). Curves: arrive `--ease-out` `(.16,1,.3,1)`, leave `--ease-in` `(.4,0,1,1)`, on-screen moves `(.4,0,.2,1)`.
4. **Transform and opacity only**, listed explicitly; no `transition: all`, no blanket `will-change`, no layout properties (the disclosure height is the one exception). Read layout once per interaction, before writing.
5. **Only what the user did moves.** Explicit sort, opened section, selected tab, committed action. Filters, search, refreshes, background data and removals stay instant. No stagger, bounce, overshoot, glow, cursor effects or magnetic buttons.
6. **Reduced motion** removes movement and counters entirely; the state change and its text feedback stay.
7. **Test it:** a permanent check that the final state is immediate and identical with and without motion, a rapid-repeat check (nothing left running, latest wins), a reduced-motion check, and the 4× CPU timing in the PR (before/after).

### Ten motion patterns (Alan, Dec 18, 2026)

Alan asked for ten patterns from a 46-second reference clip to be built wherever they fit Adequate. The clip, its frame sheet and his brief are private references (`transitions.mp4`, `Frames.jpg`, `Start-here.md` in the project's Library, never committed). Every pattern keeps the rules above: the state, data, ARIA and focus change at once; only presentation moves (transform, opacity, or a mask / stroke on an inert copy); the latest input cancels and retargets; reduced motion shows the final state; nothing autoplays; nothing destructive happens without a tap. Tokens only. `tests/motion_patterns_check.py` covers all ten (8 also in `tests/refresh_feedback_check.py`, 2 in `tests/trade_count_check.py`).

| # | Pattern | Where in Adequate | Trigger | How (code) |
| --- | --- | --- | --- | --- |
| 1 | Theme wipe | Header theme toggle | A click on the toggle | One View Transition; the new picture's mask (an irregular soft blob with droplets, drawn once as SVG) grows from the toggle until it covers the farthest corner, `--dur-theme-wipe` 480ms, `(.4,0,.2,1)`. Another tab's switch, or a toggle that is off screen or covered (an open drawer or sheet), crossfades (200ms); no motion at load, under reduced motion or in a hidden tab. `setTheme`, `themeWipeMask` |
| 2 | Odometer | Trade calculator side totals and the verdict gap's figures | A total or gap figure that changes after its first draw | The aria-hidden copy (`numRoll`) rolls each changed digit vertically (up when the number grows, down when it shrinks) over `--dur-count`; unchanged digits and separators stand still, tabular, right-aligned. Retargets from the digits on screen. Tables never roll. |
| 3 | Text decode | Trade calculator verdict heading | The heading first becomes a verdict after a user action | An aria-hidden copy, one cell per character, resolves scrambled letters left to right in ~420ms; team names, digits and signs never scramble; the heading's own text is final at once. Not on load, a restored trade, a later verdict change or Roster impact. `verdictDecode` |
| 4 | Drag lift and live reorder | Rankings editor rows (the only reorderable rankings) | Grabbing a row's handle and dragging | **Live reordering (Alan, Dec 19: "like rearranging songs in a Spotify playlist"):** the floating copy is lifted with the overlay shadow and follows the pointer or finger 1:1 (never eased); the rows he crosses step out of the way by his row's height (down: up one place, up: down one) over `--dur-sort` (200ms ease-out), already showing the numbers they will have; his own row becomes the empty slot, drawn exactly where he lands (under a tier header when he is over one); no insertion line. Release settles him into the slot through `sortMotion` (#261) and commits; Escape or a lost pointer glides everyone, him included, back and changes nothing. WAAPI transform animations per row, written only for rows whose offset changes (the Oct 10 lag came from a CSS transition on every row). Not added: a scale-up (it moved the grab point, `tests/drag_check.py`). Reduced motion: rows and slot jump into place. Move to rank and the arrows stay the keyboard paths; source ranks change only on a committed drop. `dragLayout`, `dragNums`, `dragReturn`; `tests/drag_live_check.py` |
| 5 | Avatar fan-out | League → Power Rankings top-player portraits | Hover or keyboard focus on a team row, or opening it (a tap on phones) | Their room is laid out spread (4px gaps); the overlap is a transform toward the right end, so nothing beside them moves. In `--dur-panel` ease-out, back in `--dur-pop` ease-in. No trade-package portraits overlap anywhere, so this is the closest fit. |
| 6 | Toast stack | The site toast (`toast`, `toastAct`): sync, save, publish, undo and error messages | A new message while one is showing | The earlier message steps back (at most two behind, peeking over the top edge) instead of vanishing; hover, focus or a tap fans them out above the front one; no message leaves while the stack is pointed at, tapped open or focused; each keeps its own time; an action (Undo) keeps working in the stack and ends its message when used. `toastPark`, `toastLayout` |
| 7 | Swipe actions | Trade calculator player rows, touch only | A horizontal swipe left on a row | The row follows the finger and reveals Remove; past half it snaps open, otherwise closed; removing needs a tap on Remove (then the collapse and Undo). Vertical drags scroll, swipes right and from the left screen edge are ignored (back gesture), pinch zoom stays native, × stays on every row for mouse and keyboard (the revealed action is aria-hidden). `tcSwipeSetup` |
| 8 | Checkmark draw | Every `fbBtn` / `fbSet` success: Update rosters, Refresh scores, transactions refresh, Save, Publish, Copy report | A confirmed success only | The ring draws from the top, then the tick (`stroke-dashoffset`, ~320ms, inside `--dur-confirm`); the label is there at once; failure (×) and unchanged never draw; a rejected clipboard write shows the failure state. |
| 9 | Carousel depth | Trade Finder idea cards | Opening an idea's Details | That idea comes forward (2px lift, overlay shadow) and the others recede (scale .985, no dimming, contrast unchanged); hiding Details or a new search levels the list. No carousel, no autoplay: the full comparison list stays in place. `tfDepthPaint` |
| 10 | Delete collapse | Trade calculator: × or the swiped Remove on a player | The removal | Sides, totals, verdict and the Undo toast are final first; an inert aria-hidden copy fades where he was, the rows below slide up and the list's old height closes over `--dur-panel` (padding on the list: the one layout animation besides the disclosure, removal only). Undo or any redraw ends it at once and he settles back in place. `tcCollapse` |

Evidence checklist for any of these (and for new motion): both themes; 320, 390 and desktop widths; reduced motion shows the final state; keyboard path and visible focus; touch (real swipes and taps, not only clicks); rapid repeats and reversals end on the latest state with nothing left running; the failure path never looks like success; no sideways page scroll; the state is final in the same task (read it right after the action); real iPhone Safari stated separately from emulation.

### Motion system pass (Alan, Jan 2, 2027)

Alan asked for a restrained, high-end motion system across the site: functional motion only, on the existing tokens, with nothing delayed and nothing decorative. Most of it already existed (everything above); this pass filled the gaps, and records what was left out on purpose. `tests/motion_system_check.py`.

**Added**

- **Hover belongs to pointers that hover.** Every `:hover` rule sits inside `@media (hover: hover) and (pointer: fine)` (141 rules on Jan 2; four were gated before), the same test the shared hover card uses (`HC_FINE`). A tap never leaves a stuck hover look, and nothing is reachable by hover alone: hover-revealed editor tools stay visible on touch (`(hover: none), (pointer: coarse)`), selection and focus paths are unchanged. New hover rules go inside the same media query; the test fails one that doesn't.
- **Three named timings for what hover and controls already used:** `--dur-hover` 100ms (hover, press in), `--dur-ctl` 160ms (frequent controls: colour, border, fill, press back), `--dur-state` 180ms (a state change on a control). 89 literal durations (100 to 180ms) now use them; 140 and 150ms became 160ms. No literal durations in new CSS. Four older literals remain (a 90ms drag-follow, two 200 to 250ms carets, one fallback).
- **The player drawer and dialogs open at full opacity.** `pm-slide` and `pm-in` no longer fade (they started at opacity 0); only the short move is left (the drawer travels 16px, was 28px), so focus and the first data are never dimmed. Still `--dur-panel`, still an instant close. The board beside the drawer changes width at once, as before (H11): width is never animated.
- **A section left mid-entrance stops there.** Rapid section switches cancel the entrance of every panel that is no longer shown; the last click owns the only running one.
- **Charts can be read by keyboard and touch, and say which week is being read.** Every point of a drawer chart (weekly points, Fantasy Performance bars, trend lines, Ranking History) is a labelled graphic; each chart is one tab stop and Arrow Left / Right, Home and End move along it (`chartKeys`), showing the same card the pointer and a tap show. The week being read takes a faint band and its bar full strength (`.sl`; the old rule never matched). Ranking History points use the shared card instead of a native SVG title, so a tap reaches them. Geometry, scales, labels and values are untouched.
- **Ranking History metric switch:** the new series eases in by opacity from .35 over `--dur-swap` (`secIn` on `.rh-plot`); the time axis, grid, labels and the accessible name are final at once.
- **Weekly chart axis:** week labels are thinned to what fits the drawn band (every week from 22px, every 2nd from 12px, else every 3rd, both ends always named). Every week keeps its point, hit area and detail.
- **Loading notes** (`.lg-loading`) carry a small turning ring (`fb-spin`); the text is the status and data replaces the note the moment it arrives. It stands still under reduced motion.
- **Trade Finder cards follow their own width** (`@container tfcc`): in the two-column list at tablet widths a long verdict wraps inside its card instead of running into the next one (768px: the page was 800px wide).
- **The Rankings arrow-key hint ends when Rankings is left** (`rkKeysDrop`); Undo, sync, save and error messages are never taken with it.

**Chart labels are measured (Alan, Jan 2, 2027).** A chart label is drawn only where its measured box is clear of points, bars, badges, axis labels and other labels, at the chart's real width (`txW` / `boxFree`); when nothing is clear the label is left out and the header, legend and the point's card keep the value. No in-plot "Season avg" text: the dashed line plus the header. Never fix a collision by shrinking text, clipping or a viewport breakpoint. `tests/chart_label_fit_check.py`.

**Left out on purpose** (each was considered against the reference reel's seven demos and Alan's brief)

| Idea | Why not here |
| --- | --- |
| Page or section transitions that move whole panels | Sections already ease in from .35 with a header that never moves; sliding dense tables costs legibility and layout stability. |
| Parallax, layered scroll effects | Decoration on dense tables; scroll stays native. |
| Scroll-triggered reveals | Data would arrive late and replay while scanning; everything is drawn at once. |
| Cursor followers, magnetic or custom cursors | A moving target; hover and focus states on the real controls do the job. |
| Media galleries, carousels | Player photos, logos and charts stay where they are compared. |
| Counting or rolling numbers in tables, animated axes | Never show an in-between value as data; only the trade totals and gap count, on an aria-hidden copy. |
| Animated filters, search and value-view switches | Decided Dec 11: only explicit sorts glide; filtered rows and repriced values appear at once. The controls' own active states ease. |
| Animating the board's width beside the drawer | A layout animation on a 250-row table; it changes at once and the row under the eye is kept in place. |
| Skeleton shimmer | The loading note plus a ring says the same without fake content. |
| Chart line draw-on, bars growing from zero | Geometry that moves reads as data changing; a series only fades in when the user switches metric. |

### Button feedback states (Alan, Dec 8, 2026)

A button whose outcome is otherwise invisible (refresh, publish, copy, save, sync, connect) says what happened. A tactile press alone isn't enough, and motion restraint is never a reason to drop this feedback.

- **Loading:** the label or icon changes at once ("Loading…" or a spinner), `aria-busy="true"`, and the button can't be pressed twice. No minimum spinner time.
- **Success:** a short confirmation on the button itself ("Updated", "Published", "Copied") with a green check (`--success`), held 2s, then crossfades back. Use the shared `fbBtn` / `fbRun` helper.
- **Unchanged:** its own neutral message ("Already up to date", "No new scores"), so nothing changed never looks like nothing happened.
- **Error:** the brick `--accent-secondary` with a short reason, held 4s and announced (`aria-live`). The reason must also be reachable on touch, where a `title` tooltip alone never shows: show it in a visible line or through the shared hover card (`#hc`, a tap opens it). A shake is extra, never the only signal.
- **Unavailable:** says why (`.pp-hint`, or `aria-disabled` with a tooltip, so tap and keyboard focus can show it).
- **Motion:** the state changes at once; only the button's label and color ease between states, over 100–160ms, opacity and color only, never a delay before the result. Reduced motion removes the easing, never the state.
- **Unavailable, with a reason (A1, Dec 8; `whyOff`, `showWhy`).** A button that can't act right now and can say why is `aria-disabled="true"`, never `disabled`: it keeps focus, and a click, tap or Enter shows the reason in a line under it (`.why-line`, `role="status"`, `aria-describedby`) and does nothing else. Dashed border, muted label at AA (no dimmed disabled color). Used by Find trades for this player, Add to trade / In trade, and Analyze trade on a four-team trade; the drawer header's Find trades points to the hint already beside it; a greyed select names what controls it in a small note (Trade Finder: "Set by the trade goal"). Controls that are disabled only while busy keep the `fbBtn` states. `tests/disabled_reason_check.py`.

## UI checklist exceptions

Rules in the pinned Vercel guidelines that this site deliberately does not follow. `/ui-lint` drops findings these cover.

- **Title Case for headings and buttons:** not followed. Headings, tabs and buttons use sentence case (The Sentence Case Rule above).
- **Page rubber-band suppression (`overscroll-behavior: none` on `<html>`):** not followed; page overscroll stays native (motion standard). `overscroll-behavior: contain` inside drawers, sheets and modals is followed.
- **Key handlers on interactive elements:** native `<button>`, `<a>` and form controls already have them; the rule applies to custom controls only.
- **Virtualize lists over 50 items:** not followed. The board renders in full, progressively, so browser find works and rows stay comparable; revisit only if the board measurably slows.
- **URL reflects state:** followed for new views worth sharing or bookmarking; existing views are not retrofitted unless asked.
- **Adopted from the checklist (Dec 7):** `color-scheme` matches the active theme, a `theme-color` meta matches the page background, and drawers and phone sheets use `overscroll-behavior: contain`.

## Design workflow

Every UI change follows these six steps (Alan, Dec 7, 2026). Each piece is read only at its own step, so nothing loads globally.

1. **Direction.** This file is the brief. For a new kind of problem, read one or two matching sections of a relevant system in [Awesome Design MD](https://github.com/VoltAgent/awesome-design-md) (from a clone; never copy a file into this repo), decide, and record the rule here with a date. Borrow principles, never another product's look.
2. **Visual reference.** When Alan sends a screenshot of something he likes, write down five things before coding: its **text**; its **type** (size and weight relationships, line height, tracking, display vs body contrast); its **spacing** (gaps, padding, gutters, rhythm between blocks); its **components** (size, radius, fill vs outline, borders, shadows, icons, hover and press); and its **colour logic** (background, surfaces, accent, text tiers, borders). Map each to an existing token, and name any new token it would need before adding one.
3. **Standards.** This file for the look; `CLAUDE.md` for product rules that must not be undone.
4. **Implement.** Use the tokens and the motion standard below. Preserve every feature, calculation, figure, data source and image.
5. **Review.** Check the changed files against the pinned Vercel Web Interface Guidelines (`.claude/skills/ui-lint`). `/ui-lint <changed files>` is manual and runs only when Alan types it; otherwise follow the steps in `.claude/skills/ui-lint/SKILL.md` directly, against its `references/command.md`. Drop findings the exceptions below cover.
6. **Verify.** Run the repo's browser checks, then capture the changed pages before and after at 1440, 1024, 768, 390 and 375 wide in both themes and attach the pairs to the PR. Check no sideways scroll at 375, names wrap between words, touch targets of at least 44px on coarse pointers, visible focus, and contrast. A change that adds or alters motion also gets the 4× CPU timing and reduced-motion check. Re-run only what failed while fixing, and reuse a result when no file changed.

   Before/after command (no new dependencies; uses the Playwright already installed):

   ```bash
   git worktree add /tmp/before origin/main
   node tools/visual-check.mjs --before /tmp/before --after . --pages /,/legal.html --theme-key spm_theme
   git worktree remove /tmp/before
   ```

   It prints which views changed and any sideways scroll at phone widths or console errors, and writes `visual-check/report.html` with before/after pairs. Keep `visual-check/` out of commits.
