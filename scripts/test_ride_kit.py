"""Editor test (AltUI edtest.sh, after BPGen built the animations and 93_deadsk8.json): every pure function DS_* of BP_DS_Board against
its Python reference in scripts/deadsk8/ride.py and pose.py on all of ride.kit_cases() + pose.kit_cases(), called on the class default
object. Tolerance 0.01 for
numbers, 0.05 per component for vectors, 0.001 for unit vectors (ride.UNIT_FUNCS), exact for bools. Then the class defaults the
caller relies on (board starts unmounted with Cmd 0; caller without board), and the rider's three animations: on the game's
skeleton, their lengths ((frames - 1) / FPS, the time of the last key) and A_DS_Ride's two heel curves.
Stage 2: the look's pure functions DS_DeckFitA / DS_DeckFitB / DS_FigureId of BP_DS_Caller against look.kit_cases(); the caller implements
BPI_AltUIMod and BPI_AltUIModFigure and answers AltUI with its defaults (Jodi: keys J / F6, "Like Jodi" 1 and greyed, the built-in
picture, the default grip); SG_DeadSk8's keys; AltUI's two tables on AltUI's row structs with exactly ui.py's rows, cell by cell;
the board starts without a look (LookRev -1, LookFig "?"). Stage 5: carry.kit_cases() (key on the caller, tables on the board), the
spot loads, the three new animations (lengths, skeleton, no curves). Stage 7: sound.kit_cases() on the board; the waves and their
attenuation load; SoundVol 1 on the board, the caller and the save game; Get AltUI Value Volume 1. 0.2.0 task 7b: stamp.kit_cases() on
the board (BOARD_FUNCS) and the caller; W_DS_Stamp and the word textures load; the stamp's settings' defaults answer AltUI."""
import collections, os, re, sys
import unreal
W = os.environ.get("DEADSK8_DEV") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(W, "scripts"), os.path.join(os.environ["ALTUI_DEV"], "tests", "editor"), os.path.join(os.environ["ALTUI_DEV"], "assets", "gen")]
from deadsk8 import names, ride as R, pose as P, look as L, ui as UI, carry as C, sound as SN, spots as SPT, settings as ST, stamp as SM
import modui as MU
from deadsk8.anims import CURVES
from edtest_lib import report, expect, run
from kit_call import call_pure


def _arg(v):
    if isinstance(v, tuple): return unreal.Vector(*v)
    if isinstance(v, list): return [unreal.Name(t) for t in v]
    return v


def _same(got, want, fn):
    if isinstance(want, tuple):
        tol = 0.001 if fn in R.UNIT_FUNCS else 0.05
        return all(abs(a - b) < tol for a, b in zip((got.x, got.y, got.z), want))
    if isinstance(want, bool): return bool(got) is want
    if isinstance(want, str): return str(got) == want
    return abs(got - want) < 0.01


def _show(v): return "(%.4f, %.4f, %.4f)" % (v.x, v.y, v.z) if isinstance(v, unreal.Vector) else repr(v)


def _has(o, n):
    try: prop(o, n); return True
    except KeyError: return False


def prop(o, n):
    snake = "".join("_" + c.lower() if c.isupper() and i else c.lower() for i, c in enumerate(n))
    for pn in (n, snake):
        try: return o.get_editor_property(pn)
        except Exception: pass
    raise KeyError(n)


def fields(line): return dict(m.groups() for m in re.finditer(r"(\w+)=(\S+)", line))


def anim_checks():
    for path, frames, curves in [(names.ANIM_RIDE, P.TOTAL, CURVES)] + \
            [(p_, n, ()) for p_, (_, n) in zip((names.ANIM_STUMBLE, names.ANIM_FALL), P.FALLS)] + \
            [(names.ANIM_PICK, C.PICK_FRAMES, ()), (names.ANIM_CARRY, 2, ()), (names.ANIM_DROP, C.DROP_FRAMES, ())]:          # stage 5
        nm = path.rsplit("/", 1)[1]; a = unreal.load_asset(path)
        if not report("anim %s exists" % nm, a is not None): continue
        f = fields(unreal.BPGenAnimLib.describe_anim(a)[0])
        expect("anim %s skeleton" % nm, f.get("skeleton"), names.obj(names.SKELETON))
        want = (frames - 1) / float(P.FPS)
        report("anim %s length" % nm, abs(float(f["length"]) - want) < 1e-3, "%s vs %s" % (f["length"], want))
        cn = {str(c) for c in unreal.AnimationLibrary.get_animation_curve_names(a, unreal.RawCurveTrackTypes.RCT_FLOAT)}
        expect("anim %s curves" % nm, sorted(cn), sorted(curves))


LOC = re.compile(r'^(?:NSLOCTEXT|LOCTEXT)\(.*"((?:[^"\\]|\\.)*)"\)$|^INVTEXT\("((?:[^"\\]|\\.)*)"\)$')


def one(v): return v[0] if isinstance(v, tuple) and len(v) == 1 else v


def cell(raw, want):
    """An exported table cell in the type of the expected value (as an earlier vehicle mod's UI kit test)."""
    s = str(raw)
    if isinstance(want, bool): return s.lower() == "true"
    if isinstance(want, int): return int(float(s)) if float(s) == int(float(s)) else float(s)   # a float column (Min) given as int
    if isinstance(want, float): return round(float(s), 4)
    m = LOC.match(s)
    if m: return m.group(1) if m.group(1) is not None else m.group(2)
    s = s[1:-1] if len(s) > 1 and s[0] == s[-1] == '"' else s
    if want.startswith("/Game/") and "'" in s: s = s.split("'")[1]          # a soft reference exported as Class'/Game/...'
    return s


def key_name(k): return str(unreal.InputLibrary.key_get_display_name(k))


def look_checks(caller, board):
    bad = []
    for fn, args, want in L.kit_cases():
        got = one(call_pure(caller, fn, tuple(_arg(a) for a in args)))
        if isinstance(got, tuple): got = got[-1]          # an array parameter is passed by reference: Python returns it before the output
        if not _same(got, want, fn): bad.append("%s%r -> %s, want %r" % (fn, args, _show(got), want))
    for i, b in enumerate(bad[:20]): unreal.log_warning("EDTEST info look deviation %02d %s" % (i + 1, b))
    unreal.log_warning("EDTEST info look cases run %d, deviations %d" % (len(L.kit_cases()), len(bad)))
    expect("look cases wrong", len(bad), 0)
    sl = unreal.SystemLibrary
    report("caller implements BPI_AltUIMod", sl.does_implement_interface(caller, unreal.load_class(None, MU.INTERFACE_CLASS)))
    report("caller implements BPI_AltUIModFigure", sl.does_implement_interface(caller, unreal.load_class(None, MU.FIGURE_INTERFACE_CLASS)))
    expect("Get AltUI Key " + UI.CALL_KEY, key_name(one(call_pure(caller, MU.GET_KEY, (unreal.Name(UI.CALL_KEY),)))), "J")
    expect("Get AltUI Value LikeJodi (Jodi)", round(one(call_pure(caller, MU.GET_VALUE, (unreal.Name(UI.LIKE_JODI),))), 3), UI.like_jodi_value("", {}))
    for k in UI.KEYS[1:]:                                # 0.2.0: every board key is a Key field
        expect("Get AltUI Key " + k, key_name(one(call_pure(caller, MU.GET_KEY, (unreal.Name(k),)))), UI.DISPLAY[UI.KEY_DEFAULT[k]])
    for k in (UI.LIKE_JODI, UI.PICTURE, UI.GRIP, UI.CALL_KEY, UI.TEAR, UI.HURT):
        expect("Get AltUI Greyed %s (Jodi)" % k, bool(one(call_pure(caller, MU.GET_GREYED, (unreal.Name(k),)))), UI.greyed(k, "", {}))
    expect("Get AltUI Text Deck (Jodi)", str(one(call_pure(caller, MU.GET_TEXT, (unreal.Name(UI.PICTURE),)))), "")
    call_pure(caller, "Help Texts", ())                # 0.2.0: Load Settings builds them in the game (keys bound); here directly
    for k, t in UI.HELP_TEXT.items():                    # play test 2: the tab "Controls"
        expect("Get AltUI Text " + k, str(one(call_pure(caller, MU.GET_TEXT, (unreal.Name(k),)))), t)
    c = one(call_pure(caller, MU.GET_COLOR, (unreal.Name(UI.GRIP),)))
    expect("Get AltUI Color Grip (Jodi)", tuple(round(v, 4) for v in (c.r, c.g, c.b)), tuple(round(v, 4) for v in L.GRIP_DEFAULT))
    sg = unreal.get_default_object(unreal.load_class(None, names.SG_CLASS))
    expect("save game key", key_name(prop(sg, "CallKey")), "J")
    for k in UI.KEYS[1:]: expect("save game key " + k, key_name(prop(sg, k)), UI.DISPLAY[UI.KEY_DEFAULT[k]])     # 0.2.0: old saves load these
    expect("save game options", (round(float(prop(sg, UI.TOP)), 3), round(float(prop(sg, UI.TURN)), 3)) + tuple(bool(prop(sg, v)) for _, v, _, _ in UI.TOGGLES),
           (ST.TOP_MS_DEFAULT, ST.TURN_PCT_DEFAULT) + tuple(d for _, _, _, d in UI.TOGGLES))
    expect("save game camera zoom", round(float(prop(sg, UI.CAM_ZOOM)), 3), ST.CAM_ZOOM_DEFAULT)      # 2026-12-18: old saves load 1.0
    expect("board camera defaults", (bool(prop(board, "CamFollowOn")), round(float(prop(board, UI.CAM_ZOOM)), 3)), (True, ST.CAM_ZOOM_DEFAULT))
    # play test 3: the panel key is no setting: not in the save game; the caller keeps F6, live only with the diag file
    expect("save game has no panel key", _has(sg, "DiagKey"), False)
    expect("caller panel key / allowed", (key_name(prop(caller, UI.DIAG_KEY)), bool(prop(caller, "DiagAllowed"))), ("F6", False))
    expect("board starts without a look", (int(prop(board, "LookRev")), str(prop(board, "LookFig")), bool(prop(board, "LookDirty"))), (-1, "?", False))
    report("T_DS_DeckDefault loads", unreal.load_asset(names.TEX_DECK_DEFAULT) is not None)
    lib = unreal.DataTableFunctionLibrary
    for t, struct, want in ((MU.ENTRIES_TABLE, MU.ENTRY_STRUCT, UI.entry_rows(names.CALLER_CLASS)), (MU.FIELDS_TABLE, MU.FIELD_STRUCT, UI.field_rows())):
        dt = unreal.load_asset(names.ROOT + "/" + t)
        if not report(t + " exists", dt is not None): continue
        expect(t + " row struct", dt.get_editor_property("row_struct").get_path_name(), names.obj(struct))
        rows = [str(n) for n in lib.get_data_table_row_names(dt)]
        expect(t + " rows", sorted(rows), sorted(want))
        for col in sorted({c for r in want.values() for c in r}):
            vals = dict(zip(rows, lib.get_data_table_column_as_string(dt, col)))
            for r, cols in sorted(want.items()):
                if col not in cols: continue
                v = cols[col]
                expect("%s %s.%s" % (t, r, col), cell(vals.get(r), v), round(v, 4) if isinstance(v, float) else v)


def carry_checks(board, caller):
    """Stage 5: carry.kit_cases() on the caller (the key) and the board (the pick and drop tables); the spot loads; the board starts free."""
    bad = []; n = 0
    for fn, args, want in C.kit_cases():
        got = one(call_pure(caller if fn in C.CALLER_FUNCS else board, fn, tuple(_arg(a) for a in args))); n += 1
        if not _same(got, want, fn): bad.append("%s%r -> %s, want %r" % (fn, args, _show(got), want))
    for i, b in enumerate(bad[:20]): unreal.log_warning("EDTEST info carry deviation %02d %s" % (i + 1, b))
    unreal.log_warning("EDTEST info carry cases run %d, deviations %d" % (n, len(bad)))
    expect("carry cases wrong", len(bad), 0)
    report("BP_DS_BoardSpot loads", unreal.load_class(None, names.SPOT_CLASS) is not None)
    expect("board starts free", (int(prop(board, "CarryPh")), prop(board, "Carrier") is None), (0, True))
    expect("caller key idle", round(float(prop(caller, "CallT")), 3), -1.0)


def spot_checks(caller, board):
    """Vehicle spots (2026-12-15): spots.kit_cases() on the caller; the board starts free (not racked, no fixed look, no spot's)."""
    bad = []
    for fn, args, want in SPT.kit_cases():
        got = one(call_pure(caller, fn, tuple(_arg(a) for a in args)))
        if not _same(got, want, fn): bad.append("%s%r -> %s, want %r" % (fn, args, _show(got), want))
    for i, b in enumerate(bad[:20]): unreal.log_warning("EDTEST info spot deviation %02d %s" % (i + 1, b))
    unreal.log_warning("EDTEST info spot cases run %d, deviations %d" % (len(SPT.kit_cases()), len(bad)))
    expect("spot cases wrong", len(bad), 0)
    expect("board starts not racked", (bool(prop(board, "Racked")), bool(prop(board, "LookFixed")), bool(prop(board, "FromSpot"))), (False, False, False))


def stamp_checks(board, caller):
    """0.2.0 task 7b: the stamp's kernel on the board and the caller, exact for ints; its widget and textures; its settings."""
    bad = []; n = 0
    for fn, args, want in SM.kit_cases():
        got = one(call_pure(board if fn in SM.BOARD_FUNCS else caller, fn, tuple(_arg(a) for a in args))); n += 1
        ok = (got == want) if isinstance(want, int) and not isinstance(want, bool) else _same(got, want, fn)
        if not ok: bad.append("%s%r -> %s, want %r" % (fn, args, _show(got), want))
    for i, b in enumerate(bad[:20]): unreal.log_warning("EDTEST info stamp deviation %02d %s" % (i + 1, b))
    unreal.log_warning("EDTEST info stamp cases run %d, deviations %d" % (n, len(bad)))
    expect("stamp cases wrong", len(bad), 0)
    report("W_DS_Stamp loads", unreal.load_class(None, names.STAMP_CLASS) is not None)
    for p in names.STAMP_TEX:
        t = unreal.load_asset(p); report(p.rsplit("/", 1)[1] + " loads", t is not None and t.blueprint_get_size_y() == SM.TEX_H)
    expect("board stamp count", (int(prop(board, "StampSeq")), int(prop(board, "StampWords"))), (0, 0))
    expect("Get AltUI Value stamp (on, size, top)", tuple(round(one(call_pure(caller, MU.GET_VALUE, (unreal.Name(k),))), 3)
                                                         for k in (UI.STAMP_ON, UI.STAMP_SIZE, UI.STAMP_TOP)),
           (1.0 if SM.ON_DEFAULT else 0.0, SM.SIZE_DEFAULT, SM.TOP_DEFAULT))
    c = one(call_pure(caller, MU.GET_COLOR, (unreal.Name(UI.STAMP_COLOR),)))
    expect("Get AltUI Color StampColor", tuple(round(v, 4) for v in (c.r, c.g, c.b)), SM.COLOR)
    for k in UI.STAMP_KEYS: expect("Get AltUI Greyed %s (Jodi)" % k, bool(one(call_pure(caller, MU.GET_GREYED, (unreal.Name(k),)))), False)
    sg = unreal.get_default_object(unreal.load_class(None, names.SG_CLASS))
    expect("save game stamp", (bool(prop(sg, UI.STAMP_ON)), round(float(prop(sg, UI.STAMP_SIZE)), 3), round(float(prop(sg, UI.STAMP_TOP)), 3)),
           (SM.ON_DEFAULT, SM.SIZE_DEFAULT, SM.TOP_DEFAULT))


def main():
    cls = unreal.load_class(None, names.BOARD_CLASS); report("BP_DS_Board loads", cls is not None)
    cdo = unreal.get_default_object(cls)
    cases = R.kit_cases() + P.kit_cases(); bad = []
    compared = collections.Counter(); want_n = collections.Counter(c[0] for c in cases)
    for fn, args, want in cases:
        got = call_pure(cdo, fn, tuple(_arg(a) for a in args))
        if isinstance(got, tuple) and len(got) == 1: got = got[0]
        if got is None or isinstance(got, tuple): bad.append("%s%r -> no single output (%r)" % (fn, args, got)); continue
        compared[fn] += 1
        if not _same(got, want, fn): bad.append("%s%r -> %s, want %r" % (fn, args, _show(got), want))
    for i, b in enumerate(bad[:20]): unreal.log_warning("EDTEST info ride deviation %02d %s" % (i + 1, b))
    unreal.log_warning("EDTEST info ride cases run %d, deviations %d" % (sum(compared.values()), len(bad)))
    expect("ride cases compared per function", dict(compared), dict(want_n))
    expect("ride functions covered", sorted({c[0] for c in cases}), sorted(set(R.BP_FUNCS) | set(P.BP_FUNCS)))
    expect("ride cases wrong", len(bad), 0)
    caller = unreal.get_default_object(unreal.load_class(None, names.CALLER_CLASS))
    carry_checks(cdo, caller)
    expect("board starts unmounted", (bool(prop(cdo, "Mounted")), int(prop(cdo, "Cmd")), bool(prop(cdo, "Airborne"))), (False, 0, False))
    caller = unreal.get_default_object(unreal.load_class(None, names.CALLER_CLASS))
    report("caller has no board", prop(caller, "Board") is None)
    look_checks(caller, cdo)
    report("W_DS_Diag loads", unreal.load_class(None, names.DIAG_CLASS) is not None)
    report("W_DS_Balance loads", unreal.load_class(None, names.BALANCE_CLASS) is not None)                 # stage 4
    expect("board starts without a grind", (int(prop(cdo, "Grind")), int(prop(cdo, "Hold")), bool(prop(cdo, "GrindLock"))), (0, 0, False))
    anim_checks()
    sound_checks(cdo, caller)
    spot_checks(caller, cdo)
    stamp_checks(cdo, caller)


def sound_checks(board, caller):
    """Stage 7: the sound kernel on the board, the waves, the volume's defaults."""
    bad = []; n = 0
    for fn, args, want in SN.kit_cases():
        got = one(call_pure(board, fn, tuple(_arg(a) for a in args))); n += 1
        if not _same(got, want, fn): bad.append("%s%r -> %s, want %r" % (fn, args, _show(got), want))
    for i, b in enumerate(bad[:20]): unreal.log_warning("EDTEST info sound deviation %02d %s" % (i + 1, b))
    unreal.log_warning("EDTEST info sound cases run %d, deviations %d" % (n, len(bad)))
    expect("sound cases wrong", len(bad), 0)
    for s in SN.SOUNDS:
        w = unreal.load_asset(SN.path(s.name))
        report("%s is a looping=%s SoundWave" % (s.name, s.loop), isinstance(w, unreal.SoundWave) and bool(w.get_editor_property("looping")) == s.loop)
    report("ATT_DS_Board loads", unreal.load_asset(SN.att_path()) is not None)
    expect("board SoundVol", round(float(prop(board, "SoundVol")), 3), 1.0)
    expect("caller SoundVol", round(float(prop(caller, "SoundVol")), 3), 1.0)
    sg = unreal.get_default_object(unreal.load_class(None, names.SG_CLASS))
    expect("save game SoundVol", round(float(prop(sg, "SoundVol")), 3), 1.0)
    expect("Get AltUI Value Volume", round(one(call_pure(caller, MU.GET_VALUE, (unreal.Name(UI.VOLUME),))), 3), 1.0)


run(main)
