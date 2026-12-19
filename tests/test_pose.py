import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from deadsk8 import pose as P


class TableTest(unittest.TestCase):
    def test_block_and_total(self):
        self.assertEqual(P.BLOCK, 3 * 21 + 24 + 2 + 12 + 12 + 7 + 2 + 3 * 12 + 13 + 10 + 16 + 6 * P.BAL_FRAMES + 13)   # + Christ (0.2.0)
        self.assertEqual(P.SHOES, 12); self.assertEqual(P.TOTAL, P.BLOCK * 12)

    def test_clip_starts_follow_each_other(self):
        starts = [P.clip_start(n) for n, _, _ in P.CLIPS]
        self.assertEqual(starts[:7], [0, 21, 42, 63, 87, 89, 101])
        for (n, f, _), s0 in zip(P.CLIPS[1:], starts[1:]): pass
        self.assertEqual([starts[i + 1] - starts[i] for i in range(len(starts) - 1)], [f for _, f, _ in P.CLIPS[:-1]])
        for i, n in enumerate(P.LEAN_CLIPS): self.assertEqual(P.clip_start(n), P.clip_start("Lean") + i * 21)
        self.assertAlmostEqual(P.HARD_FALL_HOLD, dict(P.FALLS)["Fall"] / P.FPS)

    def test_shoe_round_trip(self):
        for i in range(P.SHOES): self.assertEqual(P.shoe(*P.shoe_of(i)), i)

    def test_nearest_shoe_rounds_half_up_and_clamps(self):
        self.assertEqual(P.shoe(0.25, 2.0), 1 * 4 + 1)
        self.assertEqual(P.shoe(0.24, 1.9), 0)
        self.assertEqual(P.shoe(1.5, 30.0), P.SHOES - 1)
        self.assertEqual(P.shoe(-1.0, -5.0), 0)


class TimeTest(unittest.TestCase):
    def test_held_clip_half_a_frame_in(self):
        t = P.pose_time(P.clip_start("Brake"), 2, 0.5, 0.0, 0.0)
        self.assertAlmostEqual(t * P.FPS, P.clip_start("Brake") + 0.5)

    def test_sweep_ends(self):
        s = P.clip_start("Lean")
        self.assertAlmostEqual(P.pose_time(s, 21, 0.0, 1.0, 12.0) * P.FPS, (P.SHOES - 1) * P.BLOCK)
        self.assertAlmostEqual(P.pose_time(s, 21, 1.0, 1.0, 12.0) * P.FPS, (P.SHOES - 1) * P.BLOCK + 20)

    def test_phase_clamped_inside_the_clip(self):
        s = P.clip_start("Push")
        self.assertEqual(P.pose_time(s, 24, 1.7, 0.0, 0.0), P.pose_time(s, 24, 1.0, 0.0, 0.0))
        self.assertEqual(P.pose_time(s, 24, -1.0, 0.0, 0.0), P.pose_time(s, 24, 0.0, 0.0, 0.0))

    def test_push_clip_length(self):
        self.assertAlmostEqual((P.clip_frames("Push")) / P.FPS, P.PUSH_S)


class TrickClipTest(unittest.TestCase):
    def test_trick_clips_last_as_long_as_the_tricks(self):
        from deadsk8 import ride as R
        for k, name in P.TRICK_CLIPS.items():
            self.assertAlmostEqual((P.clip_frames(name) - 1) / float(P.FPS), R.trick_len(k), 9, name)
        self.assertAlmostEqual((P.clip_frames("Pop") - 1) / float(P.FPS), R.POP_T, 9)
        self.assertAlmostEqual((P.clip_frames("Land") - 1) / float(P.FPS), P.LAND_T, 9)
        self.assertAlmostEqual((P.clip_frames("HardLand") - 1) / float(P.FPS), P.HARD_T, 9)
        self.assertEqual(len(P.LEAN_CLIPS), R.CROUCH_LEVELS)


class LeanTest(unittest.TestCase):
    def test_follows_and_reaches(self):
        self.assertGreater(P.lean(0.0, 1.0, 1 / 60.0), 0.0)
        self.assertEqual(P.lean(0.0, 1.0, 0.4), 1.0)
        self.assertEqual(P.lean(0.3, 0.3, 0.01), 0.3)

    def test_frame_rate(self):
        for fps in (30.0, 60.0, 144.0):
            l = 0.0
            for _ in range(int(fps * 0.5)): l = P.lean(l, 1.0, 1.0 / fps)
            self.assertGreater(l, 0.9, fps)

    def test_phase(self):
        self.assertEqual((P.lean_phase(-1.0), P.lean_phase(0.0), P.lean_phase(1.0)), (0.0, 0.5, 1.0))


class KitTest(unittest.TestCase):
    def test_cases_cover_all(self):
        self.assertEqual({c[0] for c in P.kit_cases()}, set(P.BP_FUNCS))


if __name__ == "__main__":
    unittest.main()
