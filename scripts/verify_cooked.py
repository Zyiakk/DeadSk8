#!/usr/bin/env python3
"""What VERIFY OK does not see: the pak holds exactly our assets (no kit stand-ins), the loader row names BP_DS_Caller_C (a class
not built before the table cooks as null without an error), the mod table uses the game's DLC_Struct, the caller imports the board,
the board imports the panel, the balance bar (stage 4), (0.2.0) the caller imports W_DS_Stamp and the stamp's textures, the mesh and the rider's animations (stage 5: six; the spot imports the board) (stage 3: the trick, deck pose and game input functions); stage 2: the caller imports the save game, the built-in deck
picture and AltUI's two interfaces (by path; AltUI's assets are never in the pak: the file list is exactly ours); the cooked classes still carry the functions and calls the generators wrote (a missing
one means BPGen dropped a node) and nothing of a gamepad or a possess.
Usage: verify_cooked.py <DeadSk8.pak> (needs ALTUI_DEV)"""
import os, subprocess, sys, tempfile
S = os.path.join(os.environ["ALTUI_DEV"], "scripts"); sys.path.insert(0, S)
from uasset_props import read_summary, dump
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from deadsk8 import names as N, ride as R, pose as P, look as L, carry as C, sound as SN, spots as SPT, stamp as SM

FILES = {a.rsplit("/", 1)[-1] for a in N.pak_assets()}
STUBS = {"BlueprintToLoad_Struct", "BlueprintLoader", "DLC_Struct", "Jodi", "TKA_Controller", "Character_Player_Base"}
BOARD_NAMES = {"Mount", "Unseat", "Vanish", "Start Mount", "Step Off", "Throw Off", "Clear Input", "Clip Step", "Rider Tick", "Idle Tick",
               "Hold Pose", "Drop Pose", "Play Fall", "End Hold", "Hard Fall Over", "PlaySlotAnimationAsDynamicMontage",
               "Montage_SetPosition", "Montage_Stop", "Montage_IsPlaying", "LaunchCharacter", "K2_SetTimer", "Do Command", "Read Input", "Wheel Traces", "Ride Tick", "Place", "Helm", "Diag Text",
               "Diag Tick", "Diag Off", "K2_AttachToComponent", "K2_DetachFromActor", "DisableMovement", "SetIgnoreMoveInput",
               "SetMovementMode", "SetViewTargetWithBlend", "LineTraceSingle", "BreakHitResult", "MakeRotFromXZ", "RotateAngleAxis",
               "VInterpTo", "FInterpTo_Constant", "RInterpTo", "IsInputKeyDown", "AddToViewport", "SetLines", "Input Look Values",
               "View Sensitivity", "Apply Look", "CreateDynamicMaterialInstance", "SetTextureParameterValue", "SetVectorParameterValue",
               "LookTex", "LookDirty",
               # stage 3
               "Reset Tricks", "Deck Pose", "Game Input", "Hold Game Input", "Set Input Control Enabled", "Input Enabled",
               "K2_SetRelativeLocationAndRotation", "GetForwardVector", "GetUpVector", "Sin", "Sqrt", "Montage_SetPlayRate", "PoseStart",
               "TrickQ", "DeckFlip", "LandKind",
               # stage 4
               "Find Edge", "Snap", "Leave Grind", "Grind Step", "Start Manual", "Manual Step", "Press Grind", "Air Grind", "Balance Hud", "Bal Off",
               "SphereTraceSingle", "Cross_VectorVector", "RandomBool", "LinearColorLerp", "GetPlayerPawn", "Set Balance", "Grind", "Hold", "Bal",
               "GrindLock", "GrindArm",
               # stage 5
               "Hold Still", "Free Still", "Holster", "Give Weapon Back", "Weapon Back Check", "StowedBy", "Remounts", "Draw Block", "Start Pick", "Start Drop", "Pose Off", "Carry Off", "Lay Down", "Release", "Carry Tick",
               "Holster Weapon", "in hand weapon", "Wanna Use Focused Item", "Action Animation Name Next", "Action Animation Name Current",
               "IsAnyMontagePlaying", "ComposeTransforms", "K2_GetComponentToWorld", "RLerp", "VLerp", "IsMovingOnGround", "GetRightVector",
               "Carrier", "CarryPh", "CarryPose", "PickAfter", C.CARRY_SOCKET, C.CARRY_SLOT,
               # stage 6: the follower's board (AltUI's BPI_AltUIVehicle) and its autopilot
               "Auto Step", "Catch Up", "Escort Place", "Escort Step", "AltUI Vehicle Summon", "AltUI Vehicle State", "AltUI Vehicle Follow",
               "AltUI Vehicle Disembark", "AltUI Vehicle Board", "AltUI Vehicle Dismiss", "WasRecentlyRendered", "RandomFloat", "DegAtan2",
               "Escort", "Pilot", "EscState", "EscStop", "FollowTarget", "FollowOffset", "GrindFor", "RawCrash", "Catches",
               # 2026-12-15: a follower down lets go, AltUI's fight signal
               "Pilot Check", "PilotLying", "PilotBusy", "Is Ragdoll ?", "IsAnyMontagePlaying", "AltUI Vehicle Fight", "Fight", "Downs", "Fights", "Repicks",
               # stage 7: sounds, the follower line, the held course
               "Sound Step", "Play Cue", "SpawnSoundAttached", "SetVolumeMultiplier", "SetPitchMultiplier", "FadeIn", "IsPlaying",
               "SoundVol", "EscLine", "ApHDir", "ApRevT", "ApSlowT",
               # vehicle spots (2026-12-15)
               "Racked", "LookFixed", "FromSpot",
               # 0.2.0 tasks 5 + 6: Falls hurt Jodi, Damage tears clothes, Ragdoll on hard falls
               "Hold Input", "Fall Hurt", "Start Ragdoll", "Rag Tick", "Rag Get Up", "Rag Done", "Rag Off", "Got Hurt", "Health Max",
               "Allow Scars", "ScarsWas", "Change Ragdoll State", "SetAllPhysicsLinearVelocity", "Update Actor Location for Ragdoll",
               "Get Section for Getup Montage", "Can I Stand", "Change Nomontage Time", "PlaySlotAnimationAsDynamicMontage", "GetPhysicsLinearVelocity", "LoadAsset_Blocking",
               "RagPh", "RagSec", "RagInputOff",
               # 0.2.0 task 7b: the trick stamp's counting (read by the caller: StampWords, StampSeq)
               "Stamp It", "StampMask", "StampSpin", "StampPitch", "StampOk", "StampWords", "StampSeq",
               # 2026-12-18: the board camera (Helm, Mount)
               "CamZoom", "CamFollowOn", "TargetArmLength", "FInterpTo",
               # 2026-12-18: Hide the crosshair while riding
               "HideDotOn", "Hold Game Dot", "Free Game Dot", "Image_crosshair_point", "DotOpacity", "ApTH", "Carry Tuck", "SetAllUseCCD", "Put Clear", "Fall Tilt Tick", "FallRel0", "K2_TeleportTo", "IsSimulatingPhysics", "GetCurrentActiveMontage"} \
    | set(SM.BOARD_FUNCS) | set(SN.BP_FUNCS) | set(R.BP_FUNCS) | set(P.BP_FUNCS) | (set(C.BP_FUNCS) - set(C.CALLER_FUNCS))
CALLER_NAMES = {"DiagAllowed", "FileExists", "Poll Keys", "Call Board", "Fresh", "IsInputKeyDown", "LineTraceSingle", "GetActorForwardVector", "K2_GetActorRotation",
                "Vector_Distance2D", "Find Lying", "Drop Board", "Load Settings", "Save Settings", "Save Soon", "Save Now", "Look Changed",
                "Pic Tex", "Ensure Folder", "Dress", "Sync Looks", "GetAllActorsOfClass", "FileExists", "ImportFileAsTexture2D",
                "DirectoryExists", "ExportRenderTarget", "Key_IsValid", "Get AltUI Value", "Get AltUI Color", "Get AltUI Text", "Get AltUI Key",
                "Get AltUI Greyed", "On AltUI Figure", "On AltUI Changed", "On AltUI Text Changed", "On AltUI Color Changed",
                "On AltUI Key Changed", "PicOf", "GripOf", "OwnOf",
                # stage 5
                "Call Hold", "Use Down", "Use Press", "GetActionMappingByName", "Focus Item Component", "Use", "CallT", "SelectObject",
                # stage 7
                "SoundVol", "Escort Line", "EscLine",
                # vehicle spots (2026-12-15)
                "Scan Spots", "Spot Board", "Dress Spot", "Spot Own Pic", "SpOwnN", "GetAllActorsWithTag", "Conv_NameToString", "Conv_VectorToLinearColor", "SpPose",
                "SpGrip", "SpDeck", "SpotBoards", SPT.SPOT_TAG,
                # 0.2.0 task 6 fix: Jodi Free reads the board's ragdoll phase
                "RagPh",
                # 0.2.0 task 7b: the trick stamp (its settings, the board's count, the widget's functions, the viewport)
                "Stamp Check", "Stamp Start", "Stamp Tick", "Stamp Tex", "StampOn", "StampColor", "StampSize", "StampTop", "StampSeq",
                "StampWords", "Put", "Hide", "GetViewportSize", "GetViewportScale", "Blueprint_GetSizeX",
                # 2026-12-18: the board camera's wheel zoom and the follow toggle
                "Cam Zoom", "Escort Turn", "CamZoom", "CamFollowOn", "GetInputAnalogKeyState", "bShowMouseCursor"} \
    | set(L.BP_FUNCS) | set(C.CALLER_FUNCS) | set(SPT.BP_FUNCS) | set(SM.CALLER_FUNCS)
STAMP_NAMES = {"Put", "Hide", "GetChildAt", "SlotAsCanvasSlot", "SetPosition", "SetSize", "SetBrushFromTexture", "SetColorAndOpacity",
               "SetRenderOpacity", "SetVisibility"} | {"S%d" % k for k in range(SM.SLOTS)}
SPOT_NAMES = {"LineTraceSingle", "SetLifeSpan", "Board", "ArrowComponent"}
ALTUI_IMPORTS = {"/Game/Mod/AltUI/BPI_AltUIMod", "/Game/Mod/AltUI/BPI_AltUIModFigure"}
BOARD_ALTUI = {"/Game/Mod/AltUI/BPI_AltUIVehicle"}        # stage 6: the board implements it (never in our pak)
FORBIDDEN = ("Gamepad", "Possess")
errs = []


def names_of(path): return {str(n) for n in read_summary(path)[1]}
def imp_names(path): return {i[3] for i in read_summary(path)[2]}


with tempfile.TemporaryDirectory() as d:
    subprocess.run([sys.executable, os.path.join(S, "pak11_extract.py"), sys.argv[1], d, "."], check=True, stdout=subprocess.DEVNULL)
    paths = {os.path.splitext(f)[0]: os.path.join(r, f) for r, _, fs in os.walk(d) for f in fs if f.endswith(".uasset")}
    found = set(paths)
    if found != FILES: errs.append("pak holds %s" % sorted(found ^ FILES))
    if found & STUBS: errs.append("kit stand-ins in the pak: %s" % sorted(found & STUBS))
    p = lambda n: paths[n]
    if not errs:
        rows = dump(p("TKA_BlueprintLoader"))["TKA_BlueprintLoader"]
        if rows["props"].get("RowStruct") != "import:BlueprintToLoad_Struct (UserDefinedStruct)": errs.append("loader table struct %s" % rows["props"])
        row = rows.get("rows", {}).get(N.MOD) or {}
        cls = [v for k, v in row.items() if k.startswith("Actor_Class")]
        if cls != ["import:BP_DS_Caller_C (BlueprintGeneratedClass)"]: errs.append("loader row Actor Class is %s (row %s)" % (cls, row))
        mt = dump(p("TKA_Mod_Table"))["TKA_Mod_Table"]
        if "/Game/Project/Tables/DLC_Struct" not in imp_names(p("TKA_Mod_Table")) or N.MOD not in mt.get("rows", {}): errs.append("mod table %s" % mt)
        ci, bi, si = imp_names(p("BP_DS_Caller")), imp_names(p("BP_DS_Board")), imp_names(p("BP_DS_BoardSpot"))
        for want, have, who in ((N.STAMP, ci, "caller"),) + tuple((t, ci, "caller") for t in N.STAMP_TEX) + ((N.BOARD, ci, "caller"), (N.SPOT, ci, "caller"), (N.BOARD, si, "spot"), (N.SG, ci, "caller"), (N.TEX_DECK_DEFAULT, ci, "caller"), (N.DIAG, bi, "board"), (N.BALANCE, bi, "board"),
                                (N.MESH_BOARD, bi, "board")) + tuple((a, bi, "board") for a in N.ANIMS) + tuple((a, ci, "caller") for a in ALTUI_IMPORTS) \
                                + tuple((a, bi, "board") for a in BOARD_ALTUI) + tuple((SN.path(s.name), bi, "board") for s in SN.SOUNDS):
            if want not in have: errs.append("%s does not import %s" % (who, want))
        for asset, want in (("BP_DS_Board", BOARD_NAMES), ("BP_DS_Caller", CALLER_NAMES), ("BP_DS_BoardSpot", SPOT_NAMES), ("W_DS_Stamp", STAMP_NAMES)):
            have = names_of(p(asset))
            if want - have: errs.append("%s lacks %s" % (asset, sorted(want - have)))
            bad = [n for n in have for f in FORBIDDEN if f in n]
            if bad: errs.append("%s names %s" % (asset, bad))

if errs:
    print("VERIFY COOKED FAILED"); [print("  " + e) for e in errs]; sys.exit(1)
print("VERIFY COOKED OK %d assets" % len(FILES))
