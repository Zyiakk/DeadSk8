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
         lmb=None, keys=None, steer=None, ground_keys=None, can_fall=True, q=None, shift=None, watch=None):
    """Space held for `hold` s from the start, released; in the air: the trick key from lmb = (from, to) s after the take-off with
    `keys` held then, A/D from steer = (key, from, to); ground_keys held from the start until the landing. Runs until the landing
    (or 3 s): (board, height over the take-off, the take-off's velocity, the take-off's up, max crash kind of the landing tick)."""
    st = S.Board(pos, fwd, up, speed, can_fall=can_fall); world = world or S.flat(); dt = 1.0 / fps
    t, t_air, v0, up0, crash = 0.0, None, None, None, 0
    for _ in range(int(3.0 * fps)):
        k = dict(ground_keys or {})
        on = lambda span: t_air is not None and span[0] <= t - t_air < span[1]
        press = lmb is not None and on(lmb)
        if press: k.update(keys or {})
        if steer is not None and on(steer[1:]): k[steer[0]] = 1.0
        if q is not None and on(q): k["q"] = True                       # 0.2.0: the Christ Air's key from q = (from, to) s
        if shift is not None and on(shift): k["shift"] = True
        thr, brk = S.read_input(st, dt, space=t < hold, lmb=press, **k)
        was = st.air
        S.tick(st, world, dt, thr, brk)
        if watch is not None: watch.append((st.trick, st.trick_t, st.trick_q))      # the trick after each tick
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
                # 2026-12-18: the trick's direction key spins while held (0.05 s: 20 deg, within LAND_YAW)
                spun = R.SPIN_RATE * 0.05 if keys.get("a") or keys.get("d") else 0.0
                self.assertGreater(R.dot(st.fwd, (1.0, 0.0, 0.0)), math.cos(math.radians(spun + 3.0)), (fps, kind, st.fwd))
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


class ChristSimTest(unittest.TestCase):
    """0.2.0: the Christ Air on its own key, held like the grab."""
    def test_a_short_christ_air_lands_after_a_full_pop(self):
        for fps in FPS:
            st, h, _, _, crash = jump(fps, q=(0.0, 0.05))
            self.assertEqual((st.tricks, crash, st.bad, st.trick), (1, 0, 0, 0), fps)

    def test_christ_air_held_into_the_landing_is_a_crash(self):
        for fps in FPS:
            st, h, _, _, crash = jump(fps, q=(0.0, 2.0))
            self.assertEqual((st.tricks, st.bad), (1, 1), fps); self.assertGreaterEqual(crash, 1, fps)

    def test_without_can_fall_the_board_comes_back_instead(self):
        for fps in FPS:
            st, h, _, _, crash = jump(fps, q=(0.0, 2.0), can_fall=False)
            self.assertEqual((st.tricks, crash, st.raw_crash, st.trick, st.trick_t), (1, 0, 1, 0, 0.0), fps)
            self.assertFalse(st.air, fps)

    def test_it_holds_while_the_key_is_held(self):
        for fps in FPS:
            seen = []; jump(fps, q=(0.0, 2.0), watch=seen)
            held = [tt for k, tt, _ in seen if k == R.CHRIST]
            self.assertGreater(len(held), 5, fps)
            self.assertAlmostEqual(max(held), R.CHRIST_IN, msg=fps)            # stops at the held middle ...
            self.assertGreater(sum(1 for tt in held if abs(tt - R.CHRIST_IN) < 1e-9), 3, fps)   # ... and stays there

    def test_starts_with_air_control_held_and_the_spin_stays_free(self):
        for fps in FPS:
            st, h, _, _, crash = jump(fps, q=(0.0, 0.05), shift=(0.0, 0.05))
            self.assertEqual(st.tricks, 1, fps)
            st, h, _, _, crash = jump(fps, q=(0.0, 0.05), steer=("d", 0.0, 180.0 / R.SPIN_RATE))
            self.assertEqual((st.tricks, crash, st.bad), (1, 0, 0), fps)
            self.assertLess(R.dot(st.fwd, (1.0, 0.0, 0.0)), -0.95, fps)          # spun round with D during the Christ Air

    def test_not_during_a_flip_nor_on_the_ground(self):
        for fps in FPS:
            seen = []; st, h, _, _, crash = jump(fps, lmb=(0.0, 0.05), keys={"a": 1.0}, q=(0.25, 0.3), watch=seen)
            self.assertEqual(st.tricks, 1, fps)
            self.assertFalse(any(k == R.CHRIST or kq == R.CHRIST for k, _, kq in seen), fps)
        st = S.Board((0.0, 0.0, 0.0), speed=300.0)
        S.read_input(st, 1 / 60.0, q=True); self.assertEqual(st.trick_q, 0)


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

    def test_a_key_held_into_an_ollie_spins_at_once(self):
        """2026-12-18 (play test, Ben): D held from the ground into the ollie spins from the take-off, without letting go first."""
        for fps in FPS:
            st = S.Board((0.0, 0.0, 0.0), speed=500.0); st.in_steer = 1.0
            S._take_off(st, (500.0, 0.0, 300.0), True)
            self.assertEqual((st.spin_lock, st.in_spin), (False, 1.0), fps)

    def test_a_key_held_over_a_roll_off_does_not_spin(self):
        """A take-off without a pop (rolled off an edge or a lip) still locks the spin until A and D are let go."""
        st = S.Board((0.0, 0.0, 0.0), speed=500.0); st.in_steer = 1.0
        S._take_off(st, (500.0, 0.0, 0.0), False)
        self.assertEqual((st.spin_lock, st.in_spin), (True, 0.0))
        st.air = True; S.read_input(st, 1 / 60.0, d=1.0); self.assertEqual(st.in_spin, 0.0)
        S.read_input(st, 1 / 60.0); S.read_input(st, 1 / 60.0, d=1.0); self.assertEqual(st.in_spin, 1.0)

    def test_the_spin_goes_on_through_a_kickflip(self):
        """2026-12-18 (play test, Ben): A held for the kickflip and on spins on, a 180 lands (fakie) without letting go."""
        for fps in FPS:
            st, h, _, _, crash = jump(fps, lmb=(0.05, 0.1), keys={"a": 1.0}, steer=("a", 0.05, 0.05 + 180.0 / R.SPIN_RATE))
            self.assertEqual((st.tricks, crash, st.bad), (1, 0, 0), fps)
            self.assertLess(R.dot(st.fwd, (1.0, 0.0, 0.0)), -0.9, (fps, st.fwd))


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


class TurnMulTest(unittest.TestCase):
    """0.2.0 Task 3: the Turning slider (TurnMul) scales the carving turn rate only: twice the rate, half the circle."""
    def _radius(self, fps, mul=None):
        st = S.Board((0.0, 0.0, 0.0), speed=1000.0) if mul is None else S.Board((0.0, 0.0, 0.0), speed=1000.0, turn_mul=mul)
        world = S.World3D(); dt = 1.0 / fps; ang = dist = 0.0; f0 = st.fwd
        for _ in range(int(round(0.5 * fps))):
            f0 = st.fwd; p0 = st.pos
            S.tick(st, world, dt, thr=1.0, steer=1.0)
            ang += math.acos(max(-1.0, min(1.0, R.dot(f0, st.fwd)))); dist += R.size(R.vsub(st.pos, p0))
        self.assertFalse(st.air); self.assertEqual(st.crash, 0)
        return dist / ang, st

    def test_twice_the_turning_half_the_circle(self):
        for fps in FPS:
            r1, _ = self._radius(fps, 1.0); r2, _ = self._radius(fps, 2.0)
            self.assertAlmostEqual(r2 / r1, 0.5, delta=0.01, msg=(fps, r1, r2))

    def test_one_is_the_old_turning(self):
        for fps in FPS:
            r0, a = self._radius(fps); r1, b = self._radius(fps, 1.0)
            self.assertEqual((a.pos, a.fwd, a.speed), (b.pos, b.fwd, b.speed), fps)
            self.assertEqual(S.Board((0.0, 0.0, 0.0)).turn_mul, 1.0)

    def test_not_the_spin_nor_the_balance(self):
        for fps in FPS:
            a, _, _, _, ca = jump(fps, steer=("d", 0.05, 0.05 + 180.0 / R.SPIN_RATE))
            st = S.Board((0.0, 0.0, 0.0), speed=500.0, turn_mul=2.0); world = S.flat(); dt = 1.0 / fps
            # the same jump with Turning 200 %: the half turn in the air is still a half turn (lands fakie, no crash)
            t, t_air = 0.0, None
            for _ in range(int(3.0 * fps)):
                k = {"d": 1.0} if t_air is not None and 0.05 <= t - t_air < 0.05 + 180.0 / R.SPIN_RATE else {}
                thr, brk = S.read_input(st, dt, space=t < R.CHARGE_FULL + 0.05, **k); was = st.air
                S.tick(st, world, dt, thr, brk)
                if st.air and not was: t_air = t
                t += dt
                if was and not st.air: break
            self.assertEqual((st.crash, st.bad), (0, 0), fps); self.assertAlmostEqual(R.dot(st.fwd, a.fwd), 1.0, places=6)
            # a manual: A/D are its balance, never a turn
            m = S.Board((0.0, 0.0, 0.0), speed=500.0, turn_mul=2.0); S.start_manual(m); f0 = m.fwd
            S.tick(m, S.flat(), dt, steer=1.0); self.assertEqual(m.fwd, f0, fps)


class NoFallTest(unittest.TestCase):
    """0.2.0 Task 4: Can fall off unticked (CanFall false, the player's board): no crash throws her off; a wall stops the board, a bad
    landing lands, a steep face glances the board off (as a follower's), a trick open at the landing ends."""
    def test_wall_at_15_ms_stops_her_on_the_board(self):
        world = S.wall()
        for fps in FPS:
            for cf in (True, False):
                st = S.Board((-300.0, 0.0, 0.0), speed=1500.0, can_fall=cf); kinds = []
                for _ in range(int(fps)):
                    S.tick(st, world, 1.0 / fps); kinds.append(st.crash)
                self.assertGreaterEqual(st.walls, 1, (fps, cf)); self.assertEqual(st.speed, 0.0, (fps, cf)); self.assertLess(st.pos[0], 0.0)
                if cf: self.assertEqual(max(kinds), 2, fps)
                else: self.assertEqual((max(kinds), st.raw_crash >= 1), (0, True), fps)

    def test_open_flip_at_the_landing_ends_without_a_fall(self):
        for fps in FPS:
            st, _, _, _, crash = jump(fps, hold=0.1, lmb=(0.0, 0.05), keys={"a": 1.0}, can_fall=False)
            self.assertFalse(st.air, fps); self.assertEqual((st.bad, crash, st.trick, st.trick_q), (1, 0, 0, 0), fps)
            self.assertGreaterEqual(st.raw_crash, 1, fps); self.assertFalse(st.popped)

    def test_quarter_turn_lands_without_a_fall(self):
        for fps in FPS:
            st, _, _, _, crash = jump(fps, steer=("a", 0.05, 0.05 + 90.0 / R.SPIN_RATE), can_fall=False)
            self.assertFalse(st.air, fps); self.assertEqual((st.bad, crash), (1, 0), fps); self.assertGreaterEqual(st.raw_crash, 1, fps)

    def test_flight_into_a_steep_face_glances_off(self):
        world = S.wall(300.0)
        for fps in FPS:
            st = S.Board((-150.0, 0.0, 100.0), speed=0.0, can_fall=False); st.air = True; st.vel = (800.0, 0.0, 200.0); kinds = []
            for _ in range(int(2.0 * fps)):
                S.tick(st, world, 1.0 / fps); kinds.append(st.crash)
                if not st.air: break
            self.assertEqual(max(kinds), 0, fps); self.assertGreaterEqual(st.glances, 1, fps)
            self.assertFalse(st.air, fps); self.assertLess(st.pos[0], 0.0, fps)

    def test_a_loose_board_still_falls_by_physics(self):
        """CanFall is about her: a board nobody rides keeps DS_LieKind (lying upside down) whatever the setting."""
        world = S.flat()
        for fps in FPS:
            st = S.Board((0.0, 0.0, 50.0), up=(0.0, 0.0, -1.0), can_fall=False); st.loose = True; st.air = True; st.vel = (100.0, 0.0, -100.0)
            for _ in range(int(fps)):
                S.tick(st, world, 1.0 / fps)
                if not st.air: break
            self.assertEqual((st.air, st.lie, st.resting), (False, R.LIE_FLIP, True), fps)


class NoFallLandTest(unittest.TestCase):
    """0.2.0 Task 4 fix (coordinator, spec: "schiefe Landungen richten sich aus, steile Flächen im Flug prallen ab"): with CanFall false a
    badly tilted board lands on any landable surface (up = its normal, she rides on); only faces steeper than WALL_COS glance."""
    def _drop(self, fps, roll_deg, can_fall):
        a = math.radians(roll_deg)
        st = S.Board((0.0, 0.0, 60.0), up=(0.0, -math.sin(a), math.cos(a)), can_fall=can_fall); st.air = True; st.vel = (600.0, 0.0, -100.0)
        for i in range(int(2.0 * fps)):
            S.tick(st, S.World3D(), 1.0 / fps)
            if st.crash or not st.air: return st, i
        return st, None

    def test_tilted_board_lands_upright(self):
        for fps in FPS:
            for roll in (50.0, 150.0):                                           # tilted, upside down
                c, ic = self._drop(fps, roll, True); n, i_n = self._drop(fps, roll, False)
                self.assertGreater(c.crash, 0, (fps, roll)); self.assertEqual(i_n, ic, (fps, roll))
                self.assertEqual((n.air, n.crash, n.loose, n.resting, n.lie), (False, 0, False, False, R.LIE_WHEELS), (fps, roll))
                self.assertAlmostEqual(R.dot(n.up, (0.0, 0.0, 1.0)), 1.0, places=6); self.assertGreater(n.speed, 500.0)
                self.assertGreaterEqual(n.raw_crash, 1)
                S.run(n, S.World3D(), 1.0, fps); self.assertFalse(n.air); self.assertAlmostEqual(n.pos[2], 0.0, places=3)

    def test_fast_flight_into_a_vertical_wall_still_glances(self):
        world = S.wall(400.0)
        for fps in FPS:
            st = S.Board((-150.0, 0.0, 100.0), can_fall=False); st.air = True; st.vel = (1500.0, 0.0, 200.0); kinds = []
            for _ in range(int(2.0 * fps)):
                S.tick(st, world, 1.0 / fps); kinds.append(st.crash)
                if not st.air: break
            self.assertEqual(max(kinds), 0, fps); self.assertGreaterEqual(st.glances, 1, fps); self.assertLess(st.pos[0], 0.0, fps)

    def test_vert_air_still_lands_in_the_pipe(self):
        for fps in FPS:
            st = S.Board((0.0, 0.0, 0.0), speed=1150.0, can_fall=False); vert = False; landed = None
            for _ in range(int(4.0 * fps)):
                was = st.air; S.tick(st, S.halfpipe(), 1.0 / fps); vert = vert or st.vert
                if was and not st.air and landed is None: landed = st.pos[0]
            self.assertTrue(vert, fps); self.assertEqual((st.bad, st.glances), (0, 0), fps); self.assertLess(landed, 900.0)


class TopSpeedSimTest(unittest.TestCase):
    """2026-12-19: on the flat with W held she settles at the slider's top speed, at 30, 60 and 144 fps."""
    def test_flat_top(self):
        for top in (600.0, 1200.0, 2500.0):
            for fps in (30, 60, 144):
                st = S.Board((0.0, 0.0, 0.0), top=top); dt = 1.0 / fps
                for _ in range(int(25 * fps)): S.tick(st, S.flat(80000.0), dt, thr=1.0)
                self.assertTrue(top - 20.0 <= st.speed <= top + 5.0, (top, fps, st.speed))
