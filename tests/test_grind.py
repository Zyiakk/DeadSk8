"""Stage 4: the grind and balance kernel (scripts/deadsk8/ride.py) and the simulation of Ride Tick's grind steps (tests/sim_ride.py)
on synthetic edges of Dead Ollie's sizes: a 50 cm ledge, a 24 degree handrail (radius 3 cm), a halfpipe deck with its coping pipe
(radius 6 cm, 4 cm proud), a 15 cm curb, a smooth 5 m hump (no edge). Each scenario at 30, 60 and 144 fps."""
import math, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_ride as S
from deadsk8 import ride as R

FPS = (30.0, 60.0, 144.0)
LEDGE = S.World3D(boxes=[((0.0, 0.0, -10.0), (1200.0, 100.0, 50.0))])
RAIL_TOP0, RAIL_SLOPE = 250.0, math.tan(math.radians(24.0))
RAIL = S.World3D(rods=[((0.0, 0.0, RAIL_TOP0 - 3.0), (450.0, 0.0, RAIL_TOP0 - 3.0 - 450.0 * RAIL_SLOPE), 3.0)])
COPING = S.World3D(boxes=[((-500.0, -1000.0, -10.0), (0.0, 1000.0, 300.0))], rods=[((-6.0, -1000.0, 298.0), (-6.0, 1000.0, 298.0), 6.0)])
CURB = S.World3D(boxes=[((-1000.0, 0.0, -10.0), (1000.0, 100.0, 15.0))])
HUMP = S.World3D(rods=[((0.0, -1000.0, -450.0), (0.0, 1000.0, -450.0), 500.0)])


def drive(st, world, fps, secs, keys, until=None):
    """Read Input + Ride Tick per frame; keys(t, st) -> the keys held (read_input's arguments). Returns the time when until(st) held."""
    dt = 1.0 / fps
    for k in range(int(round(secs * fps))):
        t = k * dt
        thr, brk = S.read_input(st, dt, **keys(t, st))
        S.tick(st, world, dt, thr, brk)
        if until and until(st): return t + dt
    return None


def hold_balance(st):
    """The autopilot's way to keep the balance: push against the side it is on."""
    return {"a": 1.0} if st.bal > 0.03 else ({"d": 1.0} if st.bal < -0.03 else {})


def ollie_onto(t, st, rmb_from=0.55, spin=None):
    """Charge 0.5 s, pop, hold the grind key from rmb_from; spin = (from, to): D held in the air then."""
    k = {}
    if t < 0.5: k["space"] = True
    if t >= rmb_from: k["rmb"] = True
    if spin and spin[0] <= t < spin[1]: k["d"] = 1.0
    if st.grind: k.update(hold_balance(st))
    return k


class KernelTest(unittest.TestCase):
    def test_probe_grid_covers_every_edge_within_the_radius(self):
        ax = R.normal((0.6, 0.8, 0.0)); c = (0.0, 0.0, 0.0)
        pts = [R.probe_at(i, c, ax) for i in range(R.PROBE_N ** 2)]
        self.assertLessEqual(R.PROBE_STEP, R.PROBE_R)
        for deg in range(0, 180, 7):                                   # an edge line at any angle and offset inside the grid
            n = (math.cos(math.radians(deg)), math.sin(math.radians(deg)), 0.0)
            for off in (-20.0, -7.0, 0.0, 13.0, 21.0):
                d = [R.dot(p, n) - off for p in pts]
                self.assertTrue(any(0.0 < x <= R.PROBE_R for x in d), (deg, off))
        self.assertAlmostEqual(pts[12][2], R.PROBE_UP)

    def test_crease_against_slope(self):
        at = (0.0, 10.0, 80.0); imp = (0.0, 0.0, 50.0)
        self.assertTrue(R.crease(imp, True, 0.0, True, (0.0, -1.0, 50.0), (0.0, 0.0, 1.0), at))      # a ledge: the ground 50 cm down
        self.assertTrue(R.crease(imp, False, 0.0, True, (0.0, -1.0, 50.0), (0.0, 0.0, 1.0), at))     # nothing below: a rail / drop
        n = R.normal((0.0, -0.5, 1.0)); z_line = 50.0 - (n[1] * 11.0) / n[2]                         # a 26 deg slope going on
        self.assertFalse(R.crease(imp, True, z_line, True, (0.0, -1.0, 50.0), n, at))
        self.assertFalse(R.crease(imp, True, 0.0, True, (0.0, -1.0, 50.0), R.normal((0.0, 1.0, 0.4)), at))   # no standable top

    def test_edge_dir_keeps_the_slope_and_the_travel(self):
        e_true = R.normal((1.0, 0.0, -0.45))
        nt = R.normal(R.cross(e_true, (0.0, 1.0, 0.0)))                # the hubba's top
        if nt[2] < 0: nt = R.vmul(nt, -1.0)
        n = R.normal(R.vadd(R.vmul(nt, 0.6), (0.0, -0.8, 0.0)))
        n = R.normal(R.vsub(n, R.vmul(e_true, R.dot(n, e_true))))
        e = R.edge_dir(nt, n, (-400.0, 0.0, 100.0))
        self.assertGreater(abs(R.dot(e, e_true)), 0.999); self.assertLess(e[0], 0.0)

    def test_kind_heading_and_seat(self):
        e = (1.0, 0.0, 0.0)
        self.assertEqual(R.grind_kind(R.normal((1.0, 0.95, 0.0)), e), R.FIFTY)
        self.assertEqual(R.grind_kind(R.normal((1.0, 1.05, 0.0)), e), R.SLIDE)
        up = R.grind_up(e)
        self.assertEqual(R.grind_fwd(R.FIFTY, (-0.9, 0.3, 0.0), e, up), (-1.0, 0.0, 0.0))
        self.assertAlmostEqual(R.dot(R.grind_fwd(R.SLIDE, (0.3, 0.9, 0.0), e, up), (0.0, 1.0, 0.0)), 1.0)
        self.assertEqual(R.grind_loc((0.0, 0.0, 50.0), up, R.FIFTY, False), (0.0, 0.0, 50.0))
        self.assertAlmostEqual(R.grind_loc((0.0, 0.0, 50.0), up, R.SLIDE, True)[2], 50.0 - R.DECK_BOT_Z)
        self.assertEqual(R.grind_hold(R.SLIDE, False, (0.0, 1.0, 0.0), (0.0, -1.0, 0.0)), R.HOLD_SLIDE_NOSE)
        self.assertEqual(R.grind_hold(R.SLIDE, True, (0.0, 1.0, 0.0), (0.0, -1.0, 0.0)), R.HOLD_NONE)
        self.assertEqual(R.grind_sign((0.0, 1.0, 0.0), e), 1.0); self.assertEqual(R.grind_sign((-1.0, 0.0, 0.0), e), -1.0)

    def test_tipped_models_rest_on_their_pivots(self):
        for hold, wheel in ((R.HOLD_MANUAL, -1.0), (R.HOLD_NOSE, 1.0)):
            ax = R.rot_axes(R.hold_rot(hold, False)); loc = R.hold_loc(hold)
            p = (wheel * R._M.TRUCK_X * 100.0, 0.0, 0.0)
            q = R.vadd(loc, R.vadd(R.vmul(ax[0], p[0]), R.vmul(ax[2], p[2])))
            self.assertTrue(all(abs(a - b) < 1e-6 for a, b in zip(p, q)), (hold, q))
            other = R.vadd(loc, R.vmul(ax[0], -p[0]))
            self.assertGreater(other[2], 5.0)                          # the other wheels lift
        ax = R.rot_axes(R.hold_rot(R.HOLD_SLIDE_NOSE, False)); loc = R.hold_loc(R.HOLD_SLIDE_NOSE)
        nose_wheel = R.vadd(loc, R.vmul(ax[0], R._M.TRUCK_X * 100.0))
        self.assertAlmostEqual(nose_wheel[2], R.DECK_BOT_Z, places=6)  # the nose wheels on the top (level with the edge)

    def test_balance_is_frame_rate_free(self):
        out = []
        for fps in FPS:
            b, t = R.BAL_START, 0.0
            while abs(b) < 1.0:
                b = R.balance(b, t, 0.0, 1.0 / fps, False); t += 1.0 / fps
            out.append(t)
        self.assertLess(max(out) - min(out), 1.0 / 30.0 + 1e-9, out)
        self.assertTrue(1.6 < out[-1] < 2.3, out)
        self.assertLess(R.balance(0.5, 0.0, -1.0, 0.1, False), 0.5)     # A pushes back
        self.assertGreater(R.balance(-0.01, 0.0, 0.0, 0.1, True), -0.01 - 0.1)


class LedgeTest(unittest.TestCase):
    def start(self):
        return S.Board((-300.0, -25.0, 0.0), speed=600.0)

    def test_fifty_fifty_after_an_ollie_runs_to_the_end_and_lands(self):
        for fps in FPS:
            st = self.start(); seen = set()
            drive(st, LEDGE, fps, 6.0, lambda t, st: ollie_onto(t, st, rmb_from=0.5),
                  until=lambda st: seen.add((st.grind, st.grind_thin, round(st.pos[1]), round(st.pos[2]))) or (st.leave and not st.air))
            self.assertEqual(st.grinds, 1, fps)
            self.assertIn((R.FIFTY, False, 0, 50), seen, fps)
            self.assertEqual(st.leave, 1, fps); self.assertEqual(st.crash, 0, fps); self.assertEqual(st.bad, 0, fps)
            self.assertFalse(st.air, fps); self.assertGreater(st.pos[0], 1200.0, fps); self.assertAlmostEqual(st.pos[2], 0.0, places=2)
            self.assertGreater(st.speed, 300.0, fps)

    def test_boardslide_after_a_quarter_spin(self):
        for fps in FPS:
            st = self.start(); seen = []
            drive(st, LEDGE, fps, 6.0, lambda t, st: ollie_onto(t, st, rmb_from=0.78, spin=(0.53, 0.755)),
                  until=lambda st: seen.append((st.grind, st.hold, round(st.pos[2], 1))) or (st.leave and not st.air))
            kinds = {(g, h) for g, h, _ in seen if g}
            self.assertEqual(kinds, {(R.SLIDE, R.HOLD_SLIDE_NOSE)}, fps)
            self.assertIn(round(50.0 - R.DECK_BOT_Z, 1), {z for g, _, z in seen if g}, fps)
            self.assertEqual(st.crash, 0, fps); self.assertEqual(st.bad, 0, fps)       # left facing the travel: a clean landing

    def test_balance_out_is_a_crash(self):
        times = []
        for fps in FPS:
            st = self.start(); crashes = []
            keys = lambda t, st: {k: v for k, v in ollie_onto(t, st, rmb_from=0.5).items() if k not in ("a", "d")}
            drive(st, LEDGE, fps, 4.0, keys, until=lambda st: crashes.append(st.crash) or st.crash > 0)
            self.assertEqual(st.leave, 2, fps); self.assertGreaterEqual(max(crashes), 1, fps)
            times.append(st.last_grind)
        self.assertLess(max(times) - min(times), 0.06, times)

    def test_space_pops_off_and_the_held_key_does_not_snap_again(self):
        for fps in FPS:
            st = self.start(); log = []

            def keys(t, st):
                k = ollie_onto(t, st, rmb_from=0.5)
                if 1.0 <= t < 1.2: k["space"] = True                    # charge on the edge, release: ollie off
                return k
            drive(st, LEDGE, fps, 2.0, keys, until=lambda st: log.append((st.grind, st.air, st.vel[2])) and False)
            self.assertEqual(st.leave, 3, fps); self.assertEqual(st.grinds, 1, fps)      # the key was held all along: no second snap
            ups = [vz for g, a, vz in log if a]
            self.assertGreater(max(ups), 200.0, fps)

    def test_a_fresh_press_snaps_again(self):
        st = self.start()

        def keys(t, st):
            k = ollie_onto(t, st, rmb_from=0.5)
            if 1.0 <= t < 1.2: k["space"] = True
            if 1.2 <= t < 1.25: k.pop("rmb", None)                    # let go once in the air, press again
            return k
        drive(st, LEDGE, 60.0, 2.5, keys)
        self.assertEqual(st.grinds, 2)


class RailTest(unittest.TestCase):
    def test_handrail_fifty_fifty_follows_the_slope(self):
        for fps in FPS:
            st = S.Board((20.0, -4.0, 262.0), speed=0.0); st.air = True; st.vel = (450.0, 0.0, -50.0); st.popped = True
            slopes = []
            drive(st, RAIL, fps, 3.0, lambda t, st: dict(rmb=True, **hold_balance(st)),
                  until=lambda st: slopes.append((st.grind, st.grind_e[2], st.grind_thin, st.speed)) and False)
            on = [s for s in slopes if s[0]]
            self.assertTrue(on, fps); self.assertTrue(all(s[2] for s in on), fps)                     # a rail: thin
            self.assertAlmostEqual(on[len(on) // 2][1], -math.sin(math.radians(24.0)), delta=0.01, msg=fps)   # mid-rail (the last tick
            # touches the end cap); since line D it snaps at the rail's top end instead of half way down
            self.assertGreater(on[-1][3], on[0][3], fps)                                            # downhill: faster
            self.assertEqual(st.leave, 1, fps)

    def test_uphill_too_slow_stalls_and_drops_off(self):
        for fps in FPS:
            x0 = 430.0; top = RAIL_TOP0 - x0 * RAIL_SLOPE
            st = S.Board((x0, -3.0, top + 12.0), fwd=(-1.0, 0.0, 0.0), speed=0.0); st.air = True; st.vel = (-250.0, 0.0, -30.0); st.popped = True
            drive(st, RAIL, fps, 3.0, lambda t, st: dict(rmb=True, **hold_balance(st)), until=lambda st: st.leave > 0)
            self.assertEqual((st.grinds, st.leave), (1, 4), fps)
            self.assertTrue(st.air, fps)


class TopSpeedEntryTest(unittest.TestCase):
    """A rail or ledge reached at its end, at cruise and at the top speed (10 and 18 m/s): line D (DS_GoesOn) skips the end's corner,
    the grind runs to the far end. Before, the corner's contact gave a direction up to 60 deg off, the follow sphere lost it at once and
    the board flew off deflected."""
    RAIL25 = S.World3D(rods=[((0.0, 0.0, 47.0), (2500.0, 0.0, 47.0), 3.0)])
    LEDGE25 = S.World3D(boxes=[((0.0, 0.0, -10.0), (2500.0, 100.0, 50.0))])

    def test_grinds_from_the_end_to_the_end(self):
        for world in (self.RAIL25, self.LEDGE25):
            for v in (R.CRUISE, R.PUSH_TOP):
                for fps in FPS:
                    for y0 in (-4.0, -20.0, 15.0):
                        st = S.Board((-v * 0.15, y0, 69.0)); st.air = True; st.vel = (v, 0.0, 0.0); st.popped = True; xs = []
                        drive(st, world, fps, 2500.0 / v + 0.2, lambda t, st: dict(rmb=True, **hold_balance(st)),
                              until=lambda st: xs.append(st.grind_i[0]) if st.grind else None)
                        self.assertEqual((st.grinds, st.crash, st.bad), (1, 0, 0), (v, fps, y0))
                        self.assertLess(xs[0], 40.0, (v, fps, y0)); self.assertGreater(xs[-1], 2300.0, (v, fps, y0))

    def test_corner_is_no_edge(self):
        e, h = R.normal((0.8, -0.6, 0.0)), R.normal((-0.6, -0.8, 0.0))                # a ledge's corner: the direction 37 deg off
        self.assertFalse(R.goes_on(True, 0.0, (0.0, 0.0, 50.0), e))                   # line D finds the ground beside the ledge
        self.assertTrue(R.goes_on(True, 50.0, (0.0, 0.0, 50.0), (1.0, 0.0, 0.0)))
        e = R.normal((1.0, 0.0, -0.4))                                                   # a handrail: the line ahead hits lower
        self.assertTrue(R.goes_on(True, 50.0 + e[2] * R.EDGE_AHEAD, (0.0, 0.0, 50.0), e))
        self.assertFalse(R.goes_on(False, 50.0, (0.0, 0.0, 50.0), (1.0, 0.0, 0.0)))


class CopingTest(unittest.TestCase):
    def test_from_vert_air_along_the_coping(self):
        for fps in FPS:
            st = S.Board((5.0, 0.0, 296.0), fwd=R.normal((0.0, 0.9, 0.44)), up=(1.0, 0.0, 0.0), speed=0.0)
            st.air = True; st.vert = True; st.lip = (1.0, 0.0, 0.0); st.vel = (-20.0, 300.0, 150.0); st.popped = True
            got = []
            drive(st, COPING, fps, 0.5, lambda t, st: dict(rmb=True, **hold_balance(st)),
                  until=lambda st: got.append((st.grind, st.grind_thin, st.pos[2], st.up[2])) and False)
            on = [g for g in got if g[0]]
            self.assertTrue(on, fps)
            self.assertEqual(on[0][0], R.FIFTY, fps); self.assertFalse(on[0][1], fps)
            self.assertAlmostEqual(on[-1][2], 304.0, delta=0.5, msg=fps); self.assertAlmostEqual(on[-1][3], 1.0, places=3)


class CurbAndManualTest(unittest.TestCase):
    def test_press_beside_a_curb_grinds_it(self):
        for fps in FPS:
            st = S.Board((-300.0, -20.0, 0.0), speed=500.0)
            drive(st, CURB, fps, 1.0, lambda t, st: dict(rmb=t >= 0.2, **hold_balance(st)))
            self.assertEqual(st.grinds, 1, fps); self.assertEqual(st.manuals, 0, fps)
            self.assertAlmostEqual(st.pos[2], 15.0, delta=0.5, msg=fps)

    def test_press_on_open_ground_is_a_manual_until_pressed_again(self):
        for fps in FPS:
            st = S.Board((0.0, 0.0, 0.0), speed=500.0)
            drive(st, S.World3D(), fps, 0.5, lambda t, st: dict(rmb=t < 0.1, **hold_balance(st)))
            self.assertEqual((st.hold, st.manuals, st.grinds), (R.HOLD_MANUAL, 1, 0), fps)
            drive(st, S.World3D(), fps, 0.2, lambda t, st: dict(rmb=t >= 0.1, **hold_balance(st)))
            self.assertEqual(st.hold, R.HOLD_NONE, fps)
            st2 = S.Board((0.0, 0.0, 0.0), speed=500.0)
            drive(st2, S.World3D(), fps, 0.2, lambda t, st: dict(rmb=t < 0.1, w=1.0))
            self.assertEqual(st2.hold, R.HOLD_NOSE, fps)
            self.assertLess(st2.speed, 500.0 + R.PUSH_ACC / fps, fps)          # W pushed only in the tick of the press

    def test_manual_balance_out_is_a_crash_at_the_same_time(self):
        times = []
        for fps in FPS:
            st = S.Board((0.0, 0.0, 0.0), speed=500.0)
            t = drive(st, S.World3D(), fps, 5.0, lambda t, st: dict(rmb=t < 0.1), until=lambda st: st.crash > 0)
            self.assertIsNotNone(t, fps); self.assertEqual(st.hold, R.HOLD_NONE); times.append(t)
        self.assertLess(max(times) - min(times), 0.06, times)

    def test_a_smooth_hump_is_no_edge(self):
        for fps in FPS:
            st = S.Board((-150.0, 0.0, 75.0), speed=0.0); st.air = True; st.vel = (500.0, 0.0, 0.0); st.popped = True
            drive(st, HUMP, fps, 0.8, lambda t, st: {"rmb": True}, until=lambda st: not st.air)
            self.assertEqual(st.grinds, 0, fps)


if __name__ == "__main__":
    unittest.main()
