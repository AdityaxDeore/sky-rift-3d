"""Cockpit furniture (seat, panel, glareshield, MFDs, HUD, stick, throttle, consoles),
landing gear (hangar only) and small helpers. Positions follow plan section 6 (DEP-relative)."""
import math
from .geom import tube, merge
from .loft import BLACK_UV


def box(c, s, pitch_deg=0.0, uv=BLACK_UV):
    """Axis-aligned box in spec frame, optional pitch (rotation about the lateral y axis)."""
    hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
    a = math.radians(pitch_deg)
    ca, sa = math.cos(a), math.sin(a)
    v = []
    for dx, dy, dz in [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
                       (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]:
        rx, rz = dx * ca + dz * sa, -dx * sa + dz * ca
        v.append((c[0] + rx, c[1] + dy, c[2] + rz))
    f = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]
    return v, f, [[uv] * 4 for _ in f]


def cyl_y(c, r, w, seg=24, profile=None):
    """Body of revolution about a lateral (y) axis: profile = [(axial, radius), ...]."""
    if profile is None:
        profile = [(-w / 2, 0.0), (-w / 2, r), (w / 2, r), (w / 2, 0.0)]
    rings = []
    for a, rr in profile:
        rings.append([(c[0] + rr * math.cos(2 * math.pi * k / seg), c[1] + a,
                       c[2] + rr * math.sin(2 * math.pi * k / seg)) for k in range(seg)])
    v = [p for r_ in rings for p in r_]
    f = []
    for i in range(len(rings) - 1):
        for k in range(seg):
            k1 = (k + 1) % seg
            f.append([i * seg + k, i * seg + k1, (i + 1) * seg + k1, (i + 1) * seg + k])
    return v, f, [[BLACK_UV] * 4 for _ in f]


def tyre(c, r, w, seg=28):
    rim = r * 0.62
    prof = [(-w * 0.42, rim), (-w * 0.5, r * 0.80), (-w * 0.46, r * 0.95), (-w * 0.30, r),
            (w * 0.30, r), (w * 0.46, r * 0.95), (w * 0.5, r * 0.80), (w * 0.42, rim)]
    return cyl_y(c, r, w, seg, prof)


def hub(c, r, w, seg=20):
    prof = [(-w * 0.43, 0.0), (-w * 0.43, r * 0.30), (-w * 0.40, r * 0.64), (w * 0.40, r * 0.64),
            (w * 0.43, r * 0.30), (w * 0.43, 0.0)]
    return cyl_y(c, r, w, seg, prof)


def gear(spec):
    """Returns {node_name: (origin, [(verts, faces, uvs, material_key), ...])}."""
    zg = spec["dims"]["z_ground"]
    g = spec["gear"]
    out = {}
    for name, cfg in g.items():
        x, y = cfg["x"], cfg["y"]
        r, w = cfg["tyre_r"], cfg["tyre_w"]
        axle_z = zg + r
        parts = []
        wy = y + cfg.get("wheel_dy", 0.0)
        parts.append((*tyre((x, wy, axle_z), r, w), "tyre"))
        parts.append((*hub((x, wy, axle_z), r, w), "hub"))
        sy = y
        top = (x + cfg.get("rake", 0.0), sy, cfg["strut_top_z"])
        mid = (x + cfg.get("rake", 0.0) * 0.45, sy, axle_z + r + 0.30)
        v, f = tube([top, mid], cfg["strut_r"], 10)
        parts.append((v, f, [[BLACK_UV] * len(ff) for ff in f], "strut"))
        v, f = tube([mid, (x, sy, axle_z + 0.05)], cfg["strut_r"] * 0.62, 10)
        parts.append((v, f, [[BLACK_UV] * len(ff) for ff in f], "chrome"))
        # fork / axle
        if cfg.get("fork"):
            for s in (-1, 1):
                v, f, u = box((x, sy + s * (w / 2 + 0.03), axle_z + r * 0.5), (0.10, 0.03, r + 0.12))
                parts.append((v, f, u, "strut"))
            v, f, u = box((x, sy, axle_z + r + 0.08), (0.14, w + 0.10, 0.07))
            parts.append((v, f, u, "strut"))
        else:
            v, f = tube([(x, sy, axle_z), (x, wy, axle_z)], 0.05, 8)
            parts.append((v, f, [[BLACK_UV] * len(ff) for ff in f], "strut"))
        # drag brace
        v, f = tube([(x - 0.55, sy, cfg["strut_top_z"] + 0.02), mid], 0.035, 6)
        parts.append((v, f, [[BLACK_UV] * len(ff) for ff in f], "strut"))
        # gear door: thin plate hanging beside the bay
        dz0 = cfg["strut_top_z"] + 0.05
        door_y = sy + cfg.get("door_dy", 0.22)
        v, f, u = box((x - 0.2, door_y, dz0 - 0.33), (cfg.get("door_len", 1.4), 0.02, 0.70))
        parts.append((v, f, u, "strut"))
        out[name] = ((x, y, axle_z), parts)
    return out


def cockpit(spec):
    """Furniture list [(verts, faces, uvs, material_key)] in spec frame."""
    dx, dz = spec["cockpit"]["dep"]
    P = lambda a, b, c: (dx + a, b, dz + c)
    parts = []
    add = lambda vfu, m: parts.append((*vfu, m))
    # glareshield + panel + up-front
    add(box(P(-0.55, 0, -0.21), (0.18, 0.62, 0.08)), "tubdark")
    add(box(P(-0.72, 0, -0.50), (0.05, 0.72, 0.42), pitch_deg=15), "tubdark")
    add(box(P(-0.62, 0, -0.27), (0.06, 0.18, 0.10), pitch_deg=20), "tubdark")
    for sy in (-0.20, 0.20):
        add(box(P(-0.745, sy, -0.45), (0.012, 0.15, 0.15), pitch_deg=15), "mfd")
    add(box(P(-0.735, 0, -0.60), (0.012, 0.14, 0.12), pitch_deg=15), "mfd")
    # HUD combiner: two panes + posts
    for sy in (-0.045, 0.045):
        add(box(P(-0.62, sy, -0.03), (0.006, 0.085, 0.14), pitch_deg=-35), "hud")
    for sy in (-0.095, 0.095):
        v, f = tube([P(-0.60, sy, -0.12), P(-0.66, sy, 0.04)], 0.006, 5)
        parts.append((v, f, [[BLACK_UV] * len(ff) for ff in f], "tubdark"))
    # side consoles
    for sy in (-0.36, 0.36):
        add(box(P(0.05, sy, -0.52), (0.80, 0.18, 0.14)), "tubdark")
        for k in range(10):
            add(box(P(-0.30 + 0.07 * k, sy + (0.03 if k % 2 else -0.03), -0.44), (0.025, 0.025, 0.025)), "knob")
    # stick + throttle
    v, f = tube([P(-0.38, 0, -0.66), P(-0.38, 0, -0.42)], 0.016, 8)
    parts.append((v, f, [[BLACK_UV] * len(ff) for ff in f], "tubdark"))
    add(box(P(-0.38, 0, -0.38), (0.05, 0.04, 0.10)), "grip")
    add(box(P(-0.05, -0.30, -0.38), (0.08, 0.06, 0.12)), "grip")
    # ejection seat on its rails/pedestal down to the tub floor
    add(box(P(0.10, 0, -0.93), (0.34, 0.34, 0.26)), "seatframe")
    add(box(P(0.05, 0, -0.75), (0.48, 0.50, 0.12)), "seatframe")
    add(box(P(0.03, 0, -0.68), (0.44, 0.44, 0.06)), "seat")
    add(box(P(0.26, 0, -0.30), (0.12, 0.50, 0.85), pitch_deg=-12), "seatframe")
    add(box(P(0.21, 0, -0.30), (0.05, 0.42, 0.70), pitch_deg=-12), "seat")
    add(box(P(0.30, 0, 0.02), (0.20, 0.36, 0.20), pitch_deg=-12), "seatframe")
    add(box(P(-0.05, 0, -0.70), (0.04, 0.12, 0.03)), "handle")
    for sy in (-0.12, 0.12):
        v, f = tube([P(0.19, sy, -0.05), P(0.08, sy * 0.7, -0.45), P(0.0, sy * 0.4, -0.66)], 0.012, 4)
        parts.append((v, f, [[BLACK_UV] * len(ff) for ff in f], "harness"))
    return parts


def speed_brake(fus, sb, nx=14, ny=8, t=0.022):
    """Conforming dorsal panel: underside on the fuselage skin, top offset by t."""
    x0, x1, hw = sb["x0"], sb["x1"], sb["half_width"]
    top, bot = [], []
    for i in range(nx + 1):
        x = x0 + (x1 - x0) * i / nx
        for j in range(ny + 1):
            y = -hw + 2 * hw * j / ny
            z = fus.top_z(x, y)
            bot.append((x, y, z - 0.004))
            top.append((x, y, z + t))
    W = ny + 1
    v = top + bot
    off = len(top)
    f = []
    for i in range(nx):
        for j in range(ny):
            a, b, c, d = i * W + j, i * W + j + 1, (i + 1) * W + j + 1, (i + 1) * W + j
            f.append([a, b, c, d])
            f.append([d + off, c + off, b + off, a + off])
    for i in range(nx):
        for j in (0, ny):
            a, d = i * W + j, (i + 1) * W + j
            f.append([a, d, d + off, a + off] if j == 0 else [a, a + off, d + off, d])
    for i in (0, nx):
        for j in range(ny):
            a, b = i * W + j, i * W + j + 1
            f.append([a, a + off, b + off, b] if i == 0 else [a, b, b + off, a + off])
    return v, f
