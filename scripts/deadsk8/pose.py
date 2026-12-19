"""Stage 1: the rider's clips in the one animation A_DS_Ride and the pure functions that pick a time in it. A_DS_Ride is a table:
one block per shoe (SHOE_RATIOS x SHOE_LIFTS, the game's heel ratio and sole lift), every block holds the clips of CLIPS one after
the other. Held clips have 2 equal frames (a time inside never blends into a neighbour); a sweep (Lean) runs from its first to its
last frame over the phase 0..1 (the engine interpolates between frames, so the lean is stepless); a cycle (Push) loops; a once clip
(Mount, Dismount) plays through once. The board's Blueprint holds the montage at play rate 0 and sets its position every tick
(Montage_SetPosition), like an earlier map's boat tiller. The falls are separate animations A_DS_Stumble and A_DS_Fall without heel curves: she is
already off the board then, and the game handles her heels itself. Plain Python 3.7 (Blender, the editor and the generators read it)."""
import math
from . import ride as _R

FPS = 30
SHOE_RATIOS = (0.0, 0.5, 1.0)          # the game's "Heels Height Ratio" 0..1 (1 = the highest heel the game's anims are made for)
SHOE_LIFTS = (0.0, 4.0, 8.0, 12.0)     # the game's "Heel Height" (sole thickness) in cm
LAND_T = 9.0 / FPS                     # s of the landing clip ...
HARD_T = 15.0 / FPS                    # ... and of the hard landing


BAL_FRAMES = 11                        # stage 4: the balance poses sweep -1 (heel side) .. 1 (toe side) over these frames


def _n(secs): return int(round(secs * FPS)) + 1     # frames of a once clip that lasts secs (the last frame at secs)


# (name, frames, kind): kind "sweep" = phase 0..1 over the frames, "cycle" = looping, "hold" = 2 equal frames, "once" = plays once.
# Stage 3: the lean three times (crouch 0, 0.5, 1: ride.crouch_level), the pop, the air pose, the tricks (as long as ride's tricks:
# phase = time / length) and the landings.
CLIPS = [("Lean", 21, "sweep"), ("LeanMid", 21, "sweep"), ("LeanLow", 21, "sweep"), ("Push", 24, "cycle"), ("Brake", 2, "hold"),
         ("Mount", 12, "once"), ("Dismount", 12, "once"), ("Pop", _n(_R.POP_T), "once"), ("Air", 2, "hold"),
         ("Kickflip", _n(_R.FLIP_T), "once"), ("Heelflip", _n(_R.FLIP_T), "once"), ("Shove", _n(_R.SHOVE_T), "once"),
         ("Grab", _n(_R.GRAB_IN + _R.GRAB_OUT), "once"), ("Land", _n(LAND_T), "once"), ("HardLand", _n(HARD_T), "once"),
         ("Fifty", BAL_FRAMES, "sweep"), ("Slide", BAL_FRAMES, "sweep"), ("SlideNose", BAL_FRAMES, "sweep"), ("SlideTail", BAL_FRAMES, "sweep"),
         ("Manual", BAL_FRAMES, "sweep"), ("NoseManual", BAL_FRAMES, "sweep"),
         ("Christ", _n(_R.CHRIST_IN + _R.CHRIST_OUT), "once")]      # 0.2.0: the Christ Air (held at its middle frame like the grab)
LEAN_CLIPS = ("Lean", "LeanMid", "LeanLow")          # one after the other: crouch level i starts at clip_start("Lean") + i * 21
TRICK_CLIPS = {_R.KICKFLIP: "Kickflip", _R.HEELFLIP: "Heelflip", _R.SHOVE_IT: "Shove", _R.GRAB: "Grab", _R.CHRIST: "Christ"}
# stage 4: the clip of a grind (kind, held pose of the model) or a manual (held pose); phase = bal_phase(balance)
HOLD_CLIPS = {_R.HOLD_MANUAL: "Manual", _R.HOLD_NOSE: "NoseManual", _R.HOLD_SLIDE_NOSE: "SlideNose", _R.HOLD_SLIDE_TAIL: "SlideTail"}
GRIND_CLIPS = {_R.FIFTY: "Fifty", _R.SLIDE: "Slide"}       # a boardslide with a held (tipped) pose takes HOLD_CLIPS
BLOCK = sum(n for _, n, _ in CLIPS)    # frames per shoe
SHOES = len(SHOE_RATIOS) * len(SHOE_LIFTS)
TOTAL = BLOCK * SHOES
FALLS = [("Stumble", 18), ("Fall", 60)]   # own animations A_DS_Stumble, A_DS_Fall (frames at FPS), no heel table: played whole on her
HARD_FALL_HOLD = 60 / 30.0             # s her move input stays off after a hard fall (the length of A_DS_Fall: lies, gets up)
LEAN_RATE = 6.0                        # FInterpTo speed of the shown lean towards the steer input
PUSH_S = 0.8                           # s per push stroke (the Push clip's length at FPS)
SMALL_NUMBER = 1e-8


def clip_start(name):
    s = 0
    for n, f, _ in CLIPS:
        if n == name: return s
        s += f
    raise KeyError(name)


def clip_frames(name): return [f for n, f, _ in CLIPS if n == name][0]


def _round(v): return math.floor(v + 0.5)          # the engine's Round for v >= 0 (half up), not Python's banker's round


def shoe(ratio, lift):
    """Index of the nearest shoe block for the game's heel ratio (0..1) and sole lift (cm)."""
    r = min(max(_round(ratio / 0.5), 0), len(SHOE_RATIOS) - 1)
    l = min(max(_round(lift / 4.0), 0), len(SHOE_LIFTS) - 1)
    return r * len(SHOE_LIFTS) + l


def shoe_of(index):
    """(ratio, lift) of a shoe block: what the Blender script poses for it."""
    return SHOE_RATIOS[index // len(SHOE_LIFTS)], SHOE_LIFTS[index % len(SHOE_LIFTS)]


def pose_time(start, frames, phase, ratio, lift):
    """Seconds into A_DS_Ride: the clip starting at frame `start` of a block with `frames` frames, at phase 0..1 (clamped), in the
    block of the nearest shoe. A held clip (2 frames) is asked with phase 0.5: half a frame in, never blending into a neighbour."""
    p = min(max(phase, 0.0), 1.0)
    return (shoe(ratio, lift) * BLOCK + start + p * (frames - 1)) / FPS


def lean(cur, steer, dt):
    """The shown lean -1 (heel side) .. 1 (toe side) following the steer input: FMath::FInterpTo."""
    dist = steer - cur
    if dist * dist < SMALL_NUMBER: return steer
    return cur + dist * min(max(dt * LEAN_RATE, 0.0), 1.0)


def lean_phase(l): return (l + 1.0) * 0.5


def bal_phase(b): return (b + 1.0) * 0.5            # the balance's clip phase (DS_PoseTime clamps past the stop)


F, I = "float", "int"
BP_FUNCS = {
    "DS_PoseTime": (pose_time, [("Start", I), ("Frames", I), ("Phase", F), ("Ratio", F), ("Lift", F)], F),
    "DS_Lean": (lean, [("Cur", F), ("Steer", F), ("DT", F)], F),
}


def kit_cases():
    out = []
    add = lambda fn, *a: out.append((fn, a, BP_FUNCS[fn][0](*a)))
    for name, frames, _ in CLIPS:
        for ph in (-0.2, 0.0, 0.25, 0.5, 1.0, 1.3):
            for ratio in (0.0, 0.24, 0.25, 0.7, 1.0, 1.2):
                for lift in (0.0, 1.9, 2.0, 6.5, 12.0, 15.0): add("DS_PoseTime", clip_start(name), frames, ph, ratio, lift)
    for dt in (1.0 / 144.0, 1.0 / 60.0, 1.0 / 30.0, 0.05, 0.4):
        for cur in (-1.0, 0.0, 0.3):
            for st in (-1.0, 0.0, 0.3, 1.0): add("DS_Lean", cur, st, dt)
    return out
