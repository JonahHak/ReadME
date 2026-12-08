"""Build the leak-free component feature table for every game 2006-2026 (incl. unplayed)."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from lge.data import load_games, game_epa_table
from lge.components import build_all
g = load_games(2006); g = g[g.season <= 2026].reset_index(drop=True)
F = build_all(g, game_epa_table(range(2006, 2027)))
F.to_parquet(os.path.join(os.path.dirname(__file__), 'data/cache/features.parquet'))
print(F.shape)
