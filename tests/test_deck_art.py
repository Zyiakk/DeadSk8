import os, sys, unittest
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import ds_deck


class DeckArtTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.deck = ds_deck.default_picture()
        cls.tests = ds_deck.test_pictures()

    def test_default_size(self):
        self.assertEqual(self.deck.shape, (2048, 512, 3))
        self.assertEqual(self.deck.dtype, np.uint8)

    def test_deterministic(self):
        self.assertTrue(np.array_equal(self.deck, ds_deck.default_picture()))
        again = ds_deck.test_pictures()
        for k, a in self.tests.items():
            self.assertTrue(np.array_equal(a, again[k]), k)

    def test_default_not_flat(self):
        lum = self.deck.astype(np.float32).mean(axis=2)
        self.assertGreater(lum.std(), 30.0)
        self.assertGreater(np.percentile(lum, 99) - np.percentile(lum, 1), 180.0)
        colours = np.unique((self.deck[::4, ::4] // 32).reshape(-1, 3), axis=0)
        self.assertGreater(len(colours), 30)

    def test_middle_carries_the_motif(self):
        lum = self.deck.astype(np.float32).mean(axis=2)
        self.assertGreater(lum[400:1700].mean(), lum[:150].mean() + 20.0)

    def test_test_pictures(self):
        self.assertEqual(set(self.tests), {"Deck_1.png", "Deck_2.jpg"})
        self.assertEqual(self.tests["Deck_1.png"].shape, (1800, 600, 3))
        land = self.tests["Deck_2.jpg"]
        self.assertEqual(land.shape, (700, 1800, 3))
        self.assertGreater(land.shape[1], land.shape[0])
        for a in self.tests.values():
            self.assertEqual(a.dtype, np.uint8)
            h, w, _ = a.shape            # quadrants differ: top left reddish, top right bluish
            tl, tr = a[h // 8, w // 8].astype(int), a[h // 8, w - w // 8 - 3].astype(int)
            self.assertGreater(tl[0], tl[2]); self.assertGreater(tr[2], tr[0])


if __name__ == "__main__":
    unittest.main()
