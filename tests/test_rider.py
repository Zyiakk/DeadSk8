import hashlib, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from deadsk8 import rider as RD, pose as P, anims as A, names as N, board as B


def same(a, b, tol=1e-6):
    if a.keys() != b.keys(): return False
    for k in a:
        x, y = (a[k], b[k]) if isinstance(a[k], tuple) else ((a[k],), (b[k],))
        if any(abs(u - v) > tol for u, v in zip(x, y)): return False
    return True


class ClipTest(unittest.TestCase):
    def test_frame_counts(self):
        for name, n, _ in P.CLIPS: self.assertEqual(len(RD.ride_clip(name)), n, name)
        self.assertEqual(len(RD.block()), P.BLOCK)
        for name, n in P.FALLS: self.assertEqual(len(RD.fall_clip(name)), n, name)

    def test_push_loops(self):
        push = RD.ride_clip("Push")
        self.assertEqual(len(push), 24); self.assertTrue(same(push[23], push[0]))

    def test_stance_joins_the_clips(self):
        lean, mount, dis = RD.ride_clip("Lean"), RD.ride_clip("Mount"), RD.ride_clip("Dismount")
        for p in (lean[10], mount[11], dis[0]): self.assertTrue(same(p, RD.STANCE))

    def test_lean_is_linear(self):
        lean = RD.ride_clip("Lean")
        for f in (3, 15):
            a, b = lean[f - 1]["pel"][1], lean[f + 1]["pel"][1]
            self.assertAlmostEqual(lean[f]["pel"][1], (a + b) / 2.0)

    def test_stance_feet_on_the_deck(self):
        for s in RD.SIDES:
            x, y, z = RD.STANCE["foot_" + s][:3]
            self.assertLess(abs(x), RD.DECK_HALF_L - 5.0)
            self.assertEqual(RD.standing(RD.STANCE, s), "deck")
        self.assertGreater(RD.STANCE["foot_l"][0], 0.0)            # regular: left foot at the nose
        self.assertLess(RD.STANCE["foot_r"][0], 0.0)

    def test_push_foot_on_the_ground_in_the_stroke(self):
        push = RD.ride_clip("Push")
        for f in range(5, 16):
            self.assertAlmostEqual(push[f]["foot_r"][2], -B.SEAT[2] * 100.0)
            self.assertEqual(RD.standing(push[f], "r"), "ground")
            self.assertLess(push[f]["foot_r"][1], -15.0)          # beside the board on the toe side
        self.assertAlmostEqual(push[5]["foot_r"][0], 5.0); self.assertAlmostEqual(push[15]["foot_r"][0], -45.0)
        xs = [push[f]["foot_r"][0] for f in range(5, 16)]
        self.assertEqual(xs, sorted(xs, reverse=True))              # sweeps back, never forward
        for f in range(P.clip_frames("Push")): self.assertEqual(RD.standing(push[f], "l"), "deck")

    def test_brake(self):
        br = RD.ride_clip("Brake")
        self.assertEqual(len(br), 2); self.assertTrue(same(br[0], br[1]))
        self.assertEqual(RD.standing(br[0], "r"), "ground"); self.assertEqual(RD.standing(br[0], "l"), "deck")

    def test_mount_starts_and_dismount_ends_on_the_heel_side_ground(self):
        for p in (RD.ride_clip("Mount")[0], RD.ride_clip("Dismount")[-1]):
            for s in RD.SIDES:
                self.assertEqual(RD.standing(p, s), "ground"); self.assertGreater(p["foot_" + s][1], 20.0)

    def test_falls_end_standing_at_the_origin(self):
        for name, _ in P.FALLS:
            last = RD.fall_clip(name)[-1]
            self.assertTrue(same(last, RD.STAND))
            for s in RD.SIDES: self.assertEqual(RD.standing(last, s, RD.FLOOR), "ground")
        lie = RD.fall_clip("Fall")[20]
        self.assertLess(lie["pel"][2], 20.0)                       # lies: the pelvis low over the ground


class AirClipTest(unittest.TestCase):
    def test_clips_join(self):
        self.assertTrue(same(RD.ride_clip("Pop")[0], RD.ride_clip("LeanLow")[10]))      # the pop starts in the full crouch
        air = RD.ride_clip("Air")[0]
        self.assertTrue(same(RD.ride_clip("Pop")[-1], air))
        for name in ("Kickflip", "Heelflip", "Shove", "Grab"):
            c = RD.ride_clip(name); self.assertTrue(same(c[0], air), name); self.assertTrue(same(c[-1], air), name)
        for name in ("Land", "HardLand"):
            c = RD.ride_clip(name); self.assertTrue(same(c[0], air), name); self.assertTrue(same(c[-1], RD.STANCE), name)

    def test_christ_air(self):
        """0.2.0: from the air pose to the air pose; the feet on the board till the grab and again from the catch, off it (low,
        legs hanging) when held; the left wrist on the board's wrist point with weight 1 from the grab to the catch; the right arm out."""
        from deadsk8 import ride as R
        c = RD.ride_clip("Christ"); n = len(c); air = RD.ride_clip("Air")[0]; mid = (n - 1) // 2; grab = int(round(R.CHRIST_GRAB * mid))
        self.assertEqual(n, P.clip_frames("Christ"))
        for f in (0, n - 1):         # the air pose; the wrist's target already on the board, with weight 0
            self.assertTrue(same(dict(c[f], habs_l=air["habs_l"]), air), f); self.assertEqual(c[f]["habs_l"][3], 0.0)
        for f in range(n):
            ph = f / float(n - 1)
            self.assertTrue(all(abs(a - b) < 1e-9 for a, b in zip(c[f]["habs_l"][:3], RD.rig_of(R.christ_wrist(ph)))), f)
            if grab <= f <= n - 1 - grab: self.assertAlmostEqual(c[f]["habs_l"][3], 1.0, msg=f)
            for s in RD.SIDES:
                on = f <= grab or f >= n - 1 - grab
                self.assertEqual(RD.standing(c[f], s) == "deck", on, (f, s))
        hold = c[mid]
        for s in RD.SIDES: self.assertLess(hold["foot_" + s][2], 0.0, s)                 # hanging down where the board was
        self.assertGreater(hold["habs_l"][0], 45.0); self.assertGreater(hold["hand_r"][0], 40.0)     # both arms out to the sides
        self.assertEqual(hold["free"], 1.0)
        for k, v in RD._CHRIST_GRIP.items(): self.assertEqual(hold[k], v, k)            # the edge grip (ds_rider: christ_grip)
        self.assertNotEqual(hold["thumb_l"], (0.0, 0.0, 0.0))
        for name in ("Lean", "Grab", "Manual"):                                        # the thumb key is new: elsewhere as before
            self.assertTrue(all(p["thumb_l"] == p["thumb_r"] == (0.0, 0.0, 0.0) for p in RD.ride_clip(name)), name)
        self.assertEqual(RD.deck_of("Christ", mid), (R.CHRIST, 0.5, R.POP_T, 0))

    def test_crouch_levels_lower_the_pelvis(self):
        z = [RD.ride_clip(n)[10]["pel"][2] for n in P.LEAN_CLIPS]
        self.assertAlmostEqual(z[0], RD.STANCE["pel"][2]); self.assertAlmostEqual(z[0] - z[2], RD.CROUCH_DZ)
        self.assertAlmostEqual(z[1], (z[0] + z[2]) / 2.0)

    def test_feet_leave_the_board_in_the_flips_and_catch_it(self):
        from deadsk8 import ride as R
        for name in ("Kickflip", "Heelflip", "Shove"):
            c = RD.ride_clip(name); n = len(c)
            catch = R.CATCH * (n - 1)
            for f in range(n):
                for s in RD.SIDES:
                    if 3 <= f <= (6 if name != "Shove" else 5): self.assertGreater(c[f]["foot_" + s][2], 15.0, (name, f, s))      # high over the turning board
                    if f >= catch + 0.5: self.assertEqual(RD.standing(c[f], s), "deck", (name, f, s))

    def test_deck_of(self):
        from deadsk8 import ride as R
        self.assertEqual(RD.deck_of("Lean", 3), None)
        self.assertEqual(RD.deck_of("Pop", 3), (R.NO_TRICK, 0.0, 3.0 / P.FPS, 0))
        self.assertEqual(RD.deck_of("Grab", 6), (R.GRAB, 0.5, R.POP_T, 0))
        self.assertEqual(RD.deck_of("Fifty", 3), None); self.assertEqual(RD.deck_of("Slide", 3), None)
        self.assertEqual(RD.deck_of("SlideNose", 3), (R.NO_TRICK, 0.0, R.POP_T, R.HOLD_SLIDE_NOSE))
        self.assertEqual(sum(1 for d in RD.block_decks() if d), sum(P.clip_frames(n) for n in RD.AIR_CLIPS + tuple(P.HOLD_CLIPS.values())))

    def test_stage_4_balance_sweeps(self):
        for name in ("Fifty", "Slide", "SlideNose", "SlideTail", "Manual", "NoseManual"):
            c = RD.ride_clip(name); self.assertEqual(len(c), P.BAL_FRAMES)
            self.assertGreater(c[0]["pel"][1], c[-1]["pel"][1], name)          # -1 leans to the heel side (+Y), +1 to the toe side
            for s in "lr": self.assertEqual(RD.standing(c[5], s), "deck", (name, s))

    def test_tipped_deck_lifts_the_nose(self):
        from deadsk8 import ride as R
        d = RD.Deck(R.NO_TRICK, 0.0, R.POP_T, R.HOLD_SLIDE_NOSE); rest = RD.Deck(R.NO_TRICK, 0.0, R.POP_T)
        self.assertGreater(d.top(16.0, 0.0) - rest.top(16.0, 0.0), 6.0); self.assertLess(d.top(-20.0, 0.0) - rest.top(-20.0, 0.0), -6.0)

    def test_moving_board_height_field(self):
        from deadsk8 import ride as R
        rest = RD.Deck(R.NO_TRICK, 0.0, R.POP_T)
        self.assertAlmostEqual(rest.top(0.0, 0.0), 0.0, delta=0.7)                     # the deck top on the rig's origin (concave)
        self.assertIsNone(rest.top(0.0, 40.0))
        grab = RD.Deck(R.GRAB, 0.5, R.POP_T)
        self.assertAlmostEqual(grab.top(0.0, 0.0), R.GRAB_LIFT, delta=0.7)
        pop = RD.Deck(R.NO_TRICK, 0.0, R.POP_T / 2)
        self.assertGreater(pop.top(30.0, 0.0), 15.0); self.assertAlmostEqual(pop.top(-20.0, 0.0), 0.0, delta=1.0)


class CarryClipTest(unittest.TestCase):
    """Stage 5: A_DS_Pick, A_DS_Carry, A_DS_Drop (rider.carry_clip) on carry.py's board keys."""

    def test_frame_counts(self):
        from deadsk8 import carry as C
        self.assertEqual(dict(RD.CARRY_CLIPS), {"Pick": C.PICK_FRAMES, "Carry": 2, "Drop": C.DROP_FRAMES})
        for name, n in RD.CARRY_CLIPS: self.assertEqual(len(RD.carry_clip(name)), n, name)

    def test_the_right_hand_holds_the_grip(self):
        from deadsk8 import carry as C
        for name, keys, held in (("Pick", C.PICK_KEYS, range(C.PICK_GRAB, C.PICK_FRAMES)), ("Drop", C.DROP_KEYS, range(C.DROP_REL + 1))):
            clip = RD.carry_clip(name)
            for f in held:
                x, y, z, w = clip[f]["habs_r"]; g = C.key_value(keys, 1, f / float(C.FPS))
                self.assertEqual(w, 1.0, (name, f))
                for a, b in zip((x, -y, z), g): self.assertAlmostEqual(a, b, places=6)      # rig (x, -y, z) of her UE mesh space
        self.assertEqual(RD.carry_clip("Pick")[0]["habs_r"][3], 0.0)                          # she reaches for it
        self.assertEqual(RD.carry_clip("Drop")[-1]["habs_r"][3], 0.0)                         # let go
        for p in RD.carry_clip("Carry"): self.assertEqual(p["habs_r"][3], 1.0)

    def test_pick_end_is_the_carry_is_the_drop_start(self):
        pick, carry, drop = RD.carry_clip("Pick"), RD.carry_clip("Carry"), RD.carry_clip("Drop")
        self.assertTrue(same(pick[-1], carry[0])); self.assertTrue(same(carry[0], carry[1])); self.assertTrue(same(carry[0], drop[0]))

    def test_feet_on_the_floor_from_the_stand(self):
        pick, drop = RD.carry_clip("Pick"), RD.carry_clip("Drop")
        self.assertTrue(same(dict(pick[0], habs_r=RD.STAND["habs_r"]), RD.STAND))           # the target waits on the tail, weight 0
        for clip in (pick, drop):
            for p in clip:
                for s in RD.SIDES: self.assertEqual(RD.standing(p, s, RD.FLOOR), "ground")

    def test_the_drop_ends_where_the_mount_begins(self):
        from deadsk8 import carry as C
        end, mount = RD.carry_clip("Drop")[-1], RD.ride_clip("Mount")[0]
        for s in RD.SIDES:                       # Mount's rig has its origin on the board's deck top, LYING ahead of her
            self.assertAlmostEqual(end["foot_" + s][0], mount["foot_" + s][0]); self.assertAlmostEqual(end["foot_" + s][1], mount["foot_" + s][1] - C.LYING[0][1])
        self.assertAlmostEqual(end["pel"][1], mount["pel"][1] - C.LYING[0][1])
        for k in ("prot", "spine", "neck", "head"): self.assertEqual(end[k], mount[k], k)


class SpecTest(unittest.TestCase):
    def test_spec(self):
        with tempfile.TemporaryDirectory() as d:
            for p in N.ANIMS:
                with open(os.path.join(d, p.rsplit("/", 1)[1] + ".fbx"), "wb") as fh: fh.write(p.encode())
            A.write(d)
            with open(os.path.join(d, "manifest.txt")) as fh: self.assertEqual(fh.read().strip(), A.SPEC)
            s = A.spec(d)["assets"]
        self.assertEqual([e["path"] for e in s], [N.ANIM_RIDE, N.ANIM_STUMBLE, N.ANIM_FALL, N.ANIM_PICK, N.ANIM_CARRY, N.ANIM_DROP])
        for e, p in zip(s, N.ANIMS):
            self.assertEqual(e["type"], "animimport"); self.assertEqual(e["skeleton"], "/Game/Project/Character/Jodi/Body/Female_Skeleton")
            self.assertEqual(e["fbx"], p.rsplit("/", 1)[1] + ".fbx")
            self.assertEqual(e["fbx_sha1"], hashlib.sha1(p.encode()).hexdigest())
            self.assertTrue(p.startswith(N.ROOT + "/Anim/"))
        end = (P.TOTAL - 1) / float(P.FPS)
        self.assertEqual(s[0]["curves"], {"Ignore Heel": [[0.0, 1.0], [end, 1.0]], "Ignore Heel Blend": [[0.0, 1.0], [end, 1.0]]})
        for e in s[1:]: self.assertEqual(e["curves"], {}, e["path"])

    def test_in_the_pak(self):
        for p in N.ANIMS: self.assertIn(p[len(N.ROOT) + 1:], N.pak_assets())


if __name__ == "__main__":
    unittest.main()
