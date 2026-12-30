#!/usr/bin/env python3
import csv, hashlib, json, shutil
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent
DEC=Path.home()/"workspace/research_notes/code-fix-20261229/decoder"
UP=BASE/"upload"; 
if UP.exists(): shutil.rmtree(UP)
(UP/"prepared/corpora").mkdir(parents=True)
(UP/"prepared/data").mkdir(parents=True)
(UP/"data/language_registry").mkdir(parents=True)
rows=list(csv.DictReader(open(DEC/"data/language_registry/language_registry.csv",encoding="utf-8-sig")))
reg={}
for r in rows:
    if r['iso639_3'] and r['iso639_3'] not in reg: reg[r['iso639_3']]=r
existing={p.name for p in (DEC/"prepared/corpora").iterdir() if p.is_dir()}
manifest=[]; covered=set(existing)
def add(iso,src_file,source,url,license_,period,script,status='ok'):
    data=Path(src_file).read_bytes(); txt=data.decode('utf-8','replace')
    # ancient second file for already-covered iso
    if iso in covered and (period.startswith('ancient') or 'BCE' in period or 'century' in period or 'CE' in period):
        dest=UP/"prepared/corpora"/iso/f"{iso}-ancient.txt"
    elif iso in covered:
        return False
    else:
        dest=UP/"prepared/corpora"/iso/f"{iso}.txt"; covered.add(iso)
    dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(data)
    manifest.append(dict(iso639_3=iso,language=reg.get(iso,{}).get('name',''),iso_type=reg.get(iso,{}).get('iso639_language_type',''),
        script=script,period=period,source=source,url=url,license=license_,file=str(dest.relative_to(UP)),
        bytes=len(data),words=len(txt.split()),characters=len(txt),sha256=hashlib.sha256(data).hexdigest(),status=status))
    return True
# DCAD
for r in csv.DictReader(open(BASE/"work/dcad-manifest.csv")):
    if r['status'].startswith('ok') or r['status']=='cached':
        period='ancient/historical (ISO type H)' if r['type']=='H' else 'modern (web corpus)'
        add(r['iso'],BASE/"dcad"/r['iso']/f"{r['iso']}.txt",'DCAD-2000 (Hugging Face openbmb/DCAD-2000)',r.get('url') or f"https://huggingface.co/datasets/openbmb/DCAD-2000/resolve/main/{r['path']}",'see source dataset',period,r['script'],r['status'])
# UDHR (only new iso)
for r in csv.DictReader(open(BASE/"work/udhr-manifest.csv")):
    add(r['iso'],BASE/"udhr"/r['iso']/f"{r['iso']}.txt",'UDHR translations (unicode-org/udhr)',r['url'],'see source repository','modern (UDHR translation)',r['script'])
# Wikipedia (only new iso; overlaps UDHR skipped)
wman=BASE/"wiki/manifest.csv"
if wman.exists():
    for r in csv.DictReader(open(wman)):
        add(r['iso'],BASE/"wiki"/r['iso']/f"{r['iso']}.txt",f"Wikipedia ({r['wiki_code']}.wikipedia.org) random article extracts via MediaWiki API",r['url'],r.get('license','CC BY-SA'),r.get('period','modern'),r.get('script',''))
# Ancient (may add second file)
aman=BASE/"ancient/manifest.csv"
if aman.exists():
    for r in csv.DictReader(open(aman)):
        iso=r.get('iso') or r.get('iso639_3')
        f=BASE/"ancient"/iso/f"{iso}.txt"
        if iso and f.exists():
            add(iso,f,r.get('source') or r.get('title','ancient text'),r.get('url') or r.get('source_url',''),r.get('license','see source'),'ancient: '+(r.get('period') or 'ancient'),r.get('script',''))
manifest.sort(key=lambda x:(x['iso639_3'],x['file']))
with open(UP/"prepared/data/corpus_manifest.csv",'w',newline='',encoding='utf-8') as fh:
    w=csv.DictWriter(fh,fieldnames=list(manifest[0].keys())); w.writeheader(); w.writerows(manifest)
# corpus_sources.csv = existing 29 + new
old=list(csv.DictReader(open(DEC/"prepared/data/corpus_sources.csv",encoding="utf-8-sig")))
with open(UP/"prepared/data/corpus_sources.csv",'w',newline='',encoding='utf-8') as fh:
    w=csv.DictWriter(fh,fieldnames=list(old[0].keys())); w.writeheader(); w.writerows(old)
    for m in manifest:
        w.writerow(dict(language_id=m['iso639_3'],corpus_name=Path(m['file']).stem,url=m['url'],license=m['license'],
            source_name=m['source'],bytes=m['bytes'],words=m['words'],sha256=m['sha256'],status=m['status']))
# coverage accounting: every registry iso not covered, with reason category
dcad_isos={s.split('/')[0].split('_')[0] for s in json.load(open(BASE/"work/dcad-siblings.json")) if '/' in s}
udhr_isos=set(json.load(open(BASE/"work/udhr-isos.json")))
uncovered=[]
seen=set()
for r in rows:
    iso=r['iso639_3']
    if not iso or iso in seen: continue
    seen.add(iso)
    if iso in covered: continue
    if iso in dcad_isos: reason='in DCAD-2000 catalogue but fetched text under 100 chars (aaa/tdb-type) or fetch failed; see dcad-manifest'
    elif iso in udhr_isos: reason='in UDHR catalogue but duplicate/short variant not selected'
    else: reason='not in DCAD-2000 catalogue (2001 iso), not in UDHR translations (533 files), no open Wikipedia edition in sitematrix (348 open); no legally available bulk corpus found in searched catalogues'
    uncovered.append(dict(iso639_3=iso,language=r['name'],iso_type=r['iso639_language_type'],glottolog_level=r['glottolog_level'],reason=reason))
with open(UP/"prepared/data/corpus_uncovered.csv",'w',newline='',encoding='utf-8') as fh:
    w=csv.DictWriter(fh,fieldnames=list(uncovered[0].keys())); w.writeheader(); w.writerows(uncovered)
summary=dict(existing=len(existing),new_files=len(manifest),new_languages=len({m['iso639_3'] for m in manifest}-existing),
    total_covered_iso=len(covered),registry_records=len(rows),registry_iso_unique=len(seen),uncovered_iso=len(uncovered),
    total_new_bytes=sum(m['bytes'] for m in manifest),total_new_words=sum(m['words'] for m in manifest),
    by_source={s:sum(1 for m in manifest if m['source'].startswith(s)) for s in ['DCAD','UDHR','Wikipedia']},
    ancient_files=sum(1 for m in manifest if 'ancient' in m['period'] or 'historical' in m['period']))
json.dump(summary,open(BASE/"work/summary.json",'w'),indent=2)
print(json.dumps(summary,indent=2))
