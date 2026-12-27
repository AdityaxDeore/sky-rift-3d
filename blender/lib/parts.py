"""Per-jet parts added in chunk 3 (plan 3.2-3.6): strakes/LERX, tip rails + SRAAMs, bent
(polyhedral) wing surfaces, swing-wing panel transform, podded nacelles, fixed plug nozzles,
2D nozzles, nose gun, beaver tail and airfoil struts. All return spec-frame (verts, faces, uvs)."""
import math
from .geom import loft_mesh, tube, merge, plin, lerp
from .loft import TubeLoft, ATLAS, BLACK_UV, fold
from .nozzle import revolve, _tint_uv
from . import wing as W

STRIP_V = 0.5 * (ATLAS["strip"][0] + ATLAS["strip"][1])


def _core_uv(L, f=0.5):
    v0, vh = ATLAS["core"]
    return lambda x: (x / L, v0 + vh * f)


# ------------------------------------------------------------------ strake / LERX
def strake(sp, L, nx=18, ns=6):
    """Thin plate with a sharp outer edge. sp: planform [[x, y_edge]], edge_z [[x, z]],
    root_y, root_embed, thickness, extend (m past the last planform x, buried in the wing root)."""
    pl = sp["planform"]
    ez = sp["edge_z"]
    yr = sp["root_y"] - sp["root_embed"]
    th = sp["thickness"]
    x0, x1 = pl[0][0] - 0.35, pl[-1][0] + sp.get("extend", 0.35)
    pts = [(x0, yr + 0.03)] + [tuple(p) for p in pl] + [(x1, pl[-1][1] + (pl[-1][1] - pl[-2][1]) /
                                                         max(1e-6, pl[-1][0] - pl[-2][0]) * (x1 - pl[-1][0]))]
    zpts = [(x0, ez[0][1])] + [tuple(p) for p in ez] + [(x1, ez[-1][1])]
    xs = [x0 + (x1 - x0) * k / nx for k in range(nx + 1)]
    for p in pl:
        if all(abs(p[0] - x) > 1e-3 for x in xs):
            xs.append(p[0])
    xs.sort()
    rings = []
    for x in xs:
        ye = plin(pts, x)
        ze = plin(zpts, x)
        zr = ze + sp.get("root_dz", 0.0)
        tx = th * min(1.0, 0.25 + 0.75 * (x - x0) / max(0.3, pl[0][0] + 0.6 - x0))
        top, bot = [], []
        for k in range(ns + 1):
            s = k / ns
            y = yr + s * (ye - yr)
            z = lerp(zr, ze, s)
            h = 0.5 * tx * (1 - s) ** 0.7 + (0.004 if k < ns else 0.0)
            top.append((x, y, z + h))
            if 0 < k < ns:
                bot.append((x, y, z - h))
        bot0 = (x, yr, zr - 0.5 * tx - 0.004)
        rings.append(top + list(reversed(bot)) + [bot0])
    u0, uh = ATLAS["core"]
    N = len(rings[0])
    return loft_mesh(rings, lambda i, j: (xs[i] / L, u0 + uh * (0.62 + 0.1 * (j / N))), cap_uv=BLACK_UV)


# ------------------------------------------------------------------ tip rail + SRAAM
def tip_rail(w, z, L, x_le, x_te):
    """Launcher rail on the wing tip: y0..y1, under-tip box loft along the tip chord."""
    tr = w["tip_rail"]
    y0, y1 = tr["y0"] - 0.03, tr["y1"]
    yc, hw = 0.5 * (y0 + y1), 0.5 * (y1 - y0)
    xa, xb = x_le - 0.35, x_te + 0.05
    rows = [[xa, yc, hw * 0.5, z + 0.03, z - 0.05, 3.0], [xa + 0.35, yc, hw, z + 0.06, z - 0.08, 4.0],
            [xb - 0.2, yc, hw, z + 0.05, z - 0.08, 4.0], [xb, yc, hw * 0.7, z + 0.03, z - 0.06, 3.0]]
    tl = TubeLoft(rows)
    xs = tl.xs_for(8)
    rings = [tl.ring(x, 12) for x in xs]
    uv = _core_uv(L, 0.9)
    return loft_mesh(rings, lambda i, j: uv(xs[i]), cap_uv=BLACK_UV), (yc, z - 0.08)


def missile(store, x_nose, yc, zc, seg=14):
    """SRAAM/MRAAM-like store: ogive nose, body, 4 canards + 4 tail fins (X layout)."""
    Ls, r = store["length"], store["diameter"] / 2
    prof = [(x_nose, 0.0), (x_nose + 0.06, r * 0.35), (x_nose + 0.18, r * 0.75), (x_nose + 0.32, r),
            (x_nose + Ls - 0.05, r), (x_nose + Ls, r * 0.7), (x_nose + Ls, 0.0)]
    body = revolve(prof, yc, zc, seg)
    parts = [(body[0], body[1], [[(0.3, STRIP_V)] * len(f) for f in body[1]])]
    fs = store.get("fin_span", 0.64) / 2
    for (xf, ch, sp_) in ((x_nose + 0.45, 0.20, fs * 0.6), (x_nose + Ls - 0.42, 0.38, fs)):
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            ca, sa = math.cos(a), math.sin(a)
            t = 0.006
            P = [(xf, r * 0.8), (xf + ch, r * 0.8), (xf + ch, sp_), (xf + ch * 0.55, sp_)]
            v = []
            for s_ in (-t, t):
                for x, rr in P:
                    v.append((x, yc + rr * ca - s_ * sa, zc + rr * sa + s_ * ca))
            f = [[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]
            parts.append((v, f, [[(0.3, STRIP_V)] * 4 for _ in f]))
    return merge(parts)


# ------------------------------------------------------------------ polyhedral wing
class BentSurface(W.Surface):
    """Surface whose span path bends: segs = [(d_start, dihedral_rad), ...] (d_start ascending,
    first 0). Each segment rotates the span/normal basis in the y-z plane (A-10 outer panels,
    drooped tips)."""

    def __init__(self, le, te, tc, y0, z0, segs, te_thick):
        super().__init__(le, te, tc, y0, z0, (1.0, 0.0), (0.0, 1.0), te_thick)
        self.knots = []
        y, z = y0, z0
        for k, (d0, a) in enumerate(segs):
            self.knots.append((d0, y, z, a))
            if k + 1 < len(segs):
                dl = segs[k + 1][0] - d0
                y += dl * math.cos(a)
                z += dl * math.sin(a)

    def point(self, x, d, t):
        kn = self.knots[0]
        for k in self.knots:
            if d >= k[0] - 1e-9:
                kn = k
        d0, y, z, a = kn
        dd = d - d0
        return (x, y + dd * math.cos(a) - t * math.sin(a), z + dd * math.sin(a) + t * math.cos(a))


# ------------------------------------------------------------------ swing wing
def swing(vfu, pivot, sweep_deg):
    """Rotate panel-local verts (x' chordwise, y' along the panel axis, origin at the pivot) to
    the spec frame at the given sweep: axis direction becomes (sin L, cos L) in (x, y)."""
    v, f, u = vfu
    a = math.radians(sweep_deg)
    ca, sa = math.cos(a), math.sin(a)
    px, py = pivot
    out = [(px + x * ca + y * sa, py - x * sa + y * ca, z) for (x, y, z) in v]
    return out, f, u


# ------------------------------------------------------------------ podded nacelle (A-10)
def nacelle(nc, L, lod):
    """Closed pod: outer profile, lip rim, inner duct to the fan face disc. Returns shell vfu and
    the fan (blades + spinner) vfu. Axis along x at (centre_y, centre_z)."""
    yc, zc = nc["centre_y"], nc["centre_z"]
    seg = {0: 40, 1: 18, 2: 10}[lod]
    rs = nc["radius_stations"]
    ri = nc["lip_inner_r"]
    xf = nc["fan"]["x"]
    uv = lambda x: (x / L, ATLAS["trunk"][0] + 0.6 * (ATLAS["trunk"][1] - ATLAS["trunk"][0]))
    outer = [(rs[0][0] - 0.02, (rs[0][1] + ri) / 2)] + [tuple(p) for p in rs]
    if lod == 0:
        dense = []
        for k in range(len(outer) - 1):
            a, b = outer[k], outer[k + 1]
            for s in range(3):
                t = s / 3
                dense.append((lerp(a[0], b[0], t), lerp(a[1], b[1], t)))
        dense.append(outer[-1])
        outer = dense
    prof = list(outer) + [(rs[-1][0], 0.0)]
    inner = [(xf, 0.0), (xf, nc["cavity_radius_stations"][-1][1]), (rs[0][0] + 0.12, ri - 0.01),
             (rs[0][0], ri), (rs[0][0] - 0.02, (rs[0][1] + ri) / 2)]
    v1, f1, u1 = revolve(prof, yc, zc, seg, uv)
    v2, f2, u2 = revolve(inner, yc, zc, seg)
    shell = merge([(v2, f2, u2), (v1, f1, u1)])
    # weld: fan disc -> duct -> lip join the outer profile at its first ring; let blender merge by
    # distance not needed: rings coincide only at the lip midpoint, so keep two closed pieces
    fan = []
    fr = nc["fan"]
    fan.append(revolve([(xf - 0.25, 0.0), (xf - 0.12, fr["spinner_r"] * 0.7), (xf + 0.01, fr["spinner_r"])],
                       yc, zc, 16))
    if lod == 0:
        rr = nc["cavity_radius_stations"][-1][1] - 0.01
        for k in range(fr["blades"]):
            a = 2 * math.pi * k / fr["blades"]
            pts = [(xf - 0.012, yc + fr["spinner_r"] * math.cos(a), zc + fr["spinner_r"] * math.sin(a)),
                   (xf - 0.012, yc + rr * math.cos(a + 0.18), zc + rr * math.sin(a + 0.18))]
            v, f = tube(pts, 0.016, 4)
            fan.append((v, f, [[BLACK_UV] * len(ff) for ff in f]))
    return shell, merge(fan)


def nacelle_closed(nc, L, lod):
    """Single closed shell (outer + aft disc + lip + duct + fan disc) for manifold checks."""
    yc, zc = nc["centre_y"], nc["centre_z"]
    seg = {0: 40, 1: 18, 2: 10}[lod]
    rs = nc["radius_stations"]
    ri = nc["lip_inner_r"]
    xf = nc["fan"]["x"]
    rf = nc["cavity_radius_stations"][-1][1]
    prof = [(xf, 0.0), (xf, rf), (rs[0][0] + 0.12, ri - 0.01), (rs[0][0], ri),
            (rs[0][0] - 0.03, 0.5 * (ri + rs[0][1]))]
    pts = [tuple(p) for p in rs]
    if lod == 0:
        dense = []
        for k in range(len(pts) - 1):
            a, b = pts[k], pts[k + 1]
            for s in range(3):
                t = s / 3
                dense.append((lerp(a[0], b[0], t), lerp(a[1], b[1], t)))
        dense.append(pts[-1])
        pts = dense
    prof += pts + [(rs[-1][0], 0.0)]
    tr0, trh = ATLAS["trunk"]
    dark_until = rs[0][0] + 0.05

    def uvx(x):
        return BLACK_UV if x < dark_until else (x / L, tr0 + 0.6 * trh)
    return revolve(prof, yc, zc, seg, uvx)


# ------------------------------------------------------------------ fixed plug nozzle (A-10)
def plug_nozzle(nz, yc, zc, x_exit, lod):
    """Fixed tailpipe: short shroud ring with IR-suppressor lip, dark liner, plug cone."""
    seg = {0: 36, 1: 16, 2: 10}[lod]
    r = nz["exit_r"]
    lip = nz.get("ir_suppressor_lip_extend", 0.15)
    x0, x1 = x_exit - 0.35, x_exit + lip
    tint = lambda x: _tint_uv(x, x0, x1)
    metal = [revolve([(x0, r + 0.04), (x_exit, r + 0.02), (x1, r)], yc, zc, seg, tint),
             revolve([(x1, r), (x1, r - 0.03)], yc, zc, seg, tint)]
    dark = [revolve([(x1, r - 0.03), (x0 + 0.03, r - 0.04)], yc, zc, seg),
            revolve([(x0 + 0.03, r - 0.04), (x0, r + 0.04)], yc, zc, seg),
            revolve([(x0 + 0.05, 0.0), (x0 + 0.05, r - 0.04)], yc, zc, seg)]
    pc = nz["plug_cone"]
    metal.append(revolve([(x0 + 0.05, pc["r"]), (x1 - 0.1, pc["r"] * 0.9), (x1 + pc["protrude"] - 0.12,
                          pc["r"] * 0.45), (x1 + pc["protrude"] - 0.15, 0.0)], yc, zc, 18, tint))
    return metal, dark


# ------------------------------------------------------------------ 2D nozzle (F-22)
def box_loft(rows, N=16):
    """rows [x, yc, hw, zt, zb, n] high-n superellipse = rounded box."""
    tl = TubeLoft(rows)
    xs = tl.xs_for(len(rows) + 2)
    return [tl.ring(x, N) for x in xs], xs


def nozzle2d_body(nz, yc, L, lod):
    """Rectangular nozzle box: outer sidewall shell (heat-tinted), dark interior box, back plate."""
    w = nz["width"] / 2
    zc = nz["z"]
    x0, xf = nz["box_start_x"], nz["flaps"]["x0"]
    h0 = 0.5 * nz["exit_height_dry"] + 0.22
    tint = lambda x: _tint_uv(x, x0, nz["x_exit"])
    N = 24 if lod == 0 else 12
    rows = [[x0 - 0.2, yc, w + 0.06, zc + h0 + 0.05, zc - h0 - 0.05, 6.0],
            [xf, yc, w + 0.04, zc + h0, zc - h0, 8.0],
            [nz["x_exit"] - 0.02, yc, w + 0.03, zc + h0 * 0.62, zc - h0 * 0.62, 8.0]]
    rings, xs = box_loft(rows, N)
    metal = [loft_mesh(rings, lambda i, j: tint(xs[i]), cap_start=True, cap_end=False, cap_uv=BLACK_UV)]
    # interior: open inner box (dark), inset 0.05, reversed normals
    hi = 0.5 * nz["exit_height_dry"]
    irows = [[xf - 0.6, yc, w - 0.02, zc + hi, zc - hi, 8.0],
             [nz["x_exit"] - 0.02, yc, w - 0.01, zc + h0 * 0.62 - 0.03, zc - h0 * 0.62 + 0.03, 8.0]]
    ir, ixs = box_loft(irows, N)
    dark = [loft_mesh(ir, None, cap_start=True, cap_end=False, flip=True, cap_uv=BLACK_UV)]
    for d in dark:
        d[2][:] = [[BLACK_UV] * len(f) for f in d[1]]
    # aft rim ring joining outer and inner exit rings
    ro, ri_ = rings[-1], ir[-1]
    v = list(ro) + list(ri_)
    n = len(ro)
    f = [[j, n + j, n + (j + 1) % n, (j + 1) % n] for j in range(n)]
    dark.append((v, f, [[BLACK_UV] * 4 for _ in f]))
    return metal, dark


def flap2d(nz, yc, upper, lod):
    """Upper/lower convergent flap with a sawtooth trailing edge. Closed thin plate."""
    fl = nz["flaps"]
    w = nz["width"] / 2 + 0.03
    zc = nz["z"]
    h0 = 0.5 * nz["exit_height_dry"] + 0.22
    hx = 0.5 * nz["exit_height_dry"]
    x0, x1 = fl["x0"], fl["x1"]
    s = 1.0 if upper else -1.0
    teeth = 3
    tooth = fl.get("tooth", 0.07) * 2.2
    # outline across y (inner -> outer), trailing edge with teeth
    ny = teeth * 2
    te = []
    for k in range(ny + 1):
        y = yc - w + 2 * w * k / ny
        te.append((y, x1 - (tooth if k % 2 else 0.0)))
    th = 0.025
    nl = 3 if lod == 0 else 1
    verts = []
    for i in range(nl + 1):
        t = i / nl
        for (y, xe) in te:
            x = lerp(x0, xe, t)
            z = zc + s * lerp(h0 - 0.01, hx + 0.04, t)
            verts.append((x, y, z + th))
            verts.append((x, y, z - th))
    W_ = len(te)
    idx = lambda i, k, side: (i * W_ + k) * 2 + side
    faces = []
    for i in range(nl):
        for k in range(W_ - 1):
            faces.append([idx(i, k, 0), idx(i, k + 1, 0), idx(i + 1, k + 1, 0), idx(i + 1, k, 0)])
            faces.append([idx(i, k, 1), idx(i + 1, k, 1), idx(i + 1, k + 1, 1), idx(i, k + 1, 1)])
        faces.append([idx(i, 0, 0), idx(i + 1, 0, 0), idx(i + 1, 0, 1), idx(i, 0, 1)])
        faces.append([idx(i, W_ - 1, 0), idx(i, W_ - 1, 1), idx(i + 1, W_ - 1, 1), idx(i + 1, W_ - 1, 0)])
    for k in range(W_ - 1):
        faces.append([idx(0, k, 0), idx(0, k, 1), idx(0, k + 1, 1), idx(0, k + 1, 0)])
        faces.append([idx(nl, k, 0), idx(nl, k + 1, 0), idx(nl, k + 1, 1), idx(nl, k, 1)])
    tint = lambda x: _tint_uv(x, nz["box_start_x"], nz["x_exit"])
    uvs = [[tint(verts[v][0]) for v in f] for f in faces]
    hinge = (x0, yc, zc + s * (h0 - 0.01))
    return verts, faces, uvs, hinge


# ------------------------------------------------------------------ nose gun (A-10)
def gun(g, L, lod):
    cx, cy, cz = g["centre"]
    ln = g["barrel_length"]
    seg = 14 if lod == 0 else 8
    parts = []
    # housing behind the muzzle ring, buried in the nose
    parts.append(revolve([(cx + 0.06, 0.0), (cx + 0.06, g["cluster_r"]), (cx + 0.9, g["cluster_r"] * 1.05),
                          (cx + 0.9, 0.0)], cy, cz, seg + 4))
    mr = g["muzzle_ring"]
    parts.append(revolve([(cx + 0.02, 0.0), (cx + 0.02, mr["r"]), (cx + 0.02 + mr["width"], mr["r"]),
                          (cx + 0.02 + mr["width"], 0.0)], cy, cz, seg + 4))
    pos = [(0.0, 0.0)] + [(g["barrel_ring_r"] * math.cos(2 * math.pi * k / 6),
                           g["barrel_ring_r"] * math.sin(2 * math.pi * k / 6)) for k in range(6)]
    if lod > 0:
        pos = pos[:1]
    for (dy, dz) in pos:
        r = g["barrel_r"] if lod == 0 else g["cluster_r"] * 0.6
        parts.append(revolve([(cx - 0.0, 0.0), (cx - 0.0, r), (cx + ln * 0.5, r), (cx + ln * 0.5, 0.0)],
                             cy + dy, cz + dz, 8))
    for p in parts:
        p[2][:] = [[BLACK_UV] * len(f) for f in p[1]]
    return merge(parts)


# ------------------------------------------------------------------ beaver tail (F-14)
def beaver_tail(bt, L, x_start):
    st = bt["stations"]
    rows = [[x_start, 0.0, st[0]["half_width"], st[0]["z"] + st[0]["thickness"] / 2,
             st[0]["z"] - st[0]["thickness"] / 2, 4.0]]
    for s in st:
        rows.append([s["x"], 0.0, s["half_width"], s["z"] + s["thickness"] / 2, s["z"] - s["thickness"] / 2, 4.0])
    tl = TubeLoft(rows)
    xs = tl.xs_for(8)
    rings = [tl.ring(x, 24) for x in xs]
    uv = _core_uv(L, 0.97)
    v0, vh = ATLAS["core"]
    return loft_mesh(rings, lambda i, j: (xs[i] / L, v0 + vh * fold(j / 24)), cap_uv=BLACK_UV)


# ------------------------------------------------------------------ airfoil strut (pylons)
def strut(x0, x1, root, tip, thick, n=10, embed=(0.15, 0.15)):
    """Airfoil strut from root (y, z) to tip (y, z), chord x0..x1, extended into both parents."""
    dy, dz = tip[0] - root[0], tip[1] - root[1]
    ln = math.hypot(dy, dz)
    es = (dy / ln, dz / ln)
    en = (-es[1], es[0])
    c = x1 - x0
    surf = W.Surface(lambda d: x0, lambda d: x1, lambda d: thick / c, root[0], root[1], es, en, 0.006)
    ds = [-embed[0], 0.0, ln, ln + embed[1]]
    v, f, u = surf.build(ds, lambda d: (0.0, 1.0), n, lambda p, s: BLACK_UV)
    if es[0] * en[1] - es[1] * en[0] < 0:
        f = [list(reversed(ff)) for ff in f]
    return v, f, u


def tube_rows(rows, N, L, band="trunk"):
    tl = TubeLoft(rows)
    xs = tl.xs_for(max(6, len(rows) * 2))
    rings = [tl.ring(x, N) for x in xs]
    v0, vh = ATLAS[band]
    return loft_mesh(rings, lambda i, j: (xs[i] / L, v0 + vh * fold(j / N)), cap_uv=BLACK_UV)
