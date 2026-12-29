from pathlib import Path
import sys, json, pickle
import numpy as np
HERE = str(Path(__file__).resolve().parent)
sys.path.insert(0, HERE)
import units_descriptors as D
glyphs=D.build()
pages=np.array([g["page"] for g in glyphs])
X=np.array([D.orient(g) for g in glyphs],np.float32)
out=[]
for thr in (0.12,0.15,0.18):
    res={}
    for held in sorted(set(pages)):
        te=np.where(pages==held)[0]; tr=np.where(pages!=held)[0]
        Xtr=X[tr]; leaders=[]
        for i in range(len(Xtr)):
            if leaders:
                L=Xtr[leaders]; d=0.5*np.abs(L-Xtr[i]).sum(axis=1)
                j=int(np.argmin(d))
                if d[j]<=thr: continue
            leaders.append(i)
        L=Xtr[leaders]
        dmin=(0.5*np.abs(L[None,:,:]-X[te][:,None,:]).sum(axis=2)).min(axis=1)
        res[held]=round(float((dmin>thr).mean())*100,1)
    out.append({"thr":thr,"novel_by_page":res,"max":max(res.values())})
    print(json.dumps(out[-1],ensure_ascii=False),flush=True)
json.dump(out, open(Path(HERE)/"descriptor_novelty.json","w"), ensure_ascii=False, indent=1)
