"""Merge newly found restaurants into data.json.

Usage: python3 tools/add_places.py new.csv
CSV columns: name,address,phone,metro(dallas|houston),group(desi|me),tags(semicolon list:
pakistani;indian;bangladeshi;middle-eastern;sweets...),halal(cert|full|partial|unv),halal_note,
dishes(semicolon list),description,rating,reviews,lat,lng,source_url[,website]
(website = the restaurant's OWN site from its Google listing; never a news article or directory page.
 source_url is only kept as the halal source, not shown as the website.)
Skips places already in data.json (same name+street number, or same phone).
Coordinates: uses lat/lng if given, else the ZIP centroid (pip install zipcodes).
"""
import csv, json, re, sys, unicodedata, datetime, random
ROOT = __file__.rsplit('/tools/', 1)[0]
d = json.load(open(f'{ROOT}/data.json'))
P = d['places']
def slug(s): return re.sub(r'[^a-z0-9]+', '-', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()).strip('-')
def words(s): return set(re.sub(r'[^a-z0-9 ]', '', slug(s).replace('-', ' ')).split()) - {'restaurant', 'the', 'and', 'grill', 'cafe', 'halal', 'kitchen'}
def num(a): m = re.match(r'\s*(\d+)', a or ''); return m.group(1) if m else ''
def digits(p): return re.sub(r'\D', '', p or '')[-10:]
def exists(r):
    for p in P:
        if r['phone'] and digits(p.get('ph')) and digits(p['ph']) == digits(r['phone']): return True
        if p['m'] == r['metro'] and num(p['a']) == num(r['address']) and words(p['n']) & words(r['name']): return True
    return False
def zip_ll(addr):
    m = re.search(r'\b(7\d{4})\b', addr or '')
    if not m: return None, None
    import zipcodes
    z = zipcodes.matching(m.group(1))
    if not z: return None, None
    return round(float(z[0]['lat']) + random.uniform(-.004, .004), 5), round(float(z[0]['long']) + random.uniform(-.004, .004), 5)
BLOCK = json.load(open(f'{ROOT}/tools/blocklist.json'))['names']
today = datetime.date.today().isoformat(); added = []
for r in csv.DictReader(open(sys.argv[1], encoding='utf-8')):
    r = {k: (v or '').strip() for k, v in r.items()}
    if not r['name'] or r['metro'] not in ('dallas', 'houston') or exists(r): continue
    if any(b in r['name'].lower() for b in BLOCK): print('blocked:', r['name']); continue
    city = (re.search(r',\s*([^,]+),\s*TX', r['address']) or [None, 'Dallas area' if r['metro'] == 'dallas' else 'Houston area'])[1]
    lat, lng = (float(r['lat']), float(r['lng'])) if r.get('lat') and r.get('lng') else zip_ll(r['address'])
    p = dict(id=slug(r['name']) + '-' + slug(city), n=r['name'], city=city, m=r['metro'], lat=lat, lng=lng, a=r['address'], ph=r['phone'],
             b=r['halal'] or 'unv', h=r['halal_note'] or 'Halal status not yet confirmed by the restaurant, so call ahead.',
             r=float(r['rating']) if r['rating'] else None, rc=int(r['reviews']) if r['reviews'] else None, rs='Google' if r['rating'] else None,
             hrs=None, ht='', d=r['description'], k=[x for x in r['dishes'].split(';') if x], t=[x for x in r['tags'].split(';') if x] or (['middle-eastern'] if r['group'] == 'me' else ['pakistani']),
             best=[], col=['new'], l={'web': r['website']} if r.get('website') else {}, f='', src=r['source_url'], g=r['group'] or 'desi', added=today)
    while any(x['id'] == p['id'] for x in P): p['id'] += '-2'
    P.append(p); added.append(p['n'])
# places stay in "New" for 30 days
for p in P:
    if 'new' in p.get('col', []) and p.get('added') and (datetime.date.today() - datetime.date.fromisoformat(p['added'])).days > 30:
        p['col'].remove('new')
d['updated'] = today
json.dump(d, open(f'{ROOT}/data.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(f'added {len(added)}:', *added, sep='\n  ')
