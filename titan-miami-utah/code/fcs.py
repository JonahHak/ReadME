from lab import *; import lab
G=allg(); C=T.F; f=(G.hd!="fbs")|(G.ad!="fbs"); print("FCS games per season",G[f].groupby("season").size().to_dict())
def cap(g,k):  # compress FCS-game scores/efficiency margins toward each other
    g=g.copy(); m=(g.hd!="fbs")|(g.ad!="fbs")
    for c in C:
        a,b=g[c+"_h"].astype(float),g[c+"_a"].astype(float); mid=(a+b)/2; g[c+"_h"]=np.where(m,mid+(a-mid)*k,a); g[c+"_a"]=np.where(m,mid+(b-mid)*k,b)
    return g
V={"chained":G,"drop FCS all seasons":G[~f],"halve FCS margins":cap(G,.5),"drop FCS-v-FCS only":G[~((G.hd!="fbs")&(G.ad!="fbs"))],"drop FBS-v-FCS only":G[~(((G.hd=="fbs")!=(G.ad=="fbs")))]}
def run(n,g):
    R,P=walk(g,C,n=1,chain=True); q,_=query(g,P,C,"Miami","Utah"); return n,R,q
Z={n:(R,q) for n,R,q in Parallel(3)(delayed(run)(n,g) for n,g in V.items())}
B=Z["chained"][0].set_index("game_id"); base={}
for y,X in (("mar",T.MX),("tot",T.TX)):
    hb=hold(B,X,y); base[y]=hb
    for n,(R,q) in Z.items():
        R=R.set_index("game_id"); h=hold(R,X,y).reindex(hb.index); a=compare(B,hb,h,y); e=lambda s:(B[y].loc[hb.index]-s.loc[hb.index]).abs()
        print(y,f"{n:22s} MAE {a[1]:.3f} gain {a[2]:+.3f} 90%[{a[3][0]:+.3f},{a[3][1]:+.3f}] by season",(e(hb)-e(h)).groupby(B.season.loc[hb.index]).mean().round(3).to_dict(),"Mia-Uta %.2f"%T.stack(R[R.season<2026],X,y)(q)[0])
# late season only (wk>=13): does dropping FCS help when plenty of FBS games exist?
R=Z["drop FCS all seasons"][0].set_index("game_id"); hb=base["mar"]; h=hold(R,T.MX).reindex(hb.index); m=B.wk.loc[hb.index]>=12; d=(B.mar.loc[hb.index]-hb).abs()-(B.mar.loc[hb.index]-h).abs(); print("wk>=12 gain %.3f se %.3f n %d"%(d[m].mean(),d[m].std()/m.sum()**.5,m.sum()))
# when the two versions disagree by 2+ points, who is closer?
z=(hb-h).abs()>=2; print("disagree>=2: n",z.sum(),"chained MAE %.2f drop MAE %.2f"%((B.mar.loc[hb.index]-hb).abs()[z].mean(),(B.mar.loc[hb.index]-h).abs()[z].mean()))
pd.to_pickle(Z,"fcsZ.pkl")
