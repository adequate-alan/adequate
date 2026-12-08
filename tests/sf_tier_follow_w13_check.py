"""AM SF PPR TE+ RB and WR tiers follow AM PPR's Week 13 tiers (Dec 2 preview): tiers and values of RBs and WRs only.

The alignment of CLAUDE.md 5.16 / 5.18 / 5.20 repeated after the Week 13 AM PPR update changed RB and WR tier boundaries:
every RB and WR that AM PPR ranks in its Tiers 1-12 (RB1-51, WR1-60) is grouped on the SF board as AM PPR groups him,
13 tiers per position with the Nov 14 names, as in Week 12. Values are refitted from the SF board's own values, never copied from
AM PPR: one even % step inside a tier, never larger than AM PPR's step in that tier with AM PPR priced in SF's format;
every boundary at least 3% and twice the average inner step of the tiers beside it; no boundary wider than 1.5x AM
PPR's gap (no exception this week). QB and TE tiers and values, the unranked tail (RB52+, WR61+), Manual / Auto,
value-0 players, tag tiers and AM PPR are untouched.

Everything is priced from committed fixtures (tests/fixtures/sf-tier-follow-w13/: before.csv, after.csv, AM PPR as
published that day in ppr.csv, and approved.csv, the before / after list of the preview), with the game logs cut at
Week 12, so later publishes and games never break it. The fit itself: reports/sf-follow-ppr-tiers-2026-12-02/fit.py
in the project files.

Run from the repo root:  CHROMIUM=/path/to/chromium python3 tests/sf_tier_follow_w13_check.py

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

STATS_WEEK = 12   # the pinned readings were recorded on the game logs through Week 12; later games would move the scoring-profile nudge
FIXTURES = "sf-tier-follow-w13"
EVENT_TS = "2026-12-02T11:45:00.000Z"
N_VALUES, N_RANKS, N_TIERS = 95, 107, 22
LAST_TIER = 12   # AM PPR's last ranked tier in Week 13
NAMES = {"RB": ["Elite RB1", "High RB1", "RB1", "Low RB1", "High RB2", "RB2", "Low RB2", "RB3/Flex", "Low RB3/Flex", "Flex depth", "Bench/Handcuff", "Bench Depth", "Deep bench"],
         "WR": ["Elite WR1", "High WR1", "WR1", "Low WR1", "High WR2", "WR2", "Low WR2", "WR3", "Low WR3", "Flex Play", "Shaky Flex", "Bench", "Deep bench"]}
# reviewed tier boundaries (upper player, lower player, gap %) and pairs AM PPR keeps in one tier
BOUNDARIES = (('Jahmyr Gibbs', 'Christian McCaffrey', 15.6), ('Kenneth Walker III', 'James Cook III', 12.8), ('Bucky Irving', 'Javonte Williams', 13.9), ('Jonah Coleman', "D'Andre Swift", 18.6),
              ('Jonathan Taylor', 'Blake Corum', 14.1), ('Bhaysul Tuten', 'Rhamondre Stevenson', 16.0), ('Chase Brown', 'Breece Hall', 18.3), ('Quinshon Judkins', 'Emmet Johnson', 20.4),
              ('Chris Rodriguez', 'Aaron Jones Sr.', 28.1), ('Samaje Perine', 'Woody Marks', 26.1), ('Alvin Kamara', 'Rachaad White', 2.8), ('Jaxon Smith-Njigba', 'CeeDee Lamb', 10.4),
              ("Ja'Marr Chase", 'Amon-Ra St. Brown', 8.0), ('Amon-Ra St. Brown', 'Justin Jefferson', 15.4), ('Matthew Golden', 'George Pickens', 12.9), ('Tee Higgins', 'DeVonta Smith', 8.9),
              ('Mike Evans', 'Carnell Tate', 13.0), ('Garrett Wilson', 'Stefon Diggs', 24.7), ('Emeka Egbuka', 'Ladd McConkey', 34.3), ('Makai Lemon', 'Khalil Shakir', 54.9),
              ('Chimere Dike', 'Ryan Flournoy', 6.4), ('Jordan Addison', 'Brian Thomas Jr.', 3.3))
PAIRS = (('Christian McCaffrey', 'Kenneth Walker III', 5.0), ('James Cook III', 'Bucky Irving', 5.6), ('Javonte Williams', 'Jonah Coleman', 2.4), ("D'Andre Swift", 'Jonathan Taylor', 2.0),
         ('Blake Corum', 'Bhaysul Tuten', 19.6), ('Rhamondre Stevenson', 'Chase Brown', 9.0), ('Breece Hall', 'Quinshon Judkins', 17.3), ('Emmet Johnson', 'Chris Rodriguez', 14.3),
         ('Aaron Jones Sr.', 'Samaje Perine', 38.4), ('Woody Marks', 'Alvin Kamara', 10.2), ('CeeDee Lamb', "Ja'Marr Chase", 2.3), ('Justin Jefferson', 'Matthew Golden', 7.4),
         ('George Pickens', 'Tee Higgins', 8.3), ('DeVonta Smith', 'Mike Evans', 19.2), ('Carnell Tate', 'Garrett Wilson', 16.4), ('Stefon Diggs', 'Emeka Egbuka', 26.3),
         ('Ladd McConkey', 'Makai Lemon', 15.7), ('Khalil Shakir', 'Chimere Dike', 17.3), ('Ryan Flournoy', 'Jordan Addison', 1.4), ('Brian Thomas Jr.', 'Devaughn Vele', 13.2))
VALUES = {"Kenneth Walker III": 8018, "Ladd McConkey": 944, "Jaylen Waddle": 924, "Josh Downs": 904, "Denzel Boston": 885, "Josh Cameron": 867, "Caleb Douglas": 848, "DK Metcalf": 830,
          "Keenan Allen": 813, "Makai Lemon": 796, "Rico Dowdle": 506, "Samaje Perine": 476, "Alvin Kamara": 316, "Rachaad White": 307}   # the values Alan approved by name (Dec 2)
CAP_EXEMPT = set()   # no boundary past the 1.5x guideline this week
TRADES = (
    (("CeeDee Lamb",), ("Ja'Marr Chase",)), (("Bijan Robinson",), ("Christian McCaffrey",)), (("Malik Nabers",), ("Tee Higgins",)), (("Brock Bowers",), ("George Kittle",)),
    (("Christian McCaffrey",), ("Joe Burrow",)), (("Josh Jacobs",), ("Bo Nix",)), (("James Cook III",), ("Bucky Irving",)), (("Chuba Hubbard",), ("Javonte Williams",)),
    (("Jonah Coleman",), ("Kyren Williams",)), (("D'Andre Swift",), ("Chase Brown",)), (("Cam Skattebo",), ("Ashton Jeanty",)), (("Jonathan Taylor",), ("Saquon Barkley",)),
    (("Blake Corum",), ("Ollie Gordon II",)), (("DJ Moore",), ("Tetairoa McMillan",)), (("Carnell Tate",), ("Stefon Diggs",)), (("Stefon Diggs",), ("KC Concepcion Jr.",)),
    (("Jaylen Waddle",), ("Deebo Samuel SR.",)), (("Keenan Allen",), ("Khalil Shakir",)), (("Khalil Shakir",), ("Omar Cooper Jr.",)), (("Stefon Diggs",), ("Kyle Pitts Sr.",)),
    (("Tetairoa McMillan",), ("Cam Ward",)), (("Brock Bowers", "KC Concepcion Jr.", "Aaron Jones Sr."), ("Malik Nabers", "Luther Burden III", "Dalton Kincaid")),
    (("Keenan Allen", "Jakobi Meyers"), ("Jaylen Waddle",)), (("Javonte Williams",), ("Trey Mcbride",)),
    # WR34-42, the tier Alan reviewed closely: the boundary above and below, inside the tier, and against other positions
    (("Emeka Egbuka",), ("Ladd McConkey",)), (("Ladd McConkey",), ("Makai Lemon",)), (("Jaylen Waddle",), ("Josh Downs",)), (("Josh Downs",), ("Denzel Boston",)),
    (("Makai Lemon",), ("Khalil Shakir",)), (("Makai Lemon",), ("Dallas Goedert",)), (("Makai Lemon",), ("Aaron Jones Sr.",)), (("Ladd McConkey",), ("Chris Rodriguez",)),
    (("Josh Downs", "Makai Lemon"), ("Stefon Diggs",)), (("Jaylen Waddle", "Ladd McConkey"), ("Emeka Egbuka",)),
)
PINS = {0: (2.2, 2.3, "plain", "plain"), 1: (-5.4, -2.6, "plain", "plain"), 2: (39.1, 31.8, "plain", "plain"), 3: (49.7, 49.7, "plain", "plain"), 4: (18.8, 18.1, "plain", "plain"),
        5: (13.8, 14.3, "plain", "plain"), 6: (18.0, 5.9, "plain", "plain"), 7: (16.0, 19.6, "plain", "plain"), 8: (50.9, 51.2, "plain", "plain"), 9: (54.4, 55.4, "plain", "plain"),
        10: (-44.3, -47.6, "plain", "plain"), 11: (65.3, 65.5, "plain", "plain"), 12: (67.6, 52.5, "plain", "plain"), 13: (6.8, 5.2, "plain", "plain"), 14: (32.7, 29.2, "plain", "plain"),
        15: (14.5, 4.8, "plain", "plain"), 16: (-3.1, -14.3, "plain", "plain"), 17: (9.9, 11.6, "plain", "plain"), 18: (0.5, 0.6, "plain", "plain"), 19: (13.8, 5.3, "plain", "plain"),
        20: (-44.6, -41.1, "plain", "plain"), 21: (-3.7, -0.6, "split", "sensitive"), 22: (25.4, 39.1, "tempered", "tempered"), 23: (-8.2, -10.9, "plain", "plain"), 24: (1.0, 12.6, "plain", "plain"),
        25: (26.2, 3.8, "plain", "plain"), 26: (1.0, 0.5, "plain", "plain"), 27: (12.8, 0.5, "plain", "plain"), 28: (0.3, 11.1, "plain", "plain"), 29: (-5.3, 5.5, "plain", "plain"),
        30: (-10.5, 0.6, "plain", "plain"), 31: (7.6, -3.3, "plain", "plain"), 32: (-14.9, -6.3, "widened", "widened"), 33: (33.6, 11.0, "tempered", "sensitive")}
# the review's wording and tolerances for this week (printed and checked by tests/sf_tier_follow_weekly.py)
WORDS = {'list': 'previewed list', 'equals': 'the previewed list', 'info_board': 'after board', 'boundary_word': 'previewed', 'values_label': 'Values named in the preview', 'cap_note': ''}
MOVERS = {'top': 'Makai Lemon', 'rest_from': 6, 'lo': -0.16, 'hi': 0.13, 'over': 0.25, 'count': 6, 'head': 'Six values move more than 25%', 'tail': 'nobody else beyond -16% / +13%'}   # the largest value moves the review accepted
QT_ROUND = {'one_point_under': 400, 'max_steps': 24, 'label': 'a point'}   # QB / TE rounding steps allowed (none this week; Week 12 had 16)

if __name__ == "__main__":
    sf_tier_follow_weekly.main(types.SimpleNamespace(
        stats_week=STATS_WEEK, fixtures=FIXTURES, event_ts=EVENT_TS, last_tier=LAST_TIER, n_values=N_VALUES, n_ranks=N_RANKS, n_tiers=N_TIERS,
        names=NAMES, boundaries=BOUNDARIES, pairs=PAIRS, values=VALUES, cap_exempt=CAP_EXEMPT, trades=TRADES, pins=PINS,
        movers=MOVERS, qt_round=QT_ROUND, **WORDS))
