# Blender scene: top-down café table flat lay, rendered with Cycles.
# Run: blender -b -P render/scene.py -- render/layout.json out
import bpy, bmesh, json, sys, os, math, urllib.request, mathutils
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:]
CFG = json.load(open(argv[0]))
OUT = os.path.abspath(argv[1]); os.makedirs(OUT, exist_ok=True)
CACHE = os.path.abspath('ph_cache')
UA = {'User-Agent': 'Mozilla/5.0'}

def fetch(url, path):
    if os.path.exists(path): return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
    open(path, 'wb').write(data); return path

def ph_files(aid):
    p = os.path.join(CACHE, aid, 'files.json')
    if not os.path.exists(p):
        fetch('https://api.polyhaven.com/files/' + aid, p)
    return json.load(open(p))

def ph_model(aid, res='2k'):
    f = ph_files(aid)['blend']
    r = res if res in f else sorted(f.keys())[0]
    b = f[r]['blend']
    base = os.path.join(CACHE, aid, r)
    blend = fetch(b['url'], os.path.join(base, os.path.basename(b['url'])))
    for rel, inc in b.get('include', {}).items():
        fetch(inc['url'], os.path.join(base, rel))
    return blend

def ph_tex(aid, res='2k'):
    f = ph_files(aid); out = {}
    for key, name in [('Diffuse', 'diff'), ('nor_gl', 'nor'), ('Rough', 'rough'), ('Displacement', 'disp')]:
        if key in f and res in f[key]:
            fm = 'jpg' if 'jpg' in f[key][res] else list(f[key][res].keys())[0]
            u = f[key][res][fm]['url']
            out[name] = fetch(u, os.path.join(CACHE, aid, res, os.path.basename(u)))
    return out

def ph_hdri(aid, res='2k'):
    u = ph_files(aid)['hdri'][res]['hdr']['url']
    return fetch(u, os.path.join(CACHE, aid, os.path.basename(u)))

# ---------- reset ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = CFG.get('samples', 96)
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 8
scene.view_settings.view_transform = 'AgX'
try: scene.view_settings.look = CFG.get('look', 'AgX - Medium High Contrast')
except Exception: pass
scene.render.film_transparent = False
vl = scene.view_layers[0]
vl.use_pass_object_index = True

inventory = {}

def collect_new(before):
    return [o for o in bpy.data.objects if o.name not in before]

def bbox(objs):
    pts = []
    for o in objs:
        if o.type != 'MESH': continue
        pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx

def place_asset(spec):
    aid = spec['asset']
    before = set(o.name for o in bpy.data.objects)
    objs = []
    try:
        path = ph_model(aid)
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = src.objects
        for o in dst.objects:
            if o is None: continue
            scene.collection.objects.link(o); objs.append(o)
    except Exception as e:
        print('blend failed, trying gltf', aid, e)
        f = ph_files(aid)['gltf']; r = '2k' if '2k' in f else sorted(f)[0]; g = f[r]['gltf']
        base = os.path.join(CACHE, aid, 'gltf' + r)
        gp = fetch(g['url'], os.path.join(base, os.path.basename(g['url'])))
        for rel, inc in g.get('include', {}).items(): fetch(inc['url'], os.path.join(base, rel))
        bpy.ops.import_scene.gltf(filepath=gp)
        objs = [o for o in bpy.data.objects if o.name not in before]
    inventory[aid] = [{'name': o.name, 'type': o.type, 'dims': list(o.dimensions)} for o in objs]
    keep = spec.get('only')
    if keep:
        for o in list(objs):
            if o.type == 'MESH' and not any(k.lower() in o.name.lower() for k in keep):
                bpy.data.objects.remove(o, do_unlink=True); objs.remove(o)
    for o in [o for o in objs if o.type in ('LIGHT', 'CAMERA')]:
        bpy.data.objects.remove(o, do_unlink=True); objs.remove(o)
    bpy.context.view_layer.update()
    if spec.get('stack'):
        meshes = [o for o in objs if o.type == 'MESH']
        for o in meshes:
            o.parent = None
        for o, (dx, dy, dr) in zip(meshes, spec['stack']):
            mn, mx = bbox([o]); c = (mn + mx) / 2
            o.location -= Vector((c.x, c.y, 0))
            bpy.context.view_layer.update()
            o.matrix_world = mathutils.Matrix.Translation(Vector((dx, dy, 0))) @ mathutils.Matrix.Rotation(math.radians(dr), 4, 'Z') @ o.matrix_world
            o.location.z += 0.0004 * meshes.index(o)
        bpy.context.view_layer.update()
    root = bpy.data.objects.new('ROOT_' + spec['id'], None); scene.collection.objects.link(root)
    mn, mx = bbox(objs)
    c = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
    for o in objs:
        if o.parent is None or o.parent not in objs:
            o.matrix_world = mathutils.Matrix.Translation(-c) @ o.matrix_world
            o.parent = root
    root.scale = (spec.get('scale', 1),) * 3
    root.rotation_euler = (math.radians(spec.get('rx', 0)), math.radians(spec.get('ry', 0)), math.radians(spec.get('rot', 0)))
    root.location = (spec['x'], spec['y'], spec.get('z', 0))
    for o in objs:
        o.pass_index = spec.get('index', 0)
        if spec.get('shadow_only'):
            o.visible_camera = False; o.visible_glossy = False
    return objs

def mat_principled(name, color=(0.8, 0.8, 0.8, 1), rough=0.5, **kw):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = color
    b.inputs['Roughness'].default_value = rough
    for k, v in kw.items():
        if k in b.inputs: b.inputs[k].default_value = v
    return m, b

def lathe(name, profile, seg=96):
    bm = bmesh.new()
    verts = [bm.verts.new((r, 0, z)) for r, z in profile]
    edges = [bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)]
    bmesh.ops.spin(bm, geom=verts + edges, cent=(0, 0, 0), axis=(0, 0, 1), angle=math.radians(360), steps=seg, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); scene.collection.objects.link(o)
    for p in me.polygons: p.use_smooth = True
    return o

def matcha_cup(spec):
    s = spec.get('scale', 1)
    glaze, gb = mat_principled('glaze', (0.93, 0.90, 0.84, 1), 0.18, **{'Coat Weight': 0.6, 'Coat Roughness': 0.08})
    nt = glaze.node_tree
    noise = nt.nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 260; noise.inputs['Detail'].default_value = 2
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].position = 0.72; ramp.color_ramp.elements[0].color = (0.93, 0.90, 0.84, 1); ramp.color_ramp.elements[1].position = 0.75; ramp.color_ramp.elements[1].color = (0.35, 0.30, 0.26, 1)
    nt.links.new(noise.outputs['Fac'], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], gb.inputs['Base Color'])
    # cup (outer up, rim, inner down)
    outer = [(0.030, 0.0), (0.034, 0.004), (0.043, 0.02), (0.048, 0.045), (0.050, 0.070)]
    inner = [(0.0465, 0.070), (0.0445, 0.045), (0.039, 0.02), (0.028, 0.010), (0.0, 0.009)]
    prof = [(0.0, 0.0)] + outer + [(0.0485, 0.0712)] + inner
    cup = lathe('matcha_cup', prof); cup.data.materials.append(glaze)
    sub = cup.modifiers.new('sub', 'SUBSURF'); sub.levels = 2; sub.render_levels = 2
    # saucer
    sprof = [(0.0, 0.0), (0.05, 0.0), (0.075, 0.004), (0.082, 0.010), (0.079, 0.0115), (0.07, 0.007), (0.045, 0.004), (0.0, 0.004)]
    sau = lathe('matcha_saucer', sprof); sau.data.materials.append(glaze)
    sub = sau.modifiers.new('sub', 'SUBSURF'); sub.levels = 2; sub.render_levels = 2
    cup.location.z = 0.0045
    # latte surface
    bpy.ops.mesh.primitive_circle_add(vertices=96, radius=0.0455, fill_type='NGON', location=(0, 0, 0.0045 + 0.063))
    liq = bpy.context.object; liq.name = 'matcha_liquid'
    lm, lb = mat_principled('matcha', (0.32, 0.45, 0.12, 1), 0.35, **{'Subsurface Weight': 0.3})
    nt = lm.node_tree
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping')
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    # latte art: radial gradient rings warped by noise (rosetta-ish)
    wave = nt.nodes.new('ShaderNodeTexNoise'); wave.inputs['Scale'].default_value = 40; wave.inputs['Detail'].default_value = 3
    nt.links.new(mp.outputs['Vector'], wave.inputs['Vector'])
    grad = nt.nodes.new('ShaderNodeTexGradient'); grad.gradient_type = 'SPHERICAL'
    mp2 = nt.nodes.new('ShaderNodeMapping'); mp2.inputs['Scale'].default_value = (22, 22, 22)
    nt.links.new(tc.outputs['Object'], mp2.inputs['Vector']); nt.links.new(mp2.outputs['Vector'], grad.inputs['Vector'])
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'
    nt.links.new(wave.outputs['Fac'], mul.inputs[0]); nt.links.new(grad.outputs['Fac'], mul.inputs[1])
    r2 = nt.nodes.new('ShaderNodeValToRGB'); r2.color_ramp.elements[0].position = 0.0; r2.color_ramp.elements[0].color = (0.25, 0.38, 0.08, 1); r2.color_ramp.elements[1].position = 0.55; r2.color_ramp.elements[1].color = (0.62, 0.72, 0.38, 1)
    nt.links.new(mul.outputs['Value'], r2.inputs['Fac']); nt.links.new(r2.outputs['Color'], lb.inputs['Base Color'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.08
    n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 900
    nt.links.new(n2.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], lb.inputs['Normal'])
    liq.data.materials.append(lm)
    root = bpy.data.objects.new('ROOT_' + spec['id'], None); scene.collection.objects.link(root)
    for o in (cup, sau, liq): o.parent = root; o.pass_index = spec.get('index', 0)
    root.scale = (s, s, s); root.location = (spec['x'], spec['y'], 0); root.rotation_euler.z = math.radians(spec.get('rot', 0))
    return [cup, sau, liq]

def paper_card(spec):
    w, h = spec.get('w', 0.11), spec.get('h', 0.16)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(spec['x'], spec['y'], spec.get('z', 0.0006)))
    o = bpy.context.object; o.name = spec['id']; o.scale = (w, h, 1); o.rotation_euler.z = math.radians(spec.get('rot', 0))
    bpy.ops.object.transform_apply(scale=True)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.subdivide(number_cuts=24); bpy.ops.object.mode_set(mode='OBJECT')
    sol = o.modifiers.new('sol', 'SOLIDIFY'); sol.thickness = 0.0004
    m, b = mat_principled('paper_' + spec['id'], tuple(spec.get('color', (0.93, 0.91, 0.86, 1))), 0.85, **{'Sheen Weight': 0.3})
    nt = m.node_tree
    n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 1500; n.inputs['Detail'].default_value = 6
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.12
    nt.links.new(n.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    if spec.get('tex'):
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(os.path.abspath(spec['tex']))
        nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    if spec.get('curl'):
        bd = o.modifiers.new('curl', 'SIMPLE_DEFORM'); bd.deform_method = 'BEND'; bd.angle = math.radians(spec['curl']); bd.deform_axis = 'X'
        o.modifiers.move(1, 0) if len(o.modifiers) > 1 else None
    o.data.materials.append(m); o.pass_index = spec.get('index', 0)
    return [o]

# ---------- table ----------
tw, th = CFG['table']
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0)); table = bpy.context.object
table.scale = (tw, th, 1); bpy.ops.object.transform_apply(scale=True)
tm = bpy.data.materials.new('cloth'); tm.use_nodes = True; nt = tm.node_tree; b = nt.nodes['Principled BSDF']
tx = ph_tex(CFG.get('cloth', 'gingham_check'))
tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (CFG.get('cloth_scale', 3),) * 3
mp.inputs['Rotation'].default_value = (0, 0, math.radians(CFG.get('cloth_rot', 0)))
nt.links.new(tc.outputs['Generated'], mp.inputs['Vector'])
def img(path, non_color=False):
    n = nt.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(path)
    if non_color: n.image.colorspace_settings.name = 'Non-Color'
    nt.links.new(mp.outputs['Vector'], n.inputs['Vector']); return n
# aspect-correct mapping
mp.inputs['Scale'].default_value = (CFG.get('cloth_scale', 3) * tw / max(tw, th), CFG.get('cloth_scale', 3) * th / max(tw, th), 1)
if 'diff' in tx:
    d = img(tx['diff'])
    if CFG.get('cloth_tint'):
        bw = nt.nodes.new('ShaderNodeRGBToBW'); nt.links.new(d.outputs['Color'], bw.inputs['Color'])
        rp = nt.nodes.new('ShaderNodeValToRGB')
        lo, hi = CFG['cloth_tint']
        rp.color_ramp.elements[0].color = lo; rp.color_ramp.elements[1].color = hi
        rp.color_ramp.elements[0].position = CFG.get('tint_lo', 0.15); rp.color_ramp.elements[1].position = CFG.get('tint_hi', 0.85)
        nt.links.new(bw.outputs['Val'], rp.inputs['Fac']); nt.links.new(rp.outputs['Color'], b.inputs['Base Color'])
    else:
        nt.links.new(d.outputs['Color'], b.inputs['Base Color'])
if 'rough' in tx: nt.links.new(img(tx['rough'], True).outputs['Color'], b.inputs['Roughness'])
if 'nor' in tx:
    nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = CFG.get('cloth_normal', 1.0)
    nt.links.new(img(tx['nor'], True).outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
b.inputs['Sheen Weight'].default_value = 0.4
table.data.materials.append(tm)

# ---------- objects ----------
groups = {}
for spec in CFG['objects']:
    kind = spec.get('kind', 'asset')
    try:
        if kind == 'asset': objs = place_asset(spec)
        elif kind == 'matcha': objs = matcha_cup(spec)
        elif kind == 'card': objs = paper_card(spec)
        groups[spec['id']] = spec.get('index', 0)
    except Exception as e:
        print('FAILED', spec['id'], e)

# ---------- light ----------
world = bpy.data.worlds.new('w'); scene.world = world; world.use_nodes = True
env = world.node_tree.nodes.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(ph_hdri(CFG.get('hdri', 'comfy_cafe')))
bg = world.node_tree.nodes['Background']; bg.inputs['Strength'].default_value = CFG.get('hdri_strength', 0.6)
world.node_tree.links.new(env.outputs['Color'], bg.inputs['Color'])
sun_cfg = CFG.get('sun', {})
bpy.ops.object.light_add(type='SUN'); sun = bpy.context.object
sun.data.energy = sun_cfg.get('energy', 4.5); sun.data.angle = math.radians(sun_cfg.get('angle', 1.2))
sun.data.color = tuple(sun_cfg.get('color', (1.0, 0.86, 0.68)))
sun.rotation_euler = (math.radians(sun_cfg.get('tilt', 38)), 0, math.radians(sun_cfg.get('azim', -55)))
# window gobo (frame + mullions) to throw window-light shadows across the table
g = CFG.get('gobo')
if g:
    d = sun.rotation_euler.to_matrix() @ Vector((0, 0, 1))
    center = Vector((g.get('cx', 0), g.get('cy', 0), 0)) + d * g.get('dist', 1.2)
    gob = bpy.data.objects.new('gobo', None); scene.collection.objects.link(gob)
    gob.location = center; gob.rotation_euler = sun.rotation_euler
    W, H, t = g.get('w', 1.6), g.get('h', 1.2), g.get('bar', 0.035)
    bars = [(0, 0, t, H), (0, 0, W, t)] + [(x, 0, t, H) for x in g.get('vx', [-0.45, 0.45])] + [(0, y, W, t) for y in g.get('hy', [-0.35, 0.35])]
    for i, (x, y, w, h) in enumerate(bars):
        bpy.ops.mesh.primitive_cube_add(size=1); bo = bpy.context.object
        bo.scale = (w, h, 0.01); bo.location = (x, y, 0); bo.parent = gob
        bo.visible_camera = False; bo.visible_glossy = False; bo.visible_diffuse = False
    for o in g.get('leaves', []):
        pass

# ---------- camera ----------
cam = CFG['camera']
bpy.ops.object.camera_add(location=(cam.get('x', 0), cam.get('y', 0), cam['z']))
c = bpy.context.object; c.rotation_euler = (math.radians(cam.get('tilt', 0)), 0, 0)
c.data.lens = cam.get('lens', 50); scene.camera = c
c.data.dof.use_dof = cam.get('dof', False)
if c.data.dof.use_dof:
    c.data.dof.focus_distance = cam['z']; c.data.dof.aperture_fstop = cam.get('fstop', 5.6)
scene.render.resolution_x, scene.render.resolution_y = CFG['res']
scene.render.resolution_percentage = CFG.get('pct', 100)

# ---------- compositor masks ----------
scene.use_nodes = True
ct = scene.node_tree
for n in list(ct.nodes): ct.nodes.remove(n)
rl = ct.nodes.new('CompositorNodeRLayers')
comp = ct.nodes.new('CompositorNodeComposite'); ct.links.new(rl.outputs['Image'], comp.inputs['Image'])
fo = ct.nodes.new('CompositorNodeOutputFile'); fo.base_path = os.path.join(OUT, 'masks')
fo.format.file_format = 'PNG'; fo.format.color_mode = 'BW'
fo.file_slots.clear()
for gid, idx in groups.items():
    if not idx: continue
    m = ct.nodes.new('CompositorNodeIDMask'); m.index = idx; m.use_antialiasing = True
    ct.links.new(rl.outputs['IndexOB'], m.inputs['ID value'])
    fo.file_slots.new(gid + '_'); ct.links.new(m.outputs['Alpha'], fo.inputs[gid + '_'])

scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = os.path.join(OUT, CFG.get('name', 'scene') + '.png')
json.dump(inventory, open(os.path.join(OUT, 'inventory.json'), 'w'), indent=1)
bpy.ops.render.render(write_still=True)
print('DONE')
