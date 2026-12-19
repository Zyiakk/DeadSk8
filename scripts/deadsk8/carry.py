"""Stage 5: carrying the board. Pure functions (cm, degrees, s) once here and once as DS_* Blueprint functions (assets/gen/ds_bp_carry.py),
like look.py: the call key's tap and hold (BP_DS_Caller) and the board's place in her hand while she picks it up or drops it
(BP_DS_Board). BP_FUNCS and kit_cases() tie the two together (scripts/test_ride_kit.py in the kit, tests/test_mirror.py offline).

Her mesh space: the game's mesh component space, Unreal axes (cm): +Y her facing, +X her left, z up from her feet (her mesh origin
is on the ground under her). tools/blender/ds_rider.py poses her with the same keys: Blender's armature space is (x, -y, z) of it.
The keys give the grip point (GRIP on the board, held by her right hand) and the board's rotator (roll, pitch, yaw) against her mesh
at a frame of the clip; between keys a smoothstep per segment. The board's origin follows: grip - R * GRIP. A lying board (LYING) is
where the caller spawns one: SPAWN_AHEAD in front of her, across her facing (its +Y along her facing, the nose to her left), the
heel side towards her: she mounts it from there. Plain Python 3.7 (Blender, the editor and the generators read it)."""
import math
from . import ride as _R, settings as _S, model as _M

FPS = 30
HOLD_T = 0.5                # s: the call key held this long is a hold (spec); let go before, a tap
NO_KEY, KEY_TAP, KEY_HOLD = 0, 1, 2
# A_DS_Pick (whole body, DefaultSlot): she bends, her right hand takes the tail at PICK_GRAB, lifts the board, swings it over her
# right shoulder onto her back; the last frame is A_DS_Carry's pose. A_DS_Drop (whole body): from her back round to the front, down
# across in front of her; it lies at DROP_REL, then she stands up (the mount follows).
PICK_FRAMES = 28
PICK_GRAB = 9
DROP_FRAMES = 19
DROP_REL = 14
PICK_T = (PICK_FRAMES - 1) / float(FPS)
GRAB_T = PICK_GRAB / float(FPS)
DROP_T = (DROP_FRAMES - 1) / float(FPS)
REL_T = DROP_REL / float(FPS)
CARRY_SOCKET = "spine_03"   # her bone the board hangs on while carried (attached keeping its world place at the pick's end)
CARRY_SLOT = "UpperBody"    # Jodi_Anim's slot blended over her locomotion from spine_02 (mesh-space rotation): the carry pose
SPOT_TRACE = 300.0          # cm: BP_DS_BoardSpot looks for the ground this far down (from SPOT_UP above itself)
SPOT_UP = 50.0
SPOT_LIFE = 1.0             # s a spot lives after it spawned its board
REPICK_NEAR = 200.0         # cm: a parked follower picks her lying board up again (after a fight or a fall) only this near it (2026-12-15)
REL_TRACE = 60.0            # cm: the dropped board is put on the ground found this far below/above its place in the table

# board frame (cm): her right wrist over the tail's end (the palm on the grip tape, the fingers round the end), 2 cm in from the end
GRIP = (-(_M.HALF_L * 100.0 - 2.0), 0.0, round(_M.deck_z(-_M.HALF_L + 0.02, 0.0) * 100.0 + 5.0, 1))
# 2026-12-19 (play test): carried, the top (tail) end hid her right forearm; Carry Tuck turns the board about its nose end so the tail
# end moves this far along her facing, in under the forearm (the arm wedges it). Ends: the deck's middle line at its ends (board frame).
TUCK_CM = 8.0
NOSE_END = (round(_M.HALF_L * 100.0, 1), 0.0, round(_M.deck_z(_M.HALF_L - 0.02, 0.0) * 100.0, 1))
TAIL_END = (-NOSE_END[0], 0.0, round(_M.deck_z(-_M.HALF_L + 0.02, 0.0) * 100.0, 1))
LYING = ((0.0, _S.SPAWN_AHEAD, 0.0), (0.0, 0.0, 0.0))                            # (origin, rotator) of the lying board in her mesh space


def vadd(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def vsub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def vmul(a, f): return (a[0] * f, a[1] * f, a[2] * f)


def on_board(p, rot):
    """A point p of the board's frame (cm) in her mesh space, for a board at the origin turned by rot."""
    ax, ay, az = _R.rot_axes(rot)
    return vadd(vadd(vmul(ax, p[0]), vmul(ay, p[1])), vmul(az, p[2]))


def grip_of(origin, rot): return vadd(origin, on_board(GRIP, rot))


LYING_GRIP = grip_of(*LYING)
# (frame, grip point in her mesh space, board rotator): authored with the poses (tools/blender/ds_rider.py renders and checks them)
PICK_KEYS = [
    (0, LYING_GRIP, LYING[1]),
    (PICK_GRAB, LYING_GRIP, LYING[1]),
    (16, (-41.0, 16.0, 84.0), (0.0, -75.0, 60.0)),
    (22, (-28.0, -6.0, 138.0), (-15.0, -100.0, 100.0)),
    (PICK_FRAMES - 1, (-17.0, -11.0, 146.0), (-46.0, -106.0, 135.0)),
]
DROP_KEYS = [
    (0, PICK_KEYS[-1][1], PICK_KEYS[-1][2]),
    (5, (-28.0, -6.0, 138.0), (-15.0, -100.0, 100.0)),
    (10, (-41.0, 16.0, 78.0), (0.0, -72.0, 60.0)),
    (DROP_REL, LYING_GRIP, LYING[1]),
    (DROP_FRAMES - 1, LYING_GRIP, LYING[1]),
]


def _clamp(v, lo, hi): return max(lo, min(hi, v))


def _ease(u):
    u = _clamp(u, 0.0, 1.0); return u * u * (3.0 - 2.0 * u)


def key_value(keys, idx, t):
    """keys[..][idx] at time t (s): before the first key the first, after the last the last, between two keys a smoothstep."""
    f = t * FPS
    out = keys[-1][idx]
    for (f0, *a), (f1, *b) in reversed(list(zip(keys[:-1], keys[1:]))):
        s = _ease((f - f0) / float(f1 - f0))
        seg = vadd(a[idx - 1], vmul(vsub(b[idx - 1], a[idx - 1]), s))
        out = seg if f < f1 else out
    return out


def _origin(keys, t):
    rot = key_value(keys, 2, t)
    return vsub(key_value(keys, 1, t), on_board(GRIP, rot))


def pick_loc(t): return _origin(PICK_KEYS, t)
def pick_rot(t): return key_value(PICK_KEYS, 2, t)
def drop_loc(t): return _origin(DROP_KEYS, t)
def drop_rot(t): return key_value(DROP_KEYS, 2, t)


def pick_alpha(t):
    """The share of the table against where the board lay when she began: it flies into her hand until GRAB_T."""
    return _ease(t / GRAB_T)


def key_next(t, down, was, dt):
    """The call key's state: the time it has been held (a fresh press: 0), -1 when nothing is open (let go, or the hold fired)."""
    if down and not was: return 0.0
    if down and t >= 0.0 and t + dt < HOLD_T: return t + dt
    return -1.0


def key_act(t, down, was, dt):
    """KEY_HOLD once when the held time reaches HOLD_T while down, KEY_TAP when it is let go before, else NO_KEY."""
    if down and not was: return NO_KEY
    if down and t >= 0.0 and t + dt >= HOLD_T: return KEY_HOLD
    if (not down) and t >= 0.0: return KEY_TAP
    return NO_KEY


F, B_, V, I_ = "float", "bool", "vector", "int"
BP_FUNCS = {
    "DS_KeyNext": (key_next, [("T", F), ("Down", B_), ("Was", B_), ("DT", F)], F),
    "DS_KeyAct": (key_act, [("T", F), ("Down", B_), ("Was", B_), ("DT", F)], I_),
    "DS_PickAlpha": (pick_alpha, [("T", F)], F),
    "DS_PickLoc": (pick_loc, [("T", F)], V),
    "DS_PickRot": (pick_rot, [("T", F)], V),
    "DS_DropLoc": (drop_loc, [("T", F)], V),
    "DS_DropRot": (drop_rot, [("T", F)], V),
}
CALLER_FUNCS = ("DS_KeyNext", "DS_KeyAct")      # on BP_DS_Caller; the rest on BP_DS_Board


def kit_cases():
    out = []
    add = lambda fn, *a: out.append((fn, a, BP_FUNCS[fn][0](*a)))
    for dt in (1.0 / 144.0, 1.0 / 30.0, 0.05):
        for t in (-1.0, 0.0, 0.2, HOLD_T - 0.02, HOLD_T, 0.8):
            for down in (False, True):
                for was in (False, True):
                    add("DS_KeyNext", t, down, was, dt); add("DS_KeyAct", t, down, was, dt)
    ts = sorted({-0.1, 0.0, 0.5 / FPS, GRAB_T * 0.5, GRAB_T, 0.4, REL_T, 0.55, DROP_T, 0.7, PICK_T, 1.2}
                | {(f + 0.37) / FPS for f, _, _ in PICK_KEYS + DROP_KEYS})
    for t in ts:
        add("DS_PickAlpha", t)
        for fn in ("DS_PickLoc", "DS_PickRot", "DS_DropLoc", "DS_DropRot"): add(fn, t)
    return out
