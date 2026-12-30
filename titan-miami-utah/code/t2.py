import pandas as pd, numpy as np; pd.set_option('display.width',220)
d=pd.read_pickle("d26.pkl"); d["date"]=d.start_date.str[:10]; tx=d.play_text.astype(str); d["tgt"]=tx.str.extract(r"(?:to|intended for) #\d+ ([A-Z][\w'\-]*\.[\w'\-\. ]+?) (?:caught|thrown|INTERCEPTED|intercepted)")[0]
m=d[(d.offense_play=="Miami")&(d["pass"]==1)&d.tgt.notna()]; print(m.groupby("tgt").agg(t=("EPA","size"),epa=("EPA","mean"),y=("yards_gained","mean"),sr=("success","mean")).sort_values("t",ascending=False).head(10).round(2)); print(m[m.tgt.str.contains("Moore")].groupby("date").agg(t=("EPA","size"),epa=("EPA","mean")))
b=pd.read_parquet("../data/player_box_2026.parquet"); s=pd.read_parquet("../data/cfb_schedule_2026.parquet"); n=lambda c:pd.to_numeric(b[c],errors="coerce"); s["game_id"]=s.game_id.astype(int); b["game_id"]=b.game_id.astype(int); b=b.merge(s[["game_id","game_date","home_id","away_id","home_team","away_team"]],on="game_id"); b["opp"]=np.where(b.team_id.astype(str)==b.home_id.astype(str),b.away_id,b.home_id).astype(str); b=b.sort_values("game_date"); print("box game range",b.game_date.min(),b.game_date.max(),b.game_id.nunique()); print(b.category.unique())
for nm in ("Darian Mensah","Devon Dampier","Malachi Toney","Mark Fletcher","Javian Mallory","Wayshawn Parker","Cooper Barkate","Joshua Moore","Braden Pegan"):
    x=b[b.athlete_name.astype(str).str.contains(nm)]
    if nm=="Joshua Moore": x=x[x.team_id.astype(str)=="2390"]
    for c,col in (("passing","passingYards"),("rushing","rushingYards"),("receiving","receivingYards"),("receiving","receptions")):
        y=x[x.category==c]
        if len(y)>2: print(nm,col,pd.to_numeric(y[col]).astype(int).tolist())
# backtest: projection = shrunk blend of prior mean & opponent-allowed factor; report 10/90 quantile of actual/proj
def bt(cat,col,minv,k=3.0,qb=False):
    y=b[b.category==cat].copy(); y["v"]=pd.to_numeric(y[col],errors="coerce"); y=y.dropna(subset=["v"]); 
    if qb: 
        q=set(b[(b.category=="passing")&(pd.to_numeric(b.passingYards,errors="coerce")>100)].athlete_id); y=y[y.athlete_id.isin(q)]
    y["pm"]=y.groupby("athlete_id").v.transform(lambda v:v.shift().expanding().mean()); y["pn"]=y.groupby("athlete_id").cumcount()
    tm=y.groupby(["game_id","opp","game_date"]).v.sum().reset_index().sort_values("game_date"); tm["al"]=tm.groupby("opp").v.transform(lambda v:v.shift().expanding().mean()); lg=tm.v.mean(); y=y.merge(tm[["game_id","opp","al"]],on=["game_id","opp"]); y=y[(y.pn>=6)&(y.pm>=minv)&y.al.notna()]
    best=None
    for w in (0,.25,.5,.75,1):
        for sh in (.8,.9,1): 
            p=y.pm*sh*(y.al/lg)**w; e=(y.v-p).abs().mean()
            if best is None or e<best[0]: best=(e,w,sh,p)
    e,w,sh,p=best; r=y.v/p; f=lambda t,o: None
    al={k:g.al.iloc[-1] if len(g) else np.nan for k,g in tm.groupby("opp")}; allv=tm.groupby("opp").v.mean()
    print(f"{cat}/{col} n {len(y)} MAE {e:.1f} opp-weight {w} shrink {sh} ratio10/50/90",r.quantile([.1,.5,.9]).round(2).tolist(),"league per game %.0f"%lg,"Miami allow %.1f Utah allow %.1f"%(allv.get("2390",np.nan),allv.get("254",np.nan)))
bt("passing","passingYards",200); bt("rushing","rushingYards",45); bt("rushing","rushingYards",35,qb=True); bt("receiving","receivingYards",60); bt("receiving","receptions",5)
