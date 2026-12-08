"""Train the live WP model on 2006-2023 and evaluate vs nflfastR vegas_wp on 2024-2026 holdout."""
import sys, os, warnings; sys.path.insert(0, os.path.dirname(__file__)); warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from lge.data import load_pbp
from lge.live import train, training_frame, state_features, FEATS
from lge.backtest import brier, logloss, ece
H = os.path.dirname(os.path.abspath(__file__))
m = train(load_pbp(range(2006, 2024)))
te = training_frame(load_pbp(range(2024, 2027)))
te = te[(te.y != 0.5) & te.vegas_wp.notna()]
p = m.predict_proba(state_features(te)[FEATS])[:, 1]
rows = []
for name, pp in (("love_live_lgbm", p), ("nflfastR_vegas_wp", te.vegas_wp.values), ("nflfastR_wp_nospread", te.wp.values)):
    for seg, mask in (("all", np.ones(len(te), bool)), ("Q4", te.qtr.values == 4), ("Q1", te.qtr.values == 1)):
        rows.append(dict(model=name, segment=seg, n=int(mask.sum()), brier=brier(pp[mask], te.y.values[mask]),
                         logloss=logloss(pp[mask], te.y.values[mask]), ece=ece(pp[mask], te.y.values[mask])))
r = pd.DataFrame(rows); print(r.to_string(index=False)); r.to_csv(f"{H}/reports/live_wp_holdout.csv", index=False)
