"""Usage: python predict_game.py 2026_13_DAL_SEA [--log] [--spread 6.5 --total 51.5 --ml-home -290 --ml-away 237]
Rebuild features first (scripts_build_features.py) after `git pull` in nfldata. Market overrides let you
price with the live book number instead of nflverse's snapshot. --log appends to the immutable ledger."""
import sys, os, json, argparse, warnings; sys.path.insert(0, os.path.dirname(__file__)); warnings.filterwarnings("ignore")
import pandas as pd
from lge.predict import predict_game
from lge import ledger
from lge.data import american_to_prob
ap = argparse.ArgumentParser(); ap.add_argument("game_id"); ap.add_argument("--log", action="store_true")
ap.add_argument("--spread", type=float); ap.add_argument("--total", type=float)
ap.add_argument("--ml-home", type=float); ap.add_argument("--ml-away", type=float); ap.add_argument("--note", default="")
a = ap.parse_args()
H = os.path.dirname(os.path.abspath(__file__))
F = pd.read_parquet(f"{H}/data/cache/features.parquet")
i = F.index[F.game_id == a.game_id][0]
if a.spread is not None: F.loc[i, "spread_line"] = a.spread
if a.total is not None: F.loc[i, "total_line"] = a.total
if a.ml_home is not None and a.ml_away is not None:
    ph, pa = american_to_prob(a.ml_home), american_to_prob(a.ml_away)
    F.loc[i, ["home_moneyline", "away_moneyline", "mkt_p_home"]] = [a.ml_home, a.ml_away, ph / (ph + pa)]
r = predict_game(F, a.game_id)
r["engine"] = "love-game-engine v1"; r["note"] = a.note
print(json.dumps({k: v for k, v in r.items() if k != "board"}, indent=1, default=str))
for b in sorted(r["board"], key=lambda b: -b["p"]): print(f"  {b['market']:22s} {b['p']:.3f}  fair {b['fair']:+d}  [{b['kind']}]")
if a.log:
    e = ledger.append("prediction", r); print("ledger:", e["hash"][:12], e["logged_at_utc"])
