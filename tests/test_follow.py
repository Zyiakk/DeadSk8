"""Stage 6: the autopilot of a follower's board (tests/sim_ride.py auto_step = BP_DS_Board's Auto Step) at 30, 60 and 144 fps: the place
in the formation on the flat (straight and in a curve), a target that stands, around a wall, catching up (far, stuck), ollies over low
obstacles, tricks off a kicker, a grind on a ledge it jumps onto, the halfpipe; a follower never falls (the crash kinds it would have
had are counted in raw_crash: none on the way, at most a wall it ran into)."""
import itertools, math, os, random, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_ride as S
from deadsk8 import ride as R

FPS = (30.0, 60.0, 144.0)
OFF = (-300.0, 300.0, 0.0)            # AltUI's first wedge place at Spacing 3 m (vehicles.wedge_offset(0, 300))


def seq(*v):
    it = itertools.cycle(v); return lambda: next(it)


def line(v, x0=300.0, turn=0.0, t0=0.0):
    """A target riding along x at v cm/s, from t0 on in a circle of turn deg/s (to the right)."""
    def f(t):
        if turn == 0.0 or t < t0: return ((x0 + v * t, 0.0, 0.0), 0.0)
        w = math.radians(turn); a = w * (t - t0); r = v / w
        return ((x0 + v * t0 + r * math.sin(a), r * (1.0 - math.cos(a)), 0.0), math.degrees(a))
    return f


class FormationTest(unittest.TestCase):
    def test_holds_its_place_straight_and_in_a_curve(self):
        for fps in FPS:
            st = S.Board((-500.0, 300.0, 0.0))
            d = S.follow(st, S.World3D(), 40.0, fps, line(600.0, 0.0, 20.0, 15.0), random.Random(1).random)
            self.assertLess(max(d[int(9 * fps):int(15 * fps)]), 120.0, fps)          # straight, settled (120 since AP_POS_GAIN 0.6)
            self.assertLess(max(d[int(20 * fps):]), 300.0, fps)                      # 20 deg/s curve (r 17 m); 300 since AP_POS_GAIN 0.6

            self.assertEqual((st.raw_crash, st.catches), (0, 0), fps)

    def test_keeps_up_with_her_push_to_the_top_speed(self):
        """Jodi pushes from standstill to 18 m/s (W held) and then turns: the follower pushes as she does and holds its place within
        about 4.5 m (her push is its own: it cannot gain on her at the top speed), never falls, never needs to catch up."""
        for fps in FPS:
            for steer in (0.0, 0.3):
                j = S.Board((300.0, 0.0, 0.0)); path = []
                for i in range(int(16.0 * fps)):
                    S.tick(j, S.World3D(), 1.0 / fps, thr=1.0, steer=steer if i >= 10.0 * fps else 0.0)
                    path.append((j.pos, math.degrees(math.atan2(j.fwd[1], j.fwd[0]))))
                st = S.Board((0.0, 300.0, 0.0))
                d = S.follow(st, S.World3D(), 16.0, fps, lambda t: path[min(int(round(t * fps)), len(path) - 1)], random.Random(1).random)
                self.assertGreater(j.speed, R.PUSH_TOP - 30.0, (fps, steer))
                self.assertLess(max(d), 550.0, (fps, steer)); self.assertGreater(st.speed, R.PUSH_TOP - 30.0, (fps, steer))
                self.assertEqual((st.catches, st.raw_crash, st.walls), (0, 0, 0), (fps, steer))

    def test_stops_at_the_place_of_a_target_that_stands(self):
        for fps in FPS:
            st = S.Board((-1500.0, 800.0, 0.0))
            d = S.follow(st, S.World3D(), 20.0, fps, lambda t: ((0.0, 0.0, 0.0), 0.0), random.Random(2).random)
            self.assertLess(d[-1], R.AP_NEAR, fps); self.assertLess(abs(st.speed), 1.0, fps)
            self.assertEqual((st.raw_crash, st.catches), (0, 0), fps)

    def test_place_is_turned_by_the_course(self):
        d = R.ap_tdir((0.0, 600.0, 0.0), 0.0)
        g = R.ap_goal((100.0, 0.0, 0.0), d, d, OFF)                                        # moving +y: behind is -y, right is -x
        self.assertAlmostEqual(g[0], 100.0 - 300.0, places=3); self.assertAlmostEqual(g[1], -300.0, places=3)
        d = R.ap_tdir((0.0, 0.0, 0.0), 90.0)
        g = R.ap_goal((0.0, 0.0, 0.0), d, d, OFF)                                          # standing: by its yaw
        self.assertAlmostEqual(g[0], -300.0, places=3); self.assertAlmostEqual(g[1], -300.0, places=3)


class ObstacleTest(unittest.TestCase):
    def test_goes_around_a_wall(self):
        world = S.World3D(boxes=[((900.0, -300.0, -10.0), (1000.0, 500.0, 200.0))])
        for fps in FPS:
            st = S.Board((0.0, 300.0, 0.0), speed=400.0)
            d = S.follow(st, world, 25.0, fps, lambda t: ((min(300.0 + 600.0 * t, 6000.0), 0.0, 0.0), 0.0), random.Random(3).random)
            self.assertEqual((st.raw_crash, st.catches, st.walls), (0, 0, 0), fps)
            self.assertLess(d[-1], 100.0, fps); self.assertGreater(st.pos[0], 1000.0, fps)

    def test_jumps_low_obstacles(self):
        for fps in FPS:
            for h in (20.0, 35.0, 44.0):
                world = S.World3D(boxes=[((1500.0, -300.0, -10.0), (1700.0, 600.0, h))])
                st = S.Board((0.0, 300.0, 0.0), speed=600.0)
                S.follow(st, world, 8.0, fps, line(600.0), seq(0.9, 0.9, 0.9))
                self.assertEqual((st.pops, st.raw_crash, st.walls, st.bad, st.catches), (1, 0, 0, 0, 0), (fps, h))
                self.assertGreater(st.pos[0], 4000.0, (fps, h))

    def test_tricks_off_a_kicker_and_lands_clean(self):
        a = math.radians(25.0); hgt = 70.0; ln = hgt / math.tan(a)
        kicker = [(-5000.0, 0.0), (1000.0, 0.0), (1000.0 + ln, hgt), (1000.0 + ln + 1.0, 0.0), (9000.0, 0.0)]
        for fps in FPS:
            for r2, kind in ((0.1, R.KICKFLIP), (0.3, R.HEELFLIP), (0.6, R.SHOVE_IT), (0.9, R.GRAB)):
                st = S.Board((0.0, 0.0, 0.0), speed=650.0); seen = []
                S.follow(st, kicker, 5.0, fps, line(650.0), seq(0.1, r2), on_tick=lambda t, st: seen.append(st.trick))
                self.assertEqual((st.tricks, st.bad, st.raw_crash), (1, 0, 0), (fps, kind))
                self.assertIn(kind, seen, (fps, kind)); self.assertEqual(st.deck_flip, kind == R.SHOVE_IT, (fps, kind))
            st = S.Board((0.0, 0.0, 0.0), speed=650.0)                                # 70 %: no trick
            S.follow(st, kicker, 5.0, fps, line(650.0), seq(0.31, 0.5))
            self.assertEqual((st.tricks, st.bad, st.raw_crash), (0, 0, 0), fps)

    def test_grinds_a_ledge_it_jumps_onto(self):
        c, s = math.cos(math.radians(30.0)), math.sin(math.radians(30.0))
        world = S.World3D(boxes=[((-2000.0, 600.0, -10.0), (6000.0, 4000.0, 40.0))])   # a wide ledge 40 cm high, its edge 30 deg across the way
        tg = lambda t: ((300.0 * c + 650.0 * t * c, 300.0 * s + 650.0 * t * s, 0.0), 30.0)
        for fps in FPS:
            st = S.Board((0.0, 0.0, 0.0), fwd=(c, s, 0.0), speed=650.0)
            S.follow(st, world, 6.0, fps, tg, seq(0.1, 0.5), offset=(-300.0, 0.0, 0.0))
            self.assertEqual(st.pops, 1, fps); self.assertGreaterEqual(st.grinds, 1, fps)
            self.assertEqual((st.bad, st.raw_crash, st.catches, st.walls), (0, 0, 0, 0), fps)
            st = S.Board((0.0, 0.0, 0.0), fwd=(c, s, 0.0), speed=650.0)               # 80 %: no grind
            S.follow(st, world, 6.0, fps, tg, seq(0.9, 0.95), offset=(-300.0, 0.0, 0.0))
            self.assertEqual((st.pops, st.grinds, st.raw_crash, st.walls), (1, 0, 0, 0), fps)


class CatchUpTest(unittest.TestCase):
    def test_far_away_jumps_to_its_place_unseen(self):
        for fps in FPS:
            st = S.Board((0.0, 0.0, 0.0))
            d = S.follow(st, S.World3D(), 3.0, fps, lambda t: ((6000.0 + 600.0 * t, 0.0, 0.0), 0.0), random.Random(4).random)
            self.assertEqual(st.catches, 1, fps); self.assertLess(d[-1], 1000.0, fps)

    def test_seen_it_waits_before_it_jumps(self):
        for fps in FPS:
            st = S.Board((0.0, 0.0, 0.0)); n = []
            S.follow(st, S.World3D(), 6.0, fps, lambda t: ((8000.0, 0.0, 0.0), 0.0), random.Random(4).random, seen=True,
                     on_tick=lambda t, st: n.append((t, st.catches)))
            first = [t for t, c in n if c > 0][0]
            self.assertAlmostEqual(first, R.AP_SEEN_WAIT, delta=0.1, msg=fps)

    def test_stuck_behind_a_wall_catches_up(self):
        world = S.World3D(boxes=[((900.0, -5000.0, -10.0), (1000.0, 5000.0, 200.0))])   # no way round
        for fps in FPS:
            st = S.Board((0.0, 300.0, 0.0), speed=300.0)
            S.follow(st, world, 15.0, fps, lambda t: ((3000.0, 0.0, 0.0), 0.0), random.Random(5).random)
            self.assertGreaterEqual(st.catches, 1, fps); self.assertGreater(st.pos[0], 1000.0, fps)


class HalfpipeTest(unittest.TestCase):
    def test_drops_in_and_settles_at_its_place(self):
        world = S.halfpipe()
        for fps in FPS:
            a = 0.9
            st = S.Board((400.0 + 500.0 * math.sin(a), 0.0, 500.0 * (1.0 - math.cos(a))), fwd=(-math.cos(a), 0.0, -math.sin(a)),
                         up=(-math.sin(a), 0.0, math.cos(a)))
            d = S.follow(st, world, 40.0, fps, lambda t: ((300.0, 0.0, 0.0), 0.0), random.Random(9).random, offset=(-300.0, 0.0, 0.0))
            self.assertEqual((st.raw_crash, st.catches), (0, 0), fps)
            self.assertLess(d[-1], R.AP_NEAR, fps); self.assertLess(abs(st.speed), 50.0, fps)

    def test_rides_the_transitions_behind_a_target_that_swings(self):
        world = S.halfpipe()
        def tg(t):
            return ((350.0 * math.sin(t * 0.8), 0.0, 0.0), 0.0 if math.cos(t * 0.8) >= 0.0 else 180.0)
        for fps in FPS:
            st = S.Board((0.0, 0.0, 0.0))
            d = S.follow(st, world, 60.0, fps, tg, random.Random(8).random)
            self.assertEqual((st.raw_crash, st.catches, st.bad), (0, 0, 0), fps)
            self.assertLess(max(d), 1000.0, fps)


class SideHeldTest(unittest.TestCase):
    """Stage 7 (open point of ds-test-6): a target swinging in the halfpipe reverses its course every few seconds; the place keeps its
    side (it used to flip across the pipe with every reversal, the follower rocked). The target here is a riderless board dropped in
    from the wall (real swings up both transitions); its yaw stands across the board as a rider's does."""

    def run_pipe(self, fps):
        world = S.halfpipe(); a = 1.2
        tg = S.Board((400.0 + 500.0 * math.sin(a), 0.0, 500.0 * (1.0 - math.cos(a))), fwd=(-math.cos(a), 0.0, -math.sin(a)),
                     up=(-math.sin(a), 0.0, math.cos(a)))
        st = S.Board((0.0, 300.0, 0.0)); st.escort = True; st.offset = OFF; rng = random.Random(8).random
        side, dist, turns, last = [], [], 0, None
        for i in range(int(25.0 * fps)):
            dt = 1.0 / fps
            S.tick(tg, world, dt, 0.0, 0.0, 0.0)
            yaw = math.degrees(math.atan2(tg.fwd[1], tg.fwd[0])) - 90.0
            thr, brk, steer = S.auto_step(st, world, tg.pos, yaw, dt, rng)
            S.tick(st, world, dt, thr, brk, steer)
            way = 1 if tg.speed * tg.fwd[0] > 0.0 else -1
            turns += last is not None and way != last; last = way
            if i >= 3.0 * fps: side.append(st.goal[1]); dist.append(R.size((st.goal[0] - st.pos[0], st.goal[1] - st.pos[1], 0.0)))
        return st, side, dist, turns

    def test_halfpipe_swings_keep_the_side(self):
        for fps in FPS:
            st, side, dist, turns = self.run_pipe(fps)
            self.assertGreaterEqual(turns, 6, fps)                                   # it really swings
            self.assertTrue(all(y < -299.0 for y in side) or all(y > 299.0 for y in side), (fps, min(side), max(side)))
            self.assertLess(max(dist), 1300.0, fps)   # 2026-12-18: 700 before; riding as high as the target (DS_ApTS) it lags its place by a wall at times
            self.assertEqual((st.raw_crash, st.catches, st.bad), (0, 0, 0), fps)

    def test_a_u_turn_for_good_turns_the_side_after_the_flip_time(self):
        def tg(t):
            return ((600.0 * t, 0.0, 0.0), 0.0) if t < 5.0 else ((3000.0 - 600.0 * (t - 5.0), 0.0, 0.0), 180.0)
        for fps in FPS:
            st = S.Board((-300.0, 300.0, 0.0), speed=600.0); n = []
            S.follow(st, S.World3D(), 15.0, fps, tg, random.Random(6).random, on_tick=lambda t, st: n.append((t, st.goal[1])))
            before = [y for t, y in n if 3.0 < t < 5.0]; held = [y for t, y in n if 6.0 < t < 5.0 + R.AP_FLIP_T]
            after = [y for t, y in n if t > 7.0 + R.AP_FLIP_T]
            self.assertTrue(all(y > 299.0 for y in before + held), fps)               # right of +x, kept through the reversal
            self.assertTrue(all(y < -299.0 for y in after), fps)                      # then right of -x
            self.assertEqual((st.raw_crash, st.bad), (0, 0), fps)

    def test_brief_slow_moment_keeps_the_course(self):
        d = R.ap_course((1.0, 0.0, 0.0), (20.0, 0.0, 0.0), 90.0, 0.5)
        self.assertEqual(d, (1.0, 0.0, 0.0))
        d = R.ap_course((1.0, 0.0, 0.0), (20.0, 0.0, 0.0), 90.0, R.AP_SLOW_T + 0.1)
        self.assertAlmostEqual(d[1], 1.0, places=6)

    def test_no_brake_on_a_steep_wall(self):
        self.assertEqual(R.ap_brk(500.0, 0.0, (0.0, 0.0, 1.0)), 1.0)
        self.assertEqual(R.ap_brk(500.0, 0.0, R.normal((-1.0, 0.0, 0.5))), 0.0)


class NeverFallsTest(unittest.TestCase):
    def test_a_flight_into_a_wall_glances_off(self):
        world = S.World3D(boxes=[((300.0, -500.0, -10.0), (400.0, 500.0, 300.0))])
        for fps in FPS:
            st = S.Board((0.0, 0.0, 150.0)); st.escort = True
            S._take_off(st, (500.0, 0.0, 200.0), False)
            for _ in range(int(2 * fps)): S.tick(st, world, 1.0 / fps)
            self.assertGreaterEqual(st.glances, 1, fps); self.assertFalse(st.air, fps); self.assertEqual(st.raw_crash, 0, fps)
            self.assertLess(abs(st.up[2] - 1.0), 1e-6, fps)               # landed on the ground, not on the wall

    def test_balance_held_on_a_grind(self):
        b = 0.08
        for t in range(int(6.0 * 60)):
            b = R.balance(b, t / 60.0, R.ap_bal_steer(b), 1.0 / 60.0, False)
        self.assertLess(abs(b), 0.5)                     # 6 s: longer than any autopilot grind (AP_GRIND_MIN + AP_GRIND_SPAN)
        self.assertLess(R.AP_GRIND_MIN + R.AP_GRIND_SPAN, 6.0)


class HalfpipeHeightTest(unittest.TestCase):
    """2026-12-18 (play test): Jodi pushes in the halfpipe and airs out of it; the follower used to want only her flat speed (small on
    the walls), stopped pushing and stayed below 2 m without an air. Now it wants her energy as a height (DS_ApTH, DS_ApTS)."""

    def test_rides_up_and_airs_as_she_does(self):
        world = S.halfpipe()
        for fps in FPS:
            dt = 1.0 / fps; j = S.Board((0.0, 0.0, 0.0)); st = S.Board((0.0, 300.0, 0.0)); st.escort = True; st.offset = OFF
            rng = random.Random(1).random; jz = fz = 0.0; airs = 0; was = False
            for i in range(int(40.0 * fps)):
                S.tick(j, world, dt, thr=1.0 if i < 30.0 * fps else 0.0)
                thr, brk, steer = S.auto_step(st, world, j.pos, math.degrees(math.atan2(j.fwd[1], j.fwd[0])), dt, rng)
                S.tick(st, world, dt, thr, brk, steer)
                if i > 10.0 * fps: jz = max(jz, j.pos[2]); fz = max(fz, st.pos[2])
                airs += st.air and st.vert and not was; was = st.air and st.vert
            self.assertGreater(jz, 700.0, fps)
            self.assertGreater(fz, 0.75 * jz, (fps, jz, fz)); self.assertGreaterEqual(airs, 2, fps)
            self.assertEqual(st.catches, 0, fps)

    def test_energy_speed(self):
        self.assertEqual(R.ap_ts(0.0, 0.0, (300.0, 400.0, 0.0)), 500.0)                         # on the flat: her speed
        self.assertAlmostEqual(R.ap_ts(500.0, 0.0, (0.0, 0.0, 0.0)), (2.0 * R.G * 500.0) ** 0.5)  # high on the wall, slow: her height
        self.assertEqual(R.ap_ts(0.0, 300.0, (0.0, 0.0, 0.0)), 0.0)                              # below the follower: nothing
        self.assertEqual(R.ap_th(0.0, (0.0, 0.0, 0.0), (5.0, 0.0, 40.0), 1.0 / 60.0, False), 40.0)


class TurningTest(unittest.TestCase):
    """2026-12-18 (ds-test-13 2.2): a follower's board takes Jodi's Turning above 100 % (BP_DS_Caller Escort Turn: TurnMul) and its
    autopilot divides by it (DS_ApSteer M): the tightest turn grows, a small angle turns as before."""

    def test_small_angle_turns_as_before_and_full_steer_grows(self):
        f, up = (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)
        for m in (1.0, 2.0, 3.0):
            small = R.ap_steer(f, up, (0.0, 0.0, 0.0), (500.0, 50.0, 0.0), m)
            self.assertAlmostEqual(small * m, R.ap_steer(f, up, (0.0, 0.0, 0.0), (500.0, 50.0, 0.0)), places=9)
            self.assertAlmostEqual(R.ap_steer(f, up, (0.0, 0.0, 0.0), (0.0, 500.0, 0.0), m) * m, m, places=9)

    def test_keeps_her_tight_circle(self):
        """Jodi at 600 cm/s in a 120 deg/s circle (only with Turning above 100 %): at 100 % it fell up to 8 m behind, with her
        multiplier it holds its place; a gentle curve is unchanged."""
        for fps in FPS:
            run = lambda m, turn, v: S.follow(S.Board((-500.0, 300.0, 0.0), turn_mul=m), S.World3D(), 30.0, fps,
                                              line(v, 0.0, turn, 8.0), random.Random(1).random)[int(14 * fps):]
            self.assertGreater(max(run(1.0, 120.0, 600.0)), 600.0, fps)
            self.assertLess(max(run(2.0, 120.0, 600.0)), 350.0, fps)
            self.assertEqual(run(1.0, 60.0, 900.0), run(3.0, 60.0, 900.0), fps)


if __name__ == "__main__":
    unittest.main()


KICKER40 = [(-6000.0, 0.0), (0.0, 0.0), (150.0, 150.0 * math.tan(math.radians(40.0))), (150.0, 0.0), (20000.0, 0.0)]   # 40 deg, 1.26 m
KICKER35 = [(-6000.0, 0.0), (0.0, 0.0), (180.0, 180.0 * math.tan(math.radians(35.0))), (180.0, 0.0), (20000.0, 0.0)]
BANK = [(-6000.0, 0.0), (0.0, 0.0), (300.0, 300.0 * math.tan(math.radians(30.0))), (900.0, 300.0 * math.tan(math.radians(30.0))),
        (900.0, 0.0), (20000.0, 0.0)]                                     # a 30 deg bank up to a 1.7 m deck that ends in a drop


class AirControlTest(unittest.TestCase):
    """Play test 3 (a tester's video): a follower flew off a ramp with the board tilted and landed on it badly, where a player's air
    control (Shift) would have saved the landing. The autopilot now tilts the board in the air towards the surface it will land on
    (DS_ApTiltP / DS_ApTiltR at TILT_RATE), so it lands clean."""
    def _run(self, world, fps, on=True):
        keep = (R.ap_tilt_p, R.ap_tilt_r)
        if not on: R.ap_tilt_p = R.ap_tilt_r = lambda *a: 0.0
        try:
            st = S.Board((-3000.0, 0.0, 0.0)); st.speed = 1000.0
            flights = []
            def watch(t, s):
                if s.air and not flights or (s.air and not watch.was): flights.append(0)
                watch.was = s.air
            watch.was = False
            S.follow(st, world, 6.0, fps, line(1000.0, -2700.0), lambda: 0.99, offset=(-300.0, 0.0, 0.0), on_tick=watch)
            return st, len(flights)
        finally:
            R.ap_tilt_p, R.ap_tilt_r = keep

    def test_kernel_turns_the_up_onto_the_surface(self):
        for f, u, n in (((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), R.normal((0.5, 0.0, 0.87))), ((0.0, 0.0, 1.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0)),
                        ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), ((1.0, 0.0, 0.0), R.normal((0.0, 0.01, -1.0)), (0.0, 0.0, 1.0))):
            for fps in FPS:
                ff, uu, dt = f, u, 1.0 / fps
                for _ in range(int(fps)):                                       # 180 deg at most: 1 s
                    p, r = R.ap_tilt_p(ff, uu, n, dt), R.ap_tilt_r(ff, uu, n, dt)
                    self.assertLessEqual(max(abs(p), abs(r)), 1.0)
                    ff, uu = R.tilt_fwd(ff, uu, p, r, dt), R.tilt_up(ff, uu, p, r, dt)
                self.assertGreater(R.dot(uu, n), math.cos(math.radians(0.5)), (f, u, n, fps))
        for n in ((0.0, -1.0, 0.0), R.normal((0.0, 0.87, 0.49))):              # a grazed face (a ledge's side) is no landing: level
            self.assertEqual(R.ap_tilt_r((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), n, 0.01), 0.0)
        self.assertLess(R.ap_tilt_r((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), R.normal((0.0, 0.86, 0.51)), 0.01), 0.0)
        self.assertEqual((R.ap_tilt_p((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 0.0, 1.0), 0.01),
                          R.ap_tilt_r((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 0.0, 1.0), 0.01)), (0.0, 0.0))

    def test_kickers_and_a_bank_land_clean(self):
        for name, world in (("kicker 40", KICKER40), ("kicker 35", KICKER35), ("bank", BANK)):
            for fps in FPS:
                st, flights = self._run(world, fps)
                self.assertGreater(flights, 0, (name, fps)); self.assertFalse(st.air, (name, fps))
                self.assertEqual((st.bad, st.raw_crash), (0, 0), (name, fps))
                self.assertEqual(st.lie, R.LIE_WHEELS, (name, fps)); self.assertGreater(st.up[2], 0.99, (name, fps))

    def test_without_it_the_40_deg_kicker_lands_badly(self):
        for fps in FPS:
            st, flights = self._run(KICKER40, fps, on=False)
            self.assertGreater(flights, 0, fps); self.assertGreater(st.bad + st.raw_crash, 0, fps)

    def test_halfpipe_air_unchanged(self):
        """A vert air (Vert lock) keeps what it did: no air control, back into the pipe."""
        st = S.Board((0.0, 0.0, 0.0)); st.escort = True; st.vert = True; st.air = True; st.vel = (0.0, 0.0, 500.0)
        st.fwd, st.up = (0.0, 0.0, 1.0), (-1.0, 0.0, 0.0)
        S.auto_step(st, S.World3D(), (0.0, 0.0, 0.0), 0.0, 1.0 / 60.0, lambda: 0.99)
        self.assertEqual((st.in_pitch, st.in_roll), (0.0, 0.0))
