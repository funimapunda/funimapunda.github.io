import json, sys, urllib.request, urllib.parse, os, time
UA={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36','Accept':'application/json'}
def get(url):
    req=urllib.request.Request(url,headers=UA)
    with urllib.request.urlopen(req,timeout=30) as r: return r.read()
qs=json.load(open('queries.json'))
out=[];os.makedirs('candidates',exist_ok=True)
for q in qs:
    n=0
    try:
        d=json.loads(get('https://unsplash.com/napi/search/photos?per_page=24&query='+urllib.parse.quote(q)))
        for p in d.get('results',[]):
            if p.get('premium') or p.get('plus'): continue
            if 'unsplash+' in json.dumps(p.get('sponsorship') or '').lower(): continue
            pid=p['id']; fn=f'candidates/u_{pid}.jpg'
            open(fn,'wb').write(get(p['urls']['small'])); n+=1
            out.append({'q':q,'src':'unsplash','id':pid,'file':fn,'raw':p['urls']['raw'],'page':p['links']['html'],'author':p['user']['name'],'desc':p.get('alt_description'),'w':p['width'],'h':p['height']})
            if n>=12: break
    except Exception as e:
        print('unsplash fail',q,e)
    print(q,n)
    time.sleep(1)
json.dump(out,open('candidates/index.json','w'),indent=1)
