"""(1) Simulation-engine test: Normal(13.5)/Normal(0.28*total) vs empirical conditional residual
bootstrap, scored on alt spreads, alt totals and team totals (the 'cushion' markets the house record
favours). Walk-forward: residual pools come only from prior seasons.
(2) Pre-registered gate test: does |component - closing spread| >= g predict covers? g in {1.5,2,3}."""
import sys, os, warnings; sys.path.insert(0, os.path.dirname(__file__)); warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from scipy.stats import norm, binomtest
from lge.backtest import brier, logloss, ece
H = os.path.dirname(os.path.abspath(__file__))
F = pd.read_parquet(f"{H}/data/cache/features.parquet")
D = F[F.played & F.spread_line.notna() & F.total_line.notna()].copy()
D["mres"] = D.result - D.spread_line; D["tres"] = D.total - D.total_line
D["hres"] = D.home_score - (D.total_line + D.spread_line) / 2
D["ares"] = D.away_score - (D.total_line - D.spread_line) / 2
ALT_M = np.arange(-17.5, 18, 1.0)     # home margin > spread + k   (half-points avoid pushes)
ALT_T = np.arange(-14.5, 15, 1.0)     # total > line + k
ALT_TT = np.arange(-10.5, 11, 1.0)    # team score > implied + k
rows = {k: [] for k in ["normal", "empirical", "emp_bucket"]}
ys = []
for S in range(2010, 2027):
    tr, te = D[(D.season < S) & (D.season >= 2002)], D[D.season == S]
    if te.empty: continue
    pool = tr[["mres", "tres", "hres", "ares", "spread_line", "total_line"]].values
    for _, g in te.iterrows():
        # actual outcomes on the grid
        y = np.concatenate([(g.result > g.spread_line + ALT_M), (g.total > g.total_line + ALT_T),
                            (g.home_score > (g.total_line + g.spread_line) / 2 + ALT_TT),
                            (g.away_score > (g.total_line - g.spread_line) / 2 + ALT_TT)]).astype(float)
        ys.append(y)
        # Normal (house v0 sim)
        sdt = 0.28 * g.total_line; sdtt = np.sqrt((13.5 ** 2 + sdt ** 2) / 4)
        pn = np.concatenate([1 - norm.cdf(ALT_M / 13.5), 1 - norm.cdf(ALT_T / sdt),
                             1 - norm.cdf(ALT_TT / sdtt), 1 - norm.cdf(ALT_TT / sdtt)])
        rows["normal"].append(pn)
        # empirical, all history
        def emp(P):
            return np.concatenate([(P[:, 0][:, None] > ALT_M).mean(0), (P[:, 1][:, None] > ALT_T).mean(0),
                                   (P[:, 2][:, None] > ALT_TT).mean(0), (P[:, 3][:, None] > ALT_TT).mean(0)])
        rows["empirical"].append(emp(pool))
        # empirical, conditioned on similar spread and total (keeps key-number structure per spread)
        sel = (np.abs(pool[:, 4] - g.spread_line) <= 1.5) & (np.abs(pool[:, 5] - g.total_line) <= 4)
        P = pool[sel] if sel.sum() >= 150 else pool[np.argsort(np.abs(pool[:, 4] - g.spread_line) / 3 +
                                                                np.abs(pool[:, 5] - g.total_line) / 8)[:150]]
        e1 = emp(P); e0 = emp(pool); w = len(P) / (len(P) + 300)   # shrink small buckets to global
        rows["emp_bucket"].append(w * e1 + (1 - w) * e0)
Y = np.array(ys)
nm, nt, ntt = len(ALT_M), len(ALT_T), len(ALT_TT)
segs = {"alt_spread": slice(0, nm), "alt_total": slice(nm, nm + nt), "team_totals": slice(nm + nt, nm + nt + 2 * ntt)}
res = []
for k, v in rows.items():
    P = np.array(v)
    for sname, sl in segs.items():
        p, y = P[:, sl].ravel(), Y[:, sl].ravel()
        hi = (p >= 0.70) & (p <= 0.90)   # the 'cushion' zone the house record trades in
        res.append(dict(sim=k, market=sname, n=len(y), brier=brier(p, y), logloss=logloss(p, y), ece=ece(p, y),
                        cushion_zone_pred=p[hi].mean(), cushion_zone_hit=y[hi].mean(), cushion_n=int(hi.sum())))
res = pd.DataFrame(res); print(res.to_string(index=False)); res.to_csv(f"{H}/reports/sim_engine_test.csv", index=False)

# ---- (2) pre-registered gates vs CLOSING spread, 2010-2026
g2 = []
T = D[D.season >= 2010]
for comp in ["elo_margin", "kal_margin", "ridge_margin"]:
    for gate in (1.5, 2.0, 3.0):
        d = T[comp] - T.spread_line
        sel = (d.abs() >= gate) & (T.result != T.spread_line) & d.notna()
        win = ((d > 0) & (T.result > T.spread_line)) | ((d < 0) & (T.result < T.spread_line))
        w, n = int((win & sel).sum()), int(sel.sum())
        g2.append(dict(component=comp, gate=gate, wins=w, n=n, rate=w / n,
                       p_vs_50=binomtest(w, n, 0.5, alternative="greater").pvalue,
                       p_vs_breakeven_5238=binomtest(w, n, 0.5238, alternative="greater").pvalue))
g2 = pd.DataFrame(g2); print(g2.to_string(index=False)); g2.to_csv(f"{H}/reports/gate_test_close.csv", index=False)
print("Bonferroni threshold for 9 tests at 0.05:", round(0.05 / 9, 4))
