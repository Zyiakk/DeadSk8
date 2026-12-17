"""The real board's shapes as numbers (metres, board axes as board.py: x ahead (nose), y right, z up, origin on the ground between
the wheels): the deck's popsicle outline, its kick and concave, the trucks (baseplate, kingpin stack, hanger, axle), the wheels' turned
profile, the bolts. tools/blender/ds_board.py builds the mesh from these, tests/test_model.py checks them against board.py, and
board.bounds() is bounds() here. The wheel contacts (board.CONTACTS) and the deck top in the middle (board.SEAT) are fixed: the
riding code and the rider's poses stand on them.
Plain Python (Blender, the editor scripts and the tests read it)."""
import math
from . import board as B, names as _N

SLOTS = _N.SLOTS                         # material slots in mesh order: Grip, Wood, Metal, Wheel, Bush

# ---- deck
LENGTH, WIDTH = 0.81, 0.21
HALF_L, HALF_W = LENGTH / 2.0, WIDTH / 2.0
ARC_X = HALF_L - HALF_W                 # centres of the nose and tail half circles (radius HALF_W)
THICK = 0.012                           # seven plies ...
PLIES = 7
PLY = 0.0017                            # ... of 1.7 mm (the texture draws them; the rest is glue and the grip)
TOP_Z = B.SEAT[2]                       # deck top in the middle
KICK_X = 0.215                          # nose and tail bend up from here ...
KICK_DEG = 14.0                         # ... to this angle ...
KICK_BEND = 0.04                        # ... over this length (the slope grows evenly: a bend of radius KICK_BEND / tan(KICK_DEG))
CONCAVE = 0.006                         # the rails stand this much above the middle (a parabola across)
EDGE_R = 0.002                          # rounded deck edges
# deck rows: x of the straight rows (both signs; denser through the bend) and the angles of the rows on the half circles
ROWS_X = [0.0, 0.08, 0.15, 0.215, 0.228, 0.241, 0.255, ARC_X]
ARC_DEG = [78.75, 67.5, 56.25, 45.0, 33.75, 22.5, 11.25]
TOP_COLS, BOTTOM_COLS = 6, 4            # columns across the top and the bottom between the rims
GRIP_TILE = 0.21                        # the grip texture repeats every GRIP_TILE metres (uniform grain over the whole top)
WOOD_BAND_V = 0.125                     # T_DS_Wood: v 0..WOOD_BAND_V is the edge's ply band, the rest the underside (whole length, x -> u)
BAND_U_M = 0.30                         # the ply band repeats along the edge every BAND_U_M metres
# T_DS_Metal is an atlas of three cells (u0, v0), each METAL_CELL wide and showing METAL_SPAN metres, never tiled: cast aluminium
# (baseplate, hanger, kingpin boss), the hanger's underside worn bright by grinding, and steel (axle, kingpin, nuts, washers, bolts,
# bearing shields). Metal faces are box projected round their part's centre into their cell.
METAL_SPAN = 0.24
METAL_CELL = 0.46
METAL_CELLS = {"cast": (0.02, 0.02), "worn": (0.02, 0.52), "steel": (0.52, 0.02)}

# ---- trucks (per side, u = distance from the truck's centre towards the board's end, outboard positive)
TRUCK_X = abs(B.CONTACTS[0][0])          # 0.18: the axles lie over the contacts
WHEEL_Y = abs(B.CONTACTS[0][1])          # 0.095
BASE = (0.064, 0.054, 0.005)            # baseplate under the deck: length (x), width (y), thickness
BASE_TOP = TOP_Z - THICK                 # = deck bottom in the middle
BASE_BOT = BASE_TOP - BASE[2]
BASE_R = 0.002
WEB = (0.006, 0.040, 0.022, 0.007)      # the cast web under the plate between kingpin boss and pivot: u of its centre, length, width, depth
BOLT_U, BOLT_Y = 0.0265, 0.0205         # bolt holes (+-u, +-y): the usual 54 x 41 mm pattern
BOLT_HEAD_R, BOLT_HEX_R, BOLT_HEX_DEPTH = 0.0045, 0.0019, 0.0012
BOLT_NUT = (0.0055, 0.0065)             # nut under the baseplate: circumradius, height
KP_U = -0.010                            # the kingpin leaves the baseplate here (inboard of the truck's centre) ...
KP_TILT = 40.0                           # ... leaning this far from vertical, its lower end inboard
PIVOT_U = 0.019                          # the pivot cup (outboard), its axis parallel to the kingpin
# the kingpin stack along t (metres from the baseplate's bottom along the kingpin, downwards): (t0, t1) per piece. Boss, pin and the
# pivot housing start inside the baseplate and the deck (t < 0), so no end of them shows under the plate's flat bottom
KINGPIN = {"boss": (-0.009, 0.010), "cup_top": (0.010, 0.0115), "bush_top": (0.0115, 0.0215), "seat": (0.0215, 0.0315),
           "bush_bottom": (0.0315, 0.0405), "cup_bottom": (0.0405, 0.042), "nut": (0.042, 0.0495), "pin": (-0.009, 0.053)}
KP_R = {"boss": 0.0105, "cup": 0.0125, "bush": 0.0117, "bush_end": 0.0102, "bush_bottom_end": 0.0090, "seat": 0.0148, "nut": 0.0075, "pin": 0.0047}
PIVOT = {"housing": (-0.009, 0.013, 0.0085), "nose": (0.008, 0.030, 0.0048)}     # (t0, t1, radius)
HANGER_HALF = 0.080                      # hanger: 0.16 m wide
AXLE_Z = 0.053 / 2.0                     # axle height = wheel radius
AXLE_R = 0.004
AXLE_HALF = 0.115                        # the axle ends here (outside the nut)
AXLE_NUT = (0.1075, 0.1135, 0.0068)      # y from, y to, circumradius
# The hanger is one cast body: seen from the side (u, z) the convex hull of a few circles, seen from the front a triangle. In the
# middle (|y| <= HANGER_FLAT) the circles are the axle tube's, a lobe round the bushing seat (inboard, up) and one under the pivot
# nose (outboard, up); towards the ends they slide linearly into the axle tube's circle, which runs on alone from HANGER_TUBE_Y
# to the end as a clean cylinder. Its underside stays straight (the tube's bottom).
HANGER_TUBE_R = 0.0088
HANGER_LOBES = [(0.0, AXLE_Z, 0.0095), (-0.0165, 0.0565, 0.0075), (0.0010, 0.0585, 0.0055)]    # (u, z, r) in the middle
HANGER_FLAT, HANGER_TUBE_Y = 0.013, 0.058
HANGER_ROUND = 0.12                      # the front view's two kinks are rounded over this share of the taper
HANGER_Y = [0.0, 0.006, 0.010, 0.013, 0.016, 0.022, 0.031, 0.040, 0.049, 0.054, 0.058, 0.062, 0.070, 0.077, HANGER_HALF]   # stations (both signs)

# ---- wheels
WHEEL_D, WHEEL_W = 0.053, 0.032
WHEEL_EDGE_R = 0.006
WHEEL_CROWN = 0.0004                     # the tread is this much lower at its edges than in the middle
BEARING_R = 0.0118                       # the bearing's shield, recessed into each side
BEARING_IN = 0.0122                      # its distance from the wheel's middle plane


def kick(x):
    """Height of the kick over the flat at x (both ends)."""
    t = abs(x) - KICK_X
    if t <= 0.0: return 0.0
    k = math.tan(math.radians(KICK_DEG))
    if t < KICK_BEND: return k * t * t / (2.0 * KICK_BEND)
    return k * (KICK_BEND / 2.0 + (t - KICK_BEND))


def kick_slope(x):
    t = abs(x) - KICK_X
    if t <= 0.0: return 0.0
    k = math.tan(math.radians(KICK_DEG))
    return math.copysign(k * min(t / KICK_BEND, 1.0), x)


def deck_z(x, y):
    """Deck top at (x, y): kick plus concave (the middle is the lowest)."""
    return TOP_Z + kick(x) + CONCAVE * (y / HALF_W) ** 2


def deck_bottom(x, y):
    """Deck bottom under (x, y): THICK below the top, measured square to it (the edges are cut vertically)."""
    gx, gy = kick_slope(x), 2.0 * CONCAVE * y / HALF_W ** 2
    return deck_z(x, y) - THICK * math.sqrt(1.0 + gx * gx + gy * gy)


def stadium(row, d, side):
    """Point and outward normal (in plan) of the outline offset inward by d, on a deck row. row: ("x", x) or ("arc", end, deg);
    side: +1 right, -1 left. A row at 0 degrees is the tip (side does not matter)."""
    r = HALF_W - d
    if row[0] == "x": return (row[1], side * r), (0.0, float(side))
    _, e, deg = row; a = math.radians(deg)
    return (e * (ARC_X + r * math.cos(a)), side * r * math.sin(a)), (e * math.cos(a), side * math.sin(a))


def deck_rows():
    """The deck's rows from the tail tip to the nose tip: ("arc", -1, 0) ... ("x", x) ... ("arc", 1, 0)."""
    xs = sorted({s * x for x in ROWS_X for s in (-1.0, 1.0)})
    return [("arc", -1.0, 0.0)] + [("arc", -1.0, a) for a in sorted(ARC_DEG)] + [("x", x) for x in xs] \
        + [("arc", 1.0, a) for a in sorted(ARC_DEG, reverse=True)] + [("arc", 1.0, 0.0)]


def deck_outline(n):
    """n points of the deck's outline in plan, evenly along it, counter-clockwise from the nose tip."""
    per = 4.0 * ARC_X + 2.0 * math.pi * HALF_W
    out = []
    for i in range(n):
        s = per * i / n
        a = math.pi * HALF_W
        if s < a / 2.0: t = s / HALF_W; out.append((ARC_X + HALF_W * math.cos(t), HALF_W * math.sin(t))); continue
        s -= a / 2.0
        if s < 2.0 * ARC_X: out.append((ARC_X - s, HALF_W)); continue
        s -= 2.0 * ARC_X
        if s < a: t = math.pi / 2.0 + s / HALF_W; out.append((-ARC_X + HALF_W * math.cos(t), HALF_W * math.sin(t))); continue
        s -= a
        if s < 2.0 * ARC_X: out.append((-ARC_X + s, -HALF_W)); continue
        s -= 2.0 * ARC_X
        t = 1.5 * math.pi + s / HALF_W; out.append((ARC_X + HALF_W * math.cos(t), HALF_W * math.sin(t)))
    return out


# ---- trucks
def kp_dir():
    a = math.radians(KP_TILT)
    return -math.sin(a), -math.cos(a)                  # (u, z): down and inboard


def kp_point(t, u0=KP_U):
    du, dz = kp_dir()
    return u0 + t * du, BASE_BOT + t * dz


def to_board(u, y, z, end):
    """Truck coordinates (u outboard) of the truck at end (+1 front, -1 back) to board coordinates."""
    return (end * (TRUCK_X + u), y, z)


def hanger_blend(y):
    """1 in the hanger's middle, 0 on its axle tube, linear between (a triangle seen from the front) with rounded kinks."""
    x = (HANGER_TUBE_Y - abs(y)) / (HANGER_TUBE_Y - HANGER_FLAT); w = HANGER_ROUND
    if x <= -w: return 0.0
    if x >= 1.0 + w: return 1.0
    if x < w: return (x + w) ** 2 / (4.0 * w)
    if x > 1.0 - w: return 1.0 - (1.0 + w - x) ** 2 / (4.0 * w)
    return x


def hanger_circles(y):
    """[(u, z, r)] of the hanger's section at y; the section is their convex hull."""
    f = hanger_blend(y)
    return [(c[0] * f, AXLE_Z + (c[1] - AXLE_Z) * f, HANGER_TUBE_R + (c[2] - HANGER_TUBE_R) * f) for c in HANGER_LOBES]


def hull_point(circles, a):
    """The point of the circles' convex hull whose outward normal (in u, z) is (cos a, -sin a), and that normal."""
    du, dz = math.cos(a), -math.sin(a)
    u, z, r = max(circles, key=lambda c: c[0] * du + c[1] * dz + c[2])
    return (u + r * du, z + r * dz), (du, dz)


def wheel_profile():
    """The wheel's turned profile, from the inner bearing recess over the tread to the outer one: (a, r), a along the axle outwards
    from the wheel's middle plane, r from the axle."""
    h, rr, e = WHEEL_W / 2.0, WHEEL_D / 2.0, WHEEL_EDGE_R
    ae = h - e                                         # where the edge rounding starts on the tread
    re = rr - WHEEL_CROWN
    side = [(BEARING_IN, BEARING_R), (h - 0.0003, BEARING_R + 0.0010), (h, re - e)]     # a crisp step into the bearing recess, then the flat side
    arc = [(ae + e * math.sin(math.radians(45.0)), re - e + e * math.cos(math.radians(45.0)))]
    half = side + arc + [(ae, re)]
    return [(-a, r) for a, r in half] + [(0.0, rr)] + [(a, r) for a, r in reversed(half)]


def _cyl_bounds(p0, p1, r):
    """Bounds of a round piece from p0 to p1 (3D) of radius r."""
    d = [b - a for a, b in zip(p0, p1)]; ln = math.sqrt(sum(c * c for c in d)) or 1.0
    d = [c / ln for c in d]
    return tuple((min(p0[i], p1[i]) - r * math.sqrt(max(0.0, 1.0 - d[i] ** 2)), max(p0[i], p1[i]) + r * math.sqrt(max(0.0, 1.0 - d[i] ** 2))) for i in range(3))


def _box(lo, hi): return tuple((min(a, b), max(a, b)) for a, b in zip(lo, hi))


def _kp_piece(end, t0, t1, r, u0=KP_U):
    (u_a, z_a), (u_b, z_b) = kp_point(t0, u0), kp_point(t1, u0)
    return _cyl_bounds(to_board(u_a, 0.0, z_a, end), to_board(u_b, 0.0, z_b, end), r)


def parts():
    """Every part: {"name", "slot", "kind", "centre", "bounds"} (bounds ((x0, x1), (y0, y1), (z0, z1)) in board coordinates). The deck
    carries the slots Grip and Wood; Blender checks that each built part stays inside its bounds and the whole equals bounds()."""
    out = [{"name": "Deck", "slot": "Wood", "kind": "deck", "centre": (0.0, 0.0, TOP_Z),
            "bounds": ((-HALF_L, HALF_L), (-HALF_W, HALF_W), (BASE_TOP, deck_z(HALF_L - EDGE_R, 0.0)))}]
    for end, s in ((1.0, "F"), (-1.0, "B")):
        bx = TRUCK_X * end
        out.append({"name": "Base" + s, "slot": "Metal", "kind": "base", "centre": (bx, 0.0, (BASE_TOP + BASE_BOT) / 2.0),
                    "bounds": ((bx - BASE[0] / 2.0, bx + BASE[0] / 2.0), (-BASE[1] / 2.0, BASE[1] / 2.0), (BASE_BOT - WEB[3], BASE_TOP))})
        secs = [c for y in HANGER_Y for c in hanger_circles(y)]
        u0, u1 = min(c[0] - c[2] for c in secs), max(c[0] + c[2] for c in secs)
        out.append({"name": "Hanger" + s, "slot": "Metal", "kind": "hanger", "centre": (bx, 0.0, AXLE_Z),
                    "bounds": (tuple(sorted((end * (TRUCK_X + u0), end * (TRUCK_X + u1)))), (-HANGER_HALF, HANGER_HALF),
                               (min(c[1] - c[2] for c in secs), max(c[1] + c[2] for c in secs)))})
        out.append({"name": "Axle" + s, "slot": "Metal", "kind": "axle", "centre": (bx, 0.0, AXLE_Z),
                    "bounds": ((bx - AXLE_NUT[2], bx + AXLE_NUT[2]), (-AXLE_HALF, AXLE_HALF), (AXLE_Z - AXLE_NUT[2], AXLE_Z + AXLE_NUT[2]))})
        out.append({"name": "BushTop" + s, "slot": "Bush", "kind": "bushing", "centre": (bx, 0.0, 0.0),
                    "bounds": _kp_piece(end, KINGPIN["bush_top"][0], KINGPIN["bush_top"][1], KP_R["bush"])})
        out.append({"name": "BushBottom" + s, "slot": "Bush", "kind": "bushing", "centre": (bx, 0.0, 0.0),
                    "bounds": _kp_piece(end, KINGPIN["bush_bottom"][0], KINGPIN["bush_bottom"][1], KP_R["bush"])})
        out.append({"name": "Seat" + s, "slot": "Metal", "kind": "seat", "centre": (bx, 0.0, 0.0),
                    "bounds": _kp_piece(end, KINGPIN["seat"][0], KINGPIN["seat"][1], KP_R["seat"])})
        out.append({"name": "Kingpin" + s, "slot": "Metal", "kind": "kingpin", "centre": (bx, 0.0, 0.0),
                    "bounds": _kp_piece(end, KINGPIN["boss"][0], KINGPIN["pin"][1], KP_R["cup"])})
        out.append({"name": "Pivot" + s, "slot": "Metal", "kind": "pivot", "centre": (bx, 0.0, 0.0),
                    "bounds": _kp_piece(end, PIVOT["housing"][0], PIVOT["nose"][1], PIVOT["housing"][2], PIVOT_U)})
        BR = max(BOLT_HEAD_R, BOLT_NUT[0])
        for su in (1.0, -1.0):
            for sy in (1.0, -1.0):
                x, y = end * (TRUCK_X + su * BOLT_U), sy * BOLT_Y
                tag = "%s%s%s" % (s, "o" if su > 0 else "i", "R" if sy > 0 else "L")
                out.append({"name": "Bolt" + tag, "slot": "Metal", "kind": "bolt", "centre": (x, y, 0.0),
                            "bounds": ((x - BR, x + BR), (y - BR, y + BR),
                                       (BASE_BOT - BOLT_NUT[1], deck_z(x, y + sy * BOLT_HEAD_R) + 0.0003))})
        for sy, side in ((1.0, "R"), (-1.0, "L")):
            y = sy * WHEEL_Y; r = WHEEL_D / 2.0
            out.append({"name": "Wheel" + s + side, "slot": "Wheel", "kind": "wheel", "centre": (bx, y, AXLE_Z),
                        "bounds": ((bx - r, bx + r), (y - WHEEL_W / 2.0, y + WHEEL_W / 2.0), (0.0, WHEEL_D))})
    return out


def bounds():
    """((x0, x1), (y0, y1), (z0, z1)) over all parts."""
    ps = [p["bounds"] for p in parts()]
    return tuple((min(b[i][0] for b in ps), max(b[i][1] for b in ps)) for i in range(3))


# ---- the deck's underside picture (stage 2): its own slot Deck and UV. u runs along the flat underside's middle line (arc length
# over kick and bend, 0 at the tail's end of the flat face, 1 at the nose's), v across (0 at the board's left y = -UNDER_HALF_W,
# 1 at its right); the mesh's outline inside that rectangle cuts the nose's and tail's roundings off the picture.
UNDER_HALF_L, UNDER_HALF_W = HALF_L - EDGE_R, HALF_W - EDGE_R
_UNDER_N = 400


def _under_arc():
    xs = [-UNDER_HALF_L + 2.0 * UNDER_HALF_L * i / _UNDER_N for i in range(_UNDER_N + 1)]
    s = [0.0]
    for a, b in zip(xs, xs[1:]): s.append(s[-1] + math.hypot(b - a, deck_bottom(b, 0.0) - deck_bottom(a, 0.0)))
    return xs, s


_UX, _US = _under_arc()
UNDER_LEN = _US[-1]                       # m along the underside
DECK_ASPECT = UNDER_LEN / (2.0 * UNDER_HALF_W)     # the picture's frame: length over width (about 3.95)


def under_uv(x, y):
    """(u, v) of the underside's picture frame at the plan point (x, y), board axes (see above)."""
    x = min(max(x, -UNDER_HALF_L), UNDER_HALF_L)
    i = min(int((x + UNDER_HALF_L) / (2.0 * UNDER_HALF_L) * _UNDER_N), _UNDER_N - 1)
    t = (x - _UX[i]) / (_UX[i + 1] - _UX[i])
    return (_US[i] + t * (_US[i + 1] - _US[i])) / UNDER_LEN, (y + UNDER_HALF_W) / (2.0 * UNDER_HALF_W)
