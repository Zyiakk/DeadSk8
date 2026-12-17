"""Dead Ollie play test 2026-12-16: a vert air out of a round bowl, not straight up the wall, flew straight on, left the curving wall and
landed outside. The vert lock now follows the wall (DS_VertTurn): the flight stays over the bowl. The world here is a vertical round wall
(radius RW, top TOP) with its own line cast; the air step is the Ride Tick's (sim_ride.tick)."""
import math, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim_ride as S
from deadsk8 import ride as R

RW = 1200.0          # cm: the deep bowl's circle in Dead Ollie
TOP = 550.0          # cm: the deck


class RoundWall:
    """A vertical cylinder wall seen from inside (normal towards the axis), from the floor (z 0) to TOP; nothing else."""

    def ray(self, a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]; A = dx * dx + dy * dy
        if A < 1e-12: return None
        B = 2.0 * (a[0] * dx + a[1] * dy); C = a[0] * a[0] + a[1] * a[1] - RW * RW; D = B * B - 4.0 * A * C
        if D < 0.0: return None
        for t in sorted(((-B - math.sqrt(D)) / (2.0 * A), (-B + math.sqrt(D)) / (2.0 * A))):
            if 0.0 <= t <= 1.0:
                p = (a[0] + dx * t, a[1] + dy * t, a[2] + (b[2] - a[2]) * t)
                if 0.0 <= p[2] <= TOP:
                    r = math.hypot(p[0], p[1]); return (t, p, (-p[0] / r, -p[1] / r, 0.0))
        return None


def fly(along, up=700.0, follow=True, dt=1.0 / 60.0):
    """Leaves the wall at (RW, 0, TOP) going up at `up` cm/s and `along` it (+y); returns the largest distance from the axis while it is
    above the deck and where it is when it comes back down to the deck's height."""
    st = S.Board((RW, 0.0, TOP), fwd=(0.0, 0.0, 1.0), up=(-1.0, 0.0, 0.0), speed=0.0)
    S._take_off(st, (0.0, along, up), False)
    assert st.vert and st.lip == (-1.0, 0.0, 0.0)
    world = RoundWall() if follow else None
    worst = 0.0
    for _ in range(2000):
        if follow:
            S.tick(st, world, dt)
        else:                                            # the old vert lock: no line to the wall
            st.vel = R.vert_lock(R.air(st.vel, dt), st.lip); st.pos = R.vadd(st.pos, R.vmul(st.vel, dt))
        worst = max(worst, math.hypot(st.pos[0], st.pos[1]))
        if st.vel[2] < 0.0 and st.pos[2] <= TOP:
            return worst, st.pos
    raise AssertionError("never came down")


class VertBowlTest(unittest.TestCase):
    def test_straight_up_stays_inside_both_ways(self):
        for follow in (False, True):
            worst, _ = fly(0.0, follow=follow)
            self.assertLessEqual(worst, RW + 1e-6, follow)

    def test_along_the_wall_left_the_bowl_before(self):
        worst, _ = fly(500.0, follow=False)
        self.assertGreater(worst, RW + 50.0)                   # the old lock: half a metre out at 5 m/s along the wall

    def test_along_the_wall_follows_it_now(self):
        for along in (300.0, 500.0, 800.0, -800.0):
            worst, pos = fly(along)
            self.assertLessEqual(worst, RW + 1.0, along)        # never over the coping
            r = math.hypot(pos[0], pos[1])
            self.assertTrue(RW - 120.0 <= r <= RW, (along, r))   # back down just inside the wall (the vert lock's drift inwards)

    def test_speed_along_the_wall_kept(self):
        st = S.Board((RW, 0.0, TOP), fwd=(0.0, 0.0, 1.0), up=(-1.0, 0.0, 0.0)); S._take_off(st, (0.0, 600.0, 700.0), False)
        for _ in range(30): S.tick(st, RoundWall(), 1.0 / 60.0)
        self.assertAlmostEqual(math.hypot(st.vel[0], st.vel[1]), math.hypot(600.0, R.VERT_OUT), delta=2.0)


if __name__ == "__main__":
    unittest.main()
