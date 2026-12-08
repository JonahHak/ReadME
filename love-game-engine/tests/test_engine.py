"""Run: python -m pytest -q tests  (or python tests/test_engine.py)"""
import sys, os, json, tempfile, shutil; sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np, pandas as pd
from lge.data import load_games, game_epa_table
from lge.components import elo_component, kalman_points_component, kalman_epa_component, ridge_std_component, context_and_pattern


def _games():
    g = load_games(2018); return g[g.season <= 2020].reset_index(drop=True)


def test_no_leakage_components():
    """Scramble every result on/after a cutoff date: pregame outputs for games on/before it must not change."""
    g = _games(); e = game_epa_table(range(2006, 2027))
    cut = g.gameday.iloc[len(g) // 2]
    g2 = g.copy(); fut = g2.gameday > cut
    rng = np.random.default_rng(0)
    g2.loc[fut, "home_score"] = rng.integers(0, 50, fut.sum()); g2.loc[fut, "away_score"] = rng.integers(0, 50, fut.sum())
    g2.loc[fut, "result"] = g2.home_score - g2.away_score
    e2 = e.copy(); e2.loc[e2.game_id.isin(g2.game_id[fut]), "epa"] = 9.9
    past = (g.gameday <= cut).values
    for f in (elo_component, kalman_points_component, ridge_std_component, context_and_pattern):
        a, b = f(g), f(g2)
        cols = [c for c in a.columns if a[c].dtype != object]
        assert np.allclose(a.loc[past, cols].fillna(-999).values, b.loc[past, cols].fillna(-999).values), f.__name__
    a, b = kalman_epa_component(g, e), kalman_epa_component(g2, e2)
    assert np.allclose(a[past].fillna(-999).values, b[past].fillna(-999).values)


def test_live_wp_monotone_and_sane():
    from lge.live import live_wp
    lead = live_wp("SEA", "DAL", 21, 3, 4, "2:00", "SEA", spread_home=6.5)
    trail = live_wp("SEA", "DAL", 3, 21, 4, "2:00", "DAL", spread_home=6.5)
    kick = live_wp("SEA", "DAL", 0, 0, 1, "15:00", "DAL", spread_home=6.5)
    assert lead > 0.97 and trail < 0.03 and 0.6 < kick < 0.8


def test_ledger_chain_detects_tampering():
    from lge import ledger
    tmp = tempfile.mkdtemp(); old = ledger.LEDGER; ledger.LEDGER = os.path.join(tmp, "l.jsonl")
    try:
        ledger.append("prediction", {"p": 0.6}); ledger.append("grade", {"b": 0.1}); assert ledger.verify()
        lines = open(ledger.LEDGER).read().splitlines(); e = json.loads(lines[0]); e["payload"]["p"] = 0.9
        open(ledger.LEDGER, "w").write(json.dumps(e) + "\n" + lines[1] + "\n"); assert not ledger.verify()
    finally:
        ledger.LEDGER = old; shutil.rmtree(tmp)


if __name__ == "__main__":
    for t in (test_no_leakage_components, test_live_wp_monotone_and_sane, test_ledger_chain_detects_tampering):
        t(); print("PASS", t.__name__)
