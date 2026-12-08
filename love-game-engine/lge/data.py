"""Data layer: nflverse games (closing lines) + play-by-play EPA aggregates.

Every number used downstream comes from here, so provenance is in one place:
  games.csv  -> github.com/nflverse/nfldata (data/games.csv): scores, closing spread/total/moneyline,
                rest, roof, surface, temp, wind, starting QB ids. Convention: spread_line > 0 means
                the HOME team is favoured by that many points; result = home_score - away_score.
  pbp        -> github.com/nflverse/nflverse-data releases (play_by_play_YYYY.parquet).
"""
from __future__ import annotations
import os
import numpy as np
import pandas as pd

NFLDATA = os.environ.get("NFLDATA", "/home/user/nflverse/nfldata/data")
PBP_DIR = os.environ.get("PBP_DIR", "/home/user/nflverse/pbp")
CACHE = os.path.join(os.path.dirname(__file__), "..", "data", "cache")

# Franchise relocations, so a team keeps one rating history.
ALIAS = {"OAK": "LV", "SD": "LAC", "STL": "LA", "LAR": "LA"}


def american_to_prob(o):
    o = np.asarray(o, dtype=float)
    o = np.where(np.abs(o) < 100, np.nan, o)  # malformed / missing prices
    return np.where(o < 0, -o / (-o + 100.0), 100.0 / (o + 100.0))


def load_games(min_season: int = 2002) -> pd.DataFrame:
    g = pd.read_csv(os.path.join(NFLDATA, "games.csv"))
    g = g[g.season >= min_season].copy()
    for c in ("home_team", "away_team"):
        g[c] = g[c].replace(ALIAS)
    g["gameday"] = pd.to_datetime(g["gameday"])
    g = g.sort_values(["gameday", "gametime", "game_id"]).reset_index(drop=True)
    g["played"] = g["result"].notna()
    # De-vigged moneyline probability for the home team (market win probability).
    ph = american_to_prob(g.home_moneyline)
    pa = american_to_prob(g.away_moneyline)
    g["mkt_p_home"] = ph / (ph + pa)
    g["mkt_overround"] = ph + pa - 1
    g["neutral"] = (g.location == "Neutral").astype(int)
    g["home_win"] = np.where(g.result > 0, 1.0, np.where(g.result < 0, 0.0, 0.5))
    g["home_cover"] = np.where(g.result > g.spread_line, 1.0, np.where(g.result < g.spread_line, 0.0, np.nan))
    g["over"] = np.where(g.total > g.total_line, 1.0, np.where(g.total < g.total_line, 0.0, np.nan))
    g["primetime"] = ((g.gametime >= "19:00") | g.weekday.isin(["Monday", "Thursday"])).astype(int)
    g["outdoor"] = g.roof.isin(["outdoors", "open"]).astype(int)
    g["wind_f"] = np.where(g.outdoor == 1, g.wind.fillna(g.wind.median()), 0.0)
    g["temp_f"] = np.where(g.outdoor == 1, g.temp.fillna(60), 68.0)
    g["rest_diff"] = (g.home_rest - g.away_rest).clip(-7, 7)
    g["playoff"] = (g.game_type != "REG").astype(int)
    return g


PBP_COLS = ["game_id", "season", "week", "posteam", "defteam", "home_team", "away_team", "epa", "success",
            "pass", "rush", "qb_dropback", "play_type", "down", "ydstogo", "yardline_100", "qtr",
            "game_seconds_remaining", "half_seconds_remaining", "score_differential",
            "posteam_timeouts_remaining", "defteam_timeouts_remaining", "result", "spread_line",
            "total_line", "home_score", "away_score", "posteam_score", "defteam_score", "wp", "vegas_wp"]


def load_pbp(seasons) -> pd.DataFrame:
    frames = []
    for y in seasons:
        p = os.path.join(PBP_DIR, f"pbp_{y}.parquet")
        if not os.path.exists(p):
            continue
        df = pd.read_parquet(p)
        df = df[[c for c in PBP_COLS if c in df.columns]]
        frames.append(df)
    pbp = pd.concat(frames, ignore_index=True)
    for c in ("posteam", "defteam", "home_team", "away_team"):
        pbp[c] = pbp[c].replace(ALIAS)
    return pbp


def game_epa_table(seasons) -> pd.DataFrame:
    """One row per (game, offense): EPA/play, success rate, pass/rush EPA, plays. Cached."""
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, f"game_epa_{min(seasons)}_{max(seasons)}.parquet")
    if os.path.exists(path):
        return pd.read_parquet(path)
    pbp = load_pbp(seasons)
    plays = pbp[(pbp["pass"] == 1) | (pbp["rush"] == 1)]
    plays = plays[plays.epa.notna() & plays.posteam.notna()]
    plays = plays.assign(pass_epa=plays.epa.where(plays["pass"] == 1),
                         rush_epa=plays.epa.where(plays["rush"] == 1))
    agg = plays.groupby(["game_id", "season", "posteam", "defteam"]).agg(
        epa=("epa", "mean"), sr=("success", "mean"), plays=("epa", "size"),
        pass_epa=("pass_epa", "mean"), rush_epa=("rush_epa", "mean")).reset_index()
    agg.to_parquet(path)
    return agg
