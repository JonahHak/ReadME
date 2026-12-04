"""College-basketball game engine (market-anchored, calibration-aware).

Built from the lessons in AUDIT.md:
  * the market is the prior; fundamentals only nudge it (65/35 blend)
  * no hand-set injury/narrative adjustments without backtest support
  * shrink every probability 20% toward the market's no-vig number
  * high-floor cushions (alt spreads, team totals) over props and SGPs

Usage: python3 cbb_engine.py  (inputs for UConn vs Illinois, Dec 4 2026, below)
"""
import math
import random

random.seed(20261204)

# ---------------------------------------------------------------- inputs
# Search-reported lines (not read off a DraftKings widget -> "search-reported")
MKT_SPREAD_ILL = -5.0      # consensus of -4.5 (DK, FanDuel, Covers) and -5.5 (others)
MKT_TOTAL = 161.5          # range 160.5 (DK via Writing Illini / FanDuel) to 162.5
ML_ILL, ML_UCONN = -230, +190   # DraftKings, search-reported

# KenPom-style fundamentals (search-reported, early December)
ILL_ADJO, ILL_ADJD, ILL_TEMPO = 131.1, 95.9, 74.2
UC_ADJD, UC_TEMPO = 95.5, 65.7
UC_ADJO = 122.3            # backed out from Torvik's ILL-by-6 projection (see AUDIT)
D1_AVG_EFF, D1_AVG_TEMPO = 108.5, 68.0
SITE_EDGE_ILL = 1.5        # United Center: neutral floor, Illinois crowd (~45% of 3.2 HCA)

# Residual spread of real outcomes around closing numbers in men's CBB
SD_MARGIN, SD_TOTAL, RHO = 11.0, 16.5, 0.0
BLEND_MKT = 0.65           # weight on the market
SHRINK = 0.20              # calibration shrink toward market no-vig
N = 400_000


def implied(ml):
    return 100 / (ml + 100) if ml > 0 else -ml / (-ml + 100)


def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


# ------------------------------------------------------- fundamentals
poss = ILL_TEMPO * UC_TEMPO / D1_AVG_TEMPO
ill_pts = ILL_ADJO * UC_ADJD / D1_AVG_EFF * poss / 100 + SITE_EDGE_ILL / 2
uc_pts = UC_ADJO * ILL_ADJD / D1_AVG_EFF * poss / 100 - SITE_EDGE_ILL / 2
f_margin, f_total = ill_pts - uc_pts, ill_pts + uc_pts

# --------------------------------------------------------------- blend
m_margin = -MKT_SPREAD_ILL
margin = BLEND_MKT * m_margin + (1 - BLEND_MKT) * f_margin
total = BLEND_MKT * MKT_TOTAL + (1 - BLEND_MKT) * f_total
ill_tt, uc_tt = (total + margin) / 2, (total - margin) / 2

# no-vig moneyline
pi, pu = implied(ML_ILL), implied(ML_UCONN)
nv_ill = pi / (pi + pu)

# ---------------------------------------------------------- simulation
sims = []
for _ in range(N):
    z1 = random.gauss(0, 1)
    z2 = RHO * z1 + math.sqrt(1 - RHO ** 2) * random.gauss(0, 1)
    m = margin + SD_MARGIN * z1
    t = total + SD_TOTAL * z2
    sims.append((m, t))


def p(f):
    return sum(1 for s in sims if f(*s)) / N


def shrink(pm, pmkt):
    return pm - SHRINK * (pm - pmkt)


def fair(prob):
    return f"{-round(100*prob/(1-prob))}" if prob >= 0.5 else f"+{round(100*(1-prob)/prob)}"


rows = []
def add(name, pm, pmkt=None):
    pmkt = 0.5 if pmkt is None else pmkt
    pf = shrink(pm, pmkt)
    rows.append((name, pm, pf, fair(pf)))

# market reference for spread/total sides is ~0.5 (priced at -110ish);
# for alternates the market reference is the normal model on the market line
def mref(f_m, f_t):
    return f_m, f_t

add("Illinois ML", p(lambda m, t: m > 0), nv_ill)
add("UConn ML", p(lambda m, t: m < 0), 1 - nv_ill)
for line in (4.5, 5.5):
    add(f"Illinois -{line}", p(lambda m, t, l=line: m > l), 1 - phi((line - m_margin) / SD_MARGIN))
    add(f"UConn +{line}", p(lambda m, t, l=line: m < l), phi((line - m_margin) / SD_MARGIN))
for line in (9.5, 11.5, 13.5, 15.5):
    add(f"UConn +{line} (alt cushion)", p(lambda m, t, l=line: m < l), phi((line - m_margin) / SD_MARGIN))
for line in (160.5, 162.5):
    add(f"Over {line}", p(lambda m, t, l=line: t > l), 1 - phi((line - MKT_TOTAL) / SD_TOTAL))
    add(f"Under {line}", p(lambda m, t, l=line: t < l), phi((line - MKT_TOTAL) / SD_TOTAL))
for line in (145.5, 150.5):
    add(f"Over {line} (alt)", p(lambda m, t, l=line: t > l), 1 - phi((line - MKT_TOTAL) / SD_TOTAL))
for line in (172.5, 177.5):
    add(f"Under {line} (alt)", p(lambda m, t, l=line: t < l), phi((line - MKT_TOTAL) / SD_TOTAL))
mkt_ill_tt = (MKT_TOTAL + m_margin) / 2
for line in (72.5, 75.5):
    add(f"Illinois team total Over {line}",
        p(lambda m, t, l=line: (t + m) / 2 > l), 1 - phi((line - mkt_ill_tt) / 10.0))
add("Final margin within 10 either way", p(lambda m, t: abs(m) < 10))

print(f"Possessions {poss:.1f} | fundamentals ILL {ill_pts:.1f} - UConn {uc_pts:.1f} "
      f"(margin {f_margin:+.1f}, total {f_total:.1f})")
print(f"Market      ILL by {m_margin:.1f}, total {MKT_TOTAL} | no-vig ILL ML {nv_ill:.3f}")
print(f"BLENDED     ILL {ill_tt:.1f} - UConn {uc_tt:.1f} (margin {margin:+.1f}, total {total:.1f})")
print()
print(f"{'market':38s} {'raw P':>7s} {'final P':>8s} {'fair':>6s}")
for name, pm, pf, fa in sorted(rows, key=lambda r: -r[2]):
    print(f"{name:38s} {pm:7.3f} {pf:8.3f} {fa:>6s}")

# most likely exact-ish score: round blended team means
print(f"\nPoint forecast: Illinois {round(ill_tt)}, UConn {round(uc_tt)}")
lo = sorted(s[0] for s in sims)
print(f"Margin 80% band: ILL {lo[int(.1*N)]:+.1f} to {lo[int(.9*N)]:+.1f}")
