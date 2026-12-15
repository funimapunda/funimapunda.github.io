import json, urllib.request
def get(u): return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=60).read())
out={}
for t in ['models','textures','hdris']:
    d=get('https://api.polyhaven.com/assets?t='+t)
    out[t]={k:{'name':v.get('name'),'cat':v.get('categories'),'tags':v.get('tags')} for k,v in d.items()}
json.dump(out,open('candidates/polyhaven.json','w'),indent=0)
kw=['food','cup','mug','plate','bowl','croissant','bread','cake','fruit','book','plant','vase','laptop','ceramic','jar','tea','spoon','flower','paper','pastry','coffee','kitchen','glass','candle','napkin','cloth','tray','basket','jug','pot','leaf','cookie','donut','strawberr','lemon','apple']
lines=[]
for k,v in out['models'].items():
    s=(k+' '+json.dumps(v)).lower()
    if any(w in s for w in kw): lines.append(f"{k} | {v['name']} | {','.join(v['cat'] or [])} | {','.join((v['tags'] or [])[:8])}")
open('candidates/polyhaven_models.txt','w').write('\n'.join(sorted(lines)))
tl=[f"{k} | {','.join(v['cat'] or [])}" for k,v in out['textures'].items() if any(w in (k+json.dumps(v)).lower() for w in ['fabric','linen','marble','wood','paper','cloth','plaster','table'])]
open('candidates/polyhaven_textures.txt','w').write('\n'.join(sorted(tl)))
print(len(out['models']),len(lines),len(tl))
