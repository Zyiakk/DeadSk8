"""Play test Dead Ollie 2 (2026-12-15): a board nobody rides keeps to physics, mounting stands it upright, the grind goes round the
corners of the dead fountain's octagonal rim. Kernel (scripts/deadsk8/ride.py: grip, lie_kind, mount_up, on_edge, corner_ok) and the
simulation of Idle Tick / Ride Tick / Grind Step (tests/sim_ride.py), each scenario at 30, 60 and 144 fps.
The bug: she fell grinding the fountain's rim; the board flew into the rim's side wall, took the wall's normal as its up (every
landing did) and rolled on round the octagon standing on its edge; she could then get on it and ride the wall."""
import math, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_ride as S
from deadsk8 import ride as R, carry as C

FPS = (30.0, 60.0, 144.0)
WALL_2D = [(-2000.0, 0.0), (0.0, 0.0), (0.0, 300.0), (500.0, 300.0)]       # flat ground, a 3 m vertical wall at x = 0 (open side left)
RIM = S.octagon_rim()
FOUNTAIN = S.World3D(oboxes=RIM)
A_O = 320.0 * math.cos(math.pi / 8.0)                                       # the rim's outer apothem


def steep_on_ground(st):
    """Lying on (or rolling along) a surface with its up far from vertical: what must never happen to a loose board."""
    return (not st.air) and st.up[2] < 0.25


class KernelTest(unittest.TestCase):
    def test_grip_flat_wall_and_curves(self):
        up = (0.0, 0.0, 1.0); wall = (-1.0, 0.0, 0.0)
        self.assertAlmostEqual(R.grip(up, up, up, (1.0, 0.0, 0.0), 900.0), R.G)
        self.assertTrue(R.grips(up, up, up, (1.0, 0.0, 0.0), 0.0))
        self.assertFalse(R.grips(wall, wall, wall, (0.0, 1.0, 0.0), 900.0))      # along a straight vertical wall: nothing holds it
        tilt = lambda deg: (-math.sin(math.radians(deg)), 0.0, math.cos(math.radians(deg)))
        # a halfpipe's wall (radius 5 m): at the vertical part the curve holds a fast board, not a slow one
        k = R.WHEELBASE / 500.0
        n, nf, nb = tilt(88.0), tilt(88.0 + math.degrees(k) / 2.0), tilt(88.0 - math.degrees(k) / 2.0)
        self.assertTrue(R.grips(n, nf, nb, (0.0, 0.0, 1.0), 600.0))
        self.assertTrue(R.grips(n, nb, nf, (0.0, 0.0, -1.0), -600.0))           # turned round (nose down), rolling up: the same
        self.assertFalse(R.grips(n, nf, nb, (0.0, 0.0, 1.0), 150.0))
        # round the convex corner of a vertical octagon: it comes off
        self.assertFalse(R.grips((0.0, -1.0, 0.0), R.normal((0.4, -1.0, 0.0)), R.normal((-0.4, -1.0, 0.0)), (1.0, 0.0, 0.0), 400.0))

    def test_lie_kinds(self):
        n = (0.0, 0.0, 1.0)
        self.assertEqual(R.lie_kind(n, n), R.LIE_WHEELS)
        self.assertEqual(R.lie_kind((-1.0, 0.0, 0.0), n), R.LIE_TIP)              # on its edge: it tips onto its wheels
        self.assertEqual(R.lie_kind((0.0, 0.0, -1.0), n), R.LIE_FLIP)
        self.assertEqual(R.lie_kind(n, (-1.0, 0.0, 0.0)), R.LIE_GLANCE)           # flat into a wall: it glances off, never sticks
        self.assertEqual(R.lie_kind((-1.0, 0.0, 0.0), (-1.0, 0.0, 0.0)), R.LIE_WHEELS)   # a vert wall, wheels first (halfpipe)
        self.assertEqual(R.lie_up(R.LIE_FLIP, n), (-0.0, -0.0, -1.0))
        self.assertEqual(R.lie_loc(R.LIE_FLIP, (1.0, 2.0, 3.0), n), (1.0, 2.0, 3.0 + R.DECK_TOP))
        self.assertEqual(R.lie_speed(R.LIE_TIP, 400.0), 400.0 * R.TIP_KEEP)

    def test_mount_up(self):
        self.assertEqual(R.mount_up(True, R.normal((0.3, 0.0, 0.9))), R.normal((0.3, 0.0, 0.9)))
        self.assertEqual(R.mount_up(True, (-1.0, 0.0, 0.0)), (0.0, 0.0, 1.0))
        self.assertEqual(R.mount_up(False, (0.0, 0.0, 1.0)), (0.0, 0.0, 1.0))

    def test_on_edge_and_corner(self):
        e = (1.0, 0.0, 0.0)
        self.assertTrue(R.on_edge(R.normal((0.0, 0.25, 0.97)), e))              # the follow sphere 2.5 cm outside a corner
        self.assertFalse(R.on_edge((0.0, 0.0, 1.0), e))                          # resting on a flat top
        self.assertFalse(R.on_edge(R.normal((1.0, 0.0, 0.3)), e))                # an end cap
        self.assertTrue(R.corner_ok((0.0, 0.0, 0.0), e, (5.0, 3.0, 0.0), e))
        self.assertFalse(R.corner_ok((0.0, 0.0, 0.0), e, (-1.0, 9.0, 0.0), e))          # behind on the same line: no
        self.assertTrue(R.corner_ok((0.0, 0.0, 0.0), e, (-1.0, 9.0, 0.0), R.normal((1.0, 1.0, 0.0))))   # the corner itself
        self.assertFalse(R.corner_ok((0.0, 0.0, 0.0), e, (-6.0, 9.0, 0.0), R.normal((1.0, 1.0, 0.0))))


class LooseTest(unittest.TestCase):
    def test_on_a_vertical_wall_it_falls_and_lies_upright(self):
        """The video: the board on the wall, up square to it, rolling along it (2D: along y, which the profile ignores)."""
        for fps in FPS:
            st = S.Board((-0.5, 0.0, 120.0), fwd=(0.0, 1.0, 0.0), up=(-1.0, 0.0, 0.0), speed=400.0)
            steep = 0
            for _ in range(int(15 * fps)):
                S.idle(st, WALL_2D, 1.0 / fps); steep += steep_on_ground(st)
            self.assertLessEqual(steep, 0, fps)                                 # not one tick on the wall
            self.assertTrue(st.resting, fps); self.assertGreater(st.up[2], 0.999, fps)
            self.assertLess(abs(st.pos[2]), 0.5, fps); self.assertEqual(st.lie, R.LIE_TIP, fps)

    def test_flying_into_the_fountain_rim_it_glances_and_lands(self):
        """She fell on the rim; the board flew on into the rim's outer face, level: it glances off and comes down in front of it."""
        for fps in FPS:
            for yaw in (180.0, 157.5, 205.0):
                d = (math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0.0)
                st = S.Board((A_O + 60.0, 0.0, 30.0), fwd=d, up=(0.0, 0.0, 1.0))
                S._take_off(st, R.vmul(d, 500.0), False); st.loose = True
                steep = 0
                for _ in range(int(15 * fps)):
                    S.idle(st, FOUNTAIN, 1.0 / fps); steep += steep_on_ground(st)
                self.assertEqual(steep, 0, (fps, yaw))
                self.assertTrue(st.resting, (fps, yaw)); self.assertGreater(st.up[2], 0.999, (fps, yaw))
                self.assertLess(abs(st.pos[2]), 0.5, (fps, yaw)); self.assertGreater(math.hypot(st.pos[0], st.pos[1]), A_O - 1.0, (fps, yaw))
                self.assertGreaterEqual(st.glances, 1, (fps, yaw))

    def test_landing_on_its_edge_or_upside_down(self):
        for fps in FPS:
            st = S.Board((0.0, 0.0, 80.0), fwd=(1.0, 0.0, 0.0), up=(0.0, -1.0, 0.0))     # on its side
            S._take_off(st, (300.0, 0.0, 0.0), False)
            for _ in range(int(15 * fps)): S.idle(st, S.flat(), 1.0 / fps)
            self.assertTrue(st.resting, fps); self.assertEqual(st.lie, R.LIE_TIP, fps); self.assertGreater(st.up[2], 0.999, fps)
            st = S.Board((0.0, 0.0, 80.0), fwd=(1.0, 0.0, 0.0), up=R.normal((0.0, 0.3, -1.0)))   # upside down
            S._take_off(st, (300.0, 0.0, 0.0), False)
            for _ in range(int(3 * fps)): S.idle(st, S.flat(), 1.0 / fps)
            self.assertTrue(st.resting, fps); self.assertEqual(st.lie, R.LIE_FLIP, fps)
            self.assertLess(st.up[2], -0.999, fps); self.assertAlmostEqual(st.pos[2], R.DECK_TOP, places=3)

    def test_halfpipe_still_holds_a_loose_board(self):
        """A loose board dropped in from the deck keeps swinging (the curve holds it), comes off only near the top of its swing on
        the vertical part (falls back in), and never lingers slowly on a steep wall."""
        hp = S.halfpipe()
        for fps in FPS:
            st = S.Board((-200.0, 0.0, 0.0)); st.speed = 1100.0
            crossings, last, lingering = 0, None, 0
            for _ in range(int(20 * fps)):
                S.idle(st, hp, 1.0 / fps)
                side = st.pos[0] > 0.0
                if last is not None and side != last: crossings += 1
                last = side
                if not st.air and st.up[2] < 0.25 and abs(st.speed) < 100.0: lingering += 1
                self.assertLess(abs(st.pos[0]), 400.0 + 500.0 + 5.0, fps)       # never out over the deck
            self.assertGreaterEqual(crossings, 6, fps)
            self.assertLessEqual(lingering, 1, fps)

    def test_convex_crest_throws_a_fast_loose_board(self):
        crest = [(-2000.0, 0.0), (0.0, 0.0), (300.0, 110.0), (2000.0, 110.0)]   # a 20 deg kicker, its top edge convex
        for fps in FPS:
            st = S.Board((-300.0, 0.0, 0.0)); st.speed = 900.0; flew = False
            for _ in range(int(2 * fps)):
                S.idle(st, crest, 1.0 / fps); flew = flew or st.air
            self.assertTrue(flew, fps)


class MountTest(unittest.TestCase):
    def test_mount_stands_it_upright(self):
        # standing on its edge against the wall, upside down, on a slope: always upright on the ground under it
        st = S.Board((-0.5, 0.0, 30.0), fwd=(0.0, 1.0, 0.0), up=(-1.0, 0.0, 0.0)); st.resting = True
        S.mount(st, WALL_2D)
        self.assertEqual(st.up, (0.0, 0.0, 1.0)); self.assertAlmostEqual(st.pos[2], 0.0); self.assertFalse(st.resting)
        self.assertAlmostEqual(R.dot(st.fwd, st.up), 0.0); self.assertAlmostEqual(R.size(st.fwd), 1.0)
        st = S.Board((0.0, 0.0, R.DECK_TOP), fwd=(1.0, 0.0, 0.0), up=(0.0, 0.0, -1.0))
        S.mount(st, S.flat()); self.assertEqual(st.up, (0.0, 0.0, 1.0)); self.assertAlmostEqual(st.pos[2], 0.0)
        slope = [(-2000.0, 0.0), (0.0, 0.0), (1000.0, 300.0)]
        st = S.Board((500.0, 0.0, 160.0), fwd=(0.0, 1.0, 0.0), up=(0.0, 0.0, 1.0))
        S.mount(st, slope); self.assertGreater(st.up[2], 0.95); self.assertLess(st.up[0], -0.25)
        st = S.Board((0.0, 0.0, 500.0), fwd=(1.0, 0.0, 0.0), up=(-1.0, 0.0, 0.0))          # nothing within reach below
        S.mount(st, S.flat()); self.assertEqual(st.up, (0.0, 0.0, 1.0)); self.assertAlmostEqual(R.size(st.fwd), 1.0)
        self.assertGreater(C.REL_TRACE, R.DECK_TOP)

    def test_mounted_after_the_wall_rides_on_the_ground(self):
        for fps in FPS:
            st = S.Board((-25.0, 0.0, 30.0), fwd=(0.0, 1.0, 0.0), up=(-1.0, 0.0, 0.0)); st.resting = True   # board's middle 25 cm off it
            S.mount(st, WALL_2D); st.fwd = (-1.0, 0.0, 0.0)
            for _ in range(int(2 * fps)):
                S.tick(st, WALL_2D, 1.0 / fps, thr=1.0); self.assertFalse(steep_on_ground(st), fps)
            self.assertFalse(st.air, fps); self.assertGreater(st.up[2], 0.999, fps); self.assertLess(st.pos[0], -500.0, fps)


class FountainGrindTest(unittest.TestCase):
    def _grind(self, fps, inner):
        """A 50-50 on the rim's outer (or inner) top edge at 8 m/s, the balance held: it goes round the octagon's corners."""
        a = (A_O - 40.0) if inner else A_O
        ang = math.radians(-10.0); fwd = (-math.sin(ang), math.cos(ang), 0.0)
        st = S.Board((a * math.cos(ang), a * math.sin(ang), 45.0 + 3.0), fwd=fwd)
        travel = R.vmul(fwd, 800.0)
        edge = S.probe(st, FOUNTAIN, travel, 0.0); self.assertIsNotNone(edge, (fps, inner))
        S.snap(st, edge, travel); self.assertGreater(st.grind, 0)
        dt = 1.0 / fps; t = 0.0; th0 = math.atan2(st.grind_i[1], st.grind_i[0]); st.swept = 0.0
        while st.grind and t < 1.5:
            st.in_steer = R.ap_bal_steer(st.bal); S.tick(st, FOUNTAIN, dt); t += dt
            if st.grind:
                r = math.hypot(st.grind_i[0], st.grind_i[1])
                self.assertLess(abs(r * math.cos(math.radians((math.degrees(math.atan2(st.grind_i[1], st.grind_i[0])) + 22.5) % 45.0 - 22.5))
                                    - a), 3.0, (fps, inner, t))            # the contact stays on the rim's edge
                th = math.atan2(st.grind_i[1], st.grind_i[0]); st.swept = max(st.swept, (th - th0) % (2.0 * math.pi))
        return st, t

    def test_outer_and_inner_edge_round_the_corners(self):
        for fps in FPS:
            for inner in (False, True):
                st, t = self._grind(fps, inner)
                self.assertGreater(math.degrees(st.swept), 3 * 45.0, (fps, inner))   # round at least three corners (at 144 fps the
                                                                                    # follow sphere itself takes the outer ones)
                self.assertGreaterEqual(t, 1.5, (fps, inner))                  # still on it after 1.5 s (4 sides at 8 m/s)

    def test_a_square_corner_still_ends_the_grind(self):
        box = S.World3D(boxes=[((0.0, 0.0, -10.0), (600.0, 120.0, 40.0))])      # the grind box: its end is a 90 deg corner
        for fps in FPS:
            st = S.Board((300.0, 0.0, 43.0), fwd=(1.0, 0.0, 0.0)); travel = (800.0, 0.0, 0.0)
            edge = S.probe(st, box, travel, 0.0); S.snap(st, edge, travel)
            for _ in range(int(fps)):
                st.in_steer = R.ap_bal_steer(st.bal); S.tick(st, box, 1.0 / fps)
            self.assertEqual(st.grind, 0, fps); self.assertEqual(st.corners, 0, fps); self.assertEqual(st.leave, 1, fps)


KICKER = [(-3000.0, 0.0), (0.0, 0.0), (150.0, 150.0 * math.tan(math.radians(40.0))), (150.0, 0.0), (5000.0, 0.0)]   # 40 deg kicker, 1.26 m


def tilt_deg(st): return math.degrees(math.acos(max(-1.0, min(1.0, st.up[2]))))


class AirControlTest(unittest.TestCase):
    """Air control (a tester's wish): Shift held in the air, W / S pitch the board nose down / up, A / D roll it, rider and board
    together; no trick starts and no spin meanwhile. The landing check works against the corrected attitude."""
    def test_kernel(self):
        f, u = (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)
        self.assertLess(R.tilt_fwd(f, u, 1.0, 0.0, 0.1)[2], 0.0)                 # W: nose down
        self.assertGreater(R.tilt_fwd(f, u, -1.0, 0.0, 0.1)[2], 0.0)             # S: nose up
        self.assertLess(R.tilt_up(f, u, 0.0, 1.0, 0.1)[1], 0.0)                  # A: tips to the left (-y)
        self.assertGreater(R.tilt_up(f, u, 0.0, -1.0, 0.1)[1], 0.0)
        for fps in FPS:                                                          # the same angle at any frame rate
            ff, uu = f, u
            for _ in range(int(round(0.5 * fps))):
                ff, uu = R.tilt_fwd(ff, uu, 0.5, 0.0, 1.0 / fps), R.tilt_up(ff, uu, 0.5, 0.0, 1.0 / fps)
            self.assertAlmostEqual(math.degrees(math.asin(-ff[2])), R.TILT_RATE * 0.25, places=6)
            self.assertAlmostEqual(R.dot(ff, uu), 0.0, places=9); self.assertAlmostEqual(R.size(uu), 1.0, places=9)

    def test_shift_tilts_instead_of_tricks_and_spin(self):
        st = S.Board((0.0, 0.0, 100.0)); S._take_off(st, (500.0, 0.0, 0.0), False)
        S.read_input(st, 1.0 / 60.0, shift=True, w=1.0, a=1.0, lmb=True)
        self.assertEqual((st.in_pitch, st.in_roll, st.in_spin, st.trick_q), (1.0, 1.0, 0.0, 0))
        S.read_input(st, 1.0 / 60.0, a=1.0)                                      # Shift let go: A spins again (after a fresh click: trick)
        self.assertEqual((st.in_pitch, st.in_roll), (0.0, 0.0)); self.assertEqual(st.in_spin, -1.0)
        g = S.Board((0.0, 0.0, 0.0))
        S.read_input(g, 1.0 / 60.0, shift=True, w=1.0)                           # on the ground Shift does nothing: W pushes
        self.assertEqual(g.in_pitch, 0.0)

    def _jump(self, fps, correct):
        st = S.Board((-500.0, 0.0, 0.0)); st.speed = 900.0; dt = 1.0 / fps; crashes, landed = 0, False
        for _ in range(int(4 * fps)):
            keys = {"shift": True, "w": 1.0} if (correct and st.air and tilt_deg(st) > 2.0) else {}
            thr, brk = S.read_input(st, dt, **keys)
            was = st.air; S.tick(st, KICKER, dt, thr, brk); crashes += st.crash > 0
            if was and not st.air and st.pos[0] > 150.0: landed = True; break
        return st, crashes, landed

    def test_kicker_corrected_to_flat_lands_clean(self):
        for fps in FPS:
            st, crashes, landed = self._jump(fps, True)
            self.assertTrue(landed, fps); self.assertEqual(crashes, 0, fps); self.assertEqual(st.bad, 0, fps)
            st, crashes, landed = self._jump(fps, False)                          # without it: the 40 deg board lands badly
            self.assertTrue(landed, fps); self.assertGreater(crashes, 0, fps)


if __name__ == "__main__":
    unittest.main()
