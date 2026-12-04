# Prediction-engine audit — what worked, what didn't

Source: Airtable "Deep Sports Engine" → Calibration Log, pulled 2026-12-04.
127 rows: 74 graded Win/Loss, 29 pending, 20 no-bet/withdrawn, 1 push.

## Headline: the model is overconfident by ~10 points

| | n | Model said | Actually hit | Brier |
|---|---|---|---|---|
| All graded picks | 74 | 65.2% | 55.4% | 0.229 (coin flip = 0.250) |

The model barely beats a coin flip on Brier. Roughly 23% was lost on the 28 picks that had a logged price.

## What worked (keep)

| Pattern | Record | Model P | Note |
|---|---|---|---|
| Team totals + double chance ("cushions") | 15–3 (83%) | 0.77 | Best market type by far |
| Model P ≥ 0.85 | 6–0 | 0.92 | High-floor tier is honest |
| Model P 0.75–0.85 | 6–2 | 0.78 | Calibrated |
| MLB (NegBin run model) | 9–5 (64%) | 0.63 | Only sport that's calibrated |
| Heavy favourites (−400 or shorter) | 11–2 (85%) | — | Lines this heavy are priced honestly |
| Tennis v2/v3 (Elo + Markov + day-form) | 5–1 | 0.62 | Backtested inputs only |
| Prices taken off the DraftKings widget | — | — | Stopped the "−1800" mistake |

## What failed (rules now)

| Pattern | Record | Model P | Lesson → rule |
|---|---|---|---|
| Player / volume props | **0–5** | 0.66 | Not a model edge. **Banned.** |
| SGPs / multi-leg | 2–6 | 0.52 | Correlated legs fail together. **No SGP without a real book price.** |
| Plus-money "value" dogs | 1–4 | 0.52 | Dog lean = model noise. **Don't select dogs on value.** |
| Model P 0.65–0.75 | **10–11 (48%)** | 0.70 | Worst bucket: this is where the model is "confident but wrong." **Shrink toward the market.** |
| "Low" confidence | 6–14 (30%) | 0.55 | **Never log Low-confidence plays.** |
| World Cup | 22–19 | 0.67 | Talent-prior misses (Belgium 5-1, Egypt 3-1) → **market anchor 65%** |
| de Minaur ×6 tickets | 0–6 | — | One read, six bets, all lost on one outcome. **One ticket per read.** |
| Hand-set injury/ankle/layoff tweaks | — | — | Market was closer (Brier, Alcaraz, Medvedev). **No unbacktested adjustments.** |
| Pooling with Grok/Gemini | — | — | Dragged de Minaur from the market's 62% → 52.8%; market won. **Don't pool unvalidated opinions.** |
| Model-driven Unders (NFL) | 10–15 backtest | — | Totals gate raised; **totals need ≥2-pt disagreement with the market**. |
| Search-reported prices | — | — | Several picks were impossible to place at the logged price. **Label every unverified price.** |
| Closing-line capture | 2 of 74 rows | — | **Fill `Closing No-Vig %` every time**: it's the only fast feedback signal. |

## What this means for any new sport (college basketball tonight)

1. **Start from the market.** The closing line beat us whenever we deviated by a lot. Blend 65% market / 35% fundamentals, then shrink 20% toward no-vig.
2. **Sell probability, not edge.** Our profitable shape is a high-floor cushion (alt spread, low alt total rung, team total), not a side at −110 and not a prop.
3. **One read → one ticket.** Tag correlation explicitly.
4. **Pass loudly.** If the blended number sits within ~1.5 pts of the spread/total, the answer is "no edge," and we say it.
