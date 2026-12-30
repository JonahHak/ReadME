# Model C: joint Kalman filter, state = offense & defense of every team, weekly random walk; q tuned on 2021-22 only
from lab import *
def kal(G,c,P,q,lam=3.0,ret=None):
    out={}
    for s in T.YEARS:
        S=G[G.season==s]; h=S.home.where(S.hd=="fbs","FCS"); a=S.away.where(S.ad=="fbs","FCS"); pr=P[s].get(c,{})
        TT=sorted(set(h)|set(a)|{k[1] for k in pr}); ix={t:i for i,t in enumerate(TT)}; n=len(TT); y=np.r_[S[c+"_h"],S[c+"_a"]].astype(float); mu0=np.nanmean(y) if s==2019 else mu_prev
        r=np.nanvar(y)*.75; x=np.zeros(2*n+2); x[2*n]=mu0
        for (k,t),v in pr.items(): x[ix[t]+(0 if k=="o" else n)]=v
        V=np.diag(np.r_[np.full(2*n,r/lam),r/10,r/20]); lw=None; traj=[]
        for w in sorted(S.wk.dropna().unique()):
            if lw is not None: V[np.arange(2*n),np.arange(2*n)]+=q*r*(w-lw)
            lw=w; W=S[S.wk==w]
            H=h[W.index].map(ix).values; A=a[W.index].map(ix).values; m=len(W); z=np.where(W.neu,0,.5)
            X=np.zeros((2*m,2*n+2)); i=np.arange(m); X[i,H]=1; X[i,n+A]=1; X[m+i,A]=1; X[m+i,n+H]=1; X[:,2*n]=1; X[i,-1]=z; X[m+i,-1]=-z
            p=X@x; out.update({g:(p[j]-p[m+j],p[j]+p[m+j]) for j,g in enumerate(W.game_id)})
            yy=np.r_[W[c+"_h"],W[c+"_a"]].astype(float); k=~np.isnan(yy); X=X[k]; VX=V@X.T
            K=np.linalg.solve(X@VX+r*np.eye(k.sum()),VX.T).T; x=x+K@(yy[k]-X@x); V=V-K@VX.T; V=(V+V.T)/2
            if ret and s==2026: traj.append((w,{t:(x[ix[t]],x[n+ix[t]],V[ix[t],ix[t]]**.5) for t in ret}))
        mu_prev=np.nanmean(y)
    f=lambda A,B:(x[2*n]+x[ix[A]]+x[n+ix[B]],x[2*n]+x[ix[B]]+x[n+ix[A]])
    return out,traj,f
