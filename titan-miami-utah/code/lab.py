"""Shared lab: extended per-game features, walk-forward ratings for any column, configurable carry/lam."""
import os
for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"): os.environ.setdefault(k,"1")
import pandas as pd, numpy as np, titan_engine as T
from joblib import Parallel, delayed
X2=["db","qr","rb","ppd","tdr","fgr","drv","qbs","stf"]
def extra(y):
    c=["game_id","home","away","offense_play","offense_score","defense_score","period","EPA","rush","pass","yards_gained","passer_player_name","rusher_player_name",
       "drive_id","drive_result_detailed","drive_start_yards_to_goal","game_play_number","play_text"]
    d=pd.read_parquet(f"pbp_{y}.parquet",columns=c).sort_values(["game_id","game_play_number"])
    gap=(d.offense_score-d.defense_score).abs()
    keep=(d.period==1)|((d.period==2)&(gap<=38))|((d.period==3)&(gap<=28))|((d.period>=4)&(gap<=22))
    p=d[keep&((d.rush==1)|(d["pass"]==1))&d.EPA.notna()].copy(); p["epa"]=p.EPA.clip(-4.5,4.5)
    tx=p.play_text.astype(str).str.extract(r"#\d+ ([A-Z][\w'\-]*\.[\w'\-\. ]+?) (?:pass|sacked)")[0]
    p["psr"]=p.passer_player_name.where(p.passer_player_name.notna()&(tx.isna()),tx)
    pa=p[p["pass"]==1].groupby(["offense_play","psr"]).size(); qb=set(pa[pa>=25].index)
    p["isqb"]=[(a,b) in qb for a,b in zip(p.offense_play,p.rusher_player_name)]
    k=["game_id","offense_play"]; db=p["pass"]==1; ru=p.rush==1
    t=pd.DataFrame({"db":p[db].groupby(k).epa.mean(),"rb":p[ru&~p.isqb].groupby(k).epa.mean(),"stf":(p[ru].yards_gained<=0).groupby([p[ru].game_id,p[ru].offense_play]).mean()})
    q=p[ru&p.isqb].groupby(k).epa.agg(["sum","size"]); n=p.groupby(k).size()
    t["qr"]=(q["sum"]/n).reindex(n.index).fillna(0); t["qbs"]=(q["size"]/n).reindex(n.index).fillna(0)
    r=d[(d.period<=4)&((d.rush==1)|(d["pass"]==1))&d.drive_id.notna()]
    r=r.assign(g=keep.loc[r.index]).groupby("drive_id").agg(game_id=("game_id","first"),offense_play=("offense_play",lambda s:s.iloc[0]),res=("drive_result_detailed","last"),g=("g","first"))
    r["td"]=r.res.isin(["Rushing Touchdown","Passing Touchdown","Fumble Recovery (Own) Touchdown"]); r["fg"]=r.res=="Field Goal Good"
    t["drv"]=r.groupby(k).size(); e=r[r.g&~r.res.isin(["End Half","End Game"])]
    t["tdr"]=e.groupby(k).td.mean(); t["fgr"]=e.groupby(k).fg.mean(); t["ppd"]=7*t.tdr+3*t.fgr
    return t.reset_index().rename(columns={"offense_play":"tm"})
def games(y):
    f=f"g2_{y}.pkl"
    if os.path.exists(f): return pd.read_pickle(f)
    g=T.load(y); t=extra(y)
    for s,c in (("h","home"),("a","away")): g=g.merge(t.rename(columns={"tm":c,**{x:f"{x}_{s}" for x in X2}}),on=["game_id",c],how="left")
    g.to_pickle(f); return g
def allg():
    G=pd.concat(Parallel(4)(delayed(games)(y) for y in T.YEARS)); G["date"]=pd.to_datetime(G.date,utc=True,format="ISO8601")
    G=G[G.hs+G.vs>0].sort_values("date").reset_index(drop=True); G["neu"]=G.neu.astype(bool)
    G["wk"]=G.groupby("season").date.transform(lambda d:((d-d.min()).dt.days+2)//7); return G
def scale(e,cols,k): return {c:{**{("o",t):k*v for t,v in e[c]["o"].items()},**{("d",t):k*v for t,v in e[c]["d"].items()}} for c in cols}
def priors(G,cols,carry,lam,chain=False):
    P={};pr={}
    for s in T.YEARS: P[s]=pr; pr=scale({c:T.fit(G[G.season==s],c,pr.get(c) if chain else None,lam) for c in cols},cols,carry)
    return P
def week(S,w,pr,cols,lam):
    te=S[(S.wk==w)&(S.hd=="fbs")&(S.ad=="fbs")]
    if w<4 or te.empty: return []
    tr=S[S.wk<w]; M={c:T.fit(tr,c,pr.get(c),lam) for c in cols}; out=[]
    for g in te.itertuples():
        o=dict(game_id=g.game_id,season=g.season,wk=w,home=g.home,away=g.away,neu=g.neu,hf=0. if g.neu else 1.,mar=g.hs-g.vs,tot=g.pts_h+g.pts_a)
        for c in cols: x,y=T.pair(M[c],g.home,g.away,g.neu); o[c+"_m"]=x-y; o[c+"_t"]=x+y
        out.append(o)
    return out
def walk(G,cols,carry=.5,lam=3.0,n=4,chain=False):
    P=priors(G,cols,carry,lam,chain); J=[(G[G.season==s],w,P[s]) for s in T.YEARS for w in sorted(G[G.season==s].wk.dropna().unique())]
    R=Parallel(n)(delayed(week)(S,w,p,cols,lam) for S,w,p in J); return pd.DataFrame([r for x in R for r in x]),P
def query(G,P,cols,a,b,lam=3.0,cut="2026-12-30"):
    S=G[(G.season==2026)&(G.date<pd.Timestamp(cut,tz="UTC"))]; M={c:T.fit(S,c,P[2026].get(c),lam) for c in cols}; o={"hf":0.}
    for c in cols: x,y=T.pair(M[c],a,b,True); o[c+"_m"]=x-y; o[c+"_t"]=x+y; o[c+"_x"]=x; o[c+"_y"]=y
    return pd.DataFrame([o]),M
def hold(R,X,y="mar"):
    out=[]
    for s in T.HOLD: te=R[R.season==s]; out.append(pd.Series(T.stack(R[R.season<s],X,y)(te),index=te.index))
    return pd.concat(out)
def compare(R,base,new,y="mar",B=4000,seed=0):
    a=(R.loc[base.index,y]-base).abs(); b=(R.loc[new.index,y]-new).abs(); d=(a-b); g=d.groupby([R.season.loc[d.index],R.wk.loc[d.index]]).agg(["sum","size"]).values
    r=np.random.default_rng(seed); i=r.integers(len(g),size=(B,len(g))); z=g[i,0].sum(1)/g[i,1].sum(1)
    return a.mean(),b.mean(),d.mean(),np.percentile(z,[5,95])
