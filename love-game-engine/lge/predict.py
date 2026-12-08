"""Pregame prediction for one game with the v1 architecture chosen by the walk-forward evidence:

  win prob   = recalibrated no-vig market (logit refit on all prior games). The component stack
               is still computed and reported, but the ablation showed it adds nothing out of sample.
  stack      = stacked ensemble: logit(no-vig market) + component deviations (Elo, Kalman, EPA),
               L2 logistic fit on every game BEFORE this one. Learned weights replace the old fixed
               65/35 blend + 20% shrink, which the backtest showed is worse than the market alone.
  margin     = linear blend learned walk-forward (market + Kalman + Elo).
  total      = market total (no component beat it out of sample).
  alt lines  = empirical, spread/total-conditioned residual bootstrap (captures key numbers 3/7/10;
               better calibrated on alt spreads than Normal(13.5)).
  reliability= component disagreement, early-season / QB-change / out-of-range flags, and the
               market's own historical calibration at this spread size.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression, LinearRegression
from .backtest import prep, DEV_FEATS, logit


def american(p):
    p = float(np.clip(p, 1e-4, 1 - 1e-4))
    return int(round(-100 * p / (1 - p))) if p >= 0.5 else int(round(100 * (1 - p) / p))


def _fit_stack(tr):
    X = np.column_stack([logit(tr.p_mkt.values), tr[DEV_FEATS].fillna(0).values])
    mu, sd = X.mean(0), X.std(0) + 1e-9
    y = (tr.result > 0).astype(int).values
    m = LogisticRegression(C=0.05, max_iter=2000).fit((X - mu) / sd, y)
    return m, mu, sd


def predict_game(F: pd.DataFrame, game_id: str, n_boot_min=150):
    D = prep(F)
    g = D[D.game_id == game_id].iloc[0]
    kick = g.gameday
    tr = D[D.played & (D.gameday < kick) & D.spr.notna() & D.kal_margin.notna() & (D.season >= 2007)]
    # --- stacked win probability
    m, mu, sd = _fit_stack(tr)
    x = np.r_[logit(np.array([g.p_mkt]))[0], g[DEV_FEATS].astype(float).fillna(0).values]
    p_stack = float(m.predict_proba(((x - mu) / sd)[None])[0, 1])
    # FINAL win prob = recalibrated market (ablation winner: Brier 0.21059 vs stack 0.21084 vs raw 0.2106)
    rc = LogisticRegression(C=1e6, max_iter=1000).fit(logit(tr.p_mkt.values)[:, None], (tr.result > 0).astype(int))
    p_final = float(rc.predict_proba(np.array([[logit(np.array([g.p_mkt]))[0]]]))[0, 1])
    coefs = dict(zip(["logit_market"] + DEV_FEATS, (m.coef_[0] / sd).round(4)))
    # --- margin blend
    lr = LinearRegression().fit(tr[["spr", "kal_margin", "elo_margin"]].values, tr.result.values)
    margin = float(lr.predict([[g.spr, g.kal_margin, g.elo_margin]])[0])
    total = float(g.total_line)
    # --- empirical residual pool conditioned on spread & total
    pool = tr.assign(mres=tr.result - tr.spr, tres=tr.total - tr.total_line)
    sel = pool[(abs(pool.spr - g.spr) <= 1.5) & (abs(pool.total_line - g.total_line) <= 4)]
    if len(sel) < n_boot_min:
        sel = pool.iloc[np.argsort((abs(pool.spr - g.spr) / 3 + abs(pool.total_line - g.total_line) / 8).values)[:n_boot_min]]
    w = len(sel) / (len(sel) + 300)
    shift = margin - g.spr  # centre the residuals on the learned margin (≈ market)
    def p_margin_gt(k):
        return w * ((sel.mres + g.spr + shift) > k).mean() + (1 - w) * ((pool.mres + g.spr + shift) > k).mean()
    def p_total_gt(k):
        return w * ((sel.tres + total) > k).mean() + (1 - w) * ((pool.tres + total) > k).mean()
    hs_res = pool.home_score - (pool.total_line + pool.spr) / 2
    as_res = pool.away_score - (pool.total_line - pool.spr) / 2
    hs_mu, as_mu = (total + margin) / 2, (total - margin) / 2
    board = []
    def add(mkt, p, kind):
        board.append(dict(market=mkt, p=round(float(p), 4), fair=american(p), kind=kind))
    H, A = g.home_team, g.away_team
    add(f"{H} ML", p_final, "side")
    add(f"{A} ML", 1 - p_final, "side")
    for k in [g.spr - 10, g.spr - 7, g.spr - 3, g.spr]:
        add(f"{H} {-k:+.1f}", p_margin_gt(k), "spread")
    for k in [g.spr, g.spr + 4, g.spr + 7, g.spr + 10, g.spr + 13]:
        add(f"{A} {k:+.1f}", 1 - p_margin_gt(k), "spread")
    for k in [-10, -7, -4, 0, 4, 7, 10]:
        L = total + k
        add(f"Over {L:.1f}", p_total_gt(L), "total"); add(f"Under {L:.1f}", 1 - p_total_gt(L), "total")
    for off in [-7.5, -4.5, -1.5, 1.5]:
        add(f"{H} TT o{round(hs_mu + off) + 0.5:.1f}", (hs_res + hs_mu > round(hs_mu + off) + 0.5).mean(), "team_total")
        add(f"{A} TT o{round(as_mu + off) + 0.5:.1f}", (as_res + as_mu > round(as_mu + off) + 0.5).mean(), "team_total")
    # --- reliability / uncertainty engine
    comps = {"market": g.spr, "elo": g.elo_margin, "kalman": g.kal_margin, "ridge_std": g.ridge_margin}
    vals = np.array([v for v in comps.values() if pd.notna(v)])
    hist_same = tr[abs(tr.spr - g.spr) <= 1]
    flags = []
    if g.week <= 3: flags.append("early season: ratings carry heavy priors")
    if g.qb_change_home or g.qb_change_away: flags.append("QB change vs previous game")
    if abs(g.spr) > tr.spr.abs().quantile(0.99): flags.append("spread outside 99% of training range")
    if vals.std() > 3: flags.append(f"component disagreement high (sd {vals.std():.1f} pts)")
    reliability = dict(
        component_margins={k: (round(float(v), 2) if pd.notna(v) else None) for k, v in comps.items()},
        component_sd=round(float(vals.std()), 2),
        market_hist_n=int(len(hist_same)),
        market_hist_pred=round(float(hist_same.p_mkt.mean()), 4),
        market_hist_actual=round(float((hist_same.result > 0).mean()), 4),
        win_prob_80_band=[round(float(np.clip(p_final - 1.2816 * np.sqrt(p_final * (1 - p_final) / max(len(hist_same), 1)) - 0.02, 0, 1)), 3),
                          round(float(np.clip(p_final + 1.2816 * np.sqrt(p_final * (1 - p_final) / max(len(hist_same), 1)) + 0.02, 0, 1)), 3)],
        residual_pool_n=int(len(sel)), flags=flags)
    return dict(game_id=game_id, home=H, away=A, kickoff=f"{g.gameday.date()} {g.gametime} ET",
                market=dict(spread_home=float(g.spr), total=total, ml_home=g.home_moneyline, ml_away=g.away_moneyline,
                            p_home_novig=round(float(g.p_mkt), 4)),
                ensemble=dict(p_home=round(p_final, 4), p_home_component_stack=round(p_stack, 4), recal=dict(a=round(float(rc.intercept_[0]), 4), b=round(float(rc.coef_[0, 0]), 4)), margin_home=round(margin, 2), total=round(total, 2),
                              proj_score=f"{H} {hs_mu:.1f} - {A} {as_mu:.1f}", stack_coefs_per_unit=coefs,
                              margin_weights=dict(market=round(lr.coef_[0], 3), kalman=round(lr.coef_[1], 3),
                                                  elo=round(lr.coef_[2], 3), intercept=round(lr.intercept_, 3))),
                edge=dict(side=bool(abs(margin - g.spr) >= 1.5), total=False,
                          note="Walk-forward: no component/ensemble beats the closing spread or total (see reports)."),
                reliability=reliability, board=board, train_games=int(len(tr)))
