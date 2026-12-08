"""Live (in-game) win-probability engine.

LightGBM on nflverse play-by-play state, spread-aware the way nflfastR's vegas_wp is (the pregame
spread's influence decays with time remaining). Trained 2006-2023, held out 2024-2026, and
benchmarked against nflfastR's own `vegas_wp` column on the identical held-out plays.
"""
from __future__ import annotations
import os
import numpy as np
import pandas as pd
import lightgbm as lgb

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(HERE, "..", "models", "live_wp_lgbm.txt")
FEATS = ["score_diff", "secs_left", "half_secs", "down", "ydstogo", "yardline_100", "pos_to", "def_to",
         "is_home", "spread_pos", "spread_time", "diff_time", "qtr", "receive_2h", "diff_time_ratio", "elapsed"]


def state_features(df: pd.DataFrame) -> pd.DataFrame:
    """df needs: score_differential(posteam), game_seconds_remaining, half_seconds_remaining, down, ydstogo,
    yardline_100, posteam_timeouts_remaining, defteam_timeouts_remaining, posteam, home_team, spread_line
    (home-favoured positive), qtr. Optional receive_2h (posteam receives 2nd-half kickoff)."""
    X = pd.DataFrame(index=df.index)
    X["score_diff"] = df.score_differential
    X["secs_left"] = df.game_seconds_remaining
    X["half_secs"] = df.half_seconds_remaining
    X["down"] = df.down.fillna(1)
    X["ydstogo"] = df.ydstogo.fillna(10)
    X["yardline_100"] = df.yardline_100.fillna(75)
    X["pos_to"] = df.posteam_timeouts_remaining
    X["def_to"] = df.defteam_timeouts_remaining
    X["is_home"] = (df.posteam == df.home_team).astype(int)
    X["spread_pos"] = np.where(X.is_home == 1, df.spread_line, -df.spread_line)
    frac = (X.secs_left / 3600.0).clip(0, 1)
    X["spread_time"] = X.spread_pos * np.exp(-4 * (1 - frac))
    X["diff_time"] = X.score_diff / np.sqrt(np.maximum(X.secs_left, 1) / 60 + 1)
    X["qtr"] = df.qtr.clip(1, 5)
    X["elapsed"] = 1 - frac
    X["diff_time_ratio"] = X.score_diff * np.exp(4 * (1 - frac))  # nflfastR's Diff_Time_Ratio
    X["receive_2h"] = df.get("receive_2h", pd.Series(0, index=df.index))
    return X


def training_frame(pbp: pd.DataFrame) -> pd.DataFrame:
    p = pbp[pbp.posteam.notna() & pbp.result.notna() & pbp.score_differential.notna()
            & pbp.game_seconds_remaining.notna() & pbp.spread_line.notna()].copy()
    p = p[p.qtr <= 4]  # regulation states (OT is rare and has different rules)
    home_won = np.sign(p.result)
    p["y"] = np.where(p.posteam == p.home_team, (home_won > 0), (home_won < 0)).astype(float)
    p.loc[home_won == 0, "y"] = 0.5
    # who receives the 2nd-half kickoff: the team that kicked off to start the game (approximation:
    # defteam on the game's first play receives the 2nd half)
    first = p.sort_values("game_seconds_remaining", ascending=False).groupby("game_id").head(1)
    rec2 = dict(zip(first.game_id, first.defteam))
    p["receive_2h"] = (p.posteam == p.game_id.map(rec2)).astype(int) * (p.qtr <= 2)
    return p


def train(pbp_train: pd.DataFrame):
    p = training_frame(pbp_train)
    p = p[p.y != 0.5]
    X = state_features(p)
    m = lgb.LGBMClassifier(n_estimators=1200, learning_rate=0.03, num_leaves=63, min_child_samples=200,
                           subsample=0.8, subsample_freq=1, colsample_bytree=0.9, reg_lambda=2.0,
                           monotone_constraints=[1 if f in ("score_diff", "spread_pos", "spread_time", "diff_time", "diff_time_ratio")
                                                 else 0 for f in FEATS], verbose=-1)
    m.fit(X[FEATS], p.y.astype(int))
    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    m.booster_.save_model(MODEL_PATH)
    return m


def load_model():
    return lgb.Booster(model_file=MODEL_PATH)


def clock_to_secs(qtr: int, clock: str) -> tuple[int, int]:
    mm, ss = clock.split(":")
    in_q = int(mm) * 60 + int(ss)
    game = (4 - qtr) * 900 + in_q if qtr <= 4 else in_q
    half = ((2 - qtr) * 900 + in_q) if qtr <= 2 else ((4 - qtr) * 900 + in_q if qtr <= 4 else in_q)
    return game, half


def live_wp(home, away, home_score, away_score, qtr, clock, possession, down=1, ydstogo=10,
            yardline_100=75, home_to=3, away_to=3, spread_home=0.0, home_receives_2h=False):
    """Win probability for the HOME team from a live game state. yardline_100 = yards from the
    possession team's end zone it's attacking (75 = own 25)."""
    bst = load_model()
    gs, hs = clock_to_secs(qtr, clock)
    pos_home = possession == home
    row = pd.DataFrame([dict(
        score_differential=(home_score - away_score) * (1 if pos_home else -1), game_seconds_remaining=gs,
        half_seconds_remaining=hs, down=down, ydstogo=ydstogo, yardline_100=yardline_100,
        posteam_timeouts_remaining=home_to if pos_home else away_to,
        defteam_timeouts_remaining=away_to if pos_home else home_to, posteam=possession, home_team=home,
        spread_line=spread_home, qtr=min(qtr, 4),
        receive_2h=int(qtr <= 2 and (home_receives_2h == pos_home)))])
    p = float(bst.predict(state_features(row)[FEATS])[0])
    return p if pos_home else 1 - p
