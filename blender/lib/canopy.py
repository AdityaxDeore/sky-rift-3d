"""Canopy: 3-piece windscreen (flat front + flat sides) blending into a one-piece
bubble loft that sits on the fuselage sill; frames are swept tubes along the edges."""
import math
from .geom import Pchip, lerp, smoothstep, resample_closed_half, tube


class Canopy:
    def __init__(self, spec, fus):
        c = spec["canopy"]
        self.ws, self.bb = c["windscreen"], c["bubble"]
        pk = self.bb["peak"]
        hw = self.bb["half_width"]
        self.peak = Pchip([p[0] for p in pk], [p[1] for p in pk])
        self.hw = Pchip([p[0] for p in hw], [p[1] for p in hw])
        self.n = self.bb["n"]
        self.embed = self.bb["embed"]
        self.fus = fus
        self.corner = self.ws["corner_t"]

    def sill(self, x, y):
        return self.fus.top_z(x, y) - self.embed

    def poly_half(self, x, hw, top, ks, kt):
        """Windscreen-style half: side panel (hw, sill)->(c*hw, top), flat top to centre."""
        zs = self.sill(x, hw)
        c = self.corner
        pts = []
        for k in range(ks):
            t = k / ks
            pts.append((lerp(hw, c * hw, t), lerp(zs, top, t)))
        for k in range(kt + 1):
            t = k / kt
            pts.append((lerp(c * hw, 0.0, t), top))
        return pts

    def bubble_half(self, x, npts):
        hw, pz = self.hw(x), self.peak(x)
        zs = self.sill(x, hw)
        dense = []
        for k in range(161):
            th = (math.pi / 2) * k / 160
            y = hw * math.cos(th) ** (2.0 / self.n)
            z = zs + (pz - zs) * math.sin(th) ** (2.0 / self.n)
            dense.append((y, z))
        return resample_closed_half(dense, npts, curv_w=0.2)

    def arc(self, half, x):
        """mirror half (sill->top) into a full open arc starboard sill -> port sill."""
        pts = [(x, y, z) for (y, z) in half]
        pts += [(x, -y, z) for (y, z) in reversed(half[:-1])]
        return pts

    def build(self, ring_n, len_n):
        """Returns dict of meshes (spec frame): windscreen glass, bubble glass, frame tubes."""
        half_n = ring_n // 2 + 1
        ks = max(2, half_n // 2)
        kt = half_n - 1 - ks
        x0, x1 = self.bb["x0"], self.bb["x1"]
        blend_end = x0 + 0.35
        # bubble rings
        xs = [x0 + (x1 - x0) * (k / (len_n - 1)) ** 1.0 for k in range(len_n)]
        rings = []
        for x in xs:
            hw, pz = self.hw(x), self.peak(x)
            poly = self.poly_half(x, hw, pz, ks, kt)
            bub = self.bubble_half(x, half_n)
            t = smoothstep(x0, blend_end, x)
            half = [(lerp(a[0], b[0], t), lerp(a[1], b[1], t)) for a, b in zip(poly, bub)]
            rings.append(self.arc(half, x))
        # windscreen: base ring on the fuselage top, front ring = first bubble ring
        wx0 = self.ws["x0"]
        bw = self.ws["base_half_width"]
        base_top = self.fus.top_z(wx0, 0.0) - 0.015
        base = self.poly_half(wx0, bw, base_top, ks, kt)
        base = [(y, min(z, self.fus.top_z(wx0, y) - 0.015)) for (y, z) in base]
        ring0 = self.arc(base, wx0)
        ws_rings = [ring0, rings[0]]
        out = {"bubble": rings, "windscreen": ws_rings, "ks": ks, "kt": kt, "xs": xs}
        # frames
        r = self.ws["frame"] * 0.5
        frames_ws = []
        M = len(ring0)
        ci = [ks, M - 1 - ks]   # corner indices on the arc
        for idx in ci:
            frames_ws.append(tube([ring0[idx], rings[0][idx]], r * 0.8, 6))
        bow = [(p[0], p[1], p[2] + 0.005) for p in rings[0]]
        frames_ws.append(tube(bow, r * 1.3, 8, closed_ends=True))
        frames_cp = []
        for side in (0, -1):
            rail = [(rg[side][0], rg[side][1], rg[side][2] + 0.02) for rg in rings]
            frames_cp.append(tube(rail, 0.03, 6))
        aft = rings[-1]
        frames_cp.append(tube(aft, 0.035, 6))
        out["frames_ws"] = frames_ws
        out["frames_cp"] = frames_cp
        return out


def open_loft(rings):
    """Open (non-closed) loft between arcs of equal length. Returns verts, faces, uvs."""
    M = len(rings[0])
    verts = [p for r in rings for p in r]
    faces, uvs = [], []
    for i in range(len(rings) - 1):
        for j in range(M - 1):
            f = [i * M + j, (i + 1) * M + j, (i + 1) * M + j + 1, i * M + j + 1]
            faces.append(f)
            uvs.append([(j / (M - 1), i / (len(rings) - 1))] * 4)
    return verts, faces, uvs


def glass_shell(rings, thickness):
    """Two-sided glass: outer arc loft + inner offset (towards the canopy axis) + edge strips."""
    v, f, u = open_loft(rings)
    inner = []
    for r in rings:
        cz = min(p[2] for p in r)
        ring = []
        for p in r:
            dy, dz = p[1], p[2] - (cz - 0.3)
            L = math.hypot(dy, dz) or 1.0
            ring.append((p[0], p[1] - thickness * dy / L, p[2] - thickness * dz / L))
        inner.append(ring)
    vi, fi, ui = open_loft(inner)
    off = len(v)
    v2 = v + vi
    f2 = f + [[i + off for i in reversed(ff)] for ff in fi]
    u2 = u + [list(reversed(uu)) for uu in ui]
    return v2, f2, u2
