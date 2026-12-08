"""AM SF PPR TE+ RB and WR tiers follow AM PPR's Week 11 tiers (Alan, Nov 18): tiers and values of RBs and WRs only.

The Nov 14 alignment (tests/sf_tier_follow_check.py, CLAUDE.md 5.16) repeated after the Week 11 AM PPR update changed
RB and WR tier boundaries: every RB and WR that AM PPR ranks in its Tiers 1-11 (RB1-50, WR1-60) is grouped on the SF
board as AM PPR groups him, 12 tiers per position with the names Alan approved. Values are refitted from the SF
board's own values, never copied from AM PPR: one even % step inside a tier, never larger than AM PPR's step in that
tier with AM PPR priced in SF's format; every boundary at least 3% and twice the average inner step of the tiers
beside it; no boundary wider than 1.5x AM PPR's gap, except Denzel Boston -> Caleb Douglas (WR37 | WR38), which Alan
set to 40.0% (AM PPR 15.9%; the unconstrained fit gave 49%, the 1.5x guideline would lift WR38-43 by 30-70%). QB and TE
tiers and values, the unranked tail (RB51+, WR61+), Manual / Auto, value-0 players, tag tiers and AM PPR are untouched.

Everything is priced from committed fixtures (tests/fixtures/sf-tier-follow-w11/: before.csv, after.csv, AM PPR as
published that day in ppr.csv, and approved.csv, the before / after list Alan reviewed), with the game logs cut at
Week 10, so later publishes and games never break it.

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/sf_tier_follow_w11_check.py

1. The fixtures: same players, position ranks, sources; only rank, tier, tier name and value differ; QB, TE, Auto,
   value-0, tag-tier and tail values unchanged; every RB / WR value, tier, tier name and overall rank equals the
   approved list; tier boundaries equal AM PPR's; even steps under the SF-format step cap; the boundary rule and the
   1.5x guideline with Alan's exception; the approved boundaries, pairs and named values; RB / WR totals.
2. Over 108 formats: the SF board's own format gives exactly the saved values; every 1QB format (AM PPR) is identical;
   every QB and TE league-adjusted value is the same in every Superflex / 2QB format; board-0 players read 0; values
   never rise down a position; RB / WR weekly starters keep their total within 3.5%.
3. Representative trades in the board's own format, pinned before and after.
4. SPM.formatCheck() and SPM.boardCheck() pass on the after board. The published history event and snapshot equal the
   fixtures. No page errors.
"""
import os, sys, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sf_tier_follow_weekly

STATS_WEEK = 10   # the pinned readings were recorded on the game logs through Week 10; later games would move the scoring-profile nudge
FIXTURES = "sf-tier-follow-w11"
EVENT_TS = "2026-11-18T19:20:00.000Z"
N_VALUES, N_RANKS, N_TIERS = 102, 112, 125
LAST_TIER = 11   # AM PPR's last ranked tier in Week 11
NAMES = {"RB": ["Elite RB1", "High RB1", "RB1", "Low RB1", "High RB2", "RB2", "Low RB2", "RB3/Flex", "Low RB3/Flex", "Flex depth", "Bench/Handcuff", "Deep bench"],
         "WR": ["Elite WR1", "High WR1", "WR1", "Low WR1", "High WR2", "WR2", "Low WR2", "WR3", "Low WR3", "Flex Play", "Shaky Flex", "Deep bench"]}
# tier boundaries Alan approved (upper player, lower player, gap %) and pairs AM PPR keeps in one tier
BOUNDARIES = (("Denzel Boston", "Caleb Douglas", 40.0), ("Stefon Diggs", "KC Concepcion Jr.", 17.3), ("Makai Lemon", "Tank Dell", 33.1), ("Woody Marks", "Kaelon Black", 42.7), ("Cam Skattebo", "Tony Pollard", 20.1))
PAIRS = (("Ja'Marr Chase", "CeeDee Lamb", 3.1), ("Christian McCaffrey", "Kenneth Walker III", 3.0), ("Caleb Douglas", "Keenan Allen", 7.7), ("Rachaad White", "Woody Marks", 3.5), ("Jaylen Waddle", "Denzel Boston", 4.2))
VALUES = {"Woody Marks": 634, "Caleb Douglas": 744, "Keenan Allen": 687, "Ladd McConkey": 633, "Makai Lemon": 499}   # named in Alan's approval
CAP_EXEMPT = {("WR", 37)}   # Alan, Nov 18: Boston -> Douglas 40.0%
TRADES = (
    (("CeeDee Lamb",), ("Ja'Marr Chase",)), (("Bijan Robinson",), ("Christian McCaffrey",)), (("Malik Nabers",), ("Tee Higgins",)), (("Brock Bowers",), ("Trey Mcbride",)),
    (("Christian McCaffrey",), ("Joe Burrow",)), (("Josh Jacobs",), ("Bo Nix",)), (("Nico Collins",), ("George Kittle",)), (("Cam Skattebo",), ("Dalton Kincaid",)),
    (("Brock Bowers", "KC Concepcion Jr.", "Aaron Jones Sr."), ("Malik Nabers", "Luther Burden III", "Dalton Kincaid")), (("Malik Willis", "Blake Corum"), ("Geno Smith",)),
    (("Denzel Boston",), ("Caleb Douglas",)), (("Caleb Douglas",), ("Keenan Allen",)), (("KC Concepcion Jr.",), ("T.J. Hockenson",)), (("Jalen Coker",), ("Geno Smith",)),
    (("Denzel Boston",), ("Dallas Goedert",)), (("Caleb Douglas",), ("Brenton Strange",)), (("Keenan Allen", "Ladd McConkey"), ("Denzel Boston",)), (("Makai Lemon",), ("Mark Andrews",)),
    (("Woody Marks",), ("Brenton Strange",)), (("Stefon Diggs",), ("Kyle Pitts Sr.",)), (("Jordyn Tyson",), ("Cam Ward",)), (("Stefon Diggs",), ("KC Concepcion Jr.",)), (("Makai Lemon",), ("Tank Dell",)),
)
PINS = {0: (-2.5, -3.2, "plain", "plain"), 1: (-17.0, -10.5, "plain", "plain"), 2: (4.7, 4.0, "plain", "plain"), 3: (12.3, 12.3, "plain", "plain"), 4: (35.3, 23.9, "plain", "plain"),
        5: (-41.9, -45.2, "plain", "plain"), 6: (2.9, 4.7, "plain", "plain"), 7: (8.0, 23.7, "plain", "plain"), 8: (-12.2, -13.4, "split", "split"), 9: (47.0, 50.3, "tempered", "tempered"),
        10: (0.8, 12.5, "plain", "plain"), 11: (13.8, 1.4, "plain", "plain"), 12: (0.4, -2.4, "plain", "plain"), 13: (3.6, -1.1, "plain", "plain"), 14: (-3.2, -0.5, "plain", "plain"),
        15: (10.5, 1.6, "plain", "plain"), 16: (-1.3, 2.0, "sensitive", "evened"), 17: (-3.8, 0.2, "plain", "plain"), 18: (-7.7, -1.2, "plain", "plain"), 19: (-2.5, 2.6, "plain", "plain"),
        20: (24.1, 8.7, "plain", "plain"), 21: (1.7, 9.6, "plain", "plain"), 22: (0.2, 4.1, "plain", "plain")}
# the review's wording and tolerances for this week (printed and checked by tests/sf_tier_follow_weekly.py)
WORDS = {'list': 'approved list', 'equals': 'the list Alan approved', 'info_board': 'approved board', 'boundary_word': 'approved', 'values_label': "Values named in Alan's approval", 'cap_note': ', except Boston -> Douglas at 40.0%'}
MOVERS = {'top': 'Woody Marks', 'rest_from': 1, 'lo': -0.33, 'hi': 0.47, 'over': 0.25, 'count': 3, 'head': 'Three values move more than 25%', 'tail': 'nobody else beyond -33% / +47%'}   # the largest value moves the review accepted
QT_ROUND = {'one_point_under': 100, 'max_steps': 12, 'label': 'a point or two'}   # QB / TE rounding steps allowed (CI, Nov 14: AJ Barner 579 -> 580 and Eli Raridon 577 -> 579 in 14-team 0 PPR TE premium +1.0; none on other browser builds)

if __name__ == "__main__":
    sf_tier_follow_weekly.main(types.SimpleNamespace(
        stats_week=STATS_WEEK, fixtures=FIXTURES, event_ts=EVENT_TS, last_tier=LAST_TIER, n_values=N_VALUES, n_ranks=N_RANKS, n_tiers=N_TIERS,
        names=NAMES, boundaries=BOUNDARIES, pairs=PAIRS, values=VALUES, cap_exempt=CAP_EXEMPT, trades=TRADES, pins=PINS,
        movers=MOVERS, qt_round=QT_ROUND, **WORDS))
