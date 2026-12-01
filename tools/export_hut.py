# Reads the shark hut (never saves it), bakes the procedural paint, writes hut.glb and hut.json
# Leaves out the optional lagoon, sky, lights and cameras (collections 90-92).
# Extends stilts and jetty piles below the waterline so storm troughs never show their ends.
import bpy, json, os, mathutils
out_dir = os.path.dirname(os.path.abspath(__file__))
sc = bpy.context.scene
WATER = 0.1          # lagoon level in the file
DEEP = -7.0          # new bottom of the piles

def in_optional(o): return any(c.name.startswith('9') for c in o.users_collection)

# 1. sink the piles (edits only the in-memory copy)
done = set()
for o in sc.objects:
    if o.type == 'MESH' and o.name.startswith(('Stilt | coral timber pile', 'Jetty | supporting pile')) and o.data.name not in done:
        done.add(o.data.name)
        mw, inv = o.matrix_world, o.matrix_world.inverted()
        for v in o.data.vertices:
            w = mw @ v.co
            if w.z < WATER: v.co = inv @ mathutils.Vector((w.x, w.y, DEEP))

# 2. bake every visible part into world-space meshes, keeping object coordinates for the paint
keep, made, posts = [], [], []
dg = bpy.context.evaluated_depsgraph_get()
for o in list(sc.objects):
    if o.type not in {'MESH','CURVE','FONT','SURFACE'} or o.hide_render or in_optional(o): continue
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    if not me.polygons: continue
    me.attributes.new('objco', 'FLOAT_VECTOR', 'POINT')
    co = [0.0]*(len(me.vertices)*3); me.vertices.foreach_get('co', co); me.attributes['objco'].data.foreach_set('vector', co)
    me.transform(o.matrix_world)
    if o.matrix_world.determinant() < 0: me.flip_normals()
    if o.name.startswith(('Stilt | coral timber pile', 'Jetty | supporting pile')):
        xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]
        posts.append([round((min(xs)+max(xs))/2,3), round((min(ys)+max(ys))/2,3), round(max(max(xs)-min(xs), max(ys)-min(ys))/2,3)])
    mats = [s.material for s in o.material_slots]; face_mat = [f.material_index for f in me.polygons]
    fallback = next(m for m in bpy.data.materials if m.name.startswith('Details | warm brown'))
    me.materials.clear()
    for m in mats: me.materials.append(m or fallback)
    me.polygons.foreach_set('material_index', face_mat)
    while me.uv_layers: me.uv_layers.remove(me.uv_layers[0])
    made.append((o.name, me, mats[0].name if mats and mats[0] else fallback.name))

allv = [v.co for _, me, _ in made for v in me.vertices]
lo = [min(v[k] for v in allv) for k in range(3)]; hi = [max(v[k] for v in allv) for k in range(3)]
hut = [me for n, me, _ in made if n.startswith(('Hut |', 'Floor', 'Stilt |'))] or [me for _, me, _ in made]
info = {'water': WATER, 'bbox': [lo, hi], 'posts': posts}
json.dump(info, open(os.path.join(out_dir, 'hut.json'), 'w'))
print('INFO', json.dumps(info))

for o in list(sc.objects): bpy.data.objects.remove(o)
groups = {}
for name, me, key in made:
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); groups.setdefault(key, []).append(ob)

def join(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1: bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active; ob.name = name; return ob
joined = {k: join(v, k) for k, v in groups.items()}

# rope is the heaviest part by far; thin it
for k, ob in joined.items():
    if k.startswith('Rope |'):
        before = len(ob.data.polygons)
        d = ob.modifiers.new('thin', 'DECIMATE'); d.ratio = 0.3
        bpy.context.view_layer.objects.active = ob; bpy.ops.object.modifier_apply(modifier='thin')
        print('ROPE', before, '->', len(ob.data.polygons))

for m in bpy.data.materials:
    if not m.use_nodes: continue
    nt = m.node_tree
    for link in [l for l in nt.links if l.from_node.type=='TEX_COORD' and l.from_socket.name=='Object']:
        a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'objco'
        to = link.to_socket; nt.links.remove(link); nt.links.new(a.outputs['Vector'], to)

sc.render.engine = 'CYCLES'; sc.cycles.samples = 4
sc.render.bake.margin = 8; sc.render.bake.use_selected_to_active = False
BIG = ('Hut | chalky', 'Hut | salmon', 'Hut | faded coral', 'Dock |')

for key, ob in joined.items():
    procedural = [s.material for s in ob.material_slots if s.material and s.material.use_nodes and any(n.type=='TEX_NOISE' for n in s.material.node_tree.nodes)]
    if not procedural: continue
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    ob.data.uv_layers.new(name='UVMap')
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.003)
    bpy.ops.object.mode_set(mode='OBJECT')
    size = 2048 if key.startswith(BIG) else 1024
    mats = [s.material for s in ob.material_slots]
    images = {}
    for kind in ('color','rough','normal'):
        img = bpy.data.images.new(f'{len(bpy.data.images)}_{kind}', size, size, alpha=False)
        if kind != 'color': img.colorspace_settings.name = 'Non-Color'
        images[kind] = img
    def target(img):
        for m in mats:
            nt = m.node_tree
            t = nt.nodes.get('bake_target') or nt.nodes.new('ShaderNodeTexImage')
            t.name = 'bake_target'; t.image = img
            for n in nt.nodes: n.select = False
            t.select = True; nt.nodes.active = t
    target(images['normal']); bpy.ops.object.bake(type='NORMAL')
    for kind, socket in (('color','Base Color'), ('rough','Roughness')):
        undo = []
        for m in mats:
            nt = m.node_tree
            p = next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
            o_ = next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output)
            e = nt.nodes.new('ShaderNodeEmission'); s = p.inputs[socket]
            if s.is_linked: nt.links.new(s.links[0].from_socket, e.inputs['Color'])
            else:
                v = s.default_value
                e.inputs['Color'].default_value = tuple(v) if hasattr(v,'__len__') else (v,v,v,1)
            nt.links.new(e.outputs[0], o_.inputs['Surface']); undo.append((nt,p,o_,e))
        target(images[kind]); bpy.ops.object.bake(type='EMIT')
        for nt,p,o_,e in undo: nt.links.new(p.outputs[0], o_.inputs['Surface']); nt.nodes.remove(e)
    for i, m in enumerate(mats):
        metal = next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED').inputs['Metallic'].default_value
        new = bpy.data.materials.new(m.name + ' (baked)'); new.use_nodes = True
        nt = new.node_tree; p = next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
        p.inputs['Metallic'].default_value = metal
        def tex(kind):
            t = nt.nodes.new('ShaderNodeTexImage'); t.image = images[kind]; return t
        nt.links.new(tex('color').outputs['Color'], p.inputs['Base Color'])
        nt.links.new(tex('rough').outputs['Color'], p.inputs['Roughness'])
        nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tex('normal').outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], p.inputs['Normal'])
        ob.material_slots[i].material = new
    print('BAKED', key, size, flush=True)

for ob in joined.values():
    if 'objco' in ob.data.attributes: ob.data.attributes.remove(ob.data.attributes['objco'])
for m in bpy.data.materials:                      # window glass: solid pale glow instead of see-through
    if m.name.startswith('Hut | seafoam window glass') and m.use_nodes:
        p = next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        p.inputs['Transmission Weight'].default_value = 0.0

print('TRIS', sum(len(p.vertices)-2 for ob in joined.values() for p in ob.data.polygons))
bpy.ops.export_scene.gltf(filepath=os.path.join(out_dir,'hut.glb'), export_format='GLB',
    export_image_format='JPEG', export_jpeg_quality=86, export_yup=True, export_apply=False,
    export_cameras=False, export_lights=False, export_animations=False)
print('DONE', os.path.getsize(os.path.join(out_dir,'hut.glb')))
