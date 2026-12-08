"""Ablation (drop one component from the stack), per-season stability, calibration buckets."""
import sys, os, warnings; sys.path.insert(0, os.path.dirname(__file__)); warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from lge.backtest import prep, logit, brier, DEV_FEATS
H = os.path.dirname(os.path.abspath(__file__))
D = prep(pd.read_parquet(f"{H}/data/cache/features.parquet"))
D = D[D.played & D.spr.notna() & D.kal_margin.notna()]
def wf(feats):
    ps = []
    for S in range(2010, 2027):
        tr, te = D[(D.season >= 2007) & (D.season < S)], D[D.season == S]
        X = lambda d: np.column_stack([logit(d.p_mkt.values)] + ([d[feats].fillna(0).values] if feats else []))
        Xtr, Xte = X(tr), X(te); mu, sd = Xtr.mean(0), Xtr.std(0) + 1e-9
        m = LogisticRegression(C=0.05, max_iter=2000).fit((Xtr - mu) / sd, (tr.result > 0).astype(int))
        ps.append(pd.Series(m.predict_proba((Xte - mu) / sd)[:, 1], index=te.index))
    return pd.concat(ps)
T = D[D.season >= 2010]; y = T.home_win.values
full = wf(DEV_FEATS); base = brier(full.values, y)
rows = [dict(variant="full stack", brier=base, delta=0.0), dict(variant="market only (refit)", brier=brier(wf([]).values, y), delta=None)]
for c in DEV_FEATS:
    b = brier(wf([f for f in DEV_FEATS if f != c]).values, y); rows.append(dict(variant=f"drop {c}", brier=b, delta=b - base))
ab = pd.DataFrame(rows); ab.loc[1, "delta"] = ab.loc[1, "brier"] - base
print(ab.to_string(index=False)); ab.to_csv(f"{H}/reports/ablation.csv", index=False)
T = T.assign(p_stack=full.values)
st = T.groupby("season").apply(lambda d: pd.Series(dict(n=len(d), market=brier(d.p_mkt.values, d.home_win.values),
                                                      stack=brier(d.p_stack.values, d.home_win.values))))
st["stack_minus_market"] = st["stack"] - st["market"]
print(st.round(4).to_string()); st.to_csv(f"{H}/reports/season_stability.csv")
print("seasons stack better:", int((st.stack_minus_market < 0).sum()), "of", len(st))
# calibration buckets on the favourite's probability
fav = np.maximum(T.p_stack, 1 - T.p_stack); won = np.where(T.p_stack >= 0.5, T.home_win, 1 - T.home_win)
favm = np.maximum(T.p_mkt, 1 - T.p_mkt); wonm = np.where(T.p_mkt >= 0.5, T.home_win, 1 - T.home_win)
bins = [0.5, 0.55, 0.65, 0.75, 0.85, 1.0]
cb = pd.DataFrame(dict(bucket=pd.cut(fav, bins), p=fav, won=won)).groupby("bucket").agg(n=("p", "size"), said=("p", "mean"), hit=("won", "mean"))
cbm = pd.DataFrame(dict(bucket=pd.cut(favm, bins), p=favm, won=wonm)).groupby("bucket").agg(n_mkt=("p", "size"), said_mkt=("p", "mean"), hit_mkt=("won", "mean"))
cal = pd.concat([cb, cbm], axis=1); print(cal.round(3).to_string()); cal.to_csv(f"{H}/reports/calibration_buckets.csv")
