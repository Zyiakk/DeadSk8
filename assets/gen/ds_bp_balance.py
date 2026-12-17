"""W_DS_Balance (stage 4): the balance bar of a grind or a manual. A canvas that takes no clicks, anchored low in the middle of the
screen: a dark bar (Back), a mark in its middle (Mid), red stops at both ends (EndL, EndR) and the marker (Mark) that the board moves
along the bar. Set Balance(B, Tint): the marker B (-1 .. 1) of the half bar to the side, in the tint. BP_DS_Board keeps it in the
viewport only while its player rider grinds or rides a manual (Balance Hud)."""
from bpdsl import G, blueprint, fn, param, w, K_MATH, E_USERWIDGET, E_WIDGET, E_BORDER
from deadsk8 import names

U_CANVAS = "/Script/UMG.CanvasPanel"
COLOR = "struct:/Script/CoreUObject.LinearColor"
SET_BALANCE = "Set Balance"
ANCHOR = (0.5, 0.78)              # share of the screen: middle, low (above the game's own bars)
BAR = (360.0, 12.0)               # Slate units: the bar ...
HALF = BAR[0] / 2.0               # ... the marker moves this far either way at |B| = 1
MARK = (10.0, 28.0)
STOP = (4.0, 24.0)


def _box(name, size, at, color):
    layout = ("(Anchors=(Minimum=(X=%r,Y=%r),Maximum=(X=%r,Y=%r)),Offsets=(Left=%r,Top=0.0,Right=%r,Bottom=%r),Alignment=(X=0.5,Y=0.5))"
              % (ANCHOR[0], ANCHOR[1], ANCHOR[0], ANCHOR[1], at, size[0], size[1]))
    return w(E_BORDER, name, props={"BrushColor": "(R=%r,G=%r,B=%r,A=%r)" % color, "Visibility": "HitTestInvisible"},
             slot={"LayoutData": layout, "bAutoSize": False})


def widgets():
    return [_box("Back", BAR, 0.0, (0.0, 0.0, 0.0, 0.55)), _box("Mid", (2.0, 20.0), 0.0, (1.0, 1.0, 1.0, 0.5)),
            _box("EndL", STOP, -HALF, (0.85, 0.12, 0.08, 0.9)), _box("EndR", STOP, HALF, (0.85, 0.12, 0.08, 0.9)),
            _box("Mark", MARK, 0.0, (1.0, 1.0, 1.0, 1.0))]


def f_set_balance():
    g = G()
    g.get("gm", "Mark"); g.get("gn", "Mark")
    g.call("bx", K_MATH, "Multiply_FloatFloat", inp={"A": "@entry.B", "B": repr(HALF)})
    g.call("v2", K_MATH, "MakeVector2D", inp={"X": "@bx.ReturnValue", "Y": "0.0"})
    g.call("tr", E_WIDGET, "SetRenderTranslation", inp={"self": "@gm.Mark", "Translation": "@v2.ReturnValue"})
    g.call("tc", E_BORDER, "SetBrushColor", inp={"self": "@gn.Mark", "InBrushColor": "@entry.Tint"})
    g.chain("entry", "tr", "tc")
    return fn(SET_BALANCE, [param("B", "float"), param("Tint", COLOR)], graph=g)


def widget_bp():
    tree = w(U_CANVAS, "Root", props={"Visibility": "HitTestInvisible"}, children=widgets())
    return blueprint(names.BALANCE, E_USERWIDGET, widget_tree=tree, functions=[f_set_balance()])
