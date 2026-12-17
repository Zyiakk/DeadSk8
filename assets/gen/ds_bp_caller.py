"""BP_DS_Caller: the actor the Blueprint Loader spawns once per map. The call key (a fresh press): on the board it orders it to let her
off (CMD_LEAVE; the board stays and rolls out); before a lying board (closer than MOUNT_R, slower than MOUNT_MAX, on the ground, nobody
on it: hers or one put down) it orders it to take her (Rider, Cmd = CMD_MOUNT) and that board is hers from then on; otherwise a new one
is spawned on the ground and her old board goes (CMD_GONE, only then) SPAWN_AHEAD in front of her, its +Y along her facing (yaw = hers
- 90: she steps on from the heel side), and takes her. The diagnostic key switches the panel (DiagOn, mirrored onto her board every tick).
Only variables of the board are touched, never its functions. In the menus there is no Jodi: the cast fails and the key does nothing.
Stage 2: the keys are settings; the looks per figure (PicOf, GripOf, OwnOf, by figure id, "" = Jodi) live in SG_DeadSk8. Every tick
Sync Looks hands each board with a rider the look of that rider (Dress: picture loaded once per file and kept in PicCache, its fit,
the grip colour) when the rider's figure or the settings' revision LookRev differ from what the board shows. BPI_AltUIMod and
BPI_AltUIModFigure make the AltUI page (scripts/deadsk8/ui.py): Fig is the figure AltUI announced last. A missing picture folder is
created on the first start by writing the built-in picture into it (look.EXAMPLE_FILE)."""
import modui as mu
from bpdsl import G, blueprint, fn, param, var, K_GS, K_SYS, K_STR, K_MAP, K_ARR, E_ACTOR, P_JODI
from ds_expr import X, num, E_PC, K_IN
from ds_bp_board import CMD_MOUNT, CMD_LEAVE, CMD_GONE, CMD_PICK, CMD_DROP, CMD_STOW, CMD_LEAVE_PICK, CARRY_NONE, CARRY_ON, P_ITEMCOMP_C
import ds_bp_look, ds_bp_carry, ds_bp_vspot
from ds_bp_escort import ESC_COUNTS
from deadsk8 import names, settings as ST, ride as R, look as L, ui as UI, carry as C, spots as SP
from bpdsl import P_CPB, P_CB
E_INSET = "/Script/Engine.InputSettings"; S_ACTMAP = "/Script/Engine.InputActionKeyMapping"
E_NAVMOVE = "/Script/Engine.NavMovementComponent"
USE_ACTION = "Use"               # the game's action of E (DefaultInput.ini): its keys are read from the input settings (rebinding counts)

K_PATHS = "/Script/Engine.BlueprintPathsLibrary"; K_REND = "/Script/Engine.KismetRenderingLibrary"
E_CANVAS = "/Script/Engine.Canvas"; E_TEX2D = "/Script/Engine.Texture2D"
LIN = "struct:/Script/CoreUObject.LinearColor"
CAST_BOARD = "AsBP DS Board"
DECK_DEFAULT = names.obj(names.TEX_DECK_DEFAULT)
GRIP0 = "(R=%r,G=%r,B=%r,A=1.0)" % tuple(L.GRIP_DEFAULT)
# saved settings (SG_DeadSk8 and the caller): (name, type, container, value type, default)
# play test 3: the diagnostic key is no setting any more (no field, not saved; an old save's DiagKey is skipped on load)
SETTINGS = [("CallKey", ST.KEY, "", None, ST.KEY_CALL),
            ("SoundVol", "float", "", None, "1.0"),           # stage 7: "Sound volume" (all boards)
            ("PicOf", "string", "map", "string", None), ("GripOf", "string", "map", LIN, None), ("OwnOf", "string", "map", "bool", None)]


def _settings_vars(): return [var(n, t, c, default=d, value_type=vt) for n, t, c, vt, d in SETTINGS]


def save_game(): return blueprint(names.SG, "/Script/Engine.SaveGame", variables=_settings_vars())


def _pc(x): return x.call(K_GS, "GetPlayerController", PlayerIndex="0")
def _jodi(x): return x.call(K_GS, "GetPlayerCharacter", PlayerIndex="0")
def _eq(x, key, k): return x.m("EqualEqual_NameName", A=key, B=k)
def _bvar(x, n, board): return x.var(n, cls=names.BOARD, obj=board)
def _find(x, m, key):
    i = x.nid("mf"); x.g.call(i, K_MAP, "Map_Find", inp={"TargetMap": x.var(m), "Key": key}); return "@%s.Value" % i, "@%s.ReturnValue" % i


def _own(x, fig):
    """A look of her own: Jodi always, a follower when OwnOf holds true for her."""
    v, ok = _find(x, "OwnOf", fig)
    return x.or_(x.call(K_STR, "IsEmpty", InString=fig), x.and_(ok, v))


def _eff(x, fig):
    """The figure whose values a figure's board shows: herself with a look of her own, else Jodi ("")."""
    return x.m("SelectString", A=fig, B="", bPickA=_own(x, fig))


def _pic(x, key):
    v, ok = _find(x, "PicOf", key); return x.m("SelectString", A=v, B="", bPickA=ok)


def _grip(x, key):
    v, ok = _find(x, "GripOf", key); return x.m("SelectColor", A=v, B=GRIP0, bPickA=ok)


# ---------------------------------------------------------------------------------------------------------------- settings
def f_load_settings():
    g = G(); x = X(g, "ls")
    ex = x.do(K_GS, "DoesSaveGameExist", SlotName=names.SAVE_SLOT, UserIndex="0"); b = x.br("@%s.ReturnValue" % ex)
    ld = x.do(K_GS, "LoadGameFromSlot", SlotName=names.SAVE_SLOT, UserIndex="0")
    g.cast("ls_cast", names.SG, "@%s.ReturnValue" % ld, pure=False, miss="ignore")
    sg = "@ls_cast.AsSG DeadSk8"
    sets = [x.setv(n, x.var(n, cls=names.SG, obj=sg)) for n, *_ in SETTINGS]
    # play test 3: the panel key (F6) works only while Saved/SaveGames/<DIAG_FILE> exists (ours; no player has it)
    dg = x.setv("DiagAllowed", x.call(K_PATHS, "FileExists", InPath=x.call(K_STR, "Concat_StrStr", A=x.call(K_PATHS, "ProjectSavedDir"),
                                                                            B="SaveGames/%s" % ST.DIAG_FILE)))
    g.chain("entry", dg, ex, b); g.chain(b + ":then", ld, "ls_cast", *sets, x.setv("LookRev", x.addi(x.var("LookRev"), 1)))
    return fn("Load Settings", graph=g)


def f_save_settings():
    g = G(); x = X(g, "ss")
    mk = x.do(K_GS, "CreateSaveGameObject", SaveGameClass=names.SG_CLASS); sg = "@%s.ReturnValue" % mk
    sets = [x.setv(n, x.var(n), cls=names.SG, obj=sg) for n, *_ in SETTINGS]
    g.chain("entry", mk, *sets, x.do(K_GS, "SaveGameToSlot", SaveGameObject=sg, SlotName=names.SAVE_SLOT, UserIndex="0"))
    return fn("Save Settings", graph=g)


def f_save_soon():
    g = G(); x = X(g, "sn")
    g.chain("entry", x.setv("SaveDue", True), x.timer("Save Now", ST.SAVE_SOON))     # a new timer on the same event restarts it
    return fn("Save Soon", graph=g)


def f_changed():
    """A look setting changed: every board with a rider is dressed anew at the next tick."""
    g = G(); x = X(g, "lc"); g.chain("entry", x.setv("LookRev", x.addi(x.var("LookRev"), 1)))
    return fn("Look Changed", graph=g)


# ---------------------------------------------------------------------------------------------------------------- pictures
def _pic_dir(x):
    return x.call(K_STR, "Concat_StrStr", A=x.call(K_PATHS, "ProjectSavedDir"), B="SaveGames/%s/" % L.PIC_FOLDER)


def f_pic_tex():
    """The texture of a picture file name: "" -> the built-in one; else from PicCache, else imported from the folder (FileExists first)
    and kept; a missing or unreadable file -> the built-in one (not kept: the player may add it later)."""
    g = G(); x = X(g, "pt")
    be = x.br(x.call(K_STR, "IsEmpty", InString="@entry.Name"))
    cv, cok = _find(x, "PicCache", "@entry.Name"); bc = x.br(cok)
    path = x.call(K_STR, "Concat_StrStr", A=_pic_dir(x), B="@entry.Name")
    bx = x.br(x.call(K_PATHS, "FileExists", InPath=path))
    imp = x.do(K_REND, "ImportFileAsTexture2D", Filename=path); tex = "@%s.ReturnValue" % imp
    bv = x.br(x.call(K_SYS, "IsValid", Object=tex))
    add = x.do(K_MAP, "Map_Add", TargetMap=x.var("PicCache"), Key="@entry.Name", Value=tex)
    g.chain("entry", be); g.chain(be + ":then", x.ret(Tex=DECK_DEFAULT))
    g.chain(be + ":else", bc); g.chain(bc + ":then", x.ret(Tex=cv))
    g.chain(bc + ":else", bx); g.chain(bx + ":then", imp, bv); g.chain(bx + ":else", x.ret(Tex=DECK_DEFAULT))
    g.chain(bv + ":then", add, x.ret(Tex=tex)); g.chain(bv + ":else", x.ret(Tex=DECK_DEFAULT))
    return fn("Pic Tex", [param("Name", "string")], [param("Tex", "object:" + E_TEX2D)], graph=g)


def f_ensure_folder():
    """The pictures' folder: when it is missing, the built-in picture is drawn into a render target and exported into it as
    look.EXAMPLE_FILE (the export makes the folder); a name AltUI does not offer as a chip."""
    g = G(); x = X(g, "ef")
    d = _pic_dir(x)
    b = x.br(x.not_(x.call(K_PATHS, "DirectoryExists", InPath=d)))
    w, h = L.DECK_DEFAULT_PX
    rt = x.do(K_REND, "CreateRenderTarget2D", Width=str(w), Height=str(h), Format="RTF_RGBA8_SRGB", ClearColor="(R=0,G=0,B=0,A=1)",
              bAutoGenerateMipMaps="false")
    rtp = "@%s.ReturnValue" % rt
    beg = x.do(K_REND, "BeginDrawCanvasToRenderTarget", TextureRenderTarget=rtp)
    z = x.m("MakeVector2D", X="0.0", Y="0.0"); one = x.m("MakeVector2D", X="1.0", Y="1.0")
    dr = x.do(E_CANVAS, "K2_DrawTexture", self="@%s.Canvas" % beg, RenderTexture=DECK_DEFAULT, ScreenPosition=z, ScreenSize="@%s.Size" % beg,
              CoordinatePosition=z, CoordinateSize=one, RenderColor="(R=1,G=1,B=1,A=1)", BlendMode="BLEND_Opaque", Rotation="0.0", PivotPoint=z)
    end = x.do(K_REND, "EndDrawCanvasToRenderTarget", Context="@%s.Context" % beg)
    ex = x.do(K_REND, "ExportRenderTarget", TextureRenderTarget=rtp, FilePath=d, FileName=L.EXAMPLE_FILE)
    rel = x.do(K_REND, "ReleaseRenderTarget2D", TextureRenderTarget=rtp)
    g.chain("entry", b); g.chain(b + ":then", rt, beg, dr, end, ex, rel)
    return fn("Ensure Folder", graph=g)


def f_dress():
    """The look of figure Fig onto Board (its variables only; the board applies them at its next tick)."""
    g = G(); x = X(g, "dr"); bd = "@entry.Board"; fig = "@entry.Fig"
    key = _eff(x, fig)
    pt = x.do_self("Pic Tex", Name=_pic(x, key)); tex = "@%s.Tex" % pt
    w = x.i2f(x.call(E_TEX2D, "Blueprint_GetSizeX", self=tex)); h = x.i2f(x.call(E_TEX2D, "Blueprint_GetSizeY", self=tex))
    sets = [x.setv("LookTex", tex, cls=names.BOARD, obj=bd),
            x.setv("LookFitA", x.self_fn("DS_DeckFitA", W=w, H=h), cls=names.BOARD, obj=bd),
            x.setv("LookFitB", x.self_fn("DS_DeckFitB", W=w, H=h), cls=names.BOARD, obj=bd),
            x.setv("LookGrip", _grip(x, key), cls=names.BOARD, obj=bd),
            x.setv("LookFig", fig, cls=names.BOARD, obj=bd), x.setv("LookRev", x.var("LookRev"), cls=names.BOARD, obj=bd),
            x.setv("LookDirty", True, cls=names.BOARD, obj=bd)]
    g.chain("entry", pt, *sets)
    return fn("Dress", [param("Board", "object:" + names.BOARD_CLASS), param("Fig", "string")], graph=g)


def f_sync_looks():
    """Every board with a rider (stage 5: or a carrier) shows the look of that figure: dressed anew when the figure or LookRev differ from
    its own. Without a rider a board keeps what it shows. Stage 7: every board gets SoundVol (the page's "Sound volume")."""
    g = G(); x = X(g, "sl")
    ga = x.do(K_GS, "GetAllActorsOfClass", ActorClass=names.BOARD_CLASS)
    fe = x.nid("fe"); g.foreach(fe, "@%s.OutActors" % ga)
    c = x.nid("cs"); g.cast(c, names.BOARD, "@%s.Array Element" % fe, pure=True); bd = "@%s.%s" % (c, CAST_BOARD)
    who = x.m("SelectObject", A=_bvar(x, "Carrier", bd), B=_bvar(x, "Rider", bd), bSelectA=x.gti(_bvar(x, "CarryPh", bd), CARRY_NONE))  # stage 5: or carries it
    ca = x.nid("ca"); g.cast(ca, E_ACTOR, who, pure=True); rider = "@%s.AsActor" % ca                # SelectObject gives an Object
    br = x.br(x.and_(x.call(K_SYS, "IsValid", Object=bd), x.call(K_SYS, "IsValid", Object=rider),
                     x.not_(_bvar(x, "LookFixed", bd))))          # vehicle spots: a spot's board keeps the spot's look
    sf = x.setv("FigNow", x.self_fn("DS_FigureId", Tags=x.var("Tags", cls=E_ACTOR, obj=rider)))
    stale = x.or_(x.call(K_STR, "NotEqual_StrStr", A=_bvar(x, "LookFig", bd), B=x.var("FigNow")), x.nei(_bvar(x, "LookRev", bd), x.var("LookRev")))
    bs = x.br(stale)
    bv = x.br(x.call(K_SYS, "IsValid", Object=bd))
    sv = x.setv("SoundVol", x.var("SoundVol"), cls=names.BOARD, obj=bd)          # stage 7: every board plays at the page's volume
    g.chain("entry", ga, fe); g.chain(fe, bv); g.chain(bv + ":then", sv, br)
    g.chain(br + ":then", sf, bs); g.chain(bs + ":then", x.do_self("Dress", Board=bd, Fig=x.var("FigNow")))
    return fn("Sync Looks", graph=g)


# ---------------------------------------------------------------------------------------------------------------- boards
def f_fresh():
    """Out: the key is valid and down now and was not last tick (Was is the stored state, passed in and written back by the caller)."""
    g = G(); x = X(g, "fr")
    down = x.and_(x.call(K_IN, "Key_IsValid", Key="@entry.Key"), x.call(E_PC, "IsInputKeyDown", self=_pc(x), Key="@entry.Key"))
    g.chain("entry", x.ret(Out=x.and_(down, x.not_("@entry.Was")), Down=down))
    return fn("Fresh", [param("Key", ST.KEY), param("Was", "bool")], [param("Out", "bool"), param("Down", "bool")], graph=g, pure=True)


def f_find_lying():
    """Near = the nearest board nobody rides that lies still on the ground within MOUNT_R of Me (2D), else none; never a follower's
    (stage 6: Escort, AltUI's)."""
    g = G(); x = X(g, "fl")
    ga = x.do(K_GS, "GetAllActorsOfClass", ActorClass=names.BOARD_CLASS)
    fe = x.nid("fe"); g.foreach(fe, "@%s.OutActors" % ga)
    c = x.nid("cs"); g.cast(c, names.BOARD, "@%s.Array Element" % fe, pure=True); bd = "@%s.%s" % (c, CAST_BOARD)
    d = x.dist2d(x.loc("@entry.Me"), x.loc(bd))
    ok = x.and_(x.call(K_SYS, "IsValid", Object=bd), x.not_(_bvar(x, "Mounted", bd)), x.lt(x.abs_(_bvar(x, "Speed", bd)), R.MOUNT_MAX),
                x.not_(_bvar(x, "Airborne", bd)), x.eqi(_bvar(x, "CarryPh", bd), CARRY_NONE), x.lt(d, x.var("NearD")),
                x.not_(_bvar(x, "Escort", bd)),          # stage 6: a follower's board is never hers
                x.or_("@entry.Racks", x.not_(_bvar(x, "Racked", bd))))      # vehicle spots: a racked board only for E / J held
    b = x.br(ok)
    g.chain("entry", x.setv("Near", "None"), x.setv("NearD", R.MOUNT_R), ga, fe); g.chain(fe, b)
    g.chain(b + ":then", x.setv("Near", bd), x.setv("NearD", d))
    return fn("Find Lying", [param("Me", "object:" + E_ACTOR), param("Racks", "bool")], graph=g)


def _ground_ahead(x, me):
    """(trace id, hit?, break id) of the ground SPAWN_AHEAD in front of `me`, and the yaw of a board lying across her facing."""
    fx, fy, _ = x.brk(x.call(E_ACTOR, "GetActorForwardVector", self=me))
    ahead = x.vadd(x.loc(me), x.vmul(x.normal(x.vec(fx, fy, 0.0)), ST.SPAWN_AHEAD))
    tr, ok, hr = x.trace(ahead, x.up(ahead, -ST.SPAWN_TRACE), ignore=me); hb = x.hit(hr)
    yaw = x.sub(x.yaw_of(x.call(E_ACTOR, "K2_GetActorRotation", self=me)), 90.0)      # board +Y along her facing
    tf = x.m("MakeTransform", Location=x.up("@%s.Location" % hb, ST.SPAWN_LIFT), Rotation=x.rot(yaw), Scale="1.0,1.0,1.0")
    return tr, ok, tf


def _spawn(g, x, tf):
    i = x.nid("sp"); g.n(i, "spawn", **{"class": names.BOARD_CLASS, "in": {"SpawnTransform": tf, "CollisionHandlingOverride": "AlwaysSpawn"}})
    return i, "@%s.ReturnValue" % i


def _free(x, me):
    """Jodi Free (pure) of `me`."""
    i = x.nid("jf"); x.g.n(i, "call_self", function="Jodi Free", inp={"Me": me}); return "@%s.Out" % i


def f_jodi_free():
    """2026-12-16: J on Ben's scooter put her on a board while the scooter still held her (attached, its pose in her slot). Getting
    on, calling or picking a board needs her free: attached to no actor (a vehicle; our own board is handled before this), on the
    ground or falling (not climbing, swimming or held in MOVE_None), no ragdoll, health left. Else the keys do nothing."""
    g = G(); x = X(g, "jf"); me = "@entry.Me"
    c = x.nid("cb"); g.cast(c, P_CB, me, pure=True); cb = "@%s.AsCharacter Base" % c
    cmc = x.var("CharacterMovement", cls="/Script/Engine.Character", obj=cb)
    loose = x.not_(x.call(K_SYS, "IsValid", Object=x.call(E_ACTOR, "GetAttachParentActor", self=cb)))
    moves = x.or_(x.call(E_NAVMOVE, "IsMovingOnGround", self=cmc), x.call(E_NAVMOVE, "IsFalling", self=cmc))
    up = x.and_(x.not_(x.call(P_CB, "Is Ragdoll ?", out="yes", self=cb)), x.gt(x.var("Health", cls=P_CB, obj=cb), 0.0))
    ok = x.and_(x.call(K_SYS, "IsValid", Object=cb), x.and_(loose, x.and_(moves, up)))
    g.chain("entry", x.ret(Out=ok))
    return fn("Jodi Free", [param("Me", "object:" + E_ACTOR)], [param("Out", "bool")], graph=g, pure=True)


def f_call_board():
    g = G(); x = X(g, "cb"); board = lambda: x.var("Board"); bvar = lambda n: _bvar(x, n, board())
    bv = x.br(x.call(K_SYS, "IsValid", Object=board()))
    bmo = x.br(bvar("Mounted"))
    g.cast("cb_cj", P_JODI, _jodi(x), pure=False, miss="ignore")
    me = "@cb_cj.AsJodi"
    fl = x.do_self("Find Lying", Me=me, Racks="false")
    bn = x.br(x.call(K_SYS, "IsValid", Object=x.var("Near")))
    tr, ok, tf = _ground_ahead(x, me)
    bh = x.br(ok)
    sp, new = _spawn(g, x, tf)
    bca = x.br(x.eqi(bvar("CarryPh"), CARRY_ON)); bbu = x.br(x.gti(bvar("CarryPh"), CARRY_NONE))
    g.chain("entry", "cb_cj", bv)                     # no Jodi (menus): nothing
    g.chain(bv + ":then", bca)                        # stage 5: she carries it: drop it and jump on; picking up / dropping: nothing
    g.chain(bca + ":then", x.setv("Cmd", CMD_DROP, cls=names.BOARD, obj=board())); g.chain(bca + ":else", bbu); g.chain(bbu + ":else", bmo)
    g.chain(bmo + ":then", x.setv("Cmd", CMD_LEAVE, cls=names.BOARD, obj=board()))
    bfr = x.br(_free(x, me))                          # 2026-12-16: not free (a vehicle holds her, climbing, down): nothing
    g.chain(bmo + ":else", bfr); g.chain(bv + ":else", bfr); g.chain(bfr + ":then", fl); g.chain(fl, bn)
    # a lying board near her (hers or one put down): she gets on, it is hers from now on
    g.chain(bn + ":then", x.setv("Board", x.var("Near")), x.setv("Rider", me, cls=names.BOARD, obj=x.var("Board")),
            x.setv("Cmd", CMD_MOUNT, cls=names.BOARD, obj=x.var("Board")))
    g.chain(bn + ":else", tr, bh)
    # the old board goes only when a new one spawns (a missed trace keeps hers); never a spot's board (it stays where it is)
    bold = x.br(x.and_(x.call(K_SYS, "IsValid", Object=board()), x.not_(bvar("FromSpot"))))
    g.chain(bh + ":then", bold)
    g.chain(bold + ":then", x.setv("Cmd", CMD_GONE, cls=names.BOARD, obj=board()), sp)
    g.chain(bold + ":else", sp)
    g.chain(sp, x.setv("Board", new), x.setv("Rider", me, cls=names.BOARD, obj=x.var("Board")), x.setv("Cmd", CMD_MOUNT, cls=names.BOARD, obj=x.var("Board")))
    return fn("Call Board", graph=g)


def f_drop_board():
    """AltUI's button: a board nobody owns lies in front of Jodi, with her look (stays until the level ends). Stage 5: through the same
    BP_DS_BoardSpot a map places: the spot spawns the board in its BeginPlay (Board), the caller dresses it."""
    g = G(); x = X(g, "db")
    g.cast("db_cj", P_JODI, _jodi(x), pure=False, miss="ignore"); me = "@db_cj.AsJodi"
    tr, ok, tf = _ground_ahead(x, me); bh = x.br(ok)
    sp = x.nid("sp"); g.n(sp, "spawn", **{"class": names.SPOT_CLASS, "in": {"SpawnTransform": tf, "CollisionHandlingOverride": "AlwaysSpawn"}})
    new = x.var("Board", cls=names.SPOT_CLASS, obj="@%s.ReturnValue" % sp)
    bn = x.br(x.call(K_SYS, "IsValid", Object=new))
    g.chain("entry", "db_cj", tr, bh); g.chain(bh + ":then", sp, bn); g.chain(bn + ":then", x.do_self("Dress", Board=new, Fig=L.JODI))
    return fn("Drop Board", graph=g)


def f_call_hold():
    """The call key held HOLD_T (stage 5): she carries one: it goes (stowed); on the board: get off and pick it up; on foot on the ground
    before a lying board: pick it up (her other board goes: one board per figure); else as a tap (Call Board)."""
    g = G(); x = X(g, "ch"); board = lambda: x.var("Board"); bvar = lambda n: _bvar(x, n, board())
    g.cast("ch_cj", P_JODI, _jodi(x), pure=False, miss="ignore"); me = "@ch_cj.AsJodi"
    bv = x.br(x.call(K_SYS, "IsValid", Object=board()))
    bca = x.br(x.eqi(bvar("CarryPh"), CARRY_ON)); bmo = x.br(bvar("Mounted")); bbu = x.br(x.gti(bvar("CarryPh"), CARRY_NONE))
    ground = x.call(E_NAVMOVE, "IsMovingOnGround", self=x.var("CharacterMovement", cls="/Script/Engine.Character", obj=me))
    fl = x.do_self("Find Lying", Me=me, Racks="true")
    bn = x.br(x.and_(x.call(K_SYS, "IsValid", Object=x.var("Near")), ground))
    # vehicle spots: taking a spot's board leaves her own where it is, and a spot's board of hers is never sent away
    bold = x.br(x.and_(x.call(K_SYS, "IsValid", Object=board()), x.m("NotEqual_ObjectObject", A=board(), B=x.var("Near")),
                       x.not_(bvar("FromSpot")), x.not_(_bvar(x, "FromSpot", x.var("Near")))))
    take = [x.setv("Board", x.var("Near")), x.setv("Carrier", me, cls=names.BOARD, obj=x.var("Board")), x.setv("Cmd", CMD_PICK, cls=names.BOARD, obj=x.var("Board"))]
    g.chain("entry", "ch_cj", bv)
    g.chain(bv + ":then", bca); g.chain(bca + ":then", x.setv("Cmd", CMD_STOW, cls=names.BOARD, obj=board()))
    g.chain(bca + ":else", bmo); g.chain(bmo + ":then", x.setv("Cmd", CMD_LEAVE_PICK, cls=names.BOARD, obj=board()))
    bfr = x.br(_free(x, me))                          # 2026-12-16: not free: nothing (Call Board asks again)
    g.chain(bmo + ":else", bbu); g.chain(bbu + ":else", bfr); g.chain(bv + ":else", bfr); g.chain(bfr + ":then", fl)
    g.chain(fl, bn); g.chain(bn + ":then", bold); g.chain(bold + ":then", x.setv("Cmd", CMD_GONE, cls=names.BOARD, obj=board()), *take)
    g.chain(bold + ":else", *take)
    g.chain(bn + ":else", x.do_self("Call Board"))
    return fn("Call Hold", graph=g)


def f_use_down():
    """Any key of the game's action "Use" is down (the input settings: rebinding counts); kept in UseNow (a loop has no output)."""
    g = G(); x = X(g, "ud")
    ins = x.call(E_INSET, "GetInputSettings")
    am = x.nid("am"); g.call(am, E_INSET, "GetActionMappingByName", inp={"self": ins, "InActionName": USE_ACTION})
    fe = x.nid("fe"); g.foreach(fe, "@%s.OutMappings" % am)
    bk = x.nid("bk"); g.brk(bk, S_ACTMAP, "@%s.Array Element" % fe)
    b = x.br(x.call(E_PC, "IsInputKeyDown", self=_pc(x), Key="@%s.Key" % bk))
    g.chain("entry", x.setv("UseNow", False), fe); g.chain(fe, b); g.chain(b + ":then", x.setv("UseNow", True))
    return fn("Use Down", graph=g)


def f_use_press():
    """The game's use key E, freshly pressed (stage 5, wish from ds-test-1): on foot, carrying nothing and with nothing in the game's
    focus (Focus Item Component: then E is the game's) before a lying board: she gets on it as with a tap of J."""
    g = G(); x = X(g, "up"); board = lambda: x.var("Board"); bvar = lambda n: _bvar(x, n, board())
    g.cast("up_cj", P_JODI, _jodi(x), pure=False, miss="ignore"); me = "@up_cj.AsJodi"
    busy = x.and_(x.call(K_SYS, "IsValid", Object=board()), x.or_(bvar("Mounted"), x.gti(bvar("CarryPh"), CARRY_NONE)))
    free = x.not_(x.call(K_SYS, "IsValid", Object=x.var("Focus Item Component", cls=P_CPB, obj=me)))
    b = x.br(x.and_(x.not_(busy), x.and_(free, _free(x, me))))      # 2026-12-16: and she is free (Jodi Free)
    fl = x.do_self("Find Lying", Me=me, Racks="true")
    bn = x.br(x.call(K_SYS, "IsValid", Object=x.var("Near")))
    brk = x.br(_bvar(x, "Racked", x.var("Near")))       # vehicle spots: a board in a rack goes into her hands (the pick takes it off the wall)
    g.chain("entry", "up_cj", b); g.chain(b + ":then", fl, bn)
    g.chain(bn + ":then", brk)
    g.chain(brk + ":then", x.setv("Board", x.var("Near")), x.setv("Carrier", me, cls=names.BOARD, obj=x.var("Board")),
            x.setv("Cmd", CMD_PICK, cls=names.BOARD, obj=x.var("Board")))
    g.chain(brk + ":else", x.setv("Board", x.var("Near")), x.setv("Rider", me, cls=names.BOARD, obj=x.var("Board")),
            x.setv("Cmd", CMD_MOUNT, cls=names.BOARD, obj=x.var("Board")), x.setv("UseMounts", x.addi(x.var("UseMounts"), 1)))
    return fn("Use Press", graph=g)


def f_poll_keys():
    """Stage 5: the call key through DS_KeyAct / DS_KeyNext (a tap acts at the release, a hold after HOLD_T while down); the game's
    use key (Use Down, fresh) for Use Press."""
    g = G(); x = X(g, "pk"); dt = "@entry.DT"
    bpc = x.br(x.call(K_SYS, "IsValid", Object=_pc(x)))
    fc = x.nid("f"); g.n(fc, "call_self", function="Fresh", inp={"Key": x.var("CallKey"), "Was": x.var("CallWas")})
    fd = x.nid("f"); g.n(fd, "call_self", function="Fresh", inp={"Key": x.var("DiagKey"), "Was": x.var("DiagWas")})
    down = "@%s.Down" % fc
    s_act = x.setv("CallAct", x.self_fn("DS_KeyAct", T=x.var("CallT"), Down=down, Was=x.var("CallWas"), DT=dt))
    s_t = x.setv("CallT", x.self_fn("DS_KeyNext", T=x.var("CallT"), Down=down, Was=x.var("CallWas"), DT=dt))
    btap = x.br(x.eqi(x.var("CallAct"), C.KEY_TAP)); bhold = x.br(x.eqi(x.var("CallAct"), C.KEY_HOLD))
    bd = x.br(x.and_("@%s.Out" % fd, x.var("DiagAllowed")))                         # play test 3: only with the diag file
    s_cw = x.setv("CallWas", down)
    s_dw = x.setv("DiagWas", "@%s.Down" % fd)
    ud = x.do_self("Use Down"); bu = x.br(x.and_(x.var("UseNow"), x.not_(x.var("UseWas")))); s_uw = x.setv("UseWas", x.var("UseNow"))
    bb = x.br(x.call(K_SYS, "IsValid", Object=x.var("Board")))
    mirror = x.setv("DiagOn", x.var("DiagOn"), cls=names.BOARD, obj=x.var("Board"))
    g.chain("entry", bpc); g.chain(bpc + ":then", s_act, s_t, s_cw, btap)
    g.chain(btap + ":then", x.do_self("Call Board"), bhold); g.chain(btap + ":else", bhold)
    g.chain(bhold + ":then", x.do_self("Call Hold"), bd); g.chain(bhold + ":else", bd)
    g.chain(bd + ":then", x.setv("DiagOn", x.not_(x.var("DiagOn"))), s_dw); g.chain(bd + ":else", s_dw)
    g.chain(s_dw, ud, bu); g.chain(bu + ":then", x.do_self("Use Press"), s_uw); g.chain(bu + ":else", s_uw)
    bdo = x.br(x.var("DiagOn"))                                                  # stage 7: F6's follower line
    g.chain(s_uw, bb); g.chain(bb + ":then", mirror, bdo); g.chain(bdo + ":then", x.do_self("Escort Line"))
    return fn("Poll Keys", [param("DT", "float")], graph=g)


def f_escort_line():
    """Stage 7 (open point of ds-test-6): F6's summary of every follower's board (Escort): how many and their counters summed, written
    into her board's EscLine while the panel is on (Poll Keys; a board cannot cast to its own class while BPGen first creates it)."""
    g = G(); x = X(g, "el"); v = x.var
    ga = x.do(K_GS, "GetAllActorsOfClass", ActorClass=names.BOARD_CLASS)
    fe = x.nid("fe"); g.foreach(fe, "@%s.OutActors" % ga)
    c = x.nid("cs"); g.cast(c, names.BOARD, "@%s.Array Element" % fe, pure=True); bd = "@%s.%s" % (c, CAST_BOARD)
    b = x.br(x.and_(x.call(K_SYS, "IsValid", Object=bd), _bvar(x, "Escort", bd)))
    zero = [x.setv("EscN", 0)] + [x.setv("Esc" + k, 0) for k, _ in ESC_COUNTS]
    add = [x.setv("EscN", x.addi(v("EscN"), 1))] + [x.setv("Esc" + k, x.addi(v("Esc" + k), _bvar(x, k, bd))) for k, _ in ESC_COUNTS]
    i2s = lambda n: x.call(K_STR, "Conv_IntToString", InInt=v(n))
    txt = x.call(K_STR, "Concat_StrStr", A="followers ", B=i2s("EscN"))
    for k, label in ESC_COUNTS:
        txt = x.call(K_STR, "Concat_StrStr", A=txt, B=x.call(K_STR, "Concat_StrStr", A="   %s " % label, B=i2s("Esc" + k)))
    g.chain("entry", *zero, ga, fe); g.chain(fe, b); g.chain(b + ":then", *add)
    g.chain(fe + ":Completed", x.setv("EscLine", txt, cls=names.BOARD, obj=x.var("Board")))
    return fn("Escort Line", graph=g)


# ---------------------------------------------------------------------------------------------------------------- vehicle spots
def f_scan_spots():
    """Vehicle spots (schema: modtools internal design notes): every actor tagged spots.SPOT_TAG (a map's TargetPoint) gets a
    board. Its Key=Value tags in any case (the cooked game hands an FName back in the first spelling registered): Pose, Color (the
    grip), Deck; others are ignored. Runs once at BeginPlay: the loader starts us after every placed actor of the map began play."""
    g = G(); x = X(g, "sc")
    ga = x.do(K_GS, "GetAllActorsWithTag", Tag=SP.SPOT_TAG)
    fe = x.nid("fe"); g.foreach(fe, "@%s.OutActors" % ga); spot = "@%s.Array Element" % fe
    tags = lambda: x.var("Tags", cls=E_ACTOR, obj=spot)
    lp = x.loop(x.subi(x.call(K_ARR, "Array_Length", TargetArray=tags()), 1))
    s = x.call(K_STR, "Conv_NameToString", InName=x.call(K_ARR, "Array_Get", out="Item", TargetArray=tags(), Index="@%s.Index" % lp))
    key = x.self_fn("DS_TagKey", Tag=s); val = x.self_fn("DS_TagVal", Tag=s)
    is_ = lambda k: x.call(K_STR, "EqualEqual_StrStr", A=key, B=k)
    bp = x.br(is_("pose")); bc = x.br(x.and_(is_("color"), x.self_fn("DS_SpotHexOk", Val=val))); bd = x.br(is_("deck"))
    g.chain("entry", ga, fe)
    g.chain(fe, x.setv("SpPose", SP.POSE_GROUND), x.setv("SpGripOk", False), x.setv("SpDeck", ""), lp)
    g.chain(lp, bp); g.chain(bp + ":then", x.setv("SpPose", x.self_fn("DS_SpotPose", Val=val)), bc); g.chain(bp + ":else", bc)
    g.chain(bc + ":then", x.setv("SpGrip", x.m("Conv_VectorToLinearColor", InVec=x.self_fn("DS_SpotHex", Val=val))), x.setv("SpGripOk", True), bd)
    g.chain(bc + ":else", bd); g.chain(bd + ":then", x.setv("SpDeck", val))
    g.chain(lp + ":Completed", x.do_self("Spot Board", Spot=spot))
    return fn("Scan Spots", graph=g)


def f_spot_board():
    """One spot's board. Rack: exactly at the spot's transform (its centre on the point, spots.RACK_Z; X the nose, Z the grip), hanging
    (Racked: no physics until picked). Else (Ground, Parked): on the ground under the spot (a line from SPOT_UP above to SPOT_TRACE
    below, as BP_DS_BoardSpot), the spot's yaw; no ground there: no board."""
    g = G(); x = X(g, "sb"); spot = "@entry.Spot"
    at = lambda: x.loc(spot); rot = lambda: x.call(E_ACTOR, "K2_GetActorRotation", self=spot)
    brk = x.br(x.eqi(x.var("SpPose"), SP.POSE_RACK))
    up = x.call(E_ACTOR, "GetActorUpVector", self=spot)
    tf_r = x.m("MakeTransform", Location=x.vsub(at(), x.vmul(up, SP.RACK_Z)), Rotation=rot(), Scale="1.0,1.0,1.0")
    sr, new_r = _spawn(g, x, tf_r)
    tr, ok, hr = x.trace(x.up(at(), C.SPOT_UP), x.up(at(), -C.SPOT_TRACE)); hb = x.hit(hr); bh = x.br(ok)
    tf_g = x.m("MakeTransform", Location=x.up("@%s.ImpactPoint" % hb, ST.SPAWN_LIFT), Rotation=x.rot(x.yaw_of(rot())), Scale="1.0,1.0,1.0")
    sg, new_g = _spawn(g, x, tf_g)
    g.chain("entry", brk)
    g.chain(brk + ":then", sr, x.setv("Racked", True, cls=names.BOARD, obj=new_r), x.setv("Resting", True, cls=names.BOARD, obj=new_r),
            x.do_self("Dress Spot", Board=new_r))
    g.chain(brk + ":else", tr, bh); g.chain(bh + ":then", sg, x.do_self("Dress Spot", Board=new_g))
    return fn("Spot Board", [param("Spot", "object:" + E_ACTOR)], graph=g)


def f_dress_spot():
    """The spot's look onto its board, for good (LookFixed: Sync Looks never dresses it in a rider's look; FromSpot: the caller never
    sends it away): the Deck picture (spots.deck_base; without an extension the first of look.PIC_EXT that exists; else the
    built-in one) and the grip (Color, else the default)."""
    g = G(); x = X(g, "ds"); bd = "@entry.Board"
    base = lambda: x.self_fn("DS_SpotDeck", Val=x.var("SpDeck"))
    bx = x.br(x.self_fn("DS_SpotHasExt", Name=base()))
    tries = []
    for e in reversed(L.PIC_EXT):                       # the first extension in the list wins: it is tried last
        name = x.call(K_STR, "Concat_StrStr", A=base(), B=e)
        b = x.br(x.and_(x.not_(x.call(K_STR, "IsEmpty", InString=base())),
                        x.call(K_PATHS, "FileExists", InPath=x.call(K_STR, "Concat_StrStr", A=_pic_dir(x), B=name))))
        tries.append((b, x.setv("SpPic", name)))
    pt = x.do_self("Pic Tex", Name=x.var("SpPic")); tex = "@%s.Tex" % pt
    w = x.i2f(x.call(E_TEX2D, "Blueprint_GetSizeX", self=tex)); h = x.i2f(x.call(E_TEX2D, "Blueprint_GetSizeY", self=tex))
    sets = [x.setv("LookTex", tex, cls=names.BOARD, obj=bd),
            x.setv("LookFitA", x.self_fn("DS_DeckFitA", W=w, H=h), cls=names.BOARD, obj=bd),
            x.setv("LookFitB", x.self_fn("DS_DeckFitB", W=w, H=h), cls=names.BOARD, obj=bd),
            x.setv("LookGrip", x.m("SelectColor", A=x.var("SpGrip"), B=GRIP0, bPickA=x.var("SpGripOk")), cls=names.BOARD, obj=bd),
            x.setv("LookFixed", True, cls=names.BOARD, obj=bd), x.setv("FromSpot", True, cls=names.BOARD, obj=bd),
            x.setv("LookDirty", True, cls=names.BOARD, obj=bd)]
    bv = x.br(x.call(K_SYS, "IsValid", Object=bd))
    g.chain("entry", bv); g.chain(bv + ":then", x.setv("SpotBoards", x.addi(x.var("SpotBoards"), 1)), bx)
    g.chain(bx + ":then", x.setv("SpPic", base()), pt)
    g.chain(bx + ":else", x.setv("SpPic", ""), tries[0][0])
    for k, (b, st) in enumerate(tries):
        nxt = tries[k + 1][0] if k + 1 < len(tries) else pt
        g.chain(b + ":then", st, nxt); g.chain(b + ":else", nxt)
    g.chain(pt, *sets)
    return fn("Dress Spot", [param("Board", "object:" + names.BOARD_CLASS)], graph=g)


# ---------------------------------------------------------------------------------------------------------------- AltUI
def f_get_value():
    """LikeJodi: 1 for Jodi and for a follower without a look of her own (ui.like_jodi_value); stage 7: Volume = SoundVol; else 0."""
    g = G(); x = X(g, "gv"); fig = x.var("Fig")
    own_f = x.and_(x.not_(x.call(K_STR, "IsEmpty", InString=fig)), _own(x, fig))
    like = x.sel(x.and_(_eq(x, "@entry.Key", UI.LIKE_JODI), x.not_(own_f)), 1.0, 0.0)
    g.chain("entry", x.ret(Value=x.sel(_eq(x, "@entry.Key", UI.VOLUME), x.var("SoundVol"), like)))     # stage 7: the volume
    return fn(mu.GET_VALUE, graph=g)


def f_get_color():
    g = G(); x = X(g, "gc"); g.chain("entry", x.ret(Color=_grip(x, _eff(x, x.var("Fig")))))      # the only colour field: the grip
    return fn(mu.GET_COLOR, graph=g)


def f_get_text():
    """The picture (the only text field); play test 2: the Info rows of the tab "Controls" (ui.HELP_TEXT, a SelectString each)."""
    g = G(); x = X(g, "gt"); out = _pic(x, _eff(x, x.var("Fig")))
    for k, t in UI.HELP_TEXT.items(): out = x.m("SelectString", A=t, B=out, bPickA=_eq(x, "@entry.Key", k))
    g.chain("entry", x.ret(Text=out))
    return fn(mu.GET_TEXT, graph=g)


def f_get_key():
    g = G(); x = X(g, "gk")
    g.chain("entry", x.ret(Pressed=x.var(UI.CALL_KEY)))                        # the only key field (play test 3: no panel key)
    return fn(mu.GET_KEY, graph=g)


def f_get_greyed():
    """ui.greyed: LikeJodi for Jodi; picture and grip for a follower who looks like Jodi."""
    g = G(); x = X(g, "gg"); fig = x.var("Fig")
    jodi = x.call(K_STR, "IsEmpty", InString=fig)
    look = x.or_(_eq(x, "@entry.Key", UI.PICTURE), _eq(x, "@entry.Key", UI.GRIP))
    out = x.or_(x.and_(_eq(x, "@entry.Key", UI.LIKE_JODI), jodi), x.and_(look, x.not_(_own(x, fig))))
    g.chain("entry", x.ret(Greyed=out))
    return fn(mu.GET_GREYED, graph=g)


def event_graph():
    g = G(); x = X(g, "eg"); fig = lambda: x.var("Fig")
    g.event("bp", E_ACTOR, "ReceiveBeginPlay"); g.chain("bp", x.do_self("Load Settings"), x.do_self("Ensure Folder"), x.do_self("Scan Spots"))
    g.event("tk", E_ACTOR, "ReceiveTick"); g.chain("tk", x.do_self("Poll Keys", DT=x.fmin("@tk.DeltaSeconds", R.DT_MAX)), x.do_self("Sync Looks"))
    g.custom("sn", "Save Now"); b = x.br(x.var("SaveDue"))
    g.chain("sn", b); g.chain(b + ":then", x.setv("SaveDue", False), x.do_self("Save Settings"))
    g.event("ep", E_ACTOR, "ReceiveEndPlay"); be = x.br(x.var("SaveDue"))
    g.chain("ep", be); g.chain(be + ":then", x.setv("SaveDue", False), x.do_self("Save Settings"))
    # the figure the page is about (BPI_AltUIModFigure): kept until AltUI names another
    g.event("of", mu.FIGURE_INTERFACE_CLASS, mu.ON_FIGURE); g.chain("of", x.setv("Fig", "@of.Figure"))
    # On AltUI Changed: "Like Jodi" (only for a follower; turned off, she starts from Jodi's look unless she had her own), the button
    g.event("oc", mu.INTERFACE_CLASS, mu.ON_CHANGED)
    bl = x.br(x.and_(_eq(x, "@oc.Key", UI.LIKE_JODI), x.not_(x.call(K_STR, "IsEmpty", InString=fig()))))
    own_now = x.lt("@oc.Value", 0.5)
    _, has_pic = _find(x, "PicOf", fig()); _, has_grip = _find(x, "GripOf", fig())
    bcp = x.br(x.and_(own_now, x.not_(x.or_(has_pic, has_grip))))
    cp = [x.do(K_MAP, "Map_Add", TargetMap=x.var("PicOf"), Key=fig(), Value=_pic(x, "")),
          x.do(K_MAP, "Map_Add", TargetMap=x.var("GripOf"), Key=fig(), Value=_grip(x, ""))]
    so = x.do(K_MAP, "Map_Add", TargetMap=x.var("OwnOf"), Key=fig(), Value=own_now)
    g.chain("oc", bl); g.chain(bl + ":then", bcp); g.chain(bcp + ":then", *cp, so); g.chain(bcp + ":else", so)
    g.chain(so, x.do_self("Look Changed"), x.do_self("Save Settings"))
    bdrop = x.br(_eq(x, "@oc.Key", UI.DROP)); g.chain(bl + ":else", bdrop); g.chain(bdrop + ":then", x.do_self("Drop Board"))
    bvol = x.br(_eq(x, "@oc.Key", UI.VOLUME)); g.chain(bdrop + ":else", bvol)       # stage 7: every board takes it in Sync Looks
    g.chain(bvol + ":then", x.setv("SoundVol", "@oc.Value"), x.do_self("Save Soon"))
    # the picture (a file name, "" = the built-in one) and the grip colour of the figure shown, only while she has a look of her own
    g.event("ot", mu.INTERFACE_CLASS, mu.ON_TEXT)
    bt = x.br(x.and_(_eq(x, "@ot.Key", UI.PICTURE), _own(x, fig())))
    g.chain("ot", bt); g.chain(bt + ":then", x.do(K_MAP, "Map_Add", TargetMap=x.var("PicOf"), Key=fig(), Value="@ot.Text"),
                                x.do_self("Look Changed"), x.do_self("Save Settings"))
    g.event("occ", mu.INTERFACE_CLASS, mu.ON_COLOR)
    bg = x.br(x.and_(_eq(x, "@occ.Key", UI.GRIP), _own(x, fig())))
    g.chain("occ", bg); g.chain(bg + ":then", x.do(K_MAP, "Map_Add", TargetMap=x.var("GripOf"), Key=fig(), Value="@occ.Color"),
                                x.do_self("Look Changed"), x.do_self("Save Soon"))      # arrives while the player picks: saved once she stops
    # On AltUI Key Changed: saved at once; a key just bound is still down: it fires only after it was let go
    g.event("ok", mu.INTERFACE_CLASS, mu.ON_KEY)
    bk = x.br(_eq(x, "@ok.Key", UI.CALL_KEY))
    g.chain("ok", bk); g.chain(bk + ":then", x.setv(UI.CALL_KEY, "@ok.Pressed"), x.setv("CallWas", True), x.do_self("Save Settings"))
    return g


def variables():
    return _settings_vars() + [
        var("Board", "object:" + names.BOARD_CLASS), var("CallWas", "bool"), var("DiagWas", "bool"), var("DiagOn", "bool"),
        # play test 3: the panel key is fixed (KEY_DIAG) and works only with the diag file (Load Settings)
        var(UI.DIAG_KEY, ST.KEY, default=ST.KEY_DIAG), var("DiagAllowed", "bool"),
        var("Fig", "string", default=L.JODI), var("FigNow", "string"), var("FigTmp", "string"), var("LookRev", "int", default="0"),
        var("PicCache", "string", "map", value_type="object:" + E_TEX2D), var("SaveDue", "bool"),
        var("Near", "object:" + names.BOARD_CLASS), var("NearD", "float", default="0.0"),
        # stage 5: the call key's held time (carry.key_next: -1 = nothing open) and action, the use key
        var("CallT", "float", default="-1.0"), var("CallAct", "int", default="0"), var("UseNow", "bool"), var("UseWas", "bool"),
        var("UseMounts", "int", default="0"),
        # stage 7: the follower line's sums
        var("EscN", "int", default="0"),
        # vehicle spots: the options of the spot being read (Scan Spots), how many boards the spots made
        var("SpPose", "int", default=str(SP.POSE_GROUND)), var("SpGrip", LIN), var("SpGripOk", "bool"), var("SpDeck", "string"),
        var("SpPic", "string"), var("SpotBoards", "int", default="0")] + [var("Esc" + k, "int", default="0") for k, _ in ESC_COUNTS]


def caller_bp():
    return blueprint(names.CALLER, E_ACTOR, variables=variables(), event_graph=event_graph(), defaults={"bCanBeDamaged": False},
                     interfaces=[mu.INTERFACE, mu.FIGURE_INTERFACE],
                     functions=[f_load_settings(), f_save_settings(), f_save_soon(), f_changed(), f_pic_tex(), f_ensure_folder(), f_dress(),
                                f_sync_looks(), f_fresh(), f_find_lying(), f_call_board(), f_drop_board(), f_call_hold(), f_use_down(), f_use_press(), f_jodi_free(), f_poll_keys(), f_escort_line(), f_scan_spots(), f_spot_board(), f_dress_spot(),
                                f_get_value(), f_get_color(), f_get_text(), f_get_key(), f_get_greyed()] + ds_bp_look.functions()
                               + ds_bp_carry.functions("caller") + ds_bp_vspot.functions())
