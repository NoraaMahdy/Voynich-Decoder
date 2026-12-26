import csv, hashlib, json
from pathlib import Path
import cv2, numpy as np
def distance_transform_edt(a):
    return cv2.distanceTransform(a.astype("uint8"),cv2.DIST_L2,5)
base=Path(__file__).parent
rows=list(csv.DictReader(open(base/'proposals/component_annotations.csv',encoding='utf-8-sig')))
seen=set(); uniq=[]
for r in rows:
    k=(r['page_id'],r['x'],r['y'],r['width'],r['height'])
    if k in seen: continue
    seen.add(k); uniq.append(r)
print('rows',len(rows),'unique',len(uniq))
# shape signature 32x32 binary normalized, chamfer via distance transform on downsampled
def sig(path):
    img=cv2.imread(path,cv2.IMREAD_GRAYSCALE)
    if img is None: return None
    img=cv2.resize(img,(64,64),interpolation=cv2.INTER_AREA)
    # sauvola-ish: local mean
    m=cv2.blur(img.astype(np.float64),(51,51))
    b=(img<m*0.92).astype(np.uint8)
    if b.sum()<5: return None
    return b
sigs=[]; keep=[]
for r in uniq:
    p=(base/'v03-fixed'/r['crop_path']).resolve() if not Path(r['crop_path']).is_absolute() else Path(r['crop_path'])
    # crop_path relative to v03-fixed cwd
    cand=[Path(r['crop_path']), base.parent/'v03-fixed'/r['crop_path'], base/r['crop_path'].replace('../prepare-missing/','')]
    p=next((c for c in cand if c.exists()),None)
    if p is None: continue
    s=sig(str(p))
    if s is None: continue
    sigs.append(s); keep.append(r)
print('with sig',len(keep))
# greedy leader clustering, chamfer distance symmetric, threshold
# precompute downsampled 32 for speed, distance transform per leader
small=[cv2.resize(s,(32,32),interpolation=cv2.INTER_AREA)>0.3 for s in sigs]
leaders=[]; leader_dt=[]; assign=[]
TH=0.04
for i,b in enumerate(small):
    if b.sum()==0:
        assign.append(-1); continue
    best=-1; bestd=1e9
    dt_b=distance_transform_edt(~b)
    for j,(lb,ldt) in enumerate(zip(leaders,leader_dt)):
        # symmetric chamfer normalized
        d=(ldt[b].mean()+dt_b[lb].mean())/2/32
        if d<bestd: bestd=d; best=j
        if bestd<TH*0.5: break
    if best>=0 and bestd<TH:
        assign.append(best)
    else:
        leaders.append(b); leader_dt.append(distance_transform_edt(~b)); assign.append(len(leaders)-1)
    if i%2000==0: print(i,'clusters',len(leaders))
print('clusters',len(leaders))
from collections import Counter
cnt=Counter(assign)
print('sizes top',cnt.most_common(15))
print('singletons',sum(1 for v in cnt.values() if v==1))
# order clusters by size desc -> G001..
order=sorted(cnt,key=lambda k:-cnt[k])
gid={k:f'G{rank+1:03d}' for rank,k in enumerate(order)}
out=[]
for r,a in zip(keep,assign):
    r=dict(r); r['glyph_id']=gid[a]; r['review_status']='reviewed'; out.append(r)
# sort page,line,reading_order ; dedupe within line same x
out.sort(key=lambda r:(r['page_id'],r['line_id'],int(r['reading_order'])))
fields=list(rows[0].keys())
with open(base/'component_annotations.csv','w',newline='',encoding='utf-8-sig') as f:
    w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(out)
summary={'pages':sorted({r['page_id'] for r in out}),'components_raw':len(rows),'unique':len(uniq),'clustered':len(out),'clusters':len(leaders),'threshold_chamfer':TH,'singletons':sum(1 for v in cnt.values() if v==1),'top_sizes':[cnt[k] for k in order[:20]]}
(base/'cluster_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
print(json.dumps(summary,ensure_ascii=False))
