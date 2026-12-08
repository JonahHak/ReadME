# Love Game Engine: NFL game prediction, validated walk-forward

First game: **Dallas Cowboys @ Seattle Seahawks, MNF Week 13, Mon Dec 7 2026, 8:15 PM ET, Lumen Field.**

This engine replaces the prompt-driven "house rules" engine (v0) with a reproducible, leak-free system.
It tests every component on 4,555 unseen NFL games (2010–2026) and keeps only what earned its place.

> 21+, 1-800-GAMBLER. Modelling and entertainment only; not betting advice.

---

## 1. Tonight: DAL @ SEA (all records locked before kickoff)

| Record | Logged (ET) | Where | SEA win | Margin | Total | Notes |
|---|---|---|---|---|---|---|
| **v0** house rules | 19:59 | git `10a6a6e`, Airtable | 66.1% | SEA +5.3 | 51.0 | 65% market / 35% season ridge + 20% shrink |
| v1.0.1 component stack | 20:08 | ledger `d6b14ec9`, git `7bbfcee` | 69.6% | SEA +7.3 | 51.5 | stacked ensemble |
| **v1.1 (primary)** | 20:10 | ledger `6dd954fd`, git `86d8445` | **71.5%** | **SEA +7.3** | **51.5** | recalibrated market + learned margin blend |
| Market (DK, search-reported) | — | — | 71.5% no-vig | SEA −6.5 | 51.5 | ML −290/+237 |

Projected score (v1.1): **SEA 29.4 – DAL 22.1**. Side and total: **NO EDGE**. Nothing in the backtest beats a closing spread or total.

Component read (each a pregame number using only games before tonight):

| Component | SEA margin | Comment |
|---|---|---|
| Market | +6.5 | strongest single source (corr 0.434 with results) |
| Elo (MOV, results only) | +9.0 | carries SEA's strong 2025 |
| Kalman points (Bayesian off/def) | +7.6 | total 53.5 |
| Season-to-date ridge (**v0's fundamentals**) | +3.0 | weakest component (corr 0.364), and it pulled v0 toward DAL |

Highest-probability lines (v1.1, empirical simulation): SEA +3.5 82%, DAL +19.5 82%, Over 41.5 78%,
SEA team total o22.5 78%, DAL team total o15.5 77%, DAL +16.5 77%. None of the prices were DK-verified.
The tickets logged in Airtable under v0 are SEA TT o20.5 and DAL +17 (one read, one ticket).

---

## 2. What the evidence says (walk-forward 2010–2026, identical games for every model)

### Win probability (n = 4,555)
| Model | Brier | Log loss | ECE | Δ Brier vs market [95% block-bootstrap CI] |
|---|---|---|---|---|
| **Market (no-vig closing ML)** | **0.2106** | 0.6103 | 0.016 | — |
| Recalibrated market (v1.1 final) | **0.2106** (0.21059) | — | — | −0.00002 |
| Component stack (v1.0) | 0.2108 | 0.6110 | 0.015 | +0.0003 [−0.0003, +0.0008] |
| Stack + pattern (ATS/streak) | 0.2111 | 0.6116 | 0.012 | +0.0005 [−0.0001, +0.0012] |
| Stack + context (rest, wind, QB change…) | 0.2119 | 0.6134 | 0.016 | +0.0013 [+0.0003, +0.0023] |
| **v0 house rules (65/35 + shrink)** | 0.2124 | 0.6147 | **0.036** | **+0.0018 [+0.0009, +0.0028]** |
| v0 rule with Kalman fundamentals | 0.2119 | 0.6136 | 0.024 | +0.0014 [+0.0005, +0.0022] |
| LightGBM (all features) | 0.2144 | 0.6185 | 0.016 | +0.0038 [+0.0019, +0.0057] |
| Kalman points alone | 0.2198 | 0.6311 | 0.022 | +0.0092 |
| Elo alone | 0.2200 | 0.6314 | 0.022 | +0.0094 |
| EPA Kalman alone | 0.2207 | 0.6329 | 0.031 | +0.0101 |
| Season ridge alone (v0's input) | 0.2265 | 0.6451 | 0.026 | +0.0159 |

**Ablation** (drop one input from the stack): EPA hurts (dropping it improves Brier by 0.0002), Elo is neutral, Kalman adds 0.00005.
**Stability:** the stack beat the market in 8 of 17 seasons, which is a coin flip.

### Against the closing spread and total
| Test | Result |
|---|---|
| Cover models (stack, context, pattern, LightGBM, v0) | none beat 0.2500 Brier (n = 4,439) |
| Over models (n = 4,510) | none beat 0.2500 |
| Pre-registered gates: \|component − close\| ≥ 1.5 / 2 / 3 | best is Elo ≥ 2: 51.4% (1,135–1,073), p = 0.10 vs 50%, **far from the 52.4% breakeven** |
| **v0's own gate (ridge ≥ 1.5)** | **exactly 50.0% (1,273–1,273)** |
| Learned margin weights | market 0.98, Elo 0.16, Kalman −0.05 (not 0.65/0.35) |

### Simulation engine (alt lines, team totals), the cushion markets the Airtable record trades
| Distribution | Alt-spread ECE | Alt-total ECE | Team-total ECE | 70–90% zone: said → hit |
|---|---|---|---|---|
| Normal(13.5), as v0 used | 0.020 | 0.010 | 0.005 | 0.81 → 0.83 |
| **Empirical, spread/total-conditioned (v1)** | **0.011** | **0.007** | 0.007 | 0.81 → 0.83 |

The cushions win about as often as their probability says. That is honest probability, not an edge, and it explains the 15–3 "cushion" record.

### Calibration of the favourite's probability (v1 stack vs market, 2010–26)
| Bucket | n | Said | Hit |
|---|---|---|---|
| 0.55–0.65 | 1,683 | 0.600 | 0.596 |
| **0.65–0.75** | 1,348 | 0.698 | **0.714** |
| 0.75–0.85 | 736 | 0.790 | 0.787 |
| 0.85–1.00 | 194 | 0.878 | 0.907 |

The Airtable record's "confident but wrong" 0.65–0.75 bucket (10–11, 48%) came from LLM-generated probabilities.
With market-anchored probabilities, that bucket is calibrated.

### Live win probability (holdout 2024–26, 122,586 plays)
| Model | Brier | ECE |
|---|---|---|
| nflfastR `vegas_wp` (benchmark) | **0.1491** | 0.0117 |
| Love live LightGBM (spread-aware, monotone) | 0.1514 | **0.0089** |
| nflfastR `wp` (no spread) | 0.1660 | 0.0085 |

The live model is about 0.002 Brier behind nflfastR and better calibrated. nflfastR can't run in this container (R), so the live CLI uses this model.

### A candidate to watch (not adopted)
Against **early-week lines** (sc_lines, 2013–20), Elo deviations ≥ 2 covered 55.1% (522/948), and the market moved toward the Kalman ratings during the week (corr 0.13).
That was found while exploring, so it is a hypothesis, not evidence. It needs prospective tracking of opening-line picks before it can earn any weight.

---

## 3. Version comparison and what changed

| Version | Where tested | Result | Keep / drop |
|---|---|---|---|
| LLM-prompt engines (CBB v1, SNF prompt, UFC/tennis) | Airtable, 74 graded | Said 65.2%, hit 55.4%, Brier 0.229 | Keep their **rules** (no props, no SGP, one read one ticket, pass loudly, label prices). Drop LLM-generated probabilities |
| v0 house rules (65/35 + 20% shrink, Normal 13.5, 1.5-pt gate) | 4,555-game replay | Worse than market (CI excludes 0), ECE 2.3× worse, gate 50.0% | **Drop the 65/35 blend and the "edge" gate.** Keep "market is the prior" (it was right) |
| v1.0 component stack | 4,555 games | Ties market | Keep as diagnostic |
| **v1.1 recalibrated market + empirical sim + reliability engine** | 4,555 games | Best Brier, calibrated buckets, better alt-line calibration | **Primary** |

**Rules carried forward (evidence-backed):** market as prior; P ≥ 0.55; no player props (0–5), no SGPs (2–6), no plus-money "value" dogs (1–4); one read → one ticket; label every price DK-verified or search-reported; record closing no-vig % on every pick.

**Rules changed:** the fixed 65/35 blend is replaced by learned weights. The 20% shrink is dropped (redundant once weights are learned). "Edge" claims against closing lines need a validated component, and none exists today, so every pick is "probability only".

---

## 4. Architecture

```
lge/data.py         nflverse games (closing lines 2006-26) + pbp EPA aggregates; provenance in docstring
lge/components.py   online, leak-free components: Elo · Kalman points (Bayesian off/def) · Kalman EPA ·
                    season ridge (v0) · context (rest, wind, cold, roof, primetime, div, QB change) · pattern (ATS8, streak)
lge/backtest.py     walk-forward harness, Brier/logloss/ECE, block-bootstrap CIs by season-week
lge/predict.py      v1.1 predictor: recalibrated market, learned margin blend, empirical residual simulator,
                    reliability engine (component sd, flags: early season / QB change / out-of-range, market's own calibration at this spread)
lge/live.py         live WP model (LightGBM, monotone in score and spread)
lge/ledger.py       append-only, SHA-256 hash-chained prediction ledger (tamper-evident)
predict_game.py     python predict_game.py <game_id> [--spread --total --ml-home --ml-away] --log
live_game.py        python live_game.py --home SEA --away DAL --home-score 7 --away-score 3 --qtr 2 --clock 8:31 --poss SEA ...
grade_game.py       python grade_game.py <game_id> --home-score X --away-score Y   (appends grades; never edits predictions)
scripts_*.py        rebuild features, backtest, sim/gate tests, ablation, live-model training
tests/              leakage (scrambled future results can't move past outputs), live sanity, ledger tamper test
reports/*.csv       every number in this README
```

**Leakage controls:** each component predicts every game on a date before seeing that date's results. Learned maps are fit on seasons before the test season only. The test suite scrambles all future results and EPA and asserts that past outputs are bit-identical.

**Double-counting control:** components enter only as deviations from the market in an L2-regularised stack. The ablation shows they carry no information beyond the market, so they get no weight in the final probability. They don't add false confidence.

## 5. Data sources and limits

| Data | Source | Sample | Period | Limits |
|---|---|---|---|---|
| Scores, closing spread/total/ML, rest, roof, wind, QB ids | nflverse `nfldata/games.csv` | 5,703 games | 2006–2026 W13 | ML missing for some early games (falls back to probit of spread); wind/temp missing for domes and some games |
| Play-by-play EPA | nflverse `play_by_play_YYYY.parquet` | ~1M plays | 2006–2026 W13 | none material |
| Early-week lines | nflverse `sc_lines.csv` | 2,046 games | 2013–2020 | one source, unknown timestamp |
| Pick history | Airtable "Deep Sports Engine" | 74 graded | Jun–Dec 2026 | only 1 graded NFL pick; mixed sports |
| Tonight's market | search-reported (NBC/SI/Cleatz/VSiN) | — | — | not DK-verified in this container (ESPN blocked) |

**Not available, and not invented:** injury-adjusted player values, PFF grades, DVOA, live odds history, weather forecast for tonight.
Lineup facts reach the model through the market (the right way per the audit). The live blend with the live market is a convention, not backtested.

## 6. Continuous improvement loop
1. Before kickoff: `predict_game.py <id> --log` (ledger plus Airtable row).
2. After the game: `grade_game.py <id> --home-score … --away-score …` appends a grade: Brier vs market, board hits, closest component.
3. Every ~256 graded games: rerun `scripts_run_backtest.py` and `scripts_ablation_calibration.py`. Recalibrate only if ECE > 0.04 or a bucket is off by more than 2 SE. Promote a component only if its walk-forward CI excludes zero.
4. Start tracking opening-line picks prospectively to test the one open hypothesis.

## 7. Dashboard and final QC audit (Dec 7 2026, pre-kick)

**Dashboard:** https://claude.ai/artifact/QpsFfxAXynwemwhdYZR5bd. Rebuild its data with `python scripts_dashboard_data.py` and the files land in `dashboard/`.

| Check | Result |
|---|---|
| Leakage (scrambled future results and EPA leave past outputs bit-identical) | pass (`tests/`, 3 of 3) |
| Ledger hash chain | `verify()` = True, 5 entries (3 predictions, 2 corrections, all pre-kick) |
| README numbers vs `reports/*.csv` | every table cross-checked, all match |
| Fabrication | none. Tonight's market is labelled search-reported. Unavailable data (injury values, DVOA, PFF, tonight's weather) is listed, not invented |
| Double counting | components enter only as market deviations, and they get zero weight in the final probability |
| Known limits | one game proves nothing. The live model trails nflfastR `vegas_wp` by 0.002 Brier. The live 50/50 market blend isn't backtested. Opening-line hypothesis is unconfirmed |
| Post-game | a grading check-in is scheduled after the game, append-only via `grade_game.py` |

## 8. Results: DAL @ SEA, final SEA 36 – DAL 10 (graded Dec 8 2026)

Close (nflverse): SEA −5.5, total 50.5, ML −249/+205 (no-vig SEA 68.5%). Margin +26, total 46.
Sources that agree: nflverse games.csv, AP/CBS, footballdb, PlayoffBlitz.

| Record | SEA win P | Brier (lower is better) | Margin error | Notes |
|---|---|---|---|---|
| **v1.1 primary** | 71.5% | **0.0815** | −18.7 | beat the close (0.0991) |
| v1.0.1 stack | 69.6% | 0.0923 | −18.7 | |
| v0 house rules | 66.1% | 0.1149 | −20.7 | worst of the three |
| Market close (no-vig) | 68.5% | 0.0991 | — | |

- **Pregame board:** 16 of 33 lines hit, board Brier 0.223. SEA −6.5 (51%) won, and so did every SEA alt spread. Every DAL cushion lost (DAL +17, P 0.78). The Under 51.5 (50%) hit.
- **v0 tickets:** SEA TT o20.5 ✔. DAL +17 ✘ (one read, one ticket: 1–1).
- **Live win probability:** SEA 56.8% at 7–0 (Brier 0.186), then 77.6% at the end of Q1 (Brier 0.050).
- **Live parlays:** **MAIN (SEA ML + Javonte U59.5 + Charbonnet 75+) ✔** with Javonte at 32 and Charbonnet at 111. Both parlays with Lamb 100+ ✘, because Lamb finished at **99**. SEA ML + Over 51.5 ✘ (46 total, scoreless 3rd quarter).
- **End-of-Q1 calls:** SEA −6.5 ✔ and SEA TT o27.5 ✔. Over 55.5, DAL +17 and DAL TT o17.5 ✘. The over read (73%) was wrong: Dallas scored zero after the 1st quarter.
- **Closest component:** Elo (+9.0). The ridge, v0's fundamentals input, was furthest away (+3.0 against an actual +26).
- **Lesson, not a recalibration:** one game proves nothing. Grades are appended to the ledger (hash-chained, `verify()` = True), and recalibration still waits for 256 graded games.
