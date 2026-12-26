#!/usr/bin/env python3
"""Fetch real corpora for grade-A languages from VERIFY records. No invented text."""
import csv, glob, hashlib, html, json, os, re, time, unicodedata, urllib.request, urllib.parse
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent
VERIFY_GLOB = "/home/hatch/workspace/goals/noraa-mahdy-s-agents/hidden_files/language-inventory-20261226/verify-script/VERIFY-V*-result.csv"
UA = {"User-Agent": "Mozilla/5.0 (research corpus preparation; contact via local workspace)"}

# iso, intended_script, method, wiki_code_or_dcad_path_or_ebible_code
CANDIDATES = [
    ("epo","Latn","wiki","eo"), ("uig","Arab","wiki","ug"), ("rus","Cyrl","wiki","ru"),
    ("ell","Grek","wiki","el"), ("heb","Hebr","wiki","he"),
    ("san","Deva","dcad","san_Deva/fineweb-2_000001_keep.jsonl"),
    ("tir","Ethi","wiki","ti"), ("kat","Geor","wiki","ka"), ("hye","Armn","wiki","hy"),
    ("cmn","Hani","wiki","zh"), ("kor","Hang","wiki","ko"),
    ("bzi","Thai","dcad","bzi_Thai/fineweb-2_000001_keep.jsonl"),
    ("ben","Beng","wiki","bn"), ("tam","Taml","wiki","ta"), ("tel","Telu","wiki","te"),
    ("kan","Knda","wiki","kn"), ("guj","Gujr","wiki","gu"),
    ("mya","Mymr","dcad","mya_Mymr/mala_000002_keep.jsonl"),
    ("dzo","Tibt","wiki","dz"), ("div","Thaa","wiki","dv"), ("nqo","Nkoo","wiki","nqo"),
    ("chr","Cher","dcad","chr_Cher/fineweb-2_000001_keep.jsonl"),
    ("cop","Copt","dcad","cop_Copt/fineweb-2_000001_keep.jsonl"),
    ("aii","Syrc","dcad","aii_Syrc/fineweb-2_000001_keep.jsonl"),
    ("crk","Cans","dcad","crk_Cans/fineweb-2_000001_keep.jsonl"),
    ("mvf","Mong","dcad","mvf_Mong/mala_000001_keep.jsonl"),
    ("brb","Khmr","dcad","brb_Khmr/mala_000001_keep.jsonl"),
    ("kjg","Laoo","dcad","kjg_Laoo/mala_000001_keep.jsonl"),
    ("juy","Orya","ebible","juy"),
]

def load_records():
    rec={}
    for f in sorted(glob.glob(VERIFY_GLOB)):
        for r in csv.DictReader(open(f,encoding="utf-8")):
            if r["grade"]=="A" and r["iso639_3"] not in rec:
                rec[r["iso639_3"]]=r
    return rec

def fetch(url, headers=None, timeout=40):
    h=dict(UA); 
    if headers: h.update(headers)
    req=urllib.request.Request(url,headers=h)
    with urllib.request.urlopen(req,timeout=timeout) as r:
        return r.read()

def words(t): return len(t.split())

def fetch_wiki(code):
    api=f"https://{code}.wikipedia.org/w/api.php?action=query&generator=random&grnnamespace=0&grnlimit=1&prop=extracts&explaintext=1&format=json&formatversion=2"
    texts=[]; seen=set(); titles=[]
    for i in range(70):
        if words("\n".join(texts))>=2600: break
        # CJK: whitespace words undercount; stop by chars
        if code=="zh" and sum(len(x) for x in texts)>=9000: break
        try:
            data=json.loads(fetch(api).decode("utf-8","replace"))
        except Exception:
            time.sleep(1); continue
        for p in data.get("query",{}).get("pages",[]):
            title=p.get("title",""); ex=(p.get("extract") or "").strip()
            if ex and title not in seen and len(ex)>200:
                seen.add(title); titles.append(title); texts.append(ex)
        time.sleep(0.15)
    return "\n\n".join(texts).strip()+"\n", api, titles

def fetch_dcad(path):
    url=f"https://huggingface.co/datasets/openbmb/DCAD-2000/resolve/main/{path}"
    raw=fetch(url,headers={"Range":"bytes=0-1048575"})
    texts=[]
    for line in raw.decode("utf-8","ignore").splitlines():
        line=line.strip()
        if not line.startswith("{"): continue
        try: obj=json.loads(line)
        except Exception: continue
        t=(obj.get("text") or "").strip()
        if t: texts.append(t)
        if words("\n\n".join(texts))>=3200: break
    return "\n\n".join(texts).strip()+"\n", url, [f"{len(texts)} DCAD records"]

def fetch_ebible(code):
    texts=[]; urls=[]
    for book,chapters in [("MAT",28),("MRK",16),("LUK",24)]:
        for ch in range(1,chapters+1):
            if words("\n".join(texts))>=2600: break
            url=f"https://ebible.org/{code}/{book}{ch:02d}.htm"
            try: raw=fetch(url).decode("utf-8-sig","replace")
            except Exception: continue
            urls.append(url)
            body=re.search(r"<body[^>]*>(.*?)</body>",raw,re.S|re.I)
            s=body.group(1) if body else raw
            s=re.sub(r"<script.*?</script>|<style.*?</style>"," ",s,flags=re.S|re.I)
            s=re.sub(r"<[^>]+>"," ",s); s=html.unescape(s)
            s=re.sub(r"[ \t]+"," ",s); s=re.sub(r"\n\s*\n+","\n\n",s).strip()
            if len(s)>300: texts.append(s)
            time.sleep(0.15)
        if words("\n".join(texts))>=2600: break
    return "\n\n".join(texts).strip()+"\n", (urls[0] if urls else f"https://ebible.org/{code}/"), urls

def dominant_unicode(text):
    c=Counter()
    for ch in text:
        if ch.isalpha():
            try: name=unicodedata.name(ch)
            except ValueError: continue
            c[name.split()[0]]+=1
    return c.most_common(3)

def main():
    records=load_records(); rows=[]; details=[]
    for iso,script,method,arg in CANDIDATES:
        rec=records.get(iso)
        assert rec, f"{iso} not grade A in records"
        print(f"=== {iso} {rec['name']} intended={script} recorded_top={rec['top_script']} method={method}",flush=True)
        try:
            if method=="wiki": text,url,extra=fetch_wiki(arg); license_="CC BY-SA"; source=f"Wikipedia ({arg}.wikipedia.org) random article extracts via MediaWiki API"; cname=f"{iso}-wikipedia"
            elif method=="dcad": text,url,extra=fetch_dcad(arg); license_="DCAD-2000 - see source"; source="DCAD-2000 (Hugging Face openbmb/DCAD-2000)"; cname=f"{iso}-dcad-2000"
            else: text,url,extra=fetch_ebible(arg); license_="eBible.org - see source"; source="eBible.org"; cname=f"{iso}-ebible"
            b=text.encode("utf-8"); w=words(text)
            ok = len(b)>=4000 and (w>=700 or len(text)>=6000)
            status="ok" if ok else "failed-too-short"
            if ok:
                out=BASE/"corpora"/iso/f"{iso}.txt"; out.parent.mkdir(parents=True,exist_ok=True); out.write_bytes(b)
                sha=hashlib.sha256(b).hexdigest()
            else:
                sha=hashlib.sha256(b).hexdigest() if b else ""
            print(f"  {status} bytes={len(b)} words={w} chars={len(text)} dom={dominant_unicode(text)} extra={len(extra)}",flush=True)
        except Exception as e:
            text=""; b=b""; w=0; sha=""; status=f"failed: {type(e).__name__}: {e}"; url=rec["sample_url"]; license_="see source"; source=rec["sample_source"]; cname=f"{iso}-{method}"; extra=[]
            print(" ",status,flush=True)
        rows.append({"language_id":iso,"corpus_name":cname,"url":url,"license":license_,"source_name":source,
                     "bytes":len(b) if status=="ok" else 0,"words":w if status=="ok" else 0,"sha256":sha if status=="ok" else "","status":status})
        details.append({"iso":iso,"name":rec["name"],"glottocode":rec["glottocode"],"intended_script":script,
                        "recorded_top_script":rec["top_script"],"recorded_source":rec["sample_source"],"recorded_url":rec["sample_url"],
                        "method":method,"url":url,"license":license_,"source":source,"bytes":len(b) if status=="ok" else 0,
                        "words":w if status=="ok" else 0,"chars":len(text) if status=="ok" else 0,"sha256":sha if status=="ok" else "",
                        "status":status,"dominant":dominant_unicode(text) if status=="ok" else [],"extra":extra})
    (BASE/"data").mkdir(parents=True,exist_ok=True)
    with open(BASE/"data"/"corpus_sources.csv","w",newline="",encoding="utf-8") as fh:
        wr=csv.DictWriter(fh,fieldnames=["language_id","corpus_name","url","license","source_name","bytes","words","sha256","status"]); wr.writeheader(); wr.writerows(rows)
    ok=[d for d in details if d["status"]=="ok"]; fail=[d for d in details if d["status"]!="ok"]
    lines=["# Corpora prepared for Voynich-Decoder (2026-12-26)","","Source selection: grade A only, from `VERIFY-V*-result.csv` records in the language-inventory verify-script folder. No invented text: every file below was fetched live from the URL in `data/corpus_sources.csv`. Wikipedia texts are multiple random-article plain-text extracts via the MediaWiki API (`generator=random`, `prop=extracts`, `explaintext=1`), accumulated until roughly 2,600 whitespace words where possible (Chinese stopped by character count because whitespace word counting undercounts it). DCAD-2000 texts are the `text` fields of the first JSONL records from the recorded Hugging Face file (range fetch). eBible text is stripped chapter HTML.","",
    f"Successful languages: **{len(ok)}**. Failed/too-short candidates: **{len(fail)}**. Total bytes (ok): **{sum(d['bytes'] for d in ok)}**. Total whitespace words (ok): **{sum(d['words'] for d in ok)}**.","",
    "| iso | language | intended script | recorded top_script | source | bytes | words | sha256 (first 12) | status |",
    "|---|---|---|---|---|---:|---:|---|---|"]
    for d in details:
        lines.append(f"| {d['iso']} | {d['name']} | {d['intended_script']} | {d['recorded_top_script']} | {d['source']} | {d['bytes']} | {d['words']} | {d['sha256'][:12]} | {d['status']} |")
    lines+=["","## Notes / failures","",
    "- `kat` (Georgian): the VERIFY sample's recorded `top_script` was `Latn` (that random sample), but the language is grade A in the records and the fetched text is from ka.wikipedia.org; check the file's dominant script in the fetch log / file itself before treating the recorded top_script as the corpus script.",
    "- Japanese (`jpn`, Hani/Jpan), Thai (`tha`), Hindi (`hin`), Amharic (`amh`) and Central Khmer (`khm`) are grade B in the records, so they were not used; Thai-script and Khmer-script coverage instead comes from grade-A `bzi` and `brb` via DCAD-2000, Deva from `san`, Ethi from `tir`.",
    "- Licenses: Wikipedia = CC BY-SA (per task instruction); DCAD-2000 and eBible rows say 'see source' rather than asserting a license not verified here.",
    "- Word counts are whitespace-token counts of the saved file; they undercount Chinese/Thai/Lao/Khmer-type scripts without regular word spacing."]
    if fail:
        lines.append("- Failed candidates: "+", ".join(f"{d['iso']} ({d['status']})" for d in fail))
    else:
        lines.append("- No candidate failed in this run.")
    lines+=["","## Files","","- `corpora/<iso>/<iso>.txt` — one folder per language.","- `data/corpus_sources.csv` — language_id, corpus_name, url, license, source_name, bytes, words, sha256, status.","- `fetch_corpora.py` — the exact fetch script used (re-running fetches new random Wikipedia articles, so hashes will differ).",""]
    (BASE/"CORPORA.md").write_text("\n".join(lines),encoding="utf-8")
    (BASE/"data"/"fetch_details.json").write_text(json.dumps(details,ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"DONE ok={len(ok)} fail={len(fail)}")

if __name__=="__main__": main()
