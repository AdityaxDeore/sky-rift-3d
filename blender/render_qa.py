"""QA renders (plan section 12): 6 views + red spec overlay on the orthos + contact sheet.

  blender -b blender/out/<jet>.blend -P blender/render_qa.py -- --jet eagle [--views top,side]
          [--samples 32] [--res 1280x720] [--notex] [--sheet-only]

Engine: Cycles CPU (this VM has no EGL/GPU, so Eevee cannot start headless)."""
import bpy
import sys
import os
import json
import math
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from lib import geom, loft  # noqa: E402
from lib.geom import B, hex_lin  # noqa: E402

VIEWS = ["front", "side", "top", "front34", "rear34", "under"]


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--jet", default="eagle")
    ap.add_argument("--views", default=",".join(VIEWS))
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--res", default="1280x720")
    ap.add_argument("--notex", action="store_true")
    ap.add_argument("--sheet-only", action="store_true")
    ap.add_argument("--suffix", default="")
    return ap.parse_args(argv)


def emission_mat(name, color, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs[0].default_value = (*color, 1)
    e.inputs[1].default_value = strength
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], o.inputs[0])
    return m


def polyline(name, pts_spec, mat, coll, r=0.014):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = r
    cu.bevel_resolution = 1
    sp = cu.splines.new('POLY')
    sp.points.add(len(pts_spec) - 1)
    for p, s in zip(sp.points, pts_spec):
        p.co = (*B(s), 1.0)
    ob = bpy.data.objects.new(name, cu)
    ob.data.materials.append(mat)
    ob.visible_shadow = False
    coll.objects.link(ob)
    return ob


# ------------------------------------------------------------------ spec overlays
def overlays(spec, mat):
    fus = loft.Fuselage(spec)
    tx = spec.get("intake", {}).get("trunk", {}).get("stations")
    bx = spec.get("booms", {}).get("stations")
    trunk = loft.TubeLoft(tx) if tx else None
    boom = loft.TubeLoft(bx) if bx else None
    L = spec["dims"]["L"]
    groups = {}
    for v in ("top", "side", "front"):
        c = bpy.data.collections.new(f"overlay_{v}")
        bpy.context.scene.collection.children.link(c)
        groups[v] = c

    def env(x):
        p = fus.params(x)
        hw, zt, zb = p["hw"], p["zt"], p["zb"]
        if tx and tx[0][0] + 0.4 <= x <= tx[-1][0]:
            q = trunk.params(x)
            hw, zb = max(hw, q["yc"] + q["hw"]), min(zb, q["zb"])
        if bx and bx[0][0] <= x <= bx[-1][0]:
            q = boom.params(x)
            hw = max(hw, q["yc"] + q["hw"])
        return hw, zt, zb

    xs = [i * fus.x_end / 300 for i in range(301)]
    # TOP (lines lifted above the jet)
    ZT = 6.0
    for s in (1, -1):
        polyline("ov_t_body", [(x, s * env(x)[0], ZT) for x in xs], mat, groups["top"])
        w = dict(spec["wing"])
        w.update(spec.get("tex_wing", {}))
        if "tip_le_x" not in w:
            w["tip_le_x"] = w["root_le_x"]
        c45 = w.get("tip_chamfer", 0.0) * math.cos(math.radians(45))
        span = w["tip_y"] - w["root_y"]
        tanle = (w["tip_le_x"] - w["root_le_x"]) / span
        kx = w["root_le_x"] + (span - c45) * tanle
        polyline("ov_t_wing", [(w["root_le_x"], s * w["root_y"], ZT), (kx, s * (w["tip_y"] - c45), ZT),
                               (w["tip_le_x"] + c45, s * w["tip_y"], ZT),
                               (w["tip_le_x"] + w["tip_chord"], s * w["tip_y"], ZT),
                               (w["root_le_x"] + w["root_chord"], s * w["root_y"], ZT)], mat, groups["top"])
        st = spec["stab"]
        ss = st["tip_y"] - st["root_y"]
        tl = math.tan(math.radians(st["le_sweep_deg"]))
        dt = st.get("dogtooth", {"eta": 0.0, "le_step": 0.0})
        yd = dt["eta"] * ss
        polyline("ov_t_stab", [(st["root_le_x"] + dt["le_step"], s * st["root_y"], ZT),
                               (st["root_le_x"] + yd * tl + dt["le_step"], s * (st["root_y"] + yd), ZT),
                               (st["root_le_x"] + yd * tl, s * (st["root_y"] + yd), ZT),
                               (st["root_le_x"] + ss * tl, s * st["tip_y"], ZT),
                               (st["root_le_x"] + ss * tl + st["tip_chord"], s * st["tip_y"], ZT),
                               (st["root_le_x"] + st["root_chord"], s * st["root_y"], ZT)], mat, groups["top"])
        fn = spec["fins"]
        polyline("ov_t_fin", [(fn["root_le_x"], s * fn["y"], ZT),
                              (fn["root_le_x"] + fn["root_chord"], s * fn["y"], ZT)], mat, groups["top"])
    # SIDE (port side camera: lines placed at y = -9)
    YS = -9.0
    cw = spec.get("cockpit_well", {})
    polyline("ov_s_zb", [(x, YS, env(x)[2]) for x in xs], mat, groups["side"])
    top_pts = [(x, YS, env(x)[1]) for x in xs if not (spec["canopy"]["windscreen"]["x0"] < x < spec["canopy"]["bubble"]["x1"])]
    split = [p for p in top_pts if p[0] <= spec["canopy"]["windscreen"]["x0"]]
    rest = [p for p in top_pts if p[0] >= spec["canopy"]["bubble"]["x1"]]
    can = spec["canopy"]
    cpk = [(x, YS, z) for x, z in can["bubble"]["peak"]]
    ws0 = (can["windscreen"]["x0"], YS, fus.top_z(can["windscreen"]["x0"], 0))
    polyline("ov_s_top", split + [ws0] + cpk + rest, mat, groups["side"])
    fn = spec["fins"]
    tl = math.tan(math.radians(fn["le_sweep_deg"]))
    ftip = fn["root_z"] + fn["height"]
    polyline("ov_s_fin", [(fn["root_le_x"], YS, fn["root_z"]), (fn["root_le_x"] + fn["height"] * tl, YS, ftip),
                          (fn["root_le_x"] + fn["height"] * tl + fn["tip_chord"], YS, ftip),
                          (fn["root_le_x"] + fn["root_chord"], YS, fn["root_z"])], mat, groups["side"])
    it = spec["intake"]
    if "face_zt" in it:
        polyline("ov_s_intake", [(it["rake_top_x"], YS, it["face_zt"]), (it["rake_bottom_x"], YS, it["face_zb"])],
                 mat, groups["side"])
    zg = spec["dims"]["z_ground"]
    polyline("ov_s_ground", [(1.0, YS, zg), (L - 2.0, YS, zg)], mat, groups["side"])
    # FRONT (lines placed ahead of the nose)
    XF = -3.0
    xm = 0.55 * fus.x_end
    ring = [(XF, y, z) for (_, y, z) in fus.ring(xm, 80)]
    polyline("ov_f_body", ring + ring[:1], mat, groups["front"])
    w = dict(spec["wing"])
    w.update(spec.get("tex_wing", {}))
    dz = -math.tan(math.radians(-w.get("dihedral_deg", 0.0))) * (w["tip_y"] - w["root_y"])
    for s in (1, -1):
        polyline("ov_f_wing", [(XF, s * w["root_y"], w["z"]), (XF, s * w["tip_y"], w["z"] + dz)], mat, groups["front"])
        polyline("ov_f_fin", [(XF, s * fn["y"], fn["root_z"]), (XF, s * fn["y"], ftip)], mat, groups["front"])
        st = spec["stab"]
        polyline("ov_f_stab", [(XF, s * st["root_y"], st["z"]), (XF, s * st["tip_y"], st["z"])], mat, groups["front"])
        if "face_width" not in it:
            continue
        y0 = it["face_yc"] - it["face_width"] / 2
        y1 = it["face_yc"] + it["face_width"] / 2
        polyline("ov_f_intake", [(XF, s * y0, it["face_zt"]), (XF, s * y1, it["face_zt"]), (XF, s * y1, it["face_zb"]),
                                 (XF, s * y0, it["face_zb"]), (XF, s * y0, it["face_zt"])], mat, groups["front"])
    polyline("ov_f_ground", [(XF, -7, zg), (XF, 7, zg)], mat, groups["front"])
    return groups


# ------------------------------------------------------------------ scene
def setup_world(scene):
    w = bpy.data.worlds.new("QAWorld")
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = 'NISHITA'
    sky.sun_elevation = math.radians(38)
    sky.sun_rotation = math.radians(140)
    sky.sun_disc = False
    bg_l = nt.nodes.new("ShaderNodeBackground")
    bg_l.inputs[1].default_value = 0.22
    nt.links.new(sky.outputs[0], bg_l.inputs[0])
    bg_c = nt.nodes.new("ShaderNodeBackground")
    bg_c.inputs[0].default_value = (*hex_lin("#cfd3d8"), 1)
    bg_c.inputs[1].default_value = 1.0
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
    nt.links.new(bg_l.outputs[0], mix.inputs[1])
    nt.links.new(bg_c.outputs[0], mix.inputs[2])
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(mix.outputs[0], out.inputs[0])


def add_sun(scene, rot, strength, name="Sun"):
    ld = bpy.data.lights.new(name, 'SUN')
    ld.energy = strength
    ld.angle = math.radians(2.0)
    ob = bpy.data.objects.new(name, ld)
    ob.rotation_euler = rot
    scene.collection.objects.link(ob)
    return ob


def floor(scene, zg):
    me = bpy.data.meshes.new("Floor")
    s = 120
    me.from_pydata([(-s, -s, zg), (s, -s, zg), (s, s, zg), (-s, s, zg)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new("Floor", me)
    m = geom.material("FloorMat", "#a9adb2", 0.85, 0.0)
    me.materials.append(m)
    scene.collection.objects.link(ob)
    return ob


def camera(scene, name, loc, rot=None, ortho=None, lens=35.0, target=None):
    cd = bpy.data.cameras.new(name)
    if ortho:
        cd.type = 'ORTHO'
        cd.ortho_scale = ortho
    else:
        cd.lens = lens
        cd.sensor_width = 36
    cd.clip_end = 500
    ob = bpy.data.objects.new(name, cd)
    ob.location = loc
    scene.collection.objects.link(ob)
    if rot:
        ob.rotation_euler = [math.radians(a) for a in rot]
    if target is not None:
        t = bpy.data.objects.new(name + "_tgt", None)
        t.location = target
        scene.collection.objects.link(t)
        c = ob.constraints.new('TRACK_TO')
        c.target = t
        c.track_axis = 'TRACK_NEGATIVE_Z'
        c.up_axis = 'UP_Y'
    return ob


def hook_textures(jet):
    tex = os.path.join(HERE, "tex")
    paths = {k: os.path.join(tex, f"{jet}_{k}.png") for k in ("albedo", "rough", "normal")}
    if not all(os.path.exists(p) for p in paths.values()):
        print("[render] textures missing, run lib/textures.py first:", paths)
        return False
    imgs = {k: bpy.data.images.load(p) for k, p in paths.items()}
    imgs["rough"].colorspace_settings.name = 'Non-Color'
    imgs["normal"].colorspace_settings.name = 'Non-Color'
    for mname, use_norm in (("Skin", True), ("NozzleMetal", False)):
        m = bpy.data.materials.get(mname)
        if not m:
            continue
        nt = m.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        ta = nt.nodes.new("ShaderNodeTexImage")
        ta.image = imgs["albedo"]
        ta.interpolation = 'Cubic'
        nt.links.new(ta.outputs[0], bsdf.inputs["Base Color"])
        if mname == "Skin":
            tr = nt.nodes.new("ShaderNodeTexImage")
            tr.image = imgs["rough"]
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(tr.outputs[0], sep.inputs[0])
            nt.links.new(sep.outputs[0], bsdf.inputs["Roughness"])
            nt.links.new(sep.outputs[1], bsdf.inputs["Metallic"])
        if use_norm:
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = imgs["normal"]
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.inputs[0].default_value = 1.0
            nt.links.new(tn.outputs[0], nm.inputs[1])
            nt.links.new(nm.outputs[0], bsdf.inputs["Normal"])
    return True


def glass_material():
    m = bpy.data.materials.get("Glass")
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.20, 0.22, 0.24, 1)
    b.inputs["Roughness"].default_value = 0.02
    b.inputs["Alpha"].default_value = 0.32
    b.inputs["Specular IOR Level"].default_value = 0.6
    h = bpy.data.materials.get("HUDGlass")
    if h:
        h.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.15


def hide_lods():
    for ob in bpy.data.objects:
        p, hidden = ob, False
        while p is not None:
            if p.name.startswith("LOD"):
                hidden = True
                break
            p = p.parent
        if hidden:
            ob.hide_render = True


def sheet(jet, views, suffix):
    import numpy as np
    out = os.path.join(ROOT, "docs", "renders")
    tw, th = 960, 540
    tiles = []
    for v in views:
        p = os.path.join(out, f"{jet}_{v}{suffix}.png")
        if os.path.exists(p):
            im = bpy.data.images.load(p)
            im.scale(tw, th)
            a = np.empty(tw * th * 4, dtype=np.float32)
            im.pixels.foreach_get(a)
            tiles.append(a.reshape(th, tw, 4))
            bpy.data.images.remove(im)
    if not tiles:
        return
    cols, rows = 3, (len(tiles) + 2) // 3
    W, H = tw * cols, th * rows
    px = np.full((H, W, 4), 0.12, dtype=np.float32)
    px[..., 3] = 1.0
    for t, tile in enumerate(tiles):
        cx, cy = t % cols, rows - 1 - t // cols   # pixel rows are bottom-up
        px[cy * th:(cy + 1) * th, cx * tw:(cx + 1) * tw] = tile
    img = bpy.data.images.new(f"{jet}_sheet", W, H)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = os.path.join(out, f"{jet}_sheet{suffix}.png")
    img.file_format = 'PNG'
    img.save()
    print("[render] sheet", img.filepath_raw)


def main():
    a = parse()
    spec = json.load(open(os.path.join(HERE, "specs", f"{a.jet}.json")))
    geom.set_cg(spec["dims"]["x_cg"])
    views = a.views.split(",")
    out = os.path.join(ROOT, "docs", "renders")
    os.makedirs(out, exist_ok=True)
    if a.sheet_only:
        sheet(a.jet, VIEWS, a.suffix)
        return
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = a.samples
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    sc.cycles.max_bounces = 6
    sc.cycles.transparent_max_bounces = 8
    sc.cycles.tile_size = 256
    rx, ry = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'Filmic'
    sc.view_settings.look = 'Medium High Contrast'
    sc.render.image_settings.file_format = 'PNG'
    hide_lods()
    if not a.notex:
        hook_textures(a.jet)
    glass_material()
    setup_world(sc)
    sun = add_sun(sc, (math.radians(48), 0, math.radians(-135)), 3.6)
    zg = spec["dims"]["z_ground"]
    fl = floor(sc, zg)
    red = emission_mat("SpecRed", (1.0, 0.02, 0.01), 6.0)
    groups = overlays(spec, red)
    L, span = spec["dims"]["L"], spec["dims"]["span"]
    asp = rx / ry
    # mid-height of the jet (ground to fin tip) for ortho framing
    zmid = 0.5 * (zg + zg + spec["dims"]["H"])
    xmid = geom.XCG - 0.5 * L  # Blender Y of the length midpoint
    cams = {
        "top": camera(sc, "cam_top", (0, xmid, 40), (0, 0, -90), ortho=max(L * 1.08, span * 1.08 * asp)),
        "side": camera(sc, "cam_side", (-40, xmid, zmid), (90, 0, -90), ortho=max(L * 1.08, spec["dims"]["H"] * 1.25 * asp)),
        "front": camera(sc, "cam_front", (0, 40, zmid), (90, 0, 180), ortho=max(span * 1.1, spec["dims"]["H"] * 1.25 * asp)),
        "front34": camera(sc, "cam_f34", (-15.5, 17.5, 6.2), lens=35, target=(0, 0.6, -0.4)),
        "rear34": camera(sc, "cam_r34", (14.5, -17.0, 6.8), lens=35, target=(0, -0.8, -0.2)),
        "under": camera(sc, "cam_under", (-11.0, 12.5, -12.5), lens=35, target=(0, 0.3, -0.3)),
    }
    for v in views:
        sc.camera = cams[v]
        for g, c in groups.items():
            c.hide_render = (g != v)
        fl.hide_render = v in ("under", "front", "side")
        sun.rotation_euler = (math.radians(48), 0, math.radians(-135)) if v != "under" else (math.radians(150), 0, math.radians(-120))
        sc.render.filepath = os.path.join(out, f"{a.jet}_{v}{a.suffix}.png")
        bpy.ops.render.render(write_still=True)
        print("[render]", sc.render.filepath, flush=True)
    if set(views) == set(VIEWS):
        sheet(a.jet, VIEWS, a.suffix)


if __name__ == "__main__":
    main()
