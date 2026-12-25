## 4. Where things are

```
index.html                     the whole site (HTML + CSS + JS, ~20k lines) AND the rankings data (both boards' CSV blocks)
data/rank_history.json         visible ranking history: {note, version: 2, events: [one per publish], players: {sleeper_id: [[ts, rank, posRank, tier, value, src, kind]]}}; src M publish, S scheduler, B baseline, P older code; kind R / V / RV / A (none = legacy); see §10 Ranking history
data/boards/<board>/rank_history.json, rank_snapshots/<YYYY-MM>.json  the same two files for every other board (AM PPR: data/boards/ppr/; §2.16a)
data/rank_snapshots/<YYYY-MM>.json  the exact board at every publish and scheduled run: {version: 1, snapshots: [{ts, src, by, valueModelVersion, players: {sleeper_id: [rank, posRank, tier, value]}}]}; snapshots from before Oct 12 have no valueModelVersion and 5 fields (… value, typed 1/0); static_check validates each format by its own schema
data/stats/<season>.json       weekly game stats + team schedules for player pages (2026, 2025, 2024); since Oct 12 (2026 file) also `snaps`, `rz_rec`, `kneel` per game and `team_week` = per-team, per-week targets, air yards, carries, kneels and offensive snaps (the stat columns' denominators); schedule rows also carry kickoff (ET), team spread, game total, roof, stadium (see `schedule_cols`); `defense` = per-team run/pass EPA, success, explosive rate allowed (play-by-play); `injuries` = latest week's injury report per team (cols include `wed`/`thu`/`fri` practice status)
data/board_overrides.json      the differences between AM PPR and AM SF PPR TE+ that Alan recorded as intentional ({version, note, overrides: [{sid, name, pos, kind: order | tier, pairs (order) or other / ppr / sf (tier), board, reason, by, at}]}), written only by the editor's "<board> only" publish; read by static_check and the editor (§2.16d)
data/injury_overrides.json     manual injury-shortened corrections ({note, seasons: {season: {sleeper_id: {week: {short, inj, by, on}}}}}), written from the Game Log by signed-in editors
data/market/flock_sf.json, flock_ppr.json  the two Flock market lists (Flock Superflex, Flock Regular PPR; §10 Market edge); flock_snapshots/<set>/<YYYY-MM>.json every published list, append-only; both written only by the list manager's Publish (§10 Market edge)
data/market/redraft.json       FantasyCalc market values ({updated (last successful sync), changed (last sync whose values differed), provider_updated (null unless FantasyCalc sends Last-Modified), sync: {attempted, ok, formats, of, error}, source, formats: {"q2_t12" | "q1_t12" | "q2_t10" | "q1_t10": {sleeper_id: [value, overall rank, position, position rank, 30-day trend]}}}), written by pipeline/build_market.py with every stats run (keys with `_tep` = TE premium +); read by the Market edge layer (board sort, drawer, Trade Finder, calculator)
data/opportunity/<season>.json expected stat lines per player-week from ffverse ffopportunity (pipeline/build_opportunity.py, every stats run): the Rankings xFP column, scored in the browser
data/projections.json          ROS projections for the browser ({updated, ppg, f, line}; §8 ROS PPG model), written by the weekly job
data/projections/<season>/wkNN.json  the pre-game forecasts stored each week before the games (ROS / next-4 / next-game PPG, the stat line, every component, confidence; `pipeline/snapshot_projections.py`, scored by `pipeline/eval_projections.py`); never rewritten once stored
data/projections/<season>/shadow/wkNN.json, results.json  the candidate model's pre-game forecasts and their outcomes (`pipeline/shadow_forecasts.py`, frozen coefficients in `pipeline/shadow_model.json`); nothing on the site reads them; a stored week is never rewritten after its first kickoff, and a version replaced before it stays in `shadow/archive/`
data/roles.json                who is expected to play (Oct 12; pipeline/build_roles.py → roles.py, every stats run): {updated, season, source, note, players: {sleeper_id: [n, l, s, sl, depth, status, team, week, fresh]}}: expected-points multiplier for his team's next game / later weeks, QB chance to start, depth-chart place, designation, whether that game's injury report is out; see §10 Roles
data/current_week.json         work moved to teammates for this week's game (Dec 25; pipeline/current_week.py): {updated, season, rule, proj, sources, since, checked, teams: {TB: {week, conf, out, players: {sleeper_id: {add, …}}}}}; versions made before kickoff in data/projections/<season>/current/wkNN.json. Why: 10-features/roles.md
data/depth_charts.json         NFL depth charts from Sleeper ({updated, source, teams: {TEAM: {slot: [[sleeper_id, name, pos, injury_status], …]}}}, depth order), written by pipeline/build_depth_charts.py with every stats run
data/sleeper_players.json      Sleeper ID → [name, pos, team, gsis_id, birthdate]
data/platform_ids.json         ESPN/Yahoo ID → Sleeper ID (for ESPN/Yahoo imports)
data/curve_components.json     points-by-rank curve inputs used to re-score other formats
pipeline/                      Python data jobs (see §8); `sync_board_order.py` previews (`--dry-run`) or applies AM PPR's published position order to AM SF PPR TE+ from a checkout, only with Alan's approval (§2.16a)
.github/workflows/site.yml     the only workflow: deploy on push + scheduled data refreshes
favicon.svg, manifest.webmanifest, icons/ (Home Screen PNGs; tools/make-app-icons.mjs)
README.md                      short current overview (defers to this file)
PRODUCT.md                     product context for design passes (/impeccable init, Oct 12): users, purpose, principles
DESIGN.md                      the visual system as tokens + rules (colors, type, layout, shared components)
CLAUDE.md                      this file
```

Inside `index.html` (search for these names):
- **Settings at the top** (plain JS constants, meant to be tuned):
  - `SITE`: name, repo, format text.
  - `RANKINGS_CSV`: the data.
  - `VALUE_MODEL`: curves, tiers, `tagTierFrom: 90`, `autoDecay`.
  - Trade model constants, `DEPTH_ADJUST`.
  - `TIER_NAMES`: preset tier names.
  - `STATS_SEASONS`.
  - `FORMAT_ADJUST`: `tierKeep: 0.40`, `floor` (margin / maxPosMove removed Oct 21: the league layer never reorders a position).
  - `TRADE_VERDICTS`.
- **Value pipeline:**
  - Since Oct 12 values are stored: `loadPlayers` reads the `value` column. The position curve `positionCurve` (= `modelValue` without projections → `keepRankOrderBySource` → `applyTiers` (tiers as blocks) → `keepRankOrderBySource` → `autoValues` (the tail, per-position floor count)) is used only for ratios. Editing: `touch` / `anchorValue` mark touched players (`touchDraft`, saved as `spm_value_touch`), `reprice` → `stateValues` (proposals, tier gap, `keepOverallOrder` with untouched players fixed via `p.free`, whole-number fit) writes the draft's values before every `rebuild`. `rawValue` (curve + projections, before tiers) feeds only the league layer.
  - League layer: `leagueRecalc` → `adjustValues(valueLeague())` → `smoothTiers` → `stickyOrder` → `LG.adj` / `LG.adjPos` / `LG.adjRank`.
  - Ranking sets: `BOARDS`, `boardPlayers`, `withBoard`, `CALC_BOARD`, `boardTwin`, `provisionalOn`, `autoBoardFor` / `leagueBoard` (the league's board), `viewBoard` / `rankBoard` / `ctxBoard` (the Rankings tab's), `adjMapFor(league, board)`, `SPM.boards()`, `SPM.leagueValues()`, `SPM.boardCheck()`; editing: `ACTIVE_BOARD` (`spm_edit_board`), `boardKey`, `renderBoardSwitch`, `scopeAll` / `inTier` / `tierKeyOf`, `histFor` / `snapsOf`.
  - Display helpers: `dv(p)` = value in the current context, `posLabel(p)` = position rank in the current context, `leagueView()` decides which. `adjOf(p)` = league-adjusted value whenever a format is set, on any tab (the calculator's `tv`).
  - Format debugging: `adjMapFor(league)` (adjusted values for any league object without touching `LG`), `formatSteps(p)` (base → scoring → TE premium → lineup & league size), `SPM.formatCheck()` (self-test, see §3).
- **Editor:**
  - `editor`, `draft`, `writeOrder`, `moveOverall`, `movePlayer`, `setValue`, `makeManual`.
  - Rankings rows and the My Team roster: `nflMark` (the NFL team as a tiny logo after the name; Oct 13 trial, My Team Oct 14), `nflTag` (the abbreviation, everywhere else).
  - Move to rank: `MV`, `mvOpen`, `mvTarget`, `mvApply` (the `#mv-pop` popover; applies through `moveOverall` / `movePlayer`).
  - Reversible edits: `editSession` (base tiers, standing moves, deliberate tiers; `spm_edit_session`), `deriveTiers`, `tierNameAfter`, `ownEdit`, `pruneTouched`, `pruneRevalued`; `SPM.edit` only with `window.__SPM_TEST_HOOKS` (tests).
  - Tier editing: `tierAction`, `shiftTiers`, `materializeTierNames`, `TIER_EMPTY`.
  - Saving and publishing: `saveLocal`, `publishLive`, `mergeInto`; positional changes on both formats at publish: `orderChanges`, `mirrorOn`, `applyPlan`, `openApply`, `adoptOther` (§2.16a).
  - Data columns: `EDIT_COLS`.
- **History:** `recordSave`, `saveHistory`, `addSnapshot`, `normalizeHistory`, `window.SPM` (used by `pipeline/snapshot_history.py`).
- **Sleeper/ESPN/Yahoo:** `SL_KEY`, `slGet`, `leagueTeams`, `espnToLeague`, `parseYahooSettings`, `activeData()`, `syncedLeague()`.
- **Custom format:** `FMT`, `FMT_DEFAULT`, `FMT_FIELDS`, `fmtLeague`, `FMT_SRC` (synced vs custom), `configText`.
- **Tabs:**
  - My Team: `renderMyTeam`.
  - League hub: `renderLeague` (`LEAGUE_SUBS`, `LT`), `powerHtml`, `teamExpand`, `standingsHtml`, `matchupsHtml` (`loadMatchups`, `nflGameState`, `etMs`), `rostersHtml` (`ensureRosters`, `rosterWeek`, `scheduleHtml`, `faabLeft`), `txHtml` (`loadTrades` loads every transaction type, `moveCard`, `tradeCard`, `evalTrade`, `valueAt`).
  - Trade Finder: `renderFinder`, `findTrades`, `findThree`.
  - Waiver Wire: `renderFA` (`faFit`, `waiverUntil`, `recentFormData`).
  - Calculator: `renderTrade`, `tradeModel`, `runModel`, `rosterContext`.
  - Player modal: `openPlayer`, `renderPlayer`, `ppSection`, `statsStamp`.
- **UI components:**
  - Dropdowns: `SpamSelect` (end of file), which turns every `<select>` into a themed dropdown.
  - Themed checkboxes and radios: global CSS.
  - Theme: `setTheme`, `spm_theme`.
  - Update prompt: `BUILD_ID` and `checkForUpdate`.
