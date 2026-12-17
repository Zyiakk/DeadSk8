import math, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_ride as S
from deadsk8 import ride as R

FPS = (30.0, 60.0, 144.0)


class FlatTest(unittest.TestCase):
    def test_push_reaches_cruise(self):
        """The user's decision after the Dead Ollie play test: W held on the flat, 10 m/s in 2 s, then 18 m/s within a further 4-7 s."""
        world = S.flat(40000.0); t10, t18 = [], []
        for fps in FPS:
            st = S.Board((-15000.0, 0.0, 0.0)); dt = 1.0 / fps; t = 0.0; a = b = None
            while b is None and t < 20.0:
                S.tick(st, world, dt, thr=1.0); t += dt
                if a is None and st.speed >= 1000.0: a = t
                if st.speed >= 1800.0 - 1.0: b = t
            self.assertFalse(st.air); self.assertAlmostEqual(st.pos[2], 0.0, places=3)
            t10.append(a); t18.append(b - a)
        self.assertTrue(all(1.9 <= t <= 2.1 for t in t10), t10)
        self.assertTrue(all(4.0 <= t <= 7.0 for t in t18), t18)
        tot = [a + b for a, b in zip(t10, t18)]                                     # about 7.5 s to the top
        self.assertLess(max(t10) - min(t10), 0.05, t10); self.assertLess(max(tot) - min(tot), 0.1, tot)
        self.assertEqual((R.CRUISE, R.PUSH_TOP), (1000.0, 1800.0))

    def test_coasting_slows_slowly(self):
        world = S.flat(40000.0)
        for fps in FPS:
            st = S.Board((0.0, 0.0, 0.0), speed=600.0); S.run(st, world, 10.0, fps)
            self.assertAlmostEqual(st.speed, 600.0 - 10.0 * R.ROLL_DEC, delta=3.0, msg=f"fps={fps} speed={st.speed}")

    def test_brake_stops(self):
        world = S.flat()
        for fps in FPS:
            st = S.Board((0.0, 0.0, 0.0), speed=600.0); S.run(st, world, 1.3, fps, brk=1.0)
            self.assertEqual(st.speed, 0.0, f"fps={fps} speed={st.speed}")

    def test_wall_stops_without_passing(self):
        world = S.wall()
        for fps in FPS:
            st = S.Board((-200.0, 0.0, 0.0), speed=300.0); S.run(st, world, 2.0, fps)
            self.assertEqual(st.speed, 0.0, f"fps={fps} speed={st.speed}")
            self.assertGreaterEqual(st.walls, 1, f"fps={fps}")
            self.assertLess(st.pos[0], 0.0, f"fps={fps} x={st.pos[0]}")


class CrashTest(unittest.TestCase):
    def test_wall_crash_by_speed(self):
        world = S.wall()
        for fps in FPS:
            for speed, want in ((200.0, 0), (400.0, 1), (900.0, 2)):
                st = S.Board((-100.0, 0.0, 0.0), speed=speed); kinds = []
                for _ in range(int(fps)):
                    S.tick(st, world, 1.0 / fps); kinds.append(st.crash)
                self.assertEqual(max(kinds), want, (fps, speed))

    def test_unridden_board_rolls_down_and_stops_on_the_flat(self):
        world = S.halfpipe()
        for fps in FPS:
            a = 0.6
            st = S.Board((400.0 + 500.0 * math.sin(a), 0.0, 500.0 * (1.0 - math.cos(a))), fwd=(math.cos(a), 0.0, math.sin(a)),
                         up=(-math.sin(a), 0.0, math.cos(a)))
            S.run(st, world, 60.0, fps)
            self.assertLess(abs(st.speed), 60.0, fps)           # rolling resistance takes it out (pumps between the walls, losing)
            self.assertLess(st.pos[2], 60.0, fps)


class HalfpipeTest(unittest.TestCase):
    def test_rolls_up_and_back(self):
        world = S.halfpipe()
        for fps in FPS:
            st = S.Board((0.0, 0.0, 0.0), speed=600.0)
            top, air_h, flew = S.run(st, world, 3.0, fps)
            self.assertFalse(flew, f"fps={fps}")
            self.assertTrue(150.0 <= top <= 600.0 ** 2 / (2 * R.G), f"fps={fps} top={top}")   # v^2 / 2g minus rolling resistance
            self.assertLess(st.speed, 0.0, f"fps={fps} speed={st.speed}")                      # on its way back

    def test_downhill_gains_speed(self):
        a = math.acos(0.4)                                                     # 300 cm up the right transition
        pos = (400.0 + 500.0 * math.sin(a), 0.0, 500.0 * (1.0 - math.cos(a)))
        world = S.halfpipe()
        for fps in FPS:
            st = S.Board(pos, fwd=(math.cos(a), 0.0, math.sin(a)), up=(-math.sin(a), 0.0, math.cos(a)))
            for _ in range(int(10 * fps)):
                S.tick(st, world, 1.0 / fps)
                if st.pos[2] < 1.0: break
            self.assertTrue(700.0 <= -st.speed <= math.sqrt(2 * R.G * 300.0), f"fps={fps} speed={st.speed}")   # minus rolling resistance

    def test_vert_air_and_back_into_the_pipe(self):
        heights = []
        for fps in FPS:
            st = S.Board((0.0, 0.0, 0.0), speed=1150.0)
            vert, landed_x, st_peak = False, None, 0.0
            top, air_h, flew = 0.0, 0.0, False
            for _ in range(int(4.0 * fps)):
                was_air = st.air
                S.tick(st, S.halfpipe(), 1.0 / fps)
                if st.air: flew = True; vert = vert or st.vert; air_h = max(air_h, st.peak - st.launch); st_peak = max(st_peak, st.peak)
                if was_air and not st.air and landed_x is None: landed_x = st.pos[0]
            self.assertTrue(flew and vert, fps)
            self.assertTrue(60.0 < air_h < 170.0, (fps, air_h))
            self.assertEqual(st.bad, 0, fps)
            self.assertIsNotNone(landed_x); self.assertLess(landed_x, 900.0)  # back on the transition, not on the deck (x >= 900)
            heights.append(st_peak)
        self.assertLess(max(heights) - min(heights), 8.0, heights)          # the same top at 30, 60 and 144 fps
        self.assertLess(max(heights), 550.0 + 494.0 ** 2 / (2 * R.G))       # no energy gained: v at the coping is at most 494 cm/s


def jump(fps, hold=R.CHARGE_FULL + 0.05, speed=500.0, world=None, pos=(0.0, 0.0, 0.0), fwd=(1.0, 0.0, 0.0), up=(0.0, 0.0, 1.0),
         lmb=None, keys=None, steer=None, ground_keys=None):
    """Space held for `hold` s from the start, released; in the air: the trick key from lmb = (from, to) s after the take-off with
    `keys` held then, A/D from steer = (key, from, to); ground_keys held from the start until the landing. Runs until the landing
    (or 3 s): (board, height over the take-off, the take-off's velocity, the take-off's up, max crash kind of the landing tick)."""
    st = S.Board(pos, fwd, up, speed); world = world or S.flat(); dt = 1.0 / fps
    t, t_air, v0, up0, crash = 0.0, None, None, None, 0
    for _ in range(int(3.0 * fps)):
        k = dict(ground_keys or {})
        on = lambda span: t_air is not None and span[0] <= t - t_air < span[1]
        press = lmb is not None and on(lmb)
        if press: k.update(keys or {})
        if steer is not None and on(steer[1:]): k[steer[0]] = 1.0
        thr, brk = S.read_input(st, dt, space=t < hold, lmb=press, **k)
        was = st.air
        S.tick(st, world, dt, thr, brk)
        if st.air and not was: t_air, v0, up0 = t, st.vel, st.up
        t += dt
        if was and not st.air: crash = st.crash; break
    return st, st.peak - st.launch, v0, up0, crash


class OllieTest(unittest.TestCase):
    def test_full_charge_reaches_the_height(self):
        for fps in FPS:
            st, h, v0, _, crash = jump(fps)
            self.assertTrue(R.OLLIE_MAX - 8.0 < h <= R.OLLIE_MAX + 0.5, (fps, h))       # Euler loses up to v dt / 2
            self.assertEqual((crash, st.bad, st.air), (0, 0, False), fps)
            self.assertEqual(st.land_kind, 1, fps); self.assertAlmostEqual(st.speed, 500.0, delta=30.0)

    def test_a_tap_jumps_low(self):
        for fps in FPS:
            st, h, _, _, crash = jump(fps, hold=0.5 / fps)
            self.assertTrue(R.OLLIE_MIN - 8.0 < h < R.OLLIE_MIN + 3.0, (fps, h)); self.assertEqual(crash, 0)

    def test_charging_stops_pushing(self):
        st = S.Board((0.0, 0.0, 0.0), speed=300.0)
        thr, brk = S.read_input(st, 1 / 60.0, space=True, w=1.0, s=1.0)
        self.assertEqual((thr, brk), (0.0, 0.0)); self.assertGreater(st.charge, 0.0)

    def test_pop_from_a_ramp_goes_along_its_up(self):
        a = math.radians(20.0); n = (-math.sin(a), 0.0, math.cos(a)); f = (math.cos(a), 0.0, math.sin(a))
        world = [(-5000.0 * math.cos(a), -5000.0 * math.sin(a)), (5000.0 * math.cos(a), 5000.0 * math.sin(a))]
        for fps in FPS:
            st, h, v0, up0, crash = jump(fps, speed=300.0, world=world, fwd=f, up=n)
            g = (0.0, 0.0, -R.G / fps)                                   # the take-off tick's air step
            self.assertAlmostEqual(R.dot(R.vsub(v0, g), up0), R.ollie_v(R.CHARGE_FULL), delta=1.0, msg=fps)
            self.assertEqual((crash, st.bad), (0, 0), fps)


class TrickSimTest(unittest.TestCase):
    def test_flips_and_shove_it_land_after_a_full_pop(self):
        for fps in FPS:
            for keys, kind in (({"a": 1.0}, R.KICKFLIP), ({"d": 1.0}, R.HEELFLIP), ({"s": 1.0}, R.SHOVE_IT), ({}, R.KICKFLIP)):
                st, h, _, _, crash = jump(fps, lmb=(0.0, 0.05), keys=keys)
                self.assertEqual((st.tricks, crash, st.bad), (1, 0, 0), (fps, kind))
                self.assertTrue(R.dot(st.fwd, (1.0, 0.0, 0.0)) > 0.99, (fps, kind, st.fwd))    # the trick's key does not spin
                self.assertEqual(st.deck_flip, kind == R.SHOVE_IT, (fps, kind))

    def test_a_flip_not_done_at_the_landing_is_a_crash(self):
        for fps in FPS:
            st, h, _, _, crash = jump(fps, hold=0.1, lmb=(0.0, 0.05), keys={"a": 1.0})
            self.assertEqual(st.bad, 1, fps); self.assertGreaterEqual(crash, 1, fps)

    def test_grab_held_into_the_landing_is_a_crash(self):
        for fps in FPS:
            st, h, _, _, crash = jump(fps, lmb=(0.0, 2.0), keys={"w": 1.0})
            self.assertEqual((st.tricks, st.bad), (1, 1), fps)
            st, h, _, _, crash = jump(fps, lmb=(0.0, 0.25), keys={"w": 1.0})
            self.assertEqual((st.tricks, st.bad, crash), (1, 0, 0), fps)

    def test_trick_key_on_the_ground_does_nothing(self):
        st = S.Board((0.0, 0.0, 0.0), speed=300.0)
        S.read_input(st, 1 / 60.0, lmb=True, a=1.0); self.assertEqual(st.trick_q, 0)


class SpinSimTest(unittest.TestCase):
    def test_half_turn_lands_fakie(self):
        for fps in FPS:
            st, h, _, _, crash = jump(fps, steer=("d", 0.05, 0.05 + 180.0 / R.SPIN_RATE))
            self.assertEqual((crash, st.bad), (0, 0), fps)
            self.assertLess(st.speed, -400.0, fps)                       # rolls on backwards
            self.assertLess(R.dot(st.fwd, (1.0, 0.0, 0.0)), -0.95, fps)

    def test_quarter_turn_crashes(self):
        for fps in FPS:
            st, h, _, _, crash = jump(fps, steer=("a", 0.05, 0.05 + 90.0 / R.SPIN_RATE))
            self.assertEqual(st.bad, 1, fps); self.assertGreaterEqual(crash, 1, fps)

    def test_a_key_held_from_the_ground_does_not_spin(self):
        for fps in FPS:
            st, h, _, _, crash = jump(fps, ground_keys={"d": 1.0})
            self.assertEqual((crash, st.bad), (0, 0), fps)


class HardLandingTest(unittest.TestCase):
    def test_by_the_speed_into_the_ground(self):
        for fps in FPS:
            for z, want in ((300.0, 2), (100.0, 1)):
                st = S.Board((0.0, 0.0, z), speed=0.0); st.air = True; st.vel = (300.0, 0.0, 0.0); st.air_t = 0.0; st.pop_t = R.POP_T
                for _ in range(int(2 * fps)):
                    S.tick(st, S.flat(), 1.0 / fps)
                    if not st.air: break
                self.assertEqual((st.land_kind, st.crash), (want, 0), (fps, z))


if __name__ == "__main__":
    unittest.main()
