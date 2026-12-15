import json, urllib.request, os
from rembg import remove, new_session
from PIL import Image
import io
idx={str(c['n']):c for c in json.load(open('candidates/index.json'))}
picks=json.load(open('picks.json'))  # {"name": {"n":12, "cut":true, "w":1600}}
os.makedirs('picked',exist_ok=True)
sess=new_session('isnet-general-use')
credits=[]
for name,p in picks.items():
    c=idx[str(p['n'])]
    url=c['raw'] if c['src']!='unsplash' else c['raw']+('&' if '?' in c['raw'] else '?')+f"w={p.get('w',1600)}&q=85&fm=jpg"
    data=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=60).read()
    im=Image.open(io.BytesIO(data)).convert('RGB')
    im.thumbnail((p.get('w',1600),p.get('w',1600)));im.save(f'picked/{name}.jpg',quality=88)
    if p.get('cut'):
        out=remove(im,session=sess,alpha_matting=p.get('matting',False))
        bb=out.getbbox(); out=out.crop(bb) if bb else out
        out.save(f'picked/{name}.png')
    credits.append({'name':name,'author':c['author'],'page':c['page'],'license':c.get('license','unsplash')})
json.dump(credits,open('picked/credits.json','w'),indent=1)
