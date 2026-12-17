"""The pose table's pure functions as pure Blueprint functions DS_* of BP_DS_Board: one graph per entry of pose.BP_FUNCS, the same
formula as scripts/deadsk8/pose.py, constants read from there by name. The nearest shoe is the engine's round half up, FFloor(v + 0.5),
clamped as an int; the lean is the engine's FInterpTo. scripts/test_ride_kit.py calls both in the kit with pose.kit_cases()."""
from bpdsl import G, fn, param
from ds_expr import X, num
from ds_bp_ride import TYPES
from deadsk8 import pose as P


def _nearest(x, v, steps):
    """Index of the nearest entry of an evenly spaced table (pose.shoe): FFloor(v / step + 0.5) clamped to the table."""
    step = steps[1] - steps[0]
    return x.m("Clamp", Value=x.m("FFloor", A=x.add(x.div(v, step), 0.5)), Min="0", Max=str(len(steps) - 1))


def pose_time(x, start, frames, phase, ratio, lift):
    p = x.m("FClamp", Value=phase, Min="0.0", Max="1.0")
    shoe = x.addi(x.m("Multiply_IntInt", A=_nearest(x, ratio, P.SHOE_RATIOS), B=str(len(P.SHOE_LIFTS))), _nearest(x, lift, P.SHOE_LIFTS))
    frame = x.add(x.i2f(x.addi(x.m("Multiply_IntInt", A=shoe, B=str(P.BLOCK)), start)), x.mul(p, x.i2f(x.subi(frames, 1))))
    return x.div(frame, float(P.FPS))


def lean(x, cur, steer, dt): return x.m("FInterpTo", Current=cur, Target=steer, DeltaTime=dt, InterpSpeed=num(P.LEAN_RATE))


BODIES = {"DS_PoseTime": pose_time, "DS_Lean": lean}


def functions():
    out = []
    for name, (_, params, otype) in P.BP_FUNCS.items():
        g = G(); x = X(g, "dp")
        res = BODIES[name](x, *["@entry." + p for p, _ in params])
        g.chain("entry", x.ret(Out=res))
        out.append(fn(name, [param(p, TYPES[t]) for p, t in params], [param("Out", TYPES[otype])], graph=g, pure=True))
    return out
