import pandas as pd, numpy as np; pd.set_option('display.width',230); pd.set_option('display.max_rows',200)
from lab import allg,T
d=pd.read_pickle("d26.pkl"); d["date"]=d.start_date.str[:10]; tx=d.play_text.astype(str)
d["psr"]=tx.str.extract(r"#\d+ ([A-Z][\w'\-]*\.[\w'\-\. ]+?) (?:pass|sacked)")[0]; d["tgt"]=tx.str.extract(r"(?:to|intended for) #\d+ ([A-Z][\w'\-]*\.[\w'\-\. ]+?) (?:caught|thrown|INTERCEPTED|intercepted)")[0]
d["depth"]=tx.str.extract(r"(?:complete|incomplete|intercepted) (short|deep)")[0]; d["hur"]=tx.str.contains("hurried")
P=d[((d.rush==1)|(d["pass"]==1))].copy(); DB=P[P["pass"]==1]; RU=P[P.rush==1]
M=pd.read_pickle("M.pkl"); G=allg(); S=G[G.season==2026]; fb=set(S[S.hd=="fbs"].home)
rk=lambda c,s,neg:{t:i+1 for i,t in enumerate(sorted(fb,key=lambda t:(1 if neg else -1)*M[c][s].get(t,0)))}
print("== opponent-adjusted ranks (of %d)"%len(fb))
for n,c in (("points","pts"),("EPA/play","epa"),("success","sr"),("explosive","ex"),("dropback EPA","db"),("RB run EPA","rb"),("pts/drive","ppd")):
    o,e=rk(c,"o",False),rk(c,"d",True); print(f"{n:14s} Miami off {o['Miami']:3d} def {e['Miami']:3d} | Utah off {o['Utah']:3d} def {e['Utah']:3d}")
ov={t:M['pts']['o'].get(t,0)-M['pts']['d'].get(t,0) for t in fb}; r={t:i+1 for i,t in enumerate(sorted(fb,key=lambda t:-ov[t]))}; print("overall",[(t,r[t],round(ov[t],1)) for t in ("Miami","Utah")])
for t in ("Miami","Utah"):
    k=S[(S.home==t)|(S.away==t)]; op=[(a if h==t else h) for h,a in zip(k.home,k.away)]; print(t,"SOS mean opp rating %.1f"%np.mean([ov.get(o,M['pts']['o']['FCS']-M['pts']['d']['FCS']) for o in op]), sorted([(r.get(o,999),o) for o in op])[:14])
print("\n== Dropbacks by game: Miami offense / Utah defense")
for lab,f in (("Miami OFF",DB.offense_play=="Miami"),("Utah DEF",DB.defense_play=="Utah"),("Utah OFF",DB.offense_play=="Utah"),("Miami DEF",DB.defense_play=="Miami")):
    x=DB[f]; g=x.groupby(["date","defense_play" if "OFF" in lab else "offense_play"]).agg(n=("EPA","size"),epa=("EPA","mean"),sr=("success","mean"),x20=("yards_gained",lambda v:(v>=20).sum()),sk=("sack","sum"),int_=("int","sum"),yds=("yards_gained","sum"),deep=("depth",lambda v:(v=="deep").sum()),hur=("hur","sum"))
    g["skr"]=g.sk/g.n; print(lab,"season sack rate %.3f"%x.sack.mean(),"SR %.3f"%x.success.mean()); print(g.round(2).to_string())
z=[(rk("db","o",False).get(o,999),o) for o in P[P.defense_play=="Utah"].offense_play.unique()]; print("Utah faced pass offenses (rank)",sorted(z)); z=[(rk("db","d",True).get(o,999),o) for o in P[P.offense_play=="Miami"].defense_play.unique()]; print("Miami faced pass D ranks",sorted(z))
x=DB[(DB.offense_play=="Miami")]; print("\nMiami targets by period"); 
for lab,m in (("before Dec",x.date<"2026-12-01"),("Dec",x.date>"2026-12-01")): y=x[m&x.tgt.notna()]; print(lab,(y.tgt.value_counts(normalize=True).head(7)).round(2).to_dict(),"deep share %.2f"%(x[m].depth=="deep").mean())
tg=x[x.tgt=="M.Toney"]; print("Toney by game",tg.groupby("date").agg(t=("EPA","size"),c=("completion","sum"),y=("yards_gained","sum"),epa=("EPA","mean")).round(2).T.to_string())
print("\n== Rushing non-QB by game"); 
for t in ("Miami","Utah"):
    y=RU[(RU.offense_play==t)]; top=y.rusher_player_name.value_counts().head(6).index; pv=y[y.rusher_player_name.isin(top)].pivot_table(index="date",columns="rusher_player_name",values="yards_gained",aggfunc=["size","sum"]).fillna(0).astype(int); print(t); print(pv.to_string())
    print(t,"stuffed rate %.3f"%(y.yards_gained<=0).mean(),"rush SR %.3f"%y.success.mean(),"12+ rate %.3f"%(y.yards_gained>=12).mean())
