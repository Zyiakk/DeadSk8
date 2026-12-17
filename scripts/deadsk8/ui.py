"""The board's page in AltUI's Mods tab (AltUI's MOD_UI.md): rows of AltUI_Entries / AltUI_Fields (gen_deadsk8.py) and the keys
BP_DS_Caller answers in BPI_AltUIMod (assets/gen/ds_bp_caller.py). PerFigure: AltUI names the figure the page is about through
BPI_AltUIModFigure.On AltUI Figure ("" = Jodi) before it reads the values. Labels are one text each (AltUI translates only its
own texts). Plain Python (the kit test reads it)."""
from deadsk8 import look as L, names as N, sound as SN

ENTRY = "DeadSk8"; CAPTION = "DeadSk8"
ROW = "DS_"                       # row names carry the mod's prefix (MOD_UI.md, "Row names")
CALL_KEY = "CallKey"
DIAG_KEY = "DiagKey"                # play test 3: no field any more; the caller's variable for the panel key (settings.KEY_DIAG)
DROP = "Drop"
LIKE_JODI, PICTURE, GRIP = "LikeJodi", "Deck", "Grip"
VOLUME = "Volume"                 # stage 7: "Sound volume" (SoundVol), one value for every board (not per figure)
KEYS = [CALL_KEY]                 # Key fields; their variables in BP_DS_Caller and SG_DeadSk8 carry the same names. Play test 3: the
                                  # diagnostic panel is no setting (no field, not saved); settings.DIAG_FILE switches it on for us
# play test 2: the tab "Controls" explains the keys and every trick (docs/controls/controls.html, shortened): Header rows for the
# sections, Info rows (label = the keys, text = what they do; AltUI's Info text column wraps). The texts are English only: AltUI
# translates only its own texts (MOD_UI.md), a mod's are what its tables and Get AltUI Text say. ASCII only (AltUI's font lacks
# symbols such as the degree sign). (key, keys, what they do) in page order; a key starting with "Head" is a section header.
HELP = [
    ("HeadFoot", "On foot", ""),
    ("HelpCall", "Call key (J), tap", "Call your board. Near a lying board you step onto it instead."),
    ("HelpCallHold", "Call key, hold 0.5 s", "Pick up a lying board, or put away the one you carry."),
    ("HelpUse", "E", "Step onto the board in front of you (when nothing else of the game is in focus)."),
    ("HeadRide", "Riding", ""),
    ("HelpPush", "W", "Push: 10 m/s in about 2 s; keep holding for up to 18 m/s (about 5.5 s more). Big ramps need that speed."),
    ("HelpBrake", "S", "Brake."),
    ("HelpCarve", "A / D", "Carve left / right; the faster, the wider."),
    ("HelpOff", "Call key, tap / hold", "Step off (fast: she stumbles); held, she steps off and picks the board up."),
    ("HelpCrash", "Crashes", "A wall at more than 2.5 m/s throws her off, from 6 m/s a hard fall. Get back on with the call key or E."),
    ("HeadAir", "Ollie and tricks", ""),
    ("HelpOllie", "Space, hold and release", "Hold while rolling to charge, release to pop: a tap jumps 25 cm, a full charge (0.5 s) 60 cm."),
    ("HelpKick", "Left click in the air", "Kickflip (also A + left click)."),
    ("HelpHeel", "D + left click", "Heelflip."),
    ("HelpShove", "S + left click", "Shove-it: the board turns 180 degrees under her feet."),
    ("HelpGrab", "W + left click, hold", "Grab, as long as you hold the button. Let go in time for the landing."),
    ("HelpFlipTime", "Timing", "A flip takes 0.37 s: charge the ollie fully and click right after the pop. Ramps give more air."),
    ("HelpSpin", "A / D in the air", "Spin rider and board, about 400 degrees a second (a 180 in half a second)."),
    ("HelpTilt", "Shift + W / S / A / D in the air", "Air control: W tips the nose down, S up, A / D roll the board left / right "
                                                     "(180 degrees a second). Match the board to the slope you land on. No spin and no "
                                                     "new trick while Shift is held."),
    ("HelpLand", "Landing", "Nose or tail within 35 degrees of the travel, the board within 35 degrees of the ground (Shift helps), "
                            "the trick done. Else she stumbles or falls. After a 180 she rides on fakie."),
    ("HeadGrind", "Grinds and manuals", ""),
    ("HelpGrind", "Right click on the ground", "Grind an edge in reach (at most 20 cm up), riding along it at 1 m/s or more, within 60 "
                                               "degrees of it. No edge in reach: a manual."),
    ("HelpAirGrind", "Right button held in the air", "Ollie onto a ledge or rail: she locks onto the edge she lands on."),
    ("HelpKinds", "50-50 / boardslide", "Board in line with the edge (under 45 degrees): 50-50. Turned across it (A / D in the "
                                        "air): boardslide."),
    ("HelpBal", "A / D on an edge", "Keep the balance bar in the middle; it drifts faster the longer the grind. Tipped over: she falls."),
    ("HelpLeave", "Space on an edge", "Ollie off (a flip out works too); or ride to the end. Too slow, the board drops off."),
    ("HelpNose", "W in a manual", "Nose manual. The manual uses the balance bar too; Space pops out."),
    ("HeadMore", "More", ""),
    ("HelpFollow", "Followers", "Choose DeadSk8 board in a follower's vehicle menu: she rides along and does tricks."),
]
HELP_TEXT = {k: t for k, _, t in HELP if not k.startswith("Head")}
TAB_SET, TAB_HELP = "TabSettings", "TabControls"
# (key, type, label, extra columns), in page order
FIELDS = [
    ("Pin", "Pin", "", {}),                                  # the tab row stays in view while a tab scrolls
    (TAB_SET, "Tab", "Settings", {}),
    (CALL_KEY, "Key", "Call key (board / get off)", {}),
    (VOLUME, "Slider", "Sound volume", {"Min": SN.VOL_RANGE[0], "Max": SN.VOL_RANGE[1], "Step": SN.VOL_STEP}),
    (DROP, "Button", "Put a board down", {}),
    ("LookHead", "Header", "Look", {}),
    (LIKE_JODI, "Toggle", "Like Jodi", {"NoQuickMenu": True}),
    (PICTURE, "Picture", "Deck picture", {"PicFolder": L.PIC_FOLDER, "PicPrefix": L.PIC_PREFIX, "PicCount": L.PIC_COUNT,
                                          "PicDefault": N.obj(N.TEX_DECK_DEFAULT)}),
    (GRIP, "Color", "Grip colour", {}),
    (TAB_HELP, "Tab", "Controls", {}),
] + [(k, "Header" if k.startswith("Head") else "Info", label, {}) for k, label, _ in HELP]
# greyed: LIKE_JODI for Jodi; PICTURE and GRIP for a follower who looks like Jodi (they then show Jodi's values)
LOOK_KEYS = [PICTURE, GRIP]


def entry_rows(cls): return {ROW + ENTRY: {"Caption": CAPTION, "Actor": cls, "Order": 0, "PerFigure": True}}


def field_rows():
    return {ROW + k: dict({"Entry": ROW + ENTRY, "Key": k, "Type": t, "Label": label, "Order": i + 1}, **extra)
            for i, (k, t, label, extra) in enumerate(FIELDS)}


def greyed(key, fig, own_of):
    """Python reference of Get AltUI Greyed."""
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
