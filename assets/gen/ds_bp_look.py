"""The look's pure functions (scripts/deadsk8/look.py) as pure Blueprint functions DS_* of BP_DS_Caller: the deck picture's fit
(DS_DeckFitA, DS_DeckFitB: FitA / FitB of M_DS_Deck for a picture of W x H pixels) and the figure id of a rider by her tags
(DS_FigureId). Same formulas as the reference, numbers read from look.py; scripts/test_ride_kit.py calls them in the kit with
look.kit_cases(). DS_FigureId walks the tags with a ForLoop and keeps its result in the caller's variable FigTmp (a function has no
locals in BPGen)."""
from bpdsl import G, fn, param, K_ARR, K_STR
from ds_expr import X, VEC
from deadsk8 import look as L


def _crop(x, w, h):
    """(portrait, along, across) as look.deck_fit."""
    w1, h1 = x.fmax(w, 1.0), x.fmax(h, 1.0)
    portrait = x.ge(h1, w1)
    r = x.div(x.fmax(w1, h1), x.fmin(w1, h1))
    long_ = x.gt(r, L.ASPECT)
    along = x.sel(long_, x.div(L.ASPECT, r), 1.0)
    across = x.sel(long_, 1.0, x.div(r, L.ASPECT))
    return portrait, along, across


def fit_a(x, w, h):
    portrait, along, across = _crop(x, w, h)
    return x.vsel(portrait, x.vec(0.0, x.mul(across, -1.0), x.add(0.5, x.mul(across, 0.5))),
                  x.vec(along, 0.0, x.sub(0.5, x.mul(along, 0.5))))


def fit_b(x, w, h):
    portrait, along, across = _crop(x, w, h)
    return x.vsel(portrait, x.vec(x.mul(along, -1.0), 0.0, x.add(0.5, x.mul(along, 0.5))),
                  x.vec(0.0, x.mul(across, -1.0), x.add(0.5, x.mul(across, 0.5))))


def f_fit(name, body):
    g = G(); x = X(g, "df")
    g.chain("entry", x.ret(Out=body(x, "@entry.W", "@entry.H")))
    return fn(name, [param("W", "float"), param("H", "float")], [param("Out", VEC)], graph=g, pure=True)


def f_figure_id():
    g = G(); x = X(g, "fi")
    n = x.call(K_ARR, "Array_Length", TargetArray="@entry.Tags")
    lp = x.loop(x.subi(n, 1))
    s = x.call(K_STR, "Conv_NameToString", InName=x.call(K_ARR, "Array_Get", out="Item", TargetArray="@entry.Tags", Index="@%s.Index" % lp))
    b = x.br(x.call(K_STR, "StartsWith", SourceString=s, InPrefix=L.FIGURE_TAG, SearchCase="CaseSensitive"))
    g.chain("entry", x.setv("FigTmp", ""), lp)
    g.chain(lp, b); g.chain(b + ":then", x.setv("FigTmp", x.call(K_STR, "RightChop", SourceString=s, Count=str(len(L.FIGURE_TAG)))))
    g.chain(lp + ":Completed", x.ret(Out=x.var("FigTmp")))
    return fn("DS_FigureId", [param("Tags", "name", "array")], [param("Out", "string")], graph=g, pure=True)


def functions():
    out = [f_fit("DS_DeckFitA", fit_a), f_fit("DS_DeckFitB", fit_b), f_figure_id()]
    assert [f["name"] for f in out] == list(L.BP_FUNCS)
    return out
