import json
from PIL import Image, ImageDraw, ImageFont
idx=json.load(open('candidates/index.json'))
from collections import defaultdict
g=defaultdict(list)
for i,c in enumerate(idx): c['n']=i; g[c['q']].append(c)
json.dump(idx,open('candidates/index.json','w'),indent=1)
f=ImageFont.load_default()
for k,(q,items) in enumerate(g.items()):
    W=6;T=220;rows=(len(items)+W-1)//W
    sh=Image.new('RGB',(W*T,rows*(T+18)+24),'white');d=ImageDraw.Draw(sh);d.text((6,6),q,fill='black',font=f)
    for j,c in enumerate(items):
        im=Image.open(c['file']).convert('RGB');im.thumbnail((T-6,T-6))
        x=(j%W)*T;y=24+(j//W)*(T+18);sh.paste(im,(x+3,y+3));d.text((x+4,y+T-2),str(c['n']),fill='red',font=f)
    sh.save(f'candidates/sheet_{k:02d}.jpg',quality=80)
