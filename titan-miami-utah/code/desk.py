import pandas as pd, numpy as np, re; pd.set_option('display.width',230); pd.set_option('display.max_colwidth',140); pd.set_option('display.max_rows',200)
c=["game_id","start_date","home","away","offense_play","defense_play","pos_team","period","play_type","play_text","down","distance","yards_to_goal","yards_gained","EPA","success","rush","pass","sack","int","completion","rusher_player_name","offense_score","defense_score","game_play_number","clock_minutes","drive_id","penalty_flag"]
d=pd.read_parquet("pbp_2026.parquet",columns=c).sort_values(["start_date","game_id","game_play_number"]); d.to_pickle("d26.pkl")
d["psr"]=d.play_text.astype(str).str.extract(r"#\d+ ([A-Z][\w'\-]*\.[\w'\-\. ]+?) (?:pass|sacked)")[0]; d["date"]=d.start_date.str[:10]
P=d[((d.rush==1)|(d["pass"]==1))]
qbn=P[P["pass"]==1].groupby(["offense_play","psr"]).size(); qb={k for k,v in qbn.items() if v>=8}
P=P.assign(isqb=[(a,b) in qb for a,b in zip(P.offense_play,P.rusher_player_name)])
print("== QB non-sack runs ALLOWED by game")
for t in ("Miami","Utah"):
    x=P[(P.defense_play==t)&(P.rush==1)&P.isqb]; g=x.groupby(["date","offense_play"]).agg(n=("yards_gained","size"),yds=("yards_gained","sum"),epa=("EPA","mean"),sr=("success","mean")); print(t,"total",len(x),x.yards_gained.sum(),round(x.EPA.mean(),3)); print(g.round(2).to_string())
D=P[(P.offense_play=="Utah")&(P.rusher_player_name=="D.Dampier")&(P.rush==1)]
print("Dampier",len(D),D.yards_gained.sum(),D.EPA.mean().round(3)); print(D.groupby("date").agg(n=("yards_gained","size"),y=("yards_gained","sum"),epa=("EPA","mean")).round(2).T.to_string())
def kind(x): return np.where((x.down>=3)&(x.distance>=5)|((x.down==2)&(x.distance>=10)),"likely scramble (pass down)",np.where((x.down>=3)&(x.distance<=2)|(x.yards_to_goal<=3),"short-yardage/goal","neutral down"))
print("Dampier by PROXY kind"); print(D.assign(k=kind(D)).groupby("k").agg(n=("EPA","size"),y=("yards_gained","mean"),epa=("EPA","mean"),sr=("success","mean")).round(2))
print("Dampier direction",D.play_text.str.extract(r"rush (left|right|middle)")[0].value_counts().to_dict())
for o in ("Wake Forest","Texas Tech"):
    x=P[(P.defense_play=="Miami")&(P.offense_play==o)&(P.rush==1)&P.isqb&(P.date>"2026-12")]; print("\nMiami allowed vs",o); print(x.assign(k=kind(x))[["period","down","distance","yards_to_goal","yards_gained","EPA","k","play_text"]].round(2).to_string())
x=P[(P.defense_play=="Utah")&(P.offense_play=="Texas Tech")&(P.rush==1)&P.isqb]; print("\nUtah allowed TTU"); print(x.assign(k=kind(x)).groupby("k").agg(n=("EPA","size"),y=("yards_gained","sum"),epa=("EPA","mean")).round(2)); print("longest",x.yards_gained.nlargest(4).tolist())
