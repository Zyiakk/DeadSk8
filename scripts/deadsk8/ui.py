"""The board's page in AltUI's Mods tab (AltUI's MOD_UI.md): rows of AltUI_Entries / AltUI_Fields (gen_deadsk8.py) and the keys
BP_DS_Caller answers in BPI_AltUIMod (assets/gen/ds_bp_caller.py). PerFigure: AltUI names the figure the page is about through
BPI_AltUIModFigure.On AltUI Figure ("" = Jodi) before it reads the values. Labels are one text each (AltUI translates only its
own texts). Plain Python (the kit test reads it)."""
import re
from deadsk8 import look as L, names as N, sound as SN, settings as ST, stamp as SM

ENTRY = "DeadSk8"; CAPTION = "DeadSk8"
ROW = "DS_"                       # row names carry the mod's prefix (MOD_UI.md, "Row names")
CALL_KEY = "CallKey"
DIAG_KEY = "DiagKey"                # play test 3: no field any more; the caller's variable for the panel key (settings.KEY_DIAG)
DROP = "Drop"
LIKE_JODI, PICTURE, GRIP = "LikeJodi", "Deck", "Grip"
VOLUME = "Volume"                 # stage 7: "Sound volume" (SoundVol), one value for every board (not per figure)
# 0.2.0: every board key is a Key field (AltUI 3.4.0 takes mouse buttons there with "Min" 1); (field key = variable in BP_DS_Caller,
# SG_DeadSk8 and BP_DS_Board, label, default). The board reads them in Read Input; Poll Keys mirrors them onto her board
KEY_FIELDS = [("KeyPush", "Push", ST.KEY_PUSH), ("KeyBrake", "Brake", ST.KEY_BRAKE), ("KeyLeft", "Carve left", ST.KEY_LEFT),
              ("KeyRight", "Carve right", ST.KEY_RIGHT), ("KeyPop", "Ollie", ST.KEY_POP), ("KeyTrick", "Flip trick / grab", ST.KEY_TRICK),
              ("KeyGrind", "Grind / manual", ST.KEY_GRIND), ("KeyTilt", "Air control", ST.KEY_TILT), ("KeyChrist", "Christ Air", ST.KEY_CHRIST)]
KEYS = [CALL_KEY] + [k for k, *_ in KEY_FIELDS]   # Key fields; their variables in BP_DS_Caller and SG_DeadSk8 carry the same names. Play
                                  # test 3: the diagnostic panel is no setting (no field, not saved); settings.DIAG_FILE switches it on for us
KEY_DEFAULT = dict([(CALL_KEY, ST.KEY_CALL)] + [(k, d) for k, _, d in KEY_FIELDS])
KEY_MIN = {"Min": 1.0}             # 0.2.0: AltUI 3.4.0 lets a Key field with Min 1 take mouse buttons (MOD_UI.md)
# 0.2.0: Jodi's riding options (only her board; followers stay as they are). TURN: the slider "Turning (%)", saved in percent
# (TurnPct); Poll Keys hands the board TurnMul = TurnPct / 100
TURN = "TurnPct"
TOP = "TopMs"       # 2026-12-19: the slider "Top speed (m/s)"; Poll Keys / Escort Turn hand every board TopSpeed = TopMs * 100
TEAR, HURT = "Tear", "Hurt"
# (field key, variable in the caller, SG_DeadSk8 and the board, label, default). 2026-12-18: CamFollow (Helm turns the camera to
# the heading after settings.CAM_IDLE s without mouse input; off: it stays where the mouse left it)
CAM_FOLLOW = "CamFollow"
TOGGLES = [(CAM_FOLLOW, "CamFollowOn", "Camera follows the board", True), ("HideDot", "HideDotOn", "Hide the crosshair while riding", True),
           ("CanFall", "CanFall", "Can fall", True), ("Ragdoll", "RagdollOn", "Ragdoll on hard falls", False),
           (HURT, "HurtOn", "Falls hurt Jodi", False), (TEAR, "TearOn", "Damage tears clothes", False)]
OPTION_VARS = dict([(TOP, TOP), (TURN, TURN)] + [(k, v) for k, v, _, _ in TOGGLES])
# 0.2.0 task 7b: the trick stamp (stamp.py; spec 6), only Jodi's: field key = variable in the caller and SG_DeadSk8 (not on the board)
STAMP_ON, STAMP_COLOR, STAMP_SIZE, STAMP_TOP = "StampOn", "StampColor", "StampSize", "StampTop"
STAMP_KEYS = [STAMP_ON, STAMP_COLOR, STAMP_SIZE, STAMP_TOP]
# 2026-12-18: the board camera's distance factor (mouse wheel while she rides, settings.CAM_ZOOM_*): no field, a variable in the
# caller, SG_DeadSk8 and the board (Poll Keys mirrors it)
CAM_ZOOM = "CamZoom"
# the game's display names (Key_GetDisplayName) of the default keys: the Controls texts as the kit test expects them
DISPLAY = {"J": "J", "W": "W", "S": "S", "A": "A", "D": "D", "Q": "Q", "SpaceBar": "Space Bar", "LeftMouseButton": "Left Mouse Button",
           "RightMouseButton": "Right Mouse Button", "LeftShift": "Left Shift"}
# play test 2: the tab "Controls" explains the keys and every trick (docs/controls/controls.html, shortened): Header rows for the
# sections, Info rows (label = the action, text = what it does; AltUI's Info text column wraps). The texts are English only: AltUI
# translates only its own texts (MOD_UI.md), a mod's are what its tables and Get AltUI Text say. ASCII only (AltUI's font lacks
# symbols such as the degree sign). 0.2.0: no fixed keys; a text starts with the bound keys in brackets, {Var} stands for the
# display name of the key in that caller variable (Help Texts builds them; E is the game's Use, rebound in the game's own settings).
# (key, action, text) in page order; a key starting with "Head" is a section header.
HELP = [
    ("HeadFoot", "On foot", ""),
    ("HelpCall", "Call board", "[{CallKey}] Tap: call your board. Near a lying board you step onto it instead."),
    ("HelpCallHold", "Pick up / put away", "[{CallKey}] Hold 0.5 s: pick up a lying board, or put away the one you carry."),
    ("HelpUse", "Step on", "[E] Step onto the board in front of you (when nothing else of the game is in focus)."),
    ("HeadRide", "Riding", ""),
    ("HelpPush", "Push", "[{KeyPush}] 10 m/s in about 2 s; keep holding for up to 18 m/s (about 5.5 s more). Big ramps need that speed."),
    ("HelpBrake", "Brake", "[{KeyBrake}] Slow down."),
    ("HelpCarve", "Carve", "[{KeyLeft} / {KeyRight}] Carve left / right; the faster, the wider."),
    ("HelpCam", "Camera", "Mouse: look around; after 1 s without the mouse the camera turns back behind the board (Settings: "
                          "Camera follows the board). Mouse wheel: closer / farther, kept for the next ride."),
    ("HelpOff", "Step off", "[{CallKey}] Tap: step off (fast: she stumbles); held, she steps off and picks the board up."),
    ("HelpCrash", "Crashes", "A wall at more than 2.5 m/s throws her off, from 6 m/s a hard fall. Get back on by calling the board "
                             "or with E."),
    ("HeadAir", "Ollie and tricks", ""),
    ("HelpOllie", "Ollie", "[{KeyPop}] Hold while rolling to charge, release to pop: a tap jumps 25 cm, a full charge (0.5 s) 60 cm."),
    ("HelpKick", "Kickflip", "[{KeyTrick}] In the air: kickflip (also with {KeyLeft} held)."),
    ("HelpHeel", "Heelflip", "[{KeyRight} + {KeyTrick}] In the air: heelflip."),
    ("HelpShove", "Shove-it", "[{KeyBrake} + {KeyTrick}] In the air: the board turns 180 degrees under her feet."),
    ("HelpGrab", "Grab", "[{KeyPush} + {KeyTrick}, hold] In the air: grab, as long as you hold. Let go in time for the landing."),
    ("HelpChrist", "Christ Air", "[{KeyChrist}, hold] In the air: she takes the board in her hand and stretches out both arms, as "
                                 "long as you hold (also during air control). Let go 0.2 s before the landing."),
    ("HelpFlipTime", "Timing", "A flip takes 0.37 s: charge the ollie fully and start the trick right after the pop. Ramps give more "
                               "air."),
    ("HelpSpin", "Spin", "[{KeyLeft} / {KeyRight}] In the air: spin rider and board, about 400 degrees a second (a 180 in half a "
                         "second)."),
    ("HelpTilt", "Air control", "[{KeyTilt} + {KeyPush} / {KeyBrake} / {KeyLeft} / {KeyRight}] In the air: nose down / up, roll left "
                                "/ right (180 degrees a second). Match the slope you land on. No spin, no new flip trick meanwhile."),
    ("HelpLand", "Landing", "Nose or tail within 35 degrees of the travel, the board within 35 degrees of the ground (air control "
                            "helps), the trick done. Else she stumbles or falls. After a 180 she rides on fakie."),
    ("HeadGrind", "Grinds and manuals", ""),
    ("HelpGrind", "Grind / manual", "[{KeyGrind}] On the ground: grind an edge in reach (at most 20 cm up), riding along it at 1 m/s "
                                    "or more, within 60 degrees of it. No edge in reach: a manual."),
    ("HelpAirGrind", "Grind from the air", "[{KeyGrind}, hold] In the air: ollie onto a ledge or rail; she locks onto the edge she "
                                           "lands on."),
    ("HelpKinds", "50-50 / boardslide", "Board in line with the edge (under 45 degrees): 50-50. Turned across it (spin in the air): "
                                        "boardslide."),
    ("HelpBal", "Balance", "[{KeyLeft} / {KeyRight}] On an edge: keep the balance bar in the middle; it drifts faster the longer the "
                           "grind. Tipped over: she falls."),
    ("HelpLeave", "Leave an edge", "[{KeyPop}] On an edge: ollie off (a flip out works too); or ride to the end. Too slow, the board "
                                   "drops off."),
    ("HelpNose", "Nose manual", "[{KeyPush}] In a manual: nose manual. The manual uses the balance bar too; the ollie key pops out."),
    ("HeadMore", "More", ""),
    ("HelpFollow", "Followers", "Choose DeadSk8 board in a follower's vehicle menu: she rides along and does tricks."),
]
_PLACE = re.compile(r"\{(\w+)\}")


def help_keys(t):
    """The key variables a Controls text names, in order."""
    return _PLACE.findall(t)


def help_parts(t):
    """A Controls text as parts: (False, literal) or (True, key variable)."""
    out = []
    for i, p in enumerate(_PLACE.split(t)):
        if p: out.append((i % 2 == 1, p))
    return out


def help_text(t, keys=None):
    """Python reference of Help Texts: the text with the display names of the keys bound (default: the default keys)."""
    keys = dict(KEY_DEFAULT, **(keys or {}))
    return _PLACE.sub(lambda m: DISPLAY.get(keys[m.group(1)], keys[m.group(1)]), t)


HELP_TEXT = {k: help_text(t) for k, _, t in HELP if not k.startswith("Head")}
TAB_SET, TAB_HELP = "TabSettings", "TabControls"
# (key, type, label, extra columns), in page order
FIELDS = [
    ("Pin", "Pin", "", {}),                                  # the tab row stays in view while a tab scrolls
    (TAB_SET, "Tab", "Settings", {}),
    (CALL_KEY, "Key", "Call key (board / get off)", KEY_MIN),
    (VOLUME, "Slider", "Sound volume", {"Min": SN.VOL_RANGE[0], "Max": SN.VOL_RANGE[1], "Step": SN.VOL_STEP}),
    (DROP, "Button", "Put a board down", {}),
    ("LookHead", "Header", "Look", {}),
    (LIKE_JODI, "Toggle", "Like Jodi", {"NoQuickMenu": True}),
    (PICTURE, "Picture", "Deck picture", {"PicFolder": L.PIC_FOLDER, "PicPrefix": L.PIC_PREFIX, "PicCount": L.PIC_COUNT,
                                          "PicDefault": N.obj(N.TEX_DECK_DEFAULT)}),
    (GRIP, "Color", "Grip colour", {}),
    ("KeysHead", "Header", "Keys", {"Min": 1.0}),              # 0.2.0; Min 1: the section starts folded
] + [(k, "Key", label, KEY_MIN) for k, label, _ in KEY_FIELDS] + [
    ("RideHead", "Header", "Riding and falls", {}),
    (TOP, "Slider", "Top speed (m/s)", {"Min": ST.TOP_MS_RANGE[0], "Max": ST.TOP_MS_RANGE[1], "Step": ST.TOP_MS_STEP}),
    (TURN, "Slider", "Turning (%)", {"Min": ST.TURN_PCT_RANGE[0], "Max": ST.TURN_PCT_RANGE[1], "Step": ST.TURN_PCT_STEP}),
] + [(k, "Toggle", label, {}) for k, _, label, _ in TOGGLES] + [
    ("StampHead", "Header", "Trick stamp", {}),
    (STAMP_ON, "Toggle", "Trick stamp", {}),
    (STAMP_COLOR, "Color", "Stamp colour", {}),
    (STAMP_SIZE, "Slider", "Stamp size (%)", {"Min": SM.SIZE_RANGE[0], "Max": SM.SIZE_RANGE[1], "Step": SM.SIZE_STEP}),
    (STAMP_TOP, "Slider", "Stamp height (%)", {"Min": SM.TOP_RANGE[0], "Max": SM.TOP_RANGE[1], "Step": SM.TOP_STEP}),
    (TAB_HELP, "Tab", "Controls", {}),
] + [(k, "Header" if k.startswith("Head") else "Info", label, {}) for k, label, _ in HELP]
# greyed: LIKE_JODI for Jodi; PICTURE and GRIP for a follower who looks like Jodi (they then show Jodi's values); 0.2.0: TEAR while
# HURT is off; JODI_ONLY (her keys, riding options and the trick stamp) on a follower's page
LOOK_KEYS = [PICTURE, GRIP]
JODI_ONLY = KEYS + list(OPTION_VARS) + STAMP_KEYS


def entry_rows(cls): return {ROW + ENTRY: {"Caption": CAPTION, "Actor": cls, "Order": 0, "PerFigure": True}}


def field_rows():
    return {ROW + k: dict({"Entry": ROW + ENTRY, "Key": k, "Type": t, "Label": label, "Order": i + 1}, **extra)
            for i, (k, t, label, extra) in enumerate(FIELDS)}


def greyed(key, fig, own_of, hurt=False):
    """Python reference of Get AltUI Greyed (hurt: the toggle "Falls hurt Jodi")."""
    if key in JODI_ONLY and fig != L.JODI: return True
    if key == TEAR: return not hurt
    if key == LIKE_JODI: return fig == L.JODI
    if key in LOOK_KEYS: return not L.own(fig, own_of)
    return False


def like_jodi_value(fig, own_of):
    """The toggle's value: 1 for Jodi (greyed), else 1 while the follower has no look of her own."""
    return 0.0 if fig != L.JODI and L.own(fig, own_of) else 1.0


# stage 6: the board as a vehicle for AltUI's followers (AltUI_Vehicles, row struct S_AltUIModVehicle; MOD_UI.md "Your vehicle for
# followers"): its name in the follower's vehicle menu and the wedge's distance in m (spec: 3 m). No icon (AltUI's menu is text only)
VEHICLE_ROW = ROW + "Board"; VEHICLE_CAPTION = "DeadSk8 board"; VEHICLE_SPACING = 3.0


def vehicle_rows(cls): return {VEHICLE_ROW: {"Vehicle": cls, "Caption": VEHICLE_CAPTION, "Order": 0, "Spacing": VEHICLE_SPACING}}
