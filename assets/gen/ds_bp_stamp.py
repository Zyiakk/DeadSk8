"""0.2.0 task 7b: the trick stamp's kernel (scripts/deadsk8/stamp.py) as pure Blueprint functions DS_*: the counting on BP_DS_Board
(stamp.BOARD_FUNCS: DS_StampMask, DS_StampSpin, DS_StampPitch, DS_JumpCode, DS_HoldCode, DS_GrindCode), the look and layout on BP_DS_Caller (stamp.CALLER_FUNCS).
Same formulas, constants read from stamp.py; integer division and remainder pick the code's hex digits, the 3-word limit is unrolled
over the seven candidate words (five tricks, the flip, the spin). Also the widget W_DS_Stamp (widget_bp: SLOTS images on a canvas; Put, Hide). scripts/test_ride_kit.py calls them in the kit with stamp.kit_cases(), tests/test_mirror.py offline."""
from bpdsl import G, blueprint, fn, param, w, K_MATH, E_IMAGE, E_PANEL, E_USERWIDGET, E_WIDGET
from ds_expr import X
from ds_bp_ride import TYPES
from deadsk8 import stamp as SM, ride as R, names as N


def _pow(x, k, n):
    """BASE ** k for an int pin k in 0 .. n - 1 (nested selects; past the end: the last)."""
    acc = str(SM.BASE ** (n - 1))
    for i in range(n - 2, -1, -1): acc = x.seli(x.eqi(k, i), SM.BASE ** i, acc)
    return acc


def _has(x, mask, kind):
    return x.eqi(x.m("Percent_IntInt", A=x.m("Divide_IntInt", A=mask, B=str(SM._bit(kind))), B="2"), 1)


def trick_bit(x, mask, kind):
    bit = _pow2(x, kind)
    known = x.and_(x.gei(kind, SM.TRICK_KINDS[0]), x.m("LessEqual_IntInt", A=kind, B=str(SM.TRICK_KINDS[-1])))
    has = x.eqi(x.m("Percent_IntInt", A=x.m("Divide_IntInt", A=mask, B=bit), B="2"), 1)
    return x.seli(x.and_(known, x.not_(has)), x.addi(mask, bit), mask)


def _pow2(x, kind):
    """2 ** (kind - 1) for the trick kinds (else 1: only used where the kind is known)."""
    acc = "1"
    for k in reversed(SM.TRICK_KINDS): acc = x.seli(x.eqi(kind, k), SM._bit(k), acc)
    return acc


def spin_add(x, acc, steer, dt): return x.add(acc, x.mul(x.mul(steer, R.SPIN_RATE), dt))


def pitch_add(x, acc, pitch, dt): return x.add(acc, x.mul(x.mul(pitch, R.TILT_RATE), dt))


def _flip_word(x, deg):
    """stamp.flip_word: (present, word): FRONTFLIP for + (nose down), BACKFLIP for -."""
    return x.ge(x.abs_(deg), SM.FLIP_MIN), x.seli(x.gt(deg, 0.0), SM.FRONT_W, SM.BACK_W)


def _spin_word(x, deg):
    a = x.abs_(deg)
    n = x.m("Clamp", Value=x.m("FFloor", A=x.add(x.div(a, 180.0), 0.5)), Min="1", Max="4")
    return x.ge(a, SM.SPIN_MIN), x.addi(n, SM.SPIN0 - 1)


def _cands(x, mask, spin, pitch):
    """stamp._air_words: the tricks in kind order, the flip, the spin."""
    return [(_has(x, mask, k), str(SM.trick_word(k))) for k in SM.TRICK_KINDS] + [_flip_word(x, pitch), _spin_word(x, spin)]


def jump_code(x, mask, spin, pitch): return _combo(x, [(p, w, SM.MAX_TRICKS) for p, w in _cands(x, mask, spin, pitch)])


def grind_code(x, mask, spin, pitch, grind, t, why):
    """stamp.grind_code: the flight's words (fewer than MAX_TRICKS - 1 joined before each) and the grind's word; 0 without it."""
    w = hold_code(x, grind, "0", t, why)
    code = _combo(x, [(p, wd, SM.MAX_TRICKS - 1) for p, wd in _cands(x, mask, spin, pitch)] + [(x.gti(w, 0), w, SM.MAX_TRICKS)])
    return x.seli(x.gti(w, 0), code, 0)


def _combo(x, cands):
    """The words in order: each (present, word, limit) joins (with a "+" before it after the first) while fewer than its limit
    have joined; mult is BASE ** (digits used)."""
    code, mult, n = "0", "1", "0"
    for present, word, limit in cands:
        add = x.and_(present, x.lti(n, limit))
        first = x.eqi(n, 0)
        mw = x.m("Multiply_IntInt", A=mult, B=word)
        piece = x.seli(first, mw, x.addi(x.m("Multiply_IntInt", A=mult, B=str(SM.PLUS)), x.m("Multiply_IntInt", A=mw, B=str(SM.BASE))))
        code = x.seli(add, x.addi(code, piece), code)
        mult = x.seli(add, x.seli(first, x.m("Multiply_IntInt", A=mult, B=str(SM.BASE)), x.m("Multiply_IntInt", A=mult, B=str(SM.BASE * SM.BASE))), mult)
        n = x.seli(add, x.addi(n, 1), n)
    return code


def hold_code(x, grind, hold, t, why):
    g0 = x.eqi(grind, 0)
    w = x.seli(x.and_(g0, x.eqi(hold, R.HOLD_NOSE)), SM.NOSE_W, 0)
    w = x.seli(x.and_(g0, x.eqi(hold, R.HOLD_MANUAL)), SM.MANUAL_W, w)
    w = x.seli(x.eqi(grind, R.SLIDE), SM.SLIDE_W, w)
    w = x.seli(x.eqi(grind, R.FIFTY), SM.FIFTY_W, w)
    return x.seli(x.and_(x.ge(t, SM.HOLD_MIN), x.nei(why, SM.WHY_BALANCE)), w, 0)


def word_at(x, code, k):
    return x.m("Percent_IntInt", A=x.m("Divide_IntInt", A=code, B=_pow(x, k, SM.SLOTS)), B=str(SM.BASE))


def scale(x, t):
    t = x.fmax(t, 0.0)
    u = x.sub(1.0, x.div(t, SM.POP_T))
    e = x.sub(1.0, x.mul(x.mul(u, u), u))
    return x.sel(x.ge(t, SM.POP_T), 1.0, x.add(SM.POP_SCALE, x.mul(1.0 - SM.POP_SCALE, e)))


def alpha(x, t):
    t = x.fmax(t, 0.0)
    pop = x.fmin(1.0, x.div(t, SM.POP_T * 0.5))
    out = x.m("FClamp", Value=x.sub(1.0, x.div(x.sub(t, SM.POP_T + SM.HOLD_T), SM.OUT_T)), Min="0.0", Max="1.0")
    return x.sel(x.lt(t, SM.POP_T), pop, out)


def rise(x, t):
    return x.mul(SM.FLOAT_UP, x.m("FClamp", Value=x.div(x.sub(t, SM.POP_T + SM.HOLD_T), SM.OUT_T), Min="0.0", Max="1.0"))


def height(x, total, vw, vh, size):
    return x.fmin(x.mul(x.div(size, 100.0), vh), x.div(x.mul(vw, SM.MAX_W * SM.TEX_H), x.fmax(total, 1.0)))


def width(x, w, h): return x.div(x.mul(w, h), float(SM.TEX_H))


def left(x, before, total, vw, h):
    return x.add(x.div(vw, 2.0), x.mul(x.sub(before, x.div(total, 2.0)), x.div(h, float(SM.TEX_H))))


def top(x, tp, rs, vh, h):
    return x.sub(x.mul(x.sub(x.div(tp, 100.0), rs), vh), x.div(h, 2.0))


BODIES = {"DS_StampMask": trick_bit, "DS_StampSpin": spin_add, "DS_StampPitch": pitch_add, "DS_JumpCode": jump_code, "DS_HoldCode": hold_code, "DS_GrindCode": grind_code,
          "DS_StampWord": word_at, "DS_StampScale": scale, "DS_StampAlpha": alpha, "DS_StampRise": rise, "DS_StampH": height,
          "DS_StampW": width, "DS_StampX": left, "DS_StampY": top}


def functions(where):
    """where: "board" (stamp.BOARD_FUNCS) or "caller" (stamp.CALLER_FUNCS)."""
    names = SM.BOARD_FUNCS if where == "board" else SM.CALLER_FUNCS
    out = []
    for name in names:
        _, params, otype = SM.BP_FUNCS[name]
        g = G(); x = X(g, "st")
        g.chain("entry", x.ret(Out=BODIES[name](x, *["@entry." + p for p, _ in params])))
        out.append(fn(name, [param(p, TYPES[t]) for p, t in params], [param("Out", TYPES[otype])], graph=g, pure=True))
    return out


# ---------------------------------------------------------------------------------------------------------------- W_DS_Stamp
U_CANVAS = "/Script/UMG.CanvasPanel"; U_CSLOT = "/Script/UMG.CanvasPanelSlot"; U_LAYOUT = "/Script/UMG.WidgetLayoutLibrary"
COLOR = "struct:/Script/CoreUObject.LinearColor"
E_TEX2D = "/Script/Engine.Texture2D"
PUT, HIDE = "Put", "Hide"


def _child(g, p, idx):
    g.get(p + "g", "Root"); g.call(p, E_PANEL, "GetChildAt", inp={"self": "@%sg.Root" % p, "Index": idx}); return "@%s.ReturnValue" % p


def f_put():
    """Word slot Index shows Tex at X, Y (top left) in W x H screen units, tinted, with the opacity Alpha."""
    g = G(); c = _child(g, "ch", "@entry.Index")
    g.call("sl", U_LAYOUT, "SlotAsCanvasSlot", inp={"Widget": c})
    g.call("pv", K_MATH, "MakeVector2D", inp={"X": "@entry.X", "Y": "@entry.Y"})
    g.call("sp", U_CSLOT, "SetPosition", inp={"self": "@sl.ReturnValue", "InPosition": "@pv.ReturnValue"})
    g.call("sv", K_MATH, "MakeVector2D", inp={"X": "@entry.W", "Y": "@entry.H"})
    g.call("ss", U_CSLOT, "SetSize", inp={"self": "@sl.ReturnValue", "InSize": "@sv.ReturnValue"})
    g.cast("ci", E_IMAGE, c)
    g.call("sb", E_IMAGE, "SetBrushFromTexture", inp={"self": "@ci.AsImage", "Texture": "@entry.Tex", "bMatchSize": "false"})
    g.call("sc", E_IMAGE, "SetColorAndOpacity", inp={"self": "@ci.AsImage", "InColorAndOpacity": "@entry.Tint"})
    g.call("ro", E_WIDGET, "SetRenderOpacity", inp={"self": c, "InOpacity": "@entry.Alpha"})
    g.call("vis", E_WIDGET, "SetVisibility", inp={"self": c, "InVisibility": "HitTestInvisible"})
    g.chain("entry", "sp", "ss", "sb", "sc", "ro", "vis")
    return fn(PUT, [param("Index", "int"), param("Tex", "object:" + E_TEX2D), param("X", "float"), param("Y", "float"), param("W", "float"),
                    param("H", "float"), param("Alpha", "float"), param("Tint", COLOR)], graph=g)


def f_hide():
    g = G(); c = _child(g, "ch", "@entry.Index")
    g.call("hid", E_WIDGET, "SetVisibility", inp={"self": c, "InVisibility": "Collapsed"}); g.chain("entry", "hid")
    return fn(HIDE, [param("Index", "int")], graph=g)


def widget_bp():
    """W_DS_Stamp: a canvas over the whole screen that takes no clicks, SLOTS images S0 .. S4 (collapsed until Put); BP_DS_Caller
    places them every tick of a stamp (Stamp Tick)."""
    slot = {"LayoutData": "(Anchors=(Minimum=(X=0,Y=0),Maximum=(X=0,Y=0)),Offsets=(Left=0,Top=0,Right=64,Bottom=64),Alignment=(X=0,Y=0))",
            "bAutoSize": False}
    imgs = [w(E_IMAGE, "S%d" % k, props={"Visibility": "Collapsed"}, slot=slot) for k in range(SM.SLOTS)]
    tree = w(U_CANVAS, "Root", props={"Visibility": "HitTestInvisible"}, children=imgs)
    return blueprint(N.STAMP, E_USERWIDGET, widget_tree=tree, functions=[f_put(), f_hide()])
