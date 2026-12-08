import json,re,sys,unicodedata,csv
DATA,VFILE,IDS,REPORT=sys.argv[1:5]
d=json.load(open(DATA));P={p['id']:p for p in d['places']}
V=json.load(open(VFILE));ids=json.load(open(IDS))
STOP={'restaurant','the','and','grill','cafe','halal','kitchen','bakery','catering','co','house','coffee','of','sweets','mediterranean','cuisine','food','foods','inc','truck','indian','pakistani','bar','zabiha','hms'}
def words(s): s=unicodedata.normalize('NFKD',s.replace('’',"'").replace("'",'')).encode('ascii','ignore').decode().lower(); return set(re.sub(r'[^a-z0-9 ]',' ',s).split())-STOP
HMS=['bbq king','cloud naan','deccan grill','imperial biryani','kebab uncle','one stop india','madina market','firin bakery']
FORCE={5,36,69}
rows=[];removed=[];changed=0
for k,v in V.items():
    i=int(k);pid=ids[i];p=P.get(pid)
    if not p: continue
    stale=v.startswith('STALE~');v=v.replace('STALE~','')
    if v=='NONE' or v.count('~')<8: rows.append([p['n'],p['city'],'NOT FOUND on Google Maps','check by hand']);continue
    kind,name,r,n,typ,addr,la,ln,cl=v.split('~')[:9]
    same=bool(words(name)&words(p['n'])) or i in FORCE
    if stale or not same:
        rows.append([p['n'],p['city'],f'Google showed "{name}" instead','check by hand']);continue
    note=[]
    if cl=='PERM':
        removed.append(pid);rows.append([p['n'],p['city'],'Permanently closed on Google Maps','REMOVED']);continue
    if cl=='TEMP': p['f']='Temporarily closed (Google Maps, Dec 2026)';note.append('temporarily closed')
    if r and n:
        r2,n2=float(r),int(n)
        if p.get('r')!=r2 or p.get('rc')!=n2: note.append(f'rating {p.get("r")}→{r2} ({n2:,} reviews)')
        p['r'],p['rc'],p['rs']=r2,n2,'Google'
    if la and ln and kind=='P' or (kind=='L' and la):
        la,ln=float(la),float(ln)
        if p.get('lat') is None or abs(p['lat']-la)>0.01 or abs(p['lng']-ln)>0.01: note.append('map pin fixed')
        p['lat'],p['lng'],p['exact']=la,ln,1
    if kind=='P' and addr.strip():
        a=addr.strip()
        if re.match(r'\d',a) and re.sub(r'\W','',a.lower())[:12]!=re.sub(r'\W','',(p['a'] or '').lower())[:12]: note.append(f'address → {a}')
        if re.match(r'\d',a): p['a']=a
        m=re.search(r',\s*([^,]+),\s*TX',a)
        if m: p['city']=m.group(1).strip()
    if any(h in p['n'].lower() for h in HMS) and p.get('b')!='cert': p['b']='cert';p['h']='HMS (Halal Monitoring Services) certified.';note.append('marked HMS certified')
    if note: changed+=1;rows.append([p['n'],p['city'],'; '.join(note),'updated'])
    else: rows.append([p['n'],p['city'],'matches Google Maps','ok'])
import os
AL=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'alias.json')))
removed+= [k for k in AL if k in P]
d['places']=[p for p in d['places'] if p['id'] not in removed]
for g in d['best'].values():
    for lab in g.values():
        for m in lab: lab[m]=[o for o in lab[m] if o['id'] not in removed]
json.dump(d,open(DATA,'w'),ensure_ascii=False,separators=(',',':'))
with open(REPORT,'w',newline='') as f:
    w=csv.writer(f);w.writerow(['restaurant','city','what Google Maps showed','action']);w.writerows(rows)
from collections import Counter
print(Counter(r[3] for r in rows),'removed',removed)
