from pathlib import Path
import sys, json
from collections import Counter, defaultdict
import numpy as np
from PIL import Image, ImageDraw
HERE = str(Path(__file__).resolve().parent)
sys.path.insert(0, HERE)
import units_lexicon_v3 as V, units_descriptors as D
ROOT=V.ROOT; OUT=ROOT/"results"/"units"/"textpages"
V.HLO,V.HHI=0.25,2.5
def d1(X,v): return 0.5*np.abs(X-v).sum(axis=1)
glyphs=[]
for page, fullw, sec, fn in V.PAGES:
    a, comps, lines = V.page_components(page, str(ROOT/"data"/"full"/fn), fullw/2000.0)
    for c in comps:
        if not c["accepted"]: continue
        crop=a[int(c["y0"]):int(c["y1"]), int(c["x0"]):int(c["x1"])]
        if crop.size==0: continue
        glyphs.append({"crop":crop.astype(np.uint8),"page":page})
X=np.array([D.orient(g) for g in glyphs],np.float32)
leaders,label=[],np.zeros(len(X),int)
for i in range(len(X)):
    if leaders:
        d=d1(X[leaders],X[i]); j=int(np.argmin(d))
        if d[j]<=0.15: label[i]=j; continue
    leaders.append(i); label[i]=len(leaders)-1
sizes=Counter(label.tolist())
top=[c for c,_ in sizes.most_common(10)]
rng=np.random.default_rng(7)
CELL=64; COLS=10
sheet=Image.new("RGB",(CELL*COLS, CELL*len(top)+20*len(top)),"white")
d=ImageDraw.Draw(sheet)
info=[]
for r,cid in enumerate(top):
    idx=np.where(label==cid)[0]
    pick=rng.choice(idx,size=min(10,len(idx)),replace=False)
    info.append({"shape":f"S{cid+1:03d}","count":int(len(idx)),"share":round(len(idx)/len(X),3)})
    for c,i in enumerate(pick):
        im=Image.fromarray(glyphs[i]["crop"]).resize((CELL-8,CELL-8),Image.NEAREST)
        sheet.paste(im.convert("RGB"),(c*CELL+4, r*(CELL+20)+16))
    d.text((4,r*(CELL+20)+2), f"S{cid+1:03d} n={len(idx)}", fill="black")
sheet.save(OUT/"sheet_top10_shapes.png")
json.dump({"range":[0.25,2.5],"glyphs":len(X),"shapes":len(leaders),
           "max_share":round(max(sizes.values())/len(X),3),"top10":info},
          open(OUT/"top10_shapes.json","w"),ensure_ascii=False,indent=1)
print(json.dumps(info,ensure_ascii=False),flush=True)
