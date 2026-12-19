"""0.2.0 task 7b: the trick stamp (spec 6). A landed trick shows a zine-style stamp top centre for a moment: one texture per word
(T_DS_Stamp_<Name>, names.STAMP_WORDS, drawn white by tools/ds_stamp.py and tinted in the game), several words side by side.
Plain Python (generators, editor scripts, the simulation and the tests read it).

* Words are numbered 1 .. 16 in names.STAMP_WORDS order (0 = none): a trick kind of ride.py is its own word (KICKFLIP 1 .. CHRIST 5),
  then 180, 360, 540, 720 (6 .. 9), 50-50 (10), BOARDSLIDE (11), MANUAL (12), NOSE MANUAL (13), "+" (14), FRONTFLIP (15), BACKFLIP (16).
* A stamp is one int, the code: word k in base-BASE digit k (the first word in the lowest digit), at most SLOTS words (3 trick words
  and the "+" between them). The board sets it as StampWords and counts StampSeq up; the caller reads both (no function call between
  actors).
* A jump (on a clean landing): its trick words in kind order (flip, shove-it, grab, Christ Air; each once), then FRONTFLIP / BACKFLIP
  when air control pitched it FLIP_MIN or more (StampPitch, signed: + nose down = forward; one word also for several rotations), then
  the spin, rounded to the nearest of 180 .. 720 (from SPIN_MIN; 720 and more: 720); the first MAX_TRICKS words (so the spin goes
  first). A plain ollie gives none.
* A grind (50-50 / BOARDSLIDE) or a manual (MANUAL / NOSE MANUAL) when it ends cleanly (not by the balance) after HOLD_MIN s. A grind
  snapped from the air carries the tricks, flip and spin of that flight before its word ("KICKFLIP + 50-50"; the grind's word always kept,
  MAX_TRICKS words in all); a failed or short grind gives nothing. The count starts afresh at every take-off and after every landing.
* The look: in POP_T from POP_SCALE to 100 %, HOLD_T standing, OUT_T fading while it rises FLOAT_UP of the screen height. Its height
  is the setting StampSize (% of the screen height), the centre StampTop (% from the top); a combo never wider than MAX_W of the
  screen; the textures overlap OVERLAP texture pixels (their halo margins).
The Blueprint mirrors DS_* (assets/gen/ds_bp_stamp.py): BOARD_FUNCS on BP_DS_Board, CALLER_FUNCS on BP_DS_Caller."""
from . import names as N, ride as R

# words
TRICK_KINDS = [R.KICKFLIP, R.HEELFLIP, R.SHOVE_IT, R.GRAB, R.CHRIST]
SPIN0 = N.STAMP_WORDS.index("180") + 1          # 6: 180, then 360, 540, 720
FIFTY_W, SLIDE_W = N.STAMP_WORDS.index("5050") + 1, N.STAMP_WORDS.index("Boardslide") + 1
MANUAL_W, NOSE_W = N.STAMP_WORDS.index("Manual") + 1, N.STAMP_WORDS.index("NoseManual") + 1
PLUS = N.STAMP_WORDS.index("Plus") + 1
FRONT_W, BACK_W = N.STAMP_WORDS.index("Frontflip") + 1, N.STAMP_WORDS.index("Backflip") + 1
BASE = 32                                       # one digit per word (16 words and none; 32 ** SLOTS fits an int32)
MAX_TRICKS = 3
SLOTS = 2 * MAX_TRICKS - 1                      # 5 words with the "+" between them
SPIN_MIN = 150.0                                # deg: less is no spin word
FLIP_MIN = 300.0                                # deg of air-control pitch for FRONTFLIP / BACKFLIP
HOLD_MIN = 1.0                                  # s a grind or manual must last
WHY_BALANCE = 2                                 # Leave Grind's reason "balance" (a crash): no stamp

# look (tools/ds_stamp.py's preview draws the same)
TEX_H = 256                                     # px: every stamp texture's height
OVERLAP = 0.10 * TEX_H                          # texture px two neighbours overlap
MAX_W = 0.80
POP_T, HOLD_T, OUT_T = 0.08, 0.50, 0.20
POP_SCALE = 1.30
FLOAT_UP = 0.035
LENGTH = POP_T + HOLD_T + OUT_T

# settings (AltUI page, SG_DeadSk8; only Jodi)
ON_DEFAULT = True
COLOR_SRGB = (240, 230, 204)                    # bone white


def _lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


COLOR = tuple(round(_lin(c), 4) for c in COLOR_SRGB)     # linear, as AltUI's Color field hands it over and UMG's tint takes it
SIZE_RANGE, SIZE_STEP, SIZE_DEFAULT = (6.0, 25.0), 1.0, 12.0
TOP_RANGE, TOP_STEP, TOP_DEFAULT = (5.0, 50.0), 1.0, 13.0


def trick_word(kind): return kind if kind in TRICK_KINDS else 0
def word_name(w): return N.STAMP_WORDS[w - 1]


def _bit(kind): return 2 ** (kind - 1)


def has_trick(mask, kind): return (mask // _bit(kind)) % 2 == 1


def trick_bit(mask, kind):
    """The jump's trick mask with this trick kind in it (each kind once; not a trick kind: unchanged)."""
    if kind not in TRICK_KINDS or has_trick(mask, kind): return mask
    return mask + _bit(kind)


def spin_add(acc, steer, dt):
    """The spin turned so far (deg, signed) after one air tick with this spin input (DS_Spin turns SPIN_RATE per unit)."""
    return acc + steer * R.SPIN_RATE * dt


def pitch_add(acc, pitch, dt):
    """The pitch turned by air control so far (deg, signed: + nose down) after one air tick with this pitch input (W - S; DS_TiltFwd /
    DS_TiltUp turn TILT_RATE per unit)."""
    return acc + pitch * R.TILT_RATE * dt


def flip_word(deg):
    """The flip's word: none under FLIP_MIN, else FRONTFLIP (forward, nose down) or BACKFLIP; once, also for several rotations."""
    if abs(deg) < FLIP_MIN: return 0
    return FRONT_W if deg > 0 else BACK_W


def spin_word(deg):
    """The spin's word: none under SPIN_MIN, else the nearest of 180 .. 720 (half up; 720 and more: 720)."""
    a = abs(deg)
    if a < SPIN_MIN: return 0
    return SPIN0 + min(max(int(a / 180.0 + 0.5), 1), 4) - 1


def code_of(ws):
    return sum(w * BASE ** i for i, w in enumerate(ws))


def word_at(code, k):
    """Word k (0 .. SLOTS - 1) of a code, 0 = none."""
    return (code // BASE ** k) % BASE


def words(code):
    """The texture names of a code, in order."""
    return [word_name(w) for w in (word_at(code, k) for k in range(SLOTS)) if w]


def _join(trick_words):
    out = []
    for w in trick_words[:MAX_TRICKS]:
        if out: out.append(PLUS)
        out.append(w)
    return code_of(out)


def _air_words(mask, spin, pitch):
    """A flight's words in order: its tricks (kind order), its flip, its spin."""
    ws = [trick_word(k) for k in TRICK_KINDS if has_trick(mask, k)]
    for w in (flip_word(pitch), spin_word(spin)):
        if w: ws.append(w)
    return ws


def jump_code(mask, spin, pitch):
    """The stamp of a cleanly landed jump: its tricks in kind order, then its flip, then its spin; 0 = none."""
    return _join(_air_words(mask, spin, pitch))


def hold_code(grind, hold, t, why):
    """The stamp of an ended grind (grind kind > 0, why = Leave Grind's reason) or manual (grind 0, hold = its kind): its word after at
    least HOLD_MIN s, not after a balance fall; 0 = none (also a boardslide's tipped hold without a grind)."""
    if grind == R.FIFTY: w = FIFTY_W
    elif grind == R.SLIDE: w = SLIDE_W
    elif grind == 0 and hold == R.HOLD_MANUAL: w = MANUAL_W
    elif grind == 0 and hold == R.HOLD_NOSE: w = NOSE_W
    else: w = 0
    return w if (t >= HOLD_MIN and why != WHY_BALANCE) else 0


def grind_code(mask, spin, pitch, grind, t, why):
    """The stamp of an ended grind with the tricks, flip and spin of the flight it was snapped from (none from the ground: 0, 0.0,
    0.0): those words first (at most MAX_TRICKS - 1), then the grind's; 0 when the grind gives no word (hold_code)."""
    w = hold_code(grind, 0, t, why)
    if not w: return 0
    return _join(_air_words(mask, spin, pitch)[:MAX_TRICKS - 1] + [w])


# ---- the look over time (t: s since the stamp came)
def scale(t):
    t = max(t, 0.0)
    if t >= POP_T: return 1.0
    e = 1.0 - (1.0 - t / POP_T) ** 3
    return POP_SCALE + (1.0 - POP_SCALE) * e


def alpha(t):
    t = max(t, 0.0)
    if t < POP_T: return min(1.0, t / (POP_T * 0.5))
    return min(max(1.0 - (t - POP_T - HOLD_T) / OUT_T, 0.0), 1.0)


def rise(t):
    """The share of the screen height it has risen."""
    return FLOAT_UP * min(max((t - POP_T - HOLD_T) / OUT_T, 0.0), 1.0)


# ---- the layout (screen units; total, before, w: texture px of the row at TEX_H)
def height(total, vw, vh, size):
    """The stamp's height: size % of the screen height, smaller when the row would be wider than MAX_W of the screen."""
    return min(size / 100.0 * vh, MAX_W * vw * TEX_H / max(total, 1.0))


def width(w, h): return w * h / TEX_H


def left(before, total, vw, h):
    """The left edge of a word that starts `before` texture px into a row of `total`, the row centred."""
    return vw / 2.0 + (before - total / 2.0) * h / TEX_H


def top(top_pct, risen, vh, h):
    """The top edge for a stamp of height h whose centre is top_pct % below the screen's top, risen a share `risen` of it."""
    return (top_pct / 100.0 - risen) * vh - h / 2.0


F, I = "float", "int"
BP_FUNCS = {
    "DS_StampMask": (trick_bit, [("Mask", I), ("Kind", I)], I),
    "DS_StampSpin": (spin_add, [("Acc", F), ("Steer", F), ("DT", F)], F),
    "DS_StampPitch": (pitch_add, [("Acc", F), ("Pitch", F), ("DT", F)], F),
    "DS_JumpCode": (jump_code, [("Mask", I), ("Spin", F), ("Pitch", F)], I),
    "DS_HoldCode": (hold_code, [("Grind", I), ("Hold", I), ("T", F), ("Why", I)], I),
    "DS_GrindCode": (grind_code, [("Mask", I), ("Spin", F), ("Pitch", F), ("Grind", I), ("T", F), ("Why", I)], I),
    "DS_StampWord": (word_at, [("Code", I), ("K", I)], I),
    "DS_StampScale": (scale, [("T", F)], F),
    "DS_StampAlpha": (alpha, [("T", F)], F),
    "DS_StampRise": (rise, [("T", F)], F),
    "DS_StampH": (height, [("Total", F), ("VW", F), ("VH", F), ("Size", F)], F),
    "DS_StampW": (width, [("W", F), ("H", F)], F),
    "DS_StampX": (left, [("Before", F), ("Total", F), ("VW", F), ("H", F)], F),
    "DS_StampY": (top, [("Top", F), ("Rise", F), ("VH", F), ("H", F)], F),
}
BOARD_FUNCS = ("DS_StampMask", "DS_StampSpin", "DS_StampPitch", "DS_JumpCode", "DS_HoldCode", "DS_GrindCode")
CALLER_FUNCS = tuple(k for k in BP_FUNCS if k not in BOARD_FUNCS)


def kit_cases():
    """(function, args, expected) for scripts/test_ride_kit.py and tests/test_mirror.py: every branch of every function."""
    out = []
    add = lambda fn, *a: out.append((fn, a, BP_FUNCS[fn][0](*a)))
    for mask in range(32):
        for kind in range(7): add("DS_StampMask", mask, kind)
        for spin in (0.0, 149.0, 150.0, -269.0, 270.0, 449.0, 450.0, -629.0, 630.0, 900.0):
            for pitch in ((0.0, 299.0, -300.0, 720.0) if mask in (0, 1, 3, 17, 31) else (0.0,)):
                add("DS_JumpCode", mask, spin, pitch)
        for pitch in (-299.0, 300.0, -1080.0): add("DS_JumpCode", mask, 0.0, pitch)
    for acc, steer, dt in ((0.0, 1.0, 1.0 / 60.0), (90.0, -1.0, 1.0 / 30.0), (-200.0, 0.0, 0.05), (10.0, 0.5, 1.0 / 144.0)):
        add("DS_StampSpin", acc, steer, dt); add("DS_StampPitch", acc, steer, dt)
    for grind in (0, R.FIFTY, R.SLIDE):
        for hold in (R.HOLD_NONE, R.HOLD_MANUAL, R.HOLD_NOSE, R.HOLD_SLIDE_NOSE, R.HOLD_SLIDE_TAIL):
            for t in (0.5, 0.999, 1.0, 4.0):
                for why in (0, 1, 2, 3, 4): add("DS_HoldCode", grind, hold, t, why)
    for mask in (0, 1, 5, 11, 31):
        for spin in (0.0, 90.0, 360.0, -720.0):
            for pitch in (0.0, 299.0, -300.0, 400.0):
                for grind in (0, R.FIFTY, R.SLIDE):
                    for t, why in ((0.5, 1), (1.0, 1), (2.0, 2), (3.0, 3), (1.5, 4)): add("DS_GrindCode", mask, spin, pitch, grind, t, why)
    for ws in ([], [1], [2, PLUS, 7], [3, PLUS, 4, PLUS, 9], [13], [PLUS] * SLOTS, [BACK_W, PLUS, FRONT_W, PLUS, BACK_W]):
        for k in range(SLOTS): add("DS_StampWord", code_of(ws), k)
    for t in (-0.1, 0.0, 0.02, 0.04, 0.0799, 0.08, 0.3, 0.58, 0.6, 0.68, 0.77, 0.78, 1.5):
        for fn in ("DS_StampScale", "DS_StampAlpha", "DS_StampRise"): add(fn, t)
    for total in (0.0, 512.0, 1536.0, 4000.0):
        for vw, vh in ((1920.0, 1080.0), (1280.0, 1024.0), (800.0, 1200.0)):
            for size in (6.0, 12.0, 25.0): add("DS_StampH", total, vw, vh, size)
    for w, h in ((512.0, 129.6), (0.0, 50.0), (1024.0, 300.0)): add("DS_StampW", w, h)
    for before, total in ((0.0, 512.0), (486.4, 1536.0), (1000.0, 1536.0)):
        for vw, h in ((1920.0, 129.6), (1280.0, 60.0)): add("DS_StampX", before, total, vw, h)
    for tp, rs in ((13.0, 0.0), (5.0, 0.035), (50.0, 0.01)):
        for vh, h in ((1080.0, 129.6), (720.0, 40.0)): add("DS_StampY", tp, rs, vh, h)
    return out
