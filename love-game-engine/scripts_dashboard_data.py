"""Write dashboard/*.json ({rows, meta}) from the ledger and reports. Each file embeds this script."""
import json, os, pandas as pd, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); OUT = f"{H}/dashboard"; os.makedirs(OUT, exist_ok=True)
CODE = open(__file__).read()
def dump(name, rows, inp):
    rows = json.loads(pd.DataFrame(rows).replace({np.nan: None}).to_json(orient="records"))
    json.dump({"rows": rows, "meta": [{"label": "scripts_dashboard_data.py", "value": CODE, "type": "code", "lang": "python"},
                                      {"label": "Input", "value": inp}]}, open(f"{OUT}/{name}.json", "w"))
L = [json.loads(l) for l in open(f"{H}/predictions/ledger.jsonl")]
pred = {e["hash"][:12]: e for e in L if e["kind"] == "prediction"}
v11 = pred["6dd954fd6436"]["payload"]; v101 = pred["d6b14ec91abb"]["payload"]
v0 = json.load(open(f"{H}/predictions/2026-12-07_DAL_at_SEA_PREGAME_v0.json"))
dump("tonight", [
    dict(version="v0 house rules", logged_et="19:59", p_sea=0.661, margin=v0["blended"]["margin_home"], total=v0["blended"]["total"], record="git 10a6a6e"),
    dict(version="v1.0.1 component stack", logged_et="20:08", p_sea=v101["ensemble"]["p_home"], margin=v101["ensemble"]["margin_home"], total=v101["ensemble"]["total"], record="ledger d6b14ec91abb"),
    dict(version="v1.1 primary", logged_et="20:10", p_sea=v11["ensemble"]["p_home"], margin=v11["ensemble"]["margin_home"], total=v11["ensemble"]["total"], record="ledger 6dd954fd6436"),
    dict(version="Market (no-vig)", logged_et="pre-kick", p_sea=v11["market"]["p_home_novig"], margin=v11["market"]["spread_home"], total=v11["market"]["total"], record="DK search-reported"),
], "predictions/ledger.jsonl, predictions/2026-12-07_DAL_at_SEA_PREGAME_v0.json")
cm = v11["reliability"]["component_margins"]
dump("components", [dict(component=k, sea_margin=v) for k, v in cm.items()], "ledger 6dd954fd6436 reliability.component_margins")
dump("board", sorted(v11["board"], key=lambda b: -b["p"]), "ledger 6dd954fd6436 board (empirical simulation)")
w = pd.read_csv(f"{H}/reports/backtest_win.csv"); w["target"] = "win"
c = pd.read_csv(f"{H}/reports/backtest_cover.csv"); c["target"] = "cover"
o = pd.read_csv(f"{H}/reports/backtest_over.csv"); o["target"] = "over"
dump("backtest", pd.concat([w, c, o]), "reports/backtest_{win,cover,over}.csv (scripts_run_backtest.py)")
cb = pd.read_csv(f"{H}/reports/calibration_buckets.csv"); dump("calibration", cb, "reports/calibration_buckets.csv")
st = pd.read_csv(f"{H}/reports/season_stability.csv"); dump("seasons", st, "reports/season_stability.csv")
dump("sim", pd.read_csv(f"{H}/reports/sim_engine_test.csv"), "reports/sim_engine_test.csv")
dump("live", pd.read_csv(f"{H}/reports/live_wp_holdout.csv"), "reports/live_wp_holdout.csv")
dump("gates", pd.read_csv(f"{H}/reports/gate_test_close.csv"), "reports/gate_test_close.csv")
print(os.listdir(OUT))
