from lab import *; import sys
G=allg(); C=T.F
def one(name,carry,lam,ch,drop=None,filt=None):
    g=G if filt is None else G[filt(G)]
    R,P=walk(g,C,carry,lam,n=1,chain=ch); q,_=query(g,P,C,"Miami","Utah",lam); X=[x for x in T.MX if x!=drop]
    h=hold(R,X); return name,round((R.mar.loc[h.index]-h).abs().mean(),3),round(T.stack(R[R.season<2026],X,"mar")(q)[0],2),round(T.stack(R[R.season<2026],T.TX,"tot")(q)[0],1)
J=[("base",.5,3,False),("chained",.5,3,True)]+[(f"carry{c} lam{l}",c,l,ch) for c in (.3,.5,.7) for l in (1.5,3,6) for ch in (False,True) if not(c==.5 and l==3)]
J+=[("drop "+d,.5,3,True,d) for d in ("pts_m","epa_m","sr_m","ex_m")]
def lo(t,o): return lambda g: ~((g.season==2026)&(((g.home==t)&(g.away==o))|((g.away==t)&(g.home==o))))
for t,o in [("Miami",x) for x in ("Florida A&M","Stanford","Notre Dame","Wake Forest","Texas Tech","Pittsburgh")]+[("Utah",x) for x in ("Idaho","Arkansas","Cincinnati","Arizona","Colorado","West Virginia")]: J.append((f"w/o {t}-{o}",.5,3,True,None,lo(t,o)))
J.append(("2026 FBS opponents only",.5,3,True,None,lambda g:~((g.season==2026)&((g.hd!="fbs")|(g.ad!="fbs")))))
for r in Parallel(3)(delayed(one)(*j) for j in J): print(*r)
