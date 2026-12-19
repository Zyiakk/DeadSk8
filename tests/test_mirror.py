"""Offline check of the pure Blueprint mirrors (assets/gen/ds_bp_ride.py, ds_bp_pose.py): a small evaluator of their graphs (the
engine's math nodes, written after the UE 4.27 source as ride.py's helpers are) runs every kit case of ride.kit_cases() and
pose.kit_cases() and compares with the Python reference like scripts/test_ride_kit.py does in the kit. It finds a wrong mirror
before the build; the kit test stays the proof on the real nodes."""
import math, os, sys, unittest
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(W, "scripts"), os.path.join(W, "assets", "gen")]
from deadsk8.paths import altui_dev
sys.path.insert(0, os.path.join(altui_dev(), "assets", "gen"))
from deadsk8 import ride as R, pose as P, carry as C, sound as SN, stamp as SM


def _f(v): return float(v)


def _num(s):
    if s in ("true", "false"): return s == "true"
    try: return int(s)
    except ValueError: pass
    try: return float(s)
    except ValueError: return s                          # a string pin default (the spots' mirrors)


def _cint(A, B): return int(A / B) if B else 0          # C++ integer division truncates


def _rotator(roll, pitch, yaw): return R.rot_axes((roll, pitch, yaw))


NODES = {
    "Add_FloatFloat": lambda A, B: A + B, "Subtract_FloatFloat": lambda A, B: A - B, "Multiply_FloatFloat": lambda A, B: A * B,
    "Divide_FloatFloat": lambda A, B: A / B, "Less_FloatFloat": lambda A, B: A < B, "Greater_FloatFloat": lambda A, B: A > B,
    "LessEqual_FloatFloat": lambda A, B: A <= B, "GreaterEqual_FloatFloat": lambda A, B: A >= B, "EqualEqual_FloatFloat": lambda A, B: A == B,
    "FMin": lambda A, B: min(A, B), "FMax": lambda A, B: max(A, B), "Abs": lambda A: abs(A), "Sqrt": lambda A: math.sqrt(A) if A > 0 else 0.0,
    "Sin": lambda A: math.sin(A), "FClamp": lambda Value, Min, Max: min(max(Value, Min), Max),
    "SelectFloat": lambda A, B, bPickA: A if bPickA else B, "SelectInt": lambda A, B, bPickA: A if bPickA else B,
    "SelectVector": lambda A, B, bPickA: A if bPickA else B, "SelectString": lambda A, B, bPickA: A if bPickA else B,
    "MapRangeClamped": lambda Value, InRangeA, InRangeB, OutRangeA, OutRangeB: R._map_range_clamped(Value, InRangeA, InRangeB, OutRangeA, OutRangeB),
    "Add_IntInt": lambda A, B: A + B, "Subtract_IntInt": lambda A, B: A - B, "Multiply_IntInt": lambda A, B: A * B,
    "Divide_IntInt": _cint, "Percent_IntInt": lambda A, B: int(math.fmod(A, B)) if B else 0,
    "EqualEqual_IntInt": lambda A, B: A == B, "NotEqual_IntInt": lambda A, B: A != B, "Less_IntInt": lambda A, B: A < B,
    "Greater_IntInt": lambda A, B: A > B, "LessEqual_IntInt": lambda A, B: A <= B, "GreaterEqual_IntInt": lambda A, B: A >= B, "NotEqual_BoolBool": lambda A, B: A != B,
    "Clamp": lambda Value, Min, Max: min(max(Value, Min), Max), "FFloor": lambda A: int(math.floor(A)),
    "Conv_IntToFloat": lambda InInt: float(InInt), "Conv_BoolToInt": lambda InBool: int(InBool),
    "BooleanAND": lambda A, B: A and B, "BooleanOR": lambda A, B: A or B, "Not_PreBool": lambda A: not A,
    "MakeVector": lambda X, Y, Z: (_f(X), _f(Y), _f(Z)), "Add_VectorVector": lambda A, B: R.vadd(A, B), "Subtract_VectorVector": lambda A, B: R.vsub(A, B),
    "Multiply_VectorFloat": lambda A, B: R.vmul(A, B), "Dot_VectorVector": lambda A, B: R.dot(A, B), "Cross_VectorVector": lambda A, B: R.cross(A, B),
    "VSize": lambda A: R.size(A), "Normal": lambda A, Tolerance: R.normal(A, Tolerance),
    "FInterpTo_Constant": lambda Current, Target, DeltaTime, InterpSpeed: R._finterp_const(Current, Target, DeltaTime, InterpSpeed),
    "FInterpTo": lambda Current, Target, DeltaTime, InterpSpeed: P.lean(Current, Target, DeltaTime) if InterpSpeed == P.LEAN_RATE else None,
    "VInterpTo": lambda Current, Target, DeltaTime, InterpSpeed: R._vinterp_to(Current, Target, DeltaTime, InterpSpeed),
    "RotateAngleAxis": lambda InVect, AngleDeg, Axis: R._rotate_angle_axis(InVect, AngleDeg, Axis),
    "MakeRotator": lambda Roll, Pitch, Yaw: (Roll, Pitch, Yaw),
    "GetForwardVector": lambda InRot: _rotator(*InRot)[0], "GetRightVector": lambda InRot: _rotator(*InRot)[1],
    "GetUpVector": lambda InRot: _rotator(*InRot)[2],
    # stage 6
    "DegAtan2": lambda Y, X: math.degrees(math.atan2(Y, X)), "DegCos": lambda A: math.cos(math.radians(A)),
    "DegSin": lambda A: math.sin(math.radians(A)), "Min": lambda A, B: min(A, B),
}


def evaluate(f, args):
    nodes = {n["id"]: n for n in f["graph"]["nodes"]}
    entry = {p["name"]: a for p, a in zip(f["inputs"], args)}
    memo = {}

    def val(ref):
        if not isinstance(ref, str): return ref
        if not ref.startswith("@"):
            if "," in ref and ref.count(",") == 2: return tuple(float(v) for v in ref.split(","))
            return _num(ref)
        nid, pin = ref[1:].split(".", 1)
        if nid == "entry": return entry[pin]
        if (nid, pin) in memo: return memo[(nid, pin)]
        n = nodes[nid]; ins = {k: val(v) for k, v in n.get("in", {}).items()}
        fn = n["function"]
        if fn == "BreakVector":
            v = ins["InVec"]; out = {"X": v[0], "Y": v[1], "Z": v[2]}[pin]
        else:
            out = NODES[fn](**ins)
        memo[(nid, pin)] = out
        return out

    ret = [n for n in f["graph"]["nodes"] if n["kind"] == "return"][0]
    return val(ret["in"]["Out"])


def same(got, want, fn):
    if isinstance(want, tuple):
        tol = 0.001 if fn in R.UNIT_FUNCS else 0.05
        return all(abs(a - b) < tol for a, b in zip(got, want))
    if isinstance(want, bool): return bool(got) is want
    return abs(got - want) < 0.01


class MirrorTest(unittest.TestCase):
    def test_every_kit_case_offline(self):
        import ds_bp_ride as RB, ds_bp_pose as PB
        fs = {f["name"]: f for f in RB.functions() + PB.functions()}
        bad = []
        for fn, args, want in R.kit_cases() + P.kit_cases():
            got = evaluate(fs[fn], args)
            if not same(got, want, fn): bad.append("%s%r -> %r, want %r" % (fn, args, got, want))
        self.assertEqual(bad[:10], [], "%d deviations" % len(bad))

    def test_carry_cases_offline(self):
        import ds_bp_carry as CB
        fs = {f["name"]: f for f in CB.functions("caller") + CB.functions("board")}
        self.assertEqual(sorted(fs), sorted(C.BP_FUNCS))
        bad = []
        for fn, args, want in C.kit_cases():
            got = evaluate(fs[fn], args)
            if not same(got, want, fn): bad.append("%s%r -> %r, want %r" % (fn, args, got, want))
        self.assertEqual(bad[:10], [], "%d deviations" % len(bad))

    def test_sound_cases_offline(self):
        import ds_bp_sound as SB
        fs = {f["name"]: f for f in SB.kernel_functions()}
        self.assertEqual(sorted(fs), sorted(SN.BP_FUNCS))
        bad = []
        for fn, args, want in SN.kit_cases():
            got = evaluate(fs[fn], args)
            if not same(got, want, fn): bad.append("%s%r -> %r, want %r" % (fn, args, got, want))
        self.assertEqual(bad[:10], [], "%d deviations" % len(bad))

    def test_stamp_cases_offline(self):
        import ds_bp_stamp as TB
        fs = {f["name"]: f for f in TB.functions("board") + TB.functions("caller")}
        self.assertEqual(sorted(fs), sorted(SM.BP_FUNCS))
        bad = []
        for fn, args, want in SM.kit_cases():
            got = evaluate(fs[fn], args)
            if not same(got, want, fn) or (isinstance(want, int) and got != want): bad.append("%s%r -> %r, want %r" % (fn, args, got, want))
        self.assertEqual(bad[:10], [], "%d deviations" % len(bad))


if __name__ == "__main__":
    unittest.main()
