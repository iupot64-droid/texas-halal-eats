import csv,json,re,sys,unicodedata,random
CSV,SUM,DATA=sys.argv[1:4]
d=json.load(open(DATA));P=d['places']
import os
ALIAS=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'alias.json')))
rows=list(csv.DictReader(open(CSV,encoding='utf-8')))
LAB={'Halwa puri breakfast':'Halwa puri'}
ME={'Shawarma','Yemeni & mandi','Kebab & mixed grill','Falafel & hummus','Manakish & bakery','Kunafa','Arab desserts','Yemeni coffee','Turkish','Persian','Afghan'}
NOMEAT={'Desi sweets','Falooda & kulfi','Chai','Yemeni coffee','Kunafa','Arab desserts','Chaat','Dosa & South Indian'}
# reasons from summary
why={};area=None;cat=None
for l in open(SUM,encoding='utf-8'):
    m=re.match(r'##\s+(DFW|Houston)',l)
    if m: area=m.group(1);continue
    m=re.match(r'###\s+(.+?)\s*\(',l)
    if m: cat=m.group(1).strip();continue
    m=re.match(r'(\d)\.\s+\*\*(.+?)\*\*\s+—\s+(.+)',l)
    if m and area and cat: why[(area,cat,m.group(1))]=m.group(3).strip()
def slug(s): s=s.replace('\u2019',"'").replace("'",''); return re.sub(r'[^a-z0-9]+','-',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()).strip('-')
STOP={'restaurant','the','and','grill','cafe','halal','kitchen','bakery','catering','co','house','coffee','of','sweets','mediterranean','cuisine','food','foods','inc','truck'}
def words(s): return set(re.sub(r'\(.*?\)','',slug(s)).replace('-',' ').split())-STOP
def num(a): m=re.match(r'\s*(\d+)',a or ''); return m.group(1) if m else ''
def match(name,addr,metro):
    w=words(name);n=num(addr);best=None
    for p in P:
        if p['m']!=metro: continue
        pw=words(p['n'])
        if not pw or not w: continue
        if n and num(p['a'])==n and pw&w: return p
        if pw==w and not n: best=best or p
        if pw==w and n and not num(p['a']): best=best or p
    return best
def short(t,lim=150):
    t=re.sub(r'\s+',' ',t)
    if len(t)<=lim: return t
    cut=t[:lim];i=max(cut.rfind(';'),cut.rfind('.'),cut.rfind(','))
    return (cut[:i] if i>60 else cut.rsplit(' ',1)[0])+'…'
HAL={'fully halal':'full','reported halal':'full','partial':'partial'}
added=[];best={};log=[]
groups={}
for x in rows: groups.setdefault((x['area'],x['category']),[]).append(x)
for (area,cat),xs in groups.items():
    metro='dallas' if area=='DFW' else 'houston';label=LAB.get(cat,cat);g='me' if cat in ME else 'desi'
    xs.sort(key=lambda x:int(x['rank_by_you'] or 99))
    def key(x):
        r=int(x['rank_by_you'] or 99)
        if re.search(r'self-promot',x['flags'],re.I) and (x['dish_praise_count'] or '0') in ('','0','1','2','3','4') : r+=1.1
        return r
    xs.sort(key=key)
    out=[]
    for x in xs:
        hs=x['halal_status'].lower()
        if 'closed' in x['open_status'].lower() and 'disputed' not in x['open_status'].lower(): continue
        meatfree='vegetarian' in hs or 'dessert' in hs
        if not (hs in HAL or (meatfree and cat in NOMEAT) or (cat in NOMEAT and hs=='unverified' and cat in ('Yemeni coffee','Kunafa','Arab desserts','Desi sweets','Falooda & kulfi','Chai'))):
            log.append(f'skip {area} {cat}: {x["name"]} ({hs})');continue
        p=match(x['name'],x['address'],metro)
        if not p:
            city=(re.search(r',\s*([^,]+),\s*TX',x['address']) or [None,'Dallas area' if metro=='dallas' else 'Houston area'])[1]
            pid=slug(re.sub(r'\(.*?\)|—.*','',x['name']))+'-'+slug(city)
            if pid in ALIAS and ALIAS[pid] is None: log.append(f'skip closed {x["name"]}');continue
            pid=ALIAS.get(pid) or pid
            p=next((q for q in P if q['id']==pid),None)
            if not p:
                p=dict(id=pid,n=re.sub(r'\s*\((?!HALA).*?\)','',x['name']).split(' — ')[0].strip(),city=city,m=metro,lat=None,lng=None,a=x['address'],ph=x['phone'],b='unv',h='',r=None,rc=None,rs=None,hrs=None,ht='',d='',k=[],t=['middle-eastern'] if g=='me' else ['pakistani'],best=[],col=['new'],l={},f='',src='Muse research 2026-12-08',g=g,added='2026-12-08')
                P.append(p);added.append(p)
        if 'temporarily closed' in (p.get('f') or '').lower(): log.append(f'skip temp closed {p["n"]}');continue
        b=HAL.get(hs)
        if b and p.get('b') not in ('cert',): p['b']=b if p.get('b')!='full' or b=='full' else p['b']
        if x['halal_words'] and x['halal_link']:
            p['h']=f'Halal: "{short(x["halal_words"],90)}" (source: {x["halal_link"]})'
        elif meatfree: p['h']='Vegetarian sweets and drinks, no meat. Ask about gelatin.'
        if x['google_rating'] and x['google_reviews'] and not p.get('r'):
            try: p['r']=float(x['google_rating']);p['rc']=int(re.sub(r'\D','',x['google_reviews']));p['rs']='Google'
            except: pass
        if not p.get('ph') and x['phone']: p['ph']=x['phone']
        if not p.get('a') and x['address']: p['a']=x['address']
        p.setdefault('ev',{})[label]={'praise':x['dish_praise_count'],'votes':x['community_votes'],'review':short(x['sample_review_1'],140),'review_link':x['sample_review_1_link'],'press':x['press_links'].split(';')[0].strip()}
        if any(o['id']==p['id'] for o in out): continue
        w=why.get((area,cat,x['rank_by_you'])) or short(x['notes'] or '')
        w=re.sub(r'\*\*','',w)
        out.append(dict(id=p['id'],why=short(w,170)))
        if len(out)==3: break
    best.setdefault(g,{})[label]=best.get(g,{}).get(label,{});best[g][label][metro]=out
# keep site order of categories
order=d['best']
newbest={}
for g in order:
    newbest[g]={}
    for lab in order[g]:
        newbest[g][lab]={}
        for m in ('dallas','houston'):
            mu=best.get(g,{}).get(lab,{}).get(m,[])
            if len(mu)<3:
                for o in order[g][lab].get(m,[]):
                    if len(mu)>=3: break
                    if all(o['id']!=q['id'] for q in mu) and o['id'] in {q['id'] for q in P} and 'temporarily closed' not in (next(q for q in P if q['id']==o['id']).get('f') or '').lower(): mu.append(dict(o,why=o['why']+' (Google data; no dish reviews found yet)'))
                log.append(f'filled {g} {lab} {m} to {len(mu)}')
            newbest[g][lab][m]=mu
d['best']=newbest;d['places']=P
json.dump(d,open(DATA,'w'),ensure_ascii=False,separators=(',',':'))
print('added',len(added));print('\n'.join(log))
for g in newbest:
    for lab,v in newbest[g].items():
        for m,o in v.items(): print(g,lab,m,[next(q['n'] for q in P if q['id']==a['id']) for a in o])
