from lab import *; from kal import kal; import sys
G=allg(); cols=T.F+X2; R,P=walk(G,cols); q,M=query(G,P,cols,"Miami","Utah"); pd.to_pickle(M,"M.pkl")
Rc,Pc=walk(G,T.F,chain=True); qc,_=query(G,Pc,T.F,"Miami","Utah"); R=R.merge(Rc[["game_id"]+[f+"_m" for f in T.F]].rename(columns={f+"_m":f+"_mc" for f in T.F}),on="game_id")
for f in T.F: q[f+"_mc"]=qc[f+"_m"]
Q=[0,.003,.01,.03,.08]; J=[(c,z) for c in ("pts","epa") for z in Q]
Z=Parallel(4)(delayed(lambda c,z:kal(G,c,P,z)[0])(c,z) for c,z in J)
best={}
for (c,z),o in zip(J,Z):
    k=f"k_{c}_{z}"; R[k]=[o[g][0] for g in R.game_id]; t=R[R.season.isin([2021,2022])]; b=np.polyfit(t[k],t.mar,1); e=(t.mar-np.polyval(b,t[k])).abs().mean(); print(c,z,"tune MAE 2021-22 %.3f"%e, "2023-26 raw corr %.3f"%R[R.season>=2023][[k,"mar"]].corr().iloc[0,1])
    if z>0 and e<best.get(c,(9e9,))[0]: best[c]=(e,z)
print("best moving q",best)
for c in ("pts","epa"):
    z=best[c][1]; R[f"kc_{c}"]=R[f"k_{c}_{z}"]; _,tr,f=kal(G,c,P,z,ret=("Miami","Utah")); x,y=f("Miami","Utah"); q[f"kc_{c}"]=x-y; print("Kalman",c,"Miami",round(x,3),"Utah",round(y,3))
    for t in ("Miami","Utah"): print(t,c,"[off,def] by wk:",[(int(w),round(d[t][0],2),round(d[t][1],2)) for w,d in tr if w in (3,6,9,12,14,16)],"sd",round(tr[-1][1][t][2],2))
R.to_pickle("R.pkl"); q.to_pickle("q.pkl"); R["m0"]=0.
A=hold(R,T.MX); At=hold(R,T.TX,"tot"); print("A margin %.3f total %.3f n %d"%((R.mar.loc[A.index]-A).abs().mean(),(R.tot.loc[A.index]-At).abs().mean(),len(A)))
def rep(n,X,y="mar",b=A):
    R[X]=R[X].fillna(R[X].mean()); h=hold(R,X,y); a=compare(R,b,h,y); f=T.stack(R[R.season<2026],X,y)(q)[0]
    print(f"{n:34s} {a[0]:.3f}->{a[1]:.3f} gain {a[2]:+.3f} 90%[{a[3][0]:+.3f},{a[3][1]:+.3f}]  Mia-Uta {f:+.1f}"); return h
rep("A",T.MX); C=[f+"_mc" for f in T.F]+["hf"]; rep("A chained prior",C)
rep("B alone (drive)",["ppd_m","hf"]); rep("A+B drive",T.MX+["ppd_m"]); rep("A+B td/fg",T.MX+["tdr_m","fgr_m"])
rep("C alone (kalman pts+epa)",["kc_pts","kc_epa","hf"]); rep("A+C",T.MX+["kc_pts","kc_epa"]); rep("A+C pts",T.MX+["kc_pts"])
rep("E alone (qb split)",["db_m","rb_m","qr_m","hf"]); rep("A+E",T.MX+["db_m","rb_m","qr_m"]); rep("A+QB-run only",T.MX+["qr_m"]); rep("A+stuff rate",T.MX+["stf_m"])
rep("chained+B+C",C+["ppd_m","kc_pts","kc_epa"])
H=lambda X:hold(R,X)
hc=H(C)
for n,X in (("B over chained",C+["ppd_m"]),("C over chained",C+["kc_pts","kc_epa"]),("C pts over chained",C+["kc_pts"]),("B+C over chained",C+["ppd_m","kc_pts","kc_epa"])): rep(n,X,b=hc)
# honest null for the weight rule: shuffled copies of a real challenger column within season
rg=np.random.default_rng(5); w=[]
for i in range(40):
    R["sh"]=R.groupby("season").kc_pts.transform(lambda v:rg.permutation(v.values)); q["sh"]=0.; w.append(compare(R,A,hold(R,T.MX+["sh"]),B=400))
print("shuffled column: mean gain %.3f max %.3f pass-rate %.2f"%(np.mean([x[2] for x in w]),max(x[2] for x in w),np.mean([x[3][0]>0 for x in w])))
print("chained gain by season",{s:round((R.mar[R.season==s]-A[R.season==s]).abs().mean()-(R.mar[R.season==s]-hc[R.season==s]).abs().mean(),3) for s in T.HOLD})
print("TOTALS"); rep("A",T.TX,"tot",At); rep("A+ppd,drv",T.TX+["ppd_t","drv_t"],"tot",At); htd=rep("A+drv",T.TX+["drv_t"],"tot",At); rep("A+E",T.TX+["db_t","rb_t","qr_t"],"tot",At)
# D: 100 nearest prior matchups
from sklearn.neighbors import NearestNeighbors
R["pA"]=A; R["g"]=0.; R["gt"]=0.
for s in T.YEARS:
    tr=R[R.season<s] if s>=2023 else R[R.season<2023]; R.loc[R.season==s,"g"]=T.stack(tr,T.MX,"mar")(R[R.season==s]); R.loc[R.season==s,"gt"]=T.stack(tr,T.TX,"tot")(R[R.season==s])
R["late"]=(R.wk>=13)*1.; mirror=R.copy(); mirror["g"]*=-1; mirror["mar"]*=-1; N=pd.concat([R,mirror]); V=["g","gt"]; sd=R[V].std()
def feat(d): return np.c_[d.g/sd.g,d["gt"]/sd["gt"],1.*d.neu,d.late*.7]
pr=[]
for s in T.HOLD:
    tr=N[N.season<s]; te=R[R.season==s]; nn=NearestNeighbors(n_neighbors=100).fit(feat(tr)); i=nn.kneighbors(feat(te))[1]; pr.append(pd.Series(tr.mar.values[i].mean(1),index=te.index))
D=pd.concat(pr); a=compare(R,A,D); print("D alone (100 similar)",np.round([a[0],a[1],a[2],*a[3]],3))
g0=T.stack(R[R.season<2026],T.MX,"mar")(q)[0]; t0=T.stack(R[R.season<2026],T.TX,"tot")(q)[0]; qq=pd.DataFrame([dict(g=g0,gt=t0,neu=True,late=1.)]); i=NearestNeighbors(n_neighbors=100).fit(feat(N)).kneighbors(feat(qq))[1][0]; K=N.iloc[i]
print("D for Miami-Utah: n",K.game_id.nunique(),"mean margin %.1f, win %.2f, median total %.0f mean total %.1f, neutral %d, within 3: %.2f, within 7: %.2f"%(K.mar.mean(),(K.mar>0).mean(),K.tot.median(),K.tot.mean(),K.neu.sum(),(K.mar.abs()<=3).mean(),(K.mar.abs()<=7).mean()), np.percentile(K.mar,[10,25,75,90]),np.percentile(K.tot,[10,90]))
print(q.T.round(3).to_string())

# elite-game total bias and postseason bias for both total models
import itertools
rk=[]
for s in T.HOLD:
    for w in sorted(R[(R.season==s)].wk.unique()):
        pass
hf2=R.loc[htd.index].copy(); hf2["e_drv"]=htd-hf2.tot; hf2["e_A"]=At-hf2.tot
S_={}
def top(s,w):
    if (s,w) not in S_:
        Sx=G[(G.season==s)&(G.wk<w)]; m=T.fit(Sx,"pts",P[s].get("pts")); fb=set(G[(G.season==s)&(G.hd=="fbs")].home); rr=sorted(fb,key=lambda t:-(m["o"].get(t,0)-m["d"].get(t,0))); S_[(s,w)]=set(rr[:25])
    return S_[(s,w)]
hf2["el"]=[a in top(s,w) and b in top(s,w) for a,b,s,w in zip(hf2.home,hf2.away,hf2.season,hf2.wk)]
for n,m in (("elite pairs",hf2.el),("neutral wk>=14",(hf2.wk>=14)&hf2.neu),("elite & wk>=14",hf2.el&(hf2.wk>=14)),("all",hf2.wk>0)):
    z=hf2[m]; print(n,len(z),"A over by %.1f (se %.1f)"%(z.e_A.mean(),z.e_A.std()/len(z)**.5),"A+drv over by %.1f"%z.e_drv.mean(),"MAE %.2f"%z.e_drv.abs().mean(),"by season",z.groupby("season").e_drv.mean().round(1).to_dict())
hf2.to_pickle("hf2.pkl"); pd.to_pickle(P,"P.pkl")
