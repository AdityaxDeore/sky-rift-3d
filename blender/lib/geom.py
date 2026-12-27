"""Shared geometry helpers: spec->Blender mapping, monotone interpolation, mesh builders.

Spec frame: x aft from nose tip, y starboard, z up from FRL (metres).
Blender frame: nose +Y, X starboard, Z up, origin at the CG station x_cg.
"""
import math
import bpy
import bmesh
from mathutils import Vector

XCG = 0.0  # set by build_jet from the spec


def set_cg(x):
    global XCG
    XCG = x


def B(p):
    """spec (x, y, z) -> Blender (X, Y, Z)."""
    return (p[1], XCG - p[0], p[2])


def S(v):
    """Blender (X, Y, Z) -> spec (x, y, z)."""
    return (XCG - v[1], v[0], v[2])


# ---------------------------------------------------------------- interpolation
class Pchip:
    """Fritsch-Carlson monotone cubic: no overshoot between stations."""

    def __init__(self, xs, ys):
        self.x = list(xs)
        self.y = list(ys)
        n = len(xs)
        h = [xs[i + 1] - xs[i] for i in range(n - 1)]
        d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
        m = [0.0] * n
        if n == 2:
            m = [d[0], d[0]]
        else:
            m[0] = d[0]
            m[-1] = d[-1]
            for i in range(1, n - 1):
                if d[i - 1] * d[i] <= 0:
                    m[i] = 0.0
                else:
                    w1 = 2 * h[i] + h[i - 1]
                    w2 = h[i] + 2 * h[i - 1]
                    m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
        self.m, self.h = m, h

    def __call__(self, x):
        xs = self.x
        if x <= xs[0]:
            return self.y[0]
        if x >= xs[-1]:
            return self.y[-1]
        i = 0
        while xs[i + 1] < x:
            i += 1
        h = self.h[i]
        t = (x - xs[i]) / h
        y0, y1, m0, m1 = self.y[i], self.y[i + 1], self.m[i], self.m[i + 1]
        t2, t3 = t * t, t * t * t
        return ((2 * t3 - 3 * t2 + 1) * y0 + (t3 - 2 * t2 + t) * h * m0
                + (-2 * t3 + 3 * t2) * y1 + (t3 - t2) * h * m1)


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def plin(pts, x):
    """Piecewise-linear lookup in [(x, y), ...]."""
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x <= x1:
            return lerp(y0, y1, (x - x0) / (x1 - x0))
    return pts[-1][1]


def resample_closed_half(pts, n, curv_w=0.35):
    """Resample an open polyline (half section, bottom->top) to n points,
    spacing by arc length plus a curvature term so corners keep vertices."""
    seg = []
    for i in range(len(pts) - 1):
        seg.append(math.dist(pts[i], pts[i + 1]))
    total = sum(seg) or 1e-9
    turn = [0.0] * len(pts)
    for i in range(1, len(pts) - 1):
        ax, ay = pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]
        bx, by = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
        la, lb = math.hypot(ax, ay), math.hypot(bx, by)
        if la > 1e-12 and lb > 1e-12:
            c = max(-1.0, min(1.0, (ax * bx + ay * by) / (la * lb)))
            turn[i] = math.acos(c)
    w = [0.0]
    for i in range(len(seg)):
        w.append(w[-1] + seg[i] + curv_w * total / math.pi * 0.5 * (turn[i] + turn[i + 1]))
    W = w[-1] or 1e-9
    out = []
    j = 0
    for k in range(n):
        target = W * k / (n - 1)
        while j < len(w) - 2 and w[j + 1] < target:
            j += 1
        span = w[j + 1] - w[j]
        t = 0.0 if span < 1e-12 else (target - w[j]) / span
        out.append((lerp(pts[j][0], pts[j + 1][0], t), lerp(pts[j][1], pts[j + 1][1], t)))
    return out


def full_ring_from_half(half):
    """half: bottom-centre -> starboard -> top-centre (n points, y >= 0).
    Returns a closed loop (2n-2 points) starting at the bottom centre,
    going up the starboard side, over the top and down the port side."""
    ring = list(half)
    for (y, z) in reversed(half[1:-1]):
        ring.append((-y, z))
    return ring


# ---------------------------------------------------------------- mesh building
def link(obj, coll=None):
    (coll or bpy.context.scene.collection).objects.link(obj)
    return obj


def make_mesh(name, verts_spec, faces, uvs=None, origin_spec=(0.0, 0.0, 0.0),
              smooth=True, material=None, mat_index=None, parent=None, coll=None):
    """verts in spec frame. uvs: list (per face) of lists of (u, v) matching face order.
    origin_spec: object origin in spec frame (verts are stored relative to it)."""
    o = Vector(B(origin_spec))
    verts = [Vector(B(p)) - o for p in verts_spec]
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    if uvs is not None:
        uvl = me.uv_layers.new(name="UVMap")
        flat = []
        for fuv in uvs:
            for uv in fuv:
                flat.extend(uv)
        uvl.data.foreach_set("uv", flat)
    me.validate(clean_customdata=False)
    me.update()
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    link(ob, coll)
    if material is not None:
        mats = material if isinstance(material, (list, tuple)) else [material]
        for m in mats:
            me.materials.append(m)
        if mat_index is not None:
            me.polygons.foreach_set("material_index", mat_index)
    if parent is not None:
        set_parent(ob, parent)
        ob.location = o - world_loc(parent)
    else:
        ob.location = o
    return ob


def world_loc(ob):
    """All nodes are unrotated/unscaled, so world position is the sum of locations."""
    v = Vector((0, 0, 0))
    while ob is not None:
        v += ob.location
        ob = ob.parent
    return v


def set_parent(ob, parent):
    ob.parent = parent
    ob.matrix_parent_inverse.identity()


def empty(name, origin_spec=(0, 0, 0), parent=None, coll=None, size=0.3):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = size
    link(e, coll)
    w = Vector(B(origin_spec))
    if parent is not None:
        set_parent(e, parent)
        e.location = w - world_loc(parent)
    else:
        e.location = w
    return e


def grid_faces(rings_n, ring_len, closed=True, flip=False):
    """Quad faces between consecutive rings. Returns faces + (i, j) grid coords per corner."""
    faces, coords = [], []
    jmax = ring_len if closed else ring_len - 1
    for i in range(rings_n - 1):
        for j in range(jmax):
            j1 = (j + 1) % ring_len
            a, b, c, d = i * ring_len + j, i * ring_len + j1, (i + 1) * ring_len + j1, (i + 1) * ring_len + j
            cc = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
            f = [a, b, c, d]
            if flip:
                f.reverse()
                cc.reverse()
            faces.append(f)
            coords.append(cc)
    return faces, coords


def loft_mesh(rings, uv_fn=None, cap_start=True, cap_end=True, closed=True, flip=False,
              cap_uv=(0.995, 0.985)):
    """rings: list of equal-length lists of spec points. A ring whose points
    all coincide becomes a single tip vertex. Returns verts, faces, uvs.
    uv_fn(i, j) -> (u, v) where j may equal ring_len for the seam column."""
    n = len(rings[0])
    verts, faces, uvs = [], [], []
    ring_ids = []
    for ring in rings:
        span = max(math.dist(ring[0], p) for p in ring)
        if span < 1e-6:
            ring_ids.append([len(verts)] * n)
            verts.append(ring[0])
        else:
            ids = list(range(len(verts), len(verts) + n))
            verts.extend(ring)
            ring_ids.append(ids)
    jmax = n if closed else n - 1
    for i in range(len(rings) - 1):
        for j in range(jmax):
            j1 = (j + 1) % n
            q = [ring_ids[i][j], ring_ids[i][j1], ring_ids[i + 1][j1], ring_ids[i + 1][j]]
            cc = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
            # collapse degenerate (tip) quads to triangles
            keep, kc = [], []
            for vid, c in zip(q, cc):
                if vid not in keep:
                    keep.append(vid)
                    kc.append(c)
            if len(keep) < 3:
                continue
            if flip:
                keep.reverse()
                kc.reverse()
            faces.append(keep)
            uvs.append([uv_fn(*c) if uv_fn else (0.0, 0.0) for c in kc])

    def cap(ids, ring, reverse):
        if len(set(ids)) == 1:
            return
        cx = sum(p[0] for p in ring) / n
        cy = sum(p[1] for p in ring) / n
        cz = sum(p[2] for p in ring) / n
        ci = len(verts)
        verts.append((cx, cy, cz))
        for j in range(n):
            j1 = (j + 1) % n
            f = [ci, ids[j], ids[j1]]
            if reverse:
                f = [ci, ids[j1], ids[j]]
            if flip:
                f.reverse()
            faces.append(f)
            uvs.append([cap_uv] * 3)

    if closed and cap_start:
        cap(ring_ids[0], rings[0], False)
    if closed and cap_end:
        cap(ring_ids[-1], rings[-1], True)
    return verts, faces, uvs


def tube(points, r, sides=6, closed_ends=True):
    """Sweep a circle of radius r along a spec-frame polyline. Returns verts, faces."""
    verts, faces = [], []
    n = len(points)
    prev_nrm = None
    for i, p in enumerate(points):
        if i == 0:
            t = Vector(points[1]) - Vector(points[0])
        elif i == n - 1:
            t = Vector(points[-1]) - Vector(points[-2])
        else:
            t = (Vector(points[i + 1]) - Vector(points[i])).normalized() + \
                (Vector(points[i]) - Vector(points[i - 1])).normalized()
        t.normalize()
        if prev_nrm is None:
            up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((0, 1, 0))
            nrm = t.cross(up).normalized()
        else:
            nrm = (prev_nrm - t * prev_nrm.dot(t)).normalized()
        prev_nrm = nrm
        bin_ = t.cross(nrm).normalized()
        for k in range(sides):
            a = 2 * math.pi * k / sides
            q = Vector(p) + (nrm * math.cos(a) + bin_ * math.sin(a)) * r
            verts.append(tuple(q))
    for i in range(n - 1):
        for k in range(sides):
            k1 = (k + 1) % sides
            faces.append([i * sides + k, i * sides + k1, (i + 1) * sides + k1, (i + 1) * sides + k])
    if closed_ends:
        faces.append(list(reversed(range(sides))))
        faces.append([(n - 1) * sides + k for k in range(sides)])
    return verts, faces


def merge(parts):
    """parts: list of (verts, faces[, uvs]). Returns concatenated verts, faces, uvs."""
    V, F, U = [], [], []
    for part in parts:
        v, f = part[0], part[1]
        u = part[2] if len(part) > 2 else [[(0.0, 0.0)] * len(ff) for ff in f]
        off = len(V)
        V.extend(v)
        F.extend([[i + off for i in ff] for ff in f])
        U.extend(u)
    return V, F, U


def mirror_y(verts, faces, uvs=None):
    v = [(p[0], -p[1], p[2]) for p in verts]
    f = [list(reversed(ff)) for ff in faces]
    u = [list(reversed(uu)) for uu in uvs] if uvs is not None else None
    return v, f, u


def recalc_normals(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()


def boolean(target, cutter, op):
    mod = target.modifiers.new(name=f"bool_{cutter.name}", type='BOOLEAN')
    mod.operation = op
    mod.object = cutter
    mod.solver = 'EXACT'
    mod.use_self = False
    mod.use_hole_tolerant = False
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)


def tri_count(ob):
    me = ob.data
    return sum(len(p.vertices) - 2 for p in me.polygons)


def material(name, color, rough=0.5, metal=0.0, alpha=1.0, emit=None, emit_s=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    if isinstance(color, str):
        color = hex_lin(color)
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Alpha"].default_value = alpha
    if emit is not None:
        b.inputs["Emission Color"].default_value = (*(hex_lin(emit) if isinstance(emit, str) else emit), 1)
        b.inputs["Emission Strength"].default_value = emit_s
    if alpha < 1.0:
        m.surface_render_method = 'BLENDED'
    return m


def srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def hex_lin(h):
    return tuple(srgb_to_lin(c) for c in hex_rgb(h))
