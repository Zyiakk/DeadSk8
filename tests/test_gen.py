import json, os, re, sys, unittest
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(W, "scripts"), os.path.join(W, "assets", "gen")]
from deadsk8.paths import altui_dev
sys.path.insert(0, os.path.join(altui_dev(), "assets", "gen"))
from deadsk8 import names, ride as R, board as B, settings as ST, pose as P, look as L, ui as UI, carry as C, sound as SN, spots as SPT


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


class DiagTest(unittest.TestCase):
    def test_panel(self):
        import ds_bp_diag as D
        bp = D.panel()
        self.assertEqual(bp["path"], names.DIAG); self.assertEqual(set(funcs(bp)), {"SetLines"})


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

    def test_vanish_switches_the_panel_off(self):
        t = text(funcs(self.bp)["Vanish"])
        self.assertIn('"DiagOn"', t)
        self.assertIn('"Diag Off"', t)
        self.assertLess(t.index('"DiagOn"'), t.index('"Diag Off"'))

    def test_interface_to_the_caller(self):
        self.assertTrue({"Rider", "Cmd", "DiagOn", "Mounted", "Speed", "Airborne"} <= vars_(self.bp))
        self.assertEqual((self.BD.CMD_NONE, self.BD.CMD_MOUNT, self.BD.CMD_LEAVE, self.BD.CMD_GONE), (0, 1, 2, 3))

    def test_states(self):
        self.assertTrue({"Phase", "Clip", "ClipPhase", "PushOn", "LeanNow", "LookIdle", "Crash"} <= vars_(self.bp))
        self.assertEqual((self.BD.PH_IDLE, self.BD.PH_MOUNT, self.BD.PH_RIDE, self.BD.PH_DISMOUNT), (0, 1, 2, 3))

    def test_functions(self):
        want = {"Mount", "Unseat", "Vanish", "Do Command", "Read Input", "Clear Input", "Wheel Traces", "Ride Tick", "Place", "Helm",
                "Diag Text", "Diag Tick", "Diag Off", "Hold Pose", "Drop Pose", "Play Fall", "Throw Off", "Step Off", "Start Mount",
                "Rider Tick", "Idle Tick", "Clip Step", "End Hold", "Apply Look", "Reset Tricks", "Deck Pose", "Game Input",
                "Hold Game Input", "Find Edge", "Snap", "Leave Grind", "Grind Step", "Start Manual", "Manual Step", "Press Grind", "Air Grind",
                "Balance Hud", "Bal Off", "Corner Snap",
                # stage 5
                "Hold Still", "Free Still", "Holster", "Give Weapon Back", "Weapon Back Check", "Draw Block", "Start Pick", "Start Drop", "Pose Off", "Carry Off", "Lay Down", "Release", "Carry Tick",
                # stage 6
                "Auto Step", "Catch Up", "Escort Place", "Pilot Check", "Escort Step", "AltUI Vehicle Summon", "AltUI Vehicle State",
                # stage 7
                "Sound Step", "Play Cue"} \
            | set(SN.BP_FUNCS) | set(R.BP_FUNCS) | set(P.BP_FUNCS) | (set(C.BP_FUNCS) - set(C.CALLER_FUNCS))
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
        self.assertIn('"%s"' % ST.KEY_GRIND, t)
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
        self.assertIn('"%s"' % ST.KEY_POP, t); self.assertIn('"%s"' % ST.KEY_TRICK, t)
        for v in ("PopNow", "TrickQ", "SpinLock", "InSpin", "GrabHeld", "SpaceWas", "LmbWas", "Charge"): self.assertTrue(sets(f, v), v)
        self.assertNotIn("Gamepad", t)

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
        rot = [n["id"] for n in calls(f, "K2_SetActorLocationAndRotation")][0]; la = calls(f, "LaunchCharacter")[0]["id"]
        self.assertLess(ex.index(rot), ex.index(la))      # turned to the flight before the launch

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

    def test_diag_lines(self):
        t = text(funcs(self.bp)["Diag Text"])
        for k in ("phase ", "clip ", "crash ", "charge ", "trick ", "last air ", "landing ", "spin lock "): self.assertIn(k, t)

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
        self.assertIn('"%s"' % ST.KEY_TILT, text(fs["Read Input"])); self.assertEqual(ST.KEY_TILT, "LeftShift")
        for k in ("DS_TiltFwd", "DS_TiltUp"): self.assertTrue(calls_self(fs["Ride Tick"], k), k)
        for k in ("InPitch", "InRoll"): self.assertIn(k, text(fs["Clear Input"]))

    def test_help_texts(self):
        t = text(funcs(self.caller)["Get AltUI Text"])
        for k, v in UI.HELP_TEXT.items(): self.assertIn('"%s"' % k, t); self.assertIn(json.dumps(v)[1:-1], t)


class CallerTest(unittest.TestCase):
    def setUp(self):
        import ds_bp_caller as C
        self.bp = C.caller_bp()

    def test_functions(self):
        import modui as mu
        self.assertEqual(set(funcs(self.bp)), {"Poll Keys", "Call Board", "Fresh", "Find Lying", "Drop Board", "Load Settings", "Save Settings",
                                               "Save Soon", "Look Changed", "Pic Tex", "Ensure Folder", "Dress", "Sync Looks",
                                               "Call Hold", "Use Down", "Use Press", "Jodi Free", "Escort Line", "Scan Spots", "Spot Board", "Dress Spot",
                                               mu.GET_VALUE, mu.GET_COLOR, mu.GET_TEXT, mu.GET_KEY, mu.GET_GREYED} | set(L.BP_FUNCS) | set(C.CALLER_FUNCS)
                         | set(SPT.BP_FUNCS))          # vehicle spots (2026-12-15)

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
        self.assertIn('"%s"' % ST.KEY_CALL, t); self.assertIn('"%s"' % ST.KEY_DIAG, t); self.assertNotIn("Gamepad", t)
        pk = text(funcs(self.bp)["Poll Keys"])            # stage 2: the keys are settings
        self.assertIn('"CallKey"', pk); self.assertIn('"DiagKey"', pk)
        self.assertIn('"Key_IsValid"', text(funcs(self.bp)["Fresh"]))

    def test_altui(self):
        import modui as mu
        self.assertEqual(self.bp["interfaces"], [mu.INTERFACE, mu.FIGURE_INTERFACE])
        t = text(self.bp)
        for k in (UI.LIKE_JODI, UI.PICTURE, UI.GRIP, UI.DROP, UI.CALL_KEY, UI.DIAG_KEY): self.assertIn('"%s"' % k, t)
        ev = text(self.bp["event_graph"])
        for e in (mu.ON_FIGURE, mu.ON_CHANGED, mu.ON_TEXT, mu.ON_COLOR, mu.ON_KEY): self.assertIn('"%s"' % e, ev)

    def test_save_game_holds_the_settings(self):
        import ds_bp_caller as C
        sg = C.save_game(); self.assertEqual(sg["path"], names.SG)
        self.assertEqual([v["name"] for v in sg["variables"]], ["CallKey", "SoundVol", "PicOf", "GripOf", "OwnOf"])   # play test 3: no DiagKey
        self.assertTrue({"CallKey", "DiagKey", "DiagAllowed", "PicOf", "GripOf", "OwnOf"} <= vars_(self.bp))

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
        self.assertLess(i(names.DIAG), i(names.BOARD)); self.assertLess(i(names.BOARD), i(names.CALLER)); self.assertLess(i(names.SG), i(names.CALLER))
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
        for k in ("DS_ApTVel", "DS_ApCourse", "DS_ApSlowT", "DS_ApRevT", "DS_ApHDir", "DS_ApGoal", "DS_ApStuck", "DS_ApWait", "DS_ApCatch", "DS_ApBalSteer", "DS_ApTrick", "DS_ApAim",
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
    """Stage 7: the board's sounds and the follower line in F6."""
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

    def test_f6_shows_the_followers(self):
        self.assertTrue(calls_self(funcs(self.caller)["Poll Keys"], "Escort Line"))
        self.assertIn('"EscLine"', text(funcs(self.board)["Diag Text"]))
        t = text(funcs(self.caller)["Escort Line"])
        for k in ("RawCrash", "Catches", "ApPops", "Glances", "Tricks", "Grinds", "GetAllActorsOfClass"): self.assertIn(k, t, k)

    def test_pak_lists_the_sounds(self):
        for a in SN.pak_assets(): self.assertIn(a, names.pak_assets())


if __name__ == "__main__":
    unittest.main()


class PlayTest3Test(unittest.TestCase):
    """Play test 3 (2026-12-15): the weapon stays away the whole ride, a follower always gets on, F6 is ours only."""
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

    def test_diag_is_ours_only(self):
        self.assertNotIn(UI.DIAG_KEY, [k for k, *_ in UI.FIELDS]); self.assertEqual(UI.KEYS, [UI.CALL_KEY])
        self.assertFalse(any("F6" in (a + b + c) or "iagnos" in (a + b + c) for a, b, c in UI.HELP))
        lf = text(funcs(self.caller)["Load Settings"])
        self.assertIn('"FileExists"', lf); self.assertIn(ST.DIAG_FILE, lf); self.assertIn('"DiagAllowed"', lf)
        self.assertIn('"DiagAllowed"', text(funcs(self.caller)["Poll Keys"]))
        self.assertNotIn(UI.DIAG_KEY, text(funcs(self.caller)["Get AltUI Key"]))
        for f in ("README.md", os.path.join("docs", "controls", "controls.html")):
            src = open(os.path.join(W, f)).read(); self.assertNotIn("F6", src, f); self.assertNotIn("iagnostic", src, f)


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
