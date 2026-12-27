"""Station lofts: superellipse half-sections, Catmull-Rom-free monotone interpolation
(PCHIP, no overshoot), arc-length resampling, twin-lobe aft blend, UVs from the loft."""
import math
from .geom import Pchip, lerp, smoothstep, resample_closed_half, full_ring_from_half

ATLAS = {
    # V bands (plan section 5.2), fuselage split into core / trunk / boom sub-bands
    "core": (0.00, 0.36), "trunk": (0.36, 0.48), "boom": (0.48, 0.58),
    "wing": (0.58, 0.86), "tail": (0.86, 0.97), "strip": (0.97, 1.00),
}
BLACK_UV = (0.475, 0.985)   # pure black texel in the strip band


def fold(a):
    """Loop fraction (0 bottom centre, 0.5 top centre, 1 bottom again) -> 0 bottom .. 1 top.
    Both sides of a loft share texels, doubling texel density on a 1024 atlas."""
    return 1.0 - abs(1.0 - 2.0 * a)


def superellipse_half(hw, zt, zb, zw, nt, nb, n=240):
    """Dense starboard half: bottom centre -> max width -> top centre."""
    pts = []
    for k in range(n + 1):
        th = -math.pi / 2 + math.pi * k / n
        c, s = math.cos(th), math.sin(th)
        if th >= 0:
            y = hw * abs(c) ** (2.0 / nt)
            z = zw + (zt - zw) * abs(s) ** (2.0 / nt)
        else:
            y = hw * abs(c) ** (2.0 / nb)
            z = zw - (zw - zb) * abs(s) ** (2.0 / nb)
        pts.append((max(0.0, y), z))
    pts[0] = (0.0, zb)
    pts[-1] = (0.0, zt)
    return pts


def twolobe_half(ly, lz, r, wh, n=240):
    """Engine-bay aft section: circle (ly, lz, r) joined to a centre web of half height wh."""
    a = math.asin(min(wh / r, 0.999))
    yj = ly - math.sqrt(r * r - wh * wh)
    pts = []
    m = max(4, n // 8)
    for k in range(m):
        pts.append((yj * k / m, lz - wh))
    p0, p1 = -math.pi + a, math.pi - a
    for k in range(n + 1):
        ph = p0 + (p1 - p0) * k / n
        pts.append((ly + r * math.cos(ph), lz + r * math.sin(ph)))
    for k in range(1, m + 1):
        pts.append((yj * (1 - k / m), lz + wh))
    pts[0] = (0.0, lz - wh)
    pts[-1] = (0.0, lz + wh)
    return pts


def ring_from_half(half_dense, N, x, yoff=0.0):
    half = resample_closed_half(half_dense, N // 2 + 1)
    loop = full_ring_from_half(half)
    return [(x, y + yoff, z) for (y, z) in loop]


def surface_z(hw, zt, zb, zw, nt, nb, y, top=True):
    """z of the superellipse surface at lateral offset y (|y| <= hw)."""
    if hw <= 1e-9:
        return zt if top else zb
    u = min(1.0, abs(y) / hw)
    if top:
        return zw + (zt - zw) * (1 - u ** nt) ** (1.0 / nt)
    return zw - (zw - zb) * (1 - u ** nb) ** (1.0 / nb)


def faceted_half(hw, zt, zb, zc, N):
    """Raptor 8-point section (plan 3.6), starboard half keel -> lower -> chine -> shoulder -> top,
    resampled to N//2+1 points with every corner kept as an exact vertex."""
    P = [(0.0, zb), (0.55 * hw, zb + 0.04), (hw, zc), (0.45 * hw, zt - 0.06), (0.0, zt)]
    n = N // 2
    L = [math.dist(P[i], P[i + 1]) for i in range(4)]
    cnt = [max(1, round(n * l / sum(L))) for l in L]
    while sum(cnt) > n:
        cnt[cnt.index(max(cnt))] -= 1
    while sum(cnt) < n:
        cnt[L.index(max(L))] += 1
    out = []
    for i in range(4):
        for k in range(cnt[i]):
            t = k / cnt[i]
            out.append((lerp(P[i][0], P[i + 1][0], t), lerp(P[i][1], P[i + 1][1], t)))
    out.append(P[-1])
    return out


def faceted_top_z(hw, zt, zc, y):
    y = abs(y)
    if hw <= 1e-9:
        return zt
    ys = 0.45 * hw
    if y <= ys:
        return lerp(zt, zt - 0.06, y / ys)
    return lerp(zt - 0.06, zc, min(1.0, (y - ys) / (hw - ys)))


class Fuselage:
    def __init__(self, spec):
        f = spec["fuselage"]
        st = sorted(f["stations"] + f.get("derived_stations", []), key=lambda r: r[0])
        self.L = spec["dims"]["L"]
        self.st = st
        self.xs = [s[0] for s in st]
        self.x_end = self.xs[-1]
        self.faceted = f.get("kind", "").startswith("faceted")
        names = ["x", "hw", "zt", "zb", "zc"] if self.faceted else ["x", "hw", "zt", "zb", "zw", "nt", "nb"]
        cols = list(zip(*st))
        self.f = {k: Pchip(self.xs, cols[i]) for i, k in enumerate(names) if k != "x"}
        self.pow = f.get("nose_ogive_power", 0.5)
        self.lobes = f.get("aft_lobes")
        self.x0 = st[0][0]
        self.x1 = st[1][0]

    def params(self, x):
        if x < self.x1:
            # power-law radome: blunt-rounded tip, matches the x1 station exactly
            t = max(0.0, (x - self.x0) / (self.x1 - self.x0)) ** self.pow
            s0, s1 = self.st[0], self.st[1]
            if self.faceted:
                return dict(hw=s1[1] * t, zt=lerp(s0[2], s1[2], t), zb=lerp(s0[3], s1[3], t),
                            zc=lerp(s0[4], s1[4], t))
            return dict(hw=s1[1] * t, zt=lerp(s0[2], s1[2], t), zb=lerp(s0[3], s1[3], t),
                        zw=lerp(s0[4], s1[4], t), nt=s1[5], nb=s1[6])
        return {k: fn(x) for k, fn in self.f.items()}

    def half(self, x):
        p = self.params(x)
        se = superellipse_half(p["hw"], p["zt"], p["zb"], p["zw"], p["nt"], p["nb"])
        return se, p

    def ring(self, x, N):
        p = self.params(x)
        if p["hw"] < 1e-6:
            return [(x, 0.0, p["zt"])] * N
        if self.faceted:
            return [(x, y, z) for (y, z) in full_ring_from_half(faceted_half(p["hw"], p["zt"], p["zb"], p["zc"], N))]
        se = superellipse_half(p["hw"], p["zt"], p["zb"], p["zw"], p["nt"], p["nb"])
        ring = ring_from_half(se, N, x)
        lb = self.lobes
        if lb and x > lb["blend_from"]:
            t = smoothstep(lb["blend_from"], lb["x_end"], x)
            tl = twolobe_half(lb["lobe_y"], lb["lobe_z"], lb["lobe_r"], lb["web_half"])
            ring2 = ring_from_half(tl, N, x)
            ring = [(x, lerp(a[1], b[1], t), lerp(a[2], b[2], t)) for a, b in zip(ring, ring2)]
        return ring

    def top_z(self, x, y):
        p = self.params(x)
        if self.faceted:
            return faceted_top_z(p["hw"], p["zt"], p["zc"], y)
        return surface_z(p["hw"], p["zt"], p["zb"], p["zw"], p["nt"], p["nb"], y, True)

    def ring_xs(self, n_rings):
        """Ring stations: every table station exactly, extra density at the nose and aft blend."""
        xs = self.xs
        segs = []
        for a, b in zip(xs, xs[1:]):
            w = 3.0 if b <= 2.0 + self.x0 else (1.6 if a >= self.x_end - 2.0 else 1.0)
            segs.append((a, b, (b - a) * w))
        tot = sum(s[2] for s in segs)
        extra = max(len(segs), n_rings - 1)
        out = [xs[0]]
        for a, b, w in segs:
            m = max(1, round(extra * w / tot))
            for k in range(1, m + 1):
                t = k / m
                if a == xs[0]:
                    t = t * t  # cluster towards the tip
                out.append(a + (b - a) * t)
        return out

    def build(self, N, n_rings):
        xs = self.ring_xs(n_rings)
        rings = [self.ring(x, N) for x in xs]
        v0, vh = ATLAS["core"]

        def uv(i, j):
            return (xs[i] / self.L, v0 + vh * fold(j / N))
        return rings, xs, uv


class TubeLoft:
    """Generic offset superellipse loft from rows [x, yc, hw, zt, zb, n]."""

    def __init__(self, rows):
        self.xs = [r[0] for r in rows]
        cols = list(zip(*rows))
        self.f = {k: Pchip(self.xs, cols[i]) for i, k in enumerate(["x", "yc", "hw", "zt", "zb", "n"]) if k != "x"}

    def params(self, x):
        return {k: fn(x) for k, fn in self.f.items()}

    def ring(self, x, N):
        p = self.params(x)
        zw = 0.5 * (p["zt"] + p["zb"])
        se = superellipse_half(p["hw"], p["zt"], p["zb"], zw, p["n"], p["n"])
        return ring_from_half(se, N, x, yoff=p["yc"])

    def xs_for(self, n_rings, x0=None, x1=None):
        a = self.xs[0] if x0 is None else x0
        b = self.xs[-1] if x1 is None else x1
        return merge_xs([a, b] + [x for x in self.xs if a < x < b], a, b, n_rings)


EAGLE_UV = {"wing": [7.9, 6.7, 1.9, 4.75], "stab": [15.4, 4.3, 1.8, 2.6], "fin": [14.2, 4.0, 0.45, 3.4]}


def uv_frames(spec):
    """Per-jet atlas frames [x0, dx, y0(or z0), dy] for wing / stab / fin (eagle defaults)."""
    u = dict(EAGLE_UV)
    u.update(spec.get("uv", {}))
    return u


def merge_xs(must, a, b, n):
    """Required stations plus uniform fill; drops fill points too close to a required one."""
    n = max(2, n)
    must = sorted(set(round(x, 6) for x in must))
    tol = (b - a) / (3.0 * n)
    out = list(must)
    for k in range(n):
        x = a + (b - a) * k / (n - 1)
        if all(abs(x - m) > tol for m in out):
            out.append(x)
    return sorted(out)
