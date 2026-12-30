#!/usr/bin/env python3
import csv, hashlib, json, re, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import xml.etree.ElementTree as ET
BASE=Path(__file__).resolve().parent.parent
DEC=Path.home()/"workspace/research_notes/code-fix-20261229/decoder"
rows=list(csv.DictReader(open(DEC/"data/language_registry/language_registry.csv",encoding="utf-8-sig")))
reg={}
for r in rows:
    if r['iso639_3'] and r['iso639_3'] not in reg: reg[r['iso639_3']]=r
existing={p.name for p in (DEC/"prepared/corpora").iterdir() if p.is_dir()}
sibs=json.load(open(BASE/"work/dcad-siblings.json"))
dcad={s.split('/')[0].split('_')[0] for s in sibs if '/' in s}
url="https://api.github.com/repos/unicode-org/udhr/git/trees/main?recursive=1"
req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0","Accept":"application/vnd.github+json"})
tree=json.load(urllib.request.urlopen(req,timeout=60))
paths=[x['path'] for x in tree['tree'] if x['path'].startswith('data/udhr/udhr_') and x['path'].endswith('.xml')]
print('udhr files',len(paths))
def one(path):
    raw_url=f"https://raw.githubusercontent.com/unicode-org/udhr/main/{path}"
    try:
        raw=urllib.request.urlopen(urllib.request.Request(raw_url,headers={"User-Agent":"Mozilla/5.0"}),timeout=60).read()
        root=ET.fromstring(raw)
        iso=root.get('iso639-3') or ''
        texts=[t.strip() for t in root.itertext() if t and t.strip()]
        txt="\n".join(texts).strip()
        return dict(path=path,url=raw_url,iso=iso,name_attr=root.get('n') or '',script=root.get('iso15924') or '',txt=txt)
    except Exception as e:
        return dict(path=path,url=raw_url,iso='',error=f'{type(e).__name__}: {e}',txt='')
allr=[]
with ThreadPoolExecutor(max_workers=16) as ex:
    for f in as_completed([ex.submit(one,p) for p in paths]): allr.append(f.result())
print('parsed',sum(bool(r['iso']) for r in allr),'errors',sum(bool(r.get('error')) for r in allr))
# best (longest) per iso, only iso in registry, not existing, not DCAD-covered
best={}
for r in allr:
    if r['iso'] in reg and r['iso'] not in existing and r['iso'] not in dcad and len(r['txt'])>200:
        if r['iso'] not in best or len(r['txt'])>len(best[r['iso']]['txt']): best[r['iso']]=r
out=[]
for iso,r in sorted(best.items()):
    dest=BASE/"udhr"/iso/f"{iso}.txt"; dest.parent.mkdir(parents=True,exist_ok=True)
    data=(r['txt']+"\n").encode('utf-8'); dest.write_bytes(data)
    out.append(dict(iso=iso,name=reg[iso]['name'],type=reg[iso]['iso639_language_type'],script=r['script'],path=r['path'],url=r['url'],status='ok',bytes=len(data),words=len(r['txt'].split()),chars=len(r['txt']),sha256=hashlib.sha256(data).hexdigest()))
with open(BASE/"work/udhr-manifest.csv",'w',newline='',encoding='utf-8') as fh:
    w=csv.DictWriter(fh,fieldnames=['iso','name','type','script','path','url','status','bytes','words','chars','sha256'],extrasaction='ignore'); w.writeheader(); w.writerows(out)
# also record all UDHR isos for coverage accounting
json.dump(sorted({r['iso'] for r in allr if r['iso']}),open(BASE/"work/udhr-isos.json",'w'))
print('new from UDHR',len(out),[x['iso'] for x in out])
