"""W_DS_Diag: the on-screen panel of the stage 0 probe (PrintString shows nothing in the shipping game): a dark box top left with
one text block; SetLines(Lines) puts the text. Built like an earlier map's climb diagnostic panel."""
from bpdsl import G, blueprint, fn, param, w, K_TXT, E_TEXT, E_USERWIDGET, E_BORDER
from deadsk8 import names


def panel():
    tree = w("/Script/UMG.Overlay", "Root", children=[
        w(E_BORDER, "Box", props={"BrushColor": "(R=0.0,G=0.0,B=0.0,A=0.75)", "Padding": "(Left=10,Top=6,Right=10,Bottom=6)", "Visibility": "HitTestInvisible"},
          slot={"HorizontalAlignment": "HAlign_Left", "VerticalAlignment": "VAlign_Top", "Padding": "(Left=12,Top=12,Right=0,Bottom=0)"},
          children=[w(E_TEXT, "Label", props={"Text": "DeadSk8 probe", "Font": "(Size=12)", "ColorAndOpacity": "(SpecifiedColor=(R=1,G=1,B=0.6,A=1))"})])])
    g = G(); g.get("gl", "Label"); g.call("tx", K_TXT, "Conv_StringToText", inp={"InString": "@entry.Lines"})
    g.call("st", E_TEXT, "SetText", inp={"self": "@gl.Label", "InText": "@tx.ReturnValue"}); g.chain("entry", "st")
    return blueprint(names.DIAG, E_USERWIDGET, widget_tree=tree, functions=[fn("SetLines", [param("Lines", "string")], graph=g)])
