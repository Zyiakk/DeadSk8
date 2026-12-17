"""The vehicle spots' pure functions (scripts/deadsk8/spots.py) as pure Blueprint functions DS_Tag* / DS_Spot* of BP_DS_Caller: the key
and the value of a "Key=Value" tag, the pose, the grip colour of #RRGGBB (sRGB -> linear), the deck picture's index, base name and
whether it carries an extension. Same rules as the reference, strings and numbers read from spots.py / look.py; tests/test_spots.py
runs every kit case offline on these graphs, scripts/test_ride_kit.py in the kit. The caller's Scan Spots / Spot Board / Dress Spot
(ds_bp_caller.py) use them."""
from bpdsl import G, fn, param, K_STR
from ds_expr import X, VEC
from deadsk8 import spots as SP, look as L

IC = "IgnoreCase"


def _find_eq(x, s): return x.call(K_STR, "FindSubstring", SearchIn=s, Substring="=", bUseCase="false", bSearchFromEnd="false", StartPosition="-1")
def _trim(x, s): return x.call(K_STR, "TrimTrailing", SourceString=x.call(K_STR, "Trim", SourceString=s))


def tag_key(x, t):
    return x.call(K_STR, "ToLower", SourceString=_trim(x, x.call(K_STR, "Left", SourceString=t, Count=_find_eq(x, t))))


def tag_val(x, t):
    i = _find_eq(x, t)
    v = _trim(x, x.call(K_STR, "RightChop", SourceString=t, Count=x.addi(i, 1)))
    return x.m("SelectString", A=v, B="", bPickA=x.gei(i, 0))


def spot_pose(x, v):
    return x.seli(x.call(K_STR, "EqualEqual_StriStri", A=v, B="rack"), SP.POSE_RACK, SP.POSE_GROUND)


def _body(x, v):
    return x.m("SelectString", A=x.call(K_STR, "RightChop", SourceString=v, Count="1"), B=v,
               bPickA=x.call(K_STR, "StartsWith", SourceString=v, InPrefix="#", SearchCase=IC))


def _digit(x, s, i):
    return x.call(K_STR, "FindSubstring", SearchIn=SP.HEX, Substring=x.call(K_STR, "GetSubstring", SourceString=s, StartIndex=str(i), Length="1"),
                  bUseCase="false", bSearchFromEnd="false", StartPosition="-1")


def hex_ok(x, v):
    s = _body(x, v)
    return x.and_(x.eqi(x.call(K_STR, "Len", S=s), 6), *[x.gei(_digit(x, s, i), 0) for i in range(6)])


def hex_lin(x, v):
    s = _body(x, v); ch = []
    for k in range(3):
        c = x.div(x.i2f(x.addi(x.m("Multiply_IntInt", A=_digit(x, s, 2 * k), B="16"), _digit(x, s, 2 * k + 1))), 255.0)
        curve = x.m("MultiplyMultiply_FloatFloat", Base=x.div(x.add(c, 0.055), 1.055), Exp="2.4")
        ch.append(x.m("SelectFloat", A=x.div(c, 12.92), B=curve, bPickA=x.le(c, 0.04045)))
    return x.vec(*ch)


def deck_index(x, v):
    n = x.call(K_STR, "Conv_StringToInt", InString=v)
    ok = x.and_(x.call(K_STR, "EqualEqual_StrStr", A=x.call(K_STR, "Conv_IntToString", InInt=n), B=v), x.gei(n, 1), x.m("LessEqual_IntInt", A=n, B=str(L.PIC_COUNT)))
    return x.seli(ok, n, 0)


def deck_base(x, v):
    unsafe = x.or_(*[x.call(K_STR, "Contains", SearchIn=v, Substring=u, bUseCase="false", bSearchFromEnd="false") for u in SP.UNSAFE])
    n = deck_index(x, v)
    name = x.m("SelectString", A=x.call(K_STR, "Concat_StrStr", A=L.PIC_PREFIX, B=x.call(K_STR, "Conv_IntToString", InInt=n)), B=v, bPickA=x.gti(n, 0))
    return x.m("SelectString", A="", B=name, bPickA=unsafe)


def has_ext(x, v):
    return x.or_(*[x.call(K_STR, "EndsWith", SourceString=v, InSuffix=e, SearchCase=IC) for e in L.PIC_EXT])


BODIES = {"DS_TagKey": tag_key, "DS_TagVal": tag_val, "DS_SpotPose": spot_pose, "DS_SpotHexOk": hex_ok, "DS_SpotHex": hex_lin,
          "DS_SpotIndex": deck_index, "DS_SpotDeck": deck_base, "DS_SpotHasExt": has_ext}
TYPES = {"string": "string", "int": "int", "bool": "bool", "vector": VEC}


def functions():
    out = []
    for name, (_, ins, ot) in SP.BP_FUNCS.items():
        g = G(); x = X(g, "vs")
        g.chain("entry", x.ret(Out=BODIES[name](x, "@entry.%s" % ins[0][0])))
        out.append(fn(name, [param(n, TYPES[t]) for n, t in ins], [param("Out", TYPES[ot])], graph=g, pure=True))
    assert [f["name"] for f in out] == list(SP.BP_FUNCS)
    return out
