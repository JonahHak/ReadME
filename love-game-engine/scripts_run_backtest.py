"""Run the walk-forward backtest and write reports/backtest_*.csv + reports/BACKTEST.md tables."""
import sys, os, warnings; sys.path.insert(0, os.path.dirname(__file__)); warnings.filterwarnings("ignore")
import pandas as pd, numpy as np
from lge.backtest import prep, walk_forward, score_table
H = os.path.dirname(os.path.abspath(__file__))
F = pd.read_parquet(f"{H}/data/cache/features.parquet")
R = walk_forward(prep(F))
R.to_parquet(f"{H}/data/cache/wf_results.parquet")
pd.set_option("display.width", 200); pd.set_option("display.float_format", lambda x: f"{x:.4f}")
win = score_table(R, ["market", "elo", "kalman", "epa", "ridge_std", "v0_house", "v0_kalman_fund",
                      "stack", "stack_ctx", "stack_pattern", "lgbm"], "home_win")
cov = score_table(R, ["cov_market", "cov_v0_house", "cov_stack", "cov_stack_ctx", "cov_pattern", "cov_lgbm"],
                  "home_cover", ref="cov_market")
ov = score_table(R, ["ov_market", "ov_v0_house", "ov_stack"], "over", ref="ov_market")
for n, t in (("win", win), ("cover", cov), ("over", ov)):
    print(f"\n== {n}\n", t.to_string(index=False)); t.to_csv(f"{H}/reports/backtest_{n}.csv", index=False)
# margin RMSE
for c in ["spr", "margin_blend"]:
    print(c, "RMSE", np.sqrt(((R[c] - R.result) ** 2).mean()).round(3), "MAE", (R[c] - R.result).abs().mean().round(3))
print(R.groupby("season")[["w_mkt", "fund_weight_kal", "fund_weight_elo"]].first().tail(6))
