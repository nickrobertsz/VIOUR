"""Test scenes for Cycles, made from nothing so that no file of anybody is needed.
blender -b --factory-startup -P blender_scenes.py -- SCENE WIDTH HEIGHT SAMPLES SEED OUTPUT [setting=value ...]
Settings are only ones that must not change the picture beyond its noise: device, threads, tile, bvh (spatial splits), persistent, frames."""
import math, os, random, sys
import bpy
a = sys.argv[sys.argv.index('--')+1:]; name, w, h, samples, seed, out = a[0], int(a[1]), int(a[2]), int(a[3]), int(a[4]), a[5]; opt = dict(x.split('=', 1) for x in a[6:]); r = random.Random(seed)
known = {'device', 'threads', 'tile', 'bvh', 'persistent', 'frames'}
if set(opt)-known: sys.exit(f'unknown settings: {sorted(set(opt)-known)}')
bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; C = S.collection
def material(kind, colour=(.8, .8, .8), rough=.4):
    m = bpy.data.materials.new(kind); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); o = t.nodes.new('ShaderNodeOutputMaterial'); n = t.nodes.new({'glass': 'ShaderNodeBsdfGlass', 'plain': 'ShaderNodeBsdfPrincipled', 'fog': 'ShaderNodeVolumePrincipled'}[kind])
    if kind == 'fog': n.inputs['Density'].default_value = .06; t.links.new(n.outputs[0], o.inputs['Volume']); return m
    (n.inputs.get('Base Color') or n.inputs['Color']).default_value = (*colour, 1); n.inputs['Roughness'].default_value = 0 if kind == 'glass' else rough; t.links.new(n.outputs[0], o.inputs['Surface']); return m
def add(op, mat, **k): op(**k); o = bpy.context.object; o.data.materials.append(mat); return o
P = bpy.ops.mesh; colours = [material('plain', (r.random(), r.random(), r.random()), r.uniform(.1, .8)) for _ in range(8)]
add(P.primitive_plane_add, material('plain', (.6, .6, .6), .7), size=60)
def shade(o):
    for p in o.data.polygons: p.use_smooth = True
if name == 'glass':
    g = material('glass')
    for i in range(24): x = i*2.4; shade(add(P.primitive_uv_sphere_add, g if i % 3 else r.choice(colours), segments=96, ring_count=48, radius=.75, location=(3.6*math.cos(x)*(i+4)/16, 3.6*math.sin(x)*(i+4)/16, .75+.35*(i % 4))))
elif name == 'many':
    base = [add(P.primitive_monkey_add, m, size=.5) for m in colours[:4]]
    for o in base:      # the smoothing is applied once: a copy with a modifier would get a mesh of its own (6,000 of them took 7.5 GB)
        o.modifiers.new('s', 'SUBSURF').levels = 2; bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='s'); o.location = (0, 0, -50)
    for i in range(6000): o = r.choice(base).copy(); o.location = (r.uniform(-14, 14), r.uniform(-14, 14), r.uniform(.2, 3)); o.rotation_euler = [r.uniform(0, 6.28) for _ in 'xyz']; C.objects.link(o)
elif name == 'fog':
    for i in range(30): add(P.primitive_cube_add, r.choice(colours), size=r.uniform(.4, 1.6), location=(r.uniform(-6, 6), r.uniform(-6, 6), r.uniform(.3, 3)), rotation=(r.random(), r.random(), r.random()))
    add(P.primitive_cube_add, material('fog'), size=24, location=(0, 0, 11.9))
else: sys.exit('scene: glass, many or fog')
for loc, power, size in (((6, -6, 9), 1800, 2), ((-7, 3, 6), 700, 1)):
    l = bpy.data.lights.new('l', 'AREA'); l.energy = power; l.size = size; o = bpy.data.objects.new('l', l); o.location = loc; C.objects.link(o); c = o.constraints.new('TRACK_TO'); e = bpy.data.objects.get('aim') or bpy.data.objects.new('aim', None); e.name in C.objects or C.objects.link(e); c.target = e; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); cam.location = (0, -12, 6); c = cam.constraints.new('TRACK_TO'); c.target = bpy.data.objects['aim']; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'; C.objects.link(cam); S.camera = cam
S.world = bpy.data.worlds.new('w'); S.world.color = (.05, .06, .08)
R = S.render; R.engine = 'CYCLES'; R.resolution_x, R.resolution_y, R.resolution_percentage = w, h, 100; R.image_settings.file_format = 'PNG'; R.image_settings.color_mode = 'RGB'; R.filepath = os.path.abspath(out); R.use_persistent_data = opt.get('persistent') == '1'
for k in dir(R):
    if k.startswith('use_stamp'): setattr(R, k, False)       # Blender writes the date and the render time into the picture, and then complains to nobody that no two files are equal
Y = S.cycles; Y.samples = samples; Y.seed = seed; Y.use_adaptive_sampling = False; Y.use_denoising = False; Y.debug_use_spatial_splits = opt.get('bvh') == 'splits'
if opt.get('tile'): Y.use_auto_tile = True; Y.tile_size = int(opt['tile'])
if opt.get('threads'): R.threads_mode = 'FIXED'; R.threads = int(opt['threads'])
kind, _, both = opt.get('device', 'CPU').partition('+')
if kind != 'CPU':        # CUDA, OPTIX, HIP, ONEAPI; "+CPU" lets the processor help. A missing device is an error, never a silent change to the processor
    p = bpy.context.preferences.addons['cycles'].preferences
    try: p.compute_device_type = kind; p.refresh_devices()
    except TypeError: sys.exit(f'{kind} is not part of this Blender')
    for d in p.devices: d.use = d.type == kind or both == 'CPU' and d.type == 'CPU'
    if not any(d.use and d.type == kind for d in p.devices): sys.exit(f'no device for {kind}')
    Y.device = 'GPU'
for f in range(int(opt.get('frames', 1))): cam.location.x = .3*f; bpy.ops.render.render(write_still=True)        # the last picture is the one that is judged
