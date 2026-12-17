import math, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from deadsk8 import board as B, model as M


def part(name): return [p for p in M.parts() if p["name"] == name][0]


class ModelTest(unittest.TestCase):
    def test_deck_outline_size(self):
        pts = M.deck_outline(400)
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        self.assertAlmostEqual(max(xs) - min(xs), 0.81, delta=0.005)
        self.assertAlmostEqual(max(ys) - min(ys), 0.21, delta=0.005)
        self.assertAlmostEqual(max(xs), -min(xs)); self.assertAlmostEqual(max(ys), -min(ys))

    def test_nose_and_tail_are_half_circles(self):
        for x, y in M.deck_outline(400):
            if abs(x) > M.ARC_X + 1e-9:
                self.assertAlmostEqual(math.hypot(abs(x) - M.ARC_X, y), M.HALF_W, places=6)

    def test_deck_top_in_the_middle_is_the_seat(self):
        self.assertAlmostEqual(M.deck_z(0.0, 0.0), B.SEAT[2], delta=0.001)
        self.assertAlmostEqual(M.deck_z(0.0, 0.0) - M.deck_bottom(0.0, 0.0), 0.012, delta=1e-6)

    def test_kick_angle(self):
        for sx in (1.0, -1.0):
            a, b = sx * 0.32, sx * 0.38
            slope = (M.deck_z(b, 0.0) - M.deck_z(a, 0.0)) / abs(b - a)
            self.assertAlmostEqual(math.degrees(math.atan(slope)), 14.0, places=6)
        self.assertEqual(M.deck_z(0.215, 0.0), M.deck_z(0.0, 0.0))        # flat up to the kick

    def test_concave(self):
        self.assertAlmostEqual(M.deck_z(0.0, M.HALF_W) - M.deck_z(0.0, 0.0), 0.006, places=9)
        self.assertGreater(M.deck_z(0.0, 0.05), M.deck_z(0.0, 0.0))       # a bowl: the middle is the lowest

    def test_wheels_touch_at_the_contacts(self):
        wheels = [p for p in M.parts() if p["kind"] == "wheel"]
        self.assertEqual(len(wheels), 4)
        got = sorted((p["centre"][0], p["centre"][1], p["bounds"][2][0]) for p in wheels)
        self.assertEqual(got, sorted((x, y, z) for x, y, z in B.CONTACTS))
        for p in wheels:
            (x0, x1), (y0, y1), (z0, z1) = p["bounds"]
            self.assertAlmostEqual(z1 - z0, 0.053); self.assertAlmostEqual(y1 - y0, 0.032)

    def test_bushings_between_baseplate_and_hanger(self):
        for s in ("F", "B"):
            base, hanger = part("Base" + s)["bounds"], part("Hanger" + s)["bounds"]
            top, bottom = part("BushTop" + s)["bounds"], part("BushBottom" + s)["bounds"]
            self.assertLessEqual(top[2][1], M.BASE_BOT + 1e-9)               # under the baseplate ...
            self.assertGreater(top[2][0], hanger[2][0])                     # ... above the hanger's bottom
            self.assertLess(bottom[2][1], top[2][1]); self.assertGreater(bottom[2][0], 0.0)
            t = M.KINGPIN
            self.assertTrue(t["boss"][1] <= t["bush_top"][0] < t["bush_top"][1] <= t["seat"][0] < t["seat"][1] <= t["bush_bottom"][0])

    def test_trucks_under_the_deck(self):
        for s in ("F", "B"):
            base = part("Base" + s)["bounds"]
            self.assertAlmostEqual(base[2][1], M.deck_bottom(0.0, 0.0))
            self.assertLess(abs(base[0][1]) if s == "F" else abs(base[0][0]), M.KICK_X)   # the baseplate sits on the flat

    def test_nothing_below_the_ground(self):
        self.assertGreaterEqual(min(p["bounds"][2][0] for p in M.parts()), 0.0)
        self.assertEqual(M.bounds()[2][0], 0.0)

    def test_parts_named_once_with_known_slots(self):
        n = [p["name"] for p in M.parts()]
        self.assertEqual(len(n), len(set(n)))
        self.assertEqual({p["slot"] for p in M.parts()} | {"Grip", "Wood", "Deck"}, set(M.SLOTS))      # the deck part carries all three

    def test_hanger_tapers_to_a_clean_tube(self):
        b = [M.hanger_blend(y) for y in M.HANGER_Y]
        self.assertEqual(b[0], 1.0); self.assertEqual(M.hanger_blend(M.HANGER_HALF), 0.0)
        self.assertTrue(all(x >= y for x, y in zip(b, b[1:])))                # thinner towards the ends ...
        for y in (0.064, 0.07, M.HANGER_HALF):                                 # ... and only the tube outside HANGER_TUBE_Y
            self.assertEqual({c for c in M.hanger_circles(y)}, {(0.0, M.AXLE_Z, M.HANGER_TUBE_R)})
        for j in range(32):                                                    # the hull's points lie on its outline
            a = 2.0 * math.pi * j / 32; (u, z), (du, dz) = M.hull_point(M.hanger_circles(0.0), a)
            self.assertAlmostEqual(u * du + z * dz, max(c[0] * du + c[1] * dz + c[2] for c in M.hanger_circles(0.0)))

    def test_metal_atlas_cells_apart(self):
        cells = list(M.METAL_CELLS.values())
        for u0, v0 in cells: self.assertTrue(0.0 <= u0 and u0 + M.METAL_CELL <= 1.0 and 0.0 <= v0 and v0 + M.METAL_CELL <= 1.0)
        for i, (a, b) in enumerate(cells):
            for c, d in cells[i + 1:]:
                self.assertTrue(abs(a - c) >= M.METAL_CELL or abs(b - d) >= M.METAL_CELL)
        self.assertGreaterEqual(M.METAL_SPAN, 2.0 * M.AXLE_HALF)               # the longest metal part fits a cell untiled

    def test_symmetric(self):
        (x0, x1), (y0, y1), _ = M.bounds()
        self.assertAlmostEqual(x0, -x1); self.assertAlmostEqual(y0, -y1)


if __name__ == "__main__":
    unittest.main()
