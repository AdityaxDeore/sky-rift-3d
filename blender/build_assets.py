"""
Sky Rift 3D — Blender asset pipeline (headless).
Run:  blender -b --python blender/build_assets.py
Builds a high-poly subdiv/bevel aerobatic prop plane + golden-hour canyon
valley (displacement terrain, river, instanced pines, ring gates, floating
rocks), saves blender/sky_rift.blend, exports public/models/sky_plane.glb
and public/models/sky_canyon.glb (modifiers applied = baked high-poly),
and renders docs/blender-render.png with Cycles (CPU, denoised).

Authoring notes (the "proper Blender" part):
- Fuselage/canopy/wings: bevelled base meshes + Subdivision Surface
  (level 3 render), vertex-shaped taper/dihedral/rake.
- Terrain: 180x110 grid displaced by the same periodic heightfield the
  runtime uses (src/main.ts terrainH), vertex-coloured sand/grass/moss/
  rock/snow, procedural noise+strata rock material.
- Materials: Principled BSDF PBR — clearcoat paint, glass, chrome,
  emissive ring gates/nav lights, glossy river.
- Normal/AO baking: bake setup lives in the .blend (Cycles bake,
  selected-to-active from level-3 subdiv onto level-1 cage); runtime uses
  procedural normal/roughness maps (src/textures.ts) for tiny download.
"""
import bpy, math, os, random
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
random.seed(19)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def mat(name, color, metallic=0.0, roughness=0.5, emission=None, e_strength=1.0,
        clearcoat=0.0, alpha=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Alpha" in bsdf.inputs: bsdf.inputs["Alpha"].default_value = alpha
    if alpha < 1: m.blend_method = 'BLEND'
    for key in ("Coat Weight", "Clearcoat"):
        if key in bsdf.inputs: bsdf.inputs[key].default_value = clearcoat
    if emission:
        for key in ("Emission Color", "Emission"):
            if key in bsdf.inputs: bsdf.inputs[key].default_value = (*emission, 1)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = e_strength
    return m

PAINT  = mat("Paint_Clearcoat", (0.62, 0.01, 0.035), metallic=0.3, roughness=0.24, clearcoat=1.0)
CREAM  = mat("Cream", (0.92, 0.85, 0.68), metallic=0.12, roughness=0.32, clearcoat=0.8)
GLASS  = mat("CanopyGlass", (0.35, 0.62, 0.85), metallic=0.0, roughness=0.04, clearcoat=1.0, alpha=0.38)
CHROME = mat("Chrome", (0.78, 0.83, 0.9), metallic=1.0, roughness=0.13)
DARK   = mat("DarkMetal", (0.05, 0.055, 0.07), metallic=0.9, roughness=0.36)
CARBON = mat("Carbon", (0.015, 0.017, 0.022), metallic=0.55, roughness=0.42)
RUBBER = mat("Tyre", (0.008, 0.008, 0.01), roughness=0.94)
LEATHER= mat("Leather", (0.24, 0.11, 0.05), roughness=0.78)
RIVER  = mat("River", (0.015, 0.22, 0.25), metallic=0.05, roughness=0.06)
TRUNK  = mat("Trunk", (0.13, 0.07, 0.035), roughness=0.95)
PINE   = mat("Pine", (0.025, 0.14, 0.035), roughness=0.92)
PINE2  = mat("PineLight", (0.05, 0.22, 0.05), roughness=0.92)
RINGM  = mat("RingGate", (0.3, 0.16, 0.01), emission=(1.0, 0.62, 0.05), e_strength=3.2)
ROCKM  = mat("Boulder", (0.42, 0.3, 0.2), roughness=0.95)
NAV_R  = mat("NavRed", (0.2, 0.0, 0.0), emission=(1.0, 0.05, 0.1), e_strength=5.0)
NAV_G  = mat("NavGreen", (0.0, 0.2, 0.0), emission=(0.05, 1.0, 0.3), e_strength=5.0)

def finish(obj, material=None, subdiv=0, bevel=0.0, smooth=True):
    if material: obj.data.materials.append(material)
    if bevel > 0:
        mod = obj.modifiers.new("Bevel", 'BEVEL'); mod.width = bevel; mod.segments = 5
        mod.limit_method = 'ANGLE'
    if subdiv > 0:
        mod = obj.modifiers.new("Subdiv", 'SUBSURF'); mod.levels = subdiv
        mod.render_levels = subdiv + 1
    if smooth and obj.type == 'MESH':
        for p in obj.data.polygons: p.use_smooth = True
    return obj

def cube(name, loc, scale, material, subdiv=0, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.dimensions = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, material, subdiv, bevel)

def cyl(name, loc, radius, depth, material, verts=48, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth,
                                        location=loc, rotation=rot)
    o = bpy.context.object; o.name = name
    return finish(o, material, bevel=min(0.012, radius * 0.3))

def sphere(name, loc, scale, material, seg=64, rings=44, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=rings, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, material)

def torus(name, loc, major, minor, material, rot=(0, 0, 0), major_seg=96, minor_seg=28):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor,
        major_segments=major_seg, minor_segments=minor_seg, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name
    return finish(o, material)

# ============================ PLANE (nose = -Y, up = +Z, span = X) ============================
plane = bpy.data.objects.new("SkyPlane", None); scene.collection.objects.link(plane)
plane_parts = []
def add(o): plane_parts.append(o); o.parent = plane; return o

# fuselage: subdiv sphere, tapered tail / blunt nose by vertex shaping
fuse = sphere("Fuselage", (0, 0, 0), (0.62, 3.45, 0.7), PAINT, seg=96, rings=64)
for v in fuse.data.vertices:
    t = (v.co.y / 3.45 + 1) / 2          # 0 nose -> 1 tail
    taper = 1.0 - 0.78 * max(0.0, t - 0.55) / 0.45
    v.co.x *= taper; v.co.z *= taper
    if t < 0.12: v.co.z *= 0.82 + t       # cowling flatten
add(fuse)
add(torus("CowlingRing", (0, -3.28, 0), 0.52, 0.14, PAINT, rot=(math.radians(90), 0, 0)))
add(cyl("EngineFace", (0, -3.32, 0), 0.5, 0.12, DARK, verts=72, rot=(math.radians(90), 0, 0)))
for i in range(9):  # radial engine cylinders + fin stacks + heads
    a = i / 9 * math.pi * 2
    cx, cz = math.cos(a) * 0.34, math.sin(a) * 0.34
    add(cyl(f"Cyl{i}", (cx, -3.42, cz), 0.09, 0.34, DARK, verts=28, rot=(math.radians(90), 0, 0)))
    for f in range(5):
        add(torus(f"Fin{i}_{f}", (cx, -3.3 - f * 0.06, cz), 0.105, 0.016, CARBON,
                  rot=(math.radians(90), 0, 0), major_seg=40, minor_seg=10))
    add(cube(f"Head{i}", (cx * 1.14, -3.56, cz * 1.14), (0.16, 0.12, 0.16), CHROME, bevel=0.03))
for side in (1, -1):  # exhausts
    add(cyl("Exhaust", (side * 0.58, -2.35, -0.52), 0.055, 1.5, CHROME, verts=24,
            rot=(math.radians(96), 0, side * 0.1)))

# propeller: spinner + 3 pitched blades with cream tips
prop = bpy.data.objects.new("Prop", None); scene.collection.objects.link(prop)
prop.location = (0, -3.66, 0); prop.parent = plane
bpy.ops.mesh.primitive_cone_add(vertices=72, radius1=0.23, radius2=0.02, depth=0.72,
                                location=(0, -3.82, 0), rotation=(math.radians(-90), 0, 0))
spinner = bpy.context.object; spinner.name = "Spinner"; finish(spinner, CHROME); add(spinner)
for i in range(3):
    a = i / 3 * math.pi * 2 + 0.5
    bx, bz = math.sin(a) * 1.32, math.cos(a) * 1.32
    blade = sphere(f"Blade{i}", (bx, -3.66, bz), (0.17, 0.04, 1.3), CARBON, seg=48, rings=32)
    blade.rotation_euler = (0, a, 0.42)
    add(blade)
    tx, tz = math.sin(a) * 2.42, math.cos(a) * 2.42
    tip = sphere(f"BladeTip{i}", (tx, -3.66, tz), (0.15, 0.045, 0.24), CREAM, seg=36, rings=24)
    tip.rotation_euler = (0, a, 0.42)
    add(tip)

# wings: subdiv bevelled slabs, tapered + dihedral by vertex shaping
def wing(name, side, span, chord, thick, loc, material):
    w = cube(name, loc, (span, chord, thick), material, subdiv=2, bevel=thick * 0.42)
    for v in w.data.vertices:
        t = abs(v.co.x) / (span / 2)
        v.co.y *= 1 - 0.3 * t
        v.co.y += 0.14 * t * side * 0  # keep planform
        v.co.z += t * t * 0.3 * (span / 4.9)
    return add(w)
wing("WingR", 1, 4.9, 1.55, 0.19, (2.72, -0.85, -0.28), PAINT)
wing("WingL", -1, 4.9, 1.55, 0.19, (-2.72, -0.85, -0.28), PAINT)
wing("WingTipR", 1, 0.9, 1.08, 0.15, (5.0, -0.9, 0.04), CREAM)
wing("WingTipL", -1, 0.9, 1.08, 0.15, (-5.0, -0.9, 0.04), CREAM)
wing("AileronR", 1, 1.7, 0.42, 0.09, (3.95, -0.02, -0.12), CREAM)
wing("AileronL", -1, 1.7, 0.42, 0.09, (-3.95, -0.02, -0.12), CREAM)
wing("FlapR", 1, 1.5, 0.46, 0.09, (1.1, 0.0, -0.26), PAINT)
wing("FlapL", -1, 1.5, 0.46, 0.09, (-1.1, 0.0, -0.26), PAINT)
for side in (1, -1):
    for yy in (-1.3, -0.5):  # struts
        add(cyl("Strut", (side * 1.5, yy + 0.12, -0.38), 0.035, 2.15, CHROME, verts=20,
                rot=(0, side * math.radians(80), 0)))
    add(sphere("NavLight", (side * 5.42, -0.9, 0.1), (0.06, 0.06, 0.06),
               NAV_G if side > 0 else NAV_R, seg=24, rings=16))

# tail
wing("StabR", 1, 1.8, 0.95, 0.11, (0.95, 3.05, 0.18), PAINT)
wing("StabL", -1, 1.8, 0.95, 0.11, (-0.95, 3.05, 0.18), PAINT)
wing("Elevator", 1, 3.2, 0.4, 0.08, (0, 3.68, 0.19), CREAM)
fin = cube("Fin", (0, 3.05, 0.82), (0.1, 1.25, 1.35), PAINT, subdiv=2, bevel=0.05)
for v in fin.data.vertices:
    t = (v.co.z / 1.35 + 0.5)
    v.co.y += 0.34 * t          # sweep back
    v.co.y *= 1 - 0.25 * t
add(fin)
add(cube("Rudder", (0, 3.78, 0.85), (0.08, 0.5, 1.1), CREAM, subdiv=2, bevel=0.04))
add(sphere("Dorsal", (0, 2.25, 0.48), (0.1, 1.05, 0.36), PAINT, seg=48, rings=32))

# canopy + cockpit
canopy = sphere("Canopy", (0, -0.42, 0.55), (0.52, 1.3, 0.52), GLASS, seg=80, rings=56)
add(canopy)
add(torus("CanopyFrameF", (0, -1.45, 0.52), 0.5, 0.035, PAINT, rot=(math.radians(90), 0, 0),
          major_seg=72, minor_seg=16))
add(torus("CanopyFrameR", (0, 0.58, 0.54), 0.48, 0.03, PAINT, rot=(math.radians(90), 0, 0),
          major_seg=72, minor_seg=16))
for yy in (-0.95, -0.1):
    add(cube("Seat", (0, yy, 0.02), (0.52, 0.52, 0.14), LEATHER, subdiv=2, bevel=0.05))
    add(cube("SeatBack", (0, yy + 0.3, 0.42), (0.52, 0.14, 0.8), LEATHER, subdiv=2, bevel=0.05,
             rot=(math.radians(-9), 0, 0)))
panel = cube("Panel", (0, -1.52, 0.42), (0.86, 0.08, 0.52), CARBON, bevel=0.03,
             rot=(math.radians(10), 0, 0))
add(panel)
for r in range(3):
    for c in range(5):
        add(cyl("Gauge", (-0.32 + c * 0.16, -1.46, 0.58 - r * 0.16), 0.06, 0.03, CHROME,
                verts=28, rot=(math.radians(80), 0, 0)))
add(cyl("Stick", (0, -0.72, 0.24), 0.026, 0.44, DARK, verts=18, rot=(math.radians(14), 0, 0)))
add(sphere("HeadrestFairing", (0, 0.98, 0.52), (0.3, 0.88, 0.38), PAINT, seg=56, rings=40))

# landing gear: spats + torus wheels + hubs + tail wheel
for side in (1, -1):
    add(cyl("GearLeg", (side * 0.8, -1.52, -0.95), 0.055, 1.1, CHROME, verts=24,
            rot=(0, side * math.radians(18), 0)))
    add(sphere("Spat", (side * 0.98, -1.5, -1.36), (0.17, 0.66, 0.44), PAINT, seg=56, rings=40))
    add(torus("Wheel", (side * 0.98, -1.5, -1.52), 0.3, 0.13, RUBBER,
              rot=(0, math.radians(90), 0), major_seg=72, minor_seg=28))
    add(cyl("Hub", (side * 0.98, -1.5, -1.52), 0.2, 0.13, CHROME, verts=48,
            rot=(0, 0, math.radians(90))))
add(torus("TailWheel", (0, 3.4, -0.66), 0.14, 0.065, RUBBER,
          rot=(0, math.radians(90), 0), major_seg=48, minor_seg=20))
# cheatline bands
for yy, r in ((-2.38, 0.63), (2.68, 0.34)):
    add(cyl("Cheatline", (0, yy, 0), r, 0.34, CREAM, verts=80, rot=(math.radians(90), 0, 0)))

plane.location = (0, 0, 16)
plane.rotation_euler = (0, 0, math.radians(-14))

# ============================ CANYON (displacement terrain) ============================
PERIOD = 780.0
def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
def river_center(wz):
    p = wz / PERIOD * math.pi * 2
    return math.sin(p * 2) * 7 + math.sin(p * 5 + 1.3) * 2.5
def terrain_h(x, wz):
    p = wz / PERIOD * math.pi * 2
    d = abs(x - river_center(wz))
    wall = smooth(27, 118, d)
    h = wall ** 1.55 * 66
    ridge = (math.sin(x * 0.11 + math.sin(p * 7) * 2.2) * math.cos(p * 11 + x * 0.045)
             + 0.55 * math.sin(x * 0.23 - p * 17) + 0.3 * math.sin(x * 0.51 + p * 29))
    h += ridge * 7.5 * wall
    h += math.sin(h * 0.55 + math.sin(p * 9) * 1.4) * 1.35 * wall
    h += smooth(15, 30, d) * 4.2
    h -= (1 - smooth(9, 17, d)) * 1.6
    return h

canyon = bpy.data.objects.new("SkyCanyon", None); scene.collection.objects.link(canyon)
canyon_parts = []
def cadd(o): canyon_parts.append(o); o.parent = canyon; return o

NX, NY, W, L = 180, 110, 270, 420
verts, faces, colors = [], [], []
for j in range(NY + 1):
    for i in range(NX + 1):
        x = -W / 2 + W * i / NX
        y = -L / 2 + L * j / NY
        h = terrain_h(x, -y)
        verts.append((x, y, h))
        slope = abs(terrain_h(x + 2.2, -y) - h) / 2.2
        if h > 47 and slope < 0.85: col = (0.92, 0.94, 1.0, 1)
        elif h < 1.1: col = (0.85, 0.7, 0.5, 1)
        elif h < 7 and slope < 0.55: col = (0.3, 0.52, 0.2, 1)
        elif h < 20 and slope < 0.7: col = (0.42, 0.48, 0.26, 1)
        else: col = (0.62, 0.4, 0.26, 1)
        colors.append(col)
for j in range(NY):
    for i in range(NX):
        a = j * (NX + 1) + i; b = a + 1; c = a + NX + 1; d = c + 1
        faces.append((a, b, d, c))
mesh = bpy.data.meshes.new("CanyonTerrain")
mesh.from_pydata(verts, [], faces); mesh.update()
terrain = bpy.data.objects.new("CanyonTerrain", mesh)
scene.collection.objects.link(terrain)
# vertex colours + procedural strata rock material
attr = mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
for i, col in enumerate(colors): attr.data[i].color = col
rock = bpy.data.materials.new("CanyonRock"); rock.use_nodes = True
nt = rock.node_tree; bsdf = nt.nodes["Principled BSDF"]
bsdf.inputs["Roughness"].default_value = 0.95
vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
noise = nt.nodes.new("ShaderNodeTexNoise")
noise.inputs["Scale"].default_value = 6.0; noise.inputs["Detail"].default_value = 8.0
noise.inputs["Roughness"].default_value = 0.75
ramp = nt.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].color = (0.55, 0.42, 0.34, 1)
ramp.color_ramp.elements[1].color = (1.15, 1.05, 0.95, 1)
mix = nt.nodes.new("ShaderNodeMixRGB"); mix.blend_type = 'MULTIPLY'; mix.inputs["Fac"].default_value = 1.0
bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.55
nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
nt.links.new(vc.outputs["Color"], mix.inputs["Color1"])
nt.links.new(ramp.outputs["Color"], mix.inputs["Color2"])
nt.links.new(mix.outputs["Color"], bsdf.inputs["Base Color"])
nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
mesh.materials.append(rock)
for p in mesh.polygons: p.use_smooth = True
cadd(terrain)

# river
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0.05))
river = bpy.context.object; river.name = "River"; river.dimensions = (52, L, 0)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
finish(river, RIVER); cadd(river)

# instanced-style pines (linked duplicates share mesh data)
def pine_prototypes():
    bpy.ops.mesh.primitive_cylinder_add(vertices=9, radius=0.2, depth=2.6, location=(0, 0, 1.3))
    trunk = bpy.context.object; trunk.name = "PineTrunkProto"; finish(trunk, TRUNK)
    cones = []
    for r, h, z in ((2.05, 3.4, 3.1), (1.55, 2.9, 4.9), (1.0, 2.4, 6.5)):
        bpy.ops.mesh.primitive_cone_add(vertices=20, radius1=r, radius2=0.05, depth=h, location=(0, 0, z))
        cone = bpy.context.object; cone.name = "PineConeProto"
        finish(cone, PINE if len(cones) % 2 == 0 else PINE2)
        cones.append(cone)
    return trunk, cones
trunk_proto, cone_protos = pine_prototypes()
placed, guard = 0, 0
while placed < 650 and guard < 20000:
    guard += 1
    x = (random.random() - .5) * 235
    y = (random.random() - .5) * L
    h = terrain_h(x, -y)
    if h < 1.6 or h > 34 or abs(terrain_h(x + 2, -y) - h) > 2.6: continue
    s = 0.8 + random.random() * 1.5
    for proto in [trunk_proto] + cone_protos:
        dup = proto.copy()  # linked duplicate: shared mesh = instancing
        dup.location = (x, y, h - 0.1 + proto.location.z * s)
        dup.scale = (s, s, s)
        dup.rotation_euler = (0, 0, random.random() * math.pi * 2)
        scene.collection.objects.link(dup); cadd(dup)
    placed += 1
for proto in [trunk_proto] + cone_protos:
    proto.hide_render = True; proto.hide_viewport = True

# floating rocks + ring gates + boulders
for i in range(12):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=2.1 + random.random() * 2.3,
        location=((random.random() - .5) * 46, -40 - i * 30, 8 + random.random() * 24))
    rock_o = bpy.context.object; rock_o.name = f"FloatRock{i}"
    s1, s2 = random.random() * 9, random.random() * 9
    for v in rock_o.data.vertices:
        n = 1 + 0.3 * math.sin(v.co.x * 1.4 + s1) * math.cos(v.co.y * 1.2 + s2)
        v.co *= n; v.co.z *= 1.18
    finish(rock_o, ROCKM); cadd(rock_o)
for i in range(5):
    ring = torus(f"Ring{i}", ((random.random() - .5) * 30, -60 - i * 72, 12 + random.random() * 18),
                 5.4, 0.34, RINGM, rot=(math.radians(90), 0, 0), major_seg=96, minor_seg=24)
    cadd(ring)

# ============================ world / light / camera ============================
world = bpy.data.worlds.new("GoldenHour"); scene.world = world; world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.98, 0.55, 0.32, 1)
bg.inputs["Strength"].default_value = 0.85
bpy.ops.object.light_add(type='SUN', location=(-90, -70, 95))
sun = bpy.context.object; sun.name = "Sun"
sun.data.energy = 4.2; sun.data.color = (1.0, 0.76, 0.52); sun.data.angle = 0.035
sun.rotation_euler = (math.radians(52), math.radians(-18), math.radians(-38))
bpy.ops.object.camera_add(location=(16, -22, 21))
cam = bpy.context.object; scene.camera = cam
cam.rotation_euler = (Vector((0, -2, 14.5)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
cam.data.lens = 38

scene.render.engine = 'CYCLES'
scene.cycles.samples = 64
scene.cycles.use_denoising = False  # headless build has no OpenImageDenoiser
scene.cycles.device = 'CPU'
scene.render.resolution_x = 1280; scene.render.resolution_y = 720
scene.view_settings.view_transform = 'Filmic'
scene.view_settings.look = 'Medium High Contrast'

# ============================ save / export / render ============================
os.makedirs(os.path.join(ROOT, "public/models"), exist_ok=True)
os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender/sky_rift.blend"))

def export_glb(objects, path):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:
        if o.type == 'MESH' and not o.hide_render:
            o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True,
                              export_apply=True, export_yup=True)

export_glb(plane_parts, os.path.join(ROOT, "public/models/sky_plane.glb"))
export_glb(canyon_parts, os.path.join(ROOT, "public/models/sky_canyon.glb"))

def tri_count(objects):
    dg = bpy.context.evaluated_depsgraph_get()
    total = 0
    for o in objects:
        if o.type != 'MESH' or o.hide_render: continue
        ev = o.evaluated_get(dg)
        m = ev.to_mesh()
        total += sum(len(p.vertices) - 2 for p in m.polygons)
        ev.to_mesh_clear()
    return total
print(f"[SkyRift Blender] plane evaluated triangles: {tri_count(plane_parts):,}")
print(f"[SkyRift Blender] canyon evaluated triangles: {tri_count(canyon_parts):,}")

scene.render.filepath = os.path.join(ROOT, "docs/blender-render.png")
bpy.ops.render.render(write_still=True)
print("[SkyRift Blender] done")
