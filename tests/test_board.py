import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from deadsk8 import board as B, model as M


class BoardTest(unittest.TestCase):
    def test_stands_on_the_ground_symmetric(self):
        (x0, x1), (y0, y1), (z0, z1) = B.bounds()
        self.assertAlmostEqual(z0, 0.0)
        self.assertAlmostEqual(x0, -x1); self.assertAlmostEqual(y0, -y1)

    def test_skateboard_size(self):
        (x0, x1), (y0, y1), (z0, z1) = B.bounds()
        self.assertAlmostEqual(x1 - x0, 0.81, delta=0.005)      # spec: deck 81 cm (nothing reaches past nose and tail)
        self.assertAlmostEqual(M.WIDTH, 0.21)                   # deck 21 cm ...
        self.assertTrue(0.21 <= y1 - y0 <= 0.24, y1 - y0)       # ... the wheels and axle nuts stand out a little, as on a real board
        self.assertTrue(0.12 <= z1 <= 0.16, z1)                 # nose and tail kick up over the 10 cm deck top

    def test_contacts_under_the_wheels(self):
        wheels = [p for p in M.parts() if p["kind"] == "wheel"]
        self.assertEqual(len(B.CONTACTS), 4); self.assertEqual(len(wheels), 4)
        for x, y, z in B.CONTACTS:
            self.assertEqual(z, 0.0)
            self.assertTrue(any(p["centre"][0] == x and p["centre"][1] == y and p["bounds"][2][0] == 0.0 for p in wheels), (x, y))

    def test_seat_on_the_deck(self):
        self.assertAlmostEqual(B.SEAT[2], M.deck_z(0.0, 0.0)); self.assertEqual(B.SEAT[:2], (0.0, 0.0))

    def test_traces_reach_past_the_wheels(self):
        self.assertGreater(B.TRACE_UP, B.SEAT[2]); self.assertGreater(B.TRACE_DOWN, 0.2)
        self.assertGreater(B.NOSE, max(abs(x) for x, _, _ in B.CONTACTS))

    def test_cm(self):
        self.assertEqual(B.cm((1.0, -0.5, 0.25)), (100.0, -50.0, 25.0))


if __name__ == "__main__":
    unittest.main()
