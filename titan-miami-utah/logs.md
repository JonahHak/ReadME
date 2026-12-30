# TITAN logs: Miami vs Utah, Dec 30, 2026

## Contamination
- Search results listed betting pages (FOX Sports Radio NJ, Covers, CBS Sports betting, Canes Warning). None opened. No spread, total, moneyline or win percentage for this game was seen.
- Blocked columns (spread, formatted_spread, over_under, win probability) never loaded. FPI, SP+ and Sagarin unopened before the lock.

## Adjustment court (sum = 0 on margin)
| Claim | Tag | Already in ratings? | Test / mechanism | Size | Decision |
|---|---|---|---|---|---|
| Miami now leaks QB runs (98 yds, then 102) | DATA | mostly | recent-leak feature -0.004; leak x QB volume -0.003; season interaction +0.003 (shuffled best +0.007) | 0 | reject, gate 4 |
| Wayshawn Parker healthy | SOURCE | yes | Utah RB runs: -0.009 EPA through October vs -0.007 for the season, so healthy = season average | 0 | reject, gate 1 |
| Joshua Moore returns | SOURCE | partly (3 games) | 7 targets this year; the WR3s he replaces already average +0.49 to +0.63 EPA per target | 0 | reject, gate 3 |
| OJ Frederique Jr. doubtful | SOURCE | yes, out since opener | none | 0 | reject, gate 1 |
| Pitts, Zipperer out | SOURCE | yes, out since October | none | 0 | reject, gate 1 |
| Fletcher, Mallory "full go"; Pringle left | SOURCE | yes | no measurable change | 0 | reject, gate 3 |
| Miami offensive line shuffle | SOURCE | partly | tonight's five UNAVAILABLE | 0 | reject, gate 2 |
| Utah layoff | DATA (prior work) | no | two results point opposite ways | 0 | range only |
| Utah boom-or-bust runs widen range | DATA | n/a | correlation with forecast miss 0.02 | 0 | reject, gate 4 |

## Models, 2,607 holdout games, 2023-26 (average miss on margin)
- A baseline 12.526 in the lab copy (12.53 in the engine)
- A with chained priors 12.498, gain +0.028 [+0.015, +0.042]: PASSES, Miami +2.2
- Over chained: B drives -0.001 [-0.019, +0.017]; C moving strength +0.007 [-0.024, +0.040]; both zero weight
- A+E quarterback split -0.032 vs A; D similar games -0.072 vs A: zero weight
- Forecasts used as cross-checks: B alone Utah +1.4, C alone Miami +1.0, D Miami +1.3 (52%), E alone Miami +5.2
- Totals: expected drives +0.063 [+0.034, +0.094]: PASSES
- Drop FCS games: +0.067 [-0.032, +0.165], zero gain from week 12 on: FAILS, but flips to Utah +1.0
- Caution: about 15 variants were tried on one holdout, so one narrow pass could be luck.

## Sensitivity
- Carry-over 0.3 to 0.7 and ridge penalty 1.5 to 6: Miami +1.6 to +3.1
- Remove any single game tested: Miami +0.7 (no Florida A&M) to +3.3
