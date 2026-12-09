"""Hand-reviewed changes to the best-of lists (Muse update of 2026-12-08, only where Claude agreed)."""
import json,sys
DATA,OV=sys.argv[1:3];d=json.load(open(DATA));P={p['id']:p for p in d['places']}
for k,lst in json.load(open(OV)).items():
    g,lab,m=k.split('|');cur={o['id']:o for o in d['best'][g][lab][m]}
    new=[]
    for row in lst:
        pid,why=row[0],row[1]
        if pid not in P or 'closed' in (P[pid].get('f') or '').lower(): continue
        o=dict(cur.get(pid,{'id':pid,'why':''}))
        if why: o['why']=why
        if len(row)>2: o.update(row[2])  # e.g. {"hm": true} = honorable mention
        new.append(o)
    d['best'][g][lab][m]=new;print(k,[P[o['id']]['n'] for o in new])
json.dump(d,open(DATA,'w'),ensure_ascii=False,separators=(',',':'))
