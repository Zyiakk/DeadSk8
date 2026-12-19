"""The riding kernel of DeadSk8 (stage 0): pure functions in centimetres, degrees and seconds. Each one exists once here and once as
a pure Blueprint function DS_* of BP_DS_Board (assets/gen/ds_bp_ride.py), whose constants are read from this module by name; no
second number anywhere. BP_FUNCS and kit_cases() tie the two together (scripts/test_ride_kit.py runs the cases in the kit);
tests/sim_ride.py composes them in the order of Ride Tick. Vectors are (x, y, z) tuples, Unreal axes: x ahead, y right, z up.
Engine nodes are mirrored from the UE 4.27 source (FInterpConstantTo, VInterpTo, RotateAngleAxis, GetSafeNormal, MapRangeClamped).
The values are starting values (cruise 10 m/s after 2 s of pushing, 18 m/s after about 7.5 s); they are tuned in the game. Plain Python 3.7 (the editor reads it)."""
import math
from . import board as _B, model as _M, settings as _ST

G = 980.0               # cm/s^2, Unreal's default gravity
PUSH_ACC = 515.0        # cm/s^2 while W is held and the board is slower than CRUISE (500 net of ROLL_DEC: 0 -> 10 m/s in 2 s)
CRUISE = 1000.0         # cm/s: pushing at PUSH_ACC stops here (downhill goes faster) ...
PUSH_TOP = 1800.0       # ... pushing on builds speed slowly up to this (play test on Dead Ollie: 9 m/s barely got up a ramp)
PUSH_SLOW = 160.0       # cm/s^2 of that push between CRUISE and PUSH_TOP (145 net of ROLL_DEC: 10 -> 18 m/s in about 5.5 s)
BRAKE_DEC = 500.0       # cm/s^2 with S held, towards standstill
ROLL_DEC = 15.0         # cm/s^2 rolling resistance, always, towards standstill
TURN_MAX = 120.0        # deg/s at full steer, standing still
TURN_MIN = 0.4          # share of TURN_MAX left at TURN_FADE and faster (48 deg/s at the top speed: a 21 m circle) ...
TURN_FADE = 1800.0      # cm/s ... PUSH_TOP: the rate fades over the whole pushed range (was 0.35 at 15 m/s)
ALIGN_RATE = 20.0       # VInterpTo speed of the board's up towards the ground normal
VERT_UP = 0.35          # up.z below this at take-off: it left a vert wall, the vert lock keeps the flight in the wall's plane
VERT_OUT = 20.0         # cm/s away from the wall (into the pipe) under the vert lock: it comes down onto the transition, not the deck
# Dead Ollie play test 2026-12-16: in a round bowl a straight flight leaves the curving wall and lands outside; the vert lock follows
# the wall (as skate games do): every air tick a line VERT_PROBE_DOWN below the take-off height, from VERT_PROBE_IN inside back through
# the board's spot VERT_PROBE_LEN towards the wall; a vertical face there (DS_IsVert of its normal) turns the flight with it (DS_VertTurn)
VERT_PROBE_DOWN = 40.0  # cm below the take-off height (on the vertical extension, under the coping)
VERT_PROBE_IN = 50.0    # cm in front of the board (inside the bowl) where the line starts
VERT_PROBE_LEN = 300.0  # cm the line reaches back towards the wall
VERT_TURN_COS = 0.5     # the face must turn less than 60 deg from the lip per tick (else not the same wall: no turn)
LAND_MAX = 35.0         # deg between board up and ground normal for a clean landing
WALL_COS = 0.5          # a hit ahead whose normal is more than 60 deg from the board's up is a wall
DT_MAX = 0.05           # s: a longer frame is cut to this (loading hitches)
WALL_FALL = 250.0       # cm/s: hitting a wall at least this fast throws her off (slower: the board just stops)
HARD_FALL = 600.0       # cm/s: from here a crash is a hard fall (lies, gets up), below a stumble (catches herself running)
BAD_LAND_MIN = WALL_FALL    # a bad landing is at least a stumble, whatever the speed
STEP_OFF_MAX = 300.0    # cm/s: getting off (J) faster than this is a stumble instead of the clean step-off
MOUNT_MAX = 100.0       # cm/s: she only gets on a lying board slower than this ...
MOUNT_R = 150.0         # cm: ... and this close to her
CRASH_KEEP = 0.6        # share of the board's velocity she keeps when she is thrown off
CRASH_UP = 150.0        # cm/s upwards on top
REST_SPEED = 2.0        # cm/s: an unridden board on the ground slower than this stops and stops ticking
SMALL_NUMBER = 1e-8
KINDA_SMALL_NUMBER = 1e-4
NORMAL_TOL = 1e-4       # Tolerance of every Normal node (eh_expr X.normal passes 0.0001)
# ---- stage 3: ollie, tricks, spin in the air, landing with alignment
CHARGE_FULL = 0.5       # s of holding the pop key for the highest ollie (the charge only grows on the ground)
OLLIE_MIN = 25.0        # cm ollie height of a tap ...
OLLIE_MAX = 60.0        # ... and after CHARGE_FULL (spec: about 0.6 m); the pop goes along the board's up (also on a slope)
POP_T = 6.0 / 30.0      # s of the pop: the nose rises about the back foot and comes down level; a trick asked for waits for it
POP_PITCH = 18.0        # deg of the nose at the pop's peak
POP_PIVOT = (-20.0, 0.0, _B.SEAT[2] * 100.0)   # cm, board frame: the back foot on the deck top, the pop pitches about it
FLIP_PIVOT = (0.0, 0.0, 6.0)                    # cm: the flips and the shove-it turn about the board's middle
NO_TRICK, KICKFLIP, HEELFLIP, SHOVE_IT, GRAB, CHRIST = 0, 1, 2, 3, 4, 5
TRICK_NAMES = ["none", "kickflip", "heelflip", "shove-it", "grab", "christ air"]
FLIP_T = 11.0 / 30.0    # s of a kickflip or heelflip (the rider's clip is as long; whole frames at pose.FPS). The pop and a flip
                        # take 0.57 s of the 0.7 s a full ollie flies: a flip wants a full charge and a quick press
SHOVE_T = 11.0 / 30.0   # s of a shove-it
GRAB_IN = 6.0 / 30.0    # s the grab reaches in; it holds there while the trick key is held ...
GRAB_OUT = 6.0 / 30.0   # ... and lets go in this
# 0.2.0: the Christ Air (its own key, held like the grab): her front hand takes the board off her feet at the toe-side edge and
# stretches it out to her side (the nose up), the other arm to the other side, the legs hang down; let go, the board comes back
CHRIST_IN = 6.0 / 30.0      # s the board takes from under her feet into her outstretched hand; held there while the key is held ...
CHRIST_OUT = 6.0 / 30.0     # ... and back under her feet in this
CHRIST_GRAB = 0.5           # share of the way in (and from the end of the way out) the hand needs to reach the board (it rises with her knees)
CHRIST_LIFT = 37.0          # cm the board rises towards her hand till then
CHRIST_WRIST = (0.0, _M.HALF_W * 100.0 + 2.6, _M.TOP_Z * 100.0)   # cm, the model's frame: her wrist just outside the toe-side edge's
                                                                    # middle, level with the top: palm and fingers on the grip, thumb round the edge
CHRIST_HOLD = (53.0, -7.0, 138.0)       # cm, the board's frame: that wrist with her arm stretched out to her left (the nose side)
CHRIST_ROT = (-90.0, 80.0, 0.0)         # the model's rotator held out: the nose up (a little outwards), the toe edge towards her
CHRIST_FWD = 44.0           # cm the wrist's way out bows ahead of her (to her toe side): the board passes in front of her knees
CATCH = 0.75            # share of a flip's or shove-it's time by which the board has turned and is back down: her feet catch it
FLIP_LIFT = 10.0        # cm the board rises towards her tucked feet in the middle of a flip ...
SHOVE_LIFT = 6.0        # ... of a shove-it ...
GRAB_LIFT = 30.0        # ... and with her knees in a grab
SHOVE_YAW = 180.0       # deg: backside, the tail swings behind her (heel side)
SPIN_RATE = 400.0       # deg/s about the board's up with A/D in the air (rider and board together)
LAND_YAW = LAND_MAX     # deg between the nose or tail line and the travel over the landing surface for a clean landing ...
LAND_SLOW = 100.0       # cm/s: ... unless the travel over the surface is slower than this
HARD_LAND = 550.0       # cm/s into the surface: a clean landing this hard shows the hard landing
CROUCH_FROM = 1200.0    # cm/s: from here she crouches with speed (above CRUISE: standing while she cruises) ...
CROUCH_TO = 1800.0      # ... down to CROUCH_SPEED at this speed, PUSH_TOP (charging the pop crouches her fully)
CROUCH_SPEED = 0.5
CROUCH_STEP = 0.5       # the pose table has the lean at crouch 0, 0.5 and 1 ...
CROUCH_LEVELS = 3
CROUCH_HYST = 0.1       # ... and keeps a level until the crouch is this far past the middle between two levels
AIR_POSE = 0.15         # s in the air without a pop before she shows the air pose (a bump is no flight)
LAND_POSE = 0.25        # s in the air from which a landing shows the landing clip
# ---- stage 4: edges, grinds, manuals, balance
PROBE_R = 15.0          # cm: radius of the edge probes (sphere sweeps straight down) ...
PROBE_N = 5             # ... in a PROBE_N x PROBE_N grid ...
PROBE_STEP = 12.0       # ... this far apart (not more than PROBE_R: every edge in reach has a probe centre within PROBE_R outside it,
                        # whose sphere touches the edge itself: the contact lies on the edge, its normal square to it)
PROBE_LEAD = 0.04       # s: the grid lies ahead of the board by its horizontal travel in this time ...
PROBE_LEAD_MAX = 30.0   # ... at most this far (cm)
PROBE_UP = 30.0         # cm: the probes start this far above the board's origin ...
PROBE_DOWN = 70.0       # ... and end this far below it
EDGE_UP = 22.0          # cm: an edge snaps at most this far above the board's origin (a curb, the coping seen from the deck) ...
SNAP_BELOW = 20.0       # ... and at most this far below it (plus what the board falls in this tick)
EDGE_STEP = 5.0         # cm: the top's plane carried out over the probe's own line passes this far above what that line hits: a crease
TOP_IN = 1.0            # cm: the top is read by a line this far inside the contact ...
TOP_PROBE = 10.0        # ... from this far above the contact to this far below
TOP_MIN_Z = 0.6         # the top must be standable: its normal at least this far up (53 deg)
THIN_IN = 8.0           # cm: nothing within THIN_STEP under the contact this far inside it: a rail (else an edge with a top)
THIN_STEP = 6.0
EDGE_AHEAD = 10.0       # cm: the edge goes on this far along its direction (a line TOP_IN inside, from TOP_PROBE above, meets it within
                        # EDGE_STEP); else the contact is an end's corner (a rail or ledge reached at its end at speed: its direction
                        # was off by up to 60 deg, the follow sphere lost it at once and the board left the end deflected)
ALONG_COS = 0.5         # the travel lies within 60 deg of the edge ...
GRIND_MIN = 100.0       # ... and runs at least this fast along it (cm/s), else no grind
NO_GRIND, FIFTY, SLIDE = 0, 1, 2
GRIND_NAMES = ["none", "50-50", "boardslide"]
FIFTY_COS = math.cos(math.radians(45.0))
FAKIE_COS = 0.3        # heading against the edge's travel by more than this (cos): it left fakie   # the board within 45 deg of the edge: a 50-50, else a boardslide
HANGER_Z = (_M.AXLE_Z - _M.HANGER_TUBE_R) * 100.0   # cm: a 50-50 on a rail rests the hangers' undersides on it
DECK_BOT_Z = _M.BASE_TOP * 100.0                     # cm: a boardslide rests the deck's underside (middle) on the edge
SLIDE_PITCH = math.degrees(math.atan2(DECK_BOT_Z, _M.TRUCK_X * 100.0))   # deg: on an edge with a top the model tips until the
                        # wheels on the top's side rest on it (26 deg)
GRIND_DEC = 60.0        # cm/s^2 friction on the edge (gravity along it as on the ground)
GRIND_STALL = 60.0      # cm/s: slower, the board drops off the edge ...
STALL_OUT = 80.0        # ... with this much sideways, to the outer side
FOLLOW_R = 10.0         # cm: the sphere that follows the edge ...
FOLLOW_LAT = 2.5        # ... keeps its centre this far outside the last contact (a fixed place on the section of a corner or a rail)
FOLLOW_UP = 15.0        # cm: it starts this far above the expected contact ...
FOLLOW_DOWN = 15.0      # ... and ends this far below; no contact in between: the edge has ended
EDGE_TURN = 12.0        # VInterpTo speed of the edge's direction towards the line between the last two contacts ...
EDGE_MOVE = 0.3         # ... when they are at least this far apart (cm)
BAL_START = 0.08        # the balance starts this far to one side (the caller picks the side)
BAL_DRIFT = 0.30        # /s: a grind's balance wanders to the side it is on at this rate ...
BAL_GROW = 0.22         # ... growing by this per second of the grind
MAN_DRIFT = 0.40        # /s and /s^2 the same for a manual
MAN_GROW = 0.30
BAL_DRIFT_MAX = 2.4     # /s at most
BAL_HOLD = 1.8          # /s A/D push the balance back
HOLD_NONE, HOLD_MANUAL, HOLD_NOSE, HOLD_SLIDE_NOSE, HOLD_SLIDE_TAIL = 0, 1, 2, 3, 4
HOLD_NAMES = ["none", "manual", "nose manual", "slide nose up", "slide tail up"]
MANUAL_PITCH = 11.0     # deg: a manual tips the model onto the back wheels (a nose manual onto the front wheels)
# ---- stage 6: the autopilot of a follower's board (no key is read: it sets the board's inputs InThr, InBrk, InSteer, PopNow, TrickQ)
AP_VEL_RATE = 4.0       # VInterpTo speed of the target's velocity (its change of place over the tick, smoothed)
AP_H_RATE = 4.0         # 1/s: smoothing of the target's energy height (ap_th; 2026-12-18: a follower rides the halfpipe as high as she does)
AP_TVEL_MAX = 3000.0    # cm/s: a faster change of place (a teleport) counts as this
AP_YAW_SPEED = 150.0    # cm/s: a target moving at least this fast turns the place by its course, slower by its yaw
AP_TURN_R = 1500.0      # cm: farther from its place the board heads for the place ...
AP_LOOK = 600.0         # ... nearer, for the point this far ahead of the place on the target's course (it closes in sideways)
AP_STEER_FULL = 30.0    # deg between heading and aim for full steer
AP_FLAT_Z = 0.7         # the board's up at least this high (45 deg): it steers and pushes (on a ramp's wall it rides as it goes)
AP_POS_GAIN = 0.6       # 1/s: the speed wanted on top of the target's per cm its place lies ahead (was 1.2: with PUSH_ACC 515 it
                        # overshot its place in a halfpipe's swings; half keeps the place loop as calm as before)
AP_DECEL = 300.0        # cm/s^2: never more on top (or less) than it can shed over that distance at this rate
AP_STILL = 50.0         # cm/s: a target slower than this stands; then within AP_NEAR of its place the board stops
AP_NEAR = 150.0
AP_BAND = 30.0          # cm/s: it pushes while slower than wanted by this ...
AP_BRAKE_BAND = 80.0    # ... and brakes while faster than wanted by this
AP_SEE_T = 1.0          # s: the line ahead looks as far as it travels in this time ...
AP_SEE_MIN = 150.0      # ... at least this far (cm)
AP_TOP_IN = 10.0        # cm: an obstacle's top is read by a line this far behind its face ...
AP_TOP_UP = 80.0        # ... from this far above the face's hit down to the board's height
AP_OLLIE_H = 45.0       # cm: an obstacle whose top is at most this high over the board is jumped (OLLIE_MAX minus AP_CLEAR and a margin)
AP_CLEAR = 10.0         # cm the board's origin passes over its top
AP_POP_MIN = 250.0      # cm/s: slower, no ollie (it turns away as from a wall)
AP_WALL_SPEED = 200.0   # cm/s at most towards a wall in sight (below WALL_FALL: touching it only stops the board)
AP_AVOID_T = 0.6        # s it keeps turning away after it last saw the wall (one line ahead loses a wall at its corner)
AP_STUCK_SPEED = 50.0   # cm/s: slower while its place is farther than 2 x AP_NEAR, or farther than AP_LOST and closing in slower: stuck ...
AP_LOST = 1500.0        # (along a long wall, behind a target faster than it)
AP_STUCK_T = 3.0        # ... this long, or farther than AP_FAR from its place: it catches up ...
AP_FAR = 4000.0
AP_SEEN_WAIT = 4.0      # ... where the player does not see it (not rendered), or after this much longer anyway: the board jumps to its place
AP_CATCH_DOWN = 300.0   # cm: the ground under its place is looked for this far below it (from AP_TOP_UP above)
AP_TRICK_P = 0.3        # a flight long enough for a trick gets one this often (spec) ...
AP_TRICK_SPARE = 0.1    # ... s left before the landing (the landing's height: an obstacle's top it jumps onto, else the ground
AP_DROP = 1000.0        # under the board at the first tick of the flight, a line this long; nothing there: this far down)
AP_GRIND_P = 0.2        # an edge on the way (or a ledge it jumps onto) is ground this often (spec)
AP_EDGE_EVERY = 0.25    # s between edge searches on the ground ...
AP_EDGE_SKIP = 3.0      # ... and after an edge it did not take (no second roll for the same edge)
AP_GRIND_MIN = 0.6      # s a grind lasts at least ...
AP_GRIND_SPAN = 1.4     # ... plus up to this much (random); then it pops off
AP_BAL_GAIN = 8.0       # steer against the balance per unit of it (the drift never beats BAL_HOLD in that time)
AP_STOP_SPEED = 150.0   # cm/s: getting off (Disembark) waits until it is this slow
AP_GLANCE_OUT = 150.0   # cm/s away from a surface a follower's flight glances off
# stage 7: the formation's side is held through reversals (a halfpipe's swings turn the target's course by 180 deg every few seconds;
# the place used to flip to the other side with each, the follower rocked across the pipe)
AP_FLIP_COS = -0.5      # a course more than 120 deg from the held one is a reversal ...
AP_FLIP_T = 4.0         # ... the held course (the side of the place) follows it only after it lasted this long (a U-turn for good)
AP_SLOW_T = 1.5         # s: a target slower than AP_YAW_SPEED keeps its last course this long (the top of a transition: its smoothed
                        # velocity stays below AP_YAW_SPEED for up to a second there), then its yaw (a rider's stands across the board)

# play test Dead Ollie 2 (2026-12-15): a board nobody rides keeps to physics (it rolled on along the fountain's side wall standing on
# its edge, and she could get on it so), the grind follows a polygonal edge round its corners
WHEELBASE = (_B.CONTACTS[0][0] - _B.CONTACTS[2][0]) * 100.0   # cm between the front and the back wheels
GRIP_MIN = 245.0        # cm/s^2: a loose board (nobody on it) stays on its wheels while the surface presses it on with at least this
                        # (gravity into the surface plus the curve along its travel, DS_Grip); on a straight wall steeper than 75 deg
                        # or round a convex corner it comes off and falls (a halfpipe's curve holds it while it is fast)
FLOOR_Z = 0.6           # a loose board that lands badly lies down only on a surface at least this level (53 deg); a steeper one it
                        # glances off (DS_ApGlance) and falls on; mounting stands it upright on such a surface, else level
TIP_KEEP = 0.3          # share of its travel a board keeps that tips over onto its wheels (the tumble takes the rest)
DECK_TOP = _B.SEAT[2] * 100.0    # cm: a board lying upside down rests on its deck top: its origin this far off the ground
LIE_WHEELS, LIE_TIP, LIE_FLIP, LIE_GLANCE = 0, 1, 2, 3
LIE_NAMES = ["wheels", "tips onto its wheels", "lies upside down", "glances off"]
OUT_MIN = 0.08          # the flat part of a contact's normal across the edge below this: no side (DS_OutDir keeps the old one) and,
                        # for the follow sphere, no contact on the edge (it touched a flat top past a corner: DS_OnEdge)
CORNER_BACK = 5.0       # cm: an edge found where the followed one ended may start this far behind the last contact when it turns
TILT_RATE = 180.0       # deg/s: air control (Shift held in the air): W / S pitch the board nose down / up, A / D roll it left / right,
                        # rider and board together (a 40 deg kicker's lip corrected to flat in 0.22 s of a 0.7 s ollie)
AP_TILT_LEAD = 0.2      # s: play test 3, a follower's air control: the landing surface is looked for under the board this far ahead
                        # along its flight (a line AP_DROP down; nothing there: level ground)
CORNER_TURN_COS = math.cos(math.radians(5.0))   # ... by more than 5 deg (the follow sphere, lagging behind a corner, was already past it)

# ---- vector helpers (tuples)
def vadd(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def vsub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def vmul(a, f): return (a[0] * f, a[1] * f, a[2] * f)
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def size(a): return math.sqrt(dot(a, a))


def normal(a, tol=NORMAL_TOL):
    """FVector::GetSafeNormal(Tolerance): zero when the squared size is below the tolerance."""
    sq = dot(a, a)
    if sq == 1.0: return a
    if sq < tol: return (0.0, 0.0, 0.0)
    return vmul(a, 1.0 / math.sqrt(sq))


def _clamp(v, lo, hi): return max(lo, min(hi, v))


def _finterp_const(cur, tgt, dt, rate):
    """FMath::FInterpConstantTo."""
    dist = tgt - cur
    if dist * dist < SMALL_NUMBER: return tgt
    step = rate * dt
    return cur + _clamp(dist, -step, step)


def _vinterp_to(cur, tgt, dt, rate):
    """FMath::VInterpTo."""
    if rate <= 0.0: return tgt
    dist = vsub(tgt, cur)
    if dot(dist, dist) < KINDA_SMALL_NUMBER: return tgt
    return vadd(cur, vmul(dist, _clamp(dt * rate, 0.0, 1.0)))


def _rotate_angle_axis(v, deg, axis):
    """FVector::RotateAngleAxis (right-handed formula of the engine; yaw +90 about z turns x into y)."""
    s, c = math.sin(math.radians(deg)), math.cos(math.radians(deg))
    xx, yy, zz = axis[0] * axis[0], axis[1] * axis[1], axis[2] * axis[2]
    xy, yz, zx = axis[0] * axis[1], axis[1] * axis[2], axis[2] * axis[0]
    xs, ys, zs = axis[0] * s, axis[1] * s, axis[2] * s
    omc = 1.0 - c
    return ((omc * xx + c) * v[0] + (omc * xy - zs) * v[1] + (omc * zx + ys) * v[2],
            (omc * xy + zs) * v[0] + (omc * yy + c) * v[1] + (omc * yz - xs) * v[2],
            (omc * zx - ys) * v[0] + (omc * yz + xs) * v[1] + (omc * zz + c) * v[2])


def _map_range_clamped(v, a, b, c, d): return c + (d - c) * _clamp((v - a) / (b - a), 0.0, 1.0)


# ---- the kernel
def speed(s, thr, brk, fz, dt, top=PUSH_TOP):
    """Speed along the heading (negative: rolling backwards). fz: the heading's z (uphill > 0). Push while W is held: PUSH_ACC below
    CRUISE, PUSH_SLOW from there up to top; gravity along the slope, then brake and rolling resistance towards 0 without crossing it.
    2026-12-19: top is the board's TopSpeed (slider "Top speed", default PUSH_TOP); below CRUISE the quick push ends at top."""
    push = (PUSH_ACC if s < min(CRUISE, top) else (PUSH_SLOW if s < top else 0.0)) if thr > 0.5 else 0.0
    s1 = s + (fz * -G + push) * dt
    return _finterp_const(s1, 0.0, dt, ROLL_DEC + brk * BRAKE_DEC)


def turn_rate(s, steer): return steer * TURN_MAX * _map_range_clamped(abs(s), 0.0, TURN_FADE, 1.0, TURN_MIN)


def heading(fwd, up, deg):
    """The heading turned by deg about the board's up and laid back into the board's plane."""
    r = _rotate_angle_axis(fwd, deg, up)
    return normal(vsub(r, vmul(up, dot(r, up))))


def align(up, n, dt): return normal(_vinterp_to(up, n, dt, ALIGN_RATE))


def air(vel, dt): return vadd(vel, (0.0, 0.0, dt * -G))


def vert_lock(vel, lip): return vadd(vsub(vel, vmul(lip, dot(vel, lip))), vmul(lip, VERT_OUT))


def is_vert(up): return up[2] < VERT_UP


def vert_turn(vel, lip, new_lip):
    """The velocity turned about the vertical by the angle from lip to new_lip (both horizontal unit vectors): the flight follows a
    curving wall, the speed stays."""
    c = lip[0] * new_lip[0] + lip[1] * new_lip[1]; s = lip[0] * new_lip[1] - lip[1] * new_lip[0]
    return (c * vel[0] - s * vel[1], s * vel[0] + c * vel[1], vel[2])


def lip_n(up): return normal((up[0], up[1], 0.0))


def along(fwd, n):
    """The heading laid into the ground plane of normal n: the direction the board really rolls (gravity and step use it, so the
    board's lag behind a curving surface neither gains nor loses energy)."""
    return normal(vsub(fwd, vmul(n, dot(fwd, n))))


def land_ok(up, n): return dot(up, n) >= math.cos(math.radians(LAND_MAX))


def land_fwd(fwd, up, n):
    """The heading on the landing surface; when the heading has (almost) no part in it, the old up's part instead."""
    p = vsub(fwd, vmul(n, dot(fwd, n)))
    q = vsub(up, vmul(n, dot(up, n)))
    return normal(p if size(p) > 0.1 else q)


def crash_kind(s):
    """0 none (the board just stops), 1 stumble, 2 hard fall, by the speed at the moment of the crash."""
    a = abs(s)
    return 0 if a < WALL_FALL else (2 if a >= HARD_FALL else 1)


def crash_vel(vel): return vadd(vmul(vel, CRASH_KEEP), (0.0, 0.0, CRASH_UP))


THROW_LIFT = _ST.THROW_LIFT
EXIT_LIFT_CM = _B.EXIT_LIFT * 100.0


def throw_lift(hit, ceil_dz, hh):
    """Thrown off: her capsule centre this far over the board. THROW_LIFT, lower under a ceiling `ceil_dz` over the board (her top at
    it), never lower than standing on the board (hh + EXIT_LIFT). 2026-12-16: the ceiling line hits zombies too (the game's
    CharacterMesh blocks Visibility), and one right over the board had put her capsule into the floor: she fell through it."""
    return max(hh + EXIT_LIFT_CM, min(THROW_LIFT, ceil_dz - hh) if hit else THROW_LIFT)


# 2026-12-19 (play test: after a hard fall on a ramp she lay half inside it): A_DS_Fall lies her down on level ground at her feet; on a
# slope her mesh is tilted onto the ground under her (its up to the ground's normal, about her mesh origin on the ground) with this
# weight over the clip's time: in while she goes down (frames 4-12), full while she lies, out while she sits up (38-50, rider.FALL_KEYS)
FALL_TILT_IN = (4 / 30.0, 12 / 30.0)
FALL_TILT_OUT = (38 / 30.0, 50 / 30.0)
FALL_TILT_END = FALL_TILT_OUT[1]
FALL_TILT_MAX_DEG = 50.0    # steeper ground (a wall, a bowl's top) is not lain on: no tilt
FALL_TILT_TRACE = 250.0     # cm below her capsule centre


def _ramp(t, a, b): return _clamp((t - a) / (b - a), 0.0, 1.0)


def fall_tilt_w(t):
    """The tilt's weight at t s into the hard fall."""
    return _ramp(t, *FALL_TILT_IN) * (1.0 - _ramp(t, *FALL_TILT_OUT))


# 0.2.0: Falls hurt Jodi (the game's Got Hurt; Damage tears clothes sets the game's Allow Scars for that one call)
FALL_HURT_STUMBLE = 0.03    # share of her maximum health a stumble costs
FALL_HURT_MIN = 0.08        # a hard fall at HARD_FALL ...
FALL_HURT_MAX = 0.25        # ... up to this at PUSH_TOP and faster


def fall_hurt(kind, s):
    """The share of her maximum health a fall costs: 0 without a crash (kind 0), FALL_HURT_STUMBLE for a stumble (1), for a hard
    fall (2) linear by the impact speed |s| from FALL_HURT_MIN at HARD_FALL to FALL_HURT_MAX at PUSH_TOP (clamped)."""
    if kind == 2: return _map_range_clamped(abs(s), HARD_FALL, PUSH_TOP, FALL_HURT_MIN, FALL_HURT_MAX)
    return FALL_HURT_STUMBLE if kind == 1 else 0.0


# 0.2.0: Ragdoll on hard falls: she lies as the game's ragdoll, then gets up through the game's get-up
RAG_MIN = 1.5               # s she lies at least
RAG_REST = 40.0             # cm/s: her pelvis slower than this counts as lying still
RAG_MAX = 6.0               # s: she gets up after this in any case (never stuck lying)


def rag_try(t, pelvis_speed):
    """Whether to try the get-up now (the board then puts her capsule on the floor under her pelvis, Update Actor Location for
    Ragdoll, and asks the game's Can I Stand): lying for t >= RAG_MIN and still (pelvis slower than RAG_REST), or RAG_MAX reached."""
    return t >= RAG_MAX or (t >= RAG_MIN and pelvis_speed < RAG_REST)


def rag_up(t, pelvis_speed, can_stand):
    """Whether her ragdoll gets up now (after a try): still with room to stand (Can I Stand), or lying RAG_MAX already."""
    return t >= RAG_MAX or (rag_try(t, pelvis_speed) and can_stand)


# ---- stage 3
def charge(c, held, ground, dt):
    """The pop's charge in s: grows while the key is held on the ground, up to CHARGE_FULL; else 0 (read it before, at the release)."""
    return min(c + dt, CHARGE_FULL) if (held and ground) else 0.0


def ollie_v(c):
    """Pop speed along the board's up for a charge: the speed that climbs OLLIE_MIN .. OLLIE_MAX against gravity."""
    return math.sqrt(2.0 * G * _map_range_clamped(c, 0.0, CHARGE_FULL, OLLIE_MIN, OLLIE_MAX))


def pop_vel(along, up, s, c): return vadd(vmul(along, s), vmul(up, ollie_v(c)))


def trick_kind(w, s, a, d):
    """The trick of the direction keys held at the trick key's press (0 / 1 each): A kickflip, D heelflip (both or neither: on),
    S shove-it, W grab; no direction: kickflip."""
    lr = d - a
    if lr < -0.5: return KICKFLIP
    if lr > 0.5: return HEELFLIP
    if s > 0.5: return SHOVE_IT
    if w > 0.5: return GRAB
    return KICKFLIP


def trick_len(kind):
    if kind == KICKFLIP or kind == HEELFLIP: return FLIP_T
    if kind == SHOVE_IT: return SHOVE_T
    if kind == GRAB: return GRAB_IN + GRAB_OUT
    if kind == CHRIST: return CHRIST_IN + CHRIST_OUT
    return 0.0


def trick_step(kind, t, held, dt):
    """The trick's time on: a grab stops at GRAB_IN, a Christ Air at CHRIST_IN while its key is held (once let go it runs out)."""
    t1 = t + dt
    if kind == GRAB and held and t <= GRAB_IN: return min(t1, GRAB_IN)
    if kind == CHRIST and held and t <= CHRIST_IN: return min(t1, CHRIST_IN)
    return t1


def trick_done(kind, t): return t >= trick_len(kind)


def trick_phase(kind, t): return _clamp(t / max(trick_len(kind), KINDA_SMALL_NUMBER), 0.0, 1.0)


def _ease(p):
    p = _clamp(p, 0.0, 1.0); return p * p * (3.0 - 2.0 * p)


def _arc(p): return math.sin(math.pi * _clamp(p, 0.0, 1.0))


def christ_in(phase):
    """0 .. 1: how far the Christ Air's board is on its way into her hand (up to phase 0.5, the held middle; back to 0 at phase 1)."""
    return _clamp(1.0 - abs(2.0 * phase - 1.0), 0.0, 1.0)


def christ_lift(phase): return _ease(christ_in(phase) / CHRIST_GRAB)


def christ_out(phase):
    """0 .. 1: from the hand's grab (CHRIST_GRAB) to the board held out at her side, eased."""
    return _ease((christ_in(phase) - CHRIST_GRAB) / (1.0 - CHRIST_GRAB))


def deck_turn(kind, phase, pop_t):
    """(roll, pitch, yaw) in degrees of the board's model against the board (Unreal's rotator: roll + puts the right / toe side down,
    pitch + the nose up, yaw + turns the nose right): the pop's pitch, a flip's roll and a shove-it's yaw, each done at CATCH; a
    Christ Air turns from flat towards CHRIST_ROT on the way out (its pitch as u * u), plus the pop's pitch like every kind (0 in
    practice: a queued trick starts only after the pop)."""
    q = _ease(phase / CATCH)
    if kind == CHRIST:
        u = christ_out(phase)     # the nose rises later than the board rolls (u * u): the tail stays clear of her back leg
        return (CHRIST_ROT[0] * u, CHRIST_ROT[1] * u * u + POP_PITCH * _arc(pop_t / POP_T), CHRIST_ROT[2] * u)
    roll = 360.0 * q if kind == KICKFLIP else (-360.0 * q if kind == HEELFLIP else 0.0)
    yaw = SHOVE_YAW * q if kind == SHOVE_IT else 0.0
    return (roll, POP_PITCH * _arc(pop_t / POP_T), yaw)


def christ_wrist(phase):
    """cm, the board's frame: where her front wrist holds the Christ Air's board: over its toe-side edge as it rises (CHRIST_LIFT),
    then on a way bowed ahead of her (CHRIST_FWD) out to CHRIST_HOLD."""
    w0 = vadd(CHRIST_WRIST, (0.0, 0.0, CHRIST_LIFT * christ_lift(phase)))
    u = christ_out(phase)
    return vadd(vadd(w0, vmul(vsub(CHRIST_HOLD, w0), u)), (0.0, CHRIST_FWD * _arc(u), 0.0))


def deck_lift(kind, phase):
    """cm the board's model rises: towards her tucked feet in a flip or shove-it (back down at CATCH), with her knees in a grab."""
    a = _arc(phase / CATCH)
    if kind == KICKFLIP or kind == HEELFLIP: return FLIP_LIFT * a
    if kind == SHOVE_IT: return SHOVE_LIFT * a
    if kind == GRAB: return GRAB_LIFT * _arc(phase)
    return 0.0


def rot_axes(r):
    """The x, y and z axis of Unreal's rotator (roll, pitch, yaw): FRotationMatrix's rows (GetForwardVector, GetRightVector,
    GetUpVector)."""
    sr, cr = math.sin(math.radians(r[0])), math.cos(math.radians(r[0]))
    sp, cp = math.sin(math.radians(r[1])), math.cos(math.radians(r[1]))
    sy, cy = math.sin(math.radians(r[2])), math.cos(math.radians(r[2]))
    return ((cp * cy, cp * sy, sp), (sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp),
            (-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp))


def deck_loc(kind, phase, pop_t):
    """cm of the board's model against the board: turned by deck_turn about its pivot (the back foot in the pop, else the middle),
    lifted by deck_lift. (The flip of a landed shove-it, deck_rot's base yaw of 180, turns about the origin and adds nothing.)"""
    if kind == CHRIST:      # the model's wrist point (CHRIST_WRIST) on christ_wrist
        ax, ay, az = rot_axes(deck_turn(kind, phase, pop_t)); w = CHRIST_WRIST
        return vsub(christ_wrist(phase), vadd(vadd(vmul(ax, w[0]), vmul(ay, w[1])), vmul(az, w[2])))
    ax, _, az = rot_axes(deck_turn(kind, phase, pop_t))
    c = POP_PIVOT if pop_t < POP_T else FLIP_PIVOT
    rc = vadd(vmul(ax, c[0]), vmul(az, c[2]))
    return vadd(vsub(c, rc), (0.0, 0.0, deck_lift(kind, phase)))


def deck_rot(kind, phase, pop_t, flipped):
    """The model's rotator (roll, pitch, yaw) as a vector: deck_turn, and after an odd number of shove-its the model turned by 180
    (then roll and pitch change sign: the same turn seen from the other end)."""
    r, p, y = deck_turn(kind, phase, pop_t)
    s = -1.0 if flipped else 1.0
    return (r * s, p * s, y + (180.0 if flipped else 0.0))


def spin(fwd, up, steer, dt): return heading(fwd, up, steer * SPIN_RATE * dt)


def land_yaw_ok(fwd, vel, n):
    """The landing's travel over the surface lies within LAND_YAW of the nose or the tail line (or is slower than LAND_SLOW)."""
    v = vsub(vel, vmul(n, dot(vel, n)))
    f = normal(vsub(fwd, vmul(n, dot(fwd, n))))
    sv = size(v)
    return sv < LAND_SLOW or abs(dot(f, v)) >= math.cos(math.radians(LAND_YAW)) * sv


def hard_land(vel, n): return -dot(vel, n) >= HARD_LAND


def crouch(s, c):
    """0 (stance) .. 1 (full crouch): charging the pop crouches fully, speed from CROUCH_FROM up to CROUCH_SPEED."""
    return max(_map_range_clamped(abs(s), CROUCH_FROM, CROUCH_TO, 0.0, CROUCH_SPEED), _clamp(c / CHARGE_FULL, 0.0, 1.0))


def crouch_level(level, c):
    """The pose table's crouch level (0, 1, 2 = crouch 0, 0.5, 1): the current one while the crouch is within half a step plus
    CROUCH_HYST of it, else the nearest (the engine's round half up)."""
    near = int(min(max(math.floor(c / CROUCH_STEP + 0.5), 0), CROUCH_LEVELS - 1))
    return level if abs(c - level * CROUCH_STEP) < CROUCH_STEP * 0.5 + CROUCH_HYST else near


# ---- stage 4
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _flat(v): return (v[0], v[1], 0.0)


def probe_axis(fwd, up):
    """The probe grid's first axis: the heading laid flat; on a vert wall (heading almost straight up) the board's up laid flat."""
    return normal(_flat(fwd)) if size(_flat(fwd)) > 0.3 else normal(_flat(up))


def probe_center(pos, travel):
    """The grid's middle: the board's origin, ahead by its horizontal travel in PROBE_LEAD (at most PROBE_LEAD_MAX)."""
    h = _flat(travel)
    return vadd(pos, vmul(normal(h), min(size(h) * PROBE_LEAD, PROBE_LEAD_MAX)))


def probe_at(i, c, ax):
    """Start of probe i (0 .. PROBE_N^2 - 1) of the grid round c (rows along ax), PROBE_UP above; it sweeps straight down."""
    half = (PROBE_N - 1) / 2.0
    a = (i // PROBE_N - half) * PROBE_STEP
    b = (i % PROBE_N - half) * PROBE_STEP
    side = (-ax[1], ax[0], 0.0)
    return vadd(vadd(c, vadd(vmul(ax, a), vmul(side, b))), (0.0, 0.0, PROBE_UP))


def edge_near(imp, pos, fall):
    """A contact the board may snap to: at most EDGE_UP above its origin, at most SNAP_BELOW (plus this tick's fall) below."""
    dz = imp[2] - pos[2]
    return dz <= EDGE_UP and dz >= -(SNAP_BELOW + max(fall, 0.0))


def out_dir(n, e, keep):
    """The edge's outer side: the contact's normal laid flat, square to the edge's direction laid flat (e zero before it is known);
    `keep` while that is (almost) nothing (a normal straight up, or one along the edge: the sphere at the edge's end). Laying e flat
    first: on a sloped rail the end cap's normal used to turn the side along the rail and pinned the follow sphere at the end."""
    ef = normal(_flat(e)); nf = _flat(n)
    h = vsub(nf, vmul(ef, dot(nf, ef)))
    return normal(h) if size(h) > OUT_MIN else keep


def crease(imp, ok_a, z_a, ok_b, p_b, n_b, at):
    """The two-plane test of a probe that started at `at` and touched `imp`: the top (line B just inside the contact: point p_b,
    normal n_b; level through the contact if B missed) carried out to the probe's line lies at least EDGE_STEP above what the
    probe's own line hit (z_a; or that line hit nothing). A smooth slope runs on through that hit and fails; the top is standable."""
    p = p_b if ok_b else imp
    n = n_b if ok_b else (0.0, 0.0, 1.0)
    z_top = p[2] - (n[0] * (at[0] - p[0]) + n[1] * (at[1] - p[1])) / max(n[2], 0.05)
    return n[2] >= TOP_MIN_Z and ((not ok_a) or z_top - z_a >= EDGE_STEP)


def edge_dir(nt, n, travel):
    """The edge's direction: square to the top's normal and to the contact's (both stand square to the edge: so a sloped edge
    keeps its slope); when they are too alike, level and square to the contact; pointing along the travel."""
    c = cross(nt, n)
    e = normal(c) if size(c) > 0.2 else normal(cross(n, (0.0, 0.0, 1.0)))
    return e if dot(e, travel) >= 0.0 else vmul(e, -1.0)


def ahead_at(imp, e, h):
    """Start of the line that checks the edge goes on: EDGE_AHEAD along e, TOP_IN inside, TOP_PROBE above (it ends 2 TOP_PROBE lower)."""
    return vadd(vsub(vadd(imp, vmul(e, EDGE_AHEAD)), vmul(h, TOP_IN)), (0.0, 0.0, TOP_PROBE))


def goes_on(ok, z, imp, e):
    """The line ahead met the edge (its hit z within EDGE_STEP of the contact carried along e's slope): no end's corner."""
    return ok and abs(z - (imp[2] + e[2] * EDGE_AHEAD)) <= EDGE_STEP


def snap_ok(e, travel):
    """The travel runs along the edge: at least GRIND_MIN along it and within acos(ALONG_COS) of it."""
    s = dot(e, travel)
    return s >= GRIND_MIN and s >= ALONG_COS * size(travel)


def grind_up(e):
    """The board's up on the edge: straight up laid square to the edge (level across it)."""
    return normal(vsub((0.0, 0.0, 1.0), vmul(e, e[2])))


def grind_kind(fwd, e):
    """FIFTY when the heading (in the board's plane on the edge) lies within 45 deg of the edge, else SLIDE."""
    g = grind_up(e)
    f = vsub(fwd, vmul(g, dot(fwd, g)))
    return FIFTY if abs(dot(f, e)) >= FIFTY_COS * size(f) and size(f) > 0.0 else SLIDE


def grind_fwd(kind, fwd, e, up):
    """The heading on the edge: along it (50-50) or square to it in the board's plane (boardslide), the end nearer the old heading."""
    t = e if kind == FIFTY else normal(cross(up, e))
    return t if dot(t, fwd) >= 0.0 else vmul(t, -1.0)


def grind_sign(fwd, e):
    """Which way the board leaves the edge: along the travel (+1), backwards (-1) only when it clearly came fakie (a boardslide
    entered square to the edge leaves rolling forward)."""
    return -1.0 if dot(fwd, e) < -FAKIE_COS else 1.0


def grind_hold(kind, thin, fwd, h):
    """How the model lies: a boardslide on an edge with a top tips onto the top's side (the side away from h, the outer side)."""
    if kind != SLIDE or thin: return HOLD_NONE
    return HOLD_SLIDE_NOSE if dot(fwd, h) < 0.0 else HOLD_SLIDE_TAIL


def grind_loc(imp, up, kind, thin):
    """The board's origin for a contact: a 50-50 has the wheels' plane on an edge with a top (the hangers on a rail), a boardslide
    the deck's underside."""
    sink = DECK_BOT_Z if kind == SLIDE else (HANGER_Z if thin else 0.0)
    return vsub(imp, vmul(up, sink))


def grind_speed(s, ez, dt):
    """The speed along the edge (ez: the edge's z, uphill > 0): gravity along it, then friction towards 0."""
    return _finterp_const(s - ez * G * dt, 0.0, dt, GRIND_DEC)


def follow_at(c, i, h, e, ds):
    """The next follow probe's centre: the last centre on by ds along the edge, kept FOLLOW_LAT outside the last contact (a sphere
    then touches a corner or a round rail at the same place of its section: nothing drifts; at the end of the edge the centre runs
    on past it), at the contact's height carried along the edge."""
    q = vadd(vadd(c, vmul(e, ds)), vmul(h, FOLLOW_LAT - dot(vsub(c, i), h)))
    return (q[0], q[1], i[2] + e[2] * ds)


def edge_follow(e, i0, i1, dt):
    """The edge's direction turns smoothly towards the line from the last contact to the new one (along the travel)."""
    d = vsub(i1, i0)
    if size(d) < EDGE_MOVE: return e
    t = normal(d)
    t = t if dot(t, e) >= 0.0 else vmul(t, -1.0)
    return normal(_vinterp_to(e, t, dt, EDGE_TURN))


def balance(b, t, steer, dt, manual):
    """The balance -1 .. 1 (|b| >= 1: off): it wanders to the side it is on, at a rate growing with the trick's time t (taken at the
    tick's middle: exact for a whole tick, the same at any frame rate), steer (-1 .. 1, A/D) pushes back. No key is read here."""
    d0, gr = (MAN_DRIFT, MAN_GROW) if manual else (BAL_DRIFT, BAL_GROW)
    drift = min(d0 + gr * (t + 0.5 * dt), BAL_DRIFT_MAX)
    side = 1.0 if b >= 0.0 else -1.0
    return b + (side * drift + steer * BAL_HOLD) * dt


def manual_kind(w): return HOLD_NOSE if w > 0.5 else HOLD_MANUAL


def _hold_pitch(hold):
    return {HOLD_MANUAL: MANUAL_PITCH, HOLD_NOSE: -MANUAL_PITCH, HOLD_SLIDE_NOSE: SLIDE_PITCH, HOLD_SLIDE_TAIL: -SLIDE_PITCH}.get(hold, 0.0)


def _hold_pivot(hold):
    if hold == HOLD_MANUAL: return (-_M.TRUCK_X * 100.0, 0.0, 0.0)
    if hold == HOLD_NOSE: return (_M.TRUCK_X * 100.0, 0.0, 0.0)
    if hold in (HOLD_SLIDE_NOSE, HOLD_SLIDE_TAIL): return (0.0, 0.0, DECK_BOT_Z)
    return (0.0, 0.0, 0.0)


def hold_rot(hold, flipped):
    """The model's rotator (roll, pitch, yaw) for a held pose: the pitch of the manual or the tipped boardslide; turned round after a
    shove-it like deck_rot."""
    s = -1.0 if flipped else 1.0
    return (0.0, _hold_pitch(hold) * s, 180.0 if flipped else 0.0)


def hold_loc(hold):
    """cm of the model for a held pose: the pitch turns about the back wheels' contact (manual), the front wheels' (nose manual) or
    the deck's underside in the middle (boardslide on an edge with a top)."""
    ax, _, az = rot_axes((0.0, _hold_pitch(hold), 0.0))
    c = _hold_pivot(hold)
    return vsub(c, vadd(vmul(ax, c[0]), vmul(az, c[2])))


# ---- stage 6: autopilot (the board of one of AltUI's followers; tests/sim_ride.py auto_step is BP_DS_Board's Auto Step)
def _cross_z(a, b): return a[0] * b[1] - a[1] * b[0]


def ap_tvel(vel, last, now, dt, seen):
    """The target's velocity: its change of place over the tick (at most AP_TVEL_MAX), smoothed; nothing before it was seen once."""
    raw = vmul(vsub(now, last), 1.0 / max(dt, KINDA_SMALL_NUMBER))
    raw = vmul(raw, min(1.0, AP_TVEL_MAX / max(size(raw), 1.0)))
    return _vinterp_to(vel, raw, dt, AP_VEL_RATE) if seen else (0.0, 0.0, 0.0)


def ap_th(h, last, now, dt, seen):
    """The target's energy as a height (cm): its height plus the height its speed would carry it up (v^2 / 2G), from its change of
    place over the tick, smoothed at AP_H_RATE (nearly constant while it rolls, so the smoothing barely lags); its height before."""
    raw = vmul(vsub(now, last), 1.0 / max(dt, KINDA_SMALL_NUMBER))
    raw = vmul(raw, min(1.0, AP_TVEL_MAX / max(size(raw), 1.0)))
    h_now = now[2] + dot(raw, raw) / (2.0 * G)
    return h + (h_now - h) * min(1.0, dt * AP_H_RATE) if seen else now[2]


def ap_ts(h, z, vel):
    """The target's speed for the autopilot: the speed that carries the board to the target's energy height h from its own height z
    (in a halfpipe it rides up as high as she does; on the flat the same as her speed), at least her flat speed."""
    return max(math.sqrt(max(0.0, 2.0 * G * (h - z))), size(_flat(vel)))


def ap_tdir(vel, yaw):
    """The target's course laid flat: its velocity's while it moves at least AP_YAW_SPEED, else its yaw (deg)."""
    h = _flat(vel)
    if size(h) >= AP_YAW_SPEED: return normal(h)
    return (math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0.0)


def ap_slow_t(t, vel, dt):
    """Stage 7: how long the target has been slower than AP_YAW_SPEED (0 while faster)."""
    return t + dt if size(_flat(vel)) < AP_YAW_SPEED else 0.0


def ap_course(prev, vel, yaw, slow_t):
    """Stage 7: the target's course (ap_tdir), but its last one while it has been slow for less than AP_SLOW_T (the top of a halfpipe's
    wall: the rider's yaw stands across the board)."""
    keep = 0.0 < slow_t < AP_SLOW_T and size(prev) > 0.5
    return prev if keep else ap_tdir(vel, yaw)


def ap_rev_t(t, hdir, tdir, dt):
    """Stage 7: how long the course has pointed more than 120 deg away from the held course (0 otherwise)."""
    return t + dt if (size(hdir) > 0.5 and dot(hdir, tdir) < AP_FLIP_COS) else 0.0


def ap_hdir(hdir, tdir, rev_t):
    """Stage 7: the held course, whose right is the side of the place: the course itself, except during a reversal shorter than
    AP_FLIP_T (a halfpipe's swing): then the side is kept."""
    take = size(hdir) < 0.5 or dot(hdir, tdir) >= AP_FLIP_COS or rev_t >= AP_FLIP_T
    return tdir if take else hdir


def ap_goal(tpos, tdir, hdir, off):
    """The board's place: AltUI's offset (x ahead, y right, z up; cm) turned by the target's course only (MOD_UI.md); stage 7: the
    right is the held course's (ap_hdir), so a reversal keeps the side."""
    right = (-hdir[1], hdir[0], 0.0)
    return vadd(vadd(tpos, vmul(tdir, off[0])), vadd(vmul(right, off[1]), (0.0, 0.0, off[2])))


def ap_aim(pos, goal, tdir, tspeed):
    """Where it steers for: its place when farther than AP_TURN_R or the target stands; nearer, the point AP_LOOK ahead of the place
    on the target's course (it closes in on the course line sideways instead of circling the place)."""
    far = size(_flat(vsub(goal, pos))) >= AP_TURN_R
    return goal if (far or tspeed < AP_STILL) else vadd(goal, vmul(tdir, AP_LOOK))


def ap_steer(fwd, up, pos, aim, m=1.0):
    """-1 .. 1 (+ right): the angle from the heading to the aim, both laid flat, over AP_STEER_FULL; none on a steep wall.
    2026-12-18: m is the board's TurnMul (a follower takes Jodi's Turning above 100 %): the angle over AP_STEER_FULL is clamped to
    +-m and divided by m, so after the board's carve (steer * TurnMul) a small angle turns as before and only the tightest turn grows."""
    f, b = normal(_flat(fwd)), normal(_flat(vsub(aim, pos)))
    ang = math.degrees(math.atan2(_cross_z(f, b), dot(f, b)))
    return _clamp(ang / AP_STEER_FULL, -m, m) / m if up[2] >= AP_FLAT_Z else 0.0


def ap_want(pos, goal, fwd, tspeed, top=PUSH_TOP):
    """The speed it wants: the target's plus AP_POS_GAIN per cm its place lies ahead (never more than it can shed over that distance
    at AP_DECEL), 0 .. PUSH_TOP + AP_BAND (behind a target at the top speed it still pushes up to PUSH_TOP; it used to settle AP_BAND
    slower and drop back); 0 near the place of a target that stands. 2026-12-19: top is the board's TopSpeed (Jodi's slider)."""
    d = _flat(vsub(goal, pos))
    ahead = dot(d, normal(_flat(fwd)))
    lim = math.sqrt(2.0 * AP_DECEL * abs(ahead))
    want = _clamp(tspeed + _clamp(ahead * AP_POS_GAIN, -lim, lim), 0.0, top + AP_BAND)
    return 0.0 if (tspeed < AP_STILL and size(d) < AP_NEAR) else want


def ap_thr(s, want, up): return 1.0 if (s < want - AP_BAND and up[2] >= AP_FLAT_Z) else 0.0


def ap_brk(s, want, up):
    """Brake while faster than wanted by AP_BRAKE_BAND; stage 7: never on a steep wall (up below AP_FLAT_Z): a brake held it up a
    halfpipe's wall, gravity brings it back."""
    return 1.0 if (s > want + AP_BRAKE_BAND and up[2] >= AP_FLAT_Z) else 0.0


def ap_see(s): return max(AP_SEE_MIN, abs(s) * AP_SEE_T)


def ap_low(h): return h <= AP_OLLIE_H


def ap_pop(d, s, h):
    """Pop now for an obstacle whose face lies d ahead (cm, from the board's origin) and whose top is h over the board: low enough,
    fast enough, and the face within the reach of Ride Tick's wall line (NOSE and one longest tick) plus what it travels until the
    full ollie is AP_CLEAR over the top (before the line would call it a wall; later is past the peak for the slowest pop)."""
    v0 = ollie_v(CHARGE_FULL)
    t_up = (v0 - math.sqrt(max(v0 * v0 - 2.0 * G * (h + AP_CLEAR), 0.0))) / G
    return ap_low(h) and s >= AP_POP_MIN and d <= _B.NOSE * 100.0 + s * (t_up + DT_MAX)


def ap_wall_steer(fwd, n, steer):
    """Full steer away from a wall of normal n: to the side the heading slides along it (decided by the slightest angle, so it keeps
    turning one way); exactly head-on, to the side it steered (else right)."""
    f = normal(_flat(fwd)); h = normal(_flat(n))
    slide = vsub(f, vmul(h, dot(f, h)))
    c = _cross_z(f, slide)
    if abs(c) < 1e-3: return -1.0 if steer < 0.0 else 1.0
    return 1.0 if c > 0.0 else -1.0


def ap_avoid(t, side, steer):
    """The steer while it turns away from a wall (AvoidT > 0: the side it chose, ap_wall_steer), else its own."""
    return side if t > 0.0 else steer


def ap_avoid_want(t, want):
    """The speed it wants while it turns away from a wall: at most AP_WALL_SPEED."""
    return min(want, AP_WALL_SPEED) if t > 0.0 else want


def ap_stuck(t, s, dist, last, dt):
    """Time it has been stuck: its place farther than 2 x AP_NEAR and it slower than AP_STUCK_SPEED, or its place farther than AP_LOST
    and the distance (last: the tick before) shrinking slower than AP_STUCK_SPEED."""
    closing = (last - dist) / max(dt, KINDA_SMALL_NUMBER)
    stuck = dist > 2.0 * AP_NEAR and (abs(s) < AP_STUCK_SPEED or (dist > AP_LOST and closing < AP_STUCK_SPEED))
    return t + dt if stuck else 0.0


def _ap_need(stuck, dist): return stuck >= AP_STUCK_T or dist >= AP_FAR


def ap_wait(w, stuck, dist, dt): return w + dt if _ap_need(stuck, dist) else 0.0


def ap_catch(stuck, dist, seen, w):
    """It jumps to its place: needed (stuck AP_STUCK_T or AP_FAR away) where it is not seen, or after AP_SEEN_WAIT anyway."""
    return _ap_need(stuck, dist) and ((not seen) or w >= AP_SEEN_WAIT)


def ap_air_t(vz, dh):
    """s of a flight that starts at vz (cm/s up) and lands dh higher (0 if it never gets that high)."""
    q = vz * vz - 2.0 * G * dh
    return (vz + math.sqrt(q)) / G if (q >= 0.0 and vz > 0.0) else 0.0


def ap_trick(r1, r2, vz, dh, popped):
    """The trick of a take-off (r1, r2 random 0 .. 1): with AP_TRICK_P one of kickflip, heelflip, shove-it, grab (by r2), when the flight
    (ap_air_t) holds it after the pop (POP_T) with AP_TRICK_SPARE left; else none."""
    kind = 1 + min(int(math.floor(r2 * 4.0)), 3)
    need = trick_len(kind) + (POP_T if popped else 0.0) + AP_TRICK_SPARE
    return kind if (r1 < AP_TRICK_P and ap_air_t(vz, dh) >= need) else NO_TRICK


def ap_grind_roll(r): return r < AP_GRIND_P


def ap_grind_for(r): return AP_GRIND_MIN + _clamp(r, 0.0, 1.0) * AP_GRIND_SPAN


def ap_bal_steer(b): return _clamp(-b * AP_BAL_GAIN, -1.0, 1.0)


def ap_glance(vel, n):
    """A follower's flight that hits a surface it may not land on (LAND_MAX) glances off it: the part into it is gone, AP_GLANCE_OUT
    away from it instead (the line of the flight starts at the board's middle; its nose must come off the wall before it lands)."""
    into = dot(vel, n)
    return vadd(vsub(vel, vmul(n, into)), vmul(n, AP_GLANCE_OUT)) if into < 0.0 else vel


# ---- play test Dead Ollie 2
def grip(n, nf, nb, fwd, s):
    """cm/s^2 the surface presses the board on: gravity into it (G times the normal's z) plus the centripetal part of the curve along
    the board (front and back axle normals nf, nb WHEELBASE apart: a concave curve, as in a halfpipe, tilts the front one back). The
    same whichever way it rolls."""
    return G * n[2] + s * s * dot(vsub(nb, nf), fwd) / WHEELBASE


def grips(n, nf, nb, fwd, s): return grip(n, nf, nb, fwd, s) >= GRIP_MIN


def lie_kind(up, n):
    """How a loose (or crashing) board meets a surface its flight hits: on its wheels (DS_LandOk), else on a surface at least FLOOR_Z
    level it tips over onto its wheels (its up on the surface's side) or lies upside down, else it glances off."""
    if land_ok(up, n): return LIE_WHEELS
    if n[2] < FLOOR_Z: return LIE_GLANCE
    return LIE_TIP if dot(up, n) >= 0.0 else LIE_FLIP


def lie_up(kind, n): return vmul(n, -1.0) if kind == LIE_FLIP else n


def lie_loc(kind, imp, n): return vadd(imp, vmul(n, DECK_TOP)) if kind == LIE_FLIP else imp


def lie_speed(kind, s):
    """The speed it keeps on the surface: all on its wheels, TIP_KEEP tipping over, none upside down."""
    if kind == LIE_FLIP: return 0.0
    return s * TIP_KEEP if kind == LIE_TIP else s


def mount_up(ok, n):
    """The board's up when she gets on: the ground under it (a line straight down) when that is at least FLOOR_Z level, else level."""
    return n if (ok and n[2] >= FLOOR_Z) else (0.0, 0.0, 1.0)


def on_edge(n, e):
    """The follow sphere's contact is on the edge: its normal has a flat part across the edge (a sphere resting on a flat top past a
    corner has none)."""
    ef = normal(_flat(e)); nf = _flat(n)
    return size(vsub(nf, vmul(ef, dot(nf, ef)))) > OUT_MIN


def _tilt(fwd, up, pitch, roll, dt):
    """Pitch about the board's right (cross(up, fwd); + puts the nose down), then roll about the new heading (+ tips the up to the
    left), TILT_RATE times the inputs (-1 .. 1) times dt; laid square and unit again."""
    right = normal(cross(up, fwd))
    p = pitch * TILT_RATE * dt; r = roll * TILT_RATE * dt
    f1 = _rotate_angle_axis(fwd, p, right); u1 = _rotate_angle_axis(up, p, right)
    u2 = _rotate_angle_axis(u1, r, normal(f1))
    u = normal(u2)
    return normal(vsub(f1, vmul(u, dot(f1, u)))), u


def tilt_fwd(fwd, up, pitch, roll, dt):
    """Air control: the heading after this tick's pitch and roll (W - S: + nose down; A - D: + roll left)."""
    return _tilt(fwd, up, pitch, roll, dt)[0]


def tilt_up(fwd, up, pitch, roll, dt):
    """Air control: the board's up after this tick's pitch and roll."""
    return _tilt(fwd, up, pitch, roll, dt)[1]


def _ap_tilt_err(fwd, up, n):
    """The angles (deg) that bring the board's up onto n: the pitch about its right (+ nose down: the up towards the heading), then
    the roll about the heading (+ tips the up to the left, away from cross(up, fwd)). A surface steeper than a wall (n.z under WALL_COS:
    the line grazed a face, e.g. along a ledge's edge after a grind) is no landing: level ground is aimed at instead."""
    n = n if n[2] >= WALL_COS else (0.0, 0.0, 1.0)
    right = normal(cross(up, fwd)); nf, nu, nr = dot(n, fwd), dot(n, up), dot(n, right)
    return math.degrees(math.atan2(nf, nu)), math.degrees(math.atan2(-nr, math.sqrt(nf * nf + nu * nu)))


def _ap_tilt_in(err, dt): return _clamp(err / (TILT_RATE * max(dt, 0.001)), -1.0, 1.0)


def ap_tilt_p(fwd, up, n, dt):
    """Play test 3: a follower's air control, the pitch input (-1 .. 1, as W - S with Shift): towards the landing surface's normal n,
    at most TILT_RATE, never past it (the error over this tick's TILT_RATE * dt)."""
    return _ap_tilt_in(_ap_tilt_err(fwd, up, n)[0], dt)


def ap_tilt_r(fwd, up, n, dt):
    """Play test 3: a follower's air control, the roll input (-1 .. 1, as A - D with Shift), after the pitch."""
    return _ap_tilt_in(_ap_tilt_err(fwd, up, n)[1], dt)


def corner_ok(i0, e0, i1, e1):
    """An edge Find Edge found where the followed one ended goes on from it (Find Edge's DS_SnapOk has kept its direction within
    60 deg of the travel): its contact lies ahead of the last one along the travel, or at most CORNER_BACK behind it on an edge that
    turns away by more than 5 deg (the corner itself, when the lagging follow sphere had slipped round it). Never back onto the
    same line: that would hold the board at an edge's end."""
    d = dot(vsub(i1, i0), e0)
    return d > 0.0 or (d > -CORNER_BACK and dot(e1, e0) < CORNER_TURN_COS)


F, B_, V, I_ = "float", "bool", "vector", "int"
BP_FUNCS = {
    "DS_Speed": (speed, [("Speed", F), ("Thr", F), ("Brk", F), ("FwdZ", F), ("DT", F), ("Top", F)], F),
    "DS_TurnRate": (turn_rate, [("Speed", F), ("Steer", F)], F),
    "DS_Heading": (heading, [("Fwd", V), ("Up", V), ("Deg", F)], V),
    "DS_Align": (align, [("Up", V), ("N", V), ("DT", F)], V),
    "DS_Air": (air, [("Vel", V), ("DT", F)], V),
    "DS_VertLock": (vert_lock, [("Vel", V), ("Lip", V)], V),
    "DS_VertTurn": (vert_turn, [("Vel", V), ("Lip", V), ("NewLip", V)], V),
    "DS_Along": (along, [("Fwd", V), ("N", V)], V),
    "DS_IsVert": (is_vert, [("Up", V)], B_),
    "DS_LipN": (lip_n, [("Up", V)], V),
    "DS_LandOk": (land_ok, [("Up", V), ("N", V)], B_),
    "DS_CrashKind": (crash_kind, [("Speed", F)], I_),
    "DS_CrashVel": (crash_vel, [("Vel", V)], V),
    "DS_ThrowLift": (throw_lift, [("Hit", B_), ("CeilDz", F), ("HH", F)], F),
    "DS_FallTiltW": (fall_tilt_w, [("T", F)], F),
    "DS_FallHurt": (fall_hurt, [("Kind", I_), ("Speed", F)], F),
    "DS_RagTry": (rag_try, [("T", F), ("PelvisSpeed", F)], B_),
    "DS_RagUp": (rag_up, [("T", F), ("PelvisSpeed", F), ("CanStand", B_)], B_),
    "DS_LandFwd": (land_fwd, [("Fwd", V), ("Up", V), ("N", V)], V),
    # stage 3
    "DS_Charge": (charge, [("C", F), ("Held", B_), ("Ground", B_), ("DT", F)], F),
    "DS_OllieV": (ollie_v, [("C", F)], F),
    "DS_PopVel": (pop_vel, [("Along", V), ("Up", V), ("Speed", F), ("C", F)], V),
    "DS_TrickKind": (trick_kind, [("W", F), ("S", F), ("A", F), ("D", F)], I_),
    "DS_TrickLen": (trick_len, [("Kind", I_)], F),
    "DS_TrickStep": (trick_step, [("Kind", I_), ("T", F), ("Held", B_), ("DT", F)], F),
    "DS_TrickDone": (trick_done, [("Kind", I_), ("T", F)], B_),
    "DS_TrickPhase": (trick_phase, [("Kind", I_), ("T", F)], F),
    "DS_DeckRot": (deck_rot, [("Kind", I_), ("Phase", F), ("PopT", F), ("Flipped", B_)], V),
    "DS_DeckLoc": (deck_loc, [("Kind", I_), ("Phase", F), ("PopT", F)], V),
    "DS_Spin": (spin, [("Fwd", V), ("Up", V), ("Steer", F), ("DT", F)], V),
    "DS_LandYawOk": (land_yaw_ok, [("Fwd", V), ("Vel", V), ("N", V)], B_),
    "DS_HardLand": (hard_land, [("Vel", V), ("N", V)], B_),
    "DS_Crouch": (crouch, [("Speed", F), ("C", F)], F),
    "DS_CrouchLevel": (crouch_level, [("Level", I_), ("C", F)], I_),
    # stage 4
    "DS_ProbeAxis": (probe_axis, [("Fwd", V), ("Up", V)], V),
    "DS_ProbeCenter": (probe_center, [("Pos", V), ("Travel", V)], V),
    "DS_ProbeAt": (probe_at, [("I", I_), ("C", V), ("Ax", V)], V),
    "DS_EdgeNear": (edge_near, [("Imp", V), ("Pos", V), ("Fall", F)], B_),
    "DS_OutDir": (out_dir, [("N", V), ("E", V), ("Keep", V)], V),
    "DS_Crease": (crease, [("Imp", V), ("OkA", B_), ("ZA", F), ("OkB", B_), ("PB", V), ("NB", V), ("At", V)], B_),
    "DS_EdgeDir": (edge_dir, [("NT", V), ("N", V), ("Travel", V)], V),
    "DS_SnapOk": (snap_ok, [("E", V), ("Travel", V)], B_),
    "DS_AheadAt": (ahead_at, [("Imp", V), ("E", V), ("H", V)], V),
    "DS_GoesOn": (goes_on, [("Ok", B_), ("Z", F), ("Imp", V), ("E", V)], B_),
    "DS_GrindUp": (grind_up, [("E", V)], V),
    "DS_GrindKind": (grind_kind, [("Fwd", V), ("E", V)], I_),
    "DS_GrindFwd": (grind_fwd, [("Kind", I_), ("Fwd", V), ("E", V), ("Up", V)], V),
    "DS_GrindSign": (grind_sign, [("Fwd", V), ("E", V)], F),
    "DS_GrindHold": (grind_hold, [("Kind", I_), ("Thin", B_), ("Fwd", V), ("H", V)], I_),
    "DS_GrindLoc": (grind_loc, [("Imp", V), ("Up", V), ("Kind", I_), ("Thin", B_)], V),
    "DS_GrindSpeed": (grind_speed, [("Speed", F), ("EZ", F), ("DT", F)], F),
    "DS_FollowAt": (follow_at, [("C", V), ("I", V), ("H", V), ("E", V), ("DS", F)], V),
    "DS_EdgeFollow": (edge_follow, [("E", V), ("I0", V), ("I1", V), ("DT", F)], V),
    "DS_Balance": (balance, [("B", F), ("T", F), ("Steer", F), ("DT", F), ("Manual", B_)], F),
    "DS_ManualKind": (manual_kind, [("W", F)], I_),
    "DS_HoldRot": (hold_rot, [("Hold", I_), ("Flipped", B_)], V),
    "DS_HoldLoc": (hold_loc, [("Hold", I_)], V),
    # stage 6
    "DS_ApTVel": (ap_tvel, [("Vel", V), ("Last", V), ("Now", V), ("DT", F), ("Seen", B_)], V),
    "DS_ApTH": (ap_th, [("H", F), ("Last", V), ("Now", V), ("DT", F), ("Seen", B_)], F),
    "DS_ApTS": (ap_ts, [("H", F), ("Z", F), ("Vel", V)], F),
    "DS_ApTDir": (ap_tdir, [("Vel", V), ("Yaw", F)], V),
    "DS_ApGoal": (ap_goal, [("TPos", V), ("TDir", V), ("HDir", V), ("Off", V)], V),
    "DS_ApAim": (ap_aim, [("Pos", V), ("Goal", V), ("TDir", V), ("TSpeed", F)], V),
    "DS_ApSteer": (ap_steer, [("Fwd", V), ("Up", V), ("Pos", V), ("Aim", V), ("M", F)], F),
    "DS_ApWant": (ap_want, [("Pos", V), ("Goal", V), ("Fwd", V), ("TSpeed", F), ("Top", F)], F),
    "DS_ApThr": (ap_thr, [("Speed", F), ("Want", F), ("Up", V)], F),
    "DS_ApBrk": (ap_brk, [("Speed", F), ("Want", F), ("Up", V)], F),
    "DS_ApSee": (ap_see, [("Speed", F)], F),
    "DS_ApLow": (ap_low, [("H", F)], B_),
    "DS_ApPop": (ap_pop, [("D", F), ("Speed", F), ("H", F)], B_),
    "DS_ApWallSteer": (ap_wall_steer, [("Fwd", V), ("N", V), ("Steer", F)], F),
    "DS_ApAvoid": (ap_avoid, [("T", F), ("Side", F), ("Steer", F)], F),
    "DS_ApAvoidWant": (ap_avoid_want, [("T", F), ("Want", F)], F),
    "DS_ApStuck": (ap_stuck, [("T", F), ("Speed", F), ("Dist", F), ("Last", F), ("DT", F)], F),
    "DS_ApWait": (ap_wait, [("W", F), ("Stuck", F), ("Dist", F), ("DT", F)], F),
    "DS_ApCatch": (ap_catch, [("Stuck", F), ("Dist", F), ("Seen", B_), ("W", F)], B_),
    "DS_ApAirT": (ap_air_t, [("VZ", F), ("DH", F)], F),
    "DS_ApTrick": (ap_trick, [("R1", F), ("R2", F), ("VZ", F), ("DH", F), ("Popped", B_)], I_),
    "DS_ApGrindRoll": (ap_grind_roll, [("R", F)], B_),
    "DS_ApGrindFor": (ap_grind_for, [("R", F)], F),
    "DS_ApBalSteer": (ap_bal_steer, [("B", F)], F),
    "DS_ApGlance": (ap_glance, [("Vel", V), ("N", V)], V),
    # stage 7
    "DS_ApSlowT": (ap_slow_t, [("T", F), ("Vel", V), ("DT", F)], F),
    "DS_ApCourse": (ap_course, [("Prev", V), ("Vel", V), ("Yaw", F), ("SlowT", F)], V),
    "DS_ApRevT": (ap_rev_t, [("T", F), ("HDir", V), ("TDir", V), ("DT", F)], F),
    "DS_ApHDir": (ap_hdir, [("HDir", V), ("TDir", V), ("RevT", F)], V),
    # play test Dead Ollie 2
    "DS_Grip": (grip, [("N", V), ("NF", V), ("NB", V), ("Fwd", V), ("Speed", F)], F),
    "DS_Grips": (grips, [("N", V), ("NF", V), ("NB", V), ("Fwd", V), ("Speed", F)], B_),
    "DS_LieKind": (lie_kind, [("Up", V), ("N", V)], I_),
    "DS_LieUp": (lie_up, [("Kind", I_), ("N", V)], V),
    "DS_LieLoc": (lie_loc, [("Kind", I_), ("Imp", V), ("N", V)], V),
    "DS_LieSpeed": (lie_speed, [("Kind", I_), ("Speed", F)], F),
    "DS_MountUp": (mount_up, [("Ok", B_), ("N", V)], V),
    "DS_OnEdge": (on_edge, [("N", V), ("E", V)], B_),
    "DS_TiltFwd": (tilt_fwd, [("Fwd", V), ("Up", V), ("Pitch", F), ("Roll", F), ("DT", F)], V),
    "DS_TiltUp": (tilt_up, [("Fwd", V), ("Up", V), ("Pitch", F), ("Roll", F), ("DT", F)], V),
    # play test 3: a follower's air control
    "DS_ApTiltP": (ap_tilt_p, [("Fwd", V), ("Up", V), ("N", V), ("DT", F)], F),
    "DS_ApTiltR": (ap_tilt_r, [("Fwd", V), ("Up", V), ("N", V), ("DT", F)], F),
    "DS_CornerOk": (corner_ok, [("I0", V), ("E0", V), ("I1", V), ("E1", V)], B_),
}
UNIT_FUNCS = ("DS_Heading", "DS_Align", "DS_Along", "DS_LipN", "DS_LandFwd", "DS_Spin", "DS_ProbeAxis", "DS_OutDir", "DS_EdgeDir",
              "DS_GrindUp", "DS_GrindFwd", "DS_EdgeFollow", "DS_ApTDir", "DS_ApCourse", "DS_ApHDir", "DS_LieUp", "DS_MountUp", "DS_TiltFwd", "DS_TiltUp")     # unit vectors: compared tighter in the kit test


def kit_cases():
    """(function, args in parameter order, expected) for scripts/test_ride_kit.py: every branch of every function."""
    out = []
    add = lambda fn, *a: out.append((fn, a, BP_FUNCS[fn][0](*a)))
    ups = [(0.0, 0.0, 1.0), (-1.0, 0.0, 0.0), normal((0.3, 0.0, 0.95)), normal((0.0, -0.2, 0.3))]
    ns = [(0.0, 0.0, 1.0), (-1.0, 0.0, 0.0), normal((0.2, 0.1, 0.97)), (0.0, 0.0, 1.0000001)]
    for dt in (1.0 / 144.0, 1.0 / 60.0, 1.0 / 30.0, DT_MAX):
        for s in (-300.0, 0.0, 0.5, 300.0, 999.0, 1000.0, 1400.0, 1799.0, 1800.0, 2400.0):
            for thr in (0.0, 1.0):
                for brk in (0.0, 1.0):
                    for fz in (-0.7, 0.0, 0.5, 1.0):
                        for top in (600.0, 1000.0, PUSH_TOP, 2500.0): add("DS_Speed", s, thr, brk, fz, dt, top)
        for u in ups:
            for n in ns: add("DS_Align", u, n, dt)
        for v in ((0.0, 0.0, 0.0), (600.0, 0.0, 0.0), (0.0, 0.0, 800.0)): add("DS_Air", v, dt)
    for s in (-900.0, 0.0, 400.0, 1500.0, 1800.0, 3000.0):
        for st in (-1.0, 0.0, 0.5, 1.0): add("DS_TurnRate", s, st)
    for f, u in (((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)), ((0.0, 0.0, 1.0), (-1.0, 0.0, 0.0)), (normal((1.0, 0.0, 0.3)), normal((-0.3, 0.0, 1.0)))):
        for d in (-90.0, -2.5, 0.0, 1.0, 45.0): add("DS_Heading", f, u, d)
    for v in ((0.0, 0.0, 500.0), (35.0, 4.0, 500.0), (-10.0, 0.0, -300.0)):
        for lip in ((-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), normal((0.6, 0.8, 0.0))): add("DS_VertLock", v, lip)
        for lip, nl in (((-1.0, 0.0, 0.0), (-1.0, 0.0, 0.0)), ((-1.0, 0.0, 0.0), normal((-0.98, 0.2, 0.0))),
                        (normal((0.6, 0.8, 0.0)), normal((0.5, 0.866, 0.0))), ((0.0, 1.0, 0.0), (0.2, 0.98, 0.0))):
            add("DS_VertTurn", v, lip, nl)
    for u in ups + [(-0.9, 0.0, 0.34), (-0.9, 0.0, 0.36)]:
        add("DS_IsVert", u); add("DS_LipN", u)
        for n in ns + [(0.0, math.sin(math.radians(34.0)), math.cos(math.radians(34.0))), (0.0, math.sin(math.radians(36.0)), math.cos(math.radians(36.0)))]:
            add("DS_LandOk", u, n)
    for f in ((1.0, 0.0, 0.2), (-1.0, 0.0, 0.0), (0.0, 0.0, 1.0), normal((0.0, 1.0, 1.0))):
        for u in ((0.0, 0.0, 1.0), (-1.0, 0.0, 0.0)):
            for n in ((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), normal((-0.97, 0.0, 0.24))): add("DS_LandFwd", f, u, n)
        for n in ns: add("DS_Along", f, n)
    for sp in (-700.0, -300.0, 0.0, 249.0, 250.0, 599.0, 600.0, 1200.0): add("DS_CrashKind", sp)
    for v in ((0.0, 0.0, 0.0), (600.0, 0.0, -300.0), (-200.0, 150.0, 40.0)): add("DS_CrashVel", v)
    for hit in (False, True):
        for dz in (0.0, 5.0, 60.0, 185.0, 500.0): add("DS_ThrowLift", hit, dz, 88.0)
    for t in (-1.0, 0.0, 0.1, 0.2, 0.3, 0.4, 1.0, 1.26, 1.4, 1.6, 1.67, 2.0): add("DS_FallTiltW", t)
    for k in (0, 1, 2):
        for sp in (-2400.0, 0.0, 300.0, HARD_FALL, 900.0, 1200.0, PUSH_TOP, 2400.0): add("DS_FallHurt", k, sp)
    for t in (0.0, RAG_MIN - 0.01, RAG_MIN, 3.0, RAG_MAX - 0.01, RAG_MAX, 9.0):
        for ps in (0.0, RAG_REST - 1.0, RAG_REST, 300.0):
            add("DS_RagTry", t, ps)
            for cs in (False, True): add("DS_RagUp", t, ps, cs)
    # stage 3
    for c in (0.0, 0.2, CHARGE_FULL, 0.7):
        add("DS_OllieV", c)
        for held in (False, True):
            for ground in (False, True):
                for dt in (1.0 / 144.0, 1.0 / 30.0, DT_MAX): add("DS_Charge", c, held, ground, dt)
        for al, u in (((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)), (normal((1.0, 0.0, 0.4)), normal((-0.4, 0.0, 1.0))), ((0.0, 0.0, 1.0), (-1.0, 0.0, 0.0))):
            for sp in (-300.0, 0.0, 650.0): add("DS_PopVel", al, u, sp, c)
    for w in (0.0, 1.0):
        for s_ in (0.0, 1.0):
            for a in (0.0, 1.0):
                for d in (0.0, 1.0): add("DS_TrickKind", w, s_, a, d)
    for k in range(-1, 6):
        add("DS_TrickLen", k)
        for t in (0.0, 0.1, GRAB_IN, 0.3, FLIP_T, 0.55):
            add("DS_TrickDone", k, t); add("DS_TrickPhase", k, t)
            for held in (False, True):
                for dt in (1.0 / 144.0, DT_MAX): add("DS_TrickStep", k, t, held, dt)
        for ph in (-0.1, 0.0, 0.3, CATCH * 0.5, 0.74, 0.8, 1.0, 1.2):
            for pt in (0.0, 0.1, POP_T * 0.5, POP_T, 1.0):
                add("DS_DeckLoc", k, ph, pt)
                for fl in (False, True): add("DS_DeckRot", k, ph, pt, fl)
    # 0.2.0: the Christ Air's way in (reach, grab, out), held, back; held past CHRIST_IN
    for ph in (0.1, 0.2, 0.25, 0.4, 0.5, 0.6, 0.9):
        add("DS_DeckLoc", CHRIST, ph, POP_T); add("DS_DeckLoc", CHRIST, ph, 0.0)
        for fl in (False, True): add("DS_DeckRot", CHRIST, ph, POP_T, fl)
    for t in (CHRIST_IN - 0.01, CHRIST_IN, CHRIST_IN + 0.01):
        for held in (False, True): add("DS_TrickStep", CHRIST, t, held, 1.0 / 60.0)
    for f, u in (((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)), (normal((1.0, 0.0, 0.3)), normal((-0.3, 0.0, 1.0)))):
        for st in (-1.0, 0.0, 1.0):
            for dt in (1.0 / 144.0, 1.0 / 30.0, DT_MAX): add("DS_Spin", f, u, st, dt)
    yaw = lambda deg, sp: (sp * math.cos(math.radians(deg)), sp * math.sin(math.radians(deg)), -350.0)
    for f in ((1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)):
        for v in (yaw(0.0, 600.0), yaw(34.0, 600.0), yaw(36.0, 600.0), yaw(146.0, 600.0), yaw(90.0, 600.0), yaw(90.0, 99.0), (0.0, 0.0, -600.0)):
            for n in ((0.0, 0.0, 1.0), normal((0.3, 0.0, 1.0))): add("DS_LandYawOk", f, v, n)
    for v in ((0.0, 0.0, -549.0), (0.0, 0.0, -551.0), (800.0, 0.0, -300.0), (0.0, 0.0, 200.0)):
        for n in ((0.0, 0.0, 1.0), normal((-0.6, 0.0, 0.8))): add("DS_HardLand", v, n)
    for sp in (-1500.0, -800.0, 0.0, 1199.0, 1500.0, 1800.0, 2400.0):
        for c in (0.0, 0.1, 0.25, CHARGE_FULL, 0.8): add("DS_Crouch", sp, c)
    for lv in (0, 1, 2):
        for c in (0.0, 0.2, 0.25, 0.34, 0.36, 0.5, 0.64, 0.66, 0.75, 0.86, 1.0, 1.3): add("DS_CrouchLevel", lv, c)
    # stage 4
    s2 = math.sqrt(0.5)
    flats = [(1.0, 0.0, 0.0), normal((0.6, -0.8, 0.3)), (0.0, 0.0, 1.0), normal((0.1, 0.05, 0.99))]
    for f in flats:
        for u in ((0.0, 0.0, 1.0), (-1.0, 0.0, 0.0), normal((0.0, 0.3, 1.0))): add("DS_ProbeAxis", f, u)
    for p in ((0.0, 0.0, 0.0), (1200.0, -300.0, 55.0)):
        for tv in ((0.0, 0.0, 0.0), (600.0, 0.0, -200.0), (-300.0, 400.0, 0.0), (2000.0, 0.0, 0.0), (0.0, 0.0, 500.0)): add("DS_ProbeCenter", p, tv)
    for i in range(PROBE_N * PROBE_N):
        for c, ax in (((0.0, 0.0, 0.0), (1.0, 0.0, 0.0)), ((100.0, -50.0, 20.0), (s2, s2, 0.0))): add("DS_ProbeAt", i, c, ax)
    for dz in (-60.0, -21.0, -19.0, 0.0, 21.0, 23.0):
        for fall in (-5.0, 0.0, 3.0): add("DS_EdgeNear", (10.0, 5.0, 40.0 + dz), (0.0, 0.0, 40.0), fall)
    for n in ((0.0, 0.0, 1.0), normal((0.05, 0.0, 1.0)), normal((0.5, 0.0, 0.86)), normal((-0.3, 0.7, 0.2)), (0.0, 1.0, 0.0), normal((0.9, 0.05, 0.3))):
        for e in ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), normal((0.6, 0.0, -0.3))): add("DS_OutDir", n, e, (0.0, -1.0, 0.0))
    imp = (0.0, 0.0, 50.0); at = (0.0, 10.0, 80.0)
    for ok_a, z_a in ((False, 0.0), (True, 0.0), (True, 46.0), (True, 44.0), (True, 49.0)):
        for ok_b, pb, nb in ((False, imp, (0.0, 0.0, 1.0)), (True, (0.0, -1.0, 50.0), (0.0, 0.0, 1.0)), (True, (0.0, -1.0, 50.0), normal((0.0, 0.45, 1.0))),
                             (True, (0.0, -1.0, 50.0), normal((0.0, -0.45, 1.0))), (True, (0.0, -1.0, 50.0), normal((0.0, 1.0, 0.5)))):
            add("DS_Crease", imp, ok_a, z_a, ok_b, pb, nb, at)
    ns = [normal((0.0, 0.6, 0.8)), normal((0.0, -0.7, 0.7)), normal((0.2, 0.6, 0.77)), (0.0, 0.0, 1.0)]
    for nt in ((0.0, 0.0, 1.0), normal((0.4, 0.0, 0.92)), normal((0.0, 0.58, 0.81))):
        for n in ns:
            for tv in ((600.0, 0.0, 0.0), (-500.0, 100.0, -200.0)): add("DS_EdgeDir", nt, n, tv)
    for e in ((1.0, 0.0, 0.0), normal((1.0, 0.0, -0.45)), normal((s2, -s2, 0.0))):
        add("DS_GrindUp", e)
        for tv in ((600.0, 0.0, 0.0), (90.0, 0.0, 0.0), (300.0, 500.0, 0.0), (300.0, 600.0, 0.0), (-400.0, 0.0, 0.0), (400.0, 0.0, -600.0)):
            add("DS_SnapOk", e, tv)
        for h in ((0.0, -1.0, 0.0), normal((-0.6, -0.8, 0.0))):
            add("DS_AheadAt", (10.0, 0.0, 50.0), e, h)
            for ok, z in ((False, 50.0), (True, 50.0), (True, 54.9), (True, 45.4), (True, 55.1), (True, 44.9), (True, 0.0), (True, 45.5)):
                add("DS_GoesOn", ok, z, (10.0, 0.0, 50.0), e)
        for f in ((1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), normal((1.0, 0.9, 0.0)), normal((1.0, 1.1, 0.0)), (0.0, 0.0, 1.0), normal((0.2, -1.0, 0.1))):
            add("DS_GrindKind", f, e); add("DS_GrindSign", f, e)
            u = grind_up(e)
            for k in (FIFTY, SLIDE):
                add("DS_GrindFwd", k, f, e, u)
                for thin in (False, True):
                    for h in ((0.0, 1.0, 0.0), (0.0, -1.0, 0.0)): add("DS_GrindHold", k, thin, f, h)
    for k in (FIFTY, SLIDE):
        for thin in (False, True):
            for u in ((0.0, 0.0, 1.0), normal((0.0, 0.4, 1.0))): add("DS_GrindLoc", (100.0, 20.0, 50.0), u, k, thin)
    for dt in (1.0 / 144.0, 1.0 / 30.0, DT_MAX):
        for s_ in (0.0, 30.0, 500.0):
            for ez in (-0.4, 0.0, 0.4): add("DS_GrindSpeed", s_, ez, dt)
        for b in (-0.9, -0.08, 0.0, 0.08, 0.5, 0.99):
            for t in (0.0, 1.0, 10.0):
                for st in (-1.0, 0.0, 1.0):
                    for man in (False, True): add("DS_Balance", b, t, st, dt, man)
        for e, i0, i1 in (((1.0, 0.0, 0.0), (0.0, 0.0, 50.0), (5.0, 0.5, 50.0)), ((1.0, 0.0, 0.0), (0.0, 0.0, 50.0), (0.1, 0.1, 50.0)),
                          ((1.0, 0.0, 0.0), (0.0, 0.0, 50.0), (-5.0, 1.0, 48.0)), (normal((1.0, 0.0, -0.4)), (0.0, 0.0, 50.0), (6.0, 0.0, 47.0))):
            add("DS_EdgeFollow", e, i0, i1, dt)
    for c, i, h, e in (((0.0, 2.5, 50.0), (0.0, 0.0, 50.0), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0)),
                       ((30.0, 7.0, 51.0), (25.0, 0.0, 50.0), (0.0, 1.0, 0.0), normal((1.0, 0.0, -0.4))),
                       ((0.0, -4.0, 50.0), (-2.0, 0.0, 50.0), (0.0, -1.0, 0.0), normal((1.0, 0.2, 0.0)))):
        for ds in (0.0, 3.5, 20.0): add("DS_FollowAt", c, i, h, e, ds)
    for w in (0.0, 1.0): add("DS_ManualKind", w)
    for hold in range(-1, 6):
        add("DS_HoldLoc", hold)
        for fl in (False, True): add("DS_HoldRot", hold, fl)
    # stage 6
    for dt in (1.0 / 144.0, 1.0 / 30.0, DT_MAX):
        for vel in ((0.0, 0.0, 0.0), (500.0, -100.0, 0.0)):
            for now in ((0.0, 0.0, 0.0), (8.0, 1.0, 0.5), (5000.0, 0.0, 0.0)):
                for seen in (False, True): add("DS_ApTVel", vel, (0.0, 0.0, 0.0), now, dt, seen)
        for h in (0.0, 300.0, 900.0):
            for now in ((0.0, 0.0, 0.0), (8.0, 1.0, 0.5), (5000.0, 0.0, 300.0), (3.0, 0.0, -4.0)):
                for seen in (False, True): add("DS_ApTH", h, (0.0, 0.0, 10.0), now, dt, seen)
        for t in (0.0, 1.0, 2.99):
            for sp in (0.0, 49.0, 51.0, -40.0, 600.0):
                for dist in (100.0, 301.0, 1400.0, 1600.0, 5000.0):
                    for closing in (-100.0, 0.0, 49.0, 51.0, 300.0): add("DS_ApStuck", t, sp, dist, dist + closing * dt, dt)
        for w in (0.0, 3.0):
            for st_ in (0.0, 2.99, 3.0):
                for dist in (100.0, 3999.0, 4000.0): add("DS_ApWait", w, st_, dist, dt)
    for vel in ((0.0, 0.0, 0.0), (100.0, 100.0, 0.0), (149.0, 0.0, 900.0), (0.0, -600.0, 30.0), (-300.0, 400.0, 0.0)):
        for yaw in (0.0, 90.0, -135.0): add("DS_ApTDir", vel, yaw)
    dirs = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (s2, -s2, 0.0)]
    for tdir in dirs:
        for off in ((-300.0, 300.0, 0.0), (-600.0, -600.0, 0.0), (0.0, 0.0, 50.0)):
            for hd in (tdir, vmul(tdir, -1.0), (0.0, 1.0, 0.0)): add("DS_ApGoal", (100.0, -200.0, 30.0), tdir, hd, off)
        for pos in ((0.0, 0.0, 0.0), (1400.0, 0.0, 0.0), (1600.0, 0.0, 0.0), (-500.0, 300.0, 10.0)):
            for ts in (0.0, 49.0, 51.0, 600.0): add("DS_ApAim", pos, (0.0, 0.0, 0.0), tdir, ts)
    for h in (0.0, 100.0, 767.0):
        for z in (-50.0, 0.0, 200.0, 900.0):
            for vel in ((0.0, 0.0, 0.0), (600.0, -300.0, 900.0), (0.0, 0.0, -700.0)): add("DS_ApTS", h, z, vel)
    for f in ((1.0, 0.0, 0.0), normal((1.0, 1.0, 0.3)), (0.0, 0.0, 1.0)):
        for up in ((0.0, 0.0, 1.0), normal((0.0, 1.0, 1.05)), normal((0.0, 1.0, 0.9))):
            for aim in ((500.0, 0.0, 0.0), (500.0, 100.0, 0.0), (0.0, 500.0, 0.0), (-500.0, -1.0, 0.0), (0.0, 0.0, 0.0), (300.0, -300.0, 50.0)):
                for m in (1.0, 1.5, 3.0): add("DS_ApSteer", f, up, (0.0, 0.0, 0.0), aim, m)
        for goal in ((0.0, 0.0, 0.0), (100.0, 0.0, 0.0), (149.0, 0.0, 0.0), (-100.0, 50.0, 0.0), (3000.0, 200.0, 0.0), (-3000.0, 0.0, 0.0)):
            for ts in (0.0, 49.0, 600.0, 1700.0, 1800.0):
                for top in (600.0, PUSH_TOP, 2500.0): add("DS_ApWant", (0.0, 0.0, 0.0), goal, f, ts, top)
    for sp in (0.0, 400.0, 569.0, 571.0, 640.0, 700.0, 900.0, 1800.0):
        add("DS_ApSee", sp); add("DS_ApSee", -sp)
        for up in ((0.0, 0.0, 1.0), normal((0.0, 1.0, 0.9))): add("DS_ApThr", sp, 600.0, up); add("DS_ApBrk", sp, 600.0, up)
    for h in (-5.0, 0.0, 20.0, 44.9, 45.0, 45.1, 80.0):
        add("DS_ApLow", h)
        for sp in (0.0, 249.0, 250.0, 600.0, 900.0, 1800.0):
            for d in (0.0, 50.0, 120.0, 200.0, 400.0): add("DS_ApPop", d, sp, h)
    for f in ((1.0, 0.0, 0.0), normal((1.0, 0.3, 0.0)), normal((1.0, -0.3, 0.0))):
        for n in ((-1.0, 0.0, 0.0), normal((-1.0, 0.5, 0.0)), normal((-1.0, -0.5, 0.2)), (0.0, 1.0, 0.0)):
            for st_ in (-0.5, 0.0, 0.5): add("DS_ApWallSteer", f, n, st_)
    for t in (-0.1, 0.0, 0.3):
        for side in (-1.0, 1.0):
            for st_ in (-0.4, 0.7): add("DS_ApAvoid", t, side, st_)
        for w in (0.0, 150.0, 900.0): add("DS_ApAvoidWant", t, w)
    for st_ in (0.0, 2.99, 3.0):
        for dist in (100.0, 3999.0, 4000.0):
            for seen in (False, True):
                for w in (0.0, 3.99, 4.0): add("DS_ApCatch", st_, dist, seen, w)
    for vz in (-100.0, 0.0, 200.0, ollie_v(CHARGE_FULL), 900.0):
        for dh in (-100.0, 0.0, 40.0, 70.0):
            add("DS_ApAirT", vz, dh)
            for r1 in (0.0, 0.29, 0.31):
                for r2 in (0.0, 0.3, 0.6, 0.99, 1.0):
                    for pp in (False, True): add("DS_ApTrick", r1, r2, vz, dh, pp)
    for r in (0.0, 0.19, 0.2, 0.5, 1.0, 1.2): add("DS_ApGrindRoll", r); add("DS_ApGrindFor", r)
    for b in (-0.9, -0.1, 0.0, 0.05, 0.2): add("DS_ApBalSteer", b)
    for v in ((600.0, 0.0, -300.0), (0.0, 0.0, 200.0), (-400.0, 100.0, 0.0)):
        for n in ((0.0, 0.0, 1.0), (-1.0, 0.0, 0.0), normal((-0.6, 0.0, 0.8))): add("DS_ApGlance", v, n)
    # stage 7
    for dt in (1.0 / 144.0, 1.0 / 30.0, DT_MAX):
        for t in (0.0, 0.3, 3.99):
            for vel in ((0.0, 0.0, 0.0), (149.0, 0.0, 500.0), (151.0, 0.0, 0.0), (-300.0, 400.0, 0.0)): add("DS_ApSlowT", t, vel, dt)
            for hd in ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0)):
                for td in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), normal((-0.49, 0.87, 0.0)), normal((-0.51, 0.86, 0.0)), (-1.0, 0.0, 0.0)):
                    add("DS_ApRevT", t, hd, td, dt)
    for prev in ((0.0, 0.0, 0.0), (0.0, 1.0, 0.0)):
        for vel in ((0.0, 0.0, 0.0), (600.0, 0.0, 0.0), (-100.0, 50.0, 0.0)):
            for slow in (0.0, 0.01, 1.49, 1.5, 2.0): add("DS_ApCourse", prev, vel, 90.0, slow)
    for hd in ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0)):
        for td in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), normal((-0.49, 0.87, 0.0)), normal((-0.51, 0.86, 0.0)), (-1.0, 0.0, 0.0)):
            for rt in (0.0, 1.0, 3.99, 4.0): add("DS_ApHDir", hd, td, rt)
    # play test Dead Ollie 2
    tilt = lambda deg: (-math.sin(math.radians(deg)), 0.0, math.cos(math.radians(deg)))
    for n, nf, nb in (((0.0, 0.0, 1.0), (0.0, 0.0, 1.0), (0.0, 0.0, 1.0)), ((-1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (-1.0, 0.0, 0.0)),
                      (tilt(80.0), tilt(84.0), tilt(76.0)), ((0.0, -1.0, 0.0), normal((0.3, -1.0, 0.0)), normal((-0.3, -1.0, 0.0))),
                      (tilt(75.0), tilt(75.0), tilt(75.0)), (tilt(76.0), tilt(76.0), tilt(76.0))):
        for f in ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (-1.0, 0.0, 0.0)):
            for sp in (-600.0, 0.0, 120.0, 900.0): add("DS_Grip", n, nf, nb, f, sp); add("DS_Grips", n, nf, nb, f, sp)
    for u in ups + [(0.0, 0.0, -1.0), normal((1.0, 0.0, 0.01)), normal((1.0, 0.0, -0.01))]:
        for n in ns + [(0.0, math.sin(math.radians(52.0)), math.cos(math.radians(52.0))), (0.0, math.sin(math.radians(54.0)), math.cos(math.radians(54.0)))]:
            add("DS_LieKind", u, n)
    for k in range(-1, 5):
        for n in ((0.0, 0.0, 1.0), normal((0.3, 0.0, 0.9))):
            add("DS_LieUp", k, n); add("DS_LieLoc", k, (120.0, -40.0, 15.0), n)
        for sp in (-300.0, 0.0, 450.0): add("DS_LieSpeed", k, sp)
    for ok in (False, True):
        for n in ((0.0, 0.0, 1.0), normal((0.3, 0.0, 0.9)), (0.0, math.sin(math.radians(52.0)), math.cos(math.radians(52.0))),
                  (0.0, math.sin(math.radians(54.0)), math.cos(math.radians(54.0))), (-1.0, 0.0, 0.0)): add("DS_MountUp", ok, n)
    for e in ((1.0, 0.0, 0.0), normal((1.0, 1.0, 0.3)), (0.0, 0.0, 1.0)):
        for n in ((0.0, 0.0, 1.0), normal((0.0, 0.25, 0.97)), normal((0.0, 0.07, 1.0)), normal((0.0, 0.09, 1.0)), normal((1.0, 0.0, 0.5)), (0.0, -1.0, 0.0)):
            add("DS_OnEdge", n, e)
    for f, u in (((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)), (normal((1.0, 0.0, 0.8)), normal((-0.8, 0.0, 1.0))), (normal((0.3, 1.0, 0.0)), normal((0.0, 0.2, 1.0)))):
        for pr in ((0.0, 0.0), (1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0), (1.0, -1.0)):
            for dt in (1.0 / 144.0, 1.0 / 30.0, DT_MAX):
                add("DS_TiltFwd", f, u, pr[0], pr[1], dt); add("DS_TiltUp", f, u, pr[0], pr[1], dt)
    # play test 3: the follower's air control (flat ground, a 40 deg kicker's board, a vert wall's board on its side, upside down)
    for f, u in (((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)), (normal((1.0, 0.0, 0.84)), normal((-0.84, 0.0, 1.0))), ((0.0, 0.0, 1.0), (0.0, -1.0, 0.0)),
                 ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)), ((1.0, 0.0, 0.0), normal((0.0, 0.01, -1.0))), (normal((0.3, 1.0, 0.0)), normal((0.0, 0.2, 1.0)))):
        for n in ((0.0, 0.0, 1.0), normal((0.5, 0.0, 0.87)), normal((0.0, -0.6, 0.8)), (0.0, -1.0, 0.0), normal((0.0, 0.86, 0.51)),
                  normal((0.0, 0.87, 0.49))):
            for dt in (1.0 / 144.0, 1.0 / 30.0, DT_MAX, 0.0):
                add("DS_ApTiltP", f, u, n, dt); add("DS_ApTiltR", f, u, n, dt)
    for i1 in ((0.0, 0.0, 0.0), (5.0, 3.0, 0.0), (-1.0, 9.0, 2.0), (0.01, 0.0, 0.0), (-4.0, 1.0, 0.0), (-6.0, 1.0, 0.0)):
        for e0 in ((1.0, 0.0, 0.0), normal((-1.0, 1.0, 0.0))):
            for e1 in ((1.0, 0.0, 0.0), normal((1.0, 0.07, 0.0)), normal((1.0, 0.1, 0.0)), normal((1.0, 1.0, 0.0))):
                add("DS_CornerOk", (0.0, 0.0, 0.0), e0, i1, e1)
    return out
