import json, os, urllib.request, subprocess
UA={'User-Agent':'Mozilla/5.0'}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=120).read()
def fetch(u,p):
    os.makedirs(os.path.dirname(p),exist_ok=True); open(p,'wb').write(get(u)); return p
cfg=json.load(open('export/assets.json'))
os.makedirs('web_assets',exist_ok=True)
for aid in cfg['models']:
    f=json.loads(get('https://api.polyhaven.com/files/'+aid))['gltf']; r='1k' if '1k' in f else sorted(f)[0]; g=f[r]['gltf']
    base=f'tmp/{aid}'; gp=fetch(g['url'],f"{base}/{os.path.basename(g['url'])}")
    for rel,inc in g.get('include',{}).items(): fetch(inc['url'],f'{base}/{rel}')
    out=f'web_assets/{aid}.glb'
    subprocess.run(['npx','-y','@gltf-transform/cli@4','optimize',gp,out,'--texture-compress','webp','--texture-size','1024','--compress','meshopt','--simplify','false'],check=True)
    print(aid,os.path.getsize(out))
for aid in cfg['textures']:
    f=json.loads(get('https://api.polyhaven.com/files/'+aid))
    for k,n in [('Diffuse','diff'),('nor_gl','nor'),('Rough','rough')]:
        if k in f: fetch(f[k]['1k']['jpg']['url'],f'web_assets/{aid}_{n}.jpg')
for aid in cfg['hdris']:
    f=json.loads(get('https://api.polyhaven.com/files/'+aid))['hdri']
    fetch(f['1k']['hdr']['url'],f'web_assets/{aid}_1k.hdr')
print(os.listdir('web_assets'))
