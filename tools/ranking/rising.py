"""New-restaurant rule. A place that opened in the last 24 months is judged on how fast it is
earning good reviews, not on its review total. If its age-adjusted score beats a current top-3
pick in a dish list it serves, it enters that list (at most one newcomer per list)."""
import json,re,sys,datetime
DATA,OPEN=sys.argv[1:3]
d=json.load(open(DATA));P={p['id']:p for p in d['places']}
O=json.load(open(OPEN));today=datetime.date.today()
SPEC={'Biryani':'biryani','Nihari':'nihari','Karahi':'karahi','Kebabs & BBQ':'kabab|kebab|bbq|barbecue|tikka|seekh|boti','Chaat':'chaat','Halwa puri':'halwa puri','Haleem':'haleem','Bangladeshi':'bangla|bengal','Dosa & South Indian':'south india|dosa|udupi','Desi sweets':'sweet|mithai','Falooda & kulfi':'falooda|kulfi|ice cream','Chai':'chai|karak','Shawarma':'shawarma','Yemeni & mandi':'yemen|mandi|hadramout|kabsah','Kebab & mixed grill':'kabob|kebab|mixed grill','Falafel & hummus':'falafel|hummus','Manakish & bakery':'manak|manaeesh|fatayer','Kunafa':'kunafa|kunafe|knafeh|kanafa|kinafe','Arab desserts':'baklava|arab sweet|dessert','Yemeni coffee':'yemeni coffee|qahwa|qamaria|haraz|arwa','Turkish':'turkish|doner','Persian':'persian','Afghan':'afghan|kabul|kandahar'}
NOMEAT={'Desi sweets','Falooda & kulfi','Chai','Yemeni coffee','Kunafa','Arab desserts'}
def months(ym):
    y,m=map(int,ym.split('-')); return max(1,(today.year-y)*12+today.month-m)
for p in P.values():
    o=O.get(p['id'])
    if o: p['opened']=o['opened']
    for key,ym in O.get('_names',{}).items():
        nm,_,city=key.partition('|')
        if nm.lower() in p['n'].lower().replace('’',"'") and (not city or city.lower() in (p.get('city') or '').lower()): p.setdefault('opened',ym)
def score(p):
    r,n=p.get('r'),p.get('rc')
    if not r or not n: return None
    age=months(p['opened']) if p.get('opened') else 999
    k=200*min(1,age/24); k=max(k,40); nn=min(n,800)
    s=(r*nn+4.2*k)/(nn+k)
    if age<=24: s+=min(0.08,0.002*n/age)   # review-velocity bonus, new places only
    return s
log=[]
for g,labs in d['best'].items():
    for lab,mets in labs.items():
        if lab not in SPEC: continue
        for m,lst in mets.items():
            cur=[P[o['id']] for o in lst if o['id'] in P]
            cands=[]
            for p in P.values():
                if p['m']!=m or p.get('g',g)!=g or not p.get('opened') or months(p['opened'])>24: continue
                if p.get('f') or any(o['id']==p['id'] for o in lst): continue
                if not (p.get('r') and p.get('rc') and p['r']>=4.3 and p['rc']>=60 and p['rc']/months(p['opened'])>=10): continue
                if not (p.get('b') in ('cert','full') or lab in NOMEAT): continue
                txt=' '.join([p['n']]+list(p.get('k') or [])[:2])
                if not re.search(SPEC[lab],txt,re.I): continue
                cands.append((score(p),p))
            if not cands: continue
            s,p=max(cands,key=lambda x:x[0])
            sc=[score(q) for q in cur]
            if len(cur)>=3 and all(x is not None and x>=s for x in sc): continue
            pos=sum(1 for x in sc if x is not None and x>=s)
            age=months(p['opened']);mon=datetime.date(int(p['opened'][:4]),int(p['opened'][5:]),1).strftime('%b %Y')
            why=f"Newer spot (open since about {mon}): {p['r']}★ from {p['rc']:,} Google reviews in about {age} months, a fast pace for its age."
            lst.insert(pos,dict(id=p['id'],why=why,new=1))
            dropped=lst[3:];del lst[3:]
            if 'new' not in p.setdefault('col',[]): p['col'].append('new')
            log.append(f"{g} {lab} {m}: {p['n']} in at #{pos+1} (score {s:.2f}; dropped {[P[o['id']]['n'] for o in dropped if o['id'] in P]})")
json.dump(d,open(DATA,'w'),ensure_ascii=False,separators=(',',':'))
print('\n'.join(log) or 'no changes')
# chain rule: one branch per brand in a list; then top up short lists from Google data
def brand(n):
    w=[x for x in re.sub(r'[^a-z ]',' ',n.lower().replace("’","'")).split() if x not in ('al','the','cafe','restaurant')]
    GEN={'karahi','chai','kunafa','shawarma','biryani','kabab','kebab','kabob','bombay','halal','persian','afghan','yemeni','falafel','grand','royal','spice','tandoori','sweet','sweets','india','indian','bbq','mandi','taj','madina'}
    if not w: return n
    return ' '.join(w[:2]) if w[0] in GEN else w[0]
fill=[]
for g,labs in d['best'].items():
    for lab,mets in labs.items():
        if lab not in SPEC: continue
        for m,lst in mets.items():
            seen=set();keep=[]
            for o in lst:
                b=brand(P[o['id']]['n'])
                if b in seen: fill.append(f'{lab} {m}: dropped 2nd {P[o["id"]]["n"]} branch');continue
                seen.add(b);keep.append(o)
            if len(keep)<3:
                pool=[]
                for p in P.values():
                    if p['m']!=m or p.get('g',g)!=g or p.get('f') or any(o['id']==p['id'] for o in keep) or brand(p['n']) in seen: continue
                    if not (p.get('r') and p.get('rc') and p['r']>=4.3 and p['rc']>=100): continue
                    if not (p.get('b') in ('cert','full') or lab in NOMEAT): continue
                    if not re.search(SPEC[lab],' '.join([p['n']]+list(p.get('k') or [])[:2]),re.I): continue
                    if lab not in ('Yemeni coffee','Chai') and re.search(r'coffee|qahwa',p['n'],re.I): continue
                    pool.append((score(p),p))
                for s,p in sorted(pool,key=lambda x:-x[0])[:3-len(keep)]:
                    keep.append(dict(id=p['id'],why=f"{p['r']}★ from {p['rc']:,} Google reviews (Google data; no dish reviews found yet)"))
                    fill.append(f'{lab} {m}: added {p["n"]}')
            mets[m]=keep
json.dump(d,open(DATA,'w'),ensure_ascii=False,separators=(',',':'))
print('\n'.join(fill))
