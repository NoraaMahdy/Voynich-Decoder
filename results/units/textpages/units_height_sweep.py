import sys, json
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
HERE = str(Path(__file__).resolve().parent)
sys.path.insert(0, HERE)
import units_lexicon_v3 as V, units_descriptors as D
ROOT=V.ROOT; OUT=ROOT/"results"/"units"/"textpages"
def d1(X,v): return 0.5*np.abs(X-v).sum(axis=1)
def run(lo,hi):
    V.HLO,V.HHI=lo,hi
    per={}; glyphs=[]; comps_by={}
    for page, fullw, sec, fn in V.PAGES:
        a, comps, lines = V.page_components(page, str(ROOT/"data"/"full"/fn), fullw/2000.0)
        comps_by[page]=comps
        per[page]=sum(1 for c in comps if c["accepted"])
        for c in comps:
            if not c["accepted"]: continue
            crop=a[int(c["y0"]):int(c["y1"]), int(c["x0"]):int(c["x1"])]
            if crop.size==0: continue
            glyphs.append({"page":page,"section":sec,"crop":crop.astype(np.uint8),"x0":c["x0"],"line":c["line"],"gi":len(glyphs)})
    X=np.array([D.orient(g) for g in glyphs],np.float32)
    leaders,label=[],np.zeros(len(X),int)
    for i in range(len(X)):
        if leaders:
            d=d1(X[leaders],X[i]); j=int(np.argmin(d))
            if d[j]<=0.15: label[i]=j; continue
        leaders.append(i); label[i]=len(leaders)-1
    sizes=Counter(label.tolist())
    gids={}
    for g in glyphs: gids.setdefault(g["page"],{})[(round(g["x0"]),round(g["line"]))]=g["gi"]
    seqs=[]
    for page, fullw, sec, fn in V.PAGES:
        sc=fullw/2000.0; acc=defaultdict(list); rej=defaultdict(list)
        for c in comps_by[page]:
            if c["line"] is None: continue
            (acc if c["accepted"] else rej)[c["line"]].append(c)
        gid=gids[page]; thr=20.0*sc
        for li,cs in acc.items():
            cs.sort(key=lambda c:c["x0"]); rr=rej.get(li,[]); cur=[cs[0]]
            for c in cs[1:]:
                gap=c["x0"]-cur[-1]["x1"]
                bridged=any(r["x1"]>cur[-1]["x1"]-5 and r["x0"]<c["x0"]+5 for r in rr)
                if gap>thr and not (bridged and gap<=3*thr):
                    s=[int(label[gid[(round(q["x0"]),round(q["line"]))]]) for q in cur if (round(q["x0"]),round(q["line"])) in gid]
                    if s: seqs.append((tuple(s),sec))
                    cur=[c]
                else: cur.append(c)
            s=[int(label[gid[(round(q["x0"]),round(q["line"]))]]) for q in cur if (round(q["x0"]),round(q["line"])) in gid]
            if s: seqs.append((tuple(s),sec))
    types=Counter(w for w,_ in seqs)
    single=sum(1 for w,_ in seqs if len(set(w))==1)
    return {"range":[lo,hi],"glyphs":len(glyphs),"per_page":per,"shapes":len(leaders),
            "max_share":round(max(sizes.values())/len(X),3),"words":len(seqs),"types":len(types),
            "single_share":round(single/max(1,len(seqs)),3),
            "mean_len":round(sum(len(w) for w,_ in seqs)/max(1,len(seqs)),2),
            "cross":sum(1 for w in types if len({s for w2,s in seqs if w2==w})>1)}, (glyphs,label,leaders,sizes)
rows=[]
best=None
for lo,hi in ((0.5,1.5),(0.4,1.8),(0.3,2.0),(0.25,2.5)):
    r,extra=run(lo,hi); rows.append(r); print(json.dumps(r,ensure_ascii=False),flush=True)
    if 1200<=min(r["per_page"].values()) and r["single_share"]<0.2: best=(r,extra)
if best is None:
    cands=[x for x in rows if x["single_share"]<0.2]
    if cands: best=(max(cands,key=lambda r:min(r["per_page"].values())), None)
json.dump(rows,open(OUT/"height_range_sweep.json","w"),ensure_ascii=False,indent=1)
print("BEST",best[0]["range"] if best else None,flush=True)
if best:
    lo,hi=best[0]["range"]
    r,extra=run(lo,hi)
    glyphs,label,leaders,sizes=extra
    json.dump({"range":[lo,hi],"rows":best[0]},open(OUT/"height_range_chosen.json","w"),ensure_ascii=False,indent=1)
