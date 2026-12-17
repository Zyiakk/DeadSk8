"""Blender (headless): the skateboard's mesh SM_DS_Board.fbx, built from scripts/deadsk8/model.py: the deck (grip top over the
popsicle outline with kick and concave, the edge rounded and banded with its plies, the underside), the two trucks (baseplate with
kingpin boss and pivot housing, hanger, axle with nuts, kingpin stack with cup washers, bushings and nut), four wheels with their
bearing shields, eight bolts (heads flush in the grip, nuts under the baseplates). Slots in names.SLOTS order: Grip, Wood, Metal,
Wheel, Bush, Deck. UVs: grip tiled in metres (model.GRIP_TILE), the underside (slot Deck, stage 2) the picture frame of
model.under_uv (M_DS_Deck maps it onto the picture, look.py), the edge as a band around (ply stripes, v by depth), wheels cylindrical, bushings box projected (tiled), metal
box projected round its part's centre into its cell of the T_DS_Metal atlas (model.METAL_CELLS: cast, worn hanger underside, steel).
Every part must stay inside its bounds in model.parts(), the whole must equal model.bounds(), the triangles stay under BUDGET.
Built in board coordinates (y right) and mirrored in y for Blender: the engine's FBX import mirrors y back.
Prints BOARD OK <triangles>.
Usage: blender -b --factory-startup --python ds_board.py -- <outdir> [--render <dir> [--tex <dir>] [--looks <pictures dir>]]
--render writes tone and textured sheets (8 views around, close-ups of nose, truck, wheel, edge, underside) to <dir>; with --looks
also looks.png: the underside with each picture of that dir (T_DS_DeckDefault.png, Deck_1.png, Deck_2.jpg; fitted as M_DS_Deck
does with look.deck_fit) and the top with two grip colours (LOOK_GRIPS)."""
import math, os, sys
import bpy
from mathutils import Vector, Matrix

W = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(W, "scripts"))
from deadsk8 import model as M, names as N, look as L

ARGS = sys.argv[sys.argv.index("--") + 1:]
OUT = ARGS[0]
os.makedirs(OUT, exist_ok=True)
BUDGET = 12000                   # triangles of the whole board
TILE = 0.08                      # the bushing texture repeats every TILE metres
DECK_ROUGH = 0.45                # M_DS_Deck: a satin print
SHARP_DEG = 50.0                 # smooth below this angle between faces (the 45 degree steps of the rounded deck edge stay smooth)
PI = math.pi


def opt(name, default=None): return ARGS[ARGS.index(name) + 1] if name in ARGS else default


# ------------------------------------------------------------------------------------------------------------- geometry kit
class Part:
    """Vertices, faces, per-corner UVs and slots of one model part, in board coordinates."""

    def __init__(self, name):
        self.name = name; self.v, self.f, self.uv, self.m, self.reg = [], [], [], [], []
        self.region = "steel"            # metal faces added from now on go to this atlas cell ("cast", "hanger" = cast with a worn underside, "steel")

    def add(self, p):
        self.v.append(Vector(p)); return len(self.v) - 1

    def face(self, idx, slot, uv=None):
        self.f.append(tuple(idx)); self.m.append(slot); self.uv.append(uv); self.reg.append(self.region)

    def tube(self, rings, slot, apex0=None, apex1=None, uv=None, closed=True):
        """Quads between rings (equal length; ring points turn right-handed about the direction from ring to ring); faces point
        outwards for a surface whose rings go along the axis. apex0 / apex1 close an end with a point. uv(k, j) -> (u, v), k counts
        from the apex0 (0) when given."""
        n = len(rings[0]); cols = n if closed else n - 1
        idx = [[self.add(p) for p in r] for r in rings]
        off = 1 if apex0 is not None else 0
        U = (lambda k, j: uv(k + off, j)) if uv else (lambda k, j: None)
        for k in range(len(rings) - 1):
            for j in range(cols):
                jn = (j + 1) % n
                self.face([idx[k][j], idx[k][jn], idx[k + 1][jn], idx[k + 1][j]], slot,
                          [U(k, j), U(k, j + 1), U(k + 1, j + 1), U(k + 1, j)] if uv else None)
        if apex0 is not None:
            a = self.add(apex0)
            for j in range(cols):
                self.face([a, idx[0][(j + 1) % n], idx[0][j]], slot, [uv(0, j + 0.5), uv(1, j + 1), uv(1, j)] if uv else None)
        if apex1 is not None:
            a = self.add(apex1); K = len(rings) - 1
            for j in range(cols):
                self.face([idx[K][j], idx[K][(j + 1) % n], a], slot, [U(K, j), U(K, j + 1), uv(K + off + 1, j + 0.5)] if uv else None)

    def revolve(self, centre, axis, profile, n, slot, e1=None, uv=None):
        """A profile [(t, r)] turned about axis through centre (t along axis); r = 0 at an end makes an apex. Faces point outwards
        when the profile runs over the outside with the solid on its right (as t grows along a plain cylinder)."""
        c, ax = Vector(centre), Vector(axis).normalized()
        if e1 is None: e1 = Vector((0.0, 1.0, 0.0)) if abs(ax.y) < 0.9 else Vector((0.0, 0.0, -1.0))
        e1 = (Vector(e1) - ax * ax.dot(Vector(e1))).normalized(); e2 = ax.cross(e1)
        prof = list(profile); a0 = a1 = None
        if prof[0][1] <= 1e-12: a0 = c + ax * prof[0][0]; prof = prof[1:]
        if prof[-1][1] <= 1e-12: a1 = c + ax * prof[-1][0]; prof = prof[:-1]
        rings = [[c + ax * t + (e1 * math.cos(2.0 * PI * j / n) + e2 * math.sin(2.0 * PI * j / n)) * r for j in range(n)] for t, r in prof]
        self.tube(rings, slot, a0, a1, uv)

    def rbox(self, centre, size, r, slot, seg=2, cseg=2):
        """A box with rounded edges and corners (axis-aligned)."""
        hx, hy, hz = (s / 2.0 for s in size); c = Vector(centre)
        steps = [(-hx + r * (1.0 - math.cos(b)), r * (1.0 - math.sin(b))) for b in (PI / 2.0 * t / seg for t in range(seg + 1))]
        steps += [(-x, d) for x, d in reversed(steps)]
        rings = []
        for x, d in steps:
            rc = max(r - d, 1e-5); ring = []
            for q, (sy, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
                for t in range(cseg + 1):
                    a = PI / 2.0 * (q + t / cseg)
                    ring.append(c + Vector((x, sy * (hy - r) + rc * math.cos(a), sz * (hz - r) + rc * math.sin(a))))
            rings.append(ring)
        cen = lambda x: c + Vector((x, 0.0, 0.0))
        self.tube(rings, slot, cen(steps[0][0]), cen(steps[-1][0]))

    def tris(self): return sum(len(f) - 2 for f in self.f)

    def bounds(self): return tuple((min(p[i] for p in self.v), max(p[i] for p in self.v)) for i in range(3))

    def mirrored_x(self, name):
        o = Part(name)
        o.v = [Vector((-p.x, p.y, p.z)) for p in self.v]
        o.f = [tuple(reversed(f)) for f in self.f]
        o.uv = [list(reversed(u)) if u else None for u in self.uv]
        o.m = list(self.m); o.reg = list(self.reg)
        return o


# ------------------------------------------------------------------------------------------------------------------- deck
def build_deck():
    p = Part("Deck"); r = M.EDGE_R
    rows = M.deck_rows(); nr = len(rows)
    top = lambda x, y: (x, y, M.deck_z(x, y))
    bot = lambda x, y: (x, y, M.deck_bottom(x, y))

    def grid(cols, surf, slot, uvf, up):
        idx = []
        for i, row in enumerate(rows):
            if i in (0, nr - 1):
                (x, y), _ = M.stadium(row, r, 1); idx.append([p.add(surf(x, y))] * (cols + 1)); continue
            (xl, yl), _ = M.stadium(row, r, -1); (xr, yr), _ = M.stadium(row, r, 1)
            idx.append([p.add(surf(xl, yl + (yr - yl) * j / cols)) for j in range(cols + 1)])
        uvof = lambda vi: uvf(p.v[vi])
        for i in range(nr - 1):
            for j in range(cols):
                q = [idx[i][j], idx[i + 1][j], idx[i + 1][j + 1], idx[i][j + 1]]          # +z normal
                if not up: q.reverse()
                q = [a for k, a in enumerate(q) if a != q[k - 1]]                         # the poles: triangles
                p.face(q, slot, [uvof(a) for a in q])

    grid(M.TOP_COLS, top, "Grip", lambda v: (v.x / M.GRIP_TILE, v.y / M.GRIP_TILE), True)
    # the underside: its own slot Deck, UV = the picture frame of model.under_uv (u along, v across); Blender's v is the engine's 1 - v
    grid(M.BOTTOM_COLS, bot, "Deck", lambda v: (lambda u, w: (u, 1.0 - w))(*M.under_uv(v.x, v.y)), False)
    # the edge: a band around (counter-clockwise in plan: along the left side to the nose, back along the right), profile from the
    # grip's border over the rounded top corner, the cut side and the rounded bottom corner to the underside's border
    loop = [(rows[0], 1)] + [(rows[i], -1) for i in range(1, nr - 1)] + [(rows[-1], 1)] + [(rows[i], 1) for i in range(nr - 2, 0, -1)]
    s45 = math.sin(PI / 4.0)
    prof = [(r, "t", 0.0), (r * (1.0 - s45), "t", -r * (1.0 - s45)), (0.0, "t", -r), (0.0, "b", r), (r * (1.0 - s45), "b", r * (1.0 - s45)), (r, "b", 0.0)]
    ring_pts, ring_v = [], []
    for row, side in loop:
        col, vs = [], []
        for d, ref, h in prof:
            (x, y), _ = M.stadium(row, d, side)
            zt, zb = M.deck_z(x, y), M.deck_bottom(x, y)
            z = (zt if ref == "t" else zb) + h
            col.append(p.add((x, y, z))); vs.append(M.WOOD_BAND_V * (z - zb) / (zt - zb))
        ring_pts.append(col); ring_v.append(vs)
    per = [0.0]
    for j in range(1, len(loop) + 1):
        a, b = p.v[ring_pts[j - 1][0]], p.v[ring_pts[j % len(loop)][0]]
        per.append(per[-1] + math.hypot(b.x - a.x, b.y - a.y))
    reps = max(1, round(per[-1] / M.BAND_U_M)); uof = lambda j: per[j] / per[-1] * reps
    for j in range(len(loop)):
        jn = (j + 1) % len(loop)
        for k in range(len(prof) - 1):
            q = [(k, j), (k + 1, j), (k + 1, jn), (k, jn)]
            p.face([ring_pts[b][a] for a, b in q], "Wood",
                   [(uof(j), ring_v[j][k]), (uof(j), ring_v[j][k + 1]), (uof(j + 1), ring_v[jn][k + 1]), (uof(j + 1), ring_v[jn][k])])
    return p


# ------------------------------------------------------------------------------------------------------------------ trucks
def kp_axis():
    du, dz = M.kp_dir(); return Vector((du, 0.0, dz))


def kp_centre(u0=M.KP_U):
    return Vector((M.TRUCK_X + u0, 0.0, M.BASE_BOT))


def chamfered(t0, t1, r, c0=0.0, c1=0.0, r_in0=None, r_in1=None):
    """Profile of a cylinder from t0 to t1 of radius r with chamfers c0 / c1 on its ends, closed to r_in (None: open there)."""
    out = [] if r_in0 is None else [(t0, r_in0)]
    out += [(t0, r - c0)] if c0 else []
    out += [(t0 + c0, r), (t1 - c1, r)]
    out += [(t1, r - c1)] if c1 else []
    return out + ([] if r_in1 is None else [(t1, r_in1)])


def build_truck():
    """The front truck (the back one is its mirror image), in board coordinates."""
    parts = {}
    X = M.TRUCK_X; KP, R = M.KINGPIN, M.KP_R; ax = kp_axis(); c = kp_centre()
    # baseplate: a flat cast plate with rounded corners and a bevelled lower edge, a rib under it between kingpin boss and pivot
    # housing; the angled kingpin boss and the pivot housing belong to the plate's casting (the boss is built with the kingpin)
    b = Part("BaseF"); b.region = "cast"
    hx, hy, _ = (s_ / 2.0 for s_ in M.BASE); rc, bev, cs = 0.008, 0.0012, 6
    def outline(d):
        pts = []
        for q, (sx, sy) in enumerate(((1, -1), (1, 1), (-1, 1), (-1, -1))):          # counter-clockwise from above
            cx, cy = sx * (hx - rc), sy * (hy - rc)
            for k in range(cs + 1):
                a = PI / 2.0 * (q - 1 + k / cs)
                pts.append((X + cx + (rc - d) * math.cos(a), cy + (rc - d) * math.sin(a)))
        return pts[::-1]                                                               # clockwise: right-handed about -z
    rings = [[(x, y, M.BASE_TOP) for x, y in outline(0.0)], [(x, y, M.BASE_BOT + bev) for x, y in outline(0.0)],
             [(x, y, M.BASE_BOT) for x, y in outline(bev)]]
    b.tube(rings, "Metal", (X, 0.0, M.BASE_TOP), (X, 0.0, M.BASE_BOT))
    wu, wl, ww, wd = M.WEB
    b.rbox((X + wu, 0.0, M.BASE_BOT + (0.003 - wd) / 2.0), (wl, ww, wd + 0.003), 0.0045, "Metal", seg=3, cseg=3)
    parts["Base"] = b
    # kingpin stack: the plate's boss (cast), then steel: top cup washer, kingpin bolt, bottom cup washer, nut
    k = Part("KingpinF"); k.region = "cast"
    k.revolve(c, ax, chamfered(KP["boss"][0], KP["boss"][1], R["boss"], c1=0.0012, r_in1=R["pin"]), 24, "Metal")
    k.region = "steel"
    t0, t1 = KP["cup_top"]
    k.revolve(c, ax, [(t0, R["boss"] - 0.0015), (t0, R["cup"] - 0.0004), (t0 + 0.0004, R["cup"]), (t1 + 0.0013, R["cup"]), (t1 + 0.0013, R["cup"] - 0.0008)], 24, "Metal")
    t0, t1 = KP["cup_bottom"]
    k.revolve(c, ax, [(t0 - 0.0010, R["cup"] - 0.0010), (t1 - 0.0004, R["cup"] - 0.0010), (t1, R["cup"] - 0.0014), (t1, R["pin"])], 24, "Metal")
    t0, t1 = KP["nut"]
    k.revolve(c, ax, chamfered(t0, t1, R["nut"], 0.0008, 0.0008, R["pin"], R["pin"]), 6, "Metal")
    k.revolve(c, ax, [(t1, R["pin"]), (KP["pin"][1] - 0.0008, R["pin"]), (KP["pin"][1], R["pin"] - 0.0008), (KP["pin"][1], 0.0)], 16, "Metal")
    parts["Kingpin"] = k
    # bushings: a barrel above the hanger, a cone below it, their rims rounded
    t0, t1 = KP["bush_top"]; rb, re = R["bush"], R["bush_end"]
    bt = Part("BushTopF")
    bt.revolve(c, ax, [(t0, re), (t0 + 0.0006, rb - 0.0007), (t0 + 0.0018, rb), (t1 - 0.0018, rb), (t1 - 0.0006, rb - 0.0007), (t1, re)], 24, "Bush")
    parts["BushTop"] = bt
    t0, t1 = KP["bush_bottom"]
    bb = Part("BushBottomF")
    bb.revolve(c, ax, [(t0, re), (t0 + 0.0006, rb - 0.0007), (t0 + 0.0018, rb), (t1 - 0.0010, R["bush_bottom_end"] + 0.0004), (t1, R["bush_bottom_end"])], 24, "Bush")
    parts["BushBottom"] = bb
    # the hanger's bushing seat round the kingpin (cast with the hanger)
    t0, t1 = KP["seat"]
    s = Part("SeatF"); s.region = "cast"
    s.revolve(c, ax, chamfered(t0, t1, R["seat"], 0.0015, 0.0015, re, re), 24, "Metal")
    parts["Seat"] = s
    # pivot: housing cast on the plate, the urethane pivot cup showing at its mouth, the hanger's nose in it
    pv = Part("PivotF"); pc = kp_centre(M.PIVOT_U); pv.region = "cast"
    h0, h1, hr = M.PIVOT["housing"]; n0, n1, nr_ = M.PIVOT["nose"]
    pv.revolve(pc, ax, [(h0, hr), (h1 - 0.0012, hr), (h1, hr - 0.0012), (h1, nr_ + 0.0018)], 24, "Metal")
    pv.revolve(pc, ax, [(h1, nr_ + 0.0018), (h1 + 0.0012, nr_ + 0.0012), (h1 + 0.0012, nr_)], 16, "Bush")
    pv.revolve(pc, ax, [(n0, nr_), (n1, nr_ + 0.0015)], 16, "Metal")
    parts["Pivot"] = pv
    # hanger: per station the convex hull of model.hanger_circles (side view), a triangle seen from the front, a clean tube outside
    hg = Part("HangerF"); hg.region = "hanger"; n = 28
    ys = [-y for y in reversed(M.HANGER_Y) if y > 0.0] + list(M.HANGER_Y)
    rings = []
    for y in ys:
        cs_ = M.hanger_circles(y)
        # directions (cos a, -sin a) in (u, z): +u then -z, right-handed about +y
        rings.append([(X + uz[0], y, uz[1]) for uz in (M.hull_point(cs_, 2.0 * PI * j / n)[0] for j in range(n))])
    hg.tube(rings, "Metal", (X, ys[0], M.AXLE_Z), (X, ys[-1], M.AXLE_Z))
    parts["Hanger"] = hg
    # axle (steel) with chamfered ends and its nuts
    a = Part("AxleF"); ac = (X, 0.0, M.AXLE_Z)
    a.revolve(ac, (0.0, 1.0, 0.0), [(-M.AXLE_HALF, 0.0), (-M.AXLE_HALF, M.AXLE_R - 0.0007), (-M.AXLE_HALF + 0.0007, M.AXLE_R),
                                    (M.AXLE_HALF - 0.0007, M.AXLE_R), (M.AXLE_HALF, M.AXLE_R - 0.0007), (M.AXLE_HALF, 0.0)], 16, "Metal")
    y0, y1, nr2 = M.AXLE_NUT
    for sgn in (1.0, -1.0):
        a.revolve(ac, (0.0, sgn, 0.0), chamfered(y0, y1, nr2, 0.0, 0.0007, None, M.AXLE_R), 6, "Metal")     # the inner face lies on the bearing
    parts["Axle"] = a
    # bolts: heads flush in the grip with a hex socket, nuts under the baseplate
    for su in (1.0, -1.0):
        for sy in (1.0, -1.0):
            x, y = X + su * M.BOLT_U, sy * M.BOLT_Y
            tag = "F%s%s" % ("o" if su > 0 else "i", "R" if sy > 0 else "L")
            parts["Bolt" + tag[1:]] = bolt("Bolt" + tag, x, y)
    return parts


def bolt(name, x, y):
    p = Part(name); n = 12
    z = lambda px, py: M.deck_z(px, py) + 0.0003
    ring = [(x + M.BOLT_HEAD_R * math.cos(2.0 * PI * j / n), y + M.BOLT_HEAD_R * math.sin(2.0 * PI * j / n)) for j in range(n)]
    hexp = []
    for j in range(n):                                          # the socket: a hexagon, two points per side
        a = 2.0 * PI * j / n; k = (j // 2) * 2
        c0 = (math.cos(2.0 * PI * k / n), math.sin(2.0 * PI * k / n)); c1 = (math.cos(2.0 * PI * (k + 2) / n), math.sin(2.0 * PI * (k + 2) / n))
        f = 0.0 if j % 2 == 0 else 0.5
        hexp.append((x + M.BOLT_HEX_R * (c0[0] + (c1[0] - c0[0]) * f), y + M.BOLT_HEX_R * (c0[1] + (c1[1] - c0[1]) * f)))
    o = [p.add((px, py, z(px, py))) for px, py in ring]
    h = [p.add((px, py, z(px, py))) for px, py in hexp]
    d = [p.add((px, py, z(px, py) - M.BOLT_HEX_DEPTH)) for px, py in hexp]
    for j in range(n):
        jn = (j + 1) % n
        p.face([o[j], o[jn], h[jn], h[j]], "Metal")             # counter-clockwise from above: +z
        p.face([h[j], h[jn], d[jn], d[j]], "Metal")             # the socket's walls face inwards
    cz = z(x, y) - M.BOLT_HEX_DEPTH; cc = p.add((x, y, cz))
    for j in range(0, n, 2):
        p.face([cc, d[j], d[(j + 2) % n]], "Metal")
    # the nut under the baseplate
    nr, nh = M.BOLT_NUT
    p.revolve((x, y, M.BASE_BOT), (0.0, 0.0, -1.0), [(0.0, nr), (nh, nr), (nh, 0.0)], 6, "Metal", e1=(1.0, 0.0, 0.0))
    return p


# ------------------------------------------------------------------------------------------------------------------ wheels
def build_wheel(name, x, y):
    p = Part(name); n = 24; prof = M.wheel_profile(); sgn = 1.0 if y > 0 else -1.0
    ln = [0.0]
    for (a0, r0), (a1, r1) in zip(prof, prof[1:]): ln.append(ln[-1] + math.hypot(a1 - a0, r1 - r0))
    uv = lambda k, j: (j / n, ln[min(int(k), len(ln) - 1)] / ln[-1])
    c = (x, y, M.AXLE_Z)
    p.revolve(c, (0.0, sgn, 0.0), prof, n, "Wheel", e1=(0.0, 0.0, -1.0), uv=uv)
    for t, order in ((M.BEARING_IN, -1), (-M.BEARING_IN, 1)):    # bearing shields: facing out of the recess on each side
        pr = [(t, M.AXLE_R), (t, M.BEARING_R)]
        p.revolve(c, (0.0, sgn, 0.0), pr[::order] if order < 0 else pr, 12, "Metal")
    return p


# -------------------------------------------------------------------------------------------------------- Blender objects
_MATS = {}


def material(slot):
    if slot not in _MATS: _MATS[slot] = bpy.data.materials.new(slot)
    return _MATS[slot]


def box_uv(p, nrm):
    ax = max(range(3), key=lambda i: abs(nrm[i]))
    u, v = [(p[1], p[2]), (p[0], p[2]), (p[0], p[1])][ax]
    return u / TILE, v / TILE


def metal_uv(p, nrm, centre, region):
    """Box projection round the part's centre into the region's atlas cell; the hanger's downward faces take the worn cell."""
    ax = max(range(3), key=lambda i: abs(nrm[i]))
    d = p - centre
    a, b = [(d[1], d[2]), (d[0], d[2]), (d[0], d[1])][ax]
    cell = "steel" if region == "steel" else "worn" if region == "hanger" and nrm[2] < -0.55 else "cast"
    u0, v0 = M.METAL_CELLS[cell]
    f = lambda t: min(max(0.5 + t / M.METAL_SPAN, 0.0), 1.0) * M.METAL_CELL
    return u0 + f(a), v0 + f(b)


def to_object(parts, name):
    """One Blender mesh of all parts: y mirrored (see the module text), slots in names.SLOTS order, smooth with sharp edges past
    SHARP_DEG."""
    me = bpy.data.meshes.new(name)
    verts, faces, mats, uvs, regs, cens = [], [], [], [], [], []
    for part in parts:
        base = len(verts)
        verts += [(v.x, -v.y, v.z) for v in part.v]
        faces += [tuple(base + i for i in reversed(f)) for f in part.f]
        mats += part.m; uvs += [list(reversed(u)) if u else None for u in part.uv]; regs += part.reg
        (x0, x1), (y0, y1), (z0, z1) = part.bounds(); cens += [Vector(((x0 + x1) / 2.0, -(y0 + y1) / 2.0, (z0 + z1) / 2.0))] * len(part.f)
    me.from_pydata(verts, [], faces); me.update()
    for s in N.SLOTS: me.materials.append(material(s))
    uvl = me.uv_layers.new(name="UVMap")
    for poly, slot, uv, reg, cen in zip(me.polygons, mats, uvs, regs, cens):
        poly.material_index = N.SLOTS.index(slot); poly.use_smooth = True
        if uv is not None:
            for li, t in zip(poly.loop_indices, uv): uvl.data[li].uv = t
        elif slot == "Metal":
            for li, vi in zip(poly.loop_indices, poly.vertices): uvl.data[li].uv = metal_uv(me.vertices[vi].co, poly.normal, cen, reg)
        else:
            for li, vi in zip(poly.loop_indices, poly.vertices): uvl.data[li].uv = box_uv(me.vertices[vi].co, poly.normal)
    me.set_sharp_from_angle(angle=math.radians(SHARP_DEG))
    if me.validate(): raise SystemExit("%s: mesh needed repairs (degenerate faces?)" % name)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    return o


def check(parts):
    want = {p["name"]: p for p in M.parts()}
    got_names = {p.name for p in parts if p.name != "DeckGrip"}
    if got_names != set(want): raise SystemExit("built parts %s differ from model.parts() %s" % (sorted(got_names ^ set(want)), ""))
    for p in parts:
        w = want[p.name]["bounds"]; g = p.bounds()
        for axis, gg, ww in zip("xyz", g, w):
            if gg[0] < ww[0] - 0.0003 or gg[1] > ww[1] + 0.0003: raise SystemExit("%s leaves its bounds in %s: %s, model %s" % (p.name, axis, gg, ww))
        used = set(p.m)
        if want[p.name]["slot"] not in used: raise SystemExit("%s lacks its slot %s (has %s)" % (p.name, want[p.name]["slot"], used))
    allb = tuple((min(p.bounds()[i][0] for p in parts), max(p.bounds()[i][1] for p in parts)) for i in range(3))
    for axis, g, w in zip("xyz", allb, M.bounds()):
        if abs(g[0] - w[0]) > 0.0003 or abs(g[1] - w[1]) > 0.0003: raise SystemExit("bounds %s %s, model %s" % (axis, g, w))
    return allb


def build():
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete()
    parts = [build_deck()]
    front = build_truck()
    for key, p in front.items():
        parts.append(p); parts.append(p.mirrored_x(p.name[:-1] + "B" if key in ("Base", "Kingpin", "BushTop", "BushBottom", "Seat", "Pivot", "Hanger", "Axle") else "BoltB" + p.name[5:]))
    for x in (M.TRUCK_X, -M.TRUCK_X):
        for y in (M.WHEEL_Y, -M.WHEEL_Y):
            parts.append(build_wheel("Wheel%s%s" % ("F" if x > 0 else "B", "R" if y > 0 else "L"), x, y))
    allb = check(parts)
    tris = sum(p.tris() for p in parts)
    per = {}
    for p in parts: k = p.name.rstrip("FB") if not p.name.startswith(("Bolt", "Wheel")) else p.name[:4] + p.name[5:5]; per[k] = per.get(k, 0) + p.tris()
    print("BOARD triangles " + " ".join("%s=%d" % kv for kv in sorted(per.items())))
    if tris > BUDGET: raise SystemExit("%d triangles, budget %d" % (tris, BUDGET))
    used = {s for p in parts for s in p.m}
    if used != set(N.SLOTS): raise SystemExit("slots used %s, names.SLOTS %s" % (sorted(used), N.SLOTS))
    o = to_object(parts, "SM_DS_Board")
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "SM_DS_Board.fbx"), use_selection=True, global_scale=1.0, apply_unit_scale=True,
                             bake_space_transform=True, object_types={"MESH"}, mesh_smooth_type="EDGE", add_leaf_bones=False)
    print("BOARD bounds %s" % (tuple(tuple(round(v, 4) for v in b) for b in allb),))
    print("BOARD OK %d" % tris)
    return o, parts


# ------------------------------------------------------------------------------------------------------------------ render
FLAT = {"Deck": ((0.80, 0.80, 0.80), 0.5, 0.0), "Grip": ((0.03, 0.03, 0.03), 0.9, 0.0), "Wood": ((0.72, 0.52, 0.30), 0.6, 0.0), "Metal": ((0.62, 0.62, 0.64), 0.35, 0.9),
        "Wheel": ((0.85, 0.82, 0.72), 0.7, 0.0), "Bush": ((0.90, 0.25, 0.06), 0.5, 0.0)}
# (name, camera, target, lens) in Blender coordinates (y = left of the board); 8 views around, then close-ups
AROUND = [("a%03d" % d, (1.55 * math.cos(math.radians(d)) * math.cos(math.radians(24)), 1.55 * math.sin(math.radians(d)) * math.cos(math.radians(24)),
                        0.06 + 1.55 * math.sin(math.radians(24))), (0.0, 0.0, 0.06), 50.0) for d in range(0, 360, 45)]
CLOSE = [("nose", (0.78, -0.30, 0.32), (0.33, 0.0, 0.11), 50.0), ("tail", (-0.70, 0.32, 0.20), (-0.30, 0.0, 0.10), 50.0),
         ("truck_side", (0.18, -0.48, 0.05), (0.18, 0.0, 0.055), 75.0), ("truck_under", (-0.06, -0.22, 0.018), (0.18, 0.0, 0.058), 40.0),
         ("wheel", (0.33, -0.34, 0.07), (0.18, -0.095, 0.03), 85.0), ("edge", (0.06, -0.26, 0.125), (0.0, -0.105, 0.095), 100.0),
         ("underside", (-0.25, -0.35, -1.15), (0.0, 0.0, 0.08), 45.0), ("top", (0.0, -0.05, 1.45), (0.0, 0.0, 0.1), 45.0)]


def deck_material(mat, pic):
    """As M_DS_Deck: the picture sampled at (dot(FitA, (u, v, 1)), dot(FitB, (u, v, 1))) in the engine's UV (v from the top); Blender's
    mesh UV is (u, 1 - v) and its image v runs from the bottom, so both are flipped around the engine's formula."""
    mat.use_nodes = True; mat.use_backface_culling = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(p.outputs[0], out.inputs["Surface"])
    p.inputs["Roughness"].default_value = DECK_ROUGH
    img = bpy.data.images.load(pic, check_existing=True)
    fa, fb = L.deck_fit(*img.size)
    uvn = nt.nodes.new("ShaderNodeUVMap"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(uvn.outputs["UV"], sep.inputs[0])
    def lin(c, src_u, src_v):              # c0 * u + c1 * v + c2 with v = 1 - blender v
        m0 = nt.nodes.new("ShaderNodeMath"); m0.operation = "MULTIPLY_ADD"; nt.links.new(src_u, m0.inputs[0]); m0.inputs[1].default_value = c[0]
        m0.inputs[2].default_value = c[2] + c[1]                       # c1 * (1 - vb) = c1 - c1 * vb
        m1 = nt.nodes.new("ShaderNodeMath"); m1.operation = "MULTIPLY_ADD"; nt.links.new(src_v, m1.inputs[0]); m1.inputs[1].default_value = -c[1]
        nt.links.new(m0.outputs[0], m1.inputs[2]); return m1.outputs[0]
    iu = lin(fa, sep.outputs["X"], sep.outputs["Y"]); iv = lin(fb, sep.outputs["X"], sep.outputs["Y"])
    fl = nt.nodes.new("ShaderNodeMath"); fl.operation = "SUBTRACT"; fl.inputs[0].default_value = 1.0; nt.links.new(iv, fl.inputs[1])
    cmb = nt.nodes.new("ShaderNodeCombineXYZ"); nt.links.new(iu, cmb.inputs[0]); nt.links.new(fl.outputs[0], cmb.inputs[1])
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = img; t.extension = "CLIP"; t.interpolation = "Cubic"
    nt.links.new(cmb.outputs[0], t.inputs["Vector"]); nt.links.new(t.outputs["Color"], p.inputs["Base Color"])


def set_material(mat, slot, tex, grip=None):
    mat.use_nodes = True; mat.use_backface_culling = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(p.outputs[0], out.inputs["Surface"])
    if slot == "Deck":                      # the built-in picture (tools/ds_deck.py) when it is there, else flat
        pic = os.path.join(tex, N.TEX_DECK_DEFAULT.rsplit("/", 1)[1] + ".png") if tex else ""
        if os.path.exists(pic): deck_material(mat, pic); return
        tex = None
    if tex is None:
        c, rgh, met = FLAT[slot]
        p.inputs["Base Color"].default_value = c + (1.0,); p.inputs["Roughness"].default_value = rgh; p.inputs["Metallic"].default_value = met
        return
    img = lambda k, colour: bpy.data.images.load(os.path.join(tex, N.tex_name(slot, k) + ".png"), check_existing=True)
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = img("D", True)
    if slot == "Grip":                    # as M_DS_Grip: the texture times GripColor / GRIP_TONE
        mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs[0].default_value = 1.0
        g = tuple(c / N.GRIP_TONE for c in (grip or N.GRIP_DEFAULT))
        nt.links.new(t.outputs["Color"], mul.inputs[6]); mul.inputs[7].default_value = g + (1.0,)
        nt.links.new(mul.outputs[2], p.inputs["Base Color"])
    else:
        nt.links.new(t.outputs["Color"], p.inputs["Base Color"])
    n = nt.nodes.new("ShaderNodeTexImage"); n.image = img("N", False); n.image.colorspace_settings.name = "Non-Color"
    ns = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(n.outputs["Color"], ns.inputs[0])
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0; nt.links.new(ns.outputs[1], inv.inputs[1])
    nc = nt.nodes.new("ShaderNodeCombineColor"); nt.links.new(ns.outputs[0], nc.inputs[0]); nt.links.new(inv.outputs[0], nc.inputs[1]); nt.links.new(ns.outputs[2], nc.inputs[2])
    nm = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(nc.outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], p.inputs["Normal"])
    m = nt.nodes.new("ShaderNodeTexImage"); m.image = img("M", False); m.image.colorspace_settings.name = "Non-Color"
    sp = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(m.outputs["Color"], sp.inputs[0])
    nt.links.new(sp.outputs[1], p.inputs["Roughness"]); nt.links.new(sp.outputs[2], p.inputs["Metallic"])


def sheet(files, cols, path):
    import numpy as np
    tiles = []
    for f in files:
        im = bpy.data.images.load(f); w, h = im.size
        a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); tiles.append(a.reshape(h, w, 4)[::-1]); bpy.data.images.remove(im)
    h, w = tiles[0].shape[:2]; rows = (len(tiles) + cols - 1) // cols
    out = np.ones((rows * h + (rows - 1) * 6, cols * w + (cols - 1) * 6, 4), np.float32)
    for i, t in enumerate(tiles):
        r, c = divmod(i, cols); out[r * (h + 6):r * (h + 6) + h, c * (w + 6):c * (w + 6) + w] = t
    im = bpy.data.images.new("sheet", out.shape[1], out.shape[0], alpha=True)
    im.pixels.foreach_set(out[::-1].ravel()); im.filepath_raw = path; im.file_format = "PNG"; im.save()
    bpy.data.images.remove(im)


def render(obj, out, tex):
    os.makedirs(os.path.join(out, "views"), exist_ok=True)
    sc = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=20.0, location=(0.0, 0.0, 0.0))
    ground = bpy.context.active_object
    gm = bpy.data.materials.new("Ground"); gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.40, 0.37, 1.0)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9; ground.data.materials.append(gm)
    bpy.ops.object.light_add(type="SUN", rotation=(math.radians(45.0), 0.0, math.radians(-35.0)))
    bpy.context.active_object.data.energy = 3.5; bpy.context.active_object.data.angle = math.radians(4.0)
    w = bpy.data.worlds.new("Sky"); w.use_nodes = True; sc.world = w
    # a neutral studio sky: the camera sees an even light grey, reflections see a bright top fading to a dark ground (as a level
    # would give them), so metal reads as metal and takes no colour from the backdrop
    nt = w.node_tree; bg = nt.nodes["Background"]; bg.inputs["Strength"].default_value = 0.9
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB"); nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    e = ramp.color_ramp.elements; e[0].position, e[0].color = 0.40, (0.30, 0.30, 0.29, 1.0); e[1].position, e[1].color = 0.75, (0.95, 0.95, 0.95, 1.0)
    e.new(0.52).color = (0.58, 0.58, 0.57, 1.0)
    lp = nt.nodes.new("ShaderNodeLightPath"); mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0]); nt.links.new(ramp.outputs[0], mix.inputs[6])
    mix.inputs[7].default_value = (0.66, 0.67, 0.68, 1.0); nt.links.new(mix.outputs[2], bg.inputs["Color"])
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.clip_start = 0.005; cam.data.clip_end = 50.0
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 800, 500
    sc.render.image_settings.file_format = "PNG"
    try: sc.eevee.taa_render_samples = 32
    except AttributeError: pass
    sc.view_settings.view_transform = "Standard"
    have_tex = os.path.exists(os.path.join(tex, N.tex_name("Grip", "D") + ".png"))
    made = []
    for mode in (["tone", "tex"] if have_tex else ["tone"]):
        for m in obj.data.materials: set_material(m, m.name, tex if mode == "tex" else None)
        for group, views, cols in (("board", AROUND, 4), ("close", CLOSE, 4)):
            files = []
            for name, pos, at, lens in views:
                ground.hide_render = pos[2] < 0.0
                cam.location = pos; cam.data.lens = lens
                cam.rotation_euler = (Vector(at) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
                f = os.path.join(out, "views", "%s_%s.png" % (name, mode)); sc.render.filepath = f
                bpy.ops.render.render(write_still=True); files.append(f)
            path = os.path.join(out, "%s_%s.png" % (group, mode)); sheet(files, cols, path); made.append(path)
    print("RENDER OK " + " ".join(made))


LOOK_PICS = ["T_DS_DeckDefault.png", "Deck_1.png", "Deck_2.jpg"]      # tools/ds_deck.py <dir> --test
LOOK_GRIPS = [(0.60, 0.02, 0.02), (0.02, 0.25, 0.60)]                   # linear: red, blue (the default, almost black, is in the board sheets)


def _cam_axes(cam, pos, fwd, up):
    """Point the camera along fwd with up on the picture's top (Blender axes)."""
    z = -Vector(fwd).normalized(); x = Vector(up).cross(z).normalized(); y = z.cross(x)
    cam.location = pos; cam.rotation_euler = Matrix((x, y, z)).transposed().to_euler()


def render_looks(obj, out, tex, pics):
    """looks.png: per picture of pics (dir) the underside straight from below (nose to the right, so a landscape picture reads upright and
    a portrait one lies with its top to the right) and from an angle; then the top with each of LOOK_GRIPS, straight and at an angle."""
    sc = bpy.context.scene; cam = sc.camera; ground = bpy.data.objects["Plane"]
    sc.render.resolution_x, sc.render.resolution_y = 1000, 330
    mats = {m.name: m for m in obj.data.materials}
    for m in obj.data.materials: set_material(m, m.name, tex)
    files = []
    def shot(name, pos, fwd, up, ortho):
        cam.data.type = "ORTHO" if ortho else "PERSP"; cam.data.ortho_scale = 0.88; cam.data.lens = 50.0
        _cam_axes(cam, pos, fwd, up); ground.hide_render = pos[2] < 0.0
        f = os.path.join(out, "views", "look_%s.png" % name); sc.render.filepath = f; bpy.ops.render.render(write_still=True); files.append(f)
    for i, pic in enumerate(pics):
        deck_material(mats["Deck"], pic)
        shot("under%d" % i, (0.0, 0.0, -1.5), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0), True)             # Blender -y = the board's right
        shot("under%d_angle" % i, (0.8, 0.7, -1.05), (-0.8, -0.7, 1.13), (0.0, 0.0, 1.0), False)
    deck_material(mats["Deck"], pics[0])
    for j, gc in enumerate(LOOK_GRIPS):
        set_material(mats["Grip"], "Grip", tex, grip=gc)
        shot("grip%d" % j, (0.0, 0.0, 1.5), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), True)
        shot("grip%d_angle" % j, (-0.95, -0.8, 1.1), (0.95, 0.8, -1.0), (0.0, 0.0, 1.0), False)
    path = os.path.join(out, "looks.png"); sheet(files, 2, path)
    print("RENDER OK " + path)


OBJ, PARTS = build()
if "--render" in ARGS:
    render(OBJ, opt("--render"), opt("--tex", os.path.join(N.build_dir(W), "tex")))
    if "--looks" in ARGS:
        render_looks(OBJ, opt("--render"), opt("--tex", os.path.join(N.build_dir(W), "tex")),
                     [os.path.join(opt("--looks"), f) for f in LOOK_PICS])
