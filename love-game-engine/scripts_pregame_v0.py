import numpy as np, json, datetime, hashlib
from math import erf,sqrt
rng=np.random.default_rng(20261207)
mkt_spread=6.5; mkt_total=51.5; fund_margin=2.97; fund_total=50.0
ml_h,ml_a=-263,217
imp=lambda o: -o/(-o+100) if o<0 else 100/(o+100)
nv=imp(ml_h)/(imp(ml_h)+imp(ml_a))
mu_m=0.65*mkt_spread+0.35*fund_margin; mu_t=0.65*mkt_total+0.35*fund_total
N=400000
m=rng.normal(mu_m,13.5,N); t=rng.normal(mu_t,0.28*mu_t,N)
sea=(t+m)/2; dal=(t-m)/2
# market-only reference sims for the shrink target
mm=rng.normal(mkt_spread,13.5,N); tm=rng.normal(mkt_total,0.28*mkt_total,N)
def board():
    mk={}
    mk['SEA ML']=(m>0, mm>0)
    mk['SEA -6.5']=(m>6.5, mm>6.5); mk['DAL +6.5']=(m<6.5, mm<6.5)
    for a in [3.5,7.5,10.5,13.5]: mk[f'DAL +{6.5+a}']=(m<6.5+a, mm<6.5+a)
    mk['SEA +3.5 (alt)']=(m>-3.5, mm>-3.5)
    mk['Over 51.5']=(t>51.5,tm>51.5); mk['Under 51.5']=(t<51.5,tm<51.5)
    for L in [37.5,40.5,43.5]: mk[f'Over {L}']=(t>L,tm>L)
    for L in [62.5,65.5]: mk[f'Under {L}']=(t<L,tm<L)
    sm=(tm+mm)/2; dm=(tm-mm)/2
    for L in [17.5,20.5,23.5]: mk[f'SEA TT o{L}']=(sea>L, sm>L)
    for L in [13.5,16.5,19.5]: mk[f'DAL TT o{L}']=(dal>L, dm>L)
    out=[]
    for k,(a,b) in mk.items():
        raw=a.mean(); ref=b.mean()
        if k=='SEA ML': ref=nv
        fin=min(0.97,0.8*raw+0.2*ref)
        fair=round(-100*fin/(1-fin)) if fin>=0.5 else round(100*(1-fin)/fin)
        out.append(dict(market=k,raw_p=round(raw,4),market_ref_p=round(ref,4),final_p=round(fin,4),fair_american=fair))
    return out
b=board()
rec=dict(game_id='2026_13_DAL_SEA',matchup='Dallas Cowboys @ Seattle Seahawks',kickoff_et='2026-12-07 20:15',
 logged_at_utc=datetime.datetime.utcnow().isoformat(timespec='seconds')+'Z',engine='v0-houserules (pre-backtest; NFL SNF prompt rules)',
 inputs=dict(market_spread_home=mkt_spread,market_total=mkt_total,ml_home=ml_h,ml_away=ml_a,market_nv_home=round(nv,4),
   fund_margin=fund_margin,fund_total=fund_total,fund_source='ridge(lambda=8) on 2026 REG margins, nflverse games.csv; total = avg of PF/PA cross',
   price_status='search-reported (DK via NBC/SI/Cleatz: SEA -6.5 -115, o/u 51.5); nflverse close SEA -6, ML -263/+217'),
 blended=dict(margin_home=round(mu_m,2),total=round(mu_t,2),proj_score=f'SEA {round((mu_t+mu_m)/2,1)} - DAL {round((mu_t-mu_m)/2,1)}'),
 gates=dict(side_disagreement=round(abs(mu_m-mkt_spread),2),side_edge=abs(mu_m-mkt_spread)>=1.5,total_disagreement=round(abs(mu_t-mkt_total),2),total_edge=abs(mu_t-mkt_total)>=2.0),
 board=b)
s=json.dumps(rec,indent=1); rec['sha256']=hashlib.sha256(s.encode()).hexdigest()
open('predictions/2026-12-07_DAL_at_SEA_PREGAME_v0.json','w').write(json.dumps(rec,indent=1))
print(json.dumps({k:rec[k] for k in ['logged_at_utc','blended','gates']},indent=1))
for r in sorted(b,key=lambda r:-r['final_p']): print(f"{r['market']:16s} raw {r['raw_p']:.3f} final {r['final_p']:.3f} fair {r['fair_american']}")
