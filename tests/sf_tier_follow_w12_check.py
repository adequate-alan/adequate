"""AM SF PPR TE+ RB and WR tiers follow AM PPR's Week 12 tiers (Nov 25 preview): tiers and values of RBs and WRs only.

The alignment of CLAUDE.md 5.16 / 5.18 repeated after the Week 12 AM PPR update changed RB and WR tier boundaries:
every RB and WR that AM PPR ranks in its Tiers 1-12 (RB1-50, WR1-60) is grouped on the SF board as AM PPR groups him,
13 tiers per position with the Nov 14 names. Values are refitted from the SF board's own values, never copied from
AM PPR: one even % step inside a tier, never larger than AM PPR's step in that tier with AM PPR priced in SF's format;
every boundary at least 3% and twice the average inner step of the tiers beside it; no boundary wider than 1.5x AM
PPR's gap (no exception this week). QB and TE tiers and values, the unranked tail (RB51+, WR61+), Manual / Auto,
value-0 players, tag tiers and AM PPR are untouched.

Everything is priced from committed fixtures (tests/fixtures/sf-tier-follow-w12/: before.csv, after.csv, AM PPR as
published that day in ppr.csv, and approved.csv, the before / after list of the preview), with the game logs cut at
Week 11, so later publishes and games never break it. The fit itself: reports/sf-follow-ppr-tiers-2026-11-25/fit.py
in the project files.

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/sf_tier_follow_w12_check.py

1. The fixtures: same players, position ranks, sources; only rank, tier, tier name and value differ; QB, TE, Auto,
   value-0, tag-tier and tail values unchanged; every RB / WR value, tier, tier name and overall rank equals the
   previewed list; tier boundaries equal AM PPR's; even steps under the SF-format step cap; the boundary rule and the
   1.5x guideline; the reviewed boundaries and pairs; RB / WR totals.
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

STATS_WEEK = 11   # the pinned readings were recorded on the game logs through Week 11; later games would move the scoring-profile nudge
FIXTURES = "sf-tier-follow-w12"
EVENT_TS = "2026-11-25T07:50:00.000Z"
N_VALUES, N_RANKS, N_TIERS = 98, 135, 92
LAST_TIER = 12   # AM PPR's last ranked tier in Week 12
NAMES = {"RB": ["Elite RB1", "High RB1", "RB1", "Low RB1", "High RB2", "RB2", "Low RB2", "RB3/Flex", "Low RB3/Flex", "Flex depth", "Bench/Handcuff", "Bench Depth", "Deep bench"],
         "WR": ["Elite WR1", "High WR1", "WR1", "Low WR1", "High WR2", "WR2", "Low WR2", "WR3", "Low WR3", "Flex Play", "Shaky Flex", "Bench", "Deep bench"]}
# reviewed tier boundaries (upper player, lower player, gap %) and pairs AM PPR keeps in one tier
BOUNDARIES = (("James Cook III", "Bucky Irving", 8.7), ("Jonah Coleman", "Kyren Williams", 16.4), ("Jonathan Taylor", "Saquon Barkley", 16.4), ("DJ Moore", "Tetairoa McMillan", 18.5),
              ("Carnell Tate", "Stefon Diggs", 20.6), ("Jaylen Waddle", "Deebo Samuel SR.", 38.1), ("Keenan Allen", "Khalil Shakir", 50.3))
PAIRS = (("Chuba Hubbard", "Javonte Williams", 7.1), ("Bhaysul Tuten", "D'Andre Swift", 2.3), ("Cam Skattebo", "Ashton Jeanty", 2.5), ("Jameson Williams", "Garrett Wilson", 4.8),
         ("Jordyn Tyson", "KC Concepcion Jr.", 2.8), ("Jakobi Meyers", "Keenan Allen", 2.2), ("Khalil Shakir", "Omar Cooper Jr.", 3.2))
VALUES = {"Keenan Allen": 747, "Jakobi Meyers": 764, "Khalil Shakir": 371, "Stefon Diggs": 1812, "Christian McCaffrey": 8494, "Javonte Williams": 5820}   # the preview's named values
CAP_EXEMPT = set()   # no boundary past the 1.5x guideline this week
TRADES = (
    (("CeeDee Lamb",), ("Ja'Marr Chase",)), (("Bijan Robinson",), ("Christian McCaffrey",)), (("Malik Nabers",), ("Tee Higgins",)), (("Brock Bowers",), ("George Kittle",)),
    (("Christian McCaffrey",), ("Joe Burrow",)), (("Josh Jacobs",), ("Bo Nix",)), (("James Cook III",), ("Bucky Irving",)), (("Chuba Hubbard",), ("Javonte Williams",)),
    (("Jonah Coleman",), ("Kyren Williams",)), (("D'Andre Swift",), ("Chase Brown",)), (("Cam Skattebo",), ("Ashton Jeanty",)), (("Jonathan Taylor",), ("Saquon Barkley",)),
    (("Blake Corum",), ("Ollie Gordon II",)), (("DJ Moore",), ("Tetairoa McMillan",)), (("Carnell Tate",), ("Stefon Diggs",)), (("Stefon Diggs",), ("KC Concepcion Jr.",)),
    (("Jaylen Waddle",), ("Deebo Samuel SR.",)), (("Keenan Allen",), ("Khalil Shakir",)), (("Khalil Shakir",), ("Omar Cooper Jr.",)), (("Stefon Diggs",), ("Kyle Pitts Sr.",)),
    (("Tetairoa McMillan",), ("Cam Ward",)), (("Brock Bowers", "KC Concepcion Jr.", "Aaron Jones Sr."), ("Malik Nabers", "Luther Burden III", "Dalton Kincaid")),
    (("Keenan Allen", "Jakobi Meyers"), ("Jaylen Waddle",)), (("Javonte Williams",), ("Trey Mcbride",)),
)
PINS = {0: (-2.2, -2.2, "plain", "plain"), 1: (-10.5, -12.9, "plain", "plain"), 2: (4.0, 2.9, "plain", "plain"), 3: (49.3, 49.3, "plain", "plain"), 4: (23.9, 18.8, "plain", "plain"),
        5: (-45.4, -44.7, "plain", "plain"), 6: (18.1, 9.6, "plain", "plain"), 7: (22.6, 7.7, "plain", "plain"), 8: (3.8, 19.7, "plain", "plain"), 9: (2.0, 21.0, "plain", "plain"),
        10: (17.7, 2.0, "plain", "plain"), 11: (4.6, 12.5, "plain", "plain"), 12: (3.7, 10.5, "plain", "plain"), 13: (1.8, 16.8, "plain", "plain"), 14: (2.5, 12.0, "plain", "plain"),
        15: (12.0, 2.5, "plain", "plain"), 16: (12.5, 12.9, "plain", "plain"), 17: (1.0, 9.6, "plain", "plain"), 18: (4.2, 0.3, "plain", "plain"), 19: (26.4, 14.0, "plain", "plain"),
        20: (21.6, 7.9, "plain", "plain"), 21: (-8.4, -9.5, "split", "split"), 22: (-2.9, 4.7, "sensitive", "split"), 23: (-21.0, -7.9, "plain", "plain")}
# the review's wording and tolerances for this week (printed and checked by tests/sf_tier_follow_weekly.py)
WORDS = {'list': 'previewed list', 'equals': 'the previewed list', 'info_board': 'after board', 'boundary_word': 'previewed', 'values_label': 'Values named in the preview', 'cap_note': ''}
MOVERS = {'top': 'Keenan Allen', 'rest_from': 1, 'lo': -0.26, 'hi': 0.31, 'over': 0.255, 'count': 3, 'head': 'Three values move more than 25.5%', 'tail': 'nobody else beyond -26% / +31%'}   # the largest value moves the review accepted
QT_ROUND = {'one_point_under': 400, 'max_steps': 24, 'label': 'a point'}   # QB / TE rounding steps allowed (16 one-point steps here, e.g. Hunter Henry 47 -> 48 in 10-team 0 PPR TE premium +0.5)

if __name__ == "__main__":
    sf_tier_follow_weekly.main(types.SimpleNamespace(
        stats_week=STATS_WEEK, fixtures=FIXTURES, event_ts=EVENT_TS, last_tier=LAST_TIER, n_values=N_VALUES, n_ranks=N_RANKS, n_tiers=N_TIERS,
        names=NAMES, boundaries=BOUNDARIES, pairs=PAIRS, values=VALUES, cap_exempt=CAP_EXEMPT, trades=TRADES, pins=PINS,
        movers=MOVERS, qt_round=QT_ROUND, **WORDS))
