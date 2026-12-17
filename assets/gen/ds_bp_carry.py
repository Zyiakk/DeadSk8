"""Stage 5: the carrying kernel (scripts/deadsk8/carry.py) as pure Blueprint functions DS_*: the call key's tap and hold on BP_DS_Caller
(carry.CALLER_FUNCS), the board's place in her mesh space while she picks it up or drops it on BP_DS_Board. Same formulas, keys and
constants read from carry.py; the keys become nested Select nodes (one per segment, the later segment chosen from its end frame on),
the board's axes come from the engine's rotator (GetForward/Right/UpVector). scripts/test_ride_kit.py calls them in the kit with
carry.kit_cases(), tests/test_mirror.py offline."""
from bpdsl import G, fn, param
from ds_expr import X, num
from ds_bp_ride import TYPES
from deadsk8 import carry as C


def key_next(x, t, down, was, dt):
    fresh = x.and_(down, x.not_(was))
    on = x.and_(down, x.ge(t, 0.0), x.lt(x.add(t, dt), C.HOLD_T))
    return x.sel(fresh, 0.0, x.sel(on, x.add(t, dt), -1.0))


def key_act(x, t, down, was, dt):
    fresh = x.and_(down, x.not_(was))
    hold = x.and_(down, x.ge(t, 0.0), x.ge(x.add(t, dt), C.HOLD_T))
    tap = x.and_(x.not_(down), x.ge(t, 0.0))
    return x.seli(fresh, C.NO_KEY, x.seli(hold, C.KEY_HOLD, x.seli(tap, C.KEY_TAP, C.NO_KEY)))


def _ease(x, u):
    u = x.m("FClamp", Value=u, Min="0.0", Max="1.0")
    return x.mul(x.mul(u, u), x.sub(3.0, x.mul(u, 2.0)))


def _v(x, t): return x.vec(*t)


def _key_value(x, keys, idx, t):
    f = x.mul(t, float(C.FPS))
    acc = _v(x, keys[-1][idx])
    for (f0, *a), (f1, *b) in reversed(list(zip(keys[:-1], keys[1:]))):
        s = _ease(x, x.div(x.sub(f, float(f0)), float(f1 - f0)))
        seg = x.vadd(_v(x, a[idx - 1]), x.vmul(_v(x, C.vsub(b[idx - 1], a[idx - 1])), s))
        acc = x.vsel(x.lt(f, float(f1)), seg, acc)
    return acc


def _origin(x, keys, t):
    rx, ry, rz = x.brk(_key_value(x, keys, 2, t))
    rot = lambda: x.m("MakeRotator", Roll=rx, Pitch=ry, Yaw=rz)
    gx, gy, gz = C.GRIP
    off = x.vadd(x.vadd(x.vmul(x.m("GetForwardVector", InRot=rot()), gx), x.vmul(x.m("GetRightVector", InRot=rot()), gy)),
                 x.vmul(x.m("GetUpVector", InRot=rot()), gz))
    return x.vsub(_key_value(x, keys, 1, t), off)


def pick_alpha(x, t): return _ease(x, x.div(t, C.GRAB_T))


BODIES = {"DS_KeyNext": key_next, "DS_KeyAct": key_act, "DS_PickAlpha": pick_alpha,
          "DS_PickLoc": lambda x, t: _origin(x, C.PICK_KEYS, t), "DS_PickRot": lambda x, t: _key_value(x, C.PICK_KEYS, 2, t),
          "DS_DropLoc": lambda x, t: _origin(x, C.DROP_KEYS, t), "DS_DropRot": lambda x, t: _key_value(x, C.DROP_KEYS, 2, t)}


def functions(where):
    """where: "caller" (carry.CALLER_FUNCS) or "board" (the rest)."""
    out = []
    for name, (_, params, otype) in C.BP_FUNCS.items():
        if (name in C.CALLER_FUNCS) != (where == "caller"): continue
        g = G(); x = X(g, "dk")
        res = BODIES[name](x, *["@entry." + p for p, _ in params])
        g.chain("entry", x.ret(Out=res))
        out.append(fn(name, [param(p, TYPES[t]) for p, t in params], [param("Out", TYPES[otype])], graph=g, pure=True))
    return out
