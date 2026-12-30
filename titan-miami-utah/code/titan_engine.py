import pandas as pd, numpy as np, os, sys, urllib.request
from sklearn.linear_model import RidgeCV
URL="https://github.com/sportsdataverse/sportsdataverse-data/releases/download/cfbfastR_cfb_pbp/play_by_play_%d.parquet"
YEARS=[2019,2021,2022,2023,2024,2025,2026]; HOLD=[2023,2024,2025,2026]
# Betting columns (spread, over_under) and win-probability columns are never loaded.
COLS=["game_id","season","start_date","neutral_site","home","away","home_team_division","away_team_division","pos_team","def_pos_team",
"offense_play","offense_score","defense_score","period","EPA","success","rush","pass","yards_gained","game_play_number"]
def load(y):
    f=f"pbp_{y}.parquet"
    if not os.path.exists(f): urllib.request.urlretrieve(URL%y,f)
    d=pd.read_parquet(f,columns=COLS).sort_values(["game_id","game_play_number"])
    h=d.offense_play==d.home
    d["hs"]=np.where(h,d.offense_score,d.defense_score); d["vs"]=np.where(h,d.defense_score,d.offense_score)
    g=d.groupby("game_id").agg(season=("season","first"),date=("start_date","first"),neu=("neutral_site","first"),home=("home","first"),
      away=("away","first"),hd=("home_team_division","first"),ad=("away_team_division","first"),hs=("hs","max"),vs=("vs","max"))
    g=g.join(d[d.period<=4].groupby("game_id").agg(pts_h=("hs","max"),pts_a=("vs","max")))
    p=d[((d.rush==1)|(d["pass"]==1))&d.EPA.notna()].copy(); gap=(p.hs-p.vs).abs()
    p=p[(p.period==1)|((p.period==2)&(gap<=38))|((p.period==3)&(gap<=28))|((p.period>=4)&(gap<=22))]   # garbage time out
    p["epa"]=p.EPA.clip(-4.5,4.5); p["ex"]=((p["pass"]==1)&(p.yards_gained>=20))|((p.rush==1)&(p.yards_gained>=12))
    t=p.groupby(["game_id","pos_team"]).agg(epa=("epa","mean"),sr=("success","mean"),ex=("ex","mean")).reset_index()
    for s,c in (("h","home"),("a","away")):
        g=g.reset_index().merge(t.rename(columns={"pos_team":c,"epa":"epa_"+s,"sr":"sr_"+s,"ex":"ex_"+s}),on=["game_id",c]).set_index("game_id")
    return g.reset_index()
def fit(tr,c,prior=None,lam=3.0):   # ridge offense + defense ratings, shrunk toward half of last year's
    h=tr.home.where(tr.hd=="fbs","FCS"); a=tr.away.where(tr.ad=="fbs","FCS"); prior=prior or {}
    T=sorted(set(h)|set(a)|{k[1] for k in prior}); ix={t:i for i,t in enumerate(T)}; n=len(T); m=len(tr)
    H,A=h.map(ix).values,a.map(ix).values; X=np.zeros((2*m,2*n+2)); r=np.arange(2*m); nn=np.r_[tr.neu,tr.neu].astype(bool)
    X[r,np.r_[H,A]]=1; X[r,n+np.r_[A,H]]=1; X[:,2*n]=1; X[:m,-1]=.5; X[m:,-1]=-.5; X[nn,-1]=0
    y=np.r_[tr[c+"_h"],tr[c+"_a"]].astype(float); k=~np.isnan(y); P=np.zeros(2*n+2)
    for (s,t),v in prior.items(): P[ix[t]+(0 if s=="o" else n)]=v
    X,y=X[k],y[k]; mu=y.mean(); L=np.full(2*n+2,lam); L[-2]=1e-6; L[-1]=1
    b=np.linalg.solve(X.T@X+np.diag(L),X.T@(y-mu-X@P))+P
    return dict(mu=mu+b[-2],hfa=b[-1],o=dict(zip(T,b[:n])),d=dict(zip(T,b[n:2*n])))
def pair(m,h,a,neu):
    z=0 if neu else m["hfa"]/2
    return m["mu"]+m["o"].get(h,0)+m["d"].get(a,0)+z, m["mu"]+m["o"].get(a,0)+m["d"].get(h,0)-z
F=["pts","epa","sr","ex"]; MX=[f+"_m" for f in F]+["hf"]; TX=["pts_t","epa_t"]
def feats(M,h,a,neu):
    o={"hf":0. if neu else 1.}
    for c in F: x,y=pair(M[c],h,a,neu); o[c+"_m"]=x-y; o[c+"_t"]=x+y
    return o
half=lambda e:{c:{**{("o",t):.5*v for t,v in e[c]["o"].items()},**{("d",t):.5*v for t,v in e[c]["d"].items()}} for c in F}
def build():
    G=pd.concat([load(y) for y in YEARS]); G["date"]=pd.to_datetime(G.date,utc=True,format="ISO8601")
    G=G[G.hs+G.vs>0].sort_values("date").reset_index(drop=True); G["neu"]=G.neu.astype(bool); rows=[]; pr={}
    for s in YEARS:
        S=G[G.season==s].copy(); S["wk"]=((S.date-S.date.min()).dt.days+2)//7
        for w in sorted(S.wk.unique()):
            te=S[(S.wk==w)&(S.hd=="fbs")&(S.ad=="fbs")]
            if w<4 or te.empty: continue
            M={c:fit(S[S.wk<w],c,pr.get(c)) for c in F}       # only games from earlier weeks
            for g in te.itertuples(): rows.append(dict(season=s,wk=w,mar=g.hs-g.vs,tot=g.pts_h+g.pts_a,**feats(M,g.home,g.away,g.neu)))
        last,pr=(S,pr),half({c:fit(S,c) for c in F})
    return pd.DataFrame(rows),last
def stack(tr,X,y): m,v=tr[X].mean(),tr[X].std()+1e-9; f=RidgeCV(alphas=[1,10,100,1000]).fit((tr[X]-m)/v,tr[y]); return lambda q:f.predict((q[X]-m)/v)
if __name__=="__main__":
    R,(S,pr)=build(); E=[]
    for s in HOLD:
        tr,te=R[R.season<s],R[R.season==s].copy(); te["em"]=te.mar-stack(tr,MX,"mar")(te); te["et"]=te.tot-stack(tr,TX,"tot")(te); E.append(te)
    E=pd.concat(E); print("Holdout games",len(E),"| margin MAE %.2f | total MAE %.2f | margin error SD %.1f"%(E.em.abs().mean(),E.et.abs().mean(),E.em.std()))
    print("Margin error by season",E.groupby("season").em.apply(lambda x:round(x.abs().mean(),2)).to_dict())
    if len(sys.argv)>=3:   # python titan_engine.py "Team A" "Team B" [YYYY-MM-DD cutoff]; neutral site
        a,b=sys.argv[1:3]; cut=pd.Timestamp(sys.argv[3] if len(sys.argv)>3 else "2026-12-30",tz="UTC"); S=S[S.date<cut]
        M={c:fit(S,c,pr.get(c)) for c in F}; q=pd.DataFrame([feats(M,a,b,True)]); H=R[R.season<2026]
        m,t=stack(H,MX,"mar")(q)[0],stack(H,TX,"tot")(q)[0]; rng=np.random.default_rng(1)
        j=rng.integers(len(E),size=100000); sim=m+rng.choice([-1,1],100000)*E.em.values[j]; tt=t+E.et.values[j]
        print("Last game used:",S.date.max().date()); print(f"{a} margin {m:+.1f} | total {t:.1f} | {a} win prob {(sim>0).mean():.3f}")
        print("Margin 50/80/90% ranges",[tuple(np.percentile(sim,[50-k/2,50+k/2]).round(1)) for k in (50,80,90)]); print("Total 80% range",np.percentile(tt,[10,90]).round(1))
