"""QA texture atlas generator (numpy), stand-in for the runtime panelTex worker (plan C4).

  blender -b --factory-startup -P blender/lib/textures.py -- --jet eagle [--size 1024]

Writes blender/tex/<jet>_albedo.png (sRGB), <jet>_rough.png (R roughness, G metalness),
<jet>_normal.png (OpenGL tangent normal from the panel height field). Atlas layout follows
lib/loft.ATLAS (plan section 5.2 bands); fuselage lofts use folded UVs (0 bottom .. 1 top)."""
import os
import sys
import json
import math
import argparse
import zlib
import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from lib import loft  # noqa: E402
from lib.loft import ATLAS  # noqa: E402


def srgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=np.float32)


class Canvas:
    def __init__(self, n, seed):
        self.n = n
        self.rng = np.random.default_rng(seed)
        self.alb = np.zeros((n, n, 3), np.float32)
        self.hgt = np.zeros((n, n), np.float32)
        self.rough = np.full((n, n), 0.55, np.float32)
        self.metal = np.full((n, n), 0.05, np.float32)
        self.line = np.zeros((n, n), np.float32)    # darkening coverage
        c = (np.arange(n, dtype=np.float32) + 0.5) / n
        self.U, self.V = np.meshgrid(c, c)           # row index = V (bottom-up, Blender order)

    def px(self, u, v):
        return u * self.n - 0.5, v * self.n - 0.5

    def seg(self, u0, v0, u1, v1, w, depth, dark=0.0, target=None):
        """Anti-aliased segment in UV space, width w pixels. Writes min(height) and max(line)."""
        x0, y0 = self.px(u0, v0)
        x1, y1 = self.px(u1, v1)
        r = w / 2 + 1.5
        cx0, cx1 = int(max(0, math.floor(min(x0, x1) - r))), int(min(self.n - 1, math.ceil(max(x0, x1) + r)))
        cy0, cy1 = int(max(0, math.floor(min(y0, y1) - r))), int(min(self.n - 1, math.ceil(max(y0, y1) + r)))
        if cx1 < cx0 or cy1 < cy0:
            return
        X, Y = np.meshgrid(np.arange(cx0, cx1 + 1, dtype=np.float32), np.arange(cy0, cy1 + 1, dtype=np.float32))
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        t = np.zeros_like(X) if L2 < 1e-9 else np.clip(((X - x0) * dx + (Y - y0) * dy) / L2, 0, 1)
        d = np.hypot(X - (x0 + t * dx), Y - (y0 + t * dy))
        cov = np.clip(w / 2 + 0.5 - d, 0, 1)
        sl = (slice(cy0, cy1 + 1), slice(cx0, cx1 + 1))
        if target is not None:
            target[sl] = np.maximum(target[sl], cov)
            return
        self.hgt[sl] = np.minimum(self.hgt[sl], -depth * cov)
        if dark:
            self.line[sl] = np.maximum(self.line[sl], dark * cov)

    def poly(self, pts, w, depth, dark=0.0, closed=False):
        seq = pts + [pts[0]] if closed else pts
        for a, b in zip(seq, seq[1:]):
            self.seg(a[0], a[1], b[0], b[1], w, depth, dark)

    def noise(self, cell, octaves=3, seed=None):
        rng = np.random.default_rng(seed) if seed is not None else self.rng
        out = np.zeros((self.n, self.n), np.float32)
        amp, tot = 1.0, 0.0
        for o in range(octaves):
            c = max(2, int(cell / (2 ** o)))
            g = rng.random((self.n // c + 3, self.n // c + 3)).astype(np.float32)
            idx = np.arange(self.n, dtype=np.float32) / c
            i0 = idx.astype(int)
            f = idx - i0
            f = f * f * (3 - 2 * f)
            a = g[np.ix_(i0, i0)]
            b = g[np.ix_(i0, i0 + 1)]
            cc = g[np.ix_(i0 + 1, i0)]
            d = g[np.ix_(i0 + 1, i0 + 1)]
            fx, fy = f[None, :], f[:, None]
            out += amp * ((a * (1 - fx) + b * fx) * (1 - fy) + (cc * (1 - fx) + d * fx) * fy)
            tot += amp
            amp *= 0.5
        return out / tot


def build(spec, n=1024):
    cv = Canvas(n, seed=zlib.crc32(spec["id"].encode()) & 0xffff)
    rng = cv.rng
    L = spec["dims"]["L"]
    p = spec["paint"]
    U, V = cv.U, cv.V
    upper, lower = srgb(p["upper"]), srgb(p["lower"])
    band = srgb(p["band"]) if "band" in p else upper * 0.86
    UVF = loft.uv_frames(spec)
    fus = loft.Fuselage(spec)

    # half perimeter of the core (metres) per x, for metre <-> fold-coordinate conversion
    xs_p = np.linspace(0.05, fus.x_end, 120)
    halfp = []
    for x in xs_p:
        r = fus.ring(x, 96)
        halfp.append(sum(math.dist(r[i], r[(i + 1) % 96]) for i in range(96)) / 2)
    halfp = np.array(halfp)
    hp = lambda x: float(np.interp(x, xs_p, halfp))

    def band_mask(key):
        a, b = ATLAS[key]
        return (V >= a) & (V < b), (V - a) / (b - a)

    # ---------------- base paint
    blob = cv.noise(150, 3, seed=7)
    patt = (blob > 0.56).astype(np.float32)
    soft = np.clip((blob - 0.545) / 0.03, 0, 1)
    up_col = upper[None, None, :] * (1 - soft[..., None]) + band[None, None, :] * soft[..., None]
    split = 0.47 + 0.05 * (cv.noise(60, 2, seed=11) - 0.5)
    for key in ("core", "trunk", "boom"):
        m, f = band_mask(key)
        top = np.clip((f - split) / 0.015, 0, 1)
        col = lower[None, None, :] * (1 - top[..., None]) + up_col * top[..., None]
        cv.alb[m] = col[m]
    m_w, fw = band_mask("wing")
    cv.alb[m_w & (U < 0.5)] = up_col[m_w & (U < 0.5)]
    cv.alb[m_w & (U >= 0.5)] = lower
    m_t, ft = band_mask("tail")
    cv.alb[m_t & (U < 0.25)] = up_col[m_t & (U < 0.25)]
    cv.alb[m_t & (U >= 0.25) & (U < 0.5)] = lower
    cv.alb[m_t & (U >= 0.5)] = up_col[m_t & (U >= 0.5)]

    # ---------------- helpers in metres
    c0, ch = ATLAS["core"]
    fold_v = lambda key, f: ATLAS[key][0] + (ATLAS[key][1] - ATLAS[key][0]) * f
    wv0, wvh = ATLAS["wing"]
    w = dict(spec["wing"])
    if "root_y" not in w or "tip_le_x" not in w:
        w.update(spec.get("tex_wing", {}))
    span = w["tip_y"] - w["root_y"]
    c45 = w.get("tip_chamfer", 0.0) * math.cos(math.radians(45))
    tanle = (w["tip_le_x"] - w["root_le_x"]) / span
    kx = w["root_le_x"] + (span - c45) * tanle

    def w_le(y):
        dy = y - w["root_y"]
        if dy <= span - c45:
            return w["root_le_x"] + dy * tanle
        return kx + (dy - (span - c45)) / c45 * (w["tip_le_x"] + c45 - kx)

    w_te = lambda y: w["root_le_x"] + w["root_chord"] + (y - w["root_y"]) / span * (
        w["tip_le_x"] + w["tip_chord"] - w["root_le_x"] - w["root_chord"])
    wx0, wdx, wy0, wdy = UVF["wing"]
    wuv = lambda x, y, top: ((0.0 if top else 0.5) + 0.5 * (x - wx0) / wdx, wv0 + wvh * (y - wy0) / wdy)

    # ---------------- radome + anti-glare
    m_c, fc = band_mask("core")
    X = U * L
    rad = m_c & (X < 3.4)
    cv.alb[rad] *= 0.92
    cv.rough[rad] = 0.5
    ag_w = 0.34 * np.clip((X - 2.9) / 1.0, 0, 1) ** 0.7
    hpx = np.interp(X, xs_p, halfp)
    ag = m_c & (X > 2.9) & (X < 4.45) & ((1 - fc) * hpx < ag_w)
    cv.alb[ag] = srgb(p["antiglare"])
    cv.rough[ag] = 0.9
    cv.metal[ag] = 0.0

    # ---------------- fuselage frames (constant x) and longerons (constant fold)
    joints = spec["fuselage"]["major_joints"]
    frames = list(joints)
    x = 1.0
    while x < L - 0.8:
        x += rng.uniform(0.9, 1.3)
        if all(abs(x - j) > 0.35 for j in joints):
            frames.append(x)
    cp = spec["canopy"]
    for key in ("core", "trunk", "boom"):
        a, b = ATLAS[key]
        for fx in frames:
            major = any(abs(fx - j) < 1e-6 for j in joints)
            u = fx / L
            if key == "core" and cp["windscreen"]["x0"] - 0.05 < fx < cp["bubble"]["x1"] + 0.05:
                cv.seg(u, a, u, a + (b - a) * 0.80, 1.6 if major else 1.1, 1.0 if major else 0.6, 0.35)
            else:
                cv.seg(u, a, u, b - 0.001, 1.6 if major else 1.1, 1.0 if major else 0.6, 0.35)
    for f in (0.222, 0.5, 0.806):
        v = fold_v("core", f)
        cv.seg(3.4 / L, v, 0.93, v, 1.1, 0.6, 0.3)
    for key in ("trunk", "boom"):
        for f in (0.3, 0.7):
            v = fold_v(key, f)
            cv.seg(7.0 / L, v, 0.97, v, 1.0, 0.5, 0.25)

    # ---------------- access panels with perimeter fasteners and per-panel variation
    placed = 0
    tries = 0
    while placed < 75 and tries < 2000:
        tries += 1
        key = rng.choice(["core", "core", "core", "trunk", "boom"])
        w_m, h_m = rng.uniform(0.3, 1.2), rng.uniform(0.3, 0.9)
        x0 = rng.uniform(1.2, 0.91 * L - w_m)
        f0 = rng.uniform(0.08, 0.92)
        if key == "core":
            if 4.2 < x0 + w_m and x0 < 8.1 and f0 > 0.7:
                continue      # canopy
            if 2.8 < x0 + w_m and x0 < 4.5 and f0 > 0.75:
                continue      # anti-glare
            fh = h_m / hp(x0 + w_m / 2)
        else:
            if x0 < 7.4:
                continue      # intake lip / duct
            fh = h_m / (2.4 if key == "trunk" else 0.9)
        if f0 + fh > 0.97:
            continue
        a, b = ATLAS[key]
        u0, u1 = x0 / L, (x0 + w_m) / L
        v0, v1 = a + (b - a) * f0, a + (b - a) * (f0 + fh)
        r0, r1 = int(v0 * n), int(v1 * n)
        q0, q1 = int(u0 * n), int(u1 * n)
        if r1 - r0 < 3 or q1 - q0 < 3:
            continue
        cv.hgt[r0:r1, q0:q1] += rng.uniform(-0.08, 0.08)
        cv.rough[r0:r1, q0:q1] += rng.uniform(-0.05, 0.05)
        cv.alb[r0:r1, q0:q1] *= rng.uniform(0.97, 1.03)
        cv.poly([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], 1.0, 0.6, 0.4, closed=True)
        step = 5.5 / n
        for (ua, va), (ub, vb) in (((u0, v0), (u1, v0)), ((u1, v0), (u1, v1)), ((u1, v1), (u0, v1)), ((u0, v1), (u0, v0))):
            seglen = math.hypot(ub - ua, vb - va)
            k = max(1, int(seglen / step))
            for i in range(k + 1):
                t = i / k
                uu, vv = ua + (ub - ua) * t, va + (vb - va) * t
                inset = 2.2 / n
                uu += inset if uu < (u0 + u1) / 2 else -inset
                vv += inset if vv < (v0 + v1) / 2 else -inset
                cv.seg(uu, vv, uu, vv, 0.9, 0.5, 0.15)
        placed += 1

    # ---------------- wings: spars, ribs, hinge lines, control-surface edges, LE erosion
    ys = np.linspace(w["root_y"], w["tip_y"], 40)
    for top in (True, False):
        for frac in w["spars"]:
            cv.poly([wuv(w_le(y) + frac * (w_te(y) - w_le(y)), y, top) for y in ys], 1.1, 0.6, 0.3)
        y = w["root_y"] + 0.3
        while y < w["tip_y"] - 0.2:
            xa = w_le(y) + w["spars"][0] * (w_te(y) - w_le(y))
            xb = w_le(y) + w["spars"][1] * (w_te(y) - w_le(y))
            cv.seg(*wuv(xa, y, top), *wuv(xb, y, top), 1.0, 0.5, 0.25)
            y += w["rib_pitch"]
        for s in w["surfaces"]:
            y0 = w["root_y"] + s["eta"][0] * span
            y1 = w["root_y"] + s["eta"][1] * span
            yy = np.linspace(y0, y1, 12)
            cv.poly([wuv(w_le(y) + s["xi"] * (w_te(y) - w_le(y)), y, top) for y in yy], 2.2, 1.0, 0.6)
            for ye in (y0, y1):
                xe = w_le(ye) - 0.02 if s.get("side") == "le" else w_te(ye) + 0.02
                cv.seg(*wuv(w_le(ye) + s["xi"] * (w_te(ye) - w_le(ye)), ye, top), *wuv(xe, ye, top), 2.2, 1.0, 0.6)
        # leading-edge erosion: lighter band along the LE
        le_pts = [wuv(w_le(y) + 0.03, y, top) for y in ys]
        er = np.zeros((n, n), np.float32)
        for a_, b_ in zip(le_pts, le_pts[1:]):
            cv.seg(a_[0], a_[1], b_[0], b_[1], 2.0, 0, target=er)
        cv.alb = cv.alb * (1 - 0.18 * er[..., None]) + 0.18 * er[..., None] * np.array([0.72, 0.74, 0.76], np.float32)

    # ---------------- stabs / fins
    tv0, tvh = ATLAS["tail"]
    st = spec["stab"]
    ss = st["tip_y"] - st["root_y"]
    tl = math.tan(math.radians(st["le_sweep_deg"]))
    s_le = lambda y: st["root_le_x"] + (y - st["root_y"]) * tl
    s_te = lambda y: st["root_le_x"] + st["root_chord"] + (y - st["root_y"]) / ss * (ss * tl + st["tip_chord"] - st["root_chord"])
    sx0, sdx, sy0, sdy = UVF["stab"]
    suv = lambda x, y, top: ((0.0 if top else 0.25) + 0.25 * (x - sx0) / sdx, tv0 + tvh * (y - sy0) / sdy)
    yy = np.linspace(st["root_y"], st["tip_y"], 16)
    for top in (True, False):
        for frac in (0.2, 0.65):
            cv.poly([suv(s_le(y) + frac * (s_te(y) - s_le(y)), y, top) for y in yy], 1.0, 0.5, 0.3)
    fn = spec["fins"]
    ftl = math.tan(math.radians(fn["le_sweep_deg"]))
    f_le = lambda d: fn["root_le_x"] + d * ftl
    f_te = lambda d: fn["root_le_x"] + fn["root_chord"] + d / fn["height"] * (fn["height"] * ftl + fn["tip_chord"] - fn["root_chord"])
    fx0, fdx, fz0, fdz = UVF["fin"]
    fuv = lambda x, d, outer: ((0.5 if outer else 0.75) + 0.25 * (x - fx0) / fdx, tv0 + tvh * (fn["root_z"] + d - fz0) / fdz)
    dd = np.linspace(0, fn["height"], 16)
    rd = fn["rudder"]
    for outer in (True, False):
        for frac in (0.18, 0.62):
            cv.poly([fuv(f_le(d) + frac * (f_te(d) - f_le(d)), d, outer) for d in dd], 1.0, 0.5, 0.3)
        r0, r1 = rd["eta"][0] * fn["height"], rd["eta"][1] * fn["height"]
        rr = np.linspace(r0, r1, 8)
        cv.poly([fuv(f_le(d) + rd["xi"] * (f_te(d) - f_le(d)), d, outer) for d in rr], 2.2, 1.0, 0.6)
        for d in (r0, r1):
            cv.seg(*fuv(f_le(d) + rd["xi"] * (f_te(d) - f_le(d)), d, outer), *fuv(f_te(d) + 0.02, d, outer), 2.2, 1.0, 0.6)
        # fin-tip unit band
        d0 = fn["height"] - fn["tip_band"]
        u_a = fuv(f_le(d0) - 0.3, d0, outer)
        u_b = fuv(f_te(fn["height"]) + 0.3, fn["height"] + 0.2, outer)
        sl = (slice(int(u_a[1] * n), int(u_b[1] * n)), slice(int(u_a[0] * n), int(u_b[0] * n)))
        cv.alb[sl] = srgb(p["fin_band"])

    # ---------------- markings: low-vis insignia on the intake sides, rescue triangle, chevrons
    def disc(u, v, r_px, col, alpha=1.0):
        X_, Y_ = U * n, V * n
        d = np.hypot(X_ - u * n, Y_ - v * n)
        cov = np.clip(r_px + 0.5 - d, 0, 1) * alpha
        cv.alb[:] = cv.alb * (1 - cov[..., None]) + col * cov[..., None]

    lowvis = upper * 0.75
    iu, iv = 7.9 / L, fold_v("trunk", 0.55)
    disc(iu, iv, 13, lowvis)
    disc(iu, iv, 10, upper)
    for k in range(3):
        a = math.pi / 2 + 2 * math.pi * k / 3
        star = np.zeros((n, n), np.float32)
        cv.seg(iu, iv, iu + 9 * math.cos(a) / n, iv + 9 * math.sin(a) / n, 3.2, 0, target=star)
        cv.alb[:] = cv.alb * (1 - star[..., None]) + lowvis * star[..., None]
    bars = np.zeros((n, n), np.float32)
    for s in (-1, 1):
        cv.seg(iu + s * 14 / n, iv, iu + s * 24 / n, iv, 6.0, 0, target=bars)
    cv.alb[:] = cv.alb * (1 - bars[..., None]) + lowvis * bars[..., None]
    tri = np.zeros((n, n), np.float32)
    tu, tvv = 6.2 / L, fold_v("core", 0.70)
    for a_, b_ in (((0, 6), (-5, -3)), ((-5, -3), (5, -3)), ((5, -3), (0, 6))):
        cv.seg(tu + a_[0] / n, tvv + a_[1] / n, tu + b_[0] / n, tvv + b_[1] / n, 2.0, 0, target=tri)
    cv.alb[:] = cv.alb * (1 - tri[..., None]) + srgb("#b3261e") * tri[..., None]
    chev = np.zeros((n, n), np.float32)
    cu, cvv = 7.25 / L, fold_v("trunk", 0.62)
    for k in range(3):
        o = k * 5 / n
        cv.seg(cu + o, cvv + 6 / n, cu + o + 4 / n, cvv, 1.6, 0, target=chev)
        cv.seg(cu + o + 4 / n, cvv, cu + o, cvv - 6 / n, 1.6, 0, target=chev)
    cv.alb[:] = cv.alb * (1 - chev[..., None]) + srgb("#b3261e") * chev[..., None]

    # ---------------- weathering: streaks aft, exhaust soot
    streak = np.zeros((n, n), np.float32)
    fus_rows = V < ATLAS["boom"][1]
    for _ in range(210):
        if rng.random() < 0.7:
            key = rng.choice(["core", "core", "trunk", "boom"])
            a, b = ATLAS[key]
            u = rng.uniform(2.0, 17.0) / L
            v = a + (b - a) * rng.uniform(0.1, 0.95)
            ln = rng.uniform(0.2, 1.0) / L
        else:
            u = rng.uniform(0.02, 0.98)
            v = rng.uniform(ATLAS["wing"][0], ATLAS["tail"][1])
            ln = rng.uniform(0.2, 1.0) / 6.7 * 0.5
        tmp = np.zeros((n, n), np.float32)
        cv.seg(u, v, min(u + ln, 0.999), v, rng.uniform(1.0, 2.5), 0, target=tmp)
        streak = np.maximum(streak, tmp * rng.uniform(0.05, 0.12))
    cv.alb *= (1 - 0.8 * streak[..., None])
    soot = np.clip((X - 0.88 * L) / (0.12 * L), 0, 1) * fus_rows
    cv.alb *= (1 - 0.35 * soot[..., None])
    cv.rough += 0.08 * soot

    # ---------------- panel line darkening
    cv.alb *= (1 - 0.30 * cv.line[..., None])
    cv.rough = np.clip(cv.rough + 0.06 * cv.line, 0.05, 1.0)

    # ---------------- strip band: intake gradient, black, nozzle heat tint
    s0, s1 = ATLAS["strip"]
    ms = V >= s0
    t_int = np.clip(U / 0.45, 0, 1)
    white, black = srgb("#e8e8e6"), srgb("#0a0a0a")
    g = np.clip((t_int - 0.13) / 0.55, 0, 1)
    col_int = white[None, None, :] * (1 - g[..., None]) + black * g[..., None]
    mi = ms & (U < 0.45)
    cv.alb[mi] = col_int[mi]
    cv.rough[mi] = 0.6
    cv.metal[mi] = 0.0
    mb = ms & (U >= 0.45) & (U < 0.5)
    cv.alb[mb] = black
    tn = np.clip((U - 0.5) / 0.5, 0, 1)
    straw, violet, ti, shroud = srgb("#b08a4a"), srgb("#4a4f7a"), srgb("#6f7378"), srgb("#55595e")
    pet = np.clip((tn - 0.24) / 0.76, 0, 1)
    a1 = np.clip(pet / 0.45, 0, 1)[..., None]
    a2 = np.clip((pet - 0.45) / 0.55, 0, 1)[..., None]
    col_n = (straw * (1 - a1) + violet * a1) * (1 - a2) + ti * a2
    col_n = np.where((tn < 0.24)[..., None], shroud, col_n)
    streaks_n = 0.9 + 0.2 * cv.noise(4, 2, seed=3)
    mn = ms & (U >= 0.5)
    cv.alb[mn] = (col_n * streaks_n[..., None])[mn]
    cv.rough[mn] = 0.35
    cv.metal[mn] = 0.9

    # ---------------- outputs
    alb = np.clip(cv.alb, 0, 1)
    rough = np.clip(cv.rough, 0.05, 1.0)
    h = cv.hgt
    gx = np.zeros_like(h)
    gy = np.zeros_like(h)
    gx[:, 1:-1] = (h[:, 2:] - h[:, :-2]) * 0.5
    gy[1:-1, :] = (h[2:, :] - h[:-2, :]) * 0.5
    s = 2.0
    nx, ny, nz = -gx * s, -gy * s, np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nrm = np.stack([nx / ln, ny / ln, nz / ln], -1) * 0.5 + 0.5
    rm = np.stack([rough, np.clip(cv.metal, 0, 1), np.zeros_like(rough)], -1)
    return alb, rm, nrm


def save_png(arr, path, colorspace='sRGB'):
    import bpy
    n = arr.shape[0]
    img = bpy.data.images.new(os.path.basename(path), n, n, alpha=False)
    rgba = np.concatenate([arr, np.ones((n, n, 1), np.float32)], -1)
    img.pixels.foreach_set(rgba.astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--jet", default="eagle")
    ap.add_argument("--size", type=int, default=1024)
    a = ap.parse_args(argv)
    spec = json.load(open(os.path.join(HERE, "specs", f"{a.jet}.json")))
    alb, rm, nrm = build(spec, a.size)
    out = os.path.join(HERE, "tex")
    os.makedirs(out, exist_ok=True)
    save_png(alb, os.path.join(out, f"{a.jet}_albedo.png"))
    save_png(rm, os.path.join(out, f"{a.jet}_rough.png"))
    save_png(nrm, os.path.join(out, f"{a.jet}_normal.png"))
    print("[tex] wrote", out)


if __name__ == "__main__":
    main()
