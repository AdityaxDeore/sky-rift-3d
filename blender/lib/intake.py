"""2D ramp intakes: trunk loft whose first ring lies on the raked face plane, duct
cavity solid (subtracted from the body so its walls become the duct interior),
splitter plate and compressor face."""
import math
from .geom import loft_mesh, merge, tube
from .loft import TubeLoft, ATLAS, BLACK_UV, fold
from .nozzle import revolve

STRIP_V = 0.5 * (ATLAS["strip"][0] + ATLAS["strip"][1])


def x_face(it, z, y=None):
    """Face plane: raked in z (top lip forward) and optionally in y (caret: outer edge aft)."""
    zt, zb = it["face_zt"], it["face_zb"]
    x = it["rake_top_x"] + (zt - z) * (it["rake_bottom_x"] - it["rake_top_x"]) / (zt - zb)
    if y is not None and "rake_dxdy" in it:
        x += it["rake_dxdy"] * (abs(y) - it["rake_y0"])
    return x


def trunk(spec, N, n_rings, L):
    it = spec["intake"]
    tl = TubeLoft(it["trunk"]["stations"])
    xs = tl.xs_for(n_rings)
    a, b = xs[0], xs[-1]
    rings = []
    fade = it.get("rake_fade")
    for x in xs:
        s = min(1.0, (x - a) / fade) if fade else (x - a) / (b - a)
        ring = tl.ring(x, N)
        rings.append([(x + (x_face(it, p[2], p[1]) - a) * (1 - s), p[1], p[2]) for p in ring])
    v0, vh = ATLAS["trunk"]

    def uv(i, j):
        return (rings[i][0][0] / L, v0 + vh * fold(j / N))
    return loft_mesh(rings, uv, cap_uv=BLACK_UV)


def cavity(spec, N, n_rings):
    it = spec["intake"]
    tl = TubeLoft(it["cavity"]["stations"])
    xs = tl.xs_for(n_rings)
    rings = [tl.ring(x, N) for x in xs]
    xf = it["rake_top_x"]
    depth = it["duct_depth"]

    def uv(i, j):
        t = max(0.0, min(1.0, (xs[i] - xf - 0.15) / depth))
        return (0.45 * t, STRIP_V)
    return loft_mesh(rings, uv, cap_uv=BLACK_UV)


def splitter(spec, body_hw):
    it = spec["intake"]
    sp = it["splitter"]
    y_in = sp.get("y_in", body_hw + sp["gap"])
    y_out = y_in + sp["thickness"]
    zt, zb = it["face_zt"] + 0.04, it["face_zb"] - 0.02
    lead = 0.25
    xa_t, xa_b = x_face(it, zt) - lead, x_face(it, zb) - lead
    xb = sp["aft_embed_x"]
    P = [(xa_t, zt), (xb, zt), (xb, zb), (xa_b, zb)]
    v = [(x, y_in, z) for x, z in P] + [(x, y_out, z) for x, z in P]
    f = [[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]
    L = spec["dims"]["L"]
    v0, vh = ATLAS["trunk"]
    uvs = [[(v[i][0] / L, v0 + vh * 0.55) for i in ff] for ff in f]
    return v, f, uvs


def compressor(spec, lod):
    it = spec["intake"]
    cp = it["compressor"]
    rows = it["cavity"]["stations"]
    x = it["rake_top_x"] + cp["depth"] + 0.2
    tl = TubeLoft(rows)
    p = tl.params(min(x, rows[-1][0]))
    yc, zc = p["yc"], 0.5 * (p["zt"] + p["zb"])
    seg = 24 if lod == 0 else 10
    # disc reaches the duct wall (+1 cm into it) so it never floats inside the cavity
    r = max(cp["r"], min(p["hw"], 0.5 * (p["zt"] - p["zb"])) + 0.01)
    cp = dict(cp, r=r)
    parts = [revolve([(x, 0.0), (x, cp["r"])], yc, zc, seg)]
    parts.append(revolve([(x - 0.25, 0.0), (x - 0.12, 0.10), (x, 0.16)], yc, zc, 12))
    if lod == 0:
        nb = cp["blades"]
        for k in range(nb):
            a = 2 * math.pi * k / nb
            pts = [(x - 0.02, yc + 0.16 * math.cos(a), zc + 0.16 * math.sin(a)),
                   (x - 0.02, yc + cp["r"] * math.cos(a + 0.15), zc + cp["r"] * math.sin(a + 0.15))]
            v, f = tube(pts, 0.012, 4)
            parts.append((v, f, [[BLACK_UV] * len(ff) for ff in f]))
    return merge(parts)
