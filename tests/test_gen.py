import json, os, re, sys, unittest
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(W, "scripts"), os.path.join(W, "assets", "gen")]
from deadsk8.paths import altui_dev
sys.path.insert(0, os.path.join(altui_dev(), "assets", "gen"))
from deadsk8 import names, ride as R, board as B, settings as ST, pose as P, look as L, ui as UI, carry as C, sound as SN, spots as SPT
from deadsk8 import stamp as SM


def funcs(bp): return {f["name"]: f for f in bp["functions"]}
def vars_(bp): return {v["name"] for v in bp["variables"]}
def comps(bp): return {c["name"]: c for c in bp["components"]}
def text(o): return json.dumps(o, default=lambda v: v.json() if hasattr(v, "json") else str(v))
def calls_self(f, name): return '"function": "%s"' % name in text(f)
def nodes(f): return {n["id"]: n for n in f["graph"]["nodes"]}
def calls(f, fn_name): return [n for n in f["graph"]["nodes"] if n.get("function") == fn_name]
def sets(f, var): return [n for n in f["graph"]["nodes"] if n["kind"] == "set" and n["var"] == var]
def src_of(f, ref):
    """The node a "@id.Pin" reference points at."""
    return nodes(f)[ref[1:].split(".")[0]]
def exec_next(f):
    """Exec successors per node id ("id:pin" sources count for their node)."""
    nx = {}
    for ch in f["graph"]["exec"]:
        for a, b in zip(ch, ch[1:]): nx.setdefault(a.split(":")[0], set()).add(b.split(":")[0])
    return nx
def reaches(f, a, b):
    nx = exec_next(f); seen, todo = set(), [a]
    while todo:
        n = todo.pop()
        for m in nx.get(n, ()):
            if m == b: return True
            if m not in seen: seen.add(m); todo.append(m)
    return False


class ExprTest(unittest.TestCase):
    def test_renamed(self):
        src = open(os.path.join(W, "assets", "gen", "ds_expr.py")).read()
        self.assertNotIn("_eh_", src); self.assertNotIn("an earlier vehicle mod", src)


class RideFuncsTest(unittest.TestCase):
    def test_one_pure_function_per_kernel_entry(self):
        import ds_bp_ride as RB
        fs = {f["name"]: f for f in RB.functions()}
        self.assertEqual(set(fs), set(R.BP_FUNCS))
        self.assertTrue(all(f.get("pure") for f in fs.values()))

    def test_constants_come_from_ride(self):
        src = open(os.path.join(W, "assets", "gen", "ds_bp_ride.py")).read()
        for c in ("250.0", "600.0", "980.0", "20.0"): self.assertNotIn(c, src, c)    # numbers live in ride.py only


class PoseFuncsTest(unittest.TestCase):
    def setUp(self):
        import ds_bp_pose as PB
        self.PB = PB; self.fs = {f["name"]: f for f in PB.functions()}

    def test_one_pure_function_per_pose_entry(self):
        self.assertEqual(set(self.fs), set(P.BP_FUNCS))
        self.assertTrue(all(f.get("pure") for f in self.fs.values()))

    def test_parameter_types(self):
        f = self.fs["DS_PoseTime"]
        self.assertEqual([(i["name"], i["type"]) for i in f["inputs"]],
                         [("Start", "int"), ("Frames", "int"), ("Phase", "float"), ("Ratio", "float"), ("Lift", "float")])
        self.assertEqual(f["outputs"][0]["type"], "float")

    def test_engine_nodes(self):
        self.assertTrue(calls(self.fs["DS_Lean"], "FInterpTo"))
        pt = self.fs["DS_PoseTime"]
        self.assertEqual(len(calls(pt, "FFloor")), 2); self.assertEqual(len(calls(pt, "Clamp")), 2)   # ratio and lift: round half up, int clamp
        self.assertTrue(calls(pt, "FClamp"))

    def test_constants_come_from_pose(self):
        src = open(os.path.join(W, "assets", "gen", "ds_bp_pose.py")).read()
        for c in ("LEAN_RATE", "FPS", "BLOCK", "SHOE_RATIOS", "SHOE_LIFTS"): self.assertIn("P." + c, src, c)
        for c in ("6.0", "30.0", "71", "4.0"): self.assertNotIn(c, src, c)




class BoardTest(unittest.TestCase):
    def setUp(self):
        import ds_bp_board as BD
        self.BD = BD; self.bp = BD.board_bp()

    def test_components(self):
        c = comps(self.bp)
        self.assertEqual(set(c), {"Root", "Deck", "Seat", "Arm", "Cam", "SndRoll", "SndRail", "SndLedge", "SndSlide"})   # stage 7: loops
        self.assertIn(names.obj(names.MESH_BOARD), str(c["Deck"]))
        self.assertIn("X=%r,Y=%r,Z=%r" % B.cm(B.SEAT), str(c["Seat"]))
        self.assertIn("NoCollision", str(c["Deck"]))


    def test_interface_to_the_caller(self):
        self.assertTrue({"Rider", "Cmd", "Mounted", "Speed", "Airborne"} <= vars_(self.bp))
        self.assertEqual((self.BD.CMD_NONE, self.BD.CMD_MOUNT, self.BD.CMD_LEAVE, self.BD.CMD_GONE), (0, 1, 2, 3))

    def test_states(self):
        self.assertTrue({"Phase", "Clip", "ClipPhase", "PushOn", "LeanNow", "LookIdle", "Crash"} <= vars_(self.bp))
        self.assertEqual((self.BD.PH_IDLE, self.BD.PH_MOUNT, self.BD.PH_RIDE, self.BD.PH_DISMOUNT), (0, 1, 2, 3))

    def test_functions(self):
        want = {"Hold Game Dot", "Free Game Dot", "Mount", "Unseat", "Vanish", "Do Command", "Read Input", "Clear Input", "Wheel Traces", "Ride Tick", "Place", "Helm",
                "Hold Pose", "Drop Pose", "Play Fall", "Throw Off", "Step Off", "Start Mount",
                "Rider Tick", "Idle Tick", "Clip Step", "End Hold", "Apply Look", "Reset Tricks", "Deck Pose", "Game Input",
                "Hold Game Input", "Find Edge", "Snap", "Leave Grind", "Grind Step", "Start Manual", "Manual Step", "Press Grind", "Air Grind",
                "Balance Hud", "Bal Off", "Corner Snap",
                # stage 5
                "Put Clear", "Carry Tuck", "Fall Tilt Start", "Fall Tilt Tick", "Fall Tilt Off",    # 2026-12-19
                "Hold Still", "Free Still", "Holster", "Give Weapon Back", "Weapon Back Check", "Draw Block", "Start Pick", "Start Drop", "Pose Off", "Carry Off", "Lay Down", "Release", "Carry Tick",
                # stage 6
                "Auto Step", "Catch Up", "Escort Place", "Pilot Check", "Escort Step", "AltUI Vehicle Summon", "AltUI Vehicle State",
                # stage 7
                "Sound Step", "Play Cue",
                # 0.2.0 tasks 5 + 6
                "Hold Input", "Fall Hurt", "Start Ragdoll", "Rag Tick", "Rag Get Up", "Rag Done", "Rag Off",
                # 0.2.0 task 7b
                "Stamp It"} \
            | set(SM.BOARD_FUNCS) | set(SN.BP_FUNCS) | set(R.BP_FUNCS) | set(P.BP_FUNCS) | (set(C.BP_FUNCS) - set(C.CALLER_FUNCS))
        self.assertEqual(set(funcs(self.bp)), want)

    def test_stage_4_ride_tick_order(self):
        f = funcs(self.bp)["Ride Tick"]
        n = nodes(f); ids = {n_["function"]: i for i, n_ in n.items() if n_.get("kind") == "call_self" and n_.get("function") in
                             ("Grind Step", "Manual Step", "Press Grind", "Air Grind", "Place")}
        for k in ("Grind Step", "Manual Step", "Press Grind", "Air Grind"): self.assertIn(k, ids)
        self.assertTrue(reaches(f, ids["Manual Step"], ids["Press Grind"]))
        lines = [i for i, n_ in n.items() if n_.get("function") == "LineTraceSingle"]
        self.assertTrue(any(reaches(f, ids["Air Grind"], l) for l in lines))     # the landing line after the air search
        self.assertEqual(len(sets(f, "Airborne")), 4)                            # pop, rolled off, loose and no grip, landed

    def test_stage_4_find_edge(self):
        f = funcs(self.bp)["Find Edge"]
        sw = calls(f, "SphereTraceSingle"); self.assertEqual(len(sw), 1); self.assertEqual(sw[0]["in"]["Radius"], repr(R.PROBE_R))
        self.assertEqual(len(calls(f, "LineTraceSingle")), 4)                     # A, B, C, D (the edge goes on)
        for k in ("DS_ProbeAt", "DS_ProbeAxis", "DS_ProbeCenter", "DS_EdgeNear", "DS_OutDir", "DS_Crease", "DS_EdgeDir", "DS_SnapOk",
                  "DS_AheadAt", "DS_GoesOn"):
            self.assertTrue(calls_self(f, k), k)
        loop = [n_ for n_ in f["graph"]["nodes"] if n_["kind"] == "macro"][0]
        self.assertEqual(loop["in"]["Last Index"], str(R.PROBE_N * R.PROBE_N - 1))
        gs = funcs(self.bp)["Grind Step"]
        self.assertEqual(calls(gs, "SphereTraceSingle")[0]["in"]["Radius"], repr(R.FOLLOW_R))
        self.assertEqual(len([n_ for n_ in gs["graph"]["nodes"] if n_.get("function") == "Leave Grind"]), 4)   # balance, ollie, stall, end

    def test_stage_4_read_input_and_clips(self):
        f = funcs(self.bp)["Read Input"]; t = text(f)
        self.assertIn('"KeyGrind"', t)                                         # 0.2.0: the key is a variable
        for v in ("GrindNow", "GrindArm", "GrindLock", "ManKind", "RmbWas"): self.assertTrue(sets(f, v), v)
        cs = text(funcs(self.bp)["Clip Step"])
        for name in ("Fifty", "Slide", "SlideNose", "SlideTail", "Manual", "NoseManual"): self.assertIn('"%d"' % P.clip_start(name), cs, name)
        dp = funcs(self.bp)["Deck Pose"]
        for k in ("DS_HoldRot", "DS_HoldLoc"): self.assertTrue(calls_self(dp, k), k)
        self.assertTrue(calls_self(funcs(self.bp)["Rider Tick"], "Balance Hud")); self.assertTrue(calls_self(funcs(self.bp)["Unseat"], "Bal Off"))

    def test_balance_widget(self):
        import ds_bp_balance as BW
        bp = BW.widget_bp(); self.assertEqual(bp["path"] if "path" in bp else names.BALANCE, names.BALANCE)
        self.assertEqual([f["name"] for f in bp["functions"]], [BW.SET_BALANCE])

    def test_ride_tick_uses_the_kernel(self):
        f = funcs(self.bp)["Ride Tick"]
        for k in ("DS_Align", "DS_Heading", "DS_TurnRate", "DS_Along", "DS_Speed", "DS_IsVert", "DS_LipN", "DS_Air", "DS_VertLock", "DS_LandOk", "DS_LandFwd"):
            self.assertTrue(calls_self(f, k), k)

    def test_ride_tick_sets_the_crash_kind_like_the_sim(self):
        f = funcs(self.bp)["Ride Tick"]
        self.assertEqual(len(calls(f, "DS_CrashKind")), 2)                       # wall and bad landing
        self.assertEqual(len(sets(f, "Crash")), 3)                               # cleared, wall, bad landing
        self.assertEqual(sets(f, "Crash")[0]["in"]["Crash"], "0")
        ex = [c for ch in f["graph"]["exec"] for c in ch]
        self.assertEqual(ex[ex.index("entry") + 1], sets(f, "Crash")[0]["id"])  # first step, as st.crash = 0 in sim_ride.tick
        land = sets(f, "Crash")[2]; k = src_of(f, land["in"]["Crash"])
        mx = src_of(f, k["in"]["Speed"]); self.assertEqual(mx["function"], "FMax"); self.assertEqual(mx["in"]["B"], repr(float(R.BAD_LAND_MIN)))

    def test_stage_3_ride_tick(self):
        f = funcs(self.bp)["Ride Tick"]
        for k in ("DS_PopVel", "DS_Spin", "DS_TrickStep", "DS_TrickDone", "DS_LandYawOk", "DS_HardLand", "DS_IsVert"):
            self.assertTrue(calls_self(f, k), k)
        self.assertEqual(len(sets(f, "Airborne")), 4)                            # pop, rolled off, loose and no grip, landed
        self.assertEqual(len(sets(f, "PopNow")), 2)                              # used by the pop, dropped at a wall

    def test_stage_3_read_input(self):
        f = funcs(self.bp)["Read Input"]; t = text(f)
        for k in ("DS_Charge", "DS_TrickKind"): self.assertTrue(calls_self(f, k), k)
        self.assertIn('"KeyPop"', t); self.assertIn('"KeyTrick"', t)              # 0.2.0: the keys are variables
        for v in ("PopNow", "TrickQ", "SpinLock", "InSpin", "GrabHeld", "SpaceWas", "LmbWas", "Charge"): self.assertTrue(sets(f, v), v)
        self.assertNotIn("Gamepad", t)

    def test_christ_air_read_input_and_clip(self):
        """0.2.0: a fresh KeyChrist press in the air queues the Christ Air (QWas, ChristFresh), its key is then the held one
        (GrabHeld); Clip Step knows its clip; nothing more for the landing (a trick open at it is a bad landing already)."""
        f = funcs(self.bp)["Read Input"]; t = text(f)
        for v in ("ChristFresh", "QWas", "GrabHeld"): self.assertTrue(sets(f, v), v)
        self.assertIn('"KeyChrist"', t); self.assertIn('"%d"' % R.CHRIST, t)
        self.assertIn('"%d"' % P.clip_start("Christ"), text(funcs(self.bp)["Clip Step"]))
        self.assertTrue({"ChristFresh", "QWas"} <= vars_(self.bp))

    def test_stage_3_clips(self):
        f = funcs(self.bp)["Clip Step"]
        for k in ("DS_CrouchLevel", "DS_Crouch", "DS_TrickPhase"): self.assertTrue(calls_self(f, k), k)
        hp = funcs(self.bp)["Hold Pose"]; play = calls(hp, "PlaySlotAnimationAsDynamicMontage")[0]
        sel = src_of(hp, play["in"]["BlendInTime"]); self.assertEqual(sel["function"], "SelectFloat")
        self.assertEqual((sel["in"]["A"], sel["in"]["B"]), (repr(self.BD.POSE_XFADE), repr(self.BD.POSE_BLEND)))
        self.assertTrue(sets(hp, "PoseStart"))

    def test_deck_pose_moves_only_the_model(self):
        f = funcs(self.bp)["Deck Pose"]
        n = calls(f, "K2_SetRelativeLocationAndRotation"); self.assertEqual(len(n), 1)
        self.assertEqual(src_of(f, n[0]["in"]["self"])["var"], "Deck")
        for k in ("DS_DeckRot", "DS_DeckLoc", "DS_TrickPhase"): self.assertTrue(calls_self(f, k), k)
        self.assertTrue(calls_self(funcs(self.bp)["Rider Tick"], "Deck Pose")); self.assertTrue(calls_self(funcs(self.bp)["Reset Tricks"], "Deck Pose"))
        for fn_ in ("Throw Off", "Start Mount"): self.assertTrue(calls_self(funcs(self.bp)[fn_], "Reset Tricks"), fn_)

    def test_game_input_off_while_riding(self):
        on = [n for n in calls(funcs(self.bp)["Mount"], "Game Input")]; off = [n for n in calls(funcs(self.bp)["Unseat"], "Game Input")]
        self.assertEqual([n["in"]["On"] for n in on], ["false"]); self.assertEqual([n["in"]["On"] for n in off], ["true"])
        self.assertTrue(calls(funcs(self.bp)["Game Input"], "Set Input Control Enabled"))
        hg = funcs(self.bp)["Hold Game Input"]
        self.assertEqual([n["in"]["control"] for n in calls(hg, "Set Input Control Enabled")], ["false"])
        self.assertTrue(calls_self(funcs(self.bp)["Rider Tick"], "Hold Game Input"))

    def test_wall_crash_kind_before_the_stop(self):
        f = funcs(self.bp)["Ride Tick"]
        wall = sets(f, "Crash")[1]["id"]
        stop = [n["id"] for n in sets(f, "Speed") if n["in"]["Speed"] == "0.0"][0]
        chain = [ch for ch in f["graph"]["exec"] if wall in ch][0]
        self.assertLess(chain.index(wall), chain.index(stop))

    def test_hold_pose(self):
        f = funcs(self.bp)["Hold Pose"]; t = text(f)
        self.assertTrue(calls_self(f, "DS_PoseTime"))
        play = calls(f, "PlaySlotAnimationAsDynamicMontage"); self.assertEqual(len(play), 1)
        self.assertEqual(play[0]["in"]["SlotNodeName"], "DefaultSlot")
        self.assertEqual(play[0]["in"]["Asset"], names.obj(names.ANIM_RIDE))
        for k in ("Montage_SetPosition", "Montage_SetPlayRate", "Montage_IsPlaying"): self.assertTrue(calls(f, k), k)
        self.assertIn('"Heels Height Ratio"', t); self.assertIn('"Heel Height"', t); self.assertIn("AsCharacter Player Base", t)

    def test_drop_pose_stops_only_our_montage(self):
        own = {"Drop Pose": "Pose", "Pose Off": "CarryPose", "Carry Off": "CarryMont"}      # stage 5: the carry pose, the pick / drop
        for name, var in own.items():
            f = funcs(self.bp)[name]
            for st in calls(f, "Montage_Stop"):
                src = src_of(f, st["in"]["Montage"]); self.assertEqual((src["kind"], src["var"]), ("get", var), name)
            self.assertTrue(calls(f, "Montage_Stop"), name)
        for name, g in funcs(self.bp).items():
            if name not in own: self.assertFalse(calls(g, "Montage_Stop"), name)

    def test_play_fall_names_both_falls_and_holds_her_input(self):
        f = funcs(self.bp)["Play Fall"]
        assets = {n["in"]["Asset"] for n in calls(f, "PlaySlotAnimationAsDynamicMontage")}
        self.assertEqual(assets, {names.obj(names.ANIM_STUMBLE), names.obj(names.ANIM_FALL)})
        self.assertTrue(calls(f, "K2_SetTimer"))
        self.assertEqual(calls(f, "K2_SetTimer")[0]["in"]["Time"], repr(float(P.HARD_FALL_HOLD)))

    def test_ignore_move_input_is_paired(self):
        ons = offs = 0
        for f in self.bp["functions"]:
            for n in calls(f, "SetIgnoreMoveInput"):
                if n["in"]["bNewMoveInput"] == "true": ons += 1
                else: offs += 1
        self.assertEqual((ons, offs), (3, 3))          # Mount / Unseat, hard fall / End Hold, stage 5: Hold Still / Free Still

    def test_end_play_releases_the_hold(self):
        t = text(self.bp["event_graph"])
        self.assertIn('"function": "End Hold"', t); self.assertIn('"name": "Hard Fall Over"', t)

    def test_throw_off(self):
        f = funcs(self.bp)["Throw Off"]
        self.assertTrue(calls(f, "LaunchCharacter")); self.assertTrue(calls_self(f, "DS_CrashVel")); self.assertTrue(calls_self(f, "Play Fall"))
        self.assertTrue(calls_self(f, "Unseat")); self.assertTrue(calls_self(f, "DS_ThrowLift"))   # 2026-12-16: never into the floor
        ex = [c for ch in f["graph"]["exec"] for c in ch]
        rot = [n["id"] for n in calls(f, "Put Clear")][0]; la = calls(f, "LaunchCharacter")[0]["id"]
        self.assertLess(ex.index(rot), ex.index(la))      # turned to the flight before the launch

    def test_rider_set_down_out_of_geometry(self):
        """2026-12-19: thrown off on a ramp her capsule stuck in it (flicker); TeleportTo moves her out, the plain set only as a fallback."""
        f = funcs(self.bp)["Put Clear"]; tp = calls(f, "K2_TeleportTo"); self.assertEqual(len(tp), 1)
        br = [n for n in f["graph"]["nodes"] if n["kind"] == "branch"][0]
        self.assertEqual(br["in"]["Condition"], "@%s.ReturnValue" % tp[0]["id"])
        st = calls(f, "K2_SetActorLocationAndRotation")[0]["id"]; self.assertIn([br["id"] + ":else", st], [c[:2] for c in f["graph"]["exec"]])
        for fn_ in ("Throw Off", "Unseat"):
            self.assertTrue(calls_self(funcs(self.bp)[fn_], "Put Clear"), fn_)
            self.assertFalse(calls(funcs(self.bp)[fn_], "K2_SetActorLocationAndRotation"), fn_)
        us = funcs(self.bp)["Unseat"]; ex = [c for ch in us["graph"]["exec"] for c in ch]
        col = calls(us, "SetActorEnableCollision")[0]["id"]; pc = calls(us, "Put Clear")[0]["id"]
        self.assertLess(ex.index(col), ex.index(pc))      # her collision on before the free place is looked for

    def test_carried_board_tucked_under_her_forearm(self):
        """2026-12-19: carried, the board's top end hid her forearm; Carry Tuck turns it once about its nose end (tail end TUCK_CM along
        her facing), right before it is hung on CARRY_SOCKET."""
        bp = funcs(self.bp); tk = bp["Carry Tuck"]
        for c in ("TransformLocation", "MakeRotFromXZ", "GreaterGreater_VectorRotator", "K2_SetActorLocationAndRotation", "GetActorForwardVector"):
            self.assertTrue(calls(tk, c), c)
        self.assertIn(repr(C.TUCK_CM), text(tk))
        ct = bp["Carry Tick"]; ex = [c for ch in ct["graph"]["exec"] for c in ch]
        tu = calls(ct, "Carry Tuck"); self.assertEqual(len(tu), 1)
        at = calls(ct, "K2_AttachToComponent")[0]["id"]; self.assertLess(ex.index(tu[0]["id"]), ex.index(at))
        self.assertNotIn('"Grip To Hand"', text(ct))

    def test_ragdoll_uses_ccd(self):
        """2026-12-19: ragdolled limbs fell through ramps: CCD on with the ragdoll, off again at the get-up."""
        bp = funcs(self.bp)
        self.assertEqual([n["in"]["InUseCCD"] for n in calls(bp["Start Ragdoll"], "SetAllUseCCD")], ["true"])
        self.assertEqual([n["in"]["InUseCCD"] for n in calls(bp["Rag Get Up"], "SetAllUseCCD")], ["false"])

    def test_hard_fall_tilts_her_onto_the_slope(self):
        """2026-12-19: after a hard fall on a ramp she lay half inside it: the mesh tilted to the ground's normal while A_DS_Fall runs."""
        bp = funcs(self.bp); pf = bp["Play Fall"]; self.assertTrue(calls(pf, "Fall Tilt Start"))
        tk = bp["Fall Tilt Tick"]
        for c in ("LineTraceSingle", "MakeRotFromZX", "InverseTransformDirection", "ComposeRotators", "RLerp", "K2_SetRelativeRotation"):
            self.assertTrue(calls(tk, c), c)
        self.assertIn('"DS_FallTiltW"', text(tk)); self.assertTrue(calls(tk, "Fall Tilt Off"))
        self.assertTrue(calls(bp["Mount"], "Fall Tilt Off"))
        ex = [c for ch in bp["Mount"]["graph"]["exec"] for c in ch]
        self.assertLess(ex.index(calls(bp["Mount"], "Fall Tilt Off")[0]["id"]), ex.index(calls(bp["Mount"], "K2_SetActorRelativeTransform")[0]["id"]))
        t = text(self.bp["event_graph"]); self.assertIn('"Fall Tilt Tick"', t); self.assertIn('"Fall Tilt Off"', t)
        self.assertEqual(R.fall_tilt_w(0.0), 0.0); self.assertEqual(R.fall_tilt_w(1.0), 1.0); self.assertEqual(R.fall_tilt_w(R.FALL_TILT_END), 0.0)

    def test_start_mount_sets_the_phase_only_when_mounted(self):
        f = funcs(self.bp)["Start Mount"]; nd = nodes(f)
        ph = sets(f, "Phase")[0]["id"]; mo = [n["id"] for n in f["graph"]["nodes"] if n.get("function") == "Mount"][0]
        br = [n for n in nd.values() if n["kind"] == "branch" and src_of(f, n["in"]["Condition"]).get("var") == "Mounted"]
        self.assertEqual(len(br), 1)
        self.assertTrue(reaches(f, mo, br[0]["id"]))
        then = [ch for ch in f["graph"]["exec"] if ch[0] == br[0]["id"] + ":then"]
        self.assertTrue(then and ph in then[0])
        self.assertFalse(any(ch[0] == br[0]["id"] + ":else" and ph in ch for ch in f["graph"]["exec"]))

    def test_step_off_walks_and_mount_keeps_move_none(self):
        so = funcs(self.bp)["Step Off"]
        self.assertTrue(calls_self(so, "Unseat"))
        self.assertEqual([n["in"]["NewMovementMode"] for n in calls(so, "SetMovementMode")], ["MOVE_Walking"])
        self.assertTrue(calls(funcs(self.bp)["Mount"], "DisableMovement"))
        self.assertTrue(calls_self(funcs(self.bp)["Unseat"], "Drop Pose"))

    def test_helm_waits_for_the_idle_mouse(self):
        t = text(funcs(self.bp)["Helm"])
        self.assertIn('"LookIdle"', t); self.assertIn('"%r"' % float(ST.CAM_IDLE), t)


    def test_no_call_to_the_caller(self):
        for name, f in funcs(self.bp).items():
            for c in ("Call Board", "Poll Keys", "Fresh"): self.assertFalse(calls_self(f, c), (name, c))

    def test_no_function_named_like_a_variable(self):
        self.assertFalse(set(funcs(self.bp)) & vars_(self.bp))

    def test_no_gamepad_no_possess(self):
        t = text(self.bp)
        self.assertNotIn("Gamepad", t); self.assertNotIn("Possess", t)

    def test_augments_only_add_to_game_stubs(self):
        for a in self.BD.augments():
            self.assertEqual(a.get("mode"), "augment"); self.assertTrue(a["path"].startswith("/Game/Project/"), a["path"])
        cpb = [a for a in self.BD.augments() if a["path"].endswith("/Character_Player_Base")][0]
        self.assertEqual({v["name"] for v in cpb["variables"]}, {"Heels Height Ratio", "Heel Height", "Focus Item Component", "in hand weapon"})
        jodi = [a for a in self.BD.augments() if a["path"].endswith("/Jodi")]
        names_ = {v["name"] for a in jodi for v in a.get("variables", [])}
        self.assertFalse(names_ & {v["name"] for v in cpb["variables"]})            # never one name on parent and child


class PlayTest2(unittest.TestCase):
    """Play test Dead Ollie 2: loose board physics, upright mount, grind corners, weapon away while carrying, the draw keys taken."""
    def setUp(self):
        import ds_bp_board as BD, ds_bp_caller as CA
        self.BD, self.bp, self.caller = BD, BD.board_bp(), CA.caller_bp()

    def test_ride_tick_grip_and_lie(self):
        f = funcs(self.bp)["Ride Tick"]; t = text(f)
        for k in ("DS_Grips", "DS_LieKind", "DS_LieUp", "DS_LieSpeed", "DS_LieLoc", "DS_ApGlance"): self.assertTrue(calls_self(f, k), k)
        self.assertIn('"Mounted"', t); self.assertEqual(len(sets(f, "Resting")), 1)
        self.assertIn("SumF", text(funcs(self.bp)["Wheel Traces"])); self.assertIn("SumB", text(funcs(self.bp)["Wheel Traces"]))

    def test_grind_corner(self):
        f = funcs(self.bp)["Grind Step"]
        for k in ("DS_OnEdge", "DS_CornerOk", "Find Edge", "Corner Snap"): self.assertTrue(calls_self(f, k), k)
        cs = funcs(self.bp)["Corner Snap"]
        self.assertEqual(sets(cs, "Speed"), []); self.assertEqual(sets(cs, "Bal"), [])          # speed and balance carry on

    def test_start_mount_upright_first(self):
        f = funcs(self.bp)["Start Mount"]; n = nodes(f)
        ids = {n_["function"]: i for i, n_ in n.items() if n_.get("function") in ("Mount", "Place")}
        self.assertTrue(calls_self(f, "DS_MountUp")); self.assertTrue(calls_self(f, "DS_LandFwd"))
        self.assertTrue(reaches(f, ids["Place"], ids["Mount"]))

    def test_weapon_away_and_draw_keys(self):
        fs = funcs(self.bp)
        self.assertTrue(calls_self(fs["Carry Tick"], "Holster")); self.assertNotIn("HolsterT", vars_(self.bp))
        h = text(fs["Holster"])
        for k in ('"Wanna Equip"', "Holster Weapon", "Ani Notify Grab Weapon", "StowedWeapon"): self.assertIn(k, h)
        self.assertIn("Equip This Weapon", text(fs["Give Weapon Back"]))
        for f in ("Carry Off", "Release"):
            self.assertTrue(calls_self(fs[f], "Draw Block"), f)
            self.assertFalse(calls_self(fs[f], "Give Weapon Back"), f)     # play test 3: Release gave it back right before she got on
        self.assertTrue(calls_self(fs["Start Pick"], "Draw Block"))
        d = text(fs["Draw Block"])
        for k in ("EnableInput", "DisableInput", "Fire Button Holding"): self.assertIn(k, d)
        ev = [n_ for n_ in self.bp["event_graph"]["nodes"] if n_["kind"] == "input_key"]
        self.assertEqual(sorted(n_["key"] for n_ in ev), sorted(self.BD.DRAW_KEYS))
        for k in ("SpaceBar", "E", "W", "A", "S", "D", "C", "LeftShift"): self.assertNotIn(k, self.BD.DRAW_KEYS)
        self.assertIn("LeftMouseButton", self.BD.DRAW_KEYS)
        eg = text(self.bp["event_graph"])
        for n_ in ev: self.assertIn('"%s:Pressed"' % n_["id"], eg); self.assertIn('"%s:Released"' % n_["id"], eg)

    def test_air_control(self):
        fs = funcs(self.bp)
        self.assertIn('"KeyTilt"', text(fs["Read Input"])); self.assertEqual(ST.KEY_TILT, "LeftShift")
        for k in ("DS_TiltFwd", "DS_TiltUp"): self.assertTrue(calls_self(fs["Ride Tick"], k), k)
        for k in ("InPitch", "InRoll"): self.assertIn(k, text(fs["Clear Input"]))

    def test_help_texts(self):
        t = text(funcs(self.caller)["Help Texts"])                             # 0.2.0: built with the keys bound
        for k, _, v in UI.HELP:
            if k.startswith("Head"): continue
            self.assertIn('"%s"' % k, t)
            for is_key, p in UI.help_parts(v):
                if not is_key: self.assertIn(json.dumps(p)[1:-1], t)


class CallerTest(unittest.TestCase):
    def setUp(self):
        import ds_bp_caller as C
        self.bp = C.caller_bp()

    def test_functions(self):
        import modui as mu
        got = set(funcs(self.bp))
        self.assertEqual(got, {"Poll Keys", "Call Board", "Fresh", "Find Lying", "Drop Board", "Load Settings", "Save Settings",
                                               "Save Soon", "Look Changed", "Help Texts", "Pic Tex", "Ensure Folder", "Dress", "Sync Looks",
                                               "Call Hold", "Use Down", "Use Press", "Jodi Free", "Escort Turn", "Cam Zoom", "Scan Spots", "Spot Board", "Dress Spot", "Own Pic", "Spot Own Pic",
                                               mu.GET_VALUE, mu.GET_COLOR, mu.GET_TEXT, mu.GET_KEY, mu.GET_GREYED} | set(L.BP_FUNCS) | set(C.CALLER_FUNCS)
                         | set(SPT.BP_FUNCS)           # vehicle spots (2026-12-15)
                         | {"Stamp Check", "Stamp Start", "Stamp Tick", "Stamp Tex"} | set(SM.CALLER_FUNCS))     # 0.2.0 task 7b

    def test_talks_to_the_board_through_variables_only(self):
        for name, f in funcs(self.bp).items():
            for b in ("Mount", "Unseat", "Vanish", "Ride Tick", "Do Command", "Start Mount", "Step Off", "Throw Off", "Hold Pose", "Drop Pose",
                      "Play Fall"):
                self.assertFalse(calls_self(f, b), (name, b))

    def test_call_board(self):
        import ds_bp_board as BD
        f = funcs(self.bp)["Call Board"]; t = text(f)
        cmds = sorted(n["in"]["Cmd"] for n in sets(f, "Cmd"))
        self.assertEqual(cmds, sorted(str(c) for c in (BD.CMD_LEAVE, BD.CMD_MOUNT, BD.CMD_MOUNT, BD.CMD_GONE, BD.CMD_DROP)))   # stage 5: drop
        self.assertTrue(calls_self(f, "Find Lying"))
        fl = text(funcs(self.bp)["Find Lying"])          # stage 2: any lying board nobody rides, not only hers
        for v in ('"Mounted"', '"Speed"', '"Airborne"', '"GetAllActorsOfClass"'): self.assertIn(v, fl)
        self.assertIn(repr(float(R.MOUNT_R)), fl); self.assertIn(repr(float(R.MOUNT_MAX)), fl)

    def test_old_board_goes_only_when_a_new_one_spawns(self):
        import ds_bp_board as BD
        f = funcs(self.bp)["Call Board"]
        gone = [n["id"] for n in sets(f, "Cmd") if n["in"]["Cmd"] == str(BD.CMD_GONE)][0]
        tr = [n["id"] for n in f["graph"]["nodes"] if n.get("function") == "LineTraceSingle"][0]
        sp = [n["id"] for n in f["graph"]["nodes"] if n["kind"] == "spawn"][0]
        self.assertTrue(reaches(f, tr, gone)); self.assertTrue(reaches(f, gone, sp)); self.assertFalse(reaches(f, gone, tr))

    def test_mount_distance_is_horizontal(self):
        f = funcs(self.bp)["Find Lying"]
        self.assertTrue(calls(f, "Vector_Distance2D")); self.assertFalse(calls(f, "Vector_Distance"))

    def test_spawn_yaw_is_her_yaw_minus_90(self):
        f = funcs(self.bp)["Call Board"]
        sp = [n for n in f["graph"]["nodes"] if n["kind"] == "spawn"][0]
        tf = src_of(f, sp["in"]["SpawnTransform"]); rot = src_of(f, tf["in"]["Rotation"])
        sub = src_of(f, rot["in"]["Yaw"])
        self.assertEqual((sub["function"], sub["in"]["B"]), ("Subtract_FloatFloat", "90.0"))
        loc = src_of(f, tf["in"]["Location"]); self.assertEqual(loc["function"], "Add_VectorVector")
        self.assertIn(repr(float(ST.SPAWN_AHEAD)), text(f))

    def test_keys(self):
        t = text(self.bp)
        self.assertIn('"%s"' % ST.KEY_CALL, t); self.assertNotIn("Gamepad", t)
        pk = text(funcs(self.bp)["Poll Keys"])            # stage 2: the keys are settings
        self.assertIn('"CallKey"', pk)
        self.assertIn('"Key_IsValid"', text(funcs(self.bp)["Fresh"]))

    def test_altui(self):
        import modui as mu
        self.assertEqual(self.bp["interfaces"], [mu.INTERFACE, mu.FIGURE_INTERFACE])
        t = text(self.bp)
        for k in (UI.LIKE_JODI, UI.PICTURE, UI.GRIP, UI.DROP, UI.CALL_KEY): self.assertIn('"%s"' % k, t)
        ev = text(self.bp["event_graph"])
        for e in (mu.ON_FIGURE, mu.ON_CHANGED, mu.ON_TEXT, mu.ON_COLOR, mu.ON_KEY): self.assertIn('"%s"' % e, ev)

    def test_save_game_holds_the_settings(self):
        import ds_bp_caller as C
        sg = C.save_game(); self.assertEqual(sg["path"], names.SG)
        self.assertEqual([v["name"] for v in sg["variables"]][:5], ["CallKey", "SoundVol", "PicOf", "GripOf", "OwnOf"])
        self.assertTrue({"CallKey", "PicOf", "GripOf", "OwnOf"} <= vars_(self.bp))

    def test_looks_go_to_the_board_as_variables(self):
        d = funcs(self.bp)["Dress"]
        self.assertEqual({n["var"] for n in d["graph"]["nodes"] if n["kind"] == "set"},
                         {"LookTex", "LookFitA", "LookFitB", "LookGrip", "LookFig", "LookRev", "LookDirty"})
        self.assertTrue(calls_self(d, "DS_DeckFitA")); self.assertTrue(calls_self(d, "DS_DeckFitB")); self.assertTrue(calls_self(d, "Pic Tex"))
        sl = funcs(self.bp)["Sync Looks"]
        self.assertTrue(calls_self(sl, "DS_FigureId")); self.assertTrue(calls_self(sl, "Dress"))
        pt = text(funcs(self.bp)["Pic Tex"])
        for c in ('"FileExists"', '"ImportFileAsTexture2D"', '"PicCache"', '"SaveGames/%s/"' % L.PIC_FOLDER, '"%s"' % names.obj(names.TEX_DECK_DEFAULT)):
            self.assertIn(c, pt)
        # owner 2026-12-19: a picture replaced under the same name stayed on the board - choosing a name drops it from PicCache first
        rm = [n_ for n_ in self.bp["event_graph"]["nodes"] if n_.get("function") == "Map_Remove" and "PicCache" in text(n_["in"]["TargetMap"])]
        self.assertEqual([n_["in"]["Key"] for n_ in rm], ["@ot.Text"])
        ef = text(funcs(self.bp)["Ensure Folder"])
        for c in ('"DirectoryExists"', '"ExportRenderTarget"', '"%s"' % L.EXAMPLE_FILE): self.assertIn(c, ef)


class LookFuncsTest(unittest.TestCase):
    def test_pure_functions_from_look(self):
        import ds_bp_look as LB
        fs = {f["name"]: f for f in LB.functions()}
        self.assertEqual(set(fs), set(L.BP_FUNCS)); self.assertTrue(all(f.get("pure") for f in fs.values()))
        self.assertNotIn("3.96", open(os.path.join(W, "assets", "gen", "ds_bp_look.py")).read())

    def test_board_applies_the_look(self):
        import ds_bp_board as BD
        bp = BD.board_bp(); al = text(funcs(bp)["Apply Look"])
        for c in ('"CreateDynamicMaterialInstance"', '"SetTextureParameterValue"', '"%s"' % names.DECK_PARAM, '"%s"' % names.FIT_A,
                  '"%s"' % names.FIT_B, '"%s"' % names.GRIP_PARAM, '"%d"' % names.SLOTS.index("Deck"), '"%d"' % names.SLOTS.index("Grip")):
            self.assertIn(c, al)
        self.assertTrue({"LookTex", "LookFitA", "LookFitB", "LookGrip", "LookFig", "LookRev", "LookDirty", "MatDeck", "MatGrip"} <= vars_(bp))


class SettingsTest(unittest.TestCase):
    def test_stage_1_values(self):
        self.assertEqual((ST.SPAWN_AHEAD, ST.CAM_IDLE), (30.0, 1.0))


class BuildTest(unittest.TestCase):
    def test_order(self):
        import gen_deadsk8 as GEN
        paths = [a["path"] for a in GEN.build()]
        i = paths.index
        self.assertLess(i(names.BOARD), i(names.CALLER)); self.assertLess(i(names.SG), i(names.CALLER))
        for t in ("/AltUI_Entries", "/AltUI_Fields"): self.assertLess(i(names.CALLER), i(names.ROOT + t), t)
        for t in ("/TKA_BlueprintLoader", "/TKA_Mod_Table"): self.assertLess(i(names.CALLER), i(names.ROOT + t), t)
        self.assertLess(i(names.BOARD), i(names.SPOT)); self.assertLess(i(names.SPOT), i(names.CALLER))       # stage 5

    def test_loader_row_names_the_caller(self):
        import gen_deadsk8 as GEN
        t = [a for a in GEN.build() if a["path"] == names.ROOT + "/TKA_BlueprintLoader"][0]
        self.assertEqual(t["rows"], {names.MOD: {"Actor Class": names.CALLER_CLASS}})

    def test_pak_assets_cover_every_created_asset(self):
        import gen_deadsk8 as GEN
        made = {a["path"][len(names.ROOT) + 1:] for a in GEN.build() if a["path"].startswith(names.ROOT) and a.get("mode") != "augment"}
        self.assertTrue(made <= set(names.pak_assets()), made - set(names.pak_assets()))


class CarryTest(unittest.TestCase):
    """Stage 5: picking up, carrying, dropping; E; the spot; the camera."""
    def setUp(self):
        import ds_bp_board as BD, ds_bp_caller as CA, ds_bp_spot as SP
        self.BD, self.board, self.caller, self.spot = BD, BD.board_bp(), CA.caller_bp(), SP.spot_bp()

    def test_carry_functions_are_mirrors(self):
        import ds_bp_carry as CB
        for where, bp in (("caller", self.caller), ("board", self.board)):
            fs = funcs(bp)
            for f in CB.functions(where): self.assertTrue(fs[f["name"]].get("pure"), f["name"])
        src = open(os.path.join(W, "assets", "gen", "ds_bp_carry.py")).read()
        for c in ("0.5", "30.0", "28", "19"): self.assertNotIn(c, src, c)              # numbers live in carry.py only

    def test_commands(self):
        BD = self.BD
        self.assertEqual((BD.CMD_PICK, BD.CMD_DROP, BD.CMD_STOW, BD.CMD_LEAVE_PICK), (4, 5, 6, 7))
        t = text(funcs(self.board)["Do Command"])
        for fn_ in ("Start Pick", "Start Drop", "Carry Off", "K2_DestroyActor"): self.assertIn('"%s"' % fn_, t)
        self.assertTrue(calls_self(funcs(self.board)["Step Off"], "Start Pick"))

    def test_slots_and_animations(self):
        fs = funcs(self.board)
        plays = [n for f in fs.values() for n in calls(f, "PlaySlotAnimationAsDynamicMontage")]
        by = {n["in"]["Asset"]: n["in"]["SlotNodeName"] for n in plays}
        self.assertEqual(by[names.obj(names.ANIM_PICK)], "DefaultSlot"); self.assertEqual(by[names.obj(names.ANIM_DROP)], "DefaultSlot")
        self.assertEqual(by[names.obj(names.ANIM_CARRY)], C.CARRY_SLOT); self.assertEqual(C.CARRY_SLOT, "UpperBody")

    def test_board_hangs_on_her_spine_keeping_its_place(self):
        at = calls(funcs(self.board)["Carry Tick"], "K2_AttachToComponent")
        self.assertEqual(len(at), 1)
        self.assertEqual(at[0]["in"]["SocketName"], C.CARRY_SOCKET)
        self.assertEqual({at[0]["in"][k] for k in ("LocationRule", "RotationRule", "ScaleRule")}, {"KeepWorld"})

    def test_carry_pose_steps_aside_for_the_game(self):
        t = text(funcs(self.board)["Carry Tick"])
        for v in ("Action Animation Name Next", "Action Animation Name Current", "Wanna Use Focused Item", "IsAnyMontagePlaying"): self.assertIn(v, t)

    def test_event_tick_carries_before_riding(self):
        t = text(self.board["event_graph"])
        self.assertIn('"function": "Carry Tick"', t); self.assertIn('"function": "Carry Off"', t)

    def test_camera_blend_locks_the_board_view(self):
        n = calls(funcs(self.board)["Unseat"], "SetViewTargetWithBlend")
        self.assertEqual([x["in"]["bLockOutgoing"] for x in n], ["true"])

    def test_use_key_only_with_nothing_in_focus(self):
        f = funcs(self.caller)
        self.assertIn('"Focus Item Component"', text(f["Use Press"])); self.assertTrue(calls_self(f["Use Press"], "Find Lying"))
        self.assertIn('"Use"', text(f["Use Down"])); self.assertTrue(calls(f["Use Down"], "GetActionMappingByName"))
        self.assertFalse(calls(f["Use Press"], "IsInputKeyDown"))

    def test_keys_do_nothing_while_she_is_not_free(self):
        """2026-12-16: J on Ben's scooter put her on a board while the scooter still held her (attached, its pose). Getting on, calling
        or picking a board needs her free: attached to nothing, on the ground or falling, no ragdoll, alive."""
        f = funcs(self.caller); jf = f["Jodi Free"]
        self.assertTrue(jf.get("pure"))
        for c in ("GetAttachParentActor", "IsMovingOnGround", "IsFalling", "Is Ragdoll ?"): self.assertTrue(calls(jf, c), c)
        self.assertIn('"Health"', text(jf))
        for name in ("Call Board", "Call Hold", "Use Press"):
            g = f[name]["graph"]; nodes = {n["id"]: n for n in g["nodes"]}
            free = [n["id"] for n in g["nodes"] if n.get("function") == "Jodi Free"]
            self.assertTrue(free, name)
            fl = [n["id"] for n in g["nodes"] if n.get("function") == "Find Lying"][0]
            before = [ch[i - 1] for ch in g["exec"] for i, c in enumerate(ch) if c == fl and i > 0]
            self.assertTrue(before, name)
            for b in before:                       # every way into Find Lying passes a branch that asks Jodi Free
                self.assertTrue(b.endswith(":then"), (name, b))
                seen, todo = set(), [b.split(":")[0]]
                while todo:                        # the branch's condition and everything it reads
                    k = todo.pop()
                    if k in seen or k not in nodes: continue
                    seen.add(k); todo += re.findall(r'"@([A-Za-z0-9_]+)\.', text(nodes[k].get("in", {})))
                self.assertTrue(any(nodes[k].get("function") == "Jodi Free" for k in seen), (name, b))

    def test_keys_do_nothing_while_her_ragdoll_lies_or_gets_up(self):
        """0.2.0 Task 6 fix: J and E do nothing while the board's ragdoll phase runs (RagPh: lying or the get-up montage; the game's
        Is Ragdoll ? is already false during the get-up). Jodi Free reads RagPh through the caller's Board, like Mounted / CarryPh."""
        import ds_bp_board as BD
        jf = funcs(self.caller)["Jodi Free"]
        rp = [n for n in jf["graph"]["nodes"] if n["kind"] == "get" and n["var"] == "RagPh"]
        self.assertEqual(len(rp), 1); self.assertEqual(rp[0].get("class"), names.BOARD)
        self.assertTrue([n for n in jf["graph"]["nodes"] if n["kind"] == "get" and n["var"] == "Board"])
        ret = [n for n in jf["graph"]["nodes"] if n["kind"] == "return"][0]
        e = expr(jf, ret["in"]["Out"]); self.assertTrue({"RagPh", "=%d" % BD.RAG_NONE} <= e, e)

    def test_poll_keys_tap_and_hold(self):
        f = funcs(self.caller)["Poll Keys"]
        for fn_ in ("DS_KeyAct", "DS_KeyNext", "Call Board", "Call Hold", "Use Down", "Use Press"): self.assertTrue(calls_self(f, fn_), fn_)
        h = funcs(self.caller)["Call Hold"]
        cmds = sorted(n["in"]["Cmd"] for n in sets(h, "Cmd"))
        self.assertEqual(cmds, sorted(str(c) for c in (self.BD.CMD_STOW, self.BD.CMD_LEAVE_PICK, self.BD.CMD_GONE, self.BD.CMD_PICK)))

    def test_drop_board_goes_through_a_spot(self):
        f = funcs(self.caller)["Drop Board"]
        spawns = [n for n in f["graph"]["nodes"] if n["kind"] == "spawn"]
        self.assertEqual([n["class"] for n in spawns], [names.SPOT_CLASS])
        self.assertTrue(calls_self(f, "Dress"))
        t = text(self.spot["event_graph"])
        self.assertIn(names.BOARD_CLASS, t); self.assertIn('"SetLifeSpan"', t); self.assertIn('"LineTraceSingle"', t)
        self.assertIn("Board", vars_(self.spot))


class FollowerTest(unittest.TestCase):
    """Stage 6: the board as AltUI's vehicle for followers."""
    def setUp(self):
        import ds_bp_board as BD, ds_bp_caller as CA
        self.BD, self.board, self.caller = BD, BD.board_bp(), CA.caller_bp()

    def test_interface_and_table(self):
        import vehicles as vh, gen_deadsk8 as GEN, modui as mu
        self.assertEqual(self.board.get("interfaces"), [vh.BPI])
        fs = funcs(self.board)
        self.assertEqual(fs[vh.FN_SUMMON]["outputs"][0]["name"], "Accepted"); self.assertEqual(fs[vh.FN_STATE]["outputs"][0]["name"], "State")
        t = text(self.board["event_graph"])
        for e in (vh.FN_FOLLOW, vh.FN_DISEMBARK, vh.FN_BOARD, vh.FN_DISMISS): self.assertIn(e, t)
        tab = [a for a in GEN.build() if a["path"] == names.ROOT + "/" + mu.VEHICLES_TABLE][0]
        self.assertEqual(tab["rows"], {"DS_Board": {"Vehicle": names.BOARD_CLASS, "Caption": UI.VEHICLE_CAPTION, "Order": 0, "Spacing": 3.0}})
        self.assertIn(mu.VEHICLES_TABLE, names.pak_assets())

    def test_player_steps_only_for_jodi(self):
        """Mount and Unseat touch the player's input, control rotation and view only when the board is not an escort."""
        for name in ("Mount", "Unseat"):
            f = funcs(self.board)[name]; nd = nodes(f)
            br = [n for n in nd.values() if n["kind"] == "branch" and '"Escort"' in text(src_of(f, n["in"]["Condition"])) or
                  (n["kind"] == "branch" and src_of(f, n["in"]["Condition"]).get("function") == "Not_PreBool" and
                   src_of(f, src_of(f, n["in"]["Condition"])["in"]["A"]).get("var") == "Escort")]
            self.assertEqual(len(br), 1, name)
            then = [c for ch in f["graph"]["exec"] if ch[0] == br[0]["id"] + ":then" for c in ch]
            for fn_ in ("SetIgnoreMoveInput", "SetViewTargetWithBlend"):
                ids = [n["id"] for n in calls(f, fn_)]
                self.assertTrue(ids and all(i in then for i in ids), (name, fn_))

    def test_rider_tick_runs_the_autopilot_and_never_throws_a_follower_off(self):
        f = funcs(self.board)["Rider Tick"]
        self.assertTrue(calls_self(f, "Auto Step")); self.assertTrue(calls_self(f, "Read Input"))
        self.assertTrue(sets(f, "RawCrash")); self.assertTrue([n for n in sets(f, "Crash") if n["in"]["Crash"] == "0"])
        self.assertFalse(calls(funcs(self.board)["Auto Step"], "IsInputKeyDown"))          # no key in the autopilot

    def test_autopilot_uses_the_kernel(self):
        t = text(funcs(self.board)["Auto Step"])
        for k in ("DS_ApTVel", "DS_ApTH", "DS_ApTS", "DS_ApCourse", "DS_ApSlowT", "DS_ApRevT", "DS_ApHDir", "DS_ApGoal", "DS_ApStuck", "DS_ApWait", "DS_ApCatch", "DS_ApBalSteer", "DS_ApTrick", "DS_ApAim",
                  "DS_ApSteer", "DS_ApWant", "DS_ApSee", "DS_ApLow", "DS_ApPop", "DS_ApWallSteer", "DS_ApAvoid", "DS_ApAvoidWant",
                  "DS_ApGrindRoll", "DS_ApThr", "DS_ApBrk", "Find Edge", "Snap", "Catch Up", "WasRecentlyRendered"):
            self.assertIn('"%s"' % k, t, k)
        self.assertIn('"DS_ApGlance"', text(funcs(self.board)["Ride Tick"]))
        self.assertIn('"DS_ApGrindFor"', text(funcs(self.board)["Snap"]))

    def test_jodi_never_takes_a_followers_board(self):
        self.assertIn('"Escort"', text(funcs(self.caller)["Find Lying"]))

    def test_carried_by_a_follower_the_pose_still_plays(self):
        f = funcs(self.board)["Carry Tick"]
        self.assertTrue([ch for ch in f["graph"]["exec"] if ch[0].endswith(":CastFailed")])

    def test_states(self):
        import vehicles as vh
        t = text(funcs(self.board)["Escort Step"])
        for st in (vh.ST_FOLLOWING, vh.ST_PARKED, vh.ST_GONE): self.assertIn('"%d"' % st, t)



class SoundTest(unittest.TestCase):
    """Stage 7: the board's sounds."""
    @classmethod
    def setUpClass(cls):
        import gen_deadsk8 as GD
        out = GD.build()
        cls.board = [a for a in out if a.get("path") == names.BOARD][0]
        cls.caller = [a for a in out if a.get("path") == names.CALLER][0]
        cls.fields = [a for a in out if str(a.get("path", "")).endswith("/AltUI_Fields")][0]

    def test_sound_step_runs_every_tick_after_the_board(self):
        eg = text(self.board["event_graph"])
        self.assertIn('"Sound Step"', eg)
        t = text(funcs(self.board)["Sound Step"])
        for k in ("DS_SndRoll", "DS_SndGrindKind", "DS_SndFade", "DS_SndLand", "DS_SndPop", "DS_SndPush", "DS_SndWhoosh", "SetVolumeMultiplier",
                  "SetPitchMultiplier", "FadeIn", "IsPlaying", "SoundVol"):
            self.assertIn(k, t, k)
        for s in SN.SOUNDS:
            if s.name != "Crash" and not s.loop: self.assertIn(SN.obj_path(s.name), t, s.name)
        self.assertIn(SN.obj_path("Crash"), text(funcs(self.board)["Throw Off"]))
        self.assertIn("SpawnSoundAttached", text(funcs(self.board)["Play Cue"]))

    def test_loop_components_carry_their_waves(self):
        c = comps(self.board)
        for comp, sound in (("SndRoll", "Roll"), ("SndRail", "GrindRail"), ("SndLedge", "GrindLedge"), ("SndSlide", "Slide")):
            self.assertIn(SN.obj_path(sound), text(c[comp]))

    def test_volume_slider_and_setting(self):
        self.assertIn('"Volume"', text(self.fields)); self.assertIn("Sound volume", text(self.fields))
        self.assertIn('"SoundVol"', text(funcs(self.caller)["Sync Looks"]))
        self.assertIn('"SoundVol"', text(funcs(self.caller)[__import__("modui").GET_VALUE]))
        self.assertIn('"SoundVol"', text(self.caller["event_graph"]))


    def test_followers_take_her_turning_above_100(self):
        self.assertTrue(calls_self(funcs(self.caller)["Poll Keys"], "Escort Turn"))
        t = text(funcs(self.caller)["Escort Turn"])
        for k in ("GetAllActorsOfClass", '"Escort"', '"TurnMul"', "FMax", '"TurnPct"'): self.assertIn(k, t, k)
        self.assertIn('"TurnMul"', text(funcs(self.board)["Auto Step"]))

    def test_followers_take_her_top_speed(self):
        """2026-12-19: Escort Turn hands every follower's board TopSpeed = TopMs * 100; Auto Step's DS_ApWant reads it."""
        t = text(funcs(self.caller)["Escort Turn"])
        for k in ('"TopSpeed"', '"TopMs"'): self.assertIn(k, t, k)
        f = funcs(self.board)["Auto Step"]; w = calls(f, "DS_ApWant"); self.assertEqual(len(w), 1)
        self.assertIn("TopSpeed", expr(f, w[0]["in"]["Top"]))

    def test_crosshair_hidden_while_she_rides(self):
        """2026-12-18: Hide the crosshair while riding (HideDotOn): Rider Tick holds the game's centre dot at opacity 0 on her board,
        Unseat and EndPlay give it back."""
        f = funcs(self.board)
        rt = f["Rider Tick"]
        self.assertTrue(calls_self(rt, "Hold Game Dot")); self.assertTrue(calls_self(rt, "Free Game Dot")); self.assertIn('"HideDotOn"', text(rt))
        self.assertTrue(calls_self(f["Unseat"], "Free Game Dot"))
        self.assertIn("Free Game Dot", text(self.board["event_graph"]))
        for k in ("Image_crosshair_point", "UserInterface", "SetRenderOpacity", "DotHidden", "DotOpacity"): self.assertIn(k, text(f["Hold Game Dot"]), k)

    def test_pak_lists_the_sounds(self):
        for a in SN.pak_assets(): self.assertIn(a, names.pak_assets())


class GunWhileCarryingTest(unittest.TestCase):
    """2026-12-27 (as DeadInline's play test 2026-12-26): carrying the board, Jodi draws her weapon the game's ways (wheel, X, Q, the
    inventory's Use): the board goes at once (Vanish), nothing holsters. Fire, aim and reload stay taken while she carries it."""
    def setUp(self):
        import ds_bp_board as BD
        self.BD = BD; self.f = funcs(BD.board_bp())["Carry Tick"]; self.t = text(self.f)

    def test_wanting_the_weapon_puts_the_board_away(self):
        for s in ('"Wanna Equip"', '"wanna toggle weapon"', '"Vanish"', '"GunStows"', '"Holster"'): self.assertIn(s, self.t)
        self.assertTrue(calls_self(self.f, "Vanish"))

    def test_x_and_q_reach_the_game(self):
        for k in ("X", "Q"): self.assertNotIn(k, self.BD.DRAW_KEYS)
        for k in ("LeftMouseButton", "RightMouseButton", "R"): self.assertIn(k, self.BD.DRAW_KEYS)

    def test_jodi_stub_knows_the_wheel_flag(self):
        jodi = [a for a in self.BD.augments() if a["path"].endswith("/Jodi") and "wanna toggle weapon" in vars_(a)]
        self.assertEqual(len(jodi), 1)


if __name__ == "__main__":
    unittest.main()


class PlayTest3Test(unittest.TestCase):
    """Play test 3 (2026-12-15): the weapon stays away the whole ride, a follower always gets on."""
    def setUp(self):
        import ds_bp_board as BD, ds_bp_caller as CA
        self.BD = BD; self.bp = BD.board_bp(); self.fs = funcs(self.bp); self.caller = CA.caller_bp()

    def test_rider_tick_holsters_the_rider(self):
        f = self.fs["Rider Tick"]
        hs = calls(f, "Holster"); self.assertEqual(len(hs), 1)
        self.assertEqual(src_of(f, hs[0]["in"]["Who"])["var"], "Rider")
        for name in ("Carry Tick", "Start Pick"):
            h = calls(self.fs[name], "Holster"); self.assertEqual(len(h), 1, name)
            self.assertEqual(src_of(self.fs[name], h[0]["in"]["Who"])["var"], "Carrier", name)
        self.assertIn('"StowedBy"', text(self.fs["Holster"])); self.assertIn("StowedBy", vars_(self.bp))
        self.assertIn('"StowedBy"', text(self.fs["Give Weapon Back"]))
        self.assertNotIn('"Carrier"', text(self.fs["Give Weapon Back"]))

    def test_weapon_back_only_off_the_board(self):
        t = text(self.fs["Weapon Back Check"])
        for k in ('"StowedWeapon"', '"Mounted"', '"CarryPh"', '"Cmd"', '"Escort"', '"EscState"', '"Give Weapon Back"'): self.assertIn(k, t)
        self.assertIn('"Weapon Back Check"', text(self.bp["event_graph"]))
        eg = self.bp["event_graph"]
        gw = [n["id"] for n in eg["nodes"] if n.get("function") == "Give Weapon Back"]; self.assertEqual(len(gw), 1)   # EndPlay
        self.assertTrue(reaches({"graph": eg}, "ep", gw[0]))
        for name, f in self.fs.items():
            if name not in ("Weapon Back Check",): self.assertFalse(calls_self(f, "Give Weapon Back"), name)

    def test_escort_puts_her_back_on(self):
        import vehicles as vh
        f = self.fs["Escort Step"]; t = text(f)
        self.assertTrue(calls_self(f, "Escort Place")); self.assertTrue(sets(f, "Remounts"))
        ep = calls(f, "Escort Place")[0]["id"]
        brs = [n for n in f["graph"]["nodes"] if n["kind"] == "branch" and reaches(f, n["id"], ep)]
        self.assertTrue(brs)
        cond = text(f)
        for k in ('"Mounted"', '"CarryPh"', '"Cmd"', '"EscState"'): self.assertIn(k, cond)
        self.assertIn("Remounts", vars_(self.bp))



class PlayTest4Test(unittest.TestCase):
    """Play test 2026-12-15 22:32: a follower down lets go of the board and is never mounted lying; AltUI's fight signal lands her."""
    def setUp(self):
        import ds_bp_board as BD
        self.BD = BD; self.bp = BD.board_bp(); self.fs = funcs(self.bp)

    def test_pilot_check_reads_the_games_ragdoll(self):
        t = text(self.fs["Pilot Check"])
        for k in ('"Is Ragdoll ?"', '"Health"', '"IsAnyMontagePlaying"', '"PilotLying"', '"PilotBusy"', '"IsValid"'): self.assertIn(k, t)
        self.assertTrue({"PilotLying", "PilotBusy", "Fight", "Downs", "Fights", "Repicks"} <= vars_(self.bp))
        self.assertIn('"Is Ragdoll ?"', text(self.BD.augments()))

    def test_pilot_down_also_in_physics_or_knocked(self):
        """2026-12-19 (video: a follower lay on her back, dragged by her board): her pelvis simulated, or riding with a montage of the game
        active on her instead of our Pose, counts as down too (Escort Step then unseats her)."""
        f = self.fs["Pilot Check"]
        self.assertEqual([n["in"]["BoneName"] for n in calls(f, "IsSimulatingPhysics")], ["pelvis"])
        self.assertTrue(calls(f, "GetCurrentActiveMontage")); self.assertIn('"Pose"', text(f)); self.assertIn('"Mounted"', text(f))

    def test_escort_stows_when_jodi_has_none(self):
        """Play test 2026-12-24: Jodi stowed hers, the followers kept theirs on their backs. Sync Looks hands every board JodiHas (Jodi's
        Board valid); Escort Step, parked and carrying without hers (no fight, not busy): state 4 and CMD_STOW, before anything else."""
        import vehicles as vh, ds_bp_caller as CB
        f = self.fs["Escort Step"]
        st = [n for n in sets(f, "Cmd") if n["in"]["Cmd"] == str(self.BD.CMD_STOW) or n["in"]["Cmd"] == self.BD.CMD_STOW]
        self.assertEqual(len(st), 1)
        br = [n for n in f["graph"]["nodes"] if n["kind"] == "branch" and reaches(f, n["id"], st[0]["id"]) and "JodiHas" in text(n)+text(f)]
        self.assertTrue(br)
        self.assertIn('"JodiHas"', text(f)); self.assertTrue(sets(f, "Stows")); self.assertTrue({"JodiHas", "Stows"} <= vars_(self.bp))
        self.assertTrue([n for n in sets(f, "EscState") if str(n["in"]["EscState"]) == str(vh.ST_GONE) and reaches(f, br[-1]["id"], n["id"])])
        pc = calls(f, "Pilot Check")[0]["id"]; self.assertTrue(reaches(f, pc, br[-1]["id"]))
        sl = funcs(CB.caller_bp())["Sync Looks"] if hasattr(CB, "caller_bp") else None
        if sl: self.assertTrue(sets(sl, "JodiHas")); self.assertIn('"IsValid"', text(sl))

    def test_escort_step_lets_go_when_down(self):
        f = self.fs["Escort Step"]; pc = calls(f, "Pilot Check"); self.assertEqual(len(pc), 1)
        un = calls(f, "Unseat"); ld = calls(f, "Lay Down"); self.assertEqual((len(un), len(ld)), (1, 1))
        self.assertTrue(reaches(f, pc[0]["id"], un[0]["id"])); self.assertTrue(reaches(f, pc[0]["id"], ld[0]["id"]))
        self.assertTrue(sets(f, "Downs"))

    def test_no_place_or_mount_on_a_busy_pilot(self):
        f = self.fs["Escort Step"]; ep = calls(f, "Escort Place")[0]["id"]
        brs = [n for n in f["graph"]["nodes"] if n["kind"] == "branch" and reaches(f, n["id"], ep)]
        self.assertIn('"PilotBusy"', text(brs[-1]) + text(f))
        self.assertIn('"Is Ragdoll ?"', text(self.fs["Escort Place"]))
        self.assertIn('"PilotLying"', text(self.fs["Do Command"]))
        self.assertIn('"PilotBusy"', text(self.bp["event_graph"]))            # Board: a lying board only for a pilot up

    def test_fight_event_and_landing(self):
        import vehicles as vh
        eg = self.bp["event_graph"]
        ev = [n for n in eg["nodes"] if n.get("kind") == "event" and n.get("name") == vh.FN_FIGHT and n.get("class") == vh.BPI]
        self.assertEqual(len(ev), 1)
        f = self.fs["Escort Step"]; t = text(f)
        self.assertTrue([n for n in sets(f, "EscState") if n["in"].get("EscState") == str(vh.ST_LANDING)])
        self.assertTrue(sets(f, "Fights")); self.assertTrue(sets(f, "Repicks"))
        self.assertIn(str(self.BD.CMD_PICK), t); self.assertIn(str(self.BD.CMD_DROP), t)
        from deadsk8 import carry as C
        self.assertIn(repr(C.REPICK_NEAR), t)

    def test_leaving_for_a_fight_keeps_the_board_down(self):
        a = text(self.fs["Auto Step"]); self.assertIn('"Fight"', a)
        sel = [n for n in self.fs["Auto Step"]["graph"]["nodes"] if n.get("function") == "SelectInt"
               and n["in"].get("A") == str(self.BD.CMD_LEAVE) and n["in"].get("B") == str(self.BD.CMD_LEAVE_PICK)]
        self.assertEqual(len(sel), 1)

    def test_release_without_mount_for_a_fight(self):
        r = self.fs["Release"]; self.assertIn('"Fight"', text(r))
        mounts = [n for n in sets(r, "Cmd") if n["in"].get("Cmd") == str(self.BD.CMD_MOUNT)]; self.assertEqual(len(mounts), 1)
        b = [n for n in r["graph"]["nodes"] if n["kind"] == "branch" and reaches(r, n["id"], mounts[0]["id"])]
        self.assertTrue(b)


BOARD_KEYS = ["KeyPush", "KeyBrake", "KeyLeft", "KeyRight", "KeyPop", "KeyTrick", "KeyGrind", "KeyTilt", "KeyChrist"]
OPTIONS = {"TurnMul": ("float", "1.0"), "CamFollowOn": ("bool", "true"), "HideDotOn": ("bool", "true"), "CanFall": ("bool", "true"), "RagdollOn": ("bool", "false"), "HurtOn": ("bool", "false"),
           "TearOn": ("bool", "false")}


class Settings020Test(unittest.TestCase):
    """0.2.0: every board key bindable (Key fields with Min 1), Turning, the fall and sound options; plumbed caller -> board."""
    @classmethod
    def setUpClass(cls):
        import ds_bp_board as BD, ds_bp_caller as CA
        cls.CA = CA; cls.board = BD.board_bp(); cls.caller = CA.caller_bp(); cls.sg = CA.save_game()
        cls.rows = {r["Key"]: r for r in UI.field_rows().values()}

    def _get_vars(self, f, ref):
        n = src_of(f, ref); return n["var"] if n["kind"] == "get" else None

    def test_settings_module(self):
        self.assertEqual(ST.KEY_CHRIST, "Q"); self.assertEqual(ST.TURN_PCT_RANGE, (50.0, 300.0)); self.assertEqual(ST.TURN_PCT_STEP, 10.0)

    def test_key_fields(self):
        self.assertEqual(UI.KEYS, [UI.CALL_KEY] + BOARD_KEYS)
        for k in UI.KEYS:
            self.assertEqual((self.rows[k]["Type"], self.rows[k].get("Min")), ("Key", 1), k)
        order = sorted(self.rows.values(), key=lambda r: r["Order"])
        heads = [r["Label"] for r in order if r["Type"] == "Header"]
        self.assertIn("Keys", heads); self.assertIn("Riding and falls", heads)
        kh = [r for r in order if r["Label"] == "Keys"][0]["Order"]
        self.assertEqual([r["Key"] for r in order if kh < r["Order"] <= kh + len(BOARD_KEYS)], BOARD_KEYS)

    def test_option_fields(self):
        tm = self.rows["TurnPct"]
        self.assertEqual((tm["Type"], tm["Label"], tm["Min"], tm["Max"], tm["Step"]), ("Slider", "Turning (%)", 50.0, 300.0, 10.0))
        for k, label in (("CamFollow", "Camera follows the board"), ("CanFall", "Can fall"), ("Ragdoll", "Ragdoll on hard falls"), ("Hurt", "Falls hurt Jodi"),
                         ("Tear", "Damage tears clothes")):
            self.assertEqual((self.rows[k]["Type"], self.rows[k]["Label"]), ("Toggle", label), k)
        rh = [r for r in self.rows.values() if r["Label"] == "Riding and falls"][0]["Order"]
        for k in ("TurnPct", "CamFollow", "CanFall", "Ragdoll", "Hurt", "Tear"): self.assertGreater(self.rows[k]["Order"], rh, k)
        self.assertEqual(self.rows["CamFollow"]["Order"], self.rows["TurnPct"]["Order"] + 1)      # right after Turning
        keys_head = [r for r in self.rows.values() if r["Label"] == "Keys"][0]
        self.assertEqual((keys_head["Type"], keys_head.get("Min")), ("Header", 1))          # starts folded
        for r in self.rows.values(): r["Label"].encode("ascii")

    def test_settings_defaults(self):
        want = dict({"CallKey": "J", "KeyPush": "W", "KeyBrake": "S", "KeyLeft": "A", "KeyRight": "D", "KeyPop": "SpaceBar",
                     "KeyTrick": "LeftMouseButton", "KeyGrind": "RightMouseButton", "KeyTilt": "LeftShift", "KeyChrist": "Q"},
                    **{k: d for k, (_, d) in OPTIONS.items() if k != "TurnMul"}, TurnPct="100.0")
        got = {n: d for n, _t, _c, _vt, d in self.CA.SETTINGS}
        for k, d in want.items(): self.assertEqual(got.get(k), d, k)
        # an old save without the new fields: the save game class carries the defaults, the load only overwrites what was saved
        sgv = {v["name"]: v for v in self.sg["variables"]}
        for k, d in want.items(): self.assertEqual(sgv[k].get("default"), d, k)
        ls = funcs(self.caller)["Load Settings"]
        for k in want: self.assertTrue(sets(ls, k), k)

    def test_board_variables(self):
        bv = {v["name"]: v for v in self.board["variables"]}
        for k, d in zip(BOARD_KEYS, (ST.KEY_PUSH, ST.KEY_BRAKE, ST.KEY_LEFT, ST.KEY_RIGHT, ST.KEY_POP, ST.KEY_TRICK, ST.KEY_GRIND,
                                     ST.KEY_TILT, ST.KEY_CHRIST)):
            self.assertEqual((bv[k]["type"], bv[k].get("default")), (ST.KEY, d), k)
        for k, (t, d) in OPTIONS.items(): self.assertEqual((bv[k]["type"], bv[k].get("default")), (t, d), k)

    def test_no_trick_sound(self):
        """Dropped 2026-12-18 (annoying in the game): no toggle, no board or caller variable, no recipe."""
        from deadsk8 import sound_synth as SS
        self.assertNotIn("TrickSnd", [k for k, *_ in UI.FIELDS])
        self.assertNotIn("TrickSndOn", {v["name"] for v in self.board["variables"]})
        self.assertFalse(hasattr(SS, "jam")); self.assertFalse([n for n in dir(SS) if n.startswith("JAM_")])

    def test_read_input_reads_the_variables(self):
        f = funcs(self.board)["Read Input"]
        used = set()
        for n in calls(f, "IsInputKeyDown"):
            v = self._get_vars(f, n["in"]["Key"]); self.assertIsNotNone(v, n["in"]["Key"]); self.assertIn(v, BOARD_KEYS); used.add(v)
        self.assertEqual(used, set(BOARD_KEYS))                                  # 0.2.0 task 8: KeyChrist too (the Christ Air)
        t = text(f)
        for k in (ST.KEY_POP, ST.KEY_TRICK, ST.KEY_GRIND, ST.KEY_TILT): self.assertNotIn('"%s"' % k, t)   # W, S, A, D are pin names

    def test_poll_keys_mirrors_onto_her_board(self):
        f = funcs(self.caller)["Poll Keys"]
        for k in BOARD_KEYS + list(OPTIONS):
            s = [n for n in sets(f, k) if n.get("class") == names.BOARD]; self.assertTrue(s, k)
            if k == "TurnMul":                                                  # percent -> multiplier
                d = src_of(f, s[0]["in"][k]); self.assertEqual((d["function"], d["in"]["B"]), ("Divide_FloatFloat", "100.0"))
                self.assertEqual(self._get_vars(f, d["in"]["A"]), "TurnPct")
            else: self.assertEqual(self._get_vars(f, s[0]["in"][k]), k)

    def test_altui_get_and_change(self):
        import modui as mu
        gk = text(funcs(self.caller)[mu.GET_KEY]); gv = text(funcs(self.caller)[mu.GET_VALUE]); ev = text(self.caller["event_graph"])
        for k in UI.KEYS: self.assertIn('"%s"' % k, gk); self.assertIn('"%s"' % k, ev)
        for k, var_ in UI.OPTION_VARS.items(): self.assertIn('"%s"' % k, gv); self.assertIn('"%s"' % var_, gv); self.assertIn('"%s"' % var_, ev)

    def test_tear_greyed_while_hurt_off(self):
        import modui as mu
        self.assertTrue(UI.greyed("Tear", "", {})); self.assertFalse(UI.greyed("Tear", "", {}, hurt=True))
        self.assertFalse(UI.greyed("Hurt", "", {}))
        self.assertTrue(UI.greyed("Tear", "F1", {}, hurt=True)); self.assertTrue(UI.greyed("Tear", "F1", {}))

    def test_jodi_only_fields_greyed_for_followers(self):
        import modui as mu
        jo = UI.JODI_ONLY
        self.assertEqual(set(jo), set(UI.KEYS) | {"TopMs", "TurnPct", "CamFollow", "HideDot", "CanFall", "Ragdoll", "Hurt", "Tear", "StampOn", "StampColor", "StampSize", "StampTop"})
        for k in jo:
            self.assertTrue(UI.greyed(k, "F1", {}), k)
            if k != "Tear": self.assertFalse(UI.greyed(k, "", {}), k)
        self.assertFalse(UI.greyed(UI.VOLUME, "F1", {}))
        t = text(funcs(self.caller)[mu.GET_GREYED])
        for k in jo: self.assertIn('"%s"' % k, t)
        t = text(funcs(self.caller)[mu.GET_GREYED]); self.assertIn('"Tear"', t); self.assertIn('"HurtOn"', t)


class Controls020Test(unittest.TestCase):
    """0.2.0 Task 2: the Controls tab names the bound keys (Key_GetDisplayName of the caller's key variables)."""
    @classmethod
    def setUpClass(cls):
        import ds_bp_caller as CA
        cls.caller = CA.caller_bp(); cls.fs = funcs(cls.caller)

    def test_every_key_in_a_help_text_comes_from_its_variable(self):
        f = self.fs["Help Texts"]
        named = set()
        for n in calls(f, "Key_GetDisplayName"):
            src = src_of(f, n["in"]["Key"]); self.assertEqual(src["kind"], "get"); named.add(src["var"])
        want = {k for _, _, t in UI.HELP for k in UI.help_keys(t)}
        self.assertTrue(want); self.assertEqual(named, want)
        self.assertTrue(want <= set(UI.KEYS))

    def test_texts_start_with_the_key(self):
        for k, label, t in UI.HELP:
            if UI.help_keys(t): self.assertTrue(t.startswith("[{"), k)
            if k.startswith("Head"): continue
            self.assertTrue(label and "(" not in label, k)

    def test_no_fixed_keys_in_the_help(self):
        bad = re.compile(r"\b[WSDJ]\b|\bA /|\bA \+|/ A\b|\+ A\b|Space|[Ll]eft click|[Rr]ight click|[Rr]ight button|Shift|Call key")
        for k, label, t in UI.HELP:
            plain = re.sub(r"\{\w+\}", "", label + " " + t)
            self.assertIsNone(bad.search(plain), (k, plain))

    def test_default_texts(self):
        self.assertTrue(UI.HELP_TEXT["HelpPush"].startswith("[W] "))
        self.assertTrue(UI.HELP_TEXT["HelpUse"].startswith("[E] "))
        self.assertTrue(UI.HELP_TEXT["HelpOllie"].startswith("[Space Bar] "))
        for t in UI.HELP_TEXT.values(): self.assertNotIn("{", t); t.encode("ascii")

    def test_get_text_reads_the_built_texts(self):
        import modui as mu
        gt = self.fs[mu.GET_TEXT]; self.assertTrue(calls(gt, "Map_Find")); self.assertIn('"HelpOf"', text(gt))
        self.assertFalse(calls(gt, "Key_GetDisplayName"))                       # cheap: AltUI asks it for every field on screen
        self.assertTrue(calls_self(self.fs["Load Settings"], "Help Texts"))
        self.assertIn('"Help Texts"', text(self.caller["event_graph"]))         # after a key changed


def expr(f, ref, seen=None):
    """Every variable and function name in the pure expression behind a "@id.Pin" reference."""
    nd = nodes(f); out = set(); todo = [ref]
    while todo:
        r = todo.pop()
        if not (isinstance(r, str) and r.startswith("@") and not r.startswith("@entry")): continue
        n = nd[r[1:].split(".")[0]]
        if n["kind"] == "get": out.add(n["var"])
        if n.get("function"): out.add(n["function"])
        for i in n.get("in", {}).values():
            if isinstance(i, str) and not i.startswith("@"): out.add("=" + i)          # a literal pin value
            todo.append(i)
    return out


class TurnFall020Test(unittest.TestCase):
    """0.2.0 Tasks 3 and 4: Turning (TurnMul) scales the carve only; Can fall off unticked (CanFall false) never throws her off."""
    @classmethod
    def setUpClass(cls):
        import ds_bp_board as BD
        cls.fs = funcs(BD.board_bp())

    def test_top_speed_in_the_push(self):
        """2026-12-19: Ride Tick's DS_Speed takes the board's TopSpeed; Poll Keys mirrors TopMs * 100 onto Jodi's board."""
        f = self.fs["Ride Tick"]; sp = calls(f, "DS_Speed"); self.assertEqual(len(sp), 1)
        self.assertIn("TopSpeed", expr(f, sp[0]["in"]["Top"]))

    def test_turn_mul_only_in_the_carve(self):
        f = self.fs["Ride Tick"]
        tr = calls(f, "DS_TurnRate"); self.assertEqual(len(tr), 1)
        self.assertIn("TurnMul", expr(f, tr[0]["in"]["Steer"]))
        sp = calls(f, "DS_Spin"); self.assertEqual(len(sp), 1); self.assertNotIn("TurnMul", expr(f, sp[0]["in"]["Steer"]))
        for name, fn_ in self.fs.items():
            if name not in ("Ride Tick", "Auto Step"): self.assertNotIn('"TurnMul"', text(fn_["graph"]), name)   # not the balance, not the spin keys

    def _branches(self, f, *names):
        return [n for n in nodes(f).values() if n["kind"] == "branch" and set(names) <= expr(f, n["in"]["Condition"])]

    def test_rider_tick_clears_the_crash_without_can_fall(self):
        f = self.fs["Rider Tick"]
        b = self._branches(f, "CanFall", "Escort", "Crash"); self.assertEqual(len(b), 1)
        raw = sets(f, "RawCrash")[0]["id"]; rs = calls(f, "Reset Tricks"); self.assertEqual(len(rs), 1)
        throw = calls(f, "Throw Off")[0]["id"]
        self.assertTrue(reaches(f, b[0]["id"], raw)); self.assertTrue(reaches(f, raw, rs[0]["id"]))
        then = [ch for ch in f["graph"]["exec"] if ch[0] == b[0]["id"] + ":then"][0]
        self.assertIn(raw, then)
        # the crash is cleared before the branch that throws her off
        self.assertTrue([n for n in sets(f, "Crash") if n["in"]["Crash"] == "0"])
        self.assertTrue(reaches(f, rs[0]["id"], throw))   # (through the Crash > 0 branch, which then finds 0)

    def test_follower_glance_also_without_can_fall(self):
        f = self.fs["Ride Tick"]
        b = self._branches(f, "Escort", "CanFall", "Mounted", "DS_LandOk"); self.assertEqual(len(b), 1)
        then = [ch for ch in f["graph"]["exec"] if ch[0] == b[0]["id"] + ":then"][0]
        self.assertTrue(any(nodes(f)[c.split(":")[0]].get("var") == "Glances" for c in then[1:]))

    def test_no_fall_lands_upright_and_glances_only_off_steep_faces(self):
        """Coordinator's fix: the player's glance needs a face steeper than WALL_COS; any other surface lands on its wheels."""
        f = self.fs["Ride Tick"]
        b = self._branches(f, "Escort", "CanFall", "Mounted", "DS_LandOk")[0]
        self.assertIn("=%s" % R.WALL_COS, expr(f, b["in"]["Condition"]))
        lk = sets(f, "LieKind"); self.assertEqual(len(lk), 1)
        e = expr(f, lk[0]["in"]["LieKind"])
        self.assertTrue({"DS_LieKind", "CanFall", "Mounted", "Escort", "=%d" % R.LIE_WHEELS} <= e, e)



class Camera1218Test(unittest.TestCase):
    """2026-12-18: "Camera follows the board" (CamFollowOn, Jodi only) and the mouse wheel zoom of the board camera (CamZoom)."""
    @classmethod
    def setUpClass(cls):
        import ds_bp_board as BD, ds_bp_caller as CA
        cls.CA = CA; cls.board = BD.board_bp(); cls.caller = CA.caller_bp(); cls.sg = CA.save_game()
        cls.bf = funcs(cls.board); cls.cf = funcs(cls.caller)

    def test_settings(self):
        self.assertEqual((ST.CAM_ZOOM_STEP, ST.CAM_ZOOM_RANGE, ST.CAM_ZOOM_SNAP, ST.CAM_ZOOM_DEFAULT, ST.CAM_ZOOM_GLIDE),
                         (1.15, (0.3, 4.0), 0.02, 1.0, 10.0))
        self.assertAlmostEqual(ST.cam_zoom_next(1.0, 1), 1 / 1.15)                     # wheel up: closer
        self.assertAlmostEqual(ST.cam_zoom_next(1.0, -2), 1.15 ** 2)
        self.assertEqual(ST.cam_zoom_next(ST.cam_zoom_next(1.0, 3), -3), 1.0)          # back: exactly 1.0
        self.assertEqual(ST.cam_zoom_next(0.31, 5), 0.3); self.assertEqual(ST.cam_zoom_next(3.9, -5), 4.0)

    def test_toggle_is_jodi_only_and_default_on(self):
        self.assertIn(("CamFollow", "CamFollowOn", "Camera follows the board", True), UI.TOGGLES)
        self.assertTrue(UI.greyed("CamFollow", "F1", {})); self.assertFalse(UI.greyed("CamFollow", "", {}))
        self.assertNotIn(UI.CAM_ZOOM, [k for k, *_ in UI.FIELDS])                       # no slider

    def test_saved_with_defaults(self):
        got = {n: d for n, _t, _c, _vt, d in self.CA.SETTINGS}
        self.assertEqual((got["CamFollowOn"], got["CamZoom"]), ("true", "1.0"))
        sgv = {v["name"]: v for v in self.sg["variables"]}
        self.assertEqual((sgv["CamZoom"]["type"], sgv["CamZoom"].get("default")), ("float", "1.0"))   # old saves load 1.0
        bv = {v["name"]: v for v in self.board["variables"]}
        self.assertEqual((bv["CamZoom"]["type"], bv["CamZoom"].get("default")), ("float", "1.0"))
        for k in ("CamFollowOn", "CamZoom"): self.assertTrue(sets(self.cf["Load Settings"], k), k); self.assertTrue(sets(self.cf["Save Settings"], k), k)

    def test_poll_keys_mirrors_the_zoom(self):
        f = self.cf["Poll Keys"]
        s = [n for n in sets(f, "CamZoom") if n.get("class") == names.BOARD]; self.assertEqual(len(s), 1)
        self.assertEqual(src_of(f, s[0]["in"]["CamZoom"])["var"], "CamZoom")

    def test_cam_zoom_reads_the_wheel_only_for_her_board_without_cursor(self):
        f = self.cf["Cam Zoom"]
        wa = calls(f, "GetInputAnalogKeyState"); self.assertEqual(len(wa), 1); self.assertEqual(wa[0]["in"]["Key"], ST.WHEEL_AXIS)
        conds = [expr(f, n["in"]["Condition"]) for n in nodes(f).values() if n["kind"] == "branch"]
        self.assertTrue(any({"Mounted", "Escort", "Rider", "bShowMouseCursor", "GetPlayerCharacter"} <= c for c in conds), conds)
        z = sets(f, "CamZoom"); self.assertEqual(len(z), 1)
        e = expr(f, z[0]["in"]["CamZoom"])
        self.assertTrue({"GetInputAnalogKeyState", "MultiplyMultiply_FloatFloat", "FClamp", "NearlyEqual_FloatFloat", "CamZoom",
                         "=%r" % ST.CAM_ZOOM_STEP, "=%r" % ST.CAM_ZOOM_RANGE[0], "=%r" % ST.CAM_ZOOM_RANGE[1], "=%r" % ST.CAM_ZOOM_SNAP} <= e, e)
        sv = calls(f, "Save Soon"); self.assertEqual(len(sv), 1); self.assertTrue(reaches(f, z[0]["id"], sv[0]["id"]))
        ev = text(self.caller["event_graph"]); self.assertIn('"function": "Cam Zoom"', ev)

    def test_board_never_reads_the_wheel(self):
        self.assertNotIn(ST.WHEEL_AXIS, text(self.board))

    def test_helm_follows_only_with_the_toggle(self):
        f = self.bf["Helm"]
        fol = [n for n in calls(f, "SetControlRotation") if "RInterpTo" in expr(f, n["in"]["NewRotation"])]; self.assertEqual(len(fol), 1)
        b = [n for n in nodes(f).values() if n["kind"] == "branch" and reaches(f, n["id"], fol[0]["id"])]
        self.assertTrue(any({"CamFollowOn", "LookIdle"} <= expr(f, n["in"]["Condition"]) for n in b))

    def test_helm_glides_the_arm(self):
        f = self.bf["Helm"]
        s = sets(f, "TargetArmLength"); self.assertEqual(len(s), 1)
        e = expr(f, s[0]["in"]["TargetArmLength"])
        self.assertTrue({"FInterpTo", "CamZoom", "TargetArmLength", "=%r" % (B.ARM_LEN * 100.0), "=%r" % ST.CAM_ZOOM_GLIDE} <= e, e)

    def test_mount_sets_the_arm_at_once_for_the_player(self):
        f = self.bf["Mount"]
        s = sets(f, "TargetArmLength"); self.assertEqual(len(s), 1)
        e = expr(f, s[0]["in"]["TargetArmLength"]); self.assertIn("CamZoom", e); self.assertNotIn("FInterpTo", e)
        vt = calls(f, "SetViewTargetWithBlend")[0]["id"]
        self.assertTrue(reaches(f, vt, s[0]["id"]))                                     # in the player's branch (not Escort)

    def test_help_mentions_the_camera(self):
        t = UI.HELP_TEXT["HelpCam"]; self.assertIn("Mouse wheel", t); self.assertIn("Camera follows the board", t); t.encode("ascii")


def _exec_order(f):
    return [c.split(":")[0] for ch in f["graph"]["exec"] for c in ch]


class FallHurt020Test(unittest.TestCase):
    """0.2.0 Task 5: Falls hurt Jodi (the game's Got Hurt), Damage tears clothes (the game's Allow Scars for that one call)."""
    @classmethod
    def setUpClass(cls):
        import ds_bp_board as BD
        cls.BD = BD; cls.bp = BD.board_bp(); cls.fs = funcs(cls.bp)

    def test_throw_off_hurts_after_the_launch_before_the_fall(self):
        f = self.fs["Throw Off"]; ex = _exec_order(f)
        la = calls(f, "LaunchCharacter")[0]["id"]; fh = calls(f, "Fall Hurt"); pf = calls(f, "Play Fall")[0]["id"]
        self.assertEqual(len(fh), 1); self.assertEqual(fh[0]["in"]["Kind"], "@entry.Kind")
        self.assertLess(ex.index(la), ex.index(fh[0]["id"])); self.assertLess(ex.index(fh[0]["id"]), ex.index(pf))

    def test_only_the_player_and_only_with_hurt_on(self):
        f = self.fs["Fall Hurt"]; nd = nodes(f)
        gh = calls(f, "Got Hurt"); self.assertEqual(len(gh), 2)          # with the game state (tear switch) and without (cast failed)
        br = [n for n in nd.values() if n["kind"] == "branch" and {"HurtOn", "Escort"} <= expr(f, n["in"]["Condition"])]
        self.assertEqual(len(br), 1)
        for g in gh: self.assertTrue(reaches(f, br[0]["id"], g["id"]))
        self.assertFalse(any(ch[0] == "entry" and g["id"] in ch for ch in f["graph"]["exec"] for g in gh))

    def test_damage_is_the_kernel_share_of_her_max_health(self):
        f = self.fs["Fall Hurt"]
        for g in calls(f, "Got Hurt"):
            e = expr(f, g["in"]["damage"])
            self.assertTrue({"DS_FallHurt", "Health Max", "CrashV", "VSize"} <= e, e)
            self.assertEqual((g["in"]["murderer"], g["in"]["force ragdoll"], g["in"]["headshot"]), ("None", "false", "false"))
            self.assertEqual(g["class"] if "class" in g else g.get("cls"), self.BD.P_CB)

    def test_allow_scars_remember_set_hurt_restore(self):
        f = self.fs["Fall Hurt"]; ex = _exec_order(f)
        was = sets(f, "ScarsWas"); self.assertEqual(len(was), 1)
        self.assertEqual(expr(f, was[0]["in"]["ScarsWas"]) & {"Allow Scars"}, {"Allow Scars"})
        sc = sets(f, "Allow Scars"); self.assertEqual(len(sc), 2)
        first, back = sorted(sc, key=lambda n: ex.index(n["id"]))
        self.assertIn("TearOn", expr(f, first["in"]["Allow Scars"])); self.assertIn("ScarsWas", expr(f, back["in"]["Allow Scars"]))
        hurt = [g for g in calls(f, "Got Hurt") if ex.index(first["id"]) < ex.index(g["id"]) < ex.index(back["id"])]
        self.assertEqual(len(hurt), 1)
        self.assertLess(ex.index(was[0]["id"]), ex.index(first["id"]))
        self.assertIn("ScarsWas", vars_(self.bp))

    def test_augments(self):
        t = {a["path"]: a for a in self.BD.augments() if a["path"].endswith("/TKA_GameState")}
        self.assertIn("Allow Scars", text(t))
        cb = [a for a in self.BD.augments() if a["path"].endswith("/Character_Base")]
        self.assertIn('"Health Max"', text(cb)); self.assertIn('"Got Hurt"', text(cb))

    def test_tear_on_is_read_nowhere_else(self):
        for name, f in self.fs.items():
            if name != "Fall Hurt": self.assertNotIn('"TearOn"', text(f["graph"]), name)


class Ragdoll020Test(unittest.TestCase):
    """0.2.0 Task 6: a hard fall with Ragdoll on: the game's ragdoll with her launch velocity, then the game's get-up."""
    @classmethod
    def setUpClass(cls):
        import ds_bp_board as BD
        cls.BD = BD; cls.bp = BD.board_bp(); cls.fs = funcs(cls.bp)

    def test_play_fall_ragdoll_instead_of_the_fall_clip(self):
        f = self.fs["Play Fall"]; nd = nodes(f)
        sr = calls(f, "Start Ragdoll"); self.assertEqual(len(sr), 1)
        br = [n for n in nd.values() if n["kind"] == "branch" and {"RagdollOn", "Escort"} <= expr(f, n["in"]["Condition"])]
        self.assertEqual(len(br), 1)
        then = [ch for ch in f["graph"]["exec"] if ch[0] == br[0]["id"] + ":then"][0]
        self.assertIn(sr[0]["id"], then)
        fall = [n for n in calls(f, "PlaySlotAnimationAsDynamicMontage") if n["in"]["Asset"] == names.obj(names.ANIM_FALL)][0]
        self.assertFalse(reaches(f, sr[0]["id"], fall["id"]))
        self.assertFalse(reaches(f, sr[0]["id"], calls(f, "K2_SetTimer")[0]["id"]))   # no HardHold timer: Rag Done ends the hold
        kind2 = [n for n in nd.values() if n["kind"] == "branch" and "=2" in expr(f, n["in"]["Condition"])][0]
        self.assertTrue(reaches(f, kind2["id"], br[0]["id"]))
        self.assertFalse(any(ch[0] == kind2["id"] + ":else" and br[0]["id"] in ch for ch in f["graph"]["exec"]))   # the stumble stays the clip

    def test_start_ragdoll(self):
        f = self.fs["Start Ragdoll"]; ex = _exec_order(f)
        cr = calls(f, "Change Ragdoll State"); self.assertEqual([n["in"]["enabled"] for n in cr], ["true"])
        sv = calls(f, "SetAllPhysicsLinearVelocity"); self.assertEqual(len(sv), 1)
        self.assertIn("LaunchV", expr(f, sv[0]["in"]["NewVel"])); self.assertEqual(sv[0]["in"]["bAddToCurrent"], "false")
        self.assertLess(ex.index(cr[0]["id"]), ex.index(sv[0]["id"]))
        self.assertEqual([n["in"]["RagPh"] for n in sets(f, "RagPh")], [str(self.BD.RAG_LYING)])
        self.assertTrue(calls(f, "Hold Input")); self.assertEqual([n["in"]["On"] for n in calls(f, "Game Input")], ["false"])
        alive = [n for n in nodes(f).values() if n["kind"] == "branch" and "Health" in expr(f, n["in"]["Condition"])]
        self.assertEqual(len(alive), 1); self.assertTrue(reaches(f, alive[0]["id"], cr[0]["id"]))   # killed by the fall: the game's death only

    def test_hold_input_is_shared(self):
        self.assertTrue(calls(self.fs["Play Fall"], "Hold Input"))
        self.assertTrue(calls(self.fs["Hold Input"], "SetIgnoreMoveInput"))
        self.assertIn("Escort", text(self.fs["Hold Input"]["graph"]))

    def test_rag_tick_follows_the_body_and_asks_the_kernel(self):
        f = self.fs["Rag Tick"]
        for fn_ in ("DS_RagTry", "DS_RagUp", "Can I Stand", "GetPhysicsLinearVelocity", "K2_SetActorLocation", "Rag Get Up", "Rag Done"):
            self.assertTrue(calls(f, fn_), fn_)
        self.assertEqual(calls(f, "GetSocketLocation")[0]["in"]["InSocketName"], "pelvis")
        self.assertEqual(calls(f, "GetPhysicsLinearVelocity")[0]["in"]["BoneName"], "pelvis")

    def test_room_check_after_the_capsule_is_on_the_floor(self):
        """Review fix: Can I Stand is asked only after Update Actor Location for Ragdoll has put the capsule on the floor under her
        pelvis (centred on the pelvis it is half under the floor: always no); the try comes from DS_RagTry, the get-up from DS_RagUp
        with Can I Stand's answer (RAG_MAX: up anyway, but the capsule was put on the floor first). No: follow the pelvis, retry."""
        f = self.fs["Rag Tick"]; nd = nodes(f)
        tb = [n for n in nd.values() if n["kind"] == "branch" and "DS_RagTry" in expr(f, n["in"]["Condition"])]
        ub = [n for n in nd.values() if n["kind"] == "branch" and "DS_RagUp" in expr(f, n["in"]["Condition"])]
        self.assertEqual((len(tb), len(ub)), (1, 1))
        fo = calls(f, "K2_SetActorLocation")[0]["id"]; ua = calls(f, "Update Actor Location for Ragdoll"); cs = calls(f, "Can I Stand")
        gu = calls(f, "Rag Get Up")[0]["id"]
        self.assertEqual((len(ua), len(cs)), (1, 1))
        then = [ch for ch in f["graph"]["exec"] if ch[0] == tb[0]["id"] + ":then"][0]
        self.assertEqual([c.split(":")[0] for c in then[1:]], [ua[0]["id"], cs[0]["id"], ub[0]["id"]])
        self.assertTrue(reaches(f, fo, tb[0]["id"]))
        self.assertTrue([ch for ch in f["graph"]["exec"] if ch[0] == ub[0]["id"] + ":then" and gu in ch])
        self.assertIn("Can I Stand", expr(f, ub[0]["in"]["Condition"]))

    def test_hold_game_input_while_the_ragdoll_runs(self):
        f = self.fs["Rag Tick"]; nd = nodes(f)
        alive = [n for n in nd.values() if n["kind"] == "branch" and "Health" in expr(f, n["in"]["Condition"])][0]
        hg = calls(f, "Hold Game Input"); self.assertEqual(len(hg), 1)
        self.assertTrue([ch for ch in f["graph"]["exec"] if ch[0] == alive["id"] + ":then" and hg[0]["id"] in ch])

    def test_game_input_back_on_end_play_after_her_death(self):
        """Review fix: the death branch leaves the game's input off (never back on a dead Jodi); the board's EndPlay gives it back
        when the board had switched it off (RagInputOff)."""
        self.assertEqual([n["in"]["RagInputOff"] for n in sets(self.fs["Start Ragdoll"], "RagInputOff")], ["true"])
        self.assertEqual([n["in"]["RagInputOff"] for n in sets(self.fs["Rag Done"], "RagInputOff")], ["false"])
        ro = self.fs["Rag Off"]; nd = nodes(ro)
        b = [n for n in nd.values() if n["kind"] == "branch" and "RagInputOff" in expr(ro, n["in"]["Condition"])]
        self.assertEqual(len(b), 1)
        then = [ch for ch in ro["graph"]["exec"] if ch[0] == b[0]["id"] + ":then"][0]
        gi = [nd[c.split(":")[0]] for c in then[1:] if nd[c.split(":")[0]].get("function") == "Game Input"]
        self.assertEqual([n["in"]["On"] for n in gi], ["true"])
        self.assertIn("RagInputOff", vars_(self.bp))

    def test_get_up_the_games_way(self):
        f = self.fs["Rag Get Up"]; ex = _exec_order(f)
        up = calls(f, "Update Actor Location for Ragdoll")[0]["id"]; sec = sets(f, "RagSec")[0]
        off = calls(f, "Change Ragdoll State"); self.assertEqual([n["in"]["enabled"] for n in off], ["false"])
        pm = calls(f, "PlaySlotAnimationAsDynamicMontage")[0]
        self.assertIn("Get Section for Getup Montage", expr(f, sec["in"]["RagSec"]))
        self.assertTrue(ex.index(up) < ex.index(sec["id"]) < ex.index(off[0]["id"]) < ex.index(pm["id"]))
        # 2026-12-19: Jodi's own get-up sequences (her knock-down montage's two sections) straight from the still lying frame, no blend
        # in (Play Montage blended in from the riding pose: twisted legs); "Second" (on her back) -> Female_Fall_F, else Female_Fall_B
        t = text(f)
        for w in ("Female_Fall_B", "Female_Fall_F", '"Second"'): self.assertIn(w, t)
        self.assertNotIn("FemaleZombie_Getup", t); self.assertFalse(calls(f, "Play Montage"))
        self.assertEqual(pm["in"]["BlendInTime"], "0.0"); self.assertEqual(pm["in"]["SlotNodeName"], "DefaultSlot")
        self.assertIn("RagSec", expr(f, pm["in"]["InTimeToStartMontageAt"]))
        nm = calls(f, "Change Nomontage Time")[0]; self.assertTrue(ex.index(nm["id"]) < ex.index(pm["id"]))
        self.assertEqual((self.BD.GETUP_SEQ_BACK[1:], self.BD.GETUP_SEQ_FRONT[1:]), ((2.1, 3.6), (1.0, 3.1667)))
        self.assertEqual([n["in"]["RagPh"] for n in sets(f, "RagPh")], [str(self.BD.RAG_GETUP)])
        self.assertTrue(sets(f, "RagUpT"))

    def test_rag_done_gives_everything_back(self):
        f = self.fs["Rag Done"]
        self.assertTrue(calls(f, "End Hold")); self.assertEqual([n["in"]["On"] for n in calls(f, "Game Input")], ["true"])
        self.assertEqual([n["in"]["RagPh"] for n in sets(f, "RagPh")], [str(self.BD.RAG_NONE)])

    def test_ticks_and_end_play(self):
        t = text(self.bp["event_graph"])
        self.assertIn('"function": "Rag Tick"', t); self.assertIn('"function": "Rag Off"', t)
        ro = self.fs["Rag Off"]; self.assertTrue(calls(ro, "Rag Get Up")); self.assertTrue(calls(ro, "Rag Done"))

    def test_weapon_waits_until_she_is_up(self):
        f = self.fs["Weapon Back Check"]
        b = [n for n in nodes(f).values() if n["kind"] == "branch"][0]
        self.assertIn("RagPh", expr(f, b["in"]["Condition"]))

    def test_augments(self):
        cb = text([a for a in self.BD.augments() if a["path"].endswith("/Character_Base")])
        for n in ("Change Ragdoll State", "Update Actor Location for Ragdoll", "Get Section for Getup Montage", "Can I Stand"):
            self.assertIn('"%s"' % n, cb)
        self.assertNotIn('"Play Montage"', cb)        # the kit has it on Character_Player_Base (AltUI's stubs): never on the parent too

    def test_variables(self):
        self.assertTrue({"RagPh", "RagT", "RagUpT", "RagSec", "ScarsWas"} <= vars_(self.bp))


class Stamp7bTest(unittest.TestCase):
    """0.2.0 task 7b: the trick stamp. The board counts (Ride Tick as tests/sim_ride.py) and hands the caller StampWords / StampSeq;
    the caller shows W_DS_Stamp (only Jodi's board, only with StampOn); four settings on the page, Jodi only."""
    @classmethod
    def setUpClass(cls):
        import ds_bp_board as BD, ds_bp_caller as CA, ds_bp_stamp as TB
        cls.CA, cls.TB = CA, TB
        cls.board = BD.board_bp(); cls.caller = CA.caller_bp(); cls.sg = CA.save_game()
        cls.bf, cls.cf = funcs(cls.board), funcs(cls.caller)
        cls.rows = {r["Key"]: r for r in UI.field_rows().values()}

    def test_mirrors(self):
        self.assertEqual({f["name"] for f in self.TB.functions("board")}, set(SM.BOARD_FUNCS))
        self.assertEqual({f["name"] for f in self.TB.functions("caller")}, set(SM.CALLER_FUNCS))
        for n in SM.BOARD_FUNCS: self.assertTrue(self.bf[n].get("pure"), n)
        for n in SM.CALLER_FUNCS: self.assertTrue(self.cf[n].get("pure"), n)
        src = open(os.path.join(W, "assets", "gen", "ds_bp_stamp.py")).read()
        for c in ("0.08", "0.035", "1.3", "150.0", "256"): self.assertNotIn(c, src, c)        # numbers live in stamp.py

    def test_board_variables(self):
        bv = {v["name"]: v for v in self.board["variables"]}
        for k, t in (("StampMask", "int"), ("StampSpin", "float"), ("StampPitch", "float"), ("StampWords", "int"), ("StampSeq", "int")):
            self.assertEqual(bv[k]["type"], t, k)

    def test_ride_tick_counts_like_the_sim(self):
        rt = self.bf["Ride Tick"]
        for fn_ in ("DS_StampMask", "DS_StampSpin", "DS_JumpCode", "Stamp It"): self.assertTrue(calls_self(rt, fn_), fn_)
        resets = [n for n in sets(rt, "StampMask") if n["in"]["StampMask"] == "0"]
        self.assertGreaterEqual(len(resets), 4)              # every take-off (3 in Ride Tick) and the landing count afresh
        land = [n for n in rt["graph"]["nodes"] if n.get("function") == "Stamp It" and "DS_JumpCode" in expr(rt, n["in"]["Code"])][0]
        self.assertTrue(any(reaches(rt, land["id"], r["id"]) for r in resets))       # reset after the landing's stamp
        mask = [n for n in sets(rt, "StampMask") if n["in"]["StampMask"] != "0"][0]
        self.assertIn("DS_StampMask", expr(rt, mask["in"]["StampMask"]))
        spin = sets(rt, "StampSpin"); self.assertTrue(any("DS_StampSpin" in expr(rt, n["in"]["StampSpin"]) for n in spin))
        # Frontflip / Backflip: the pitch counted in the air-control branch (after the tilt), reset with StampSpin
        pitch = sets(rt, "StampPitch"); acc = [n for n in pitch if "DS_StampPitch" in expr(rt, n["in"]["StampPitch"])]
        self.assertEqual(len(acc), 1)
        tilt = [n for n in sets(rt, "Up") if "DS_TiltUp" in expr(rt, n["in"]["Up"])][0]
        self.assertTrue(reaches(rt, tilt["id"], acc[0]["id"]))
        self.assertEqual(len([n for n in pitch if n["in"]["StampPitch"] == "0.0"]), len([n for n in spin if n["in"]["StampSpin"] == "0.0"]))
        self.assertTrue(all("StampPitch" in expr(rt, n["in"]["Pitch"]) for n in rt["graph"]["nodes"] if n.get("function") == "DS_JumpCode"))
        # the landing's stamp only on the clean branch (no crash) and only on its wheels
        jc = [n for n in rt["graph"]["nodes"] if n.get("function") == "Stamp It"]
        self.assertTrue(any("DS_JumpCode" in expr(rt, n["in"]["Code"]) for n in jc))
        self.assertTrue(sets(rt, "StampOk"))

    def test_grind_and_manual_ends(self):
        lg = self.bf["Leave Grind"]; self.assertTrue(calls_self(lg, "DS_GrindCode")); self.assertTrue(calls_self(lg, "Stamp It"))
        hc = [n for n in lg["graph"]["nodes"] if n.get("function") == "DS_GrindCode"]
        self.assertTrue(any(n["in"].get("Why") == "@entry.Why" for n in hc))
        self.assertEqual({src_of(lg, hc[0]["in"][k])["var"] for k in ("Mask", "Spin", "Pitch")}, {"StampMask", "StampSpin", "StampPitch"})   # an air snap's tricks
        pg = self.bf["Press Grind"]; self.assertTrue(calls_self(pg, "DS_HoldCode")); self.assertTrue(calls_self(pg, "Stamp It"))
        st = self.bf["Stamp It"]; t = text(st)
        self.assertIn('"Escort"', t); self.assertIn('"Mounted"', t)
        self.assertTrue(sets(st, "StampWords")); self.assertTrue(sets(st, "StampSeq"))

    def test_caller_reads_the_board_and_shows_the_widget(self):
        ck = self.cf["Stamp Check"]; t = text(ck)
        self.assertIn('"StampSeq"', t); self.assertIn('"StampWords"', t); self.assertIn('"StampOn"', t)
        for name, f in self.cf.items():
            for v in ("StampSeq", "StampWords", "StampMask", "StampSpin"):
                self.assertFalse([n for n in sets(f, v) if n.get("class") == names.BOARD], (name, v))   # only read
        ss = text(self.cf["Stamp Start"])
        self.assertIn('"%s"' % names.STAMP_CLASS, ss); self.assertIn('"AddToViewport"', ss)
        tx = text(self.cf["Stamp Tex"])
        for p in names.STAMP_TEX: self.assertIn('"%s"' % names.obj(p), tx)
        tk = self.cf["Stamp Tick"]
        for fn_ in ("DS_StampScale", "DS_StampAlpha", "DS_StampRise", "DS_StampH", "DS_StampW", "DS_StampX", "DS_StampY"):
            self.assertTrue(calls_self(tk, fn_), fn_)
        tt = text(tk); self.assertIn('"Put"', tt); self.assertIn('"Hide"', tt); self.assertIn('"StampColor"', tt)
        self.assertIn('"GetViewportSize"', tt); self.assertIn('"GetViewportScale"', tt)
        ev = text(self.caller["event_graph"]); self.assertIn('"Stamp Check"', ev); self.assertIn('"Stamp Tick"', ev)

    def test_widget(self):
        bp = self.TB.widget_bp()
        self.assertEqual(bp["path"], names.STAMP); self.assertEqual(set(funcs(bp)), {"Put", "Hide"})
        t = text(bp["widget_tree"])
        for k in range(SM.SLOTS): self.assertIn('"S%d"' % k, t)
        self.assertIn('"HitTestInvisible"', t)
        put = text(funcs(bp)["Put"])
        for c in ('"SetBrushFromTexture"', '"SetPosition"', '"SetSize"', '"SetColorAndOpacity"', '"SetRenderOpacity"'): self.assertIn(c, put)

    def test_settings(self):
        got = {n: (t, d) for n, t, _c, _vt, d in self.CA.SETTINGS}
        self.assertEqual(got["StampOn"], ("bool", "true"))
        self.assertEqual(got["StampSize"], ("float", "12.0")); self.assertEqual(got["StampTop"], ("float", "13.0"))
        self.assertEqual(got["StampColor"][1], "(R=%r,G=%r,B=%r,A=1.0)" % SM.COLOR)
        sgv = {v["name"]: v for v in self.sg["variables"]}
        for k in ("StampOn", "StampColor", "StampSize", "StampTop"): self.assertEqual(sgv[k].get("default"), got[k][1], k)

    def test_page(self):
        r = self.rows
        self.assertEqual((r["StampHead"]["Type"], r["StampHead"]["Label"]), ("Header", "Trick stamp"))
        self.assertEqual((r["StampOn"]["Type"], r["StampOn"]["Label"]), ("Toggle", "Trick stamp"))
        self.assertEqual((r["StampColor"]["Type"], r["StampColor"]["Label"]), ("Color", "Stamp colour"))
        self.assertEqual(tuple(r["StampSize"][k] for k in ("Type", "Label", "Min", "Max", "Step")), ("Slider", "Stamp size (%)", 6.0, 25.0, 1.0))
        self.assertEqual(tuple(r["StampTop"][k] for k in ("Type", "Label", "Min", "Max", "Step")), ("Slider", "Stamp height (%)", 5.0, 50.0, 1.0))
        o = [r[k]["Order"] for k in ("StampHead", "StampOn", "StampColor", "StampSize", "StampTop")]
        self.assertEqual(o, sorted(o)); self.assertEqual(o[-1] - o[0], 4); self.assertLess(o[-1], r[UI.TAB_HELP]["Order"])
        for k in ("StampOn", "StampColor", "StampSize", "StampTop"):
            self.assertIn(k, UI.JODI_ONLY); self.assertTrue(UI.greyed(k, "F1", {})); self.assertFalse(UI.greyed(k, "", {}))

    def test_altui_answers(self):
        import modui as mu
        gc = text(self.cf[mu.GET_COLOR]); self.assertIn('"StampColor"', gc)
        gv = text(self.cf[mu.GET_VALUE])
        for k in ("StampOn", "StampSize", "StampTop"): self.assertIn('"%s"' % k, gv)
        gg = text(self.cf[mu.GET_GREYED])
        for k in ("StampOn", "StampColor", "StampSize", "StampTop"): self.assertIn('"%s"' % k, gg)
        ev = text(self.caller["event_graph"])
        for k in ("StampOn", "StampColor", "StampSize", "StampTop"): self.assertIn('"%s"' % k, ev)

    def test_build(self):
        import gen_deadsk8 as GEN
        paths = [a["path"] for a in GEN.build()]
        self.assertLess(paths.index(names.STAMP), paths.index(names.CALLER))
        pa = set(names.pak_assets())
        self.assertIn("W_DS_Stamp", pa)
        for p in names.STAMP_TEX: self.assertIn(p[len(names.ROOT) + 1:], pa)
        sh = open(os.path.join(W, "scripts", "build.sh")).read()
        self.assertIn("tools/ds_stamp.py", sh); self.assertIn("scripts/import_stamps.py", sh); self.assertIn("tests.test_stamp", sh)
        self.assertIn("stamp", re.search(r"EDTEST info \((.*?)\) cases", sh).group(1))
        vc = open(os.path.join(W, "scripts", "verify_cooked.py")).read()
        self.assertIn("SM.BOARD_FUNCS", vc); self.assertIn("SM.CALLER_FUNCS", vc); self.assertIn("N.STAMP", vc)
        kt = open(os.path.join(W, "scripts", "test_ride_kit.py")).read()
        self.assertIn("SM.kit_cases()", kt); self.assertIn("EDTEST info stamp cases", kt)
        im = open(os.path.join(W, "scripts", "import_stamps.py")).read()
        for c in ("TC_EDITOR_ICON", "TMGS_NO_MIPMAPS", "STAMP_TEX", "EDTEST PASS stamps"): self.assertIn(c, im)
