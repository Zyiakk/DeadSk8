"""Names shared by the DeadSk8 build: kit paths, assets, build folders."""
import os

MOD = "DeadSk8"
VERSION = "0.2.0"          # the release (versions/<VERSION>/, CHANGELOG.md, tag v<VERSION>); the mod table shows 0.1
ROOT = "/Game/Mod/" + MOD
BOARD = ROOT + "/BP_DS_Board"
BOARD_CLASS = BOARD + ".BP_DS_Board_C"
CALLER = ROOT + "/BP_DS_Caller"
CALLER_CLASS = CALLER + ".BP_DS_Caller_C"
DIAG = ROOT + "/W_DS_Diag"
DIAG_CLASS = DIAG + ".W_DS_Diag_C"
BALANCE = ROOT + "/W_DS_Balance"          # stage 4: the balance bar of grinds and manuals
BALANCE_CLASS = BALANCE + ".W_DS_Balance_C"
STAMP = ROOT + "/W_DS_Stamp"              # 0.2.0 task 7b: the trick stamp (scripts/deadsk8/stamp.py), shown by the caller
STAMP_CLASS = STAMP + ".W_DS_Stamp_C"
SPOT = ROOT + "/BP_DS_BoardSpot"          # stage 5: placeable in maps, spawns a lying board at level start (also AltUI's button)
SPOT_CLASS = SPOT + ".BP_DS_BoardSpot_C"
MESH = ROOT + "/Mesh"
MESH_BOARD = MESH + "/SM_DS_Board"
MATS = ROOT + "/Materials"
TEX = ROOT + "/Textures"
MAT_GRIP, MAT_WOOD, MAT_METAL = MATS + "/M_DS_Grip", MATS + "/M_DS_Wood", MATS + "/M_DS_Metal"
MAT_WHEEL, MAT_BUSH = MATS + "/M_DS_Urethane", MATS + "/M_DS_Bushing"
MAT_DECK = MATS + "/M_DS_Deck"           # stage 2: the underside's picture (look.py): texture parameter Picture, vectors FitA, FitB
SLOTS = ["Grip", "Wood", "Metal", "Wheel", "Bush", "Deck"]  # the mesh's material slots, in this order
TEX_SLOTS = SLOTS[:5]                    # slots painted by tools/ds_skin.py (a _D, _N, _M set each); Deck shows a picture
SLOT_MATS = {"Grip": MAT_GRIP, "Wood": MAT_WOOD, "Metal": MAT_METAL, "Wheel": MAT_WHEEL, "Bush": MAT_BUSH, "Deck": MAT_DECK}
DECK_PARAM, FIT_A, FIT_B = "Picture", "FitA", "FitB"
TEX_DECK_DEFAULT = TEX + "/T_DS_DeckDefault"     # the built-in deck picture (tools/ds_deck.py)
# 0.2.0 task 7b: the stamp's words (tools/ds_stamp.py texture_name without T_DS_Stamp_), word n of stamp.py is entry n - 1
STAMP_WORDS = ["Kickflip", "Heelflip", "ShoveIt", "Grab", "ChristAir", "180", "360", "540", "720", "5050", "Boardslide", "Manual",
               "NoseManual", "Plus", "Frontflip", "Backflip"]
STAMP_TEX = [TEX + "/T_DS_Stamp_" + w for w in STAMP_WORDS]   # UI textures: no mips, UserInterface2D, sRGB
SG = ROOT + "/SG_DeadSk8"                # stage 2: the save game (keys, looks per figure), slot SAVE_SLOT
SG_CLASS = SG + ".SG_DeadSk8_C"
SAVE_SLOT = "DeadSk8"
GRIP_PARAM = "GripColor"                 # vector parameter of M_DS_Grip: the grip's colour (linear); stage 2 sets it per rider
GRIP_DEFAULT = (0.02, 0.02, 0.02)
GRIP_TONE = 0.80                         # mean linear value of T_DS_Grip_D: the material divides by it, so GripColor is the mean colour

ANIM = ROOT + "/Anim"
ANIM_RIDE, ANIM_STUMBLE, ANIM_FALL = ANIM + "/A_DS_Ride", ANIM + "/A_DS_Stumble", ANIM + "/A_DS_Fall"
ANIM_PICK, ANIM_CARRY, ANIM_DROP = ANIM + "/A_DS_Pick", ANIM + "/A_DS_Carry", ANIM + "/A_DS_Drop"   # stage 5 (scripts/deadsk8/carry.py)
ANIMS = [ANIM_RIDE, ANIM_STUMBLE, ANIM_FALL, ANIM_PICK, ANIM_CARRY, ANIM_DROP]
SKELETON = "/Game/Project/Character/Jodi/Body/Female_Skeleton"     # the game's skeleton the animations are imported on (never packed)


def tex_name(slot, kind): return "T_DS_%s_%s" % (slot, kind)


# (texture, kind) per slot: _D base colour (sRGB), _N normal (DirectX green), _M packed mask (R occlusion, G roughness, B metallic)
TEXTURES = [(tex_name(s, k), kind) for s in TEX_SLOTS for k, kind in (("D", "color"), ("N", "normal"), ("M", "mask"))]


def obj(path): return "%s.%s" % (path, path.rsplit("/", 1)[1])


def build_dir(w): return os.path.join(w, "build", "deadsk8")


def pak_assets():
    """Every asset the pak holds, relative to ROOT without extension (build.sh checks the pak list, verify_cooked.py the cooked pak)."""
    rel = lambda p: p[len(ROOT) + 1:]
    return [rel(p) for p in (BOARD, CALLER, DIAG, BALANCE, SPOT, MESH_BOARD, SG, TEX_DECK_DEFAULT, STAMP)] + [rel(p) for p in ANIMS] + [rel(SLOT_MATS[s]) for s in SLOTS] \
        + [rel(TEX + "/" + t) for t, _ in TEXTURES] + [rel(p) for p in STAMP_TEX] + ["TKA_BlueprintLoader", "TKA_Mod_Table", "AltUI_Entries", "AltUI_Fields", "AltUI_Vehicles"] \
        + _sound_assets()


def _sound_assets():
    from deadsk8 import sound      # stage 7: the waves and their attenuation (sound.py imports this module)
    return sound.pak_assets()
