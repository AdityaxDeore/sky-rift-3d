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

from lib import geom, loft, wing, nozzle, canopy, intake, cockpit, checks, parts  # noqa: E402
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
        "missile": m("Store", "#d9dbd6", 0.45, 0.1),
    }


# ------------------------------------------------------------------ uv helpers
def clamp01(t):
    return max(0.0, min(1.0, t))


UVF = dict(loft.EAGLE_UV)


def wing_uv(x, y, side):
    x0, dx, y0, dy = UVF["wing"]
    u0 = 0.0 if side == 'top' else 0.5
    v0, vh = ATLAS["wing"]
    return (u0 + 0.5 * clamp01((x - x0) / dx), v0 + vh * clamp01((abs(y) - y0) / dy))


def stab_uv(x, y, side):
    x0, dx, y0, dy = UVF["stab"]
    u0 = 0.0 if side == 'top' else 0.25
    v0, vh = ATLAS["tail"]
    return (u0 + 0.25 * clamp01((x - x0) / dx), v0 + vh * clamp01((abs(y) - y0) / dy))


def fin_uv(x, z, side):
    x0, dx, z0, dz = UVF["fin"]
    u0 = 0.5 if side == 'top' else 0.75
    v0, vh = ATLAS["tail"]
    return (u0 + 0.25 * clamp01((x - x0) / dx), v0 + vh * clamp01((z - z0) / dz))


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
        if os.environ.get("DEBUG_BOOL"):
            print("[bool]", target.name, op, c.name, len(target.data.vertices))
    for c in cutters:
        bpy.data.objects.remove(c, do_unlink=True)
    clean(target)


def clean(ob, dist=2e-5):
    """Post-boolean tidy: weld coincident verts, drop degenerate faces/edges, delete loose."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bmesh.ops.dissolve_degenerate(bm, dist=dist, edges=bm.edges)
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()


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


def sides(count):
    return (("R", 1), ("L", -1)) if count > 1 else (("R", 1),)


def mir(vfu, sgn):
    return vfu if sgn > 0 else mirror_y(*vfu)


def mp(p, sgn):
    return (p[0], sgn * p[1], p[2])


# ------------------------------------------------------------------ lifting surfaces
def lifting(nodes, n, M, parents, prefix, surf, le, te, dspan, embed, surfaces, cfg, lod, uv_fn,
            origin, xform=None, span_n=None, keys_extra=(), smooth=35.0):
    """Generic wing-like surface with TE (cove-cut) and LE (full-span chord cut) control
    surfaces. surfaces: [(name, side, xi, d0, d1)] in span coordinate d. xform: optional
    vertex transform (swing wing). parents: {'R': ob, 'L': ob}. Returns {side: ob}."""
    eps = 0.004
    split = lod == 0
    te_s = [s for s in surfaces if s[1] == 'te'] if split else []
    le_s = [s for s in surfaces if s[1] == 'le'] if split else []
    xa_le = le_s[0][2] if le_s else 0.0
    keys = [(-embed, 'n'), (0.0, 'n'), (dspan, 'n')] + list(keys_extra)
    for name, sd, xi, d0, d1 in te_s:
        if d0 > 0:
            keys.append((d0 - eps, 'step'))
        keys.append((d1, 'step'))
    ds = wing.span_stations(keys, span_n or cfg["span"])

    def ext(d):
        xb = 1.0
        for name, sd, xi, d0, d1 in te_s:
            lo = -embed if d0 <= 0 else d0
            if lo - 1e-6 <= d <= d1 + 1e-6:
                xb = xi
        return (xa_le, xb)

    X = xform or (lambda vfu: vfu)
    wv = X(surf.build(ds, ext, cfg["airfoil"], uv_fn))
    out = {}
    for side, sgn in (("R", 1), ("L", -1)):
        wob = obj(n(f"{prefix}_{side}"), mir(wv, sgn), mp(origin, sgn), M["skin"], parents[side], smooth)
        nodes[f"{prefix}_{side}"] = wob
        out[side] = wob
        for name, sd, xi, d0, d1 in te_s + le_s:
            lo = (-0.08 if d0 <= 0 else d0)
            hi = d1
            xr = (xi, 1.0) if sd == 'te' else (0.0, xi)
            nsp = max(3, cfg["span"] // 3) if sd == 'te' else max(4, cfg["span"] // 2)
            dsc = wing.span_stations([(lo, 'n'), (hi, 'n')] + [(k, 'n') for k, kk in keys_extra
                                                                if lo < k < hi], nsp)
            cv_ = X(surf.build(dsc, lambda d, xr=xr: xr, max(4, cfg["airfoil"] // 3), uv_fn))
            h0 = surf.point(le(lo) + xi * (te(lo) - le(lo)), lo, 0.0)
            h1 = surf.point(le(hi) + xi * (te(hi) - le(hi)), hi, 0.0)
            if xform:
                hp = xform(([h0, h1], [], []))[0]
                h0, h1 = hp[0], hp[1]
            cv_ = mir(cv_, sgn)
            h0, h1 = mp(h0, sgn), mp(h1, sgn)
            cob = obj(n(f"{name}_{side}"), cv_, h0, M["skin"], wob)
            cob["hinge_axis"] = gl_axis(h0, h1)
            nodes[f"{name}_{side}"] = cob
    return out


def surfaces_of(w, dspan, cd=1.0):
    out = []
    for s in w.get("surfaces", []):
        sd = s.get("side", "te")
        if sd not in ("te", "le"):
            continue   # spoilers: panel lines only
        if sd == "le":
            d0, d1 = 0.0, dspan   # LE surfaces are modelled full span (chord cut must be continuous)
        else:
            d0, d1 = s["eta"][0] * dspan, s["eta"][1] * dspan
        out.append((s["name"], sd, s["xi"], d0, d1))
    return out


def build_fin(nodes, n, M, fn, prefix, parents, cfg, lod, down=False, name_single=None):
    cant = math.radians(fn["cant_deg"])
    h = fn["height"]
    tls = math.tan(math.radians(fn["le_sweep_deg"]))
    rt, rb = fn.get("round_top", 0.0), fn.get("round_bottom", 0.0)

    def rf(d):
        """chord factor for rounded tip/bottom corners (elliptic, floor 15 %)."""
        f = 1.0
        if rt > 0 and d > h - rt:
            u = min(1.0, (d - (h - rt)) / rt)
            f *= 1 - 0.85 * (1 - math.sqrt(max(0.0, 1 - u * u)))
        if rb > 0 and d < rb:
            u = min(1.0, (rb - d) / rb)
            f *= 1 - 0.6 * (1 - math.sqrt(max(0.0, 1 - u * u)))
        return f
    f_le0 = lambda d: fn["root_le_x"] + d * tls
    f_te0 = lambda d: fn["root_le_x"] + fn["root_chord"] + d / h * (h * tls + fn["tip_chord"] - fn["root_chord"])
    f_le = lambda d: 0.5 * (f_le0(d) + f_te0(d)) - 0.5 * (f_te0(d) - f_le0(d)) * rf(d)
    f_te = lambda d: 0.5 * (f_le0(d) + f_te0(d)) + 0.5 * (f_te0(d) - f_le0(d)) * rf(d)
    es = (math.sin(cant), -math.cos(cant)) if down else (math.sin(cant), math.cos(cant))
    en = (math.cos(cant), math.sin(cant)) if down else (math.cos(cant), -math.sin(cant))
    out = {}
    rd = fn.get("rudder") if lod == 0 else None
    r0 = r1 = 0.0
    fkeys = [(-fn["root_embed"], 'n'), (0.0, 'n'), (h, 'n')]
    if rt > 0:
        fkeys += [(h - rt * k / 4, 'n') for k in range(1, 4)]
    if rb > 0:
        fkeys += [(rb * k / 3, 'n') for k in range(1, 3)]
    if rd:
        r0, r1 = rd["eta"][0] * h, rd["eta"][1] * h
        fkeys += [(r0 - 0.004, 'step'), (r1, 'step')]
    fsurf = wing.Surface(f_le, f_te, lambda d: fn["tc"], fn["y"], fn["root_z"], es, en, fn["te_thickness"])
    fds = wing.span_stations(fkeys, cfg["fin_span"] + (4 if rt else 0))
    f_ext = (lambda d: (0.0, rd["xi"]) if (rd and r0 - 1e-6 <= d <= r1 + 1e-6) else (0.0, 1.0))
    fv = fsurf.build(fds, f_ext, cfg["airfoil"], lambda p, s: fin_uv(p[0], abs(p[2]) if not down else 0.5, s))
    for side, sgn in sides(fn.get("count", 2)):
        nm = name_single if (name_single and fn.get("count", 2) == 1) else f"{prefix}_{side}"
        fo = obj(n(nm), mir(fv, sgn), (fn["root_le_x"], sgn * fn["y"], fn["root_z"]), M["skin"], parents[side])
        nodes[nm] = fo
        out[side] = fo
        if rd:
            dsr = wing.span_stations([(r0, 'n'), (r1, 'n')], 4)
            rv = fsurf.build(dsr, lambda d: (rd["xi"], 1.0), max(4, cfg["airfoil"] // 3),
                             lambda p, s: fin_uv(p[0], p[2], s))
            h0 = fsurf.point(f_le(r0) + rd["xi"] * (f_te(r0) - f_le(r0)), r0, 0.0)
            h1 = fsurf.point(f_le(r1) + rd["xi"] * (f_te(r1) - f_le(r1)), r1, 0.0)
            rn = "Rudder" if nm == name_single else f"Rudder_{side}"
            ro = obj(n(rn), mir(rv, sgn), mp(h0, sgn), M["skin"], fo)
            ro["hinge_axis"] = gl_axis(mp(h0, sgn), mp(h1, sgn))
            nodes[rn] = ro
    return out


# ------------------------------------------------------------------ the jet
def build_lod(spec, lod, parent, M, sfx):
    cfg = spec["lod"][f"lod{lod}"]
    L = spec["dims"]["L"]
    xcg = spec["dims"]["x_cg"]
    fus = loft.Fuselage(spec)
    nodes = {}
    n = lambda s: s + sfx
    it = spec.get("intake", {})
    nint = it.get("count", 2)

    # --- body: core loft U trunks U booms - duct cavities - cockpit well
    rings, xs, uv = fus.build(cfg["ring"], cfg["rings"])
    body = make_mesh(n("Body"), *loft_mesh(rings, uv, cap_uv=BLACK_UV), origin_spec=(xcg, 0, 0),
                     material=[M["skin"], M["tub"]], parent=parent)
    geom.recalc_normals(body)
    unions = []
    if "stations" in it.get("trunk", {}):
        tv = intake.trunk(spec, cfg["trunk_ring"], cfg["trunk_rings"], L)
        unions.append(make_mesh("tmp_trunkR", *tv, material=M["skin"]))
        if nint > 1:
            unions.append(make_mesh("tmp_trunkL", *mirror_y(*tv), material=M["skin"]))
    bm = spec.get("booms")
    if bm:
        tl = loft.TubeLoft(bm["stations"])
        bxs = tl.xs_for(cfg["boom_rings"])
        brings = [tl.ring(x, cfg["boom_ring"]) for x in bxs]
        last = bm["stations"][-1]
        brings.append([(bm["tip_x"], last[1], 0.5 * (last[3] + last[4]))] * cfg["boom_ring"])
        bxs.append(bm["tip_x"])
        v0, vh = ATLAS["boom"]
        bN = cfg["boom_ring"]
        bv = loft_mesh(brings, lambda i, j: (bxs[i] / L, v0 + vh * fold(j / bN)), cap_uv=BLACK_UV)
        unions.append(make_mesh("tmp_boomR", *bv, material=M["skin"]))
        if bm.get("count", 2) > 1:
            unions.append(make_mesh("tmp_boomL", *mirror_y(*bv), material=M["skin"]))
    for o in unions:
        geom.recalc_normals(o)
    if unions:
        boolean(body, unions, 'UNION')
    cutters = []
    if "cavity" in it:
        cv = intake.cavity(spec, max(12, cfg["trunk_ring"]), max(4, cfg["trunk_rings"] // 2))
        if nint > 1:
            # both ducts in one cutter: the exact solver collapsed the tomcat body when the
            # mirrored cavity was subtracted as a second operation
            cv = merge([cv, mirror_y(*cv)])
        cutters.append(make_mesh("tmp_cav", *cv, material=M["skin"]))
    can = canopy.Canopy(spec, fus)
    if cfg["cockpit"]:
        cutters.append(cockpit_well(spec, can, M))
    for o in cutters:
        geom.recalc_normals(o)
    boolean(body, cutters, 'DIFFERENCE')
    finish(body, spec["fuselage"].get("smooth_deg", 40.0))
    nodes["Body"] = body
    both = {"R": body, "L": body}

    # --- strakes / LERX (separate nodes buried in the body side)
    for key in ("strake", "lerx"):
        if key in spec:
            sv = parts.strake(spec[key], L, 18 if lod == 0 else 6, 6 if lod == 0 else 2)
            for side, sgn in sides(2):
                nodes[f"LERX_{side}"] = obj(n(f"LERX_{side}"), mir(sv, sgn),
                                            (spec[key]["planform"][0][0], sgn * spec[key]["root_y"], 0.0),
                                            M["skin"], body, 30)

    # --- wings
    w = spec["wing"]
    kind = w.get("kind", "standard")
    if kind == "swing_outer_panel":
        build_swing(spec, nodes, n, M, body, cfg, lod)
    elif kind == "straight_segmented":
        build_segmented(spec, nodes, n, M, both, cfg, lod)
    else:
        dih = math.radians(w["dihedral_deg"])
        span = w["tip_y"] - w["root_y"]
        c45 = w.get("tip_chamfer", 0.0) * math.cos(math.radians(45))
        dk = (span - c45) if c45 > 0 else span * 0.999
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
        dspan = span / cd
        extra = [(dk / cd, 'n')] if c45 > 0 else []
        wobs = lifting(nodes, n, M, both, "Wing", surf, w_le, w_te, dspan, w["root_embed"] / cd,
                       surfaces_of(w, dspan), cfg, lod, lambda p, s: wing_uv(p[0], p[1], s),
                       (w["root_le_x"], w["root_y"], w["z"]), keys_extra=extra)
        if "tip_rail" in w and lod < 2:
            tip = surf.point(w_le(dspan), dspan, 0.0)
            rv, (ryc, rzb) = parts.tip_rail(w, tip[2], L, w_le(dspan), w_te(dspan))
            st = spec.get("stores", {}).get(w["tip_rail"].get("store", "SRAAM"))
            for side, sgn in sides(2):
                ro = obj(n(f"Pylon_Tip_{side}"), mir(rv, sgn), (w_le(dspan), sgn * ryc, tip[2]), M["skin"],
                         wobs[side], 30)
                nodes[f"Pylon_Tip_{side}"] = ro
                if st and lod == 0:
                    r = st["diameter"] / 2
                    xn = 0.5 * (w_le(dspan) + w_te(dspan)) - 0.5 * st["length"] - 0.25
                    mv = parts.missile(st, xn, ryc, rzb - r + 0.006)
                    nodes[f"Store_Tip_{side}"] = multi(n(f"Store_Tip_{side}"), [(*mir(mv, sgn), "missile")],
                                                       (xn, sgn * ryc, rzb - r), M, ro, 40, recalc=True)

    # --- stabs
    st = spec["stab"]
    sspan = st["tip_y"] - st["root_y"]
    tl50 = math.tan(math.radians(st["le_sweep_deg"]))
    dt = st.get("dogtooth", {"eta": 0.0, "le_step": 0.0})
    d_dt = dt["eta"] * sspan
    eps = 0.004
    has_dt = dt["le_step"] > 0 and d_dt > 0
    s_le = lambda d: st["root_le_x"] + d * tl50 + (dt["le_step"] if (has_dt and d < d_dt - eps / 2) else 0.0)
    s_te0 = st["root_le_x"] + st["root_chord"]
    s_te1 = st["root_le_x"] + sspan * tl50 + st["tip_chord"]
    s_te = lambda d: s_te0 + d / sspan * (s_te1 - s_te0)
    s_tc = lambda d: st["tc_root"] + clamp01(d / sspan) * (st["tc_tip"] - st["tc_root"])
    sdih = math.radians(st.get('dihedral_deg', 0))
    ssurf = wing.Surface(s_le, s_te, s_tc, st["root_y"], st["z"], (math.cos(sdih), math.sin(sdih)),
                         (-math.sin(sdih), math.cos(sdih)), st["te_thickness"])
    if st.get("all_moving", True):
        skeys = [(-st["root_embed"], 'n'), (0.0, 'n'), (sspan, 'n')]
        if lod < 2 and has_dt:
            skeys.append((d_dt - eps, 'step'))
        sds = wing.span_stations(skeys, max(3, cfg["span"] * 2 // 3))
        sv = ssurf.build(sds, lambda d: (0.0, 1.0), cfg["airfoil"], lambda p, s: stab_uv(p[0], p[1], s))
        piv = (st["root_le_x"] + st["pivot_xi"] * st["root_chord"], st["root_y"], st["z"])
        for side, sgn in sides(2):
            o = obj(n(f"Stab_{side}"), mir(sv, sgn), mp(piv, sgn), M["skin"], body)
            o["hinge_axis"] = [1.0 * sgn, 0.0, 0.0]
            nodes[f"Stab_{side}"] = o
    else:
        el = st["elevator"]
        lifting(nodes, n, M, both, "Stab", ssurf, s_le, s_te, sspan / math.cos(sdih), st["root_embed"],
                [("Elevator", "te", el["xi"], el["eta"][0] * sspan, el["eta"][1] * sspan)], cfg, lod,
                lambda p, s: stab_uv(p[0], p[1], s), (st["root_le_x"], st["root_y"], st["z"]),
                span_n=max(3, cfg["span"] * 2 // 3))

    # --- fins (+ ventral fins)
    fn = spec["fins"]
    fpar = both
    if fn.get("kind") == "h_tail_on_stab_tips":
        fpar = {"R": nodes["Stab_R"], "L": nodes["Stab_L"]}
    build_fin(nodes, n, M, fn, "Fin", fpar, cfg, lod, name_single="Fin")
    if "ventral_fins" in spec and lod < 2:
        vf = dict(spec["ventral_fins"])
        vf.setdefault("height", vf.get("span", 0.7))
        vf.setdefault("le_sweep_deg", 35.0)
        vf.setdefault("te_thickness", 0.006)
        vf["rudder"] = None
        vf["count"] = 2
        build_fin(nodes, n, M, vf, "VentralFin", both, cfg, lod, down=True)

    # --- canopy + windscreen
    cb = can.build(cfg["canopy_ring"], cfg["canopy_len"])
    cpy = spec["canopy"]
    gt = cpy["glass_thickness"]
    x1 = cpy["bubble"]["x1"]
    hinge = (x1, 0.0, fus.top_z(x1, 0.0))
    cpo = make_mesh(n("Canopy"), *canopy.glass_shell(cb["bubble"], gt), origin_spec=hinge,
                    material=M["glass"], parent=body)
    finish(cpo, 60)
    nodes["Canopy"] = cpo
    ws_parts = [(*canopy.glass_shell(cb["windscreen"], gt), "glass")]
    if cfg["frames"]:
        if not cpy.get("frameless"):
            for v, f in cb["frames_ws"]:
                ws_parts.append((v, f, [[BLACK_UV] * len(ff) for ff in f], "frame"))
        fr = [(v, f, [[BLACK_UV] * len(ff) for ff in f], "frame") for v, f in cb["frames_cp"]]
        bow = cpy["bubble"].get("mid_bow_x")
        if bow:
            k = min(range(len(cb["xs"])), key=lambda i: abs(cb["xs"][i] - bow))
            ring = [(p[0], p[1], p[2] + 0.004) for p in cb["bubble"][k]]
            v, f = geom.tube(ring, 0.035, 6)
            fr.append((v, f, [[BLACK_UV] * len(ff) for ff in f], "frame"))
        nodes["CanopyFrame"] = multi(n("CanopyFrame"), fr, hinge, M, cpo)
    nodes["Windscreen"] = multi(n("Windscreen"), ws_parts, (cpy["windscreen"]["x0"], 0, 0.8), M, body, 50)

    # --- nozzles / engines
    nz = spec["nozzle"]
    nk = nz.get("kind", "round")
    if nk == "fixed_tailpipe_plug":
        build_pods(spec, nodes, n, M, body, cfg, lod)
    elif nk == "rectangular_2d":
        for side, sgn in sides(nz.get("count", 2)):
            yc = sgn * nz["y"]
            metal, dark = parts.nozzle2d_body(nz, yc, L, lod)
            ps = [(*p, "nozzle") for p in metal] + [(*p, "dark") for p in dark]
            no = multi(n(f"Nozzle_{side}"), ps, (nz["box_start_x"], yc, nz["z"]), M, body, 50, recalc=False)
            nodes[f"Nozzle_{side}"] = no
            if lod < 2:
                for k, up in enumerate((True, False)):
                    v, f, u, hp = parts.flap2d(nz, yc, up, lod)
                    nm = f"Petal_{side}_{k:02d}" if lod == 0 else n(f"Flap2D_{side}_{k}")
                    po = multi(nm, [(v, f, u, "nozzle")], hp, M, no, 50, recalc=True)
                    po["hinge_axis"] = [0.0, 0.0, -1.0 * sgn]
                    nodes[nm] = po
    else:
        single = nz.get("count", 2) == 1
        for side, sgn in sides(nz.get("count", 2)):
            yc = sgn * nz["y"]
            metal, dark = nozzle.nozzle_body(nz, yc, lod)
            ps = [(*p, "nozzle") for p in metal] + [(*p, "dark") for p in dark]
            if lod == 0:
                ps.append((*nozzle.seals(nz, yc), "dark"))
            nn = f"Nozzle_{side}"
            no = multi(n(nn), ps, (nz["shroud"]["x0"], yc, nz["z"]), M, body, 50)
            nodes[nn] = no
            if lod == 0:
                for k in range(nz["petals"]["count"]):
                    v, f, u, hp, ax = nozzle.petal(nz, yc, k, cfg)
                    po = multi(f"Petal_{side}_{k:02d}", [(v, f, u, "nozzle")], hp, M, no, 50, recalc=True)
                    po["hinge_axis"] = [ax[1], ax[2], ax[0]]
                    nodes[po.name] = po

    # --- beaver tail (tomcat) carrying the speed brake
    bt = spec["fuselage"].get("beaver_tail")
    if bt:
        bv = parts.beaver_tail(bt, L, fus.x_end - 0.4)
        bto = obj(n("BeaverTail"), bv, (fus.x_end, 0, bt["stations"][0]["z"]), M["skin"], body, 40)
        nodes["BeaverTail"] = bto
        sb = bt.get("speed_brakes")
        if sb and lod == 0:
            s0, s1 = bt["stations"]
            zt = lambda x: plin_bt(bt, x)
            hw = sb["half_width"]
            v, f = [], []
            P = [(sb["x0"], -hw), (sb["x1"], -hw * 0.8), (sb["x1"], hw * 0.8), (sb["x0"], hw)]
            for dz in (0.0, 0.025):
                for x, y in P:
                    v.append((x, y, zt(x) - 0.004 + dz))
            f = [[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]
            u = [[(sb["x0"] / L, ATLAS["core"][0] + 0.985 * (ATLAS["core"][1] - ATLAS["core"][0]))] * 4 for _ in f]
            so = obj("SpeedBrake", (v, f, u), (sb["x0"], 0, zt(sb["x0"])), M["skin"], bto, 30)
            so["hinge_axis"] = [0.0, 0.0, 1.0]
            nodes["SpeedBrake"] = so

    # --- intake detail
    if it.get("compressor") or it.get("splitter"):
        x_ref = it["rake_top_x"]
        hw66 = fus.params(x_ref)["hw"]
        for side, sgn in sides(nint):
            if it.get("compressor"):
                cvfu = mir(intake.compressor(spec, lod), sgn)
                nodes[f"IntakeFace_{side}"] = multi(n(f"IntakeFace_{side}"), [(*cvfu, "compressor")],
                                                    (x_ref + it["compressor"]["depth"], sgn * it["face_yc"], -0.33), M, body)
            if lod < 2 and it.get("splitter"):
                sp = mir(intake.splitter(spec, hw66), sgn)
                nodes[f"Splitter_{side}"] = obj(n(f"Splitter_{side}"), sp, (x_ref, sgn * it["face_yc"], -0.35),
                                                M["skin"], body, 30)

    # --- gun (warthog)
    if "gun" in spec:
        gv = parts.gun(spec["gun"], L, lod)
        nodes["Gun"] = multi(n("Gun"), [(*gv, "dark")], tuple(spec["gun"]["centre"]), M, body, 40, recalc=True)

    # --- speed brake (dorsal / split side)
    sbk = spec["fuselage"].get("speed_brake")
    if lod == 0 and sbk:
        if sbk.get("kind") == "split_side":
            nodes["SpeedBrake"] = split_brake(spec, fus, sbk, M, body, L)
        else:
            sbv, sbf = cockpit.speed_brake(fus, sbk)
            sbu = [[(sbv[i][0] / L, ATLAS["core"][0] + 0.985 * (ATLAS["core"][1] - ATLAS["core"][0]))
                    for i in ff] for ff in sbf]
            x0 = sbk["x0"]
            nodes["SpeedBrake"] = obj("SpeedBrake", (sbv, sbf, sbu), (x0, 0, fus.top_z(x0, 0)), M["skin"], body, 30)
    if lod == 0:
        cp_parts = cockpit.cockpit(spec)
        if spec["cockpit"].get("seats", 1) > 1 and "rio_tub_x" in spec["cockpit"]:
            s2 = json.loads(json.dumps(spec))
            s2["cockpit"]["dep"] = [spec["cockpit"]["rio_tub_x"], spec["cockpit"]["dep"][1] + 0.03]
            cp_parts += cockpit.cockpit(s2)
        nodes["Cockpit"] = multi("Cockpit", cp_parts, tuple([spec["cockpit"]["dep"][0], 0,
                                 spec["cockpit"]["dep"][1]]), M, body, 30)
        for gname, (org, gparts) in cockpit.gear(spec).items():
            gp = spec["gear"][gname].get("parent")
            if gname.endswith("_R"):
                nodes[gname] = multi(gname, gparts, org, M, nodes.get(gp, body), 40)
                lparts = [(*mirror_y(v, f, u), k) for v, f, u, k in gparts]
                gl = gname[:-2] + "_L"
                nodes[gl] = multi(gl, lparts, (org[0], -org[1], org[2]), M,
                                  nodes.get(gp[:-2] + "_L", body) if gp else body, 40)
            else:
                nodes[gname] = multi(gname, gparts, org, M, nodes.get(gp, body), 40)
        for hp, p in spec["hardpoints"].items():
            if isinstance(p, list):
                empty(f"HardPoint_{hp}", tuple(p), parent=body)
    return nodes


def plin_bt(bt, x):
    s0, s1 = bt["stations"]
    t = clamp01((x - s0["x"]) / (s1["x"] - s0["x"]))
    return s0["z"] + s0["thickness"] / 2 + t * (s1["z"] + s1["thickness"] / 2 - s0["z"] - s0["thickness"] / 2)


def split_brake(spec, fus, sb, M, body, L):
    """Two clamshell plates hugging the aft fuselage sides (one node, plan 3.2)."""
    V, F, U = [], [], []
    nx = 6
    for sgn in (1, -1):
        rows = []
        for i in range(nx + 1):
            x = sb["x0"] + (sb["x1"] - sb["x0"]) * i / nx
            hw = fus.params(min(x, fus.x_end))["hw"]
            rows.append((x, hw - 0.01))
        off = len(V)
        h = sb["half_width"]
        for (x, y) in rows:
            for yy in (y, y + 0.035):
                for z in (-h, h):
                    V.append((x, sgn * yy, z))
        for i in range(nx):
            a = off + i * 4
            b = a + 4
            # quad strips: 0 inner-low,1 inner-high,2 outer-low,3 outer-high
            for (p, q) in ((0, 1), (1, 3), (3, 2), (2, 0)):
                F.append([a + p, a + q, b + q, b + p])
        F.append([off + 0, off + 2, off + 3, off + 1])
        e = off + nx * 4
        F.append([e + 1, e + 3, e + 2, e + 0])
    U = [[(sb["x0"] / L, ATLAS["core"][0] + 0.5 * (ATLAS["core"][1] - ATLAS["core"][0]))] * len(f) for f in F]
    ob = obj("SpeedBrake", (V, F, U), (sb["x0"], 0, 0), M["skin"], body, 30)
    ob["kind"] = "split_side"
    return ob


def build_swing(spec, nodes, n, M, body, cfg, lod):
    """F-14: fixed glove (Glove_L/R) + outer panel on WingPivot_L/R (built at the 20 deg pose)."""
    g = spec["glove"]
    w = spec["wing"]
    (lx0, ly0), (lx1, ly1) = g["le_root"], g["le_tip"]
    (tx0, _), (tx1, _) = g["te_root"], g["te_tip"]
    gs = ly1 - ly0
    g_le = lambda d: lx0 + d / gs * (lx1 - lx0)
    g_te = lambda d: tx0 + d / gs * (tx1 - tx0)
    gsurf = wing.Surface(g_le, g_te, lambda d: g["tc"], ly0, g["z"], (1.0, 0.0), (0.0, 1.0), 0.008)
    gds = wing.span_stations([(-g["root_embed"], 'n'), (0.0, 'n'), (gs, 'n')], max(3, cfg["span"] // 2))
    gv = gsurf.build(gds, lambda d: (0.0, 1.0), cfg["airfoil"], lambda p, s: wing_uv(p[0], p[1], s))
    for side, sgn in sides(2):
        nodes[f"Glove_{side}"] = obj(n(f"Glove_{side}"), mir(gv, sgn), (lx0, sgn * ly0, g["z"]), M["skin"], body)
    px, py = w["pivot"]
    sweep = math.radians(w["sweep_deg"]["min"])
    Lp = w["panel_length"]
    fc = w["pivot_chord_fraction"]
    dspan = Lp * math.cos(sweep)          # panel axis projected on y at the 20 deg pose
    chord = lambda d: w["root_chord"] + clamp01(d / dspan) * (w["tip_chord"] - w["root_chord"])
    axis = lambda d: px + d * math.tan(sweep)
    p_le = lambda d: axis(d) - fc * chord(d)
    p_te = lambda d: axis(d) + (1 - fc) * chord(d)
    p_tc = lambda d: w["tc_root"] + clamp01(d / dspan) * (w["tc_tip"] - w["tc_root"])
    surf = wing.Surface(p_le, p_te, p_tc, py, w["z"], (1.0, 0.0), (0.0, 1.0), w["te_thickness"])
    pivots = {}
    for side, sgn in sides(2):
        pe = empty(n(f"WingPivot_{side}"), (px, sgn * py, w["z"]), parent=body)
        pe["sweep_deg"] = [w["sweep_deg"]["min"], w["sweep_deg"]["max"]]
        pe["hinge_axis"] = [0.0, 1.0, 0.0]
        nodes[f"WingPivot_{side}"] = pe
        pivots[side] = pe
    lifting(nodes, n, M, pivots, "Wing", surf, p_le, p_te, dspan, -w["root_embed_s"] * math.cos(sweep),
            surfaces_of(w, dspan), cfg, lod, lambda p, s: wing_uv(p[0], p[1], s), (px, py, w["z"]))


def build_segmented(spec, nodes, n, M, parents, cfg, lod):
    """A-10: straight wing, flat centre section, 7 deg outer panel, drooped Hoerner tip, gear pods."""
    w = spec["wing"]
    segs_spec = w["segments"]
    y0 = w["root_y"]
    ybr = segs_spec[0]["y"][1]
    tipc = w["tips"]
    a1 = math.radians(segs_spec[1]["dihedral_deg"])
    a2 = math.radians(tipc["droop_deg"])
    d_br = ybr - y0
    l_tip = tipc["length"]
    l_out = (w["tip_y"] - ybr - l_tip * math.cos(a2)) / math.cos(a1)
    d_tip = d_br + l_out
    dspan = d_tip + l_tip
    segs = [(0.0, 0.0), (d_br, a1), (d_tip, a2)]
    c0, c1 = w["root_chord"], w["tip_chord"]
    chord = lambda d: c0 + clamp01(d / d_tip) * (c1 - c0) - (0.25 * c1 * ((d - d_tip) / l_tip) ** 2 if d > d_tip else 0.0)
    w_le = lambda d: w["root_le_x"] + (0.12 * c1 * ((d - d_tip) / l_tip) ** 2 if d > d_tip else 0.0)
    w_te = lambda d: w_le(d) + chord(d) if d <= d_tip else w["root_le_x"] + chord(d) + 0.12 * c1 * ((d - d_tip) / l_tip) ** 2
    w_tc = lambda d: (w["tc_root"] + clamp01(d / d_tip) * (w["tc_tip"] - w["tc_root"])) * (
        1.0 - 0.45 * clamp01((d - d_tip) / l_tip))
    surf = parts.BentSurface(w_le, w_te, w_tc, y0, w["z"], segs, w["te_thickness"])
    extra = [(d_br, 'n'), (d_tip, 'n'), (d_tip + 0.5 * l_tip, 'n')]
    sfs = surfaces_of(w, dspan)
    wobs = lifting(nodes, n, M, parents, "Wing", surf, w_le, w_te, dspan, w["root_embed"], sfs, cfg, lod,
                   lambda p, s: wing_uv(p[0], p[1], s), (w["root_le_x"], y0, w["z"]), keys_extra=extra,
                   span_n=cfg["span"] + 4)
    gp = w.get("gear_pods")
    if gp:
        gv = parts.tube_rows(gp["stations"], 20 if lod == 0 else 10, spec["dims"]["L"], "trunk")
        for side, sgn in sides(2):
            nodes[f"GearPod_{side}"] = obj(n(f"GearPod_{side}"), mir(gv, sgn), (gp["x0"], sgn * gp["y"], gp["zt"]),
                                           M["skin"], wobs[side], 40)


def build_pods(spec, nodes, n, M, body, cfg, lod):
    """A-10: top-mounted podded engines on airfoil pylons, fan face, fixed plug tailpipe."""
    L = spec["dims"]["L"]
    nc = spec["intake"]["nacelle"]
    py = spec["intake"]["pylon"]
    nz = spec["nozzle"]
    shell = parts.nacelle_closed(nc, L, lod)
    _, fan = parts.nacelle(nc, L, lod)
    pv = parts.strut(py["x0"], py["x1"], tuple(py["root"]), tuple(py["tip"]), py["thickness"],
                     10 if lod == 0 else 4, embed=(0.25, 0.25))
    for side, sgn in sides(2):
        po = obj(n(f"Pylon_Eng_{side}"), mir(pv, sgn), (py["x0"], sgn * py["root"][0], py["root"][1]), M["skin"],
                 body, 30)
        nodes[f"Pylon_Eng_{side}"] = po
        org = (nc["x0"], sgn * nc["centre_y"], nc["centre_z"])
        sv = shell
        na = multi(n(f"Nacelle_{side}"), [(*mir(sv, sgn), "skin")], org, M, po, 40, recalc=True)
        nodes[f"Nacelle_{side}"] = na
        if lod < 2:
            nodes[f"IntakeFace_{side}"] = multi(n(f"IntakeFace_{side}"), [(*mir(fan, sgn), "compressor")],
                                                (nc["fan"]["x"], sgn * nc["centre_y"], nc["centre_z"]), M, na, 40)
        metal, dark = parts.plug_nozzle(nz, sgn * nc["centre_y"], nc["centre_z"], nz["x_exit"], lod)
        ps = [(*p, "nozzle") for p in metal] + [(*p, "dark") for p in dark]
        nodes[f"Nozzle_{side}"] = multi(n(f"Nozzle_{side}"), ps, (nz["x_exit"], sgn * nc["centre_y"], nc["centre_z"]),
                                        M, na, 50)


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
    UVF.update(loft.uv_frames(spec))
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
