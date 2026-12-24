import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from deadsk8 import look as L, model as M, ui as UI, names as N


def frame_corners(): return [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0), (1.0, 1.0)]


class FitTest(unittest.TestCase):
    def assertInside(self, fit):
        for u, v in frame_corners():
            a, b = L.picture_uv(fit, u, v)
            self.assertTrue(-1e-9 <= a <= 1.0 + 1e-9 and -1e-9 <= b <= 1.0 + 1e-9, (u, v, a, b))

    def test_aspect_of_the_frame(self):
        self.assertAlmostEqual(L.ASPECT, M.UNDER_LEN / (2.0 * M.UNDER_HALF_W))
        self.assertTrue(3.8 < L.ASPECT < 4.1)

    def test_middle_stays_middle(self):
        for w, h in ((512, 2048), (1800, 700), (1000, 1000), (300, 3000), (5000, 400)):
            a, b = L.picture_uv(L.deck_fit(w, h), 0.5, 0.5)
            self.assertAlmostEqual(a, 0.5); self.assertAlmostEqual(b, 0.5)

    def test_fill_covers_the_frame_and_one_side_fits_exactly(self):
        for w, h in ((512, 2048), (600, 1800), (1800, 700), (1000, 1000), (300, 3000), (5000, 400), (1920, 1080)):
            fit = L.deck_fit(w, h); self.assertInside(fit)
            us = [L.picture_uv(fit, u, v)[0] for u, v in frame_corners()]; vs = [L.picture_uv(fit, u, v)[1] for u, v in frame_corners()]
            spans = (max(us) - min(us), max(vs) - min(vs))
            self.assertAlmostEqual(max(spans), 1.0)                  # fill: one side of the picture just fits ...
            # ... and the shown part has the frame's aspect in pixels (no stretching)
            pw, ph = spans[0] * w, spans[1] * h
            self.assertAlmostEqual(max(pw, ph) / min(pw, ph), L.ASPECT, places=6)

    def test_portrait_top_is_the_nose_and_its_right_the_boards_left(self):
        fit = L.deck_fit(600, 1800)
        self.assertLess(L.picture_uv(fit, 1.0, 0.5)[1], L.picture_uv(fit, 0.0, 0.5)[1])     # nose (u 1) nearer the top (v 0)
        self.assertGreater(L.picture_uv(fit, 0.5, 0.0)[0], L.picture_uv(fit, 0.5, 1.0)[0])  # the board's left (v 0) on the picture's right

    def test_landscape_right_is_the_nose_and_its_top_the_boards_right(self):
        fit = L.deck_fit(1800, 700)
        self.assertGreater(L.picture_uv(fit, 1.0, 0.5)[0], L.picture_uv(fit, 0.0, 0.5)[0])
        self.assertLess(L.picture_uv(fit, 0.5, 1.0)[1], L.picture_uv(fit, 0.5, 0.0)[1])

    def test_default_picture_is_hardly_cropped(self):
        fit = L.deck_fit(*L.DECK_DEFAULT_PX)
        self.assertGreater(-fit[1][0], 0.98); self.assertAlmostEqual(-fit[0][1], 1.0)

    def test_degenerate_sizes(self):
        for w, h in ((0, 0), (1, 1), (0, 5)): self.assertInside(L.deck_fit(w, h))


class FigureTest(unittest.TestCase):
    def test_figure_id(self):
        self.assertEqual(L.figure_id([]), "")
        self.assertEqual(L.figure_id(["Player", "AltUI.Figure.F3"]), "F3")
        self.assertEqual(L.figure_id(["altui.figure.F3"]), "")           # case counts (AltUI writes it this way)
        self.assertEqual(L.figure_id(["AltUI.Figure."]), "")

    def test_followers_look_like_jodi_by_default(self):
        pic, grip, own = {"": "Deck_2.png", "F1": "Deck_5.jpg"}, {"": (0.5, 0.0, 0.0), "F1": (0.0, 0.5, 0.0)}, {}
        self.assertEqual(L.look_of("", pic, grip, own), ("Deck_2.png", (0.5, 0.0, 0.0)))
        self.assertEqual(L.look_of("F1", pic, grip, own), ("Deck_2.png", (0.5, 0.0, 0.0)))
        self.assertEqual(L.look_of("F1", pic, grip, {"F1": True}), ("Deck_5.jpg", (0.0, 0.5, 0.0)))
        self.assertEqual(L.look_of("F2", {}, {}, {"F2": True}), ("", L.GRIP_DEFAULT))

    def test_pic_names(self):
        n = L.pic_names()
        self.assertEqual(len(n), 300); self.assertEqual(n[:3], ["Deck_1.png", "Deck_1.jpg", "Deck_1.jpeg"])
        self.assertTrue(L.pic_valid("Deck_30.jpeg")); self.assertTrue(L.pic_valid("Deck_100.png")); self.assertFalse(L.pic_valid("Deck_101.png")); self.assertFalse(L.pic_valid("")); self.assertFalse(L.pic_valid("../x.png"))

    def test_kit_cases_cover_every_function(self):
        self.assertEqual({c[0] for c in L.kit_cases()}, set(L.BP_FUNCS))


class PageTest(unittest.TestCase):
    def test_rows(self):
        rows = UI.field_rows()
        self.assertTrue(all(k.startswith("DS_") for k in rows)); self.assertTrue(all(r["Entry"] == "DS_DeadSk8" for r in rows.values()))
        pic = rows["DS_Deck"]
        self.assertEqual((pic["Type"], pic["PicFolder"], pic["PicPrefix"], pic["PicCount"]), ("Picture", "DeadSk8/Decks", "Deck_", 100))
        self.assertEqual(pic["PicDefault"], N.TEX_DECK_DEFAULT + ".T_DS_DeckDefault")
        self.assertEqual(sorted(r["Order"] for r in rows.values()), list(range(1, len(rows) + 1)))
        self.assertTrue(UI.entry_rows("X")["DS_DeadSk8"]["PerFigure"])

    def test_controls_tab(self):
        """Play test 2: a tab "Controls" after the settings, its sections and Info rows; every Info row has a text, all ASCII."""
        rows = sorted(UI.field_rows().values(), key=lambda r: r["Order"])
        tabs = [r for r in rows if r["Type"] == "Tab"]
        self.assertEqual([r["Label"] for r in tabs], ["Settings", "Controls"])
        self.assertEqual(rows[0]["Type"], "Pin"); self.assertEqual(rows[1]["Key"], UI.TAB_SET)
        after = rows[rows.index(tabs[1]) + 1:]
        self.assertEqual({r["Type"] for r in after}, {"Header", "Info"})
        for r in after:
            if r["Type"] == "Info": self.assertTrue(UI.HELP_TEXT[r["Key"]])
        for k, label, t in UI.HELP:
            (label + t).encode("ascii"); self.assertNotIn('"', label + t); self.assertLessEqual(len(t), 200, k)
        self.assertEqual(len({k for k, _, _ in UI.HELP}), len(UI.HELP))

    def test_greyed(self):
        self.assertTrue(UI.greyed(UI.LIKE_JODI, "", {})); self.assertFalse(UI.greyed(UI.LIKE_JODI, "F1", {}))
        self.assertFalse(UI.greyed(UI.PICTURE, "", {})); self.assertTrue(UI.greyed(UI.PICTURE, "F1", {}))
        self.assertFalse(UI.greyed(UI.GRIP, "F1", {"F1": True})); self.assertTrue(UI.greyed(UI.CALL_KEY, "F1", {})); self.assertFalse(UI.greyed(UI.CALL_KEY, "", {}))   # 0.2.0: keys are Jodi's
        self.assertEqual(UI.like_jodi_value("", {}), 1.0); self.assertEqual(UI.like_jodi_value("F1", {"F1": True}), 0.0)


if __name__ == "__main__":
    unittest.main()
