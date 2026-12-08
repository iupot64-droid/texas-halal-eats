import json,zipcodes,math
d=json.load(open('/tmp/app/data.json'))
zs=[z for z in zipcodes.filter_by(state='TX') if z['lat']]
for p in d['places']:
    if p['n'].isupper() and len(p['n'])>4: p['n']=p['n'].title().replace("'S","'s")
    if p['city'].endswith(' area') and p['lat']:
        z=min(zs,key=lambda z:(float(z['lat'])-p['lat'])**2+(float(z['long'])-p['lng'])**2)
        p['city']=z['city'].title()
json.dump(d,open('/tmp/app/data.json','w'),ensure_ascii=False,separators=(',',':'))
b=d['best'];print(b['desi']['Biryani']['dallas'][0], {p['city'] for p in d['places'] if 'new' in p['col']})
import re
d=json.load(open('/tmp/app/data.json'))
for p in d['places']:
    if 'new' in p['col'] and p['h'].startswith(('Listed on Google','Sweets and drinks')):
        p['b']='cert' if re.search(r'\bHMS\b',p['n']) else ('full' if re.search(r'halal|zabiha',p['n'],re.I) else 'unv')
json.dump(d,open('/tmp/app/data.json','w'),ensure_ascii=False,separators=(',',':'))
print('badges',{b:sum(1 for p in d['places'] if p['b']==b) for b in ['cert','full','partial','unv']})
