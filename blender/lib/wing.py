"""Lifting surfaces: symmetric airfoil (NACA 4-digit thickness form with an open
trailing edge of te metres), swept along a planform given by LE/TE functions of the
span coordinate d, mapped into the spec frame by a span/normal basis in the y-z plane.

Supports chord truncation (control-surface coves), chord sub-ranges (the control
surfaces themselves) and LE steps (dogtooth, raked tips) via doubled sections."""
import math


def yt(xi, tc, c, te):
    s = math.sqrt(max(xi, 0.0))
    base = 5 * tc * c * (0.2969 * s - 0.1260 * xi - 0.3516 * xi ** 2 + 0.2843 * xi ** 3 - 0.1036 * xi ** 4)
    return max(base, 0.0) + 0.5 * te * xi


def spacing(n, xa, xb):
    """Chordwise stations in [xa, xb]: cosine clustering at a true LE, half-cosine otherwise."""
    out = []
    for k in range(n):
        t = k / (n - 1)
        if xa <= 1e-9:
            s = 0.5 * (1 - math.cos(math.pi * t))
        else:
            s = t
        out.append(xa + (xb - xa) * s)
    return out


class Surface:
    def __init__(self, le, te, tc, y0, z0, es, en, te_thick):
        """le(d), te(d), tc(d): planform and thickness ratio along span coordinate d.
        es, en: unit vectors (dy, dz) for span and thickness directions."""
        self.le, self.te, self.tc = le, te, tc
        self.y0, self.z0, self.es, self.en, self.te_thick = y0, z0, es, en, te_thick

    def point(self, x, d, t):
        return (x, self.y0 + d * self.es[0] + t * self.en[0], self.z0 + d * self.es[1] + t * self.en[1])

    def section(self, d, xa, xb, n):
        """Closed loop of spec points + side tags ('top'/'bot') + cap pairs."""
        le, c, tc = self.le(d), self.te(d) - self.le(d), self.tc(d)
        xis = spacing(n, xa, xb)
        up = [(le + xi * c, yt(xi, tc, c, self.te_thick)) for xi in xis]
        loop, side = [], []
        for x, h in reversed(up):
            loop.append(self.point(x, d, h))
            side.append('top')
        start = 1 if xa <= 1e-9 else 0
        for x, h in up[start:]:
            loop.append(self.point(x, d, -h))
            side.append('bot')
        return loop, side

    def build(self, ds, extent, n, uv_fn, cap_root=True, cap_tip=True):
        """ds: span stations; extent(d) -> (xa, xb) chord fractions; n chordwise points/side.
        Returns verts, faces, uvs (one closed shell)."""
        rings, sides = [], []
        for d in ds:
            xa, xb = extent(d)
            loop, side = self.section(d, xa, xb, n)
            rings.append(loop)
            sides.append(side)
        M = len(rings[0])
        verts = [p for r in rings for p in r]
        faces, uvs = [], []
        for i in range(len(rings) - 1):
            for j in range(M):
                j1 = (j + 1) % M
                f = [i * M + j, i * M + j1, (i + 1) * M + j1, (i + 1) * M + j]
                sd = 'top' if (sides[i][j] == 'top' and sides[i][j1] == 'top') else 'bot'
                faces.append(f)
                uvs.append([uv_fn(verts[k], sd) for k in f])
        shared_le = (M % 2 == 1)
        n_side = (M + 1) // 2 if shared_le else M // 2

        def cap(i, flip):
            base = i * M
            # upper index for chord k (0 = front): n_side-1-k ; lower: n_side-1+k (shared LE) or n_side+k
            for k in range(n_side - 1):
                u0, u1 = base + n_side - 1 - k, base + n_side - 2 - k
                if shared_le:
                    l0, l1 = base + n_side - 1 + k, base + n_side + k
                else:
                    l0, l1 = base + n_side + k, base + n_side + k + 1
                f = [u0, u1, l1, l0]
                f = [v for idx, v in enumerate(f) if v not in f[:idx]]
                if flip:
                    f.reverse()
                faces.append(f)
                uvs.append([uv_fn(verts[v], 'top') for v in f])
            if not shared_le:
                f = [base + n_side - 1, base + n_side]  # front blunt face is in the loop already
        if cap_root:
            cap(0, False)
        if cap_tip:
            cap(len(rings) - 1, True)
        return verts, faces, uvs


def span_stations(keys, count, eps=0.004):
    """keys: list of (d, kind) where kind 'step' doubles the section at d (d, d+eps).
    Fills to ~count sections distributed by length."""
    hard = []
    for d, kind in keys:
        hard.append(d)
        if kind == 'step':
            hard.append(d + eps)
    hard = sorted(set(round(h, 6) for h in hard))
    a, b = hard[0], hard[-1]
    out = list(hard)
    fill = max(0, count - len(hard))
    tol = (b - a) / max(1, 3 * count)
    for k in range(1, fill + 1):
        d = a + (b - a) * k / (fill + 1)
        if all(abs(d - h) > max(tol, 2 * eps) for h in out):
            out.append(d)
    return sorted(out)
