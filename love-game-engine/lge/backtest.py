"""Walk-forward backtest: for each test season S, every learned map/ensemble is fit ONLY on seasons
< S (component ratings are already online/leak-free). Identical test games for every model.

Targets: home win (P), home cover of the CLOSING spread (P), over the CLOSING total (P), margin.
Metrics: Brier, log loss, ECE, accuracy; block-bootstrap (by season-week) CI for Brier vs market.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression, LinearRegression
import lightgbm as lgb

EPS = 1e-6
logit = lambda p: np.log(np.clip(p, EPS, 1 - EPS) / (1 - np.clip(p, EPS, 1 - EPS)))


def brier(p, y): return float(np.mean((p - y) ** 2))
def logloss(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
def ece(p, y, bins=10):
    b = np.clip((p * bins).astype(int), 0, bins - 1); e = 0.0
    for k in range(bins):
        m = b == k
        if m.any(): e += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(e)


def prep(F: pd.DataFrame) -> pd.DataFrame:
    D = F.copy()
    D["spr"] = D.spread_line
    # market win prob: de-vigged ML; if missing, fall back to the spread through a fixed probit
    D["p_mkt"] = D.mkt_p_home.where(D.mkt_p_home.between(0.01, 0.99), norm.cdf(D.spr / 13.5))
    D["elo_dev"] = D.elo_margin - D.spr
    D["kal_dev"] = D.kal_margin - D.spr
    D["ridge_dev"] = (D.ridge_margin - D.spr)
    D["kal_tot_dev"] = D.kal_total - D.total_line
    return D


WIN_FEATS = {
    "elo": ["elo_margin"], "kalman": ["kal_margin"], "epa": ["epa_net", "epa_pass_net"],
    "ridge_std": ["ridge_margin"],
}
DEV_FEATS = ["elo_dev", "kal_dev", "epa_net", "epa_pass_net"]
CTX_FEATS = ["rest_diff", "primetime", "div_game", "wind_f", "cold", "outdoor", "qb_change_home",
             "qb_change_away", "playoff"]
PAT_FEATS = ["ats8_diff", "streak_diff"]


def _lr(X, y, C=1.0):
    return LogisticRegression(C=C, max_iter=2000).fit(X, y)


def _std(Xtr, Xte):
    mu, sd = Xtr.mean(0), Xtr.std(0) + 1e-9
    return (Xtr - mu) / sd, (Xte - mu) / sd


def walk_forward(D: pd.DataFrame, first_test=2010, last_test=2026, train_from=2007):
    rows = []
    D = D[D.played & D.spr.notna() & D.total_line.notna() & D.kal_margin.notna()].copy()
    D["ridge_margin_f"] = D.ridge_margin.fillna(D.spr)  # v0 falls back to market early-season
    for S in range(first_test, last_test + 1):
        tr = D[(D.season >= train_from) & (D.season < S)]
        te = D[D.season == S].copy()
        if te.empty: continue
        ytr_w = (tr.result > 0).astype(int).values  # ties ~0.3%: scored 0.5 at eval
        out = pd.DataFrame(index=te.index)
        # --- market
        out["market"] = te.p_mkt.values
        # --- single components (logistic map from rating -> P(win), fit on past)
        for name, cols in WIN_FEATS.items():
            Xtr, Xte = tr[cols].fillna(0).values, te[cols].fillna(0).values
            out[name] = _lr(Xtr, ytr_w).predict_proba(Xte)[:, 1]
        # --- v0 house rules replay (65/35 blend with season-to-date ridge, Normal 13.5, 20% shrink)
        mblend = 0.65 * te.spr + 0.35 * te.ridge_margin_f
        out["v0_house"] = (0.8 * norm.cdf(mblend / 13.5) + 0.2 * te.p_mkt).values
        # --- fixed 65/35 rule but with the BEST fundamentals (Kalman points) instead of ridge
        mb2 = 0.65 * te.spr + 0.35 * te.kal_margin
        out["v0_kalman_fund"] = (0.8 * norm.cdf(mb2 / 13.5) + 0.2 * te.p_mkt).values
        # --- stacked ensemble: market logit + component deviations (+context), L2, fit on past
        for tag, feats in (("stack", DEV_FEATS), ("stack_ctx", DEV_FEATS + CTX_FEATS),
                           ("stack_pattern", DEV_FEATS + PAT_FEATS)):
            Xtr = np.column_stack([logit(tr.p_mkt.values), tr[feats].fillna(0).values])
            Xte = np.column_stack([logit(te.p_mkt.values), te[feats].fillna(0).values])
            Xtr_s, Xte_s = _std(Xtr, Xte)
            out[tag] = _lr(Xtr_s, ytr_w, C=0.05).predict_proba(Xte_s)[:, 1]
        # --- gradient boosting (LightGBM) on everything, heavily regularised
        feats = ["spr", "total_line"] + DEV_FEATS + CTX_FEATS + PAT_FEATS + ["week"]
        m = lgb.LGBMClassifier(n_estimators=200, learning_rate=0.03, num_leaves=7, min_child_samples=80,
                               subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=5.0,
                               verbose=-1)
        m.fit(tr[feats], ytr_w)
        out["lgbm"] = m.predict_proba(te[feats])[:, 1]

        # ===== cover of the closing spread (market baseline = 0.5) =====
        cv_tr = tr[tr.home_cover.notna()]
        yc = cv_tr.home_cover.astype(int).values
        out["cov_market"] = 0.5
        for tag, feats in (("cov_stack", DEV_FEATS), ("cov_stack_ctx", DEV_FEATS + CTX_FEATS),
                           ("cov_pattern", PAT_FEATS)):
            Xtr_s, Xte_s = _std(cv_tr[feats].fillna(0).values, te[feats].fillna(0).values)
            out[tag] = _lr(Xtr_s, yc, C=0.05).predict_proba(Xte_s)[:, 1]
        out["cov_v0_house"] = 0.8 * norm.cdf(((mblend - te.spr) / 13.5).values) + 0.2 * 0.5
        mc = lgb.LGBMClassifier(n_estimators=150, learning_rate=0.02, num_leaves=5, min_child_samples=120,
                                subsample=0.8, subsample_freq=1, reg_lambda=10.0, verbose=-1)
        cfe = ["spr", "total_line"] + DEV_FEATS + CTX_FEATS + PAT_FEATS
        mc.fit(cv_tr[cfe], yc)
        out["cov_lgbm"] = mc.predict_proba(te[cfe])[:, 1]

        # ===== over the closing total =====
        ov_tr = tr[tr.over.notna()]
        yo = ov_tr.over.astype(int).values
        out["ov_market"] = 0.5
        tfe = ["kal_tot_dev", "epa_off", "wind_f", "cold", "outdoor"]
        Xtr_s, Xte_s = _std(ov_tr[tfe].fillna(0).values, te[tfe].fillna(0).values)
        out["ov_stack"] = _lr(Xtr_s, yo, C=0.05).predict_proba(Xte_s)[:, 1]
        mt = 0.65 * te.total_line + 0.35 * te.kal_total
        out["ov_v0_house"] = 0.8 * norm.cdf(((mt - te.total_line) / (0.28 * te.total_line)).values) + 0.1

        # ===== margin: optimal walk-forward weight on fundamentals =====
        lr = LinearRegression().fit(tr[["spr", "kal_margin", "elo_margin"]].values, tr.result.values)
        out["margin_blend"] = lr.predict(te[["spr", "kal_margin", "elo_margin"]].values)
        out["fund_weight_kal"] = lr.coef_[1]; out["fund_weight_elo"] = lr.coef_[2]; out["w_mkt"] = lr.coef_[0]
        rows.append(pd.concat([te[["game_id", "season", "week", "result", "spr", "total", "total_line",
                                   "home_win", "home_cover", "over"]], out], axis=1))
    return pd.concat(rows)


def score_table(R: pd.DataFrame, models, target, block="sw", n_boot=2000, seed=7, ref="market"):
    R = R[R[target].notna()].copy()
    y = R[target].values
    R["sw"] = R.season.astype(str) + "-" + R.week.astype(str)
    blocks = R.sw.values; ub = np.unique(blocks)
    rng = np.random.default_rng(seed)
    idx_by_block = {b: np.where(blocks == b)[0] for b in ub}
    boots = [np.concatenate([idx_by_block[b] for b in rng.choice(ub, len(ub))]) for _ in range(n_boot)]
    out = []
    for m in models:
        p = R[m].values.astype(float)
        row = dict(model=m, n=len(y), brier=brier(p, y), logloss=logloss(p, y), ece=ece(p, y),
                   acc=float(np.mean((p > 0.5) == (y > 0.5))))
        if ref in R and m != ref:
            pr = R[ref].values.astype(float)
            d = np.array([np.mean((p[b] - y[b]) ** 2) - np.mean((pr[b] - y[b]) ** 2) for b in boots])
            row.update(d_brier_vs_ref=float(np.mean((p - y) ** 2) - np.mean((pr - y) ** 2)),
                       ci_lo=float(np.percentile(d, 2.5)), ci_hi=float(np.percentile(d, 97.5)))
        out.append(row)
    return pd.DataFrame(out)
