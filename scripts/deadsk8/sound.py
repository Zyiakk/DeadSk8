"""Stage 7: the board's sounds. One table for the synthesis (sound_synth.py), the kit import (scripts/import_sounds.py), BP_DS_Board
(assets/gen/ds_bp_sound.py) and the checks; the pure functions of the sound step once here and once as DS_Snd* Blueprint functions
(BP_FUNCS, kit_cases(): scripts/test_ride_kit.py in the kit, tests/test_mirror.py offline). Every sound is synthetic, computed by
sound_synth.py from numbers with fixed seeds (no sample from anywhere). Plain Python 3.7 (the editor's Python reads it too), no NumPy.

Units as ride.py: cm, cm/s, s. Gains are VolumeMultiplier values before SoundVol (the AltUI slider "Sound volume", 0 .. 2) and before
the game's SFX volume (the sound class)."""
import os
from collections import namedtuple
from . import names, ride as _R, pose as _P

RATE = 44100
Sound = namedtuple("Sound", "name loop seconds gain peak")
# seconds: loops repeat seamlessly over their length; gain: VolumeMultiplier of the sound at full level (the loops' level follows the
# kernel below); peak: the WAV's sample peak (16-bit mono)
SOUNDS = [
    Sound("Roll", True, 2.0, 0.55, 0.70),         # urethane wheels on concrete: pitch and level follow the speed; silent in the air
    Sound("GrindRail", True, 1.6, 0.50, 0.70),    # 50-50 on a rail (metal trucks on metal: ringing)
    Sound("GrindLedge", True, 1.6, 0.55, 0.70),   # 50-50 on an edge with a top (trucks on concrete: gritty)
    Sound("Slide", True, 1.6, 0.50, 0.70),        # boardslide (the deck's wood sliding over the edge or rail)
    Sound("Push", False, 0.45, 0.40, 0.80),       # the shoe scuffing the ground in a push stroke
    Sound("Pop", False, 0.30, 0.80, 0.90),        # the tail snapping on the ground (ollie, pop off an edge)
    Sound("LandSoft", False, 0.45, 0.75, 0.85),   # four wheels back on the ground
    Sound("LandHard", False, 0.75, 0.90, 0.90),   # a hard landing: thud, rattle of the trucks, a crack of the deck
    Sound("Whoosh", False, 0.40, 0.30, 0.70),     # a flip trick's air (subtle)
    Sound("Clack", False, 0.30, 0.60, 0.85),      # the board picked up, dropped, or snapping onto an edge from the air
    Sound("Crash", False, 1.30, 0.90, 0.90),      # the board tumbling away when she falls off
]
LOOPS = ["Roll", "GrindRail", "GrindLedge", "Slide"]
SOUND_CLASS_SFX = "/Game/Project/Sounds/SoundClass_SFX"   # the game's own (its options' SFX volume); only referenced, never packed
FOLDER = names.ROOT + "/Sound"
ATT = "ATT_DS_Board"
ATT_INNER, ATT_FALLOFF = 400.0, 3000.0   # cm: full volume inside the sphere (the camera hangs inside it), natural falloff beyond
SND_MIN = 0.005             # a loop below this volume is stopped (and a one-shot below it is not played)
LOOP_IN = 0.05              # s a loop's component fades in when it starts (our own level does the rest)
VOL_RANGE = (0.0, 2.0)      # the AltUI slider "Sound volume" (SoundVol), step VOL_STEP, default 1
VOL_STEP = 0.1

# ---- the kernel of the sound step
ROLL_MIN = 30.0             # cm/s: slower the wheels are silent ...
ROLL_FULL = 900.0           # ... at this speed at full level (cruising already sounds full; the pitch carries the speed beyond); the
                            # level grows with the square root in between
PITCH_LO, PITCH_HI = 0.75, 1.45   # the roll's pitch from standstill to ROLL_TOP
ROLL_TOP = 1800.0           # cm/s: ride.PUSH_TOP (was 1500 when the top was 9 m/s)
GRIND_LO = 0.45             # a grind's level at standstill ...
GRIND_FULL = 700.0          # ... full at this speed
GPITCH_LO, GPITCH_HI = 0.85, 1.20   # a grind's pitch from standstill to GRIND_TOP
GRIND_TOP = 1800.0          # cm/s: ride.PUSH_TOP, grinds come in at the riding speeds (was 1000)
FADE_RATE = 8.0             # level units per s a loop's level moves towards its target (full in 0.125 s)
NO_LOOP, RAIL, LEDGE, SLIDE = 0, 1, 2, 3   # which grind loop (DS_SndGrindKind); index into LOOPS
LAND_LO = 0.35              # a landing's level at LAND_V0 cm/s down (and slower) ...
LAND_V0, LAND_V1 = 100.0, 700.0     # ... full at LAND_V1
POP_LO = 0.6                # a pop's level at no charge, full at CHARGE_FULL
PUSH_AT = 5.0 / _P.FPS      # s into the push stroke: the back foot meets the ground (rider.PUSH_KEYS frame 5)
WHOOSH = {_R.NO_TRICK: 0.0, _R.KICKFLIP: 1.0, _R.HEELFLIP: 1.0, _R.SHOVE_IT: 0.8, _R.GRAB: 0.5}   # level per trick kind
CLACK_PICK, CLACK_DROP, CLACK_SNAP = (0.7, 1.15), (0.9, 0.95), (0.8, 1.0)   # (level, pitch) of the clack's three uses
CRASH_GAIN = 1.0


def by_name(name): return next(s for s in SOUNDS if s.name == name)
def asset(name): return "S_DS_" + name
def assets(): return [asset(s.name) for s in SOUNDS]
def path(name): return FOLDER + "/" + asset(name)
def obj_path(name): return names.obj(path(name))
def att_path(): return FOLDER + "/" + ATT
def pak_assets(): return ["Sound/" + a for a in assets()] + ["Sound/" + ATT]
def source(w, name): return os.path.join(names.build_dir(w), "sound", asset(name) + ".wav")


def _clamp(v, lo, hi): return max(lo, min(hi, v))


def roll(speed, ground):
    """The roll's level: 0 off the ground (air, grind, carried) or slower than ROLL_MIN, else sqrt of the way to ROLL_FULL."""
    if not ground: return 0.0
    u = _clamp((abs(speed) - ROLL_MIN) / (ROLL_FULL - ROLL_MIN), 0.0, 1.0)
    return u ** 0.5


def roll_pitch(speed): return PITCH_LO + (PITCH_HI - PITCH_LO) * _clamp(abs(speed) / ROLL_TOP, 0.0, 1.0)


def grind_kind(grind, thin):
    """Which grind loop: none off an edge; a boardslide slides (wood), a 50-50 grinds a rail (metal) or an edge with a top (concrete)."""
    if grind == _R.SLIDE: return SLIDE
    if grind == _R.FIFTY: return RAIL if thin else LEDGE
    return NO_LOOP


def grind_gain(speed): return GRIND_LO + (1.0 - GRIND_LO) * _clamp(abs(speed) / GRIND_FULL, 0.0, 1.0)


def grind_pitch(speed): return GPITCH_LO + (GPITCH_HI - GPITCH_LO) * _clamp(abs(speed) / GRIND_TOP, 0.0, 1.0)


def fade(cur, target, dt): return _R._finterp_const(cur, target, dt, FADE_RATE)


def land(vz):
    """A landing's level from the flight's vertical speed (cm/s, down negative)."""
    return LAND_LO + (1.0 - LAND_LO) * _clamp((-vz - LAND_V0) / (LAND_V1 - LAND_V0), 0.0, 1.0)


def pop(c): return POP_LO + (1.0 - POP_LO) * _clamp(c / _R.CHARGE_FULL, 0.0, 1.0)


def push(was, now):
    """The push stroke's foot meets the ground between the last tick and this one (the stroke's time PushT; it restarts below)."""
    return was < PUSH_AT <= now


def whoosh(kind): return WHOOSH.get(kind, 0.0)


F, B_, I_ = "float", "bool", "int"
BP_FUNCS = {
    "DS_SndRoll": (roll, [("Speed", F), ("Ground", B_)], F),
    "DS_SndRollPitch": (roll_pitch, [("Speed", F)], F),
    "DS_SndGrindKind": (grind_kind, [("Grind", I_), ("Thin", B_)], I_),
    "DS_SndGrindGain": (grind_gain, [("Speed", F)], F),
    "DS_SndGrindPitch": (grind_pitch, [("Speed", F)], F),
    "DS_SndFade": (fade, [("Cur", F), ("Target", F), ("DT", F)], F),
    "DS_SndLand": (land, [("VZ", F)], F),
    "DS_SndPop": (pop, [("C", F)], F),
    "DS_SndPush": (push, [("Was", F), ("Now", F)], B_),
    "DS_SndWhoosh": (whoosh, [("Kind", I_)], F),
}


def kit_cases():
    out = []
    add = lambda fn, *a: out.append((fn, a, BP_FUNCS[fn][0](*a)))
    for s in (-1200.0, -300.0, 0.0, 29.0, 31.0, 100.0, 465.0, 899.0, 900.0, 1500.0, 1800.0, 2000.0):
        for g in (False, True): add("DS_SndRoll", s, g)
        add("DS_SndRollPitch", s); add("DS_SndGrindGain", s); add("DS_SndGrindPitch", s)
    for gr in (-1, _R.NO_GRIND, _R.FIFTY, _R.SLIDE, 3):
        for thin in (False, True): add("DS_SndGrindKind", gr, thin)
    for cur in (0.0, 0.3, 1.0):
        for tg in (0.0, 0.31, 0.6, 1.0):
            for dt in (1.0 / 144.0, 1.0 / 30.0, _R.DT_MAX): add("DS_SndFade", cur, tg, dt)
    for vz in (300.0, 0.0, -99.0, -100.0, -400.0, -700.0, -1500.0): add("DS_SndLand", vz)
    for c in (0.0, 0.1, _R.CHARGE_FULL, 0.8): add("DS_SndPop", c)
    for was, now in ((0.0, 0.01), (0.1, PUSH_AT), (PUSH_AT, 0.2), (0.15, 0.2), (0.79, 0.01), (0.5, 0.1), (0.0, 0.0)): add("DS_SndPush", was, now)
    for k in range(-1, 6): add("DS_SndWhoosh", k)
    return out
