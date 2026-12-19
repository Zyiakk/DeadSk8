"""Calling Blueprint functions on a class default object from editor Python (shared by the kit tests): call_method treats the
compiler's temporaries of pure nodes (CallFunc_*_ReturnValue) as inputs; call_pure fills them with dummies of their type."""
import re
import unreal

# call_method treats every property of a Blueprint function as an input, also the temporaries the compiler makes for the pure
# nodes inside it (CallFunc_*_ReturnValue, K2Node_DynamicCast_*: locals, not parameters); a pure function without such locals does not exist. The
# temporaries get a dummy of their type (the function overwrites them before reading them); names and types come from the
# TypeErrors of the Python wrapper and are kept per function.
_TEMPS = {}
TEMP_PREFIXES = ("call_func_", "k2_node_", "temp_")   # pure calls' return values; casts' outputs (K2Node_DynamicCast_AsX, _bSuccess); macros' locals (ForLoop: Temp_int_Variable)
_DUMMY = {"FloatProperty": 0.0, "BoolProperty": False, "IntProperty": 0, "StrProperty": "", "NameProperty": "None",
          "Vector": unreal.Vector(0, 0, 0), "Vector2D": unreal.Vector2D(0, 0), "Rotator": unreal.Rotator(0, 0, 0), "LinearColor": unreal.LinearColor(0, 0, 0, 0),
          "ObjectProperty": None, "ClassProperty": None, "ArrayProperty": [],
          "TextProperty": unreal.Text("")}     # 0.2.0: Key_GetDisplayName (Help Texts) returns a Text     # ArrayProperty: a make-array node's temporary (traces' ActorsToIgnore)


def call_pure(obj, fn, args):
    kw = _TEMPS.setdefault(fn, {})
    for _ in range(3000):                       # two tries per temporary at most (missing, then its type); Test Spot has hundreds
        try: return obj.call_method(fn, args, kw)
        except TypeError as e:
            msg = str(e)
            m = re.search(r"required argument '(\w+)' \(pos \d+\) not found", msg)
            if m and m.group(1).startswith(TEMP_PREFIXES): kw[m.group(1)] = 0.0; continue
            m = re.search(r"Failed to convert parameter '((?:call_func_|k2_node_|temp_)\w+)'.*?\((\w+Property)\)(?:.*?as '(\w+)')?", msg, re.S)
            want = m and (m.group(3) if m.group(2) == "StructProperty" else m.group(2))
            if not m or want not in _DUMMY or (m.group(1) in kw and kw[m.group(1)] is _DUMMY[want]): raise
            kw[m.group(1)] = _DUMMY[want]
    raise RuntimeError("%s: too many temporaries" % fn)
