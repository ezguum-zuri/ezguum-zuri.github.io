import bpy, bmesh, math, os, random
from mathutils import Vector
random.seed(3)
OUT = os.path.expanduser('~/Pictures/Visitas360')
RES = globals().get('RES', (1024, 512))
SAMPLES = globals().get('SAMPLES', 16)
NAME = globals().get('NAME', 'preview')
CAM = globals().get('CAM', (0, -3.5, 1.7))

for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc = bpy.context.scene
if not sc: sc = bpy.data.scenes.new('S')
col = sc.collection

def mat(name, color, rough=0.5, metal=0.0, emit=None, strength=1.0, sheen=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if sheen and 'Sheen Weight' in b.inputs: b.inputs['Sheen Weight'].default_value = sheen
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = strength
    return m

GOLD = mat('oro', (0.85, 0.58, 0.22), 0.28, 1.0)
RED = mat('terciopelo', (0.32, 0.015, 0.025), 0.85, sheen=0.6)
DARKRED = mat('palco', (0.16, 0.01, 0.015), 0.9)
CREAM = mat('marfil', (0.62, 0.48, 0.33), 0.55)
WOOD = mat('madera', (0.18, 0.08, 0.035), 0.45)
STAGEW = mat('tablas', (0.32, 0.17, 0.07), 0.5)
LAMP = mat('bombilla', (1, 0.9, 0.7), 0.3, emit=(1, 0.78, 0.45), strength=12)
BLACK = mat('negro', (0.01, 0.01, 0.01), 0.9)

def obj(name, bm, m):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); col.objects.link(o)
    me.materials.append(m)
    for p in me.polygons: p.use_smooth = True
    return o

R_IN, R_OUT, YS = 10.0, 12.2, 7.4  # horseshoe radii, straight part length

def path(R, n=64):
    pts = [(R, YS - i * YS / 6) for i in range(6)]
    for i in range(n + 1):
        a = -math.pi * i / n
        pts.append((R * math.cos(a), R * math.sin(a)))
    pts += [(-R, (i + 1) * YS / 6) for i in range(6)]
    return pts

def ribbon(name, R, z0, z1, m, R2=None):
    """vertical wall along path R (or horizontal band R..R2 at z0 if R2)"""
    bm = bmesh.new(); P = path(R); P2 = path(R2) if R2 else None
    prev = None
    for i, (x, y) in enumerate(P):
        if R2:
            x2, y2 = P2[i]; v = (bm.verts.new((x, y, z0)), bm.verts.new((x2, y2, z0)))
        else:
            v = (bm.verts.new((x, y, z0)), bm.verts.new((x, y, z1)))
        if prev: bm.faces.new((prev[0], v[0], v[1], prev[1]))
        prev = v
    return obj(name, bm, m)

def box(name, loc, size, m, rot=0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    o = obj(name, bm, m); o.location = loc; o.rotation_euler[2] = rot
    for p in o.data.polygons: p.use_smooth = False
    return o

# ---------- floor & stalls walls
box('platea', (0, -1, -0.05), (30, 30, 0.1), WOOD)
box('alfombra', (0, -1, 0.005), (1.4, 22, 0.01), RED)
ribbon('zocalo', R_IN, 0, 3.0, CREAM)

# ---------- tiers of boxes
TIERS = [3.0, 5.7, 8.4, 11.1]
for t, z in enumerate(TIERS):
    ribbon(f'suelo{t}', R_IN, z, z, CREAM, R2=R_OUT)          # box floor
    ribbon(f'antepecho{t}', R_IN, z, z + 1.0, GOLD if t % 2 == 0 else CREAM)  # balcony front
    ribbon(f'moldura{t}', R_IN - 0.05, z + 1.0, z + 1.12, GOLD)
    ribbon(f'fondo{t}', R_OUT, z, z + 2.7, DARKRED)            # back wall of boxes
    ribbon(f'techo{t}', R_IN, z + 2.6, z + 2.6, CREAM, R2=R_OUT)
    # pillars + lamps between boxes
    P = path(R_IN, 64)
    for i in range(0, len(P), 4):
        x, y = P[i]
        bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.09, radius2=0.09, depth=1.5)
        o = obj(f'pilar{t}_{i}', bm, GOLD); o.location = (x, y, z + 1.85)
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=0.09)
        o = obj(f'luz{t}_{i}', bm, LAMP); o.location = (x * 0.985, y * 0.985 if y < 0 else y, z + 1.3)
# top gallery wall
ribbon('paraiso', R_OUT, 13.7, 16.0, CREAM)

# ---------- ceiling with painted dome
bm = bmesh.new(); bmesh.ops.create_circle(bm, cap_ends=True, segments=64, radius=13.5)
c = obj('techo', bm, CREAM); c.location = (0, 0, 16.0)
dome = mat('cupula', (0.3, 0.45, 0.6), 0.6)
nt = dome.node_tree; b = next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
tex = nt.nodes.new('ShaderNodeTexWave'); tex.inputs['Scale'].default_value = 1.6
tex.wave_type = 'RINGS'; tex.inputs['Distortion'].default_value = 4
ramp = nt.nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].color = (0.25, 0.42, 0.62, 1); ramp.color_ramp.elements[1].color = (0.92, 0.82, 0.6, 1)
nt.links.new(tex.outputs['Fac'], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], b.inputs['Base Color'])
bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=7.5)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.01], context='VERTS')
bmesh.ops.reverse_faces(bm, faces=bm.faces)
d = obj('cupula', bm, dome); d.location = (0, -1, 15.95); d.scale = (1, 1, 0.35)
bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=False, segments=64, radius1=7.6, radius2=7.6, depth=0.35)
o = obj('aro_cupula', bm, GOLD); o.location = (0, -1, 15.9)

# ---------- chandelier
CH = Vector((0, -1, 11.0))
for k, (r, z) in enumerate([(1.6, 0.0), (1.1, 0.6), (0.6, 1.1)]):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=False, segments=32, radius1=r, radius2=r, depth=0.08)
    o = obj(f'aro{k}', bm, GOLD); o.location = CH + Vector((0, 0, z))
    n = 18 - k * 5
    for j in range(n):
        a = 2 * math.pi * j / n
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=0.08)
        o = obj(f'vela{k}_{j}', bm, LAMP); o.location = CH + Vector((r * math.cos(a), r * math.sin(a), z + 0.12))
bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.04, radius2=0.04, depth=4)
o = obj('cadena', bm, GOLD); o.location = CH + Vector((0, 0, 3.0))
L = bpy.data.lights.new('arana', 'POINT'); L.energy = 2500; L.color = (1, 0.8, 0.55); L.shadow_soft_size = 1.2
lo = bpy.data.objects.new('arana', L); lo.location = CH + Vector((0, 0, 0.2)); col.objects.link(lo)

# ---------- proscenium & stage
Y0 = YS + 0.1
box('pared_izq', (-9.0, Y0, 8), (6.0, 0.6, 16), CREAM)
box('pared_der', (9.0, Y0, 8), (6.0, 0.6, 16), CREAM)
box('pared_sup', (0, Y0, 13.0), (12.0, 0.6, 6.0), CREAM)
for nm, loc, sz in [('marco_i', (-6.1, Y0 - 0.35, 5.0), (0.5, 0.3, 10.0)), ('marco_d', (6.1, Y0 - 0.35, 5.0), (0.5, 0.3, 10.0)),
                    ('marco_s', (0, Y0 - 0.35, 10.1), (12.7, 0.3, 0.6)), ('escudo', (0, Y0 - 0.4, 11.1), (2.2, 0.2, 1.4))]:
    box(nm, loc, sz, GOLD)
box('escenario', (0, YS + 5, 0.6), (13, 10, 1.2), STAGEW)
box('foso', (0, YS - 0.6, 0.5), (12, 1.2, 1.0), BLACK)
# curtains with folds
def curtain(name, x0, x1, z0, z1, y, folds=9, amp=0.18):
    bm = bmesh.new(); nx, nz = 60, 2; rows = []
    for j in range(nz + 1):
        z = z0 + (z1 - z0) * j / nz; row = []
        for i in range(nx + 1):
            x = x0 + (x1 - x0) * i / nx
            row.append(bm.verts.new((x, y + amp * math.sin(i / nx * folds * 2 * math.pi), z)))
        rows.append(row)
    for j in range(nz):
        for i in range(nx): bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
    return obj(name, bm, RED)
curtain('telon_i', -5.9, -3.6, 1.2, 9.8, Y0 + 0.5)
curtain('telon_d', 3.6, 5.9, 1.2, 9.8, Y0 + 0.5)
curtain('bambalina', -5.9, 5.9, 8.4, 9.8, Y0 + 0.45, folds=14)
curtain('fondo_esc', -6.5, 6.5, 1.2, 10, YS + 9.5, folds=6, amp=0.1)
for side in (-1, 1):  # stage lights
    A = bpy.data.lights.new('foco', 'SPOT'); A.energy = 2500; A.spot_size = 0.9; A.color = (1, 0.85, 0.65)
    ao = bpy.data.objects.new('foco', A); ao.location = (side * 4, YS + 1, 9); col.objects.link(ao)
    ao.rotation_euler = (math.radians(-35), side * math.radians(-15), 0)
    ao.rotation_euler = (Vector((0, YS + 6, 1.2)) - ao.location).to_track_quat('-Z', 'Y').to_euler()
for i in range(12):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=0.07)
    o = obj(f'candileja{i}', bm, LAMP); o.location = (-5.5 + i, YS + 0.2, 1.25)
A = bpy.data.lights.new('sala', 'AREA'); A.energy = 350; A.size = 10; A.color = (1, 0.85, 0.7)
ao = bpy.data.objects.new('sala', A); ao.location = (0, -2, 15.5); col.objects.link(ao)

# ---------- stalls seats
seat_me = None
for r in range(12):
    y = 5.0 - r * 1.05
    half = (R_IN - 1.2) if y >= 0 else math.sqrt(max(R_IN ** 2 - y ** 2, 0)) - 1.2
    x = -half
    while x <= half:
        if abs(x) > 0.8:  # central aisle
            s = box(f'butaca{r}_{x:.1f}', (x, y, 0.4), (0.5, 0.5, 0.15), RED)
            box(f'resp{r}_{x:.1f}', (x, y - 0.25, 0.75), (0.5, 0.1, 0.7), RED)
        x += 0.6

# ---------- world, camera, render
w = sc.world or bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True
next(n for n in w.node_tree.nodes if n.type=='BACKGROUND').inputs['Color'].default_value = (0.01, 0.008, 0.006, 1)
cd = bpy.data.cameras.new('cam'); cd.type = 'PANO'
try: cd.panorama_type = 'EQUIRECTANGULAR'
except Exception: cd.cycles.panorama_type = 'EQUIRECTANGULAR'
co = bpy.data.objects.new('cam', cd); col.objects.link(co); sc.camera = co
co.location = CAM; co.rotation_euler = (math.radians(90), 0, math.radians(globals().get('ROTZ', 0)))
sc.render.engine = 'CYCLES'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'; prefs.get_devices()
    for d in prefs.devices: d.use = True
    sc.cycles.device = 'GPU'
except Exception: pass
sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = RES; sc.render.resolution_percentage = 100
sc.view_settings.view_transform = 'AgX'
try: sc.view_settings.look = 'AgX - Medium High Contrast'
except Exception: pass
sc.cycles.max_bounces = 4; sc.cycles.use_adaptive_sampling = True
sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 88
sc.render.filepath = os.path.join(OUT, NAME + '.jpg')
import time; t = time.time()
if globals().get('ASYNC'):
    bpy.ops.render.render('INVOKE_DEFAULT', write_still=True)
    result = {'started': sc.render.filepath}
else:
    bpy.ops.render.render(write_still=True)
    result = {'file': sc.render.filepath, 'secs': round(time.time() - t, 1), 'objs': len(bpy.data.objects), 'dev': sc.cycles.device}
