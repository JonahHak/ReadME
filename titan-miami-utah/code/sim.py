import numpy as np, pandas as pd
q=pd.read_pickle("q.pkl").iloc[0]; rng=np.random.default_rng(7); N=100000
M=2.25; T_=62.9-2.0; em=np.load("em.npy"); et=np.load("et.npy")
w,l=(T_+M)/2,(T_-M)/2; print("Forecast Miami %.1f Utah %.1f total %.1f margin %+.2f"%(w,l,T_,M))
s=M+rng.choice([-1,1],N)*em[rng.integers(len(em),size=N)]; print("empirical: P(Miami) %.3f"%(s>0).mean(),"margin 50",np.percentile(s,[25,75]).round(1),"80",np.percentile(s,[10,90]).round(1))
c=T_+et[rng.integers(len(et),size=N)]-et.mean(); print("total 50",np.percentile(c,[25,75]).round(1),"80",np.percentile(c,[10,90]).round(1))
# Model B drive sim: fitted TD/FG rates, TDs rescaled so mean = forecast; possessions tied between teams
print("raw model B rates TD Mia %.3f Uta %.3f FG %.3f %.3f ppd %.2f %.2f"%(q.tdr_x,q.tdr_y,q.fgr_x,q.fgr_y,q.ppd_x,q.ppd_y))
nd=np.clip(np.round(rng.normal(q.drv_t/2,1.3,N)),8,16).astype(int); fg=np.array([max(.09,q.fgr_x),max(.09,q.fgr_y)]); mu=q.drv_t/2
td=[(p/mu-3*f)/6.95 for p,f in zip((w,l),fg)]; sc=[]
for i in (0,1):
    k=nd+rng.choice([-1,0,0,0,1],N); t=rng.binomial(k,td[i]); f=rng.binomial(k-t,fg[i]/(1-td[i])); xp=rng.binomial(t,.955); sc.append(6*t+xp+3*f)
a,b=sc; reg=a==b; A,B=a.copy(),b.copy(); live=np.where(reg)[0]; r=1
while len(live):
    if r<=2:
        def poss(p): u=rng.random(len(live)); t=u<p; pt=np.where(t,np.where(r==1,7,6+2*(rng.random(len(live))<.45)),np.where(u<p+.27,3,0)); return pt
        x,y=poss(.52),poss(.51)
    else: x,y=2*(rng.random(len(live))<.45),2*(rng.random(len(live))<.45)
    A[live]+=x; B[live]+=y; live=live[x==y]; r+=1
print("drive sim: P(Miami) %.3f OT %.3f SD margin %.1f"%((A>B).mean(),reg.mean(),(A-B).std()),"within 3 %.2f within 7 %.2f"%((abs(A-B)<=3).mean(),(abs(A-B)<=7).mean())); v=pd.Series(list(zip(A,B))).value_counts(normalize=True).head(5); print(v.round(4).to_dict()); print("both 20+ %.2f, either 40+ %.2f"%(((A>=20)&(B>=20)).mean(),((A>=40)|(B>=40)).mean()))
d=pd.read_pickle("d26.pkl")
for t in ("Miami","Utah"):
    x=d[(d.offense_play==t)&(d.down==4)&(d.distance<=2)&d.yards_to_goal.between(1,60)&(d.play_type!="Penalty")&(d.play_type!="Timeout")]; go=(x.rush==1)|(x["pass"]==1); print(t,"4th&<=2 chances",len(x),"went",go.sum(),"converted",(x[go].yards_gained>=x[go].distance).sum())
# one-score records
s=pd.read_pickle("g2_2026.pkl")
for t in ("Miami","Utah"):
    k=s[(s.home==t)|(s.away==t)]; m=np.where(k.home==t,k.hs-k.vs,k.vs-k.hs); print(t,"one-score W-L",((m>0)&(m<=8)).sum(),((m<0)&(m>=-8)).sum())
