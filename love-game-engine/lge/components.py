"""Independent analytical components. Each walks the schedule in date order, emits a PREGAME
prediction for every game using only results from earlier dates, then updates. That makes every
component leak-free by construction (verified in tests/test_leakage.py).

Components (each owns one information source, so the ensemble isn't counting the same thing twice):
  elo       - historical performance: results only, margin-of-victory Elo (538-style).
  kalman    - Bayesian state-space: offence/defence POINTS ratings with weekly random-walk drift
              and between-season mean reversion. Gives margin AND total.
  epa       - Bayesian state-space on play-by-play EPA/play (offence & defence). Process quality
              rather than scoreboard. Margin and total via walk-forward linear maps.
  ridge_std - season-to-date ridge regression on margins: the 'fundamentals' input of the
              previous house-rules engine (v0). Kept so v0 can be replayed exactly.
  context   - situational facts: rest, primetime, division, wind/temp/roof, QB change.
  pattern   - trend features bettors watch (ATS run, SU streak). Included to TEST them.
"""
from __future__ import annotations
import numpy as np
import pandas as pd


def _by_date(games: pd.DataFrame):
    for d, idx in games.groupby("gameday", sort=True).groups.items():
        yield d, list(idx)


# ---------------------------------------------------------------- Elo
def elo_component(games, k=20.0, hfa=48.0, revert=1 / 3, scale=25.0):
    elo, last_season = {}, None
    out = np.full(len(games), np.nan)
    for d, idx in _by_date(games):
        season = games.at[idx[0], "season"]
        if season != last_season:
            for t in elo:
                elo[t] = 1505 + (elo[t] - 1505) * (1 - revert)
            last_season = season
        for i in idx:
            h, a = games.at[i, "home_team"], games.at[i, "away_team"]
            eh, ea = elo.setdefault(h, 1505.0), elo.setdefault(a, 1505.0)
            adv = 0 if games.at[i, "neutral"] else hfa
            out[i] = (eh - ea + adv) / scale
        for i in idx:
            r = games.at[i, "result"]
            if np.isnan(r):
                continue
            h, a = games.at[i, "home_team"], games.at[i, "away_team"]
            adv = 0 if games.at[i, "neutral"] else hfa
            diff = elo[h] - elo[a] + adv
            exp = 1 / (1 + 10 ** (-diff / 400))
            s = 1.0 if r > 0 else 0.0 if r < 0 else 0.5
            mult = np.log(abs(r) + 1) * 2.2 / ((diff if r > 0 else -diff) * 0.001 + 2.2)
            delta = k * mult * (s - exp)
            elo[h] += delta
            elo[a] -= delta
    return pd.DataFrame({"elo_margin": out})


# ---------------------------------------------------------------- Kalman points (off/def)
class _KF:
    """Scalar Kalman filters for each team's offence and defence; opponents treated as known
    at their current mean (standard 'one-step' approximation, cheap and stable)."""

    def __init__(self, q, r, p0, revert, prior_var):
        self.q, self.r, self.p0, self.revert, self.prior_var = q, r, p0, revert, prior_var
        self.m, self.P = {}, {}

    def get(self, key):
        if key not in self.m:
            self.m[key], self.P[key] = 0.0, self.p0
        return self.m[key], self.P[key]

    def new_season(self):
        for k in self.m:
            self.m[k] *= (1 - self.revert)
            self.P[k] = self.P[k] * (1 - self.revert) ** 2 + self.prior_var

    def drift(self, key):
        m, P = self.get(key)
        self.P[key] = P + self.q

    def update(self, key, innovation_target, other_var):
        m, P = self.get(key)
        S = P + other_var + self.r
        K = P / S
        self.m[key] = m + K * innovation_target
        self.P[key] = P * (1 - K)


def kalman_points_component(games, q=0.6, r=95.0, p0=20.0, revert=0.45, prior_var=12.0):
    kf = _KF(q, r, p0, revert, prior_var)
    mu, hfa = 22.0, 1.8  # league points/team and home edge; mu tracked online
    hist = []
    out_m = np.full(len(games), np.nan)
    out_t = np.full(len(games), np.nan)
    last_season = None
    for d, idx in _by_date(games):
        season = games.at[idx[0], "season"]
        if season != last_season:
            if last_season is not None:
                kf.new_season()
            last_season = season
        for i in idx:
            h, a = games.at[i, "home_team"], games.at[i, "away_team"]
            ha = 0 if games.at[i, "neutral"] else hfa
            ph = mu + kf.get((h, "o"))[0] + kf.get((a, "d"))[0] + ha / 2
            pa = mu + kf.get((a, "o"))[0] + kf.get((h, "d"))[0] - ha / 2
            out_m[i], out_t[i] = ph - pa, ph + pa
        for i in idx:
            if np.isnan(games.at[i, "result"]):
                continue
            h, a = games.at[i, "home_team"], games.at[i, "away_team"]
            ha = 0 if games.at[i, "neutral"] else hfa
            hs, as_ = games.at[i, "home_score"], games.at[i, "away_score"]
            for key in [(h, "o"), (h, "d"), (a, "o"), (a, "d")]:
                kf.drift(key)
            ph = mu + kf.m[(h, "o")] + kf.m[(a, "d")] + ha / 2
            pa = mu + kf.m[(a, "o")] + kf.m[(h, "d")] - ha / 2
            eh, ea = hs - ph, as_ - pa
            kf.update((h, "o"), eh, kf.P[(a, "d")]); kf.update((a, "d"), eh, kf.P[(h, "o")])
            kf.update((a, "o"), ea, kf.P[(h, "d")]); kf.update((h, "d"), ea, kf.P[(a, "o")])
            hist.append((hs + as_) / 2)
            mu = 0.995 * mu + 0.005 * (hs + as_) / 2
    return pd.DataFrame({"kal_margin": out_m, "kal_total": out_t})


# ---------------------------------------------------------------- Kalman EPA (off/def)
def kalman_epa_component(games, epa_tab, q=0.0004, r=0.035, p0=0.01, revert=0.4, prior_var=0.004):
    """Ratings in EPA/play. Output: net EPA edge (home) and summed offensive EPA (pace-free)."""
    e = epa_tab.set_index(["game_id", "posteam"])
    kf = _KF(q, r, p0, revert, prior_var)
    out_net = np.full(len(games), np.nan)
    out_off = np.full(len(games), np.nan)
    out_pass = np.full(len(games), np.nan)
    last_season = None
    for d, idx in _by_date(games):
        season = games.at[idx[0], "season"]
        if season != last_season:
            if last_season is not None:
                kf.new_season()
            last_season = season
        for i in idx:
            h, a = games.at[i, "home_team"], games.at[i, "away_team"]
            ho = kf.get((h, "o"))[0] + kf.get((a, "d"))[0]
            ao = kf.get((a, "o"))[0] + kf.get((h, "d"))[0]
            out_net[i] = ho - ao
            out_off[i] = ho + ao
            out_pass[i] = kf.get((h, "p"))[0] - kf.get((a, "p"))[0]
        for i in idx:
            gid = games.at[i, "game_id"]
            h, a = games.at[i, "home_team"], games.at[i, "away_team"]
            if (gid, h) not in e.index or (gid, a) not in e.index:
                continue
            eh, ea = e.loc[(gid, h)], e.loc[(gid, a)]
            for key in [(h, "o"), (h, "d"), (a, "o"), (a, "d"), (h, "p"), (a, "p")]:
                kf.drift(key)
            ih = eh.epa - (kf.m[(h, "o")] + kf.m[(a, "d")])
            ia = ea.epa - (kf.m[(a, "o")] + kf.m[(h, "d")])
            kf.update((h, "o"), ih, kf.P[(a, "d")]); kf.update((a, "d"), ih, kf.P[(h, "o")])
            kf.update((a, "o"), ia, kf.P[(h, "d")]); kf.update((h, "d"), ia, kf.P[(a, "o")])
            # pass-offence quality (most stable/predictive EPA split in the literature)
            if not np.isnan(eh.pass_epa):
                kf.update((h, "p"), eh.pass_epa - kf.m[(h, "p")], 0.0)
            if not np.isnan(ea.pass_epa):
                kf.update((a, "p"), ea.pass_epa - kf.m[(a, "p")], 0.0)
    return pd.DataFrame({"epa_net": out_net, "epa_off": out_off, "epa_pass_net": out_pass})


# ---------------------------------------------------------------- season-to-date ridge (v0 fundamentals)
def ridge_std_component(games, lam=8.0, min_weeks=3):
    out = np.full(len(games), np.nan)
    for season, gs in games.groupby("season"):
        teams = sorted(set(gs.home_team) | set(gs.away_team))
        ix = {t: j for j, t in enumerate(teams)}
        for d, idx in _by_date(gs):
            past = gs[(gs.gameday < d) & gs.played]
            if past.week.nunique() < min_weeks:
                continue
            X = np.zeros((len(past), len(teams) + 1))
            X[np.arange(len(past)), past.home_team.map(ix).values] = 1
            X[np.arange(len(past)), past.away_team.map(ix).values] = -1
            X[:, -1] = 1 - past.neutral.values
            A = X.T @ X + lam * np.eye(X.shape[1]); A[-1, -1] -= lam - 1e-6
            b = np.linalg.solve(A, X.T @ past.result.values)
            for i in idx:
                out[i] = b[ix[games.at[i, "home_team"]]] - b[ix[games.at[i, "away_team"]]] + \
                         (0 if games.at[i, "neutral"] else b[-1])
    return pd.DataFrame({"ridge_margin": out})


# ---------------------------------------------------------------- context + pattern features
def context_and_pattern(games):
    g = games
    out = pd.DataFrame(index=g.index)
    out["cold"] = (g.temp_f < 35).astype(int)
    # QB change: starter differs from the team's previous game starter (a lineup fact the market prices)
    last_qb, qbchg_h, qbchg_a = {}, [], []
    ats, streak = {}, {}
    ats_h, ats_a, stk_h, stk_a = [], [], [], []
    for i in g.index:
        h, a = g.at[i, "home_team"], g.at[i, "away_team"]
        qh, qa = g.at[i, "home_qb_id"], g.at[i, "away_qb_id"]
        qbchg_h.append(int(h in last_qb and isinstance(qh, str) and last_qb[h] != qh))
        qbchg_a.append(int(a in last_qb and isinstance(qa, str) and last_qb[a] != qa))
        ats_h.append(np.mean(ats.get(h, [0.5])[-8:])); ats_a.append(np.mean(ats.get(a, [0.5])[-8:]))
        stk_h.append(streak.get(h, 0)); stk_a.append(streak.get(a, 0))
        if g.at[i, "played"]:
            if isinstance(qh, str): last_qb[h] = qh
            if isinstance(qa, str): last_qb[a] = qa
            c = g.at[i, "home_cover"]
            if not np.isnan(c):
                ats.setdefault(h, []).append(c); ats.setdefault(a, []).append(1 - c)
            r = g.at[i, "result"]
            for t, won in ((h, r > 0), (a, r < 0)):
                s = streak.get(t, 0)
                streak[t] = (s + 1 if s >= 0 else 1) if won else (s - 1 if s <= 0 else -1)
    # NOTE: games on the same day are processed sequentially here, but a team never plays twice
    # on one date, so no same-day leakage is possible for team-keyed state.
    out["qb_change_home"], out["qb_change_away"] = qbchg_h, qbchg_a
    out["ats8_diff"] = np.array(ats_h) - np.array(ats_a)
    out["streak_diff"] = np.array(stk_h) - np.array(stk_a)
    return out


def build_all(games, epa_tab):
    parts = [elo_component(games), kalman_points_component(games),
             kalman_epa_component(games, epa_tab), ridge_std_component(games), context_and_pattern(games)]
    return pd.concat([games.reset_index(drop=True)] + [p.reset_index(drop=True) for p in parts], axis=1)
