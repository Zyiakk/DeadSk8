"""The rider's poses as numbers: key poses per clip of A_DS_Ride (pose.CLIPS) and of the falls (pose.FALLS), interpolated to one pose
per frame. tools/blender/ds_rider.py turns each pose into bone rotations on Jodi's kit rig (tools/blender/ds_rig.py) and checks it.

Rig space (cm, degrees): she faces -Y, +X is her left, +Z up. In A_DS_Ride her mesh origin is board.SEAT (deck top, middle): the nose
is at +X (regular stance, left foot ahead), the toe side (the board's right) at -Y, the ground at GROUND. In the falls her origin is
on the ground (z 0) as in the game's own animations.

A pose is a dict of named tuples:
  pel (x, y, z)            pelvis bone head. Ride: for a flat bare foot on the deck (ds_rider adds the shoe's raise); falls: as is.
  prot (yaw, pitch, roll)  pelvis turn: yaw towards the nose (+X), pitch forward, roll towards her left (+X); applied roll, pitch, yaw
                           about the mesh axes
  spine (yaw, pitch, roll) the trunk's turn on top of the pelvis, shared over spine_01..03
  neck (yaw, pitch), head (yaw, pitch, roll)
  foot_<s> (x, y, z, yaw, tilt)  ankle x, y; z = height of the bare sole's lowest point (DECK or GROUND when standing on it; the
                           Blender side raises a foot where it would go into the deck or the ground); yaw of the toes towards +X from
                           straight ahead (-Y); tilt = toes down (heel up)
  frel_<s>                 0 .. 1: the foot follows its calf (lying) instead of keeping yaw and tilt in mesh space
  knee_<s> (x, y, z)       knee pole in the pelvis' frame, x towards her own side
  hand_<s> (x, y, z)       wrist offset from the shoulder in the chest's frame, x towards her own side
  habs_<s> (x, y, z, w)    a wrist target in mesh space (absolute x) and its weight against hand_<s>
  elb_<s> (x, y, z)        elbow pole in the chest's frame, x towards her own side
  clav_<s> (elevation, protraction), roll_<s>, flex_<s> (hand turn and bend), curl_<s> (finger curl)
  slope_<s>                stage 4: degrees the sole tips about the board's lateral axis (+: the nose side up), flush on a tipped deck
  thumb_<s> (curl, y, x)   0.2.0: the thumb's own curl on top of curl_<s>, and a turn of its root about its local y and x (0: as before)
  free                     0.2.0: 0 .. 1, share of the shoe's raise taken off her body (the Christ Air: her feet off the board, the
                           board in her hand where the board's Blueprint has it whatever she wears)
Between keys: linear for the sweep Lean (its phase is the lean), monotone cubic for the others (no overshoot: a planted foot holds
still). Plain Python 3.7 (Blender and the tests read it)."""
from . import board as B, pose as P, ride as RI

GROUND = -B.SEAT[2] * 100.0      # -10.1: the ground under the deck top in A_DS_Ride
DECK = 0.0                       # a sole standing on the deck (the concave and the kick raise it: ds_rider puts it on the surface)
FLOOR = 0.0                      # the ground in the falls
PELVIS_UP = 88.5                 # her pelvis standing upright (the kit's rest) over a flat bare sole at height 0
ANKLE_REST = 7.4                 # ankle over the ground in the game's own standing animations (the foot at rest: the highest heel)
FLAT_FOOT, FLAT_BALL = 50.0, 30.0    # degrees the game's AnimBP turns foot and ball back at heel ratio 0 (barefoot)
DECK_HALF_L = 40.5               # the deck's half length (model.HALF_L in cm)
SIDES = "lr"
ARM = 44.5                       # shoulder to wrist of a loose arm (the kit's arm is 46.8 cm straight): elbows a little bent


def A(out, fwd, length=ARM):
    """A loose arm's wrist offset in the chest's frame: `out` to her side, `fwd` forward, hanging the rest of `length` down."""
    return (out, -fwd, -(max(length * length - out * out - fwd * fwd, 0.0)) ** 0.5)

# ------------------------------------------------------------------------------------------------------------- the stance
# Regular, sideways: front (left) foot over the front bolts, 60 degrees to the board's axis, back foot over the back bolts, 85
# degrees. Knees soft (pelvis 8 cm under upright), the pelvis a little to the heel side, the trunk 25 degrees open to the nose, the
# head looking over the left shoulder down the line (70 degrees), arms loose and a little out.
STANCE = {
    "pel": (-2.0, 4.0, PELVIS_UP - 9.0), "prot": (8.0, 6.0, 0.0), "spine": (17.0, 9.0, -2.0),
    "neck": (22.0, -4.0), "head": (23.0, -4.0, -3.0),
    "foot_l": (16.0, 3.0, DECK, 30.0, 0.0), "foot_r": (-20.0, 3.0, DECK, 5.0, 0.0), "frel_l": 0.0, "frel_r": 0.0,
    "knee_l": (0.35, -1.0, 0.0), "knee_r": (0.15, -1.0, 0.0),
    "hand_l": A(13.0, 9.0), "hand_r": A(10.0, -3.0), "habs_l": (0.0, 0.0, 0.0, 0.0), "habs_r": (0.0, 0.0, 0.0, 0.0),
    "elb_l": (0.2, 1.0, 0.0), "elb_r": (0.2, 1.0, 0.0), "clav_l": (-2.0, 2.0), "clav_r": (-2.0, 0.0),
    "roll_l": 0.0, "roll_r": 0.0, "flex_l": 8.0, "flex_r": 8.0, "curl_l": 12.0, "curl_r": 14.0,
    "slope_l": 0.0, "slope_r": 0.0, "free": 0.0, "thumb_l": (0.0, 0.0, 0.0), "thumb_r": (0.0, 0.0, 0.0),
}

# the stand the falls end in (feet at her origin, as the game's idle): the foot at rest is the highest heel
STAND = dict(STANCE, pel=(0.0, -1.0, PELVIS_UP - 1.0), prot=(0.0, 0.0, 0.0), spine=(0.0, 1.0, 0.0), neck=(0.0, 0.0),
             head=(0.0, 0.0, 0.0), foot_l=(11.0, 4.0, FLOOR, 6.0, 0.0), foot_r=(-11.0, 4.0, FLOOR, -6.0, 0.0),
             knee_l=(0.1, -1.0, 0.0), knee_r=(0.1, -1.0, 0.0), hand_l=A(7.0, 1.0), hand_r=A(7.0, 1.0),
             clav_l=(-3.0, 0.0), clav_r=(-3.0, 0.0), curl_l=12.0, curl_r=12.0)


# ------------------------------------------------------------------------------------------------------------- key tables
def _keys(base, table):
    """[(frame, overrides)] -> [(frame, pose)]: each key starts from the key before it (the first from base)."""
    out, cur = [], dict(base)
    for f, over in table:
        cur = dict(cur, **over); out.append((f, cur))
    return out


LEAN_KEYS = [  # frame 0 = lean -1 (heel side), 10 = the stance, 20 = +1 (toe side)
    (0, {"pel": (-2.0, 13.0, PELVIS_UP - 15.0), "prot": (8.0, 24.0, -2.0), "spine": (14.0, 8.0, -2.0), "neck": (22.0, -8.0),
         "head": (23.0, -12.0, -3.0), "knee_l": (0.3, -1.0, -0.15), "knee_r": (0.15, -1.0, -0.15),
         "hand_l": A(14.0, 26.0), "hand_r": A(13.0, 22.0), "flex_l": 15.0, "flex_r": 15.0}),
    (10, STANCE),
    (20, {"pel": (-2.0, -12.0, PELVIS_UP - 15.0), "prot": (8.0, 9.0, 2.0), "spine": (17.0, 15.0, -2.0), "neck": (22.0, -8.0),
          "head": (23.0, -10.0, -3.0), "knee_l": (0.35, -1.0, 0.1), "knee_r": (0.15, -1.0, 0.1),
          "hand_l": A(17.0, 20.0), "hand_r": A(14.0, 14.0)}),
]

# Push (regular, pushing with the back foot): she faces the direction of travel. The front foot turned forward over the front bolts
# (20 degrees to the axis), pelvis turned 45 degrees towards the nose at the loop's ready pose (shoulders 70, head looking down the
# line at +X) and 65 in the stroke (shoulders 80). The back foot off the deck, down beside the board on the toe side (frame 5),
# sweeping back along the ground to frame 15 (the pelvis opening back to 55 degrees with the leg), up and back onto the deck behind
# the front foot (23 = 0). The pelvis sinks over the front leg in the stroke, the arms swing against the legs.
_PF = (14.0, 3.0, DECK, 70.0, 0.0)
PUSH_KEYS = [
    (0, {"pel": (2.0, 0.0, PELVIS_UP - 11.0), "prot": (45.0, 8.0, 0.0), "spine": (25.0, 8.0, -2.0), "neck": (12.0, -4.0),
         "head": (10.0, -6.0, -2.0), "foot_l": _PF, "foot_r": (-18.0, 1.0, DECK, 40.0, 0.0), "knee_l": (0.15, -1.0, 0.0),
         "knee_r": (0.15, -1.0, 0.0), "hand_l": A(12.0, 6.0), "hand_r": A(11.0, 0.0)}),
    (2, {"pel": (3.0, -1.0, PELVIS_UP - 14.0), "prot": (53.0, 10.0, -1.0), "foot_r": (-10.0, -10.0, 5.0, 60.0, 10.0)}),
    (5, {"pel": (5.0, -3.0, PELVIS_UP - 20.0), "prot": (65.0, 12.0, -4.0), "spine": (15.0, 8.0, -3.0), "neck": (8.0, -2.0),
         "head": (6.0, -6.0, 0.0), "foot_r": (5.0, -24.0, GROUND, 80.0, 0.0), "knee_r": (0.2, -1.0, 0.2),
         "hand_l": A(12.0, 18.0), "hand_r": A(11.0, -15.0)}),
    (10, {"pel": (2.0, -3.0, PELVIS_UP - 21.0), "foot_r": (-20.0, -24.0, GROUND, 80.0, 0.0), "hand_l": A(12.0, 4.0),
          "hand_r": A(11.0, 0.0)}),
    (15, {"pel": (-1.0, -3.0, PELVIS_UP - 20.0), "prot": (55.0, 14.0, -7.0), "spine": (25.0, 10.0, -3.0),
          "foot_r": (-45.0, -24.0, GROUND, 80.0, 30.0), "hand_l": A(12.0, -14.0), "hand_r": A(12.0, 22.0)}),
    (18, {"pel": (0.0, -2.0, PELVIS_UP - 17.0), "foot_r": (-42.0, -18.0, 3.0, 72.0, 35.0), "knee_r": (0.15, -1.0, 0.0)}),
    (21, {"pel": (1.0, 0.0, PELVIS_UP - 13.0), "prot": (49.0, 10.0, -1.0), "spine": (25.0, 8.0, -2.0),
          "foot_r": (-26.0, -5.0, 6.0, 48.0, 10.0), "hand_l": A(12.0, 2.0), "hand_r": A(11.0, 4.0)}),
]

BRAKE = dict(STANCE, pel=(3.0, 2.0, PELVIS_UP - 13.0), prot=(15.0, 2.0, -3.0), spine=(12.0, -2.0, -2.0), neck=(15.0, -2.0),
             head=(12.0, -6.0, -2.0), foot_l=_PF, foot_r=(-17.0, -23.0, GROUND, 70.0, 0.0), knee_l=(0.15, -1.0, 0.0),
             knee_r=(0.7, -1.0, 0.1), hand_l=A(16.0, 14.0), hand_r=A(15.0, -6.0))

# Mount: both feet on the ground on the heel side looking at the board, the front foot onto the deck (5), the back foot after it
# (9), the stance at 11. Dismount is the same played backwards.
_GROUND_STAND = {"pel": (-2.0, 23.0, PELVIS_UP + GROUND - 1.5), "prot": (5.0, 4.0, 0.0), "spine": (5.0, 6.0, 0.0), "neck": (10.0, 10.0),
                 "head": (5.0, 10.0, 0.0), "foot_l": (9.0, 30.0, GROUND, 8.0, 0.0), "foot_r": (-13.0, 30.0, GROUND, -4.0, 0.0),
                 "knee_l": (0.15, -1.0, 0.0), "knee_r": (0.1, -1.0, 0.0), "hand_l": A(8.0, 2.0), "hand_r": A(8.0, 1.0)}
MOUNT_KEYS = [
    (0, _GROUND_STAND),
    (2, {"pel": (-1.0, 21.0, PELVIS_UP + GROUND - 5.0), "foot_l": (12.0, 18.0, 6.0, 15.0, 5.0), "prot": (6.0, 8.0, 0.0)}),
    (5, {"pel": (0.0, 16.0, PELVIS_UP + GROUND + 1.0), "foot_l": STANCE["foot_l"], "foot_r": (-13.0, 30.0, GROUND, -4.0, 25.0),
         "prot": (8.0, 12.0, 0.0), "neck": (16.0, 4.0), "head": (12.0, 2.0, -2.0), "hand_l": A(15.0, 14.0),
         "hand_r": A(12.0, 6.0)}),
    (7, {"pel": (-1.0, 9.0, PELVIS_UP - 4.0), "foot_r": (-18.0, 14.0, 7.0, 0.0, 8.0)}),
    (9, {"pel": (-2.0, 5.0, PELVIS_UP - 7.0), "foot_r": STANCE["foot_r"], "neck": (20.0, -2.0), "head": (20.0, -3.0, -3.0)}),
    (11, STANCE),
]

# ------------------------------------------------------------------------------------------------------------- stage 3
# The crouch (charging the pop, speed): the lean's keys lowered by CROUCH_DZ at crouch 1, the pelvis a little back, the trunk
# forward, the head up to keep looking down the line, the arms forward for balance. Feet as in the lean.
CROUCH_DZ = 17.0


def _lerp(a, b, t): return tuple(u + (v - u) * t for u, v in zip(a, b))


def crouched(p, c):
    q = dict(p)
    x, y, z = p["pel"]; q["pel"] = (x, y + 5.0 * c, z - CROUCH_DZ * c)
    yaw, pit, roll = p["prot"]; q["prot"] = (yaw, pit + 16.0 * c, roll)
    sy, sp, sr = p["spine"]; q["spine"] = (sy, sp + 8.0 * c, sr)
    q["neck"] = (p["neck"][0], p["neck"][1] - 10.0 * c); hy, hp, hr = p["head"]; q["head"] = (hy, hp - 8.0 * c, hr)
    q["hand_l"] = _lerp(p["hand_l"], A(17.0, 24.0), c); q["hand_r"] = _lerp(p["hand_r"], A(15.0, 14.0), c)
    for s_, out in (("l", 0.1), ("r", 0.3)):              # the back knee out: crouched it would fall in towards the front leg
        kx, ky, kz = p["knee_" + s_]; q["knee_" + s_] = (kx + out * c, ky, kz)
    return q


# The air: knees tucked (the pelvis 13 cm under the stance over the same feet), arms out to the sides, a little up.
AIR = dict(STANCE, pel=(-2.0, 4.0, 66.0), prot=(10.0, 12.0, 0.0), spine=(17.0, 6.0, -2.0), neck=(22.0, -8.0), head=(23.0, -6.0, -3.0),
           knee_l=(0.45, -1.0, 0.2), knee_r=(0.3, -1.0, 0.2), hand_l=(33.0, -6.0, -29.0), hand_r=(31.0, 4.0, -31.0),
           elb_l=(0.3, 0.6, -0.6), elb_r=(0.3, 0.6, -0.6), foot_l=(17.0, 3.0, DECK, 30.0, 0.0), foot_r=(-20.0, 3.0, DECK, 5.0, 0.0),
           habs_r=(3.0, -14.0, RI.GRAB_LIFT + 3.0, 0.0))     # the grab's target, weight 0: the grab fades its weight only

# Pop: from the full crouch the legs drive up, the arms swing up and out; the back foot stays on the tail (the board pitches about it,
# ride.POP_PIVOT), the front foot drags forward up the nose (DECK: on the pitched deck), then the knees tuck into the air pose.
POP_KEYS = [
    (0, crouched(STANCE, 1.0)),
    (2, {"pel": (-2.0, 4.0, 74.0), "prot": (10.0, 10.0, 0.0), "spine": (17.0, 6.0, -2.0), "neck": (22.0, -8.0), "head": (23.0, -6.0, -3.0),
         "hand_l": (26.0, -12.0, -32.0), "hand_r": (24.0, 4.0, -34.0), "foot_l": (21.0, 3.0, DECK, 38.0, 0.0),
         "foot_r": (-20.0, 3.0, 0.6, 5.0, 12.0)}),
    (4, {"pel": (-2.0, 4.0, 70.0), "prot": (10.0, 12.0, 0.0), "foot_l": (22.0, 3.0, DECK, 38.0, 0.0), "foot_r": (-20.0, 3.0, 0.6, 5.0, 4.0),
         "knee_l": (0.45, -1.0, 0.2), "knee_r": (0.3, -1.0, 0.2), "hand_l": (32.0, -8.0, -30.0), "hand_r": (30.0, 4.0, -31.0)}),
    (6, AIR),
]

# Kickflip: the front foot slides up and flicks off the toe-side corner of the nose (forward and out), both feet tuck high over the
# turning board (it rises ride.FLIP_LIFT towards them), come down and catch it on the bolts at ride.CATCH, the air pose to the end.
# Heelflip: the same with the front heel kicking off the heel-side corner. Shove-it: the back foot scoops the tail round behind her,
# both feet lift over the yawing board. Frames at pose.FPS over ride's trick length: the board has turned at frame CATCH * (n - 1).
def _flip(flick):
    return [
        (0, AIR),
        (2, {"foot_l": flick, "foot_r": (-20.0, 2.0, 13.0, 5.0, 0.0), "pel": (-2.0, 4.0, 67.0), "knee_l": (0.4, -1.0, 0.5),
             "knee_r": (0.3, -1.0, 0.5), "hand_l": (34.0, -4.0, -26.0), "hand_r": (32.0, 6.0, -28.0)}),
        (4, {"foot_l": (18.0, 0.0, 27.0, 32.0, 0.0), "foot_r": (-19.0, 1.0, 27.0, 5.0, 0.0), "pel": (-2.0, 4.0, 69.0)}),
        (6, {"foot_l": (17.0, 2.0, 20.0, 30.0, 0.0), "foot_r": (-20.0, 2.0, 20.0, 5.0, 0.0)}),
        (8, {"foot_l": (17.0, 3.0, 3.0, 30.0, 0.0), "foot_r": (-20.0, 3.0, 3.0, 5.0, 0.0), "pel": (-2.0, 4.0, 67.0)}),
        (9, {"foot_l": AIR["foot_l"], "foot_r": AIR["foot_r"], "pel": (-2.0, 4.0, 65.0)}),
        (11, AIR),
    ]


KICKFLIP_KEYS = _flip((28.0, -9.0, 10.0, 50.0, 25.0))
HEELFLIP_KEYS = _flip((27.0, 11.0, 10.0, 62.0, -15.0))
SHOVE_KEYS = [
    (0, AIR),
    (2, {"foot_r": (-25.0, 11.0, 11.0, 15.0, 15.0), "foot_l": (17.0, 2.0, 14.0, 30.0, 0.0), "pel": (-2.0, 5.0, 67.0),
         "knee_l": (0.4, -1.0, 0.4), "knee_r": (0.3, -1.0, 0.4)}),
    (4, {"foot_l": (17.0, 2.0, 21.0, 30.0, 0.0), "foot_r": (-21.0, 3.0, 21.0, 5.0, 0.0), "pel": (-2.0, 4.0, 68.0)}),
    (7, {"foot_l": (17.0, 3.0, 9.0, 30.0, 0.0), "foot_r": (-20.0, 3.0, 9.0, 5.0, 0.0)}),
    (9, {"foot_l": AIR["foot_l"], "foot_r": AIR["foot_r"], "pel": (-2.0, 4.0, 65.0)}),
    (11, AIR),
]

# Grab (indy): the knees pull up to the chest and bring the board up with the feet on it (ride.GRAB_LIFT), the trunk folds forward
# over them and the back hand reaches down between the feet to the toe-side edge; held at the middle frame while the key is held.
_G = RI.GRAB_LIFT
GRAB_HOLD = {"pel": (-2.0, 11.0, 63.0), "prot": (14.0, 60.0, 0.0), "spine": (6.0, 30.0, -6.0), "neck": (16.0, -44.0), "head": (14.0, -20.0, -3.0),
             "knee_l": (0.35, -1.0, 0.7), "knee_r": (0.25, -1.0, 0.7), "habs_r": (3.0, -14.0, _G + 3.0, 1.0), "elb_r": (0.6, 0.2, -0.4),
             "hand_l": (36.0, -6.0, -22.0), "curl_r": 55.0, "flex_r": 25.0, "roll_r": 30.0}
GRAB_KEYS = [
    (0, AIR),
    (3, {"pel": (-2.0, 8.0, 65.0), "prot": (12.0, 38.0, 0.0), "spine": (10.0, 18.0, -4.0), "neck": (18.0, -26.0), "head": (18.0, -12.0, -3.0),
         "knee_l": (0.4, -1.0, 0.5), "knee_r": (0.3, -1.0, 0.5), "habs_r": (3.0, -14.0, _G + 3.0, 0.5), "hand_l": (35.0, -6.0, -25.0)}),
    (6, GRAB_HOLD),
    (9, {"pel": (-2.0, 8.0, 65.0), "prot": (12.0, 38.0, 0.0), "spine": (10.0, 18.0, -4.0), "neck": (18.0, -26.0), "head": (18.0, -12.0, -3.0),
         "knee_l": (0.4, -1.0, 0.5), "knee_r": (0.3, -1.0, 0.5), "habs_r": (3.0, -14.0, _G + 3.0, 0.4), "curl_r": 20.0, "flex_r": 8.0,
         "roll_r": 0.0}),
    (12, AIR),
]

# Christ Air (0.2.0): the knees pull up, the trunk folds and the front (left) hand takes the board at the toe-side edge between her
# feet (frame 3, ride.CHRIST_GRAB; the board has risen ride.CHRIST_LIFT); the board goes out ahead of her knees to her left, the
# arm stretched out level, the right arm out to the other side, the trunk upright, the legs hanging down together, toes pointed: the
# cross (frame 6, held while the key is held); back the same way, the feet catch the board at frame 9, the air pose at 12. Her left
# wrist follows the board through ride.christ_wrist (christ_clip); the keys give the weight and the rest of her.
# her left hand on the board held out (from the swing on): the toe edge in the web of the hand, the fingers on the grip, the thumb
# round the edge onto the bottom (ds_rider checks it at the held frame: christ_grip); the grab and the swing hold it the same way
# (their hand keys found by search against the same measure: the forearm meets the board at other angles there)
_CHRIST_GRIP = {"curl_l": 20.0, "flex_l": -40.0, "roll_l": -40.0, "thumb_l": (32.0, 56.0, -6.0)}
CHRIST_REACH = {"pel": (-2.0, 12.0, 62.0), "prot": (18.0, 62.0, -10.0), "spine": (20.0, 34.0, -12.0), "neck": (16.0, -44.0),
                "head": (14.0, -20.0, -3.0), "knee_l": (0.4, -1.0, 0.7), "knee_r": (0.25, -1.0, 0.7), "hand_r": (36.0, 4.0, -20.0),
                "elb_l": (0.6, 0.4, -0.4), "clav_l": (2.0, 10.0), "habs_l": (0.0, 0.0, 0.0, 1.0),
                "curl_l": 15.0, "flex_l": 57.0, "roll_l": 21.0, "thumb_l": (-3.0, -67.0, 2.0),      # the same grip on the flat board
                "free": 1.0}
CHRIST_HOLD = {"pel": (-1.0, 2.0, 82.0), "prot": (6.0, 2.0, 0.0), "spine": (4.0, 4.0, 0.0), "neck": (14.0, -6.0), "head": (14.0, -8.0, 0.0),
               "foot_l": (7.0, 4.0, -6.0, 10.0, 35.0), "foot_r": (-7.0, 5.0, -6.0, -6.0, 35.0), "knee_l": (0.1, -1.0, 0.0),
               "knee_r": (0.1, -1.0, 0.0), "hand_r": (44.0, 1.0, 4.0), "elb_l": (0.0, 0.4, -1.0), "elb_r": (0.0, 0.4, -1.0),
               "clav_l": (6.0, 0.0), "clav_r": (6.0, 0.0), "habs_l": (0.0, 0.0, 0.0, 1.0), **_CHRIST_GRIP,
               "curl_r": 10.0, "flex_r": 0.0, "free": 1.0}
_CHRIST_UP = dict(CHRIST_REACH, pel=(-2.0, 10.0, 70.0), foot_l=(15.0, 2.0, RI.CHRIST_LIFT + 6.0, 26.0, 15.0),
                  foot_r=(-15.0, 3.0, RI.CHRIST_LIFT + 6.0, 4.0, 15.0))
# half way out: the legs swing down and back under her (the board passes ahead of her knees), the trunk comes up
_CHRIST_SWING = {"pel": (-1.5, 5.0, 76.0), "prot": (8.0, 26.0, -3.0), "spine": (12.0, 16.0, -6.0), "neck": (15.0, -22.0), "head": (14.0, -12.0, -2.0),
                 "foot_l": (8.0, 14.0, 16.0, 12.0, 30.0), "foot_r": (-10.0, 14.0, 16.0, -4.0, 30.0), "knee_l": (0.15, -1.0, 0.0),
                 "knee_r": (0.15, -1.0, 0.0), "curl_l": 40.0, "flex_l": 70.0, "roll_l": 24.0, "thumb_l": (8.0, -37.0, 42.0)}
CHRIST_KEYS = [
    (0, AIR),
    (3, CHRIST_REACH),
    (4, _CHRIST_UP),                         # the feet come up off the board first ...
    (5, _CHRIST_SWING),
    (6, CHRIST_HOLD),
    (7, dict(_CHRIST_UP, **_CHRIST_SWING)),
    (8, _CHRIST_UP),                         # ... and are up before it comes back
    (9, dict(CHRIST_REACH, foot_l=AIR["foot_l"], foot_r=AIR["foot_r"])),
    (12, AIR),
]

# Landing: the knees take it (pelvis down), arms out, up to the stance. Hard landing: deeper, the trunk folds, the arms swing
# forward to catch the balance, then slowly up.
LAND_KEYS = [
    (0, AIR),
    (3, {"pel": (-2.0, 5.0, 61.0), "prot": (10.0, 18.0, 0.0), "spine": (17.0, 10.0, -2.0), "hand_l": (30.0, -10.0, -33.0),
         "hand_r": (28.0, 2.0, -35.0)}),
    (9, STANCE),
]
HARD_KEYS = [
    (0, AIR),
    (3, {"pel": (-2.0, 8.0, 53.0), "prot": (8.0, 30.0, 0.0), "spine": (12.0, 16.0, -2.0), "neck": (20.0, -16.0), "head": (20.0, -8.0, -3.0),
         "hand_l": (30.0, -24.0, -20.0), "hand_r": (27.0, -18.0, -26.0), "knee_l": (0.5, -1.0, 0.1), "knee_r": (0.35, -1.0, 0.1)}),
    (7, {"pel": (-2.0, 7.0, 56.0), "prot": (8.0, 26.0, 0.0), "hand_l": (26.0, -18.0, -30.0), "hand_r": (24.0, -12.0, -33.0)}),
    (15, STANCE),
]
# ------------------------------------------------------------------------------------------------------------- stage 4
# The balance poses (sweeps over pose.BAL_FRAMES: frame 0 = balance -1, tipping to her heel side; the middle frame = balanced; the last
# = +1, tipping to her toe side). She leans into the side she tips to, the arms swing out against it. Feet as in the stance (on the
# deck where the model lies: tipped in SlideNose / SlideTail and the manuals, rider.Deck).
_BAL_ARMS = {"hand_l": (40.0, -6.0, -12.0), "hand_r": (38.0, -2.0, -14.0), "elb_l": (0.2, 0.6, -0.7), "elb_r": (0.2, 0.6, -0.7),
             "clav_l": (4.0, 2.0), "clav_r": (4.0, 2.0), "flex_l": 0.0, "flex_r": 0.0, "curl_l": 18.0, "curl_r": 18.0}


def _bal_keys(mid, side=10.0, arm=14.0):
    """Three keys of a balance sweep round `mid`: the pelvis `side` cm to the tipping side, the trunk leaning with it, the arms
    `arm` cm the other way (the one ahead up, the other down)."""
    n = P.BAL_FRAMES - 1
    out = []
    for f, s_ in ((0, -1.0), (n // 2, 0.0), (n, 1.0)):
        k = dict(mid)
        x, y, z = mid["pel"]; k["pel"] = (x, y - s_ * side, z - abs(s_) * 2.0)            # toe side is -Y
        yaw, pit, roll = mid["spine"]; k["spine"] = (yaw, pit + s_ * 12.0, roll)
        ny, np_ = mid["neck"]; k["neck"] = (ny, np_ - s_ * 10.0)                             # the eyes stay on the edge (pitch + = down)
        hx, hy, hz = mid["hand_l"]; k["hand_l"] = (hx, hy - s_ * arm, hz + s_ * 10.0)
        hx, hy, hz = mid["hand_r"]; k["hand_r"] = (hx, hy - s_ * arm, hz - s_ * 6.0)
        out.append((f, k))
    return out


FIFTY = dict(crouched(STANCE, 0.4), **_BAL_ARMS)
FIFTY.update(neck=(22.0, 4.0), head=(24.0, 8.0, -3.0))                                  # looking down the edge past the nose
SLIDE = dict(crouched(STANCE, 0.5), **_BAL_ARMS)
SLIDE.update(prot=(4.0, 14.0, 0.0), spine=(6.0, 10.0, -2.0), neck=(6.0, 16.0), head=(4.0, 18.0, 0.0))     # square over the rail, eyes on it
# tipped on an edge with a top: the deck under the nose (SlideNose) or the tail rises 26 deg; the pelvis moves a little to the low side
SLIDE_NOSE = dict(SLIDE, pel=(SLIDE["pel"][0] - 3.0, SLIDE["pel"][1], SLIDE["pel"][2] - 2.0), slope_l=RI.SLIDE_PITCH, slope_r=RI.SLIDE_PITCH)
SLIDE_TAIL = dict(SLIDE, pel=(SLIDE["pel"][0] + 3.0, SLIDE["pel"][1], SLIDE["pel"][2] - 2.0), slope_l=-RI.SLIDE_PITCH, slope_r=-RI.SLIDE_PITCH)
# manual: weight over the back foot on the tail's kick behind the back wheels (the tipped board's kick lies about level there: the
# kick's 14 deg against the manual's 11), the front foot on the raised front over the front bolts (the full tip), hips back and down,
# trunk forward, arms out ahead. The nose manual mirrors it: the front foot on the nose's kick, the back foot on the raised rear.
_KICK_TIPPED = 3.0     # deg: the kick against the ground in a manual (its slope beside the foot, rider.Deck; stage 5 measured)
_DECK_TIPPED = 12.5    # deg: the deck between the trucks against the ground (MANUAL_PITCH plus the concave's rise there)
MANUAL = dict(STANCE, **_BAL_ARMS)
MANUAL.update(pel=(-11.0, 5.0, PELVIS_UP - 16.0), prot=(10.0, 16.0, 0.0), spine=(18.0, 12.0, -2.0), neck=(22.0, -8.0), head=(23.0, -6.0, -3.0),
              foot_l=(12.0, 3.0, DECK, 28.0, 0.0), foot_r=(-31.0, 3.0, DECK, 5.0, 0.0), knee_l=(0.35, -1.0, 0.1), knee_r=(0.3, -1.0, 0.1),
              hand_l=(36.0, -16.0, -16.0), hand_r=(32.0, -6.0, -20.0), slope_l=_DECK_TIPPED, slope_r=-_KICK_TIPPED)
NOSE_MANUAL = dict(MANUAL)
NOSE_MANUAL.update(pel=(10.0, 5.0, PELVIS_UP - 15.0), prot=(14.0, 18.0, 0.0), foot_l=(31.0, 3.0, DECK, 30.0, 0.0), foot_r=(-12.0, 3.0, DECK, 8.0, 0.0),
                   hand_l=(34.0, 8.0, -18.0), hand_r=(36.0, 10.0, -14.0), neck=(24.0, -14.0), head=(24.0, -12.0, -3.0),
                   slope_l=_KICK_TIPPED, slope_r=-_DECK_TIPPED)
BAL_POSES = {"Fifty": FIFTY, "Slide": SLIDE, "SlideNose": SLIDE_NOSE, "SlideTail": SLIDE_TAIL, "Manual": MANUAL, "NoseManual": NOSE_MANUAL}
HOLD_OF = {v: k for k, v in P.HOLD_CLIPS.items()}

AIR_CLIPS = ("Pop", "Air", "Kickflip", "Heelflip", "Shove", "Grab", "Christ")     # the board moves under her (ride.deck_rot / deck_loc)


def deck_of(name, frame):
    """(kind, phase, pop time, held pose) of the board's model at a frame of an air clip or a clip with a held (tipped) model (what
    Ride Tick and Deck Pose show then), None where the model lies at rest."""
    if name in HOLD_OF: return (RI.NO_TRICK, 0.0, RI.POP_T, HOLD_OF[name])
    if name == "Pop": return (RI.NO_TRICK, 0.0, frame / float(P.FPS), 0)
    if name == "Air": return (RI.NO_TRICK, 0.0, RI.POP_T, 0)
    kind = {v: k for k, v in P.TRICK_CLIPS.items()}.get(name)
    if kind is None: return None
    return (kind, frame / float(P.clip_frames(name) - 1), RI.POP_T, 0)


def deck_tf(d):
    """(rotator, location) of the model for deck_of's tuple: the held pose's (ride.hold_rot / hold_loc) or the trick's."""
    kind, phase, pop_t, hold = d
    if hold: return RI.hold_rot(hold, False), RI.hold_loc(hold)
    return RI.deck_rot(kind, phase, pop_t, False), RI.deck_loc(kind, phase, pop_t)


# ------------------------------------------------------------------------------------------------------------- the falls
# Stumble: thrown off forward, trunk pitched, arms out, two quick steps that catch her (right, then left), upright at her origin.
_THROWN = {"pel": (0.0, 12.0, 72.0), "prot": (10.0, 32.0, 0.0), "spine": (6.0, 12.0, 0.0), "neck": (0.0, -12.0), "head": (0.0, -12.0, 0.0),
           "foot_l": (14.0, 28.0, FLOOR, 25.0, 35.0), "foot_r": (-14.0, 34.0, 8.0, 5.0, 30.0),
           "hand_l": (34.0, -14.0, -2.0), "hand_r": (34.0, -14.0, -4.0), "elb_l": (0.2, 0.6, -0.8), "elb_r": (0.2, 0.6, -0.8),
           "clav_l": (8.0, 6.0), "clav_r": (8.0, 6.0), "curl_l": 12.0, "curl_r": 12.0, "flex_l": -10.0, "flex_r": -10.0}
STUMBLE_KEYS = [
    (0, _THROWN),
    (3, {"pel": (0.0, 6.0, 70.0), "foot_r": (-11.0, 12.0, 12.0, 0.0, 10.0)}),
    (5, {"pel": (0.0, 0.0, 70.0), "prot": (5.0, 28.0, 0.0), "foot_r": (-11.0, -6.0, FLOOR, -3.0, 0.0), "foot_l": (14.0, 26.0, FLOOR, 20.0, 45.0),
         "hand_l": (30.0, -18.0, -12.0), "hand_r": (30.0, -18.0, -14.0)}),
    (7, {"pel": (1.0, -3.0, 73.0), "foot_l": (12.0, 8.0, 14.0, 10.0, 15.0), "prot": (0.0, 22.0, 0.0)}),
    (9, {"pel": (1.0, -6.0, 76.0), "prot": (0.0, 16.0, 0.0), "spine": (0.0, 8.0, 0.0), "foot_l": (12.0, -10.0, FLOOR, 6.0, 0.0),
         "foot_r": (-11.0, -6.0, FLOOR, -3.0, 20.0), "hand_l": (24.0, -16.0, -26.0), "hand_r": (24.0, -16.0, -26.0),
         "clav_l": (2.0, 3.0), "clav_r": (2.0, 3.0), "neck": (0.0, -6.0), "head": (0.0, -4.0, 0.0)}),
    (12, {"pel": (0.5, -3.0, 82.0), "prot": (0.0, 8.0, 0.0), "foot_r": (-11.0, 2.0, FLOOR, -6.0, 0.0), "hand_l": A(12.0, 8.0),
          "hand_r": A(12.0, 8.0), "elb_l": (0.4, 1.0, 0.0), "elb_r": (0.4, 1.0, 0.0)}),
    (14, {"foot_l": (11.5, -2.0, 4.0, 6.0, 5.0)}),
    (17, STAND),
]

# Fall: thrown to her left (the board's travel), onto her left hip and arm (0-12), lies half on her back (13-32), props herself up,
# sits on her hip, gets her feet under her and stands up (33-59).
_LIE = {"pel": (34.0, 8.0, 17.0), "prot": (0.0, -75.0, 88.0), "spine": (0.0, -4.0, 4.0), "neck": (0.0, 6.0), "head": (-10.0, 4.0, -6.0),
        "foot_l": (-36.0, -6.0, 6.0, 0.0, 0.0), "foot_r": (-34.0, 10.0, 9.0, 0.0, 0.0), "frel_l": 1.0, "frel_r": 1.0,
        "knee_l": (0.3, -1.0, 0.2), "knee_r": (0.1, -1.0, 0.4),
        "habs_l": (58.0, -44.0, 8.0, 1.0), "habs_r": (36.0, -20.0, 24.0, 1.0), "elb_l": (0.3, -1.0, 0.2), "elb_r": (0.6, 0.4, 0.4),
        "curl_l": 25.0, "curl_r": 30.0, "flex_l": 0.0, "flex_r": 10.0}
FALL_KEYS = [
    (0, dict(_THROWN, pel=(2.0, 6.0, 74.0), prot=(10.0, 20.0, 12.0), foot_l=(14.0, 10.0, FLOOR, 25.0, 20.0),
             foot_r=(-16.0, 14.0, 6.0, 5.0, 20.0))),
    (4, {"pel": (14.0, 4.0, 62.0), "prot": (5.0, 12.0, 32.0), "foot_l": (30.0, 6.0, FLOOR, 20.0, 10.0), "foot_r": (-6.0, 8.0, 16.0, 0.0, 10.0),
         "habs_l": (60.0, -10.0, 20.0, 0.6), "hand_r": (30.0, -10.0, 0.0)}),
    (8, {"pel": (28.0, 6.0, 34.0), "prot": (0.0, -10.0, 62.0), "spine": (0.0, 4.0, 4.0), "foot_l": (16.0, 8.0, 8.0, 10.0, 0.0),
         "foot_r": (-14.0, 4.0, 24.0, 0.0, 0.0), "frel_l": 0.5, "frel_r": 0.5, "habs_l": (62.0, -26.0, 11.0, 1.0), "elb_l": (0.3, -1.0, 0.2), "flex_l": -25.0,
         "habs_r": (44.0, -16.0, 36.0, 0.7), "head": (0.0, 4.0, -10.0)}),
    (12, _LIE),
    (22, {"spine": (0.0, -2.0, 4.0), "head": (-6.0, 6.0, -6.0)}),
    (32, {"spine": (0.0, 0.0, 2.0), "head": (0.0, 12.0, -4.0)}),
    (38, {"pel": (30.0, 6.0, 24.0), "prot": (0.0, -20.0, 60.0), "spine": (0.0, 10.0, 0.0), "neck": (0.0, 6.0), "head": (0.0, 4.0, -6.0),
          "habs_l": (66.0, -14.0, 11.0, 1.0), "habs_r": (46.0, -30.0, 11.0, 1.0), "elb_l": (0.6, 0.8, 0.0), "elb_r": (0.6, 0.6, 0.0), "flex_l": -35.0, "flex_r": -35.0,
          "foot_l": (-28.0, -8.0, 5.0, 0.0, 0.0), "foot_r": (-24.0, 8.0, 9.0, 0.0, 0.0), "knee_l": (0.3, -1.0, 0.3), "knee_r": (0.2, -1.0, 0.5)}),
    (44, {"pel": (8.0, 12.0, 17.0), "prot": (0.0, -12.0, 4.0), "spine": (0.0, 16.0, 0.0), "neck": (0.0, 2.0), "head": (0.0, -4.0, 0.0),
          "habs_l": (30.0, 24.0, 14.0, 1.0), "habs_r": (-14.0, 24.0, 14.0, 1.0), "flex_l": 25.0, "flex_r": 25.0, "elb_l": (0.3, 1.0, 0.0), "elb_r": (0.3, 1.0, 0.0),
          "foot_l": (14.0, -24.0, FLOOR, 8.0, 0.0), "foot_r": (-12.0, -22.0, FLOOR, -6.0, 0.0), "frel_l": 0.0, "frel_r": 0.0,
          "knee_l": (0.08, -0.6, 1.0), "knee_r": (0.08, -0.6, 1.0)}),
    (50, {"pel": (2.0, -6.0, 50.0), "prot": (0.0, 38.0, 0.0), "spine": (0.0, 12.0, 0.0), "neck": (0.0, -14.0), "head": (0.0, -8.0, 0.0),
          "habs_l": (14.0, -30.0, 44.0, 1.0), "habs_r": (-10.0, -30.0, 44.0, 1.0), "elb_l": (0.6, 0.8, 0.0), "elb_r": (0.6, 0.8, 0.0),
          "foot_l": (13.0, -16.0, FLOOR, 8.0, 0.0), "foot_r": (-12.0, -14.0, FLOOR, -6.0, 0.0), "knee_l": (0.25, -1.0, 0.0),
          "knee_r": (0.25, -1.0, 0.0)}),
    (55, {"pel": (1.0, -6.0, 79.0), "prot": (0.0, 12.0, 1.0), "spine": (0.0, 4.0, 0.0), "neck": (0.0, -2.0), "head": (0.0, 0.0, 0.0),
          "habs_l": (14.0, -30.0, 44.0, 0.0), "habs_r": (-10.0, -30.0, 44.0, 0.0), "foot_l": (11.0, -6.0, 3.0, 6.0, 10.0),
          "foot_r": (-11.0, -12.0, FLOOR, -6.0, 0.0), "hand_l": A(8.0, 2.0), "hand_r": A(8.0, 2.0), "elb_l": (0.4, 1.0, 0.0),
          "elb_r": (0.4, 1.0, 0.0)}),
    (57, {"foot_l": (11.0, 4.0, FLOOR, 6.0, 0.0), "foot_r": (-11.0, -2.0, 3.0, -6.0, 10.0), "pel": (0.5, -3.0, 85.0)}),
    (59, STAND),
]


# ------------------------------------------------------------------------------------------------------------- interpolation
def _slopes(ts, vs):
    """Monotone cubic (Fritsch-Butland, as KillingEdge's viper_rig): no overshoot between keys, flat at the ends and at every turning
    point, so a planted foot holds still and a held pose holds."""
    n = len(ts); m = [0.0] * n
    if n < 2: return m
    d = [(vs[i + 1] - vs[i]) / (ts[i + 1] - ts[i]) for i in range(n - 1)]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0: m[i] = 0.0
        else:
            h0, h1 = ts[i] - ts[i - 1], ts[i + 1] - ts[i]
            m[i] = 3 * (h0 + h1) / ((2 * h1 + h0) / d[i - 1] + (h1 + 2 * h0) / d[i])
    return m


def _value(ts, vs, t, cubic):
    if t <= ts[0]: return vs[0]
    if t >= ts[-1]: return vs[-1]
    m = _slopes(ts, vs) if cubic else None
    for i in range(len(ts) - 1):
        if t <= ts[i + 1]:
            h = ts[i + 1] - ts[i]; u = (t - ts[i]) / h
            if not cubic: return vs[i] + (vs[i + 1] - vs[i]) * u
            return ((2 * u ** 3 - 3 * u ** 2 + 1) * vs[i] + (u ** 3 - 2 * u ** 2 + u) * h * m[i] + (-2 * u ** 3 + 3 * u ** 2) * vs[i + 1]
                    + (u ** 3 - u ** 2) * h * m[i + 1])
    return vs[-1]


def _frames(keys, n, cubic):
    ts = [float(f) for f, _ in keys]
    out = [dict() for _ in range(n)]
    for name, v0 in keys[0][1].items():
        if isinstance(v0, tuple):
            for j in range(len(v0)):
                vs = [k[name][j] for _, k in keys]
                for f in range(n): out[f].setdefault(name, []).append(_value(ts, vs, f, cubic))
            for f in range(n): out[f][name] = tuple(out[f][name])
        else:
            vs = [float(k[name]) for _, k in keys]
            for f in range(n): out[f][name] = _value(ts, vs, f, cubic)
    return out


def ride_clip(name):
    """The poses of one clip of A_DS_Ride, one per frame (pose.CLIPS' frame count)."""
    n = P.clip_frames(name)
    if name in P.LEAN_CLIPS:
        c = RI.CROUCH_STEP * P.LEAN_CLIPS.index(name)
        return [crouched(p, c) for p in _frames(_keys(STANCE, LEAN_KEYS), n, False)]
    once = {"Pop": POP_KEYS, "Kickflip": KICKFLIP_KEYS, "Heelflip": HEELFLIP_KEYS, "Shove": SHOVE_KEYS, "Grab": GRAB_KEYS, "Land": LAND_KEYS,
            "HardLand": HARD_KEYS}
    if name in once: return _frames(_keys(STANCE, once[name]), n, True)
    if name == "Air": return [dict(AIR) for _ in range(n)]
    if name == "Christ": return christ_clip()
    if name in BAL_POSES: return _frames(_keys(STANCE, _bal_keys(BAL_POSES[name])), n, False)
    if name == "Push":
        keys = _keys(STANCE, PUSH_KEYS)
        return _frames(keys + [(n - 1, keys[0][1])], n, True)          # the last frame is the first: a loop
    if name == "Brake": return [dict(BRAKE) for _ in range(n)]
    mount = _frames(_keys(STANCE, MOUNT_KEYS), n, True)
    if name == "Mount": return mount
    if name == "Dismount": return mount[::-1]
    raise KeyError(name)


def rig_of(b):
    """A point of the board's frame (ride: cm, y right, z over the ground) in A_DS_Ride's rig space (-y, z over the deck top)."""
    return (b[0], -b[1], b[2] - B.SEAT[2] * 100.0)


def christ_wrist(frame):
    """Her left wrist on the Christ Air's board at a frame of the Christ clip (rig space): ride.christ_wrist at its phase."""
    return rig_of(RI.christ_wrist(frame / float(P.clip_frames("Christ") - 1)))


def christ_clip():
    """The Christ clip: the body from CHRIST_KEYS, the left wrist's target on the board (christ_wrist) with the keys' weight."""
    out = _frames(_keys(STANCE, CHRIST_KEYS), P.clip_frames("Christ"), True)
    for f, p in enumerate(out): p["habs_l"] = christ_wrist(f) + (p["habs_l"][3],)
    return out


def fall_clip(name):
    """The poses of A_DS_Stumble or A_DS_Fall, one per frame (pose.FALLS)."""
    n = dict(P.FALLS)[name]
    keys = {"Stumble": STUMBLE_KEYS, "Fall": FALL_KEYS}[name]
    return _frames(_keys(STAND, keys), n, True)


def block():
    """One shoe's block of A_DS_Ride: the clips of pose.CLIPS one after the other (pose.BLOCK poses)."""
    out = []
    for name, _, _ in P.CLIPS: out += ride_clip(name)
    return out


def block_decks():
    """Per frame of block(): deck_of(clip, frame) (None on the ground)."""
    out = []
    for name, n, _ in P.CLIPS: out += [deck_of(name, f) for f in range(n)]
    return out


def on_deck(x, y):
    """(x, y) in rig cm inside the deck's outline in plan."""
    from . import model as M
    hl, hw, ax = M.HALF_L * 100.0, M.HALF_W * 100.0, M.ARC_X * 100.0
    if abs(y) > hw: return False
    return abs(x) <= ax or (abs(x) - ax) ** 2 + y * y <= hw * hw


def standing(pose, side, ground=GROUND):
    """Where a foot of a pose stands: "deck", "ground" or None (in the air)."""
    x, y, z = pose["foot_" + side][:3]
    if abs(z - DECK) < 1e-6 and on_deck(x, y) and ground != DECK: return "deck"
    if abs(z - ground) < 1e-6: return "ground"
    return None


# ------------------------------------------------------------------------------------------------------------- the moving board
_POINTS = []


def board_points():
    """The board as points in its own frame (cm, x nose, y right, z up): deck top and bottom on a 1 cm grid inside the outline, the
    trucks as boxes from the axle to the deck, the wheels as cylinders. Enough to see where her feet would meet it."""
    if _POINTS: return _POINTS
    from . import model as M
    hl, hw = int(M.HALF_L * 100.0), int(M.HALF_W * 100.0)
    for xi in range(-hl, hl + 1):
        for yi in range(-hw, hw + 1):
            if not on_deck(xi, yi): continue
            x, y = xi / 100.0, yi / 100.0
            _POINTS.append((float(xi), float(yi), M.deck_z(x, y) * 100.0)); _POINTS.append((float(xi), float(yi), M.deck_bottom(x, y) * 100.0))
    tx, wy, az, wr, ww = M.TRUCK_X * 100.0, M.WHEEL_Y * 100.0, M.AXLE_Z * 100.0, M.WHEEL_D * 50.0, M.WHEEL_W * 100.0
    bot = M.BASE_BOT * 100.0
    for sx in (-1.0, 1.0):
        for dx in range(-3, 4):
            for yi in range(-8, 9):
                for zi in range(int(az), int(bot) + 1): _POINTS.append((sx * tx + dx, float(yi), float(zi)))
        for sy in (-1.0, 1.0):
            for k in range(16):
                a = 2.0 * 3.141592653589793 * k / 16
                for dy in (-ww / 2.0, 0.0, ww / 2.0):
                    import math as _m
                    _POINTS.append((sx * tx + wr * _m.cos(a), sy * wy + dy, az + wr * _m.sin(a)))
    return _POINTS


class Deck:
    """The board's model moved as Ride Tick moves it (ride.deck_rot / deck_loc or a held pose's hold_rot / hold_loc, not flipped) in rig space (cm: x nose, -y the
    board's right, z over the deck top at rest) as a height field on CELL cm cells: top(x, y) and bottom(x, y) over the 3 x 3 cells
    round (x, y), None where the board is not."""
    CELL = 1.0

    def __init__(self, kind, phase, pop_t, hold=0):
        r, loc = deck_tf((kind, phase, pop_t, hold)); ax = RI.rot_axes(r); self.hold = hold
        self.rot, self.loc, self.axes = r, loc, ax
        self.hi, self.lo = {}, {}
        seat = B.SEAT[2] * 100.0
        for p in board_points():
            q = [ax[0][i] * p[0] + ax[1][i] * p[1] + ax[2][i] * p[2] + loc[i] for i in range(3)]
            x, y, z = q[0], -q[1], q[2] - seat
            k = (int(round(x / self.CELL)), int(round(y / self.CELL)))
            if z > self.hi.get(k, -1e9): self.hi[k] = z
            if z < self.lo.get(k, 1e9): self.lo[k] = z

    def _near(self, table, x, y, pick):
        cx, cy = int(round(x / self.CELL)), int(round(y / self.CELL))
        vals = [table[(cx + i, cy + j)] for i in (-1, 0, 1) for j in (-1, 0, 1) if (cx + i, cy + j) in table]
        return pick(vals) if vals else None

    def top(self, x, y): return self._near(self.hi, x, y, max)
    def bottom(self, x, y): return self._near(self.lo, x, y, min)


# ------------------------------------------------------------------------------------------------------------- stage 5
# Picking the board up, carrying it, dropping it (scripts/deadsk8/carry.py): separate animations A_DS_Pick, A_DS_Carry, A_DS_Drop,
# her origin on the ground like the falls (rig space as above: she faces -Y, +X her left; carry.py's keys are in her UE mesh space,
# (x, -y, z) of it). Her right wrist follows the board's grip point (carry.key_value(keys, 1, t)) with habs_r weight 1 from the grab
# (Pick) and until the release (Drop); the poses below give the weight, the rest of her body, and placeholders for the target.
from . import carry as CA

CARRY_CLIPS = (("Pick", CA.PICK_FRAMES), ("Carry", 2), ("Drop", CA.DROP_FRAMES))


def ue_habs(p, w):
    """A point of her UE mesh space (carry.py) as a habs target: rig (x, -y, z) (habs x is absolute: ds_rider mirrors it twice)."""
    return (p[0], -p[1], p[2], w)


_GRIP_HAND = {"curl_r": 62.0, "flex_r": 10.0, "roll_r": 0.0}
# Carried: the board hangs down her back, the tail over her right shoulder in her right hand (elbow forward and up), the trunk upright
# (A_DS_Carry is laid over her walking and running from spine_02 up), the left arm loose.
CARRY = dict(STAND, spine=(0.0, 3.0, 0.0), neck=(0.0, 2.0), head=(0.0, 0.0, 0.0), habs_r=ue_habs(CA.PICK_KEYS[-1][1], 1.0),
             elb_r=(1.0, -0.4, 0.5), clav_r=(8.0, 2.0), hand_l=A(8.0, 2.0), **_GRIP_HAND)
# Pick: she squats deep and leans forward from the hips (the back stays long), turned to her right, and reaches the tail
# lying 30 cm ahead and 38 cm to her right (PICK_GRAB); stands up lifting it by the tail (the nose swings down), brings it up her
# right side and over her right shoulder onto her back (CARRY). The left arm hangs towards her left knee while she is down.
_BENT = {"pel": (-8.0, 6.0, 40.0), "prot": (-28.0, 56.0, -10.0), "spine": (-10.0, 18.0, -8.0), "neck": (-6.0, -12.0), "head": (-6.0, -6.0, 0.0),
         "knee_l": (0.45, -1.0, 0.0), "knee_r": (0.25, -1.0, 0.0), "hand_l": (14.0, -30.0, -20.0), "elb_l": (0.5, 0.4, -0.4),
         "elb_r": (0.6, 0.3, -0.4), "clav_r": (2.0, 8.0), "habs_r": (0.0, 0.0, 0.0, 1.0), "curl_r": 55.0, "flex_r": -10.0}
_RISEN = {"pel": (-3.0, 2.0, 80.0), "prot": (-12.0, 18.0, -4.0), "spine": (-10.0, 6.0, 0.0), "neck": (-4.0, 6.0), "head": (-6.0, 4.0, 0.0),
          "knee_l": (0.15, -1.0, 0.0), "knee_r": (0.05, -1.0, 0.0), "hand_l": A(10.0, 6.0), "elb_l": STAND["elb_l"],
          "elb_r": (0.9, 0.3, 0.0), "clav_r": (2.0, 2.0), "curl_r": 62.0, "flex_r": 0.0}
# lifting the tail: the hips go up and back first, the right knee in, so the swinging board passes in front of her right shin
_LIFT = {"pel": (-6.0, 12.0, 58.0), "prot": (-24.0, 50.0, -8.0), "spine": (-10.0, 14.0, -6.0), "knee_l": (0.3, -1.0, 0.0), "knee_r": (-0.05, -1.0, 0.0)}
_SWING = {"pel": STAND["pel"], "prot": (-4.0, 2.0, 0.0), "spine": (-6.0, 2.0, 2.0), "neck": (-2.0, 2.0), "head": (-2.0, 0.0, 0.0),
          "knee_l": STAND["knee_l"], "knee_r": STAND["knee_r"], "elb_r": (1.0, -0.4, 0.3), "clav_r": (8.0, 4.0), "flex_r": 10.0}
PICK_BODY = [
    (0, {}),
    (3, {"pel": (-2.0, 5.0, 78.0), "prot": (-10.0, 25.0, -3.0), "spine": (-5.0, 8.0, -3.0), "neck": (-2.0, 5.0), "head": (-3.0, 5.0, 0.0),
         "habs_r": (0.0, 0.0, 0.0, 0.25), "curl_r": 20.0}),
    (CA.PICK_GRAB, _BENT),
    (12, _LIFT),
    (16, _RISEN),
    (22, _SWING),
    (CA.PICK_FRAMES - 1, CARRY),
]
# Drop: the board comes off her back round her right side to the front, down across in front of her (the nose first), lies at
# DROP_REL; she lets go and stands up where the mount begins (MOUNT_KEYS' first pose, her origin under her: Mount's rig has its
# origin on the board 30 cm ahead).
_MOUNT_START = dict(STAND, pel=(_GROUND_STAND["pel"][0], _GROUND_STAND["pel"][1] - CA.LYING[0][1], _GROUND_STAND["pel"][2] - GROUND + 0.5),
                    prot=_GROUND_STAND["prot"], spine=_GROUND_STAND["spine"], neck=_GROUND_STAND["neck"], head=_GROUND_STAND["head"],
                    foot_l=(9.0, 0.0, FLOOR, 8.0, 0.0), foot_r=(-13.0, 0.0, FLOOR, -4.0, 0.0), knee_l=_GROUND_STAND["knee_l"],
                    knee_r=_GROUND_STAND["knee_r"], hand_l=_GROUND_STAND["hand_l"], hand_r=_GROUND_STAND["hand_r"])
DROP_BODY = [
    (0, CARRY),
    (5, _SWING),
    (10, dict(_RISEN, pel=(-3.0, 4.0, 72.0), prot=(-15.0, 30.0, -4.0), spine=(-10.0, 10.0, -4.0))),
    (12, _LIFT),
    (CA.DROP_REL, _BENT),
    (CA.DROP_REL + 2, {"pel": (-3.0, -2.0, 70.0), "prot": (-8.0, 30.0, -3.0), "spine": (-4.0, 10.0, -2.0), "habs_r": (0.0, 0.0, 0.0, 0.3),
                       "neck": (2.0, 8.0), "head": (2.0, 8.0, 0.0), "curl_r": 25.0, "flex_r": 8.0, "hand_l": A(10.0, 8.0), "elb_l": STAND["elb_l"],
                       "elb_r": STAND["elb_r"], "clav_r": STAND["clav_r"], "knee_l": STAND["knee_l"], "knee_r": STAND["knee_r"]}),
    (CA.DROP_FRAMES - 1, dict(_MOUNT_START, habs_r=(0.0, 0.0, 0.0, 0.0), curl_r=STAND["curl_r"], flex_r=STAND["flex_r"], elb_r=STAND["elb_r"],
                              clav_r=STAND["clav_r"], elb_l=STAND["elb_l"])),
]


def carry_clip(name):
    """The poses of A_DS_Pick, A_DS_Carry or A_DS_Drop, one per frame: the body from PICK_BODY / CARRY / DROP_BODY, the right wrist's
    target on the board's grip point (carry.PICK_KEYS / DROP_KEYS) with the keys' weight."""
    n = dict(CARRY_CLIPS)[name]
    if name == "Carry": return [dict(CARRY) for _ in range(n)]
    body, keys = {"Pick": (PICK_BODY, CA.PICK_KEYS), "Drop": (DROP_BODY, CA.DROP_KEYS)}[name]
    out = _frames(_keys(STAND, body), n, True)
    for f, p in enumerate(out):
        p["habs_r"] = ue_habs(CA.key_value(keys, 1, f / float(CA.FPS)), p["habs_r"][3])
    return out
