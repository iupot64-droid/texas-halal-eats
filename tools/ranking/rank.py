import json,re,math,unicodedata,sys
d=json.load(open('/tmp/build/data_prerank.json'));P=d['places']
R=json.load(open('/tmp/build/maps_raw.json'))
CAT={'biryani':('desi','Biryani'),'nihari':('desi','Nihari'),'karahi':('desi','Karahi'),'seekh kabab bbq':('desi','Kebabs & BBQ'),'halwa puri':('desi','Halwa puri'),'chaat':('desi','Chaat'),'haleem':('desi','Haleem'),'bangladeshi restaurant':('desi','Bangladeshi'),'dosa south indian':('desi','Dosa & South Indian'),'desi sweets mithai':('desi','Desi sweets'),'falooda kulfi':('desi','Falooda & kulfi'),'karak chai':('desi','Chai'),
'shawarma':('me','Shawarma'),'yemeni restaurant mandi':('me','Yemeni & mandi'),'middle eastern mixed grill kebab':('me','Kebab & mixed grill'),'falafel hummus':('me','Falafel & hummus'),'lebanese bakery manakish':('me','Manakish & bakery'),'kunafa':('me','Kunafa'),'arabic desserts baklava':('me','Arab desserts'),'yemeni coffee':('me','Yemeni coffee'),'turkish restaurant':('me','Turkish'),'persian restaurant':('me','Persian'),'afghan restaurant':('me','Afghan')}
def norm(s): s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower(); s=re.sub(r'\(.*?\)|\|.*','',s); s=re.sub(r'[^a-z0-9 ]','',s); return re.sub(r'\b(restaurant|the|and|grill|cuisine|kitchen|cafe|halal|bbq|zabiha|catering|of|finest|pakistaniindian)\b','',s).split()
def num(a): m=re.match(r'\s*(\d+)',a or ''); return m.group(1) if m else ''
idx=[(set(norm(p['n'])),num(p['a']),p) for p in P]
def match(name,addr,metro):
    w=set(norm(name)); n=num(addr)
    for pw,pn,p in idx:
        if p['m']!=metro or not pw or not w: continue
        if n and pn and n==pn and (pw&w): return p
        if pw==w and (not n or not pn or n==pn): return p
    return None
LIKELY={'Pakistani','Bangladeshi','Afghani','Yemenite','Halal','Middle East','Lebanese','Uzbeki','Bengali'}
SPEC={'Biryani':'biryani','Nihari':'nihari','Karahi':'karahi','Kebabs & BBQ':'kabab|kebab|bbq|barbecue|tikka','Chaat':'chaat','Haleem':'haleem','Bangladeshi':'bangla|bengal|bd |Bengali','Dosa & South Indian':'south india|dosa|udupi','Desi sweets':'sweet|mithai|indian swee','Falooda & kulfi':'falooda|kulfi|ice cream|dessert','Chai':'chai|karak|tea','Shawarma':'shawarma','Yemeni & mandi':'yemen|mandi|hadramout|kabsah','Kebab & mixed grill':'kabob|kebab|grill','Falafel & hummus':'falafel|hummus','Manakish & bakery':'bakery|manak|manaeesh|fatayer','Kunafa':'kunafa|kunafe|knafeh|kinafe|dessert','Arab desserts':'dessert|sweet|bakery|baklava','Yemeni coffee':'coffee|qahwa','Turkish':'turkish','Persian':'persian','Afghan':'afghan|kabul|kandahar|mazar'}
NOMEAT={'Desi sweets','Falooda & kulfi','Chai','Yemeni coffee','Kunafa','Arab desserts'}
MEtypes={'Middle East','Mediterrane','Turkish','Persian','Lebanese','Yemenite','Arab restau'}
DESItypes={'Pakistani','Indian','Bangladeshi','Bengali','Halal','South India','Biryani','Indian swee','Barbecue','Afghani'}
def ok(label,g,name,typ,pos,spec,p):
    if g=='desi' and typ in MEtypes: return False
    if typ.startswith(('Grocery','Asian groce')) or re.search(r'supermarket',name,re.I): return False
    if label!='Yemeni coffee' and label!='Chai' and re.search(r'coffee|qahwa',name,re.I): return False
    if label in ('Dosa & South Indian','Bangladeshi','Desi sweets','Turkish','Persian','Afghan','Yemeni & mandi','Kunafa','Yemeni coffee'): return spec or (p is not None and pos<3)
    if label=='Falooda & kulfi': return bool(re.search(r'falooda|kulfi|kwality|baloch|alpha dessert|chandni',name,re.I)) or typ in DESItypes
    if label=='Chai': return bool(re.search(r'chai|karak|tea',name,re.I)) or typ in DESItypes
    return spec or pos<6
BEST={};new=[];cands=[];USED={}
for k,txt in sorted(R.items(),key=lambda kv:list(CAT).index(kv[0].split('|')[0])):
    q,c=k.split('|'); g,label=CAT[q]; metro='dallas' if c.startswith('Dallas') else 'houston'
    rows=[]
    if txt.startswith('STALE'): print('STALE',k); continue
    for pos,l in enumerate([x for x in txt.split('\n') if x.count('~')==6]):
        name,r,n,typ,addr,la,ln=l.split('~')
        if la and ((float(la)>31.5)!=(metro=='dallas')): continue
        if not r or not n or int(n)<40: continue
        p=match(name,addr,metro)
        if p and la: p['lat'],p['lng']=float(la),float(ln); p['exact']=1
        spec=bool(SPEC.get(label) and re.search(SPEC[label],name+' '+typ,re.I))
        if not ok(label,g,name,typ,pos,spec,p): continue
        halal = bool(p) or typ in LIKELY or bool(re.search(r'halal|zabiha',name,re.I)) or label in NOMEAT
        cands.append(dict(area=metro,cat=label,name=name,rating=r,reviews=n,type=typ,addr=addr,in_guide=bool(p),halal_evidence=halal))
        if not halal: continue
        r=float(r);n=int(n)
        nc=min(n,800)  # cap volume so one huge place can't win every dish on size alone
        s=(r*nc+4.2*200)/(nc+200)+max(0,10-pos)*0.015+(0.12 if SPEC.get(label) and re.search(SPEC[label],name+' '+typ,re.I) else 0)
        rows.append((s,pos,name,r,n,typ,addr,p,la,ln))
    rows.sort(key=lambda x:-x[0]); out=[]
    picked=[]
    for row in rows:
        key=(metro,re.sub(r'[^a-z]','',row[2].lower())[:12])
        if USED.get(key,0)>=2 or any(re.sub(r'[^a-z]','',x[2].lower())[:12]==key[1] for x in picked): continue
        picked.append(row); USED[key]=USED.get(key,0)+1
        if len(picked)==3: break
    for s,pos,name,r,n,typ,addr,p,la,ln in picked:
        if not p:
            i=re.sub(r'[^a-z0-9]+','-',unicodedata.normalize('NFKD',name).encode('ascii','ignore').decode().lower()).strip('-')+'-'+metro
            p=next((x for x in P+new if x['id']==i),None)
            if not p:
                nm=re.sub(r'\s+\S*$','',name) if len(name)>=39 else name; nm=re.sub(r'\s+(&|and|-|\|)$','',nm)
                p=dict(id=i,n=re.sub(r'\s*[|-]\s*(Richardson|Harry Hines.*|Houston|Dallas).*$','',nm).strip(),city='Dallas area' if metro=='dallas' else 'Houston area',m=metro,lat=float(la) if la else None,lng=float(ln) if ln else None,a=addr,ph='',b='unv' if typ!='Halal' else 'full',h=('Sweets and drinks spot. Ask about ingredients such as gelatin.' if label in NOMEAT and typ not in LIKELY else f'Listed on Google Maps as {typ}. Halal not yet confirmed by the restaurant, so call ahead.'),r=None,rc=None,rs=None,hrs=None,ht='',d='',k=[],t=['middle-eastern'] if g=='me' else [{'Pakistani':'pakistani','Bangladeshi':'bangladeshi','Indian':'indian'}.get(typ,'pakistani')],best=[],col=['new'],l={},f='',src='',g=g)
                new.append(p)
        p['r']=r;p['rc']=n;p['rs']='Google'
        why=f"{r}★ from {n:,} Google reviews"+(f" · #{pos+1} on Google Maps for {label.lower()}" if pos<3 else '')+(' · specialist' if SPEC.get(label) and re.search(SPEC[label],name+' '+typ,re.I) else '')
        out.append(dict(id=p['id'],why=why))
    if out: BEST.setdefault(g,{}).setdefault(label,{})[metro]=out
order={'desi':[v[1] for v in CAT.values() if v[0]=='desi'],'me':[v[1] for v in CAT.values() if v[0]=='me']}
d['best']={g:{lab:BEST[g][lab] for lab in order[g] if lab in BEST.get(g,{})} for g in order}
d['places']=P+new; d['updated']='2026-12-08'
json.dump(d,open('/tmp/app/data.json','w'),ensure_ascii=False,separators=(',',':'))
import csv
with open('/mnt/project-files/redesign/google-maps-candidates-2026-12-08.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(cands[0].keys()));w.writeheader();w.writerows(cands)
print('new places',len(new),'cands',len(cands))
for g in d['best']:
    for lab,v in d['best'][g].items():
        for m,o in v.items(): print(g,lab,m,[next(x['n'] for x in P+new if x['id']==a['id']) for a in o])
