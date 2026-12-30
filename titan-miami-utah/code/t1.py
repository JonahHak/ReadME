# QB-run interaction & recent-leak test; boom/bust variance test
from lab import *
R=pd.read_pickle("R.pkl"); G=allg().dropna(subset=["wk"]); L=[]
for a,b in (("h","a"),("a","h")):
    H={"h":"home","a":"away"}; L.append(pd.DataFrame(dict(game_id=G.game_id,season=G.season,date=G.date,wk=G.wk,off=G[H[a]],de=G[H[b]],qr=G["qr_"+a],qbs=G["qbs_"+a])))
L=pd.concat(L).sort_values("date"); L["qr"]=L.qr.fillna(0); L["qbs"]=L.qbs.fillna(0)
g=L.groupby(["season","de"]); L["rec2"]=g.qr.transform(lambda v:v.shift().rolling(2).mean()); L["sea"]=g.qr.transform(lambda v:v.shift().expanding().mean()); L["leak"]=(L.rec2-L.sea).fillna(0); L["seaD"]=L.sea.fillna(0)
o=L.groupby(["season","off"]); L["vol"]=o.qbs.transform(lambda v:v.shift().expanding().mean()).fillna(0); L["oq"]=o.qr.transform(lambda v:v.shift().expanding().mean()).fillna(0)
D=L.set_index(["game_id","off"])
def col(v): 
    x=D[v]; x=x[~x.index.duplicated()]; return x
L2={}
for n,f in (("int_season",lambda d:d.oq*d.seaD*100),("int_leak",lambda d:d.vol*d.leak*100),("leak",lambda d:d.leak)):
    v=f(D); v=v[~v.index.duplicated()]; R[n]=v.reindex(pd.MultiIndex.from_arrays([R.game_id,R.home])).fillna(0).values-v.reindex(pd.MultiIndex.from_arrays([R.game_id,R.away])).fillna(0).values
C=[f+"_mc" for f in T.F]+["hf"]; b=hold(R,C); rg=np.random.default_rng(1)
for n in ("leak","int_leak","int_season"):
    a=compare(R,b,hold(R,C+[n])); sh=[]
    for i in range(20): R["sh"]=R.groupby("season")[n].transform(lambda v:rg.permutation(v.values)); sh.append(compare(R,b,hold(R,C+["sh"]),B=50)[2])
    print(n,"gain %+.3f 90%%[%+.3f,%+.3f]"%(a[2],*a[3]),"shuffled mean %+.3f best %+.3f"%(np.mean(sh),max(sh)))
e=(R.mar.loc[b.index]-b).abs(); X=R.loc[b.index]; s1=(X.stf_t.fillna(X.stf_t.mean())); x1=X.ex_t; print("corr |err| with stuffed total %.3f, explosive total %.3f, QB run share total %.3f (se .02)"%(e.corr(s1),e.corr(x1),e.corr(X.qbs_t.fillna(0))))
er=X.mar-b; close=b.abs()<=4; print("within +-4 forecast: SD %.1f n %d; fav wins %.3f; 50%% abs %.1f 80%% abs %.1f"%(er[close].std(),close.sum(),((b*X.mar)>0)[close&(b.abs()>=1.5)].mean(),*np.percentile(er[close].abs(),[50,80])))
z=close&(b.abs().between(1.5,3)); print("fav by 1.5-3 win rate %.3f n %d"%(((b*X.mar)>0)[z].mean(),z.sum()))
np.save("em.npy",er.values); tot=pd.read_pickle("hf2.pkl"); np.save("et.npy",(-tot.e_drv).values)
