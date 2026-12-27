"""Build gates (plan G2): contact <= 2 mm to parent, bbox +-2 %, closed shells manifold
with outward normals, tri budgets per LOD, node naming, section deviation vs the spec table."""
import math
import bpy
import bmesh
from mathutils.bvhtree import BVHTree
from . import geom, loft

CONTACT_MAX = 0.002
CLOSED_PREFIX = ("Body", "Wing_", "Flap_", "Aileron_", "Stab_", "Fin_", "Rudder_", "SpeedBrake",
                 "Splitter_", "Petal_")
REQUIRED = ["Body", "Canopy", "CanopyFrame", "Windscreen", "Wing_L", "Wing_R", "Aileron_L", "Aileron_R",
            "Flap_L", "Flap_R", "Stab_L", "Stab_R", "Fin_L", "Fin_R", "Rudder_L", "Rudder_R",
            "Nozzle_L", "Nozzle_R", "SpeedBrake", "Cockpit", "Gear_Nose", "Gear_L", "Gear_R"]


def required(spec):
    """Runtime contract (plan 10.4) adapted to the jet's layout: control surfaces from the wing
    spec, single fin -> Fin/Rudder, nozzle count, speed brake only where the jet has one."""
    req = ["Body", "Canopy", "CanopyFrame", "Windscreen", "Wing_L", "Wing_R", "Stab_L", "Stab_R",
           "Cockpit", "Gear_Nose", "Gear_L", "Gear_R"]
    for s in spec["wing"].get("surfaces", []):
        if s.get("side", "te") in ("te", "le"):
            req += [s["name"] + "_L", s["name"] + "_R"]
    fn = spec["fins"]
    if fn.get("count", 2) == 1:
        req += ["Fin", "Rudder"]
    else:
        req += ["Fin_L", "Fin_R", "Rudder_L", "Rudder_R"]
    req += ["Nozzle_R"] + (["Nozzle_L"] if spec["nozzle"].get("count", 2) > 1 else [])
    f = spec["fuselage"]
    if f.get("speed_brake") or f.get("beaver_tail", {}).get("speed_brakes"):
        req.append("SpeedBrake")
    if spec["wing"].get("kind") == "swing_outer_panel":
        req += ["WingPivot_L", "WingPivot_R", "Glove_L", "Glove_R"]
    return req


def mesh_parent(ob):
    p = ob.parent
    while p is not None and p.type != 'MESH':
        p = p.parent
    return p


def wbm(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    return bm


def tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def mesh_children(root):
    out = []
    stack = list(root.children)
    while stack:
        o = stack.pop()
        if o.name.startswith("LOD"):
            continue
        if o.type == 'MESH':
            out.append(o)
        stack.extend(o.children)
    return out


def contact(child, parent):
    bc, bp = wbm(child), wbm(parent)
    tc, tp = BVHTree.FromBMesh(bc), BVHTree.FromBMesh(bp)
    if tc.overlap(tp):
        d = 0.0
    else:
        d = min(tp.find_nearest(v.co)[3] for v in bc.verts)
        d = min(d, min(tc.find_nearest(v.co)[3] for v in bp.verts))
    bc.free()
    bp.free()
    return d


def slice_x(ob, xs):
    """Cross-section points (spec y, z) of a mesh at spec station xs."""
    bm = wbm(ob)
    Y = geom.XCG - xs
    pts = []
    for e in bm.edges:
        a, b = e.verts[0].co, e.verts[1].co
        if (a.y - Y) * (b.y - Y) <= 0 and abs(a.y - b.y) > 1e-9:
            t = (Y - a.y) / (b.y - a.y)
            pts.append((a.x + t * (b.x - a.x), a.z + t * (b.z - a.z)))
    bm.free()
    return pts


def run(spec, all_nodes, root):
    bpy.context.view_layer.update()
    rep = {"jet": spec["id"], "contact": {}, "bbox": {}, "manifold": {}, "normals": {},
           "tris": {}, "naming": {}, "sections": [], "fail": []}
    lod0 = all_nodes.get(0, {})

    # --- contact: every mesh whose parent is a mesh
    for name, ob in lod0.items():
        par = mesh_parent(ob) if ob.type == 'MESH' else None
        if par is None:
            continue
        d = contact(ob, par)
        rep["contact"][name] = {"parent": par.name, "dist_mm": round(d * 1000, 3)}
        if d > CONTACT_MAX:
            rep["fail"].append(f"contact {name}->{par.name} {d*1000:.1f} mm")

    # --- bbox (LOD0, gear excluded) in spec frame
    dims = spec["dims"]
    tol = dims["tol"]
    xs, ys, zs = [], [], []
    gear_z = []
    for name, ob in lod0.items():
        if ob.type != 'MESH':
            continue
        for v in ob.data.vertices:
            w = ob.matrix_world @ v.co
            s = geom.S(w)
            if name.startswith("Gear_"):
                gear_z.append(s[2])
                continue
            if name.startswith("Store_"):
                continue   # stores ride outside the plan dims (span is to the rail outer face)
            xs.append(s[0])
            ys.append(s[1])
            zs.append(s[2])
    if xs:
        meas = {"L": max(xs) - min(xs), "span": max(ys) - min(ys), "H": max(zs) - dims["z_ground"]}
        for k, v in meas.items():
            err = v / dims[k] - 1
            rep["bbox"][k] = {"spec": dims[k], "mesh": round(v, 4), "err_pct": round(err * 100, 2)}
            if abs(err) > tol:
                rep["fail"].append(f"bbox {k} {v:.3f} vs {dims[k]} ({err*100:+.2f}%)")
        rep["bbox"]["nose_x"] = round(min(xs), 4)
    if gear_z:
        gz = min(gear_z)
        rep["bbox"]["gear_contact_z"] = round(gz, 4)
        if abs(gz - dims["z_ground"]) > 0.01:
            rep["fail"].append(f"gear ground plane {gz:.3f} vs {dims['z_ground']}")

    # --- manifold + outward normals + tris per LOD
    for lod, nodes in all_nodes.items():
        total = 0
        for name, ob in nodes.items():
            if ob.type != 'MESH':
                continue
            total += tris(ob)
            if name.startswith(CLOSED_PREFIX):
                bm = bmesh.new()
                bm.from_mesh(ob.data)
                nm = sum(1 for e in bm.edges if not e.is_manifold)
                vol = bm.calc_volume(signed=True)
                bm.free()
                key = ob.name
                rep["manifold"][key] = nm
                rep["normals"][key] = round(vol, 4)
                if nm:
                    rep["fail"].append(f"non-manifold {key}: {nm} edges")
                if vol <= 0:
                    rep["fail"].append(f"inward normals {key} (vol {vol:.4f})")
        budget = spec["budgets"][f"lod{lod}"]
        rep["tris"][f"lod{lod}"] = {"tris": total, "budget": budget}
        if total > budget:
            rep["fail"].append(f"LOD{lod} tris {total} > {budget}")
    if 0 in all_nodes:
        flight = sum(tris(o) for n, o in lod0.items()
                     if o.type == 'MESH' and not n.startswith(("Gear_", "Cockpit")))
        rep["tris"]["lod0_flight_only"] = flight

    # --- naming
    names = set(bpy.data.objects.keys())
    missing = [n for n in required(spec) if n not in names]
    for lod in all_nodes:
        if lod > 0 and f"LOD{lod}" not in names:
            missing.append(f"LOD{lod}")
    petals = sum(1 for n in names if n.startswith("Petal_"))
    hps = sum(1 for n in names if n.startswith("HardPoint_"))
    rep["naming"] = {"missing": missing, "petals": petals, "hardpoints": hps}
    if missing:
        rep["fail"].append(f"missing nodes {missing}")

    # --- sections: Body LOD0 slices vs spec table envelope (core U trunk U boom)
    body = lod0.get("Body")
    if body is not None:
        fus = loft.Fuselage(spec)
        it = spec.get("intake", {})
        tx = it.get("trunk", {}).get("stations")
        bx = spec.get("booms", {}).get("stations")
        trunk = loft.TubeLoft(tx) if tx else None
        boom = loft.TubeLoft(bx) if bx else None
        cw = spec.get("cockpit_well", {"x0": 1e9, "x1": -1e9})
        rk = (it.get("rake_top_x", 0.0), it.get("rake_bottom_x", 0.0))
        for row in spec["fuselage"]["stations"][1:]:
            x, hw, zt, zb = row[0], row[1], row[2], row[3]
            exp = {"hw": hw, "zt": zt, "zb": zb}
            # trunk counts once the whole raked face is behind the station
            if tx and max(rk) + (0.05 if rk[0] != rk[1] else 0.0) <= x <= tx[-1][0]:
                p = trunk.params(x)
                exp["hw"] = max(exp["hw"], p["yc"] + p["hw"])
                exp["zt"] = max(exp["zt"], p["zt"])
                exp["zb"] = min(exp["zb"], p["zb"])
            if bx and bx[0][0] <= x <= bx[-1][0]:
                p = boom.params(x)
                exp["hw"] = max(exp["hw"], p["yc"] + p["hw"])
                exp["zt"] = max(exp["zt"], p["zt"])
                exp["zb"] = min(exp["zb"], p["zb"])
            # the core ends in a flat cap at the last station: slice 1 cm ahead of it
            pts = slice_x(body, x - 0.01 if x >= fus.x_end else x)
            if tx and min(rk) - 1e-6 <= x < max(rk) + (0.05 if rk[0] != rk[1] else 0.0):
                # station cuts the raked intake face: judge the core only (inboard of the trunk)
                p = trunk.params(max(x, tx[0][0]))
                lim = max(p["yc"] - p["hw"] - 0.01, hw + 0.02)
                pts = [q for q in pts if abs(q[0]) <= lim] or pts
            if not pts:
                rep["fail"].append(f"section x={x}: no slice")
                continue
            got = {"hw": max(abs(p[0]) for p in pts), "zt": max(p[1] for p in pts),
                   "zb": min(p[1] for p in pts)}
            ent = {"x": x}
            for k in ("hw", "zt", "zb"):
                if k == "zt" and cw["x0"] <= x <= cw["x1"]:
                    ent[k] = "skip (cockpit opening)"
                    continue
                t = 0.02 * max(abs(exp[k]), 1.0) + 0.005
                dev = got[k] - exp[k]
                ent[k] = {"spec": round(exp[k], 3), "mesh": round(got[k], 3), "dev": round(dev, 3)}
                if abs(dev) > t:
                    rep["fail"].append(f"section x={x} {k}: mesh {got[k]:.3f} vs spec {exp[k]:.3f}")
            rep["sections"].append(ent)

    rep["pass"] = not rep["fail"]
    print("[checks] contact:", {k: v["dist_mm"] for k, v in rep["contact"].items()})
    print("[checks] bbox:", rep["bbox"])
    print("[checks] tris:", rep["tris"])
    for f in rep["fail"]:
        print("[checks] FAIL", f)
    return rep
