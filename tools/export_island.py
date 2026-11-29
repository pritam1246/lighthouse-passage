# Reads the lighthouse file (never saves it), adds weathering layers and a sea base, bakes, exports
import bpy, bmesh, json, os, math, random, mathutils
from mathutils import Vector, noise
random.seed(11)
here = os.path.dirname(os.path.abspath(__file__))
sc = bpy.context.scene
dg = bpy.context.evaluated_depsgraph_get()
root = bpy.data.objects.get('LIGHTHOUSE_ISLAND_ROOT')

def under_root(o):
    while o:
        if o == root: return True
        o = o.parent
    return False

skip_cols = ('90', '91', '92')
parts = []
for o in list(sc.objects):
    if o.type not in {'MESH','CURVE','FONT'} or o.hide_render: continue
    if any(c.name.startswith(skip_cols) for c in o.users_collection): continue
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    if not me.polygons: continue
    me.attributes.new('objco','FLOAT_VECTOR','POINT'); a = me.attributes['objco']
    co = [0.0]*(len(me.vertices)*3); me.vertices.foreach_get('co', co); a.data.foreach_set('vector', co)
    me.transform(o.matrix_world)
    if o.matrix_world.determinant() < 0: me.flip_normals()
    mats = [s.material for s in o.material_slots]; face_mat = [f.material_index for f in me.polygons]; me.materials.clear()
    for m in mats: me.materials.append(m or bpy.data.materials['Island | fractured cliff stone'])
    me.polygons.foreach_set('material_index', face_mat)        # clearing the slots had reset these
    while me.uv_layers: me.uv_layers.remove(me.uv_layers[0])
    parts.append((o.name, me))
print('PARTS', len(parts))

# ---------- shoreline: radius of the cliffs in 64 directions ----------
cliff = next(me for n,me in parts if n.startswith('Island | fractured cliff walls'))
cx = (min(v.co.x for v in cliff.vertices)+max(v.co.x for v in cliff.vertices))/2
cy = (min(v.co.y for v in cliff.vertices)+max(v.co.y for v in cliff.vertices))/2
N = 64; radius = [0.0]*N
for v in cliff.vertices:
    i = int((math.atan2(v.co.y-cy, v.co.x-cx)/(2*math.pi))%1*N); radius[i] = max(radius[i], math.hypot(v.co.x-cx, v.co.y-cy))
for _ in range(3):
    radius = [r if r > 1 else max(radius[(i-1)%N], radius[(i+1)%N]) for i,r in enumerate(radius)]
radius = [max(r, (radius[(i-1)%N]+r+radius[(i+1)%N])/3) for i,r in enumerate(radius)]
stone = bpy.data.materials['Island | fractured cliff stone']

# give the flat cliff walls ledges and gullies, leaving the top edge where the turf meets it
bm = bmesh.new(); bm.from_mesh(cliff)
bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=4, use_grid_fill=True)
bm.normal_update()
tops = {}
for v in bm.verts:
    k = int((math.atan2(v.co.y-cy, v.co.x-cx)/(2*math.pi))%1*96); tops[k] = max(tops.get(k,-9), v.co.z)
for v in bm.verts:
    k = int((math.atan2(v.co.y-cy, v.co.x-cx)/(2*math.pi))%1*96)
    weight = min(1.0, max(0.0, (tops[k]-v.co.z-0.25)/1.3))
    out = Vector((v.co.x-cx, v.co.y-cy, 0)); 
    if out.length < 1e-3: continue
    out.normalize()
    q = Vector((v.co.x*0.75, v.co.y*0.75, v.co.z*1.5))
    shift = 0.75*noise.fractal(q*0.7, 1, 2, 4) + 0.28*noise.noise(Vector((v.co.x*0.4, v.co.y*0.4, v.co.z*3.4)))
    v.co += out*shift*weight
bm.to_mesh(cliff); bm.free(); cliff.update()

def add_mesh(name, verts, faces, mat):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update(); me.materials.append(mat)
    me.attributes.new('objco','FLOAT_VECTOR','POINT'); a = me.attributes['objco']
    a.data.foreach_set('vector', [c for v in verts for c in v])
    parts.append((name, me))

# rocky base reaching down into the sea
M, rows = 160, 26
verts, faces = [], []
for j in range(rows+1):
    t = j/rows; z = 0.9 - 12.0*t
    for i in range(M):
        a = i/M*2*math.pi; f = (i/M*N); k = int(f); r = radius[k%N]*(1-(f-k)) + radius[(k+1)%N]*(f-k)
        p = Vector((math.cos(a)*r, math.sin(a)*r, z))
        bulge = 0.96 + 0.30*min(1, t*1.6) + 0.12*noise.fractal(p*0.28, 1, 2, 4) + 0.05*noise.fractal(p*1.4, 1, 2, 3)
        ledge = 0.04*math.sin(z*3.1 + noise.noise(p*0.5)*3)
        rr = r*(bulge+ledge) - (0.35 if j==0 else 0)
        verts.append((cx+math.cos(a)*rr, cy+math.sin(a)*rr, z + 0.25*noise.noise(p*0.9)))
for j in range(rows):
    for i in range(M):
        a, b = j*M+i, j*M+(i+1)%M
        faces.append((a, a+M, b+M, b))
add_mesh('Island | sea base', verts, faces, stone)

# boulders at the waterline
def boulder(pos, size, seed):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1)
    sx, sy, sz = [size*random.uniform(.7,1.35) for _ in range(3)]
    for v in bm.verts:
        n = 1 + 0.42*noise.noise(v.co*1.3+Vector((seed,0,0))) + 0.16*noise.noise(v.co*3.7+Vector((0,seed,0)))
        v.co = Vector((v.co.x*sx*n, v.co.y*sy*n, v.co.z*sz*.72*n)) + pos
    verts = [tuple(v.co) for v in bm.verts]; faces = [[v.index for v in f.verts] for f in bm.faces]; bm.free()
    add_mesh('Island | shore rock', verts, faces, stone)
for n in range(46):
    i = random.randrange(N); a = (i+random.random())/N*2*math.pi; r = radius[i]*random.uniform(1.02,1.38)
    boulder(Vector((cx+math.cos(a)*r, cy+math.sin(a)*r, random.uniform(-1.5,.1))), random.uniform(.45,1.5), n*3.1)

for o in list(sc.objects): bpy.data.objects.remove(o)

# ---------- extra texture layers ----------
def tune(mat, kind):
    nt = mat.node_tree; L = nt.links.new; new = nt.nodes.new
    p = next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    for link in [l for l in nt.links if l.from_node.type=='TEX_COORD' and l.from_socket.name=='Object']:
        a = new('ShaderNodeAttribute'); a.attribute_name='objco'; to = link.to_socket; nt.links.remove(link); L(a.outputs['Vector'], to)
    pos = new('ShaderNodeNewGeometry').outputs['Position']
    def vec(scale):
        m = new('ShaderNodeMapping'); m.inputs['Scale'].default_value = scale; L(pos, m.inputs['Vector']); return m.outputs[0]
    def noise_(scale, detail=6, stretch=(1,1,1), rough=.62):
        n = new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough; L(vec(stretch), n.inputs['Vector']); return n.outputs['Fac']
    def ramp(src, a, b):
        m = new('ShaderNodeMapRange'); m.clamp = True; m.inputs['From Min'].default_value = a; m.inputs['From Max'].default_value = b
        L(src, m.inputs['Value']); return m.outputs['Result']
    def voro(scale, stretch=(1,1,1), feature='DISTANCE_TO_EDGE'):
        n = new('ShaderNodeTexVoronoi'); n.feature = feature; n.inputs['Scale'].default_value = scale
        L(vec(stretch), n.inputs['Vector']); return n.outputs['Distance']
    s = p.inputs['Base Color']
    if s.is_linked: col = [s.links[0].from_socket]
    else:
        rgb = new('ShaderNodeRGB'); rgb.outputs[0].default_value = s.default_value; col = [rgb.outputs[0]]
    def layer(mask, colour, amount=1.0, mode='MIX'):
        m = new('ShaderNodeMixRGB'); m.blend_type = mode; m.inputs['Color2'].default_value = (*colour,1)
        k = new('ShaderNodeMath'); k.operation='MULTIPLY'; k.inputs[1].default_value = amount; L(mask, k.inputs[0])
        L(k.outputs[0], m.inputs['Fac']); L(col[0], m.inputs['Color1']); col[0] = m.outputs[0]
    def bump(height, strength, distance):
        b = new('ShaderNodeBump'); b.inputs['Strength'].default_value = strength; b.inputs['Distance'].default_value = distance
        L(height, b.inputs['Height'])
        n = p.inputs['Normal']
        if n.is_linked: L(n.links[0].from_socket, b.inputs['Normal'])
        L(b.outputs['Normal'], n)
    if kind == 'rock':
        strata = noise_(1.0, 5, (0.5,0.5,4.5))
        layer(ramp(strata,.50,.66), (.36,.30,.23), .75)
        layer(ramp(strata,.48,.34), (.035,.032,.030), .8)
        warp = new('ShaderNodeTexNoise'); warp.inputs['Scale'].default_value = 1.3; warp.inputs['Detail'].default_value = 6; L(pos, warp.inputs['Vector'])
        off = new('ShaderNodeVectorMath'); off.operation='SCALE'; off.inputs['Scale'].default_value = 2.6; L(warp.outputs['Color'], off.inputs[0])
        bent = new('ShaderNodeVectorMath'); bent.operation='ADD'; L(pos, bent.inputs[0]); L(off.outputs[0], bent.inputs[1])
        squash = new('ShaderNodeMapping'); squash.inputs['Scale'].default_value = (1.0,1.0,0.32); L(bent.outputs[0], squash.inputs['Vector'])
        vn = new('ShaderNodeTexVoronoi'); vn.feature='DISTANCE_TO_EDGE'; vn.inputs['Scale'].default_value = 0.8; L(squash.outputs[0], vn.inputs['Vector'])
        cracks = vn.outputs['Distance']
        some = new('ShaderNodeMath'); some.operation='MULTIPLY'; L(ramp(cracks,.035,.0), some.inputs[0]); L(ramp(noise_(.75),.44,.62), some.inputs[1])
        layer(some.outputs[0], (.006,.005,.004), .75)
        layer(ramp(noise_(1.7),.56,.68), (.30,.30,.17), .7)       # lichen
        layer(ramp(noise_(.55),.55,.70), (.045,.065,.022), .65)   # moss
        layer(ramp(noise_(11.0,3),.45,.75), (.02,.018,.015), .4)
        bump(ramp(cracks,.0,.09), .35, .10); bump(noise_(1.3,8), .8, .32); bump(noise_(4.5,6), .6, .10)
    elif kind == 'plaster':
        streak = noise_(1.0, 5, (5.5,5.5,0.35)); layer(ramp(streak,.52,.72), (.12,.09,.055), .6)
        layer(ramp(noise_(1.1),.50,.72), (.20,.16,.10), .4)
        cr = voro(1.6, (1,1,.8)); mask = new('ShaderNodeMath'); mask.operation='MULTIPLY'
        L(ramp(cr,.025,.0), mask.inputs[0]); L(ramp(noise_(.9),.48,.62), mask.inputs[1]); layer(mask.outputs[0], (.04,.03,.022), .9)
        layer(ramp(noise_(3.4,8),.62,.70), (.10,.085,.07), .65)    # flaked patches
        bump(noise_(7.0,6), .5, .05); bump(noise_(24.0,3), .35, .012)
    elif kind == 'redmetal':
        layer(ramp(noise_(4.2,9,(1,1,1),.7),.60,.66), (.07,.025,.010), .95)  # chips down to rust
        layer(ramp(noise_(1.0,5,(6,6,.4)),.55,.75), (.10,.035,.015), .55)    # rust runs
        layer(ramp(noise_(.8),.50,.72), (.42,.13,.09), .45)                  # sun fading
        bump(noise_(9.0,5), .4, .03)
    elif kind == 'turf':
        layer(ramp(noise_(.42,6),.48,.66), (.17,.13,.035), .7)
        layer(ramp(noise_(1.1,6),.56,.70), (.060,.040,.020), .8)
        layer(ramp(noise_(7.0,4),.46,.74), (.015,.030,.006), .65)
        bump(noise_(6.0,6), .8, .10)
    elif kind == 'path':
        cell = voro(6.5, (1,1,1), 'F1'); layer(ramp(cell,.30,.62), (.075,.050,.030), .75)
        layer(ramp(cell,.26,.05), (.42,.36,.27), .45)
        layer(ramp(noise_(.8),.50,.70), (.09,.065,.035), .55)
        bump(ramp(cell,.6,.1), .9, .05)
    elif kind == 'wood':
        grain = noise_(1.0, 7, (16,16,1.3)); layer(ramp(grain,.44,.62), (.035,.018,.008), .75)
        layer(ramp(noise_(1.6,5),.56,.70), (.20,.18,.14), .5)
        bump(grain, .6, .03)
    L(col[0], p.inputs['Base Color'])
    if kind in ('rock','plaster','turf','path','wood'): p.inputs['Metallic'].default_value = 0

KIND = {'Island | fractured cliff stone':'rock', 'Beacon | foundation stones':'rock',
        'Beacon | ivory plaster':'plaster', 'Beacon | aged red plaster':'plaster',
        'Beacon | red roof metal':'redmetal', 'Beacon | red balcony iron':'redmetal', 'Beacon | dark roof repairs':'redmetal',
        'Cottage | faded red pennant':'redmetal', 'Island | moss and turf':'turf', 'Island | gravel path':'path',
        'Island | fence oak':'wood', 'Cottage | sea-green timber':'wood', 'Beacon | bronze fittings':'wood'}
ATLAS = {'Island | fractured cliff stone':'rock', 'Beacon | foundation stones':'stones',
         'Beacon | ivory plaster':'plaster', 'Beacon | aged red plaster':'plaster',
         'Beacon | red roof metal':'red', 'Beacon | red balcony iron':'red', 'Beacon | dark roof repairs':'red', 'Cottage | faded red pennant':'red',
         'Island | moss and turf':'ground', 'Island | gravel path':'ground',
         'Island | fence oak':'wood', 'Cottage | sea-green timber':'wood', 'Beacon | bronze fittings':'wood'}
for name, kind in KIND.items(): tune(bpy.data.materials[name], kind)

GRASS = [(.085,.115,.030),(.135,.140,.045),(.180,.170,.065),(.055,.095,.030)]
for i, c in enumerate(GRASS):
    m = bpy.data.materials['Grass | %d' % i]; nt = m.node_tree
    p = next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    for n in ('Base Color','Normal','Roughness'):
        for l in list(p.inputs[n].links): nt.links.remove(l)
    p.inputs['Base Color'].default_value = (*c,1); p.inputs['Roughness'].default_value = .85; m.use_backface_culling = False

groups = {}
for name, me in parts:
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    first = me.materials[0].name
    key = ATLAS.get(first) or ('grass' if first.startswith('Grass') else 'flat ' + first)
    if first == 'Island | fractured cliff stone' and name.startswith('Island | sea base'): key = 'seabase'
    groups.setdefault(key, []).append(ob)
joined = {}
for key, objs in groups.items():
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1: bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active; ob.name = key.replace(' | ','_').replace(' ','_'); joined[key] = ob

sc.render.engine='CYCLES'; sc.cycles.samples=4; sc.render.bake.margin=8; sc.render.bake.use_selected_to_active=False
SIZES = {'rock':2048,'seabase':2048,'stones':1024,'plaster':2048,'red':2048,'ground':2048,'wood':1024}
baked = {}
for key, size in SIZES.items():
    ob = joined[key]
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active=ob
    ob.data.uv_layers.new(name='UVMap')
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.002)
    bpy.ops.object.mode_set(mode='OBJECT')
    mats = [s.material for s in ob.material_slots]
    images = {}
    for kind in ('color','rough','normal'):
        img = bpy.data.images.new(f'{key}_{kind}', size if kind!='rough' else size//2, size if kind!='rough' else size//2, alpha=False)
        if kind!='color': img.colorspace_settings.name='Non-Color'
        images[kind]=img
    def target(img):
        for m in mats:
            nt=m.node_tree; t=nt.nodes.get('bake_target') or nt.nodes.new('ShaderNodeTexImage'); t.name='bake_target'; t.image=img
            for n in nt.nodes: n.select=False
            t.select=True; nt.nodes.active=t
    target(images['normal']); bpy.ops.object.bake(type='NORMAL')
    for kind, socket in (('color','Base Color'),('rough','Roughness')):
        undo=[]
        for m in mats:
            nt=m.node_tree; p=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
            out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output)
            e=nt.nodes.new('ShaderNodeEmission'); s=p.inputs[socket]
            if s.is_linked: nt.links.new(s.links[0].from_socket, e.inputs['Color'])
            else:
                v=s.default_value; e.inputs['Color'].default_value = tuple(v) if hasattr(v,'__len__') else (v,v,v,1)
            nt.links.new(e.outputs[0], out.inputs['Surface']); undo.append((nt,p,out,e))
        target(images[kind]); bpy.ops.object.bake(type='EMIT')
        for nt,p,out,e in undo: nt.links.new(p.outputs[0], out.inputs['Surface']); nt.nodes.remove(e)
    metal = {'red':.25}.get(key, 0.0)
    new = bpy.data.materials.new(key); new.use_nodes=True; nt=new.node_tree
    p = next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'); p.inputs['Metallic'].default_value=metal
    def tex(kind):
        t=nt.nodes.new('ShaderNodeTexImage'); t.image=images[kind]; return t
    nt.links.new(tex('color').outputs['Color'], p.inputs['Base Color'])
    nt.links.new(tex('rough').outputs['Color'], p.inputs['Roughness'])
    nm=nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tex('normal').outputs['Color'], nm.inputs['Color'])
    nt.links.new(nm.outputs['Normal'], p.inputs['Normal'])
    ob.data.materials.clear(); ob.data.materials.append(new)
    for poly in ob.data.polygons: poly.material_index = 0
    print('BAKED', key, size, flush=True)

for ob in joined.values():
    if 'objco' in ob.data.attributes: ob.data.attributes.remove(ob.data.attributes['objco'])
for m in bpy.data.materials:
    if m.name.startswith('Beacon | optical glass') and m.use_nodes:
        p=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); p.inputs['Transmission Weight'].default_value=0
json.dump({'centre':[cx,cy], 'radius':[round(r,2) for r in radius]}, open(os.path.join(here,'island.json'),'w'))
bpy.ops.export_scene.gltf(filepath=os.path.join(here,'lighthouse.glb'), export_format='GLB', export_image_format='JPEG',
    export_jpeg_quality=86, export_yup=True, export_cameras=False, export_lights=False, export_animations=False)
print('DONE', os.path.getsize(os.path.join(here,'lighthouse.glb')), 'centre', round(cx,2), round(cy,2), 'rmax', max(radius), 'objects', [o.name for o in joined.values()])
