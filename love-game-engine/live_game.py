"""Live win probability for an in-progress game, logged to the ledger as kind='live'.

Usage:
  python live_game.py --home SEA --away DAL --home-score 7 --away-score 3 --qtr 2 --clock 8:31 \
      --poss SEA --down 1 --togo 10 --yardline 65 --home-to 3 --away-to 3 --spread 6.5 [--live-ml-home -500 --live-ml-away 375]
yardline = yards from the end zone the possession team is attacking (75 = its own 25).

Output: model WP (trained 2006-23, holdout Brier 0.151 vs nflfastR vegas_wp 0.149), the live market's
no-vig WP if given, and the 50/50 blend from the house LIVE MODE rule. The live blend is NOT backtested
(no historical live odds in the dataset); it is shown as a convention, not as validated edge.
"""
import sys, os, argparse, json, warnings; sys.path.insert(0, os.path.dirname(__file__)); warnings.filterwarnings("ignore")
from lge.live import live_wp
from lge.data import american_to_prob
from lge import ledger

ap = argparse.ArgumentParser()
for k in ("home", "away", "poss", "clock"): ap.add_argument(f"--{k}", required=True)
for k in ("home-score", "away-score", "qtr"): ap.add_argument(f"--{k}", type=int, required=True)
ap.add_argument("--down", type=int, default=1); ap.add_argument("--togo", type=int, default=10)
ap.add_argument("--yardline", type=int, default=75); ap.add_argument("--home-to", type=int, default=3)
ap.add_argument("--away-to", type=int, default=3); ap.add_argument("--spread", type=float, default=0.0)
ap.add_argument("--home-receives-2h", action="store_true"); ap.add_argument("--no-log", action="store_true")
ap.add_argument("--live-ml-home", type=float); ap.add_argument("--live-ml-away", type=float)
a = ap.parse_args()
wp = live_wp(a.home, a.away, a.home_score, a.away_score, a.qtr, a.clock, a.poss, a.down, a.togo, a.yardline,
             a.home_to, a.away_to, a.spread, a.home_receives_2h)
out = dict(state=f"{a.away} {a.away_score} @ {a.home} {a.home_score}, Q{a.qtr} {a.clock}, {a.poss} ball {a.down}&{a.togo} at {a.yardline} to go",
           model_wp_home=round(wp, 4))
if a.live_ml_home and a.live_ml_away:
    x, z = float(american_to_prob(a.live_ml_home)), float(american_to_prob(a.live_ml_away))
    out["market_wp_home"] = round(x / (x + z), 4); out["blend_50_50"] = round((wp + out["market_wp_home"]) / 2, 4)
print(json.dumps(out, indent=1))
if not a.no_log:
    print("ledger:", ledger.append("live", out)["hash"][:12])
