#!/usr/bin/env python3
import csv, hashlib, json, re, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent
DEC=Path.home()/"workspace/research_notes/code-fix-20261229/decoder"
rows=list(csv.DictReader(open(DEC/"data/language_registry/language_registry.csv",encoding="utf-8-sig")))
reg={}
for r in rows:
    if r['iso639_3'] and r['iso639_3'] not in reg: reg[r['iso639_3']]=r
existing={p.name for p in (DEC/"prepared/corpora").iterdir() if p.is_dir()}
sibs=json.load(open(BASE/"work/dcad-siblings.json"))
by={}
for s in sibs:
    if '/' in s and s.endswith('_keep.jsonl'):
        d=s.split('/')[0]; iso,script=d.split('_',1)
        by.setdefault(iso,[]).append((script,s))
# choose: prefer non-Latn script (native-script coverage), then shortest path
targets=[]
for iso,opts in sorted(by.items()):
    if iso not in reg or iso in existing: continue
    opts=sorted(opts,key=lambda x:(x[0]=='Latn',x[1]))
    targets.append((iso,opts[0][0],opts[0][1],[o[1] for o in opts]))
print('targets',len(targets),'existing',len(existing),flush=True)
outdir=BASE/"dcad"; outdir.mkdir(exist_ok=True)
def fetch_range(path,nbytes):
    url=f"https://huggingface.co/datasets/openbmb/DCAD-2000/resolve/main/{path}"
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (research corpus preparation)","Range":f"bytes=0-{nbytes-1}"})
    with urllib.request.urlopen(req,timeout=60) as r: return r.read(),url
def parse(raw):
    texts=[]
    for line in raw.decode('utf-8','ignore').splitlines():
        line=line.strip()
        if not line.startswith('{'): continue
        try: obj=json.loads(line)
        except Exception: continue
        t=(obj.get('text') or '').strip()
        if t: texts.append(t)
        joined="\n\n".join(texts)
        if len(joined.split())>=1200 or len(joined)>=9000: break
    return "\n\n".join(texts).strip()
def one(t):
    iso,script,path,alts=t
    dest=outdir/iso/f"{iso}.txt"
    if dest.exists() and dest.stat().st_size>500:
        txt=dest.read_text(encoding='utf-8',errors='replace')
        return dict(iso=iso,script=script,path=path,status='cached',bytes=dest.stat().st_size,words=len(txt.split()),chars=len(txt),sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
    last=''
    for attempt,path_try in enumerate([path]+[a for a in alts if a!=path][:2]):
        for nbytes in (262144,1048576):
            try:
                raw,url=fetch_range(path_try,nbytes); txt=parse(raw)
                if len(txt.split())>=200 or len(txt)>=1500:
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    data=(txt+"\n").encode('utf-8'); dest.write_bytes(data)
                    return dict(iso=iso,script=path_try.split('/')[0].split('_',1)[1],path=path_try,url=url,status='ok',bytes=len(data),words=len(txt.split()),chars=len(txt),sha256=hashlib.sha256(data).hexdigest())
                last=f'too_short words={len(txt.split())} chars={len(txt)}'
            except Exception as e:
                last=f'{type(e).__name__}: {e}'; time.sleep(2*(attempt+1))
    return dict(iso=iso,script=script,path=path,status='failed',error=last)
results=[]
with ThreadPoolExecutor(max_workers=12) as ex:
    futs={ex.submit(one,t):t for t in targets}
    for i,f in enumerate(as_completed(futs),1):
        r=f.result(); r['name']=reg[r['iso']]['name']; r['type']=reg[r['iso']]['iso639_language_type']
        results.append(r)
        if i%100==0: print(i,'ok',sum(x['status'] in ('ok','cached') for x in results),'fail',sum(x['status']=='failed' for x in results),flush=True)
results.sort(key=lambda x:x['iso'])
with open(BASE/"work/dcad-manifest.csv",'w',newline='',encoding='utf-8') as fh:
    w=csv.DictWriter(fh,fieldnames=['iso','name','type','script','path','url','status','bytes','words','chars','sha256','error'],extrasaction='ignore'); w.writeheader(); w.writerows(results)
print('DONE ok',sum(x['status'] in ('ok','cached') for x in results),'fail',sum(x['status']=='failed' for x in results))
print('failed sample',[x for x in results if x['status']=='failed'][:10])
