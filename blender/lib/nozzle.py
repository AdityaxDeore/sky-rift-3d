"""Convergent nozzles: shroud ring, dark liner, flameholder ring, turbine tail cone,
separate petals (one node each, origin on the hinge) and inner seals at half-petal offset."""
import math
from .geom import tube, merge
from .loft import ATLAS, BLACK_UV

STRIP_V = 0.5 * (ATLAS["strip"][0] + ATLAS["strip"][1])


def _tint_uv(x, x0, x1):
    t = max(0.0, min(1.0, (x - x0) / (x1 - x0)))
    return (0.5 + 0.5 * t, STRIP_V)


def revolve(profile, yc, zc, seg, uv_x=None, a0=0.0, a1=2 * math.pi, closed=True):
    """profile: list of (x, r) along the axis. Returns verts, faces, uvs (open surface)."""
    rings = []
    cnt = seg if closed else seg + 1
    for x, r in profile:
        ring = []
        for k in range(cnt):
            a = a0 + (a1 - a0) * k / seg
            ring.append((x, yc + r * math.cos(a), zc + r * math.sin(a)))
        rings.append(ring)
    verts = [p for rg in rings for p in rg]
    faces, uvs = [], []
    jmax = cnt if closed else cnt - 1
    for i in range(len(rings) - 1):
        for j in range(jmax):
            j1 = (j + 1) % cnt
            f = [i * cnt + j, (i + 1) * cnt + j, (i + 1) * cnt + j1, i * cnt + j1]
            faces.append(f)
            uvs.append([uv_x(verts[v][0]) if uv_x else BLACK_UV for v in f])
    return verts, faces, uvs


def nozzle_body(nz, yc, lod):
    """Shroud + liner + back plate + flameholder + tail cone. Returns (parts_metal, parts_dark)."""
    sh = nz["shroud"]
    pe = nz["petals"]
    zc = nz["z"]
    seg = {0: 40, 1: 20, 2: 10}[lod]
    x0, x1 = sh["x0"], sh["x1"]
    x_exit = pe["x0"] + pe["length"]
    tint = lambda x: _tint_uv(x, x0, x_exit)
    # shroud: closed annular solid (outer, aft rim, inner, front rim)
    outer = [(x0, sh["r_out0"]), (x1, sh["r_out1"])]
    metal = [revolve(outer, yc, zc, seg, tint)]
    rim = [(x1, sh["r_out1"]), (x1, sh["r_in"])]
    metal.append(revolve(rim, yc, zc, seg, tint))
    inner = [(x1, sh["r_in"]), (x0 + 0.02, sh["r_in"])]
    dark = [revolve(inner, yc, zc, seg)]
    front = [(x0 + 0.02, sh["r_in"]), (x0, sh["r_out0"])]
    dark.append(revolve(front, yc, zc, seg))
    if lod == 0:
        # back plate (turbine face) slightly behind the fuselage cap, tail cone, flameholder
        dark.append(revolve([(x0 + 0.05, 0.0), (x0 + 0.05, sh["r_in"])], yc, zc, seg))
        tc = nz["tail_cone"]
        cone = [(x0 + 0.05, tc["r"]), (x0 + 0.05 + tc["length"] * 0.6, tc["r"] * 0.55),
                (x0 + 0.05 + tc["length"], 0.0)]
        dark.append(revolve(cone, yc, zc, 16))
        ring = []
        fr = 0.36
        xr = x0 + 0.25
        for k in range(25):
            a = 2 * math.pi * k / 24
            ring.append((xr, yc + fr * math.cos(a), zc + fr * math.sin(a)))
        v, f = tube(ring, 0.025, 6, closed_ends=False)
        dark.append((v, f, [[BLACK_UV] * len(ff) for ff in f]))
        # radial flameholder gutters
        for k in range(6):
            a = 2 * math.pi * k / 6
            pts = [(xr, yc + 0.12 * math.cos(a), zc + 0.12 * math.sin(a)),
                   (xr, yc + 0.52 * math.cos(a), zc + 0.52 * math.sin(a))]
            v, f = tube(pts, 0.018, 5)
            dark.append((v, f, [[BLACK_UV] * len(ff) for ff in f]))
    else:
        # LOD1/2: petals collapse into one frustum on the nozzle body
        cone = [(pe["x0"] - 0.02, pe["r_base"]), (x_exit, pe["r_exit_dry"])]
        metal.append(revolve(cone, yc, zc, seg, tint))
        dark.append(revolve([(x_exit, pe["r_exit_dry"] - 0.02), (x0 + 0.05, sh["r_in"] - 0.02)], yc, zc, seg))
        dark.append(revolve([(x0 + 0.05, 0.0), (x0 + 0.05, sh["r_in"])], yc, zc, seg))
    return metal, dark


def petal(nz, yc, k, lod_cfg):
    """One petal as a closed thin plate. Returns verts, faces, uvs, hinge point, hinge axis."""
    pe = nz["petals"]
    zc = nz["z"]
    n = pe["count"]
    th = 2 * math.pi * k / n
    half = math.pi / n * pe["fill"]
    na = max(1, lod_cfg["petal_ang"])
    nl = max(1, lod_cfg["petal_len"])
    xb, xe = pe["x0"], pe["x0"] + pe["length"]
    rb, re = pe["r_base"], pe["r_exit_dry"]
    t = pe["thickness"]
    x0 = nz["shroud"]["x0"]
    rings_out, rings_in = [], []
    for i in range(nl + 1):
        s = i / nl
        x = xb + (xe - xb) * s
        r = rb + (re - rb) * s
        ro, ri = [], []
        for j in range(na + 1):
            a = th - half + 2 * half * j / na
            ro.append((x, yc + r * math.cos(a), zc + r * math.sin(a)))
            ri.append((x, yc + (r - t) * math.cos(a), zc + (r - t) * math.sin(a)))
        rings_out.append(ro)
        rings_in.append(ri)
    W = na + 1
    verts = [p for r in rings_out for p in r] + [p for r in rings_in for p in r]
    off = len(verts) // 2
    faces, uvs = [], []
    uvo = lambda v: _tint_uv(verts[v][0], x0, xe)
    for i in range(nl):
        for j in range(na):
            a, b, c, d = i * W + j, i * W + j + 1, (i + 1) * W + j + 1, (i + 1) * W + j
            faces.append([a, d, c, b])
            uvs.append([uvo(v) for v in [a, d, c, b]])
            faces.append([a + off, b + off, c + off, d + off])
            uvs.append([BLACK_UV] * 4)
    # edges: sides, base, exit
    for i in range(nl):
        for j in (0, na):
            a, d = i * W + j, (i + 1) * W + j
            f = [a, a + off, d + off, d] if j == 0 else [a, d, d + off, a + off]
            faces.append(f)
            uvs.append([uvo(v) for v in f])
    for i, flip in ((0, False), (nl, True)):
        for j in range(na):
            a, b = i * W + j, i * W + j + 1
            f = [a, b, b + off, a + off]
            if flip:
                f.reverse()
            faces.append(f)
            uvs.append([uvo(v) for v in f])
    hinge = (xb, yc + rb * math.cos(th), zc + rb * math.sin(th))
    axis = (0.0, -math.sin(th), math.cos(th))  # tangent: rotating about it opens/closes the petal
    return verts, faces, uvs, hinge, axis


def seals(nz, yc):
    """Dark inner seals between petals (fixed, half-petal offset)."""
    pe = nz["petals"]
    zc = nz["z"]
    n = pe["count"]
    parts = []
    gap_half = math.pi / n * (1 - pe["fill"]) + 0.04
    for k in range(n):
        th = 2 * math.pi * (k + 0.5) / n
        prof = [(pe["x0"] - 0.01, pe["r_base"] - pe["thickness"] - 0.006),
                (pe["x0"] + pe["length"] - 0.03, pe["r_exit_dry"] - pe["thickness"] - 0.006)]
        v, f, u = revolve(prof, yc, zc, 2, None, th - gap_half, th + gap_half, closed=False)
        parts.append((v, f, u))
    return merge(parts)
