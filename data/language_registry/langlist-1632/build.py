import csv, re, os, json, hashlib, unicodedata
from collections import Counter, defaultdict
BASE=os.path.expanduser('~/workspace/research_notes/muse-takeover-20261228/langlist-1632')
SRC=os.path.join(BASE,'sources')
def norm(s):
    s=unicodedata.normalize('NFKD',s or '').encode('ascii','ignore').decode().lower()
    s=re.sub(r'\b(language|dialect)\b','',s); return re.sub(r'[^a-z0-9]','',s)
# ISO
iso={}
for r in csv.DictReader(open(f'{SRC}/iso-639-3.tab',encoding='utf-8'),delimiter='\t'):
    iso[r['Id']]={'name':r['Ref_Name'],'type':r['Language_Type'],'scope':r['Scope']}
# AES values
aes={}
for r in csv.DictReader(open(f'{SRC}/glottolog-values.csv',encoding='utf-8')):
    if r['Parameter_ID']=='aes': aes[r['Language_ID']]=r['Value']
# ELCat
elcat={}
for r in csv.DictReader(open(f'{SRC}/elcat-languages.csv',encoding='utf-8')):
    elcat[r['Glottocode']]={'endangerment':r['endangerment'],'alt':r['alt_names']}
    if r['ISO639P3code']: elcat.setdefault('iso:'+r['ISO639P3code'],{'endangerment':r['endangerment'],'alt':r['alt_names']})
# registry coverage
reg=list(csv.DictReader(open(os.path.expanduser('~/workspace/research_notes/muse-takeover-20261228/langfeed-1606/upload/data/language_registry/language_corpus_coverage.csv'),encoding='utf-8-sig')))
reg_by_glotto={}; reg_by_iso={}; reg_names=set()
for r in reg:
    if r['record_id'].startswith('glottolog:'): reg_by_glotto[r['record_id'].split(':')[1]]=r['corpus_status']
    if r['iso639_3']: reg_by_iso[r['iso639_3']]=r['corpus_status']
    reg_names.add(norm(r['name']))
print('registry',len(reg),Counter(r['corpus_status'] for r in reg))
# Glottolog base
rows=[]; glotto_names=set(); iso_used=set()
for r in csv.DictReader(open(f'{SRC}/glottolog-languages.csv',encoding='utf-8')):
    if r['Level']=='family': continue
    code=r['ISO639P3code'] or r['Closest_ISO369P3code']
    if code: iso_used.add(code)
    itype=iso.get(code,{}).get('type','')
    a=aes.get(r['ID'],'')
    el=elcat.get(r['ID']) or elcat.get('iso:'+code,{})
    if itype=='H': status='ancient/historical'
    elif itype=='E' or a=='extinct' or el.get('endangerment') in ('extinct','dormant'): status='extinct'
    elif itype=='L' or a: status='living'
    elif itype=='C': status='constructed'
    else: status='unknown'
    corpus=reg_by_glotto.get(r['ID']) or reg_by_iso.get(code,'not_in_registry')
    period=''
    if r['First_Year_Of_Documentation'] or r['Last_Year_Of_Documentation']:
        period=f"doc {r['First_Year_Of_Documentation']}-{r['Last_Year_Of_Documentation']}"
    rows.append(dict(name=r['Name'],glottocode=r['ID'],iso639_3=code,level=r['Level'],status=status,iso_type=itype,aes=a,elcat=el.get('endangerment',''),period=period,script='',macroarea=r['Macroarea'],countries=r['Countries'],source='Glottolog CLDF'+('+ISO639-3' if code in iso else '')+('+ELCat' if el else ''),in_registry='yes' if (r['ID'] in reg_by_glotto or code in reg_by_iso) else 'no',corpus_status=corpus))
    glotto_names.add(norm(r['Name']))
print('glottolog lang+dialect',len(rows),Counter(x['status'] for x in rows),Counter(x['level'] for x in rows))
# ISO codes not in Glottolog rows
extra_iso=0
for code,v in iso.items():
    if code in iso_used: continue
    extra_iso+=1
    status={'L':'living','E':'extinct','H':'ancient/historical','C':'constructed','S':'special'}.get(v['type'],'unknown')
    rows.append(dict(name=v['name'],glottocode='',iso639_3=code,level='language',status=status,iso_type=v['type'],aes='',elcat='',period='',script='',macroarea='',countries='',source='ISO639-3 only',in_registry='yes' if code in reg_by_iso else 'no',corpus_status=reg_by_iso.get(code,'not_in_registry')))
print('iso only extra',extra_iso,'iso total',len(iso),Counter(v['type'] for v in iso.values()))
# Wikipedia extinct lists: first column links
wiki_added=0; wiki_total=0
for fn in sorted(os.listdir(SRC)):
    if not fn.startswith('wiki-List_of_extinct'): continue
    txt=open(f'{SRC}/{fn}',encoding='utf-8').read()
    for line in txt.splitlines():
        if not line.startswith('|'): continue
        m=re.search(r'\[\[([^\]|#]+)(?:\|[^\]]*)?\]\]',line)
        if not m: continue
        name=m.group(1).strip()
        if name.lower() in ('language','dialect') or ':' in name: continue
        wiki_total+=1
        clean=re.sub(r'\s+language$','',name)
        if norm(clean) in glotto_names or norm(name) in glotto_names: continue
        glotto_names.add(norm(clean)); wiki_added+=1
        cells=[c.strip() for c in line.split('||')]
        rows.append(dict(name=clean,glottocode='',iso639_3='',level='language/dialect',status='extinct',iso_type='',aes='',elcat='',period=cells[2] if len(cells)>2 else '',script='',macroarea=fn.replace('wiki-List_of_extinct_languages_of_','').replace('.txt',''),countries='',source='Wikipedia extinct list (secondary)',in_registry='yes' if norm(clean) in reg_names else 'no',corpus_status='not_in_registry' if norm(clean) not in reg_names else 'in_registry_name_match'))
print('wiki extinct rows seen',wiki_total,'added unmatched',wiki_added)
# Undeciphered writing systems + ISO15924 scripts as separate section rows
scripts=[]
txt=open(f'{SRC}/wiki-Undeciphered_writing_systems.txt',encoding='utf-8').read()
for m in re.finditer(r'^\*\s*\[\[([^\]|#]+)(?:\|[^\]]*)?\]\]\s*[-–—]?\s*(.*)$',txt,re.M):
    scripts.append((m.group(1).strip(),m.group(2).strip()[:120],'Wikipedia undeciphered (secondary)'))
print('undeciphered entries',len(scripts))
iso15924=[]
for line in open(f'{SRC}/iso15924.txt',encoding='utf-8',errors='ignore'):
    if line.startswith('#') or ';' not in line: continue
    p=line.strip().split(';')
    if len(p)>=5: iso15924.append(p)
print('iso15924 scripts',len(iso15924))
# write unified
fields=['name','glottocode','iso639_3','level','status','iso_type','aes','elcat','period','script','macroarea','countries','source','in_registry','corpus_status']
with open(f'{BASE}/all-languages-unified.csv','w',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
with open(f'{BASE}/writing-systems.csv','w',newline='',encoding='utf-8') as f:
    w=csv.writer(f); w.writerow(['script','code_or_note','source'])
    for p in iso15924: w.writerow([p[2],p[0],'ISO 15924'])
    for s in scripts: w.writerow([s[0],s[1],s[2]])
summary=dict(total_unified=len(rows),status=dict(Counter(x['status'] for x in rows)),level=dict(Counter(x['level'] for x in rows)),
 not_in_registry=sum(1 for x in rows if x['in_registry']=='no'),
 with_corpus=sum(1 for x in rows if x['corpus_status'] not in ('not_in_registry','not_yet_indexed','in_registry_name_match')),
 registry_total=len(reg),registry_status=dict(Counter(r['corpus_status'] for r in reg)),
 iso_total=len(iso),iso_types=dict(Counter(v['type'] for v in iso.values())),
 wiki_extinct_seen=wiki_total,wiki_added=wiki_added,undeciphered=len(scripts),iso15924=len(iso15924),
 elcat_rows=sum(1 for _ in open(f'{SRC}/elcat-languages.csv'))-1)
json.dump(summary,open(f'{BASE}/summary.json','w'),ensure_ascii=False,indent=1)
print(json.dumps(summary,ensure_ascii=False,indent=1))
for fn in ['all-languages-unified.csv','writing-systems.csv','summary.json']:
    h=hashlib.sha256(open(f'{BASE}/{fn}','rb').read()).hexdigest()
    print(fn,os.path.getsize(f'{BASE}/{fn}'),h)
