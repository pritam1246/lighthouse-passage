# Reads the tugboat (never saves it), bakes the procedural paint, writes tugboat.glb and hull.json
import bpy, json, sys, os, mathutils
out_dir = os.path.dirname(os.path.abspath(__file__))
sc = bpy.context.scene

keep, made = [], []
dg = bpy.context.evaluated_depsgraph_get()
for o in list(sc.objects):
    if o.type not in {'MESH','CURVE'} or o.hide_render or o.name.startswith('Studio |'):
        continue
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    if not me.polygons: continue
    attr = me.attributes.new('objco', 'FLOAT_VECTOR', 'POINT')      # the paint is mapped in object space
    attr = me.attributes['objco']
    co = [0.0]*(len(me.vertices)*3); me.vertices.foreach_get('co', co); attr.data.foreach_set('vector', co)
    me.transform(o.matrix_world)
    if o.matrix_world.determinant() < 0: me.flip_normals()
    mats = [s.material for s in o.material_slots]; face_mat = [f.material_index for f in me.polygons]
    me.materials.clear()
    for m in mats: me.materials.append(m or bpy.data.materials['Rust | exposed iron'])     # empty slots
    me.polygons.foreach_set('material_index', face_mat)        # clearing the slots had reset these
    while me.uv_layers: me.uv_layers.remove(me.uv_layers[0])
    made.append((o.name, me, mats[0].name if mats and mats[0] else 'none'))

# hull measurements, taken from the shell before merging
shell = next(me for n,me,_ in made if n.startswith('Hull | continuous'))
verts = [v.co.copy() for v in shell.vertices]
xs = [v.x for v in verts]; x0, x1 = min(xs), max(xs)
stations = []
N = 17
for i in range(N):
    x = x0 + (x1-x0)*i/(N-1)
    band = [v for v in verts if abs(v.x-x) <= (x1-x0)/(N-1)*0.75]
    def width_at(z):
        near = [abs(v.y) for v in band if abs(v.z-z) < 0.22]
        return round(max(near),3) if near else 0.0
    stations.append({'x':round(x,3), 'keel':round(min(v.z for v in band),3), 'top':round(max(v.z for v in band),3),
                     'width':round(max(abs(v.y) for v in band),3), 'water':width_at(0.5)})
planks = [me for n,me,_ in made if n.startswith('Deck plank')]
deck = [v.co for me in planks for v in me.vertices]
info = {'x0':x0, 'x1':x1, 'stations':stations,
        'deck':[min(v.x for v in deck), max(v.x for v in deck), min(v.z for v in deck), max(v.z for v in deck)]}
json.dump(info, open(os.path.join(out_dir,'hull.json'),'w'))
print('HULL', json.dumps(info))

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

# point the paint at the stored object coordinates
for m in bpy.data.materials:
    if not m.use_nodes: continue
    nt = m.node_tree
    for link in [l for l in nt.links if l.from_node.type=='TEX_COORD' and l.from_socket.name=='Object']:
        a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'objco'
        to = link.to_socket; nt.links.remove(link); nt.links.new(a.outputs['Vector'], to)

sc.render.engine = 'CYCLES'; sc.cycles.samples = 4
sc.render.bake.margin = 8; sc.render.bake.use_selected_to_active = False
BIG = ('Hull |','Cabin |','Deck |','Door and','Iron |','Roof |')

for key, ob in joined.items():
    procedural = [s.material for s in ob.material_slots if s.material and any(n.type=='TEX_NOISE' for n in s.material.node_tree.nodes)]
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
    # normals with the real shader, colour and roughness routed through emission so metal does not darken them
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
    # replace each procedural material with a plain textured one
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
for m in bpy.data.materials:                      # glass: glow instead of see-through
    if m.name.startswith('Wheelhouse | amber'):
        p = next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        p.inputs['Transmission Weight'].default_value = 0.0

bpy.ops.export_scene.gltf(filepath=os.path.join(out_dir,'tugboat.glb'), export_format='GLB',
    export_image_format='JPEG', export_jpeg_quality=86, export_yup=True, export_apply=False,
    export_cameras=False, export_lights=False, export_animations=False)
print('DONE', os.path.getsize(os.path.join(out_dir,'tugboat.glb')))
