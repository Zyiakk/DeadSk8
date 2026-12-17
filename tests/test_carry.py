"""Stage 5: the carrying kernel (scripts/deadsk8/carry.py) and the faster push (ride.PUSH_TOP) with what it touches: the halfpipe, an
ollie, a ledge grind and a wall at the top speed (18 m/s since the Dead Ollie play test, 9 m/s before), Dead Ollie's banks, each at
30, 60 and 144 fps."""
import math, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_ride as S
from test_grind import LEDGE, drive, ollie_onto
from test_sim import jump
from deadsk8 import carry as C, ride as R, settings as ST

FPS = (30.0, 60.0, 144.0)


def bank(h, n=48):
    """Dead Ollie's bank of height h (cm, x along the way): flat, a transition of radius 2.5 h up to 35 deg, straight to the lip at h."""
    r, a1 = 2.5 * h, math.radians(35.0); pts = [(-20000.0, 0.0), (0.0, 0.0)]
    for i in range(1, n + 1):
        a = a1 * i / n; pts.append((r * math.sin(a), r * (1.0 - math.cos(a))))
    x, z = pts[-1]; x += (h - z) / math.tan(a1)
    return pts + [(x, h), (x + 1.0, -500.0)]


def press(fps, secs_down, secs=1.5):
    """The call key held for secs_down from the start: the actions with their times."""
    dt = 1.0 / fps; t, was, out = -1.0, False, []
    for k in range(int(secs * fps)):
        down = k * dt < secs_down
        a = C.key_act(t, down, was, dt); t = C.key_next(t, down, was, dt); was = down
        if a: out.append((a, round((k + 1) * dt, 3)))
    return out


class KeyTest(unittest.TestCase):
    def test_tap_fires_once_at_the_release(self):
        for fps in FPS:
            acts = press(fps, 0.2)
            self.assertEqual([a for a, _ in acts], [C.KEY_TAP], fps)
            self.assertAlmostEqual(acts[0][1], 0.2 + 1.0 / fps, delta=1.01 / fps)

    def test_hold_fires_once_at_half_a_second_while_down(self):
        for fps in FPS:
            acts = press(fps, 1.2)
            self.assertEqual([a for a, _ in acts], [C.KEY_HOLD], fps)
            self.assertAlmostEqual(acts[0][1], C.HOLD_T, delta=2.5 / fps)           # the press frame counts 0; the float sum may miss one more

    def test_held_through_a_menu_hitch(self):
        self.assertEqual(C.key_act(0.1, True, True, 0.5), C.KEY_HOLD)
        self.assertEqual(C.key_next(0.1, True, True, 0.5), -1.0)


class TableTest(unittest.TestCase):
    def test_keys_are_ordered_inside_the_clips(self):
        for keys, n in ((C.PICK_KEYS, C.PICK_FRAMES), (C.DROP_KEYS, C.DROP_FRAMES)):
            frames = [k[0] for k in keys]
            self.assertEqual(frames, sorted(set(frames)))
            self.assertEqual((frames[0], frames[-1]), (0, n - 1))

    def test_the_lying_board_is_where_the_caller_puts_one(self):
        self.assertEqual(C.LYING[0], (0.0, ST.SPAWN_AHEAD, 0.0))
        for t in (0.0, C.GRAB_T):
            for a, b in zip(C.pick_loc(t), C.LYING[0]): self.assertAlmostEqual(a, b, places=4)
        for t in (C.REL_T, C.DROP_T):
            for a, b in zip(C.drop_loc(t), C.LYING[0]): self.assertAlmostEqual(a, b, places=4)
            self.assertEqual(C.drop_rot(t), (0.0, 0.0, 0.0))

    def test_the_pick_ends_where_the_drop_begins(self):
        for a, b in zip(C.pick_loc(C.PICK_T) + C.pick_rot(C.PICK_T), C.drop_loc(0.0) + C.drop_rot(0.0)): self.assertAlmostEqual(a, b, places=4)

    def test_the_hand_holds_the_grip(self):
        for t in [k / 30.0 for k in range(C.PICK_FRAMES)]:
            g = C.grip_of(C.pick_loc(t), C.pick_rot(t))
            for a, b in zip(g, C.key_value(C.PICK_KEYS, 1, t)): self.assertAlmostEqual(a, b, places=4)

    def test_smooth_between_frames(self):
        for fn in (C.pick_loc, C.drop_loc):
            prev = fn(0.0)
            for k in range(1, 400):
                p = fn(k / 300.0)
                self.assertLess(R.size(C.vsub(p, prev)), 4.0, (fn.__name__, k))          # < 12 m/s anywhere
                prev = p

    def test_alpha_reaches_the_hand_at_the_grab(self):
        self.assertEqual(C.pick_alpha(0.0), 0.0); self.assertEqual(C.pick_alpha(C.GRAB_T), 1.0); self.assertEqual(C.pick_alpha(1.0), 1.0)


class FastTest(unittest.TestCase):
    def test_pushing_on_builds_speed_to_the_top(self):
        for fps in FPS:
            st = S.Board((0.0, 0.0, 0.0)); S.run(st, S.flat(40000.0), 4.0, fps, thr=1.0)
            v4 = st.speed
            self.assertTrue(R.CRUISE < v4 < R.CRUISE + 2.1 * (R.PUSH_SLOW - R.ROLL_DEC) + R.PUSH_ACC / 30.0, (fps, v4))   # cruise at 2 s, slowly on ...
            S.run(st, S.flat(40000.0), 9.0, fps, thr=1.0)
            self.assertTrue(R.PUSH_TOP - 5.0 <= st.speed <= R.PUSH_TOP + R.PUSH_SLOW * R.DT_MAX, (fps, st.speed))   # ... the top later
            self.assertFalse(st.air)

    def test_time_to_the_top_is_frame_rate_free(self):
        times = []
        for fps in FPS:
            st = S.Board((0.0, 0.0, 0.0), speed=R.CRUISE); dt = 1.0 / fps; t = 0.0
            while st.speed < R.PUSH_TOP - 1.0 and t < 30.0: S.tick(st, S.flat(40000.0), dt, thr=1.0); t += dt
            times.append(t)
        self.assertTrue(4.0 < min(times) and max(times) < 7.0, times)          # the user's window: a further 4-7 s
        self.assertLess(max(times) - min(times), 0.1, times)

    def test_halfpipe_at_cruise(self):
        for fps in FPS:                                  # 10 m/s climbs about 4.7 m of Dead Ollie's 5.5 m: up the wall and back, no air
            st = S.Board((0.0, 0.0, 0.0), speed=R.CRUISE)
            top, air_h, flew = S.run(st, S.halfpipe(), 3.5, fps)
            self.assertFalse(flew, fps)
            self.assertTrue(420.0 <= top <= R.CRUISE ** 2 / (2 * R.G), (fps, top))
            self.assertLess(st.speed, -300.0, fps); self.assertEqual((st.bad, st.crash), (0, 0), fps)

    def test_halfpipe_at_the_top_speed(self):
        peaks = []
        for fps in FPS:                                  # 18 m/s: out over the coping (about 11 m of vert air), back onto the transition
            st = S.Board((0.0, 0.0, 0.0), speed=R.PUSH_TOP); landed, vert, peak = None, False, 0.0
            for _ in range(int(6.0 * fps)):
                was = st.air; S.tick(st, S.halfpipe(), 1.0 / fps); vert = vert or st.vert
                if st.air: peak = max(peak, st.peak)
                if was and not st.air and landed is None: landed = st.pos[0]
            self.assertTrue(vert, fps); self.assertIsNotNone(landed, fps); self.assertLess(landed, 900.0, fps)
            self.assertEqual((st.bad, st.crash), (0, 0), fps); peaks.append(peak)
        self.assertLess(max(peaks) - min(peaks), 15.0, peaks)
        self.assertLess(max(peaks), R.PUSH_TOP ** 2 / (2 * R.G), peaks)                  # no energy gained

    def test_ollie_at_the_top_speed(self):
        for fps in FPS:
            st, h, _, _, crash = jump(fps, speed=R.PUSH_TOP)
            self.assertEqual((crash, st.bad), (0, 0), fps)
            self.assertTrue(R.OLLIE_MAX - 8.0 < h <= R.OLLIE_MAX + 0.5, (fps, h))

    def test_ledge_grind_at_the_top_speed(self):
        for fps in FPS:
            st = S.Board((-500.0, -25.0, 0.0), speed=R.PUSH_TOP)
            drive(st, LEDGE, fps, 6.0, lambda t, st: ollie_onto(t, st, rmb_from=0.5), until=lambda st: st.leave and not st.air)
            self.assertEqual((st.grinds, st.leave, st.crash, st.bad), (1, 1, 0, 0), fps)

    def test_dead_ollies_banks(self):
        """Banks of 3, 5 and 7 m (transition radius 2.5 x height up to 35 deg, then straight to the lip): from the top speed every lip is
        reached (it flies off it), from cruise the 3 m one, the 5 m one not quite (the play test: 9 m/s barely got up a ramp)."""
        for h in (300.0, 500.0, 700.0):
            for v in (R.CRUISE, R.PUSH_TOP):
                for fps in FPS:
                    st = S.Board((-1000.0, 0.0, 0.0), speed=v)
                    top, air_h, flew = S.run(st, bank(h), 3.0, fps)
                    self.assertEqual((st.bad, st.crash), (0, 0), (h, v, fps))
                    if v == R.PUSH_TOP or h == 300.0: self.assertTrue(flew and top >= h - 15.0, (h, v, fps, top))
                    else: self.assertTrue(not flew and top < h, (h, v, fps, top))

    def test_wall_at_the_top_speed_is_a_hard_fall(self):
        for fps in FPS:
            st = S.Board((-200.0, 0.0, 0.0), speed=R.PUSH_TOP); kinds = []
            for _ in range(int(fps)): S.tick(st, S.wall(), 1.0 / fps); kinds.append(st.crash)
            self.assertEqual(max(kinds), 2, fps); self.assertLess(st.pos[0], 0.0, fps)


if __name__ == "__main__":
    unittest.main()
