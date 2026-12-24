"""Vehicle spots of maps (schema v1, shared by vehicle mods; for map makers see the README): a map places engine TargetPoints tagged
VehicleSpot.DeadSk8 plus Key=Value options; the caller reads them at level start (Scan Spots) and lays down or hangs up a board at each.
Options for DeadSk8: Pose=Ground|Parked|Rack (Parked and unknown = Ground), Color=#RRGGBB (the grip, sRGB), Deck=<n> (Deck_<n> with the
first of look.PIC_EXT that exists) or a file name in the pictures' folder (without an extension the three are tried).
No Deck, or its file is missing: the player's own pictures in turn (BP_DS_Caller Spot Own Pic), the built-in one only without any. Every key and
value is case-insensitive: the cooked game hands an FName back in the first spelling registered.
Plain Python; the pure functions are mirrored as DS_Tag* / DS_Spot* on BP_DS_Caller (assets/gen/ds_bp_vspot.py) and checked in the kit
with kit_cases()."""
import re
from . import look as L, board as B

SPOT_TAG = "VehicleSpot.DeadSk8"
POSE_GROUND, POSE_RACK = 1, 2
HEX = "0123456789abcdef"
UNSAFE = ["/", "\\", ":", ".."]                       # a Deck value never leaves the pictures' folder
_bz = B.bounds()[2]
RACK_Z = (_bz[0] + _bz[1]) / 2.0 * 100.0              # cm: the board's centre above its origin (a Rack point is the centre)


def tag_key(tag):
    """The key of "Key=Value", trimmed and lower case; "" without "="."""
    i = tag.find("=")
    return tag[:max(i, 0)].strip().lower()


def tag_val(tag):
    """The value of "Key=Value", trimmed; "" without "="."""
    i = tag.find("=")
    return tag[i + 1:].strip() if i >= 0 else ""


def spot_pose(val): return POSE_RACK if val.lower() == "rack" else POSE_GROUND


def _hex_body(val): return val[1:] if val.startswith("#") else val


def hex_ok(val):
    s = _hex_body(val)
    return len(s) == 6 and all(HEX.find(c.lower()) >= 0 for c in s)


def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_lin(val):
    """Linear (r, g, b) of #RRGGBB (the engine's FColor -> FLinearColor curve); only meaningful when hex_ok."""
    s = _hex_body(val)
    d = [HEX.find(c.lower()) for c in s[:6].ljust(6, "0")]
    return tuple(_lin((16 * d[2 * k] + d[2 * k + 1]) / 255.0) for k in range(3))


def _atoi(s):
    """FCString::Atoi: leading blanks, a sign, digits; else 0."""
    m = re.match(r"\s*([+-]?\d+)", s)
    return int(m.group(1)) if m else 0


def deck_index(val):
    """1..PIC_COUNT for a plain number ("3"), else 0 ("03", "3.0", "x" are not)."""
    n = _atoi(val)
    return n if str(n) == val and 1 <= n <= L.PIC_COUNT else 0


def deck_base(val):
    """The file (or file name without extension) a Deck value names: Deck_<n> for an index, the value itself for a name, "" for
    nothing or a value that would leave the folder."""
    if any(u in val for u in UNSAFE): return ""
    n = deck_index(val)
    return L.PIC_PREFIX + str(n) if n > 0 else val


def has_ext(name): return any(name.lower().endswith(e) for e in L.PIC_EXT)


S, I, BO, V = "string", "int", "bool", "vector"
BP_FUNCS = {
    "DS_TagKey": (tag_key, [("Tag", S)], S),
    "DS_TagVal": (tag_val, [("Tag", S)], S),
    "DS_SpotPose": (spot_pose, [("Val", S)], I),
    "DS_SpotHexOk": (hex_ok, [("Val", S)], BO),
    "DS_SpotHex": (hex_lin, [("Val", S)], V),
    "DS_SpotIndex": (deck_index, [("Val", S)], I),
    "DS_SpotDeck": (deck_base, [("Val", S)], S),
    "DS_SpotHasExt": (has_ext, [("Name", S)], BO),
}


def kit_cases():
    out = []
    for t in ("Pose=Rack", "pose=rack", " Color = #C83A2E ", "Deck=3", "VehicleSpot.DeadSk8", "=x", "Id=a=b", "", "Variant="):
        out += [("DS_TagKey", (t,), tag_key(t)), ("DS_TagVal", (t,), tag_val(t))]
    for v in ("Rack", "rack", "RACK", "Ground", "Parked", "", "Racks"):
        out.append(("DS_SpotPose", (v,), spot_pose(v)))
    for v in ("#C83A2E", "c83a2e", "#ffffff", "#000000", "#0a0B0c", "#12345", "#1234567", "12345g", "", "#"):
        out.append(("DS_SpotHexOk", (v,), hex_ok(v)))
        if hex_ok(v): out.append(("DS_SpotHex", (v,), hex_lin(v)))
    for v in ("3", "30", "100", "101", "0", "03", "-2", "3.0", "x", "", "Deck_3.png", "my board.jpg", "../x.png", "a/b.png", "C:x.png", "Deck_7"):
        out += [("DS_SpotIndex", (v,), deck_index(v)), ("DS_SpotDeck", (v,), deck_base(v))]
    for v in ("Deck_3.png", "a.JPG", "b.jpeg", "Deck_3", "x.gif", ""):
        out.append(("DS_SpotHasExt", (v,), has_ext(v)))
    return out
