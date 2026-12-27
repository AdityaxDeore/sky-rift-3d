"""Sky Rift v3 jet builder.

  blender -b --factory-startup -P blender/build_jet.py -- --jet eagle [--lod 0,1,2] [--no-export]

Builds LOD0/1/2 from blender/specs/<jet>.json, runs lib/checks.py, writes
blender/out/<jet>.blend (render input), blender/out/<jet>_checks.json and
public/models/<jet>.raw.glb (compressed afterwards by scripts/compress-glb.sh).
Exits non-zero if any check fails."""
import bpy
import sys
import os
import json
import math
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from lib import geom, loft, wing, nozzle, canopy, intake, cockpit, checks  # noqa: E402
from lib.geom import make_mesh, empty, loft_mesh, merge, mirror_y, B  # noqa: E402
from lib.loft import ATLAS, BLACK_UV, fold  # noqa: E402


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--jet", default="eagle")
    ap.add_argument("--lod", default="0,1,2")
    ap.add_argument("--no-export", action="store_true")
    return ap.parse_args(argv)


# ------------------------------------------------------------------ materials
def materials(spec):
    p = spec["paint"]
    m = geom.material
    return {
        "skin": m("Skin", p["upper"], p["roughness"], p["metalness"]),
        "glass": m("Glass", (0.30, 0.32, 0.34), 0.03, 0.0, alpha=0.25),
        "frame": m("Frame", "#3b3f45", 0.6, 0.05),
        "nozzle": m("NozzleMetal", "#6f7378", 0.35, 0.9),
        "dark": m("NozzleDark", "#111214", 0.7, 0.3),
        "tub": m("CockpitTub", p["tub"], 0.8, 0.0),
        "tubdark": m("CockpitDark", "#24272a", 0.75, 0.0),
        "seat": m("Seat", p["seat"], 0.85, 0.0),
        "seatframe": m("SeatFrame", "#2b2b2b", 0.6, 0.1),
        "mfd": m("MFD", "#06150a", 0.2, 0.0, emit="#2bd96a", emit_s=1.2),
        "hud": m("HUDGlass", (0.4, 0.9, 0.6), 0.05, 0.0, alpha=0.2),
        "knob": m("Knob", "#141414", 0.5, 0.0),
        "grip": m("Grip", "#1a1a1a", 0.7, 0.0),
        "handle": m("EjectHandle", "#d6a91c", 0.5, 0.0),
        "harness": m("Harness", "#55553f", 0.9, 0.0),
        "tyre": m("Tyre", "#1a1a1a", 0.92, 0.0),
        "hub": m("Hub", "#9a9a9a", 0.4, 0.6),
        "strut": m("Strut", "#c9cbcc", 0.5, 0.1),
        "chrome": m("Chrome", "#d8dadc", 0.12, 1.0),
        "compressor": m("Compressor", "#2a2b2d", 0.45, 0.8),
    }


# ------------------------------------------------------------------ uv helpers
def clamp01(t):
    return max(0.0, min(1.0, t))


def wing_uv(x, y, side):
    u0 = 0.0 if side == 'top' else 0.5
    v0, vh = ATLAS["wing"]
    return (u0 + 0.5 * clamp01((x - 7.9) / 6.7), v0 + vh * clamp01((abs(y) - 1.9) / 4.75))


def stab_uv(x, y, side):
    u0 = 0.0 if side == 'top' else 0.25
    v0, vh = ATLAS["tail"]
    return (u0 + 0.25 * clamp01((x - 15.4) / 4.3), v0 + vh * clamp01((abs(y) - 1.8) / 2.6))


def fin_uv(x, z, side):
    u0 = 0.5 if side == 'top' else 0.75
    v0, vh = ATLAS["tail"]
    return (u0 + 0.25 * clamp01((x - 14.2) / 4.0), v0 + vh * clamp01((z - 0.45) / 3.4))


def finish(ob, angle=35.0):
    me = ob.data
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(angle))
    return ob


def apply_mods(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)


def boolean(target, cutters, op):
    for c in cutters:
        mod = target.modifiers.new(name="b", type='BOOLEAN')
        mod.operation = op
        mod.object = c
        mod.solver = 'EXACT'
        mod.material_mode = 'TRANSFER'
        apply_mods(target)
    for c in cutters:
        bpy.data.objects.remove(c, do_unlink=True)


def obj(name, vfu, origin, mat, parent, smooth_angle=35.0, mat_index=None):
    v, f, u = vfu
    ob = make_mesh(name, v, f, u, origin_spec=origin, material=mat, mat_index=mat_index, parent=parent)
    geom.recalc_normals(ob)
    return finish(ob, smooth_angle)


def multi(name, parts, origin, mats, parent, angle=35.0, recalc=False):
    """parts: [(v, f, u, key)]. One object, one slot per key."""
    keys = []
    for p in parts:
        if p[3] not in keys:
            keys.append(p[3])
    V, F, U, idx = [], [], [], []
    for v, f, u, k in parts:
        off = len(V)
        V.extend(v)
        F.extend([[i + off for i in ff] for ff in f])
        U.extend(u)
        idx.extend([keys.index(k)] * len(f))
    ob = make_mesh(name, V, F, U, origin_spec=origin, material=[mats[k] for k in keys],
                   mat_index=idx, parent=parent)
    if recalc:
        geom.recalc_normals(ob)
    return finish(ob, angle)


# ------------------------------------------------------------------ the jet
def build_lod(spec, lod, parent, M, sfx):
    cfg = spec["lod"][f"lod{lod}"]
    L = spec["dims"]["L"]
    xcg = spec["dims"]["x_cg"]
    fus = loft.Fuselage(spec)
    nodes = {}
    n = lambda s: s + sfx

    # --- body: core loft U trunks U booms - duct cavities - cockpit well
    rings, xs, uv = fus.build(cfg["ring"], cfg["rings"])
    body = make_mesh(n("Body"), *loft_mesh(rings, uv, cap_uv=BLACK_UV), origin_spec=(xcg, 0, 0),
                     material=[M["skin"], M["tub"]], parent=parent)
    geom.recalc_normals(body)
    tv = intake.trunk(spec, cfg["trunk_ring"], cfg["trunk_rings"], L)
    tR = make_mesh("tmp_trunkR", *tv, material=M["skin"])
    tL = make_mesh("tmp_trunkL", *mirror_y(*tv), material=M["skin"]) if spec["intake"].get("count",2)>1 else None
    bm = spec["booms"]
    tl = loft.TubeLoft(bm["stations"])
    bxs = tl.xs_for(cfg["boom_rings"])
    brings = [tl.ring(x, cfg["boom_ring"]) for x in bxs]
    last = bm["stations"][-1]
    brings.append([(bm["tip_x"], last[1], 0.5 * (last[3] + last[4]))] * cfg["boom_ring"])
    bxs.append(bm["tip_x"])
    v0, vh = ATLAS["boom"]
    bN = cfg["boom_ring"]
    bv = loft_mesh(brings, lambda i, j: (bxs[i] / L, v0 + vh * fold(j / bN)), cap_uv=BLACK_UV)
    bR = make_mesh("tmp_boomR", *bv, material=M["skin"])
    bL = make_mesh("tmp_boomL", *mirror_y(*bv), material=M["skin"]) if bm.get("count",2)>1 else None
    parts=[o for o in (tR,tL,bR,bL) if o]
    for o in parts:
        geom.recalc_normals(o)
    boolean(body, parts, 'UNION')
    cv = intake.cavity(spec, max(12, cfg["trunk_ring"]), max(4, cfg["trunk_rings"] // 2))
    cR = make_mesh("tmp_cavR", *cv, material=M["skin"])
    cutters = [cR] + ([make_mesh("tmp_cavL", *mirror_y(*cv), material=M["skin"])] if spec["intake"].get("count",2)>1 else [])
    can = canopy.Canopy(spec, fus)
    if cfg["cockpit"]:
        cutters.append(cockpit_well(spec, can, M))
    for o in cutters:
        geom.recalc_normals(o)
    boolean(body, cutters, 'DIFFERENCE')
    finish(body, 40.0)
    nodes["Body"] = body

    # --- wings
    w = spec["wing"]
    dih = math.radians(w["dihedral_deg"])
    span = w["tip_y"] - w["root_y"]
    c45 = w["tip_chamfer"] * math.cos(math.radians(45))
    dk = (span - c45) if c45>0 else span*0.999
    tanle = (w["tip_le_x"] - w["root_le_x"]) / span
    x_te_r, x_te_t = w["root_le_x"] + w["root_chord"], w["tip_le_x"] + w["tip_chord"]
    cd = math.cos(dih)

    def w_le(d):
        y = d * cd
        if y <= dk:
            return w["root_le_x"] + y * tanle
        xa = w["root_le_x"] + dk * tanle
        return xa + (y - dk) / (span - dk) * (w["tip_le_x"] + c45 - xa)

    w_te = lambda d: x_te_r + (d * cd) / span * (x_te_t - x_te_r)
    w_tc = lambda d: w["tc_root"] + clamp01(d * cd / span) * (w["tc_tip"] - w["tc_root"])
    surf = wing.Surface(w_le, w_te, w_tc, w["root_y"], w["z"], (math.cos(dih), math.sin(dih)),
                        (-math.sin(dih), math.cos(dih)), w["te_thickness"])
    eps = 0.004
    cs = {s["name"]: (s["xi"], s["eta"][0] * span / cd, s["eta"][1] * span / cd) for s in w["surfaces"]}
    embed = w["root_embed"] / cd
    keys = [(-embed, 'n'), (0.0, 'n'), (dk / cd, 'n'), (span / cd, 'n')]
    split = lod == 0
    if split:
        for name, (xi, d0, d1) in cs.items():
            if d0 > 0:
                keys.append((d0 - eps, 'step'))
            keys.append((d1, 'step'))
    ds = wing.span_stations(keys, cfg["span"])

    def w_ext(d):
        if split:
            for name, (xi, d0, d1) in cs.items():
                lo = -embed if d0 <= 0 else d0
                if lo - 1e-6 <= d <= d1 + 1e-6:
                    return (0.0, xi)
        return (0.0, 1.0)

    wv = surf.build(ds, w_ext, cfg["airfoil"], lambda p, s: wing_uv(p[0], p[1], s))
    root_o = (w["root_le_x"], w["root_y"], w["z"])
    for side, sgn in (("R", 1), ("L", -1)):
        vfu = wv if sgn > 0 else mirror_y(*wv)
        org = (root_o[0], sgn * root_o[1], root_o[2])
        wob = obj(n(f"Wing_{side}"), vfu, org, M["skin"], body)
        nodes[f"Wing_{side}"] = wob
        if split:
            for name, (xi, d0, d1) in cs.items():
                lo = -0.08 if d0 <= 0 else d0
                dsc = wing.span_stations([(lo, 'n'), (d1, 'n')], max(3, cfg["span"] // 3))
                cv_ = surf.build(dsc, lambda d, xi=xi: (xi, 1.0), max(4, cfg["airfoil"] // 3),
                                 lambda p, s: wing_uv(p[0], p[1], s))
                h0 = surf.point(w_le(lo) + xi * (w_te(lo) - w_le(lo)), lo, 0.0)
                h1 = surf.point(w_le(d1) + xi * (w_te(d1) - w_le(d1)), d1, 0.0)
                if sgn < 0:
                    cv_ = mirror_y(*cv_)
                    h0, h1 = (h0[0], -h0[1], h0[2]), (h1[0], -h1[1], h1[2])
                cob = obj(n(f"{name}_{side}"), cv_, h0, M["skin"], wob)
                cob["hinge_axis"] = gl_axis(h0, h1)
                nodes[f"{name}_{side}"] = cob

    # --- stabs (all-moving, dogtooth)
    st = spec["stab"]
    sspan = st["tip_y"] - st["root_y"]
    tl50 = math.tan(math.radians(st["le_sweep_deg"]))
    d_dt = st["dogtooth"]["eta"] * sspan
    s_le = lambda d: st["root_le_x"] + d * tl50 + (st["dogtooth"]["le_step"] if d < d_dt - eps / 2 else 0.0)
    s_te0 = st["root_le_x"] + st["root_chord"]
    s_te1 = st["root_le_x"] + sspan * tl50 + st["tip_chord"]
    s_te = lambda d: s_te0 + d / sspan * (s_te1 - s_te0)
    s_tc = lambda d: st["tc_root"] + clamp01(d / sspan) * (st["tc_tip"] - st["tc_root"])
    sdih=math.radians(st.get('dihedral_deg',0)); ssurf = wing.Surface(s_le, s_te, s_tc, st["root_y"], st["z"], (math.cos(sdih), math.sin(sdih)), (-math.sin(sdih), math.cos(sdih)), st["te_thickness"])
    skeys = [(-st["root_embed"], 'n'), (0.0, 'n'), (sspan, 'n')]
    if lod < 2:
        skeys.append((d_dt - eps, 'step'))
    sds = wing.span_stations(skeys, max(3, cfg["span"] * 2 // 3))
    sv = ssurf.build(sds, lambda d: (0.0, 1.0), cfg["airfoil"], lambda p, s: stab_uv(p[0], p[1], s))
    piv = (st["root_le_x"] + st["pivot_xi"] * st["root_chord"], st["root_y"], st["z"])
    for side, sgn in (("R", 1), ("L", -1)):
        vfu = sv if sgn > 0 else mirror_y(*sv)
        o = obj(n(f"Stab_{side}"), vfu, (piv[0], sgn * piv[1], piv[2]), M["skin"], body)
        o["hinge_axis"] = [1.0 * sgn, 0.0, 0.0]
        nodes[f"Stab_{side}"] = o

    # --- fins
    fn = spec["fins"]
    cant = math.radians(fn["cant_deg"])
    h = fn["height"]
    tl36 = math.tan(math.radians(fn["le_sweep_deg"]))
    f_le = lambda d: fn["root_le_x"] + d * tl36
    f_te0 = fn["root_le_x"] + fn["root_chord"]
    f_te1 = fn["root_le_x"] + h * tl36 + fn["tip_chord"]
    f_te = lambda d: f_te0 + d / h * (f_te1 - f_te0)
    fsurf = wing.Surface(f_le, f_te, lambda d: fn["tc"], fn["y"], fn["root_z"],
                         (math.sin(cant), math.cos(cant)), (math.cos(cant), -math.sin(cant)), fn["te_thickness"])
    rd = fn["rudder"]
    r0, r1 = rd["eta"][0] * h, rd["eta"][1] * h
    fkeys = [(-fn["root_embed"], 'n'), (0.0, 'n'), (h, 'n')]
    if split:
        fkeys += [(r0 - eps, 'step'), (r1, 'step')]
    fds = wing.span_stations(fkeys, cfg["fin_span"])
    f_ext = (lambda d: (0.0, rd["xi"]) if (split and r0 - 1e-6 <= d <= r1 + 1e-6) else (0.0, 1.0))
    fv = fsurf.build(fds, f_ext, cfg["airfoil"], lambda p, s: fin_uv(p[0], p[2], s))
    for side, sgn in ((("R",1),("L",-1)) if fn.get("count",2)>1 else (("R",1),)):
        vfu = fv if sgn > 0 else mirror_y(*fv)
        fo = obj(n(f"Fin_{side}"), vfu, (fn["root_le_x"], sgn * fn["y"], fn["root_z"]), M["skin"], body)
        nodes[f"Fin_{side}"] = fo
        if split:
            dsr = wing.span_stations([(r0, 'n'), (r1, 'n')], 4)
            rv = fsurf.build(dsr, lambda d: (rd["xi"], 1.0), max(4, cfg["airfoil"] // 3),
                             lambda p, s: fin_uv(p[0], p[2], s))
            h0 = fsurf.point(f_le(r0) + rd["xi"] * (f_te(r0) - f_le(r0)), r0, 0.0)
            h1 = fsurf.point(f_le(r1) + rd["xi"] * (f_te(r1) - f_le(r1)), r1, 0.0)
            if sgn < 0:
                rv = mirror_y(*rv)
                h0, h1 = (h0[0], -h0[1], h0[2]), (h1[0], -h1[1], h1[2])
            ro = obj(n(f"Rudder_{side}"), rv, h0, M["skin"], fo)
            ro["hinge_axis"] = gl_axis(h0, h1)
            nodes[f"Rudder_{side}"] = ro

    # --- canopy + windscreen
    cb = can.build(cfg["canopy_ring"], cfg["canopy_len"])
    gt = spec["canopy"]["glass_thickness"]
    x1 = spec["canopy"]["bubble"]["x1"]
    hinge = (x1, 0.0, fus.top_z(x1, 0.0))
    cpo = make_mesh(n("Canopy"), *canopy.glass_shell(cb["bubble"], gt), origin_spec=hinge,
                    material=M["glass"], parent=body)
    finish(cpo, 60)
    nodes["Canopy"] = cpo
    ws_parts = [(*canopy.glass_shell(cb["windscreen"], gt), "glass")]
    if cfg["frames"]:
        for v, f in cb["frames_ws"]:
            ws_parts.append((v, f, [[BLACK_UV] * len(ff) for ff in f], "frame"))
        fr = [(v, f, [[BLACK_UV] * len(ff) for ff in f], "frame") for v, f in cb["frames_cp"]]
        nodes["CanopyFrame"] = multi(n("CanopyFrame"), fr, hinge, M, cpo)
    nodes["Windscreen"] = multi(n("Windscreen"), ws_parts, (spec["canopy"]["windscreen"]["x0"], 0, 0.8), M, body, 50)

    # --- nozzles
    nz = spec["nozzle"]
    for side, sgn in ((("R",1),("L",-1)) if nz.get("count",2)>1 else (("R",1),)):
        yc = sgn * nz["y"]
        metal, dark = nozzle.nozzle_body(nz, yc, lod)
        parts = [(*p, "nozzle") for p in metal] + [(*p, "dark") for p in dark]
        if lod == 0:
            parts.append((*nozzle.seals(nz, yc), "dark"))
        no = multi(n(f"Nozzle_{side}"), parts, (nz["shroud"]["x0"], yc, nz["z"]), M, body, 50)
        nodes[f"Nozzle_{side}"] = no
        if lod == 0:
            for k in range(nz["petals"]["count"]):
                v, f, u, hp, ax = nozzle.petal(nz, yc, k, cfg)
                po = multi(f"Petal_{side}_{k:02d}", [(v, f, u, "nozzle")], hp, M, no, 50, recalc=True)
                po["hinge_axis"] = [ax[1], ax[2], ax[0]]
                nodes[po.name] = po

    # --- intake detail
    hw66 = fus.params(spec["intake"]["rake_top_x"])["hw"]
    for side, sgn in ((("R",1),("L",-1)) if spec["intake"].get("count",2)>1 else (("R",1),)):
        cvfu = intake.compressor(spec, lod)
        if sgn < 0:
            cvfu = mirror_y(*cvfu)
        nodes[f"IntakeFace_{side}"] = multi(n(f"IntakeFace_{side}"), [(*cvfu, "compressor")],
                                            (spec["intake"]["rake_top_x"]+spec["intake"]["compressor"]["depth"], sgn * spec["intake"]["face_yc"], -0.33), M, body)
        if lod < 2 and "splitter" in spec["intake"]:
            sp = intake.splitter(spec, hw66)
            if sgn < 0:
                sp = mirror_y(*sp)
            nodes[f"Splitter_{side}"] = obj(n(f"Splitter_{side}"), sp, (spec["intake"]["rake_top_x"], sgn * spec["intake"]["face_yc"], -0.35), M["skin"], body, 30)

    if lod == 0 and spec["fuselage"].get("speed_brake",{}).get("kind")!="split_side":
        sbv, sbf = cockpit.speed_brake(fus, spec["fuselage"]["speed_brake"])
        L_ = spec["dims"]["L"]
        sbu = [[(sbv[i][0] / L_, ATLAS["core"][0] + 0.985 * (ATLAS["core"][1] - ATLAS["core"][0]))
                for i in ff] for ff in sbf]
        x0 = spec["fuselage"]["speed_brake"]["x0"]
        nodes["SpeedBrake"] = obj("SpeedBrake", (sbv, sbf, sbu), (x0, 0, fus.top_z(x0, 0)), M["skin"], body, 30)
    if lod == 0:
        nodes["Cockpit"] = multi("Cockpit", cockpit.cockpit(spec), tuple([spec["cockpit"]["dep"][0], 0,
                                 spec["cockpit"]["dep"][1]]), M, body, 30)
        for gname, (org, parts) in cockpit.gear(spec).items():
            if gname.endswith("_R"):
                gr = multi(gname, parts, org, M, body, 40)
                nodes[gname] = gr
                lparts = [(*mirror_y(v, f, u), k) for v, f, u, k in parts]
                gl = gname[:-2] + "_L"
                nodes[gl] = multi(gl, lparts, (org[0], -org[1], org[2]), M, body, 40)
            else:
                nodes[gname] = multi(gname, parts, org, M, body, 40)
        for hp, p in spec["hardpoints"].items():
            empty(f"HardPoint_{hp}", tuple(p), parent=body)
    return nodes


def gl_axis(a, b):
    """Hinge direction a->b, converted spec -> glTF (Y-up, nose -Z)."""
    ba, bb = B(a), B(b)
    d = [bb[i] - ba[i] for i in range(3)]
    L = math.sqrt(sum(c * c for c in d)) or 1.0
    d = [c / L for c in d]
    return [round(d[0], 5), round(d[2], 5), round(-d[1], 5)]


def cockpit_well(spec, can, M):
    cw = spec["cockpit_well"]
    rows = []
    nseg = 10
    for k in range(nseg + 1):
        x = cw["x0"] + (cw["x1"] - cw["x0"]) * k / nseg
        if x < can.bb["x0"]:
            wx0 = can.ws["x0"]
            t = (x - wx0) / (can.bb["x0"] - wx0)
            hw = can.ws["base_half_width"] + t * (can.hw(can.bb["x0"]) - can.ws["base_half_width"])
        else:
            hw = can.hw(x)
        rows.append((x, min(cw["max_hw"], hw - cw["inset"])))
    v, f = [], []
    zb, zt = cw["floor_z"], 2.0
    for x, hw in rows:
        v += [(x, -hw, zb), (x, hw, zb), (x, hw, zt), (x, -hw, zt)]
    for i in range(len(rows) - 1):
        for j in range(4):
            a, b = i * 4 + j, i * 4 + (j + 1) % 4
            f.append([a, b, b + 4, a + 4])
    f.append([3, 2, 1, 0])
    e = (len(rows) - 1) * 4
    f.append([e, e + 1, e + 2, e + 3])
    u = [[BLACK_UV] * len(ff) for ff in f]
    return make_mesh("tmp_well", v, f, u, material=M["tub"])


def main():
    a = parse()
    spec = json.load(open(os.path.join(HERE, "specs", f"{a.jet}.json")))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    geom.set_cg(spec["dims"]["x_cg"])
    M = materials(spec)
    root = empty(spec["name"], (spec["dims"]["x_cg"], 0, 0))
    lods = [int(x) for x in a.lod.split(",")]
    all_nodes = {}
    for lod in lods:
        if lod == 0:
            parent, sfx = root, ""
        else:
            parent = empty(f"LOD{lod}", (spec["dims"]["x_cg"], 0, 0), parent=root)
            sfx = f"_LOD{lod}"
        all_nodes[lod] = build_lod(spec, lod, parent, M, sfx)
        print(f"[build] LOD{lod}: {len(all_nodes[lod])} nodes")
    out_dir = os.path.join(HERE, "out")
    os.makedirs(out_dir, exist_ok=True)
    report = checks.run(spec, all_nodes, root)
    with open(os.path.join(out_dir, f"{a.jet}_checks.json"), "w") as fh:
        json.dump(report, fh, indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, f"{a.jet}.blend"), compress=True)
    if not a.no_export:
        path = os.path.join(ROOT, "public", "models", f"{a.jet}.raw.glb")
        bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=False,
                                  export_yup=True, export_apply=True, export_extras=True,
                                  export_texcoords=True, export_normals=True, export_materials='EXPORT',
                                  export_draco_mesh_compression_enable=False)
        print("[export]", path, os.path.getsize(path))
    print("[checks]", "PASS" if report["pass"] else "FAIL")
    sys.exit(0 if report["pass"] else 3)


if __name__ == "__main__":
    main()
