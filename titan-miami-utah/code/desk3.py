import pandas as pd, numpy as np; pd.set_option('display.width',230)
d=pd.read_pickle("d26.pkl"); d["date"]=d.start_date.str[:10]; tx=d.play_text.astype(str)
P=d[(d.rush==1)|(d["pass"]==1)]; R=P[P.rush==1]
u=R[R.offense_play=="Utah"]; nq=u[u.rusher_player_name!="D.Dampier"]; 
h=nq.date<"2026-11-07"; hx=nq.date.between("2026-09-13","2026-11-06")
for n,x in (("Parker thru Oct",nq[h&(nq.rusher_player_name=="W.Parker")]),("Parker BYU on",nq[~h&(nq.rusher_player_name=="W.Parker")]),("Bray all",nq[nq.rusher_player_name=="D.Bray"]),("All RB runs thru Oct (no Idaho)",nq[hx]),("All RB runs Nov on",nq[~h]),("All RB season",nq)): print(f"{n:34s} n {len(x):3d} ypc {x.yards_gained.mean():.2f} EPA {x.EPA.clip(-4.5,4.5).mean():+.3f} SR {x.success.mean():.3f}")
print("Dampier share of Utah runs thru Oct %.2f Nov on %.2f"%((u[u.date<'2026-11-07'].rusher_player_name=='D.Dampier').mean(),(u[u.date>='2026-11-07'].rusher_player_name=='D.Dampier').mean()))
# turnovers, box scores
b=pd.read_parquet("../data/team_box_2026.parquet"); s=pd.read_parquet("../data/cfb_schedule_2026.parquet"); b=b.merge(b[["game_id","team_id","interceptions","fumblesLost","totalPenaltiesYards"]],on="game_id",suffixes=("","_o")); b=b[b.team_id!=b.team_id_o]
for t in ("Miami Hurricanes","Utah Utes"):
    x=b[b.team_name.astype(str).str.contains(t.split()[0])&(b.team_abbreviation.isin(["MIA","UTAH"]))]; I=lambda c:pd.to_numeric(x[c],errors='coerce').sum(); print(t,len(x),"giveaways",I("interceptions")+I("fumblesLost"),"(int",I("interceptions"),"fum",I("fumblesLost"),") takeaways",I("interceptions_o")+I("fumblesLost_o"),"(int",I("interceptions_o"),"fum",I("fumblesLost_o"),")", "rush/pass/plays per game", round(pd.to_numeric(x.rushingAttempts).mean(),1), x.completionAttempts.tolist()[-3:], "top", x.possessionTime.tolist()[-4:])
for t,k in (("Miami","J.Weinberg"),("Utah","D.Curtis")):
    f=d[d.play_type.astype(str).str.contains("Field Goal")&tx.str.contains(k.replace(".","\\."))]; y=tx[f.index].str.extract(r"from (\d+) yards")[0].astype(float); print(k,"made",(f.play_type=="Field Goal Good").sum(),"of",len(f),"dists missed",y[f.play_type!="Field Goal Good"].tolist(),"makes 40+",((y>=40)&(f.play_type=="Field Goal Good")).sum())
# plays/tempo, drives
for t in ("Miami","Utah"):
    x=P[P.offense_play==t]; y=P[P.defense_play==t]; n=x.groupby("game_id").size(); print(t,"off plays/g %.1f last5 %.1f"%(n.mean(),x.groupby("date").size().tail(5).mean()),"def plays/g %.1f"%y.groupby("game_id").size().mean(),"pass rate %.3f"%x["pass"].mean())
# QB sack history
for yv,nm in ((2024,"Darian Mensah"),(2025,"Darian Mensah"),(2026,"D.Mensah"),(2024,"Devon Dampier"),(2025,"Devon Dampier"),(2026,"D.Dampier")):
    e=pd.read_parquet(f"pbp_{yv}.parquet",columns=["offense_play","play_text","pass","rush","sack","rusher_player_name","passer_player_name","yards_gained","EPA"]); short=nm.split()[-1]
    a=e[(e["pass"]==1)&e.play_text.astype(str).str.contains(short)&(e.offense_play.isin(["Tulane","Duke","Miami","New Mexico","Utah"]))]; r=e[(e.rush==1)&e.rusher_player_name.astype(str).str.contains(short)&e.offense_play.isin(["Tulane","Duke","Miami","New Mexico","Utah"])]
    print(yv,nm,a.offense_play.mode()[0] if len(a) else "-","dropbacks",len(a),"sack rate %.3f"%(a.sack.mean() if len(a) else np.nan),"runs",len(r),"yds",r.yards_gained.sum(),"EPA %.2f"%r.EPA.mean())
