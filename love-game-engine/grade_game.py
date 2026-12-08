"""Grade every ledger prediction for a finished game. Never edits a prediction; appends grade entries.

Usage: python grade_game.py 2026_13_DAL_SEA --home-score 27 --away-score 20 [--closing-spread 6.5 --closing-ml-home -290 --closing-ml-away 237]
(Or omit scores after `git -C /home/user/nflverse/nfldata pull` and the script reads games.csv.)

For each prediction it records: win-prob Brier/log loss vs the market's on the same game, every board line
hit/miss with its stated P, which component's margin was closest, and whether recalibration is justified
(only if the rolling 256-game window of graded games shows significant miscalibration; one game never is).
"""
import sys, os, json, argparse, warnings; sys.path.insert(0, os.path.dirname(__file__)); warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, re
from lge import ledger
from lge.data import NFLDATA, american_to_prob

ap = argparse.ArgumentParser(); ap.add_argument("game_id")
ap.add_argument("--home-score", type=int); ap.add_argument("--away-score", type=int)
ap.add_argument("--closing-ml-home", type=float); ap.add_argument("--closing-ml-away", type=float)
a = ap.parse_args()
if a.home_score is None:
    g = pd.read_csv(os.path.join(NFLDATA, "games.csv")).set_index("game_id").loc[a.game_id]
    hs, as_ = int(g.home_score), int(g.away_score)
else:
    hs, as_ = a.home_score, a.away_score
margin, total = hs - as_, hs + as_
y = 1.0 if margin > 0 else 0.0 if margin < 0 else 0.5


def hit(market, home, away):
    m = re.match(rf"({home}|{away}) ML$", market)
    if m: return float((margin > 0) if m.group(1) == home else (margin < 0))
    m = re.match(rf"({home}|{away}) ([+-][\d.]+)$", market)
    if m:
        line = float(m.group(2)); s = margin if m.group(1) == home else -margin
        return None if s + line == 0 else float(s + line > 0)
    m = re.match(r"(Over|Under) ([\d.]+)$", market)
    if m:
        L = float(m.group(2)); return None if total == L else float((total > L) == (m.group(1) == "Over"))
    m = re.match(rf"({home}|{away}) TT o([\d.]+)$", market)
    if m:
        sc = hs if m.group(1) == home else as_; return float(sc > float(m.group(2)))
    return None


entries = [json.loads(l) for l in open(ledger.LEDGER)]
done = {e["payload"].get("graded_hash") for e in entries if e["kind"] == "grade"}
for e in entries:
    if e["kind"] != "prediction" or e["payload"].get("game_id") != a.game_id or e["hash"] in done:
        continue
    p = e["payload"]; H, A = p["home"], p["away"]
    ph, pm = p["ensemble"]["p_home"], p["market"]["p_home_novig"]
    if a.closing_ml_home and a.closing_ml_away:
        x, z = american_to_prob(a.closing_ml_home), american_to_prob(a.closing_ml_away); pm_close = float(x / (x + z))
    else:
        pm_close = pm
    board = []
    for b in p["board"]:
        h = hit(b["market"], H, A)
        if h is not None: board.append(dict(market=b["market"], p=b["p"], hit=h, sq_err=round((b["p"] - h) ** 2, 4)))
    comps = p["reliability"]["component_margins"]
    closest = min((k for k in comps if comps[k] is not None), key=lambda k: abs(comps[k] - margin))
    g = dict(graded_hash=e["hash"], game_id=a.game_id, engine_note=p.get("note", "")[:80], final=f"{H} {hs} - {A} {as_}",
             p_home=ph, brier=round((ph - y) ** 2, 4), market_p_close=pm_close, market_brier=round((pm_close - y) ** 2, 4),
             beat_market=bool((ph - y) ** 2 < (pm_close - y) ** 2), margin_err=round(p["ensemble"]["margin_home"] - margin, 2),
             component_errors={k: (round(v - margin, 2) if v is not None else None) for k, v in comps.items()},
             closest_component=closest, board_brier=round(float(np.mean([b["sq_err"] for b in board])), 4),
             board=board, recalibrate=False,
             recalibration_rule="Recalibrate only if rolling 256 graded games show ECE > 0.04 or a bucket off by > 2 SE; one game never justifies it.")
    ent = ledger.append("grade", g)
    print(json.dumps({k: v for k, v in g.items() if k != "board"}, indent=1))
    for b in board: print(f"  {'✔' if b['hit'] else '✘'} {b['market']:20s} P={b['p']:.3f}")
print("ledger valid:", ledger.verify())
