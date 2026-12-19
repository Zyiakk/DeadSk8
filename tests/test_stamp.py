import io, math, os, sys, unittest
import numpy as np
from PIL import Image
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(W, "tools"), os.path.join(W, "scripts"), os.path.dirname(os.path.abspath(__file__))]
import ds_stamp
import sim_ride as S
from deadsk8 import stamp as SM, ride as R, names as N


def png_bytes(rgba):
    buf = io.BytesIO()
    Image.fromarray(rgba, "RGBA").save(buf, format="PNG")
    return buf.getvalue()


class StampTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tex = {w: ds_stamp.render_word(w) for w in ds_stamp.WORDS}

    def test_needed_words(self):
        need = {"KICKFLIP", "HEELFLIP", "SHOVE-IT", "GRAB", "CHRIST AIR", "180", "360", "540", "720", "50-50",
                "BOARDSLIDE", "MANUAL", "NOSE MANUAL", "+", "FRONTFLIP", "BACKFLIP"}
        self.assertTrue(need <= set(ds_stamp.WORDS))

    def test_glyphs_exist(self):
        for ch in ds_stamp.ALPHABET:
            self.assertIn(ch, ds_stamp.GLYPHS, ch)
        for w in ds_stamp.WORDS:
            for ch in w:
                self.assertIn(ch, ds_stamp.ALPHABET, (w, ch))
        for ch, (width, ops) in ds_stamp.GLYPHS.items():
            self.assertGreater(width, 0, ch)
            if ch != " ":
                self.assertTrue(any(f for f, _ in ops), ch)
        with self.assertRaises(KeyError):
            ds_stamp.render_word("K#")

    def test_letter_widths_consistent(self):
        widths = [ds_stamp.GLYPHS[c][0] for c in "ABCDEGHJKNOPQRSTUZ0235678"]
        self.assertLessEqual(max(widths) - min(widths), 0.5)

    def test_names(self):
        self.assertEqual(ds_stamp.texture_name("SHOVE-IT"), "T_DS_Stamp_ShoveIt")
        self.assertEqual(ds_stamp.texture_name("50-50"), "T_DS_Stamp_5050")
        self.assertEqual(ds_stamp.texture_name("CHRIST AIR"), "T_DS_Stamp_ChristAir")
        self.assertEqual(ds_stamp.texture_name("NOSE MANUAL"), "T_DS_Stamp_NoseManual")
        self.assertEqual(ds_stamp.texture_name("+"), "T_DS_Stamp_Plus")
        self.assertEqual(ds_stamp.texture_name("KICKFLIP"), "T_DS_Stamp_Kickflip")
        self.assertEqual(ds_stamp.texture_name("180"), "T_DS_Stamp_180")
        self.assertEqual(ds_stamp.texture_name("FRONTFLIP"), "T_DS_Stamp_Frontflip")
        self.assertEqual(ds_stamp.texture_name("BACKFLIP"), "T_DS_Stamp_Backflip")
        names = [ds_stamp.texture_name(w) for w in ds_stamp.WORDS]
        self.assertEqual(len(names), len(set(names)))

    def test_sizes(self):
        for w, a in self.tex.items():
            self.assertEqual(a.dtype, np.uint8, w)
            self.assertEqual(a.shape[2], 4, w)
            self.assertEqual(a.shape[0], ds_stamp.TEX_H, w)
            self.assertEqual(a.shape[1] % ds_stamp.WIDTH_STEP, 0, w)
        self.assertGreater(self.tex["NOSE MANUAL"].shape[1], self.tex["GRAB"].shape[1])
        for w in ("FRONTFLIP", "BACKFLIP"):                                          # 8 and 9 letters: between KICKFLIP and BOARDSLIDE
            self.assertTrue(self.tex["KICKFLIP"].shape[1] <= self.tex[w].shape[1] <= self.tex["BOARDSLIDE"].shape[1], w)

    def test_alpha(self):
        for w, a in self.tex.items():
            al = a[..., 3]
            # transparent border, solid ink inside
            self.assertEqual(int(al[0].max()), 0, w)
            self.assertEqual(int(al[-1].max()), 0, w)
            self.assertEqual(int(al[:, 0].max()), 0, w)
            self.assertEqual(int(al[:, -1].max()), 0, w)
            self.assertGreater(int((al > 240).sum()), 1000, w)
            # bright ink exists and transparent pixels carry the dark halo colour (no bright fringe)
            self.assertGreater(int((a[..., :3].max(axis=2)[al > 240] > 180).sum()), 800, w)
            self.assertLess(int(a[..., :3][al == 0].max()), 40, w)

    def test_deterministic(self):
        for w in ("KICKFLIP", "50-50", "+", "FRONTFLIP", "BACKFLIP"):
            self.assertEqual(png_bytes(self.tex[w]), png_bytes(ds_stamp.render_word(w)), w)

    def test_tint(self):
        a = self.tex["GRAB"]
        t = ds_stamp.tint(a, ds_stamp.COLOURS["red"])
        self.assertTrue(np.array_equal(t[..., 3], a[..., 3]))
        ink = a[..., 3] > 240
        self.assertGreater(t[..., 0][ink].mean(), 2 * t[..., 1][ink].mean())


# ---------------------------------------------------------------------------------------------------------------------
# Task 7b: the kernel (scripts/deadsk8/stamp.py) and the board's counting (tests/sim_ride.py = Ride Tick)

FPS = (30.0, 60.0, 144.0)


class StampKernelTest(unittest.TestCase):
    def test_words_are_the_textures(self):
        self.assertEqual(N.STAMP_WORDS, [ds_stamp.texture_name(w)[len("T_DS_Stamp_"):] for w in ds_stamp.WORDS])
        self.assertEqual(N.STAMP_TEX, [N.TEX + "/T_DS_Stamp_" + w for w in N.STAMP_WORDS])
        for kind, name in ((R.KICKFLIP, "Kickflip"), (R.HEELFLIP, "Heelflip"), (R.SHOVE_IT, "ShoveIt"), (R.GRAB, "Grab"), (R.CHRIST, "ChristAir")):
            self.assertEqual(N.STAMP_WORDS[SM.trick_word(kind) - 1], name)
        self.assertEqual(N.STAMP_WORDS[SM.PLUS - 1], "Plus")
        self.assertEqual((N.STAMP_WORDS[SM.FRONT_W - 1], N.STAMP_WORDS[SM.BACK_W - 1]), ("Frontflip", "Backflip"))
        self.assertGreater(SM.BASE, len(N.STAMP_WORDS))                               # every word fits one digit
        self.assertLess(SM.BASE ** SM.SLOTS, 2 ** 31)                                  # a code fits the Blueprint's int

    def test_flip_word(self):
        w = lambda deg: SM.word_name(SM.flip_word(deg)) if SM.flip_word(deg) else None
        for deg, want in ((0.0, None), (299.0, None), (-299.0, None), (300.0, "Frontflip"), (-300.0, "Backflip"), (360.0, "Frontflip"),
                          (-360.0, "Backflip"), (720.0, "Frontflip"), (-1100.0, "Backflip")):     # once, also for several rotations
            self.assertEqual(w(deg), want, deg)
        self.assertEqual(SM.FLIP_MIN, 300.0)
        self.assertAlmostEqual(SM.pitch_add(10.0, 1.0, 0.5), 10.0 + R.TILT_RATE * 0.5)          # W: nose down, forward
        self.assertAlmostEqual(SM.pitch_add(0.0, -1.0, 0.25), -R.TILT_RATE * 0.25)             # S: nose up, backward

    def test_flip_word_order_and_cap(self):
        m = lambda *kinds: __import__("functools").reduce(SM.trick_bit, kinds, 0)
        j = lambda *a: SM.words(SM.jump_code(*a))
        self.assertEqual(j(0, 0.0, 300.0), ["Frontflip"]); self.assertEqual(j(0, 0.0, -300.0), ["Backflip"])
        self.assertEqual(j(0, 0.0, 299.0), []); self.assertEqual(j(0, 0.0, -299.0), [])
        self.assertEqual(j(m(R.KICKFLIP), 360.0, -360.0), ["Kickflip", "Plus", "Backflip", "Plus", "360"])
        self.assertEqual(j(m(R.CHRIST), 180.0, 400.0), ["ChristAir", "Plus", "Frontflip", "Plus", "180"])
        self.assertEqual(j(m(R.KICKFLIP, R.GRAB), 360.0, -360.0), ["Kickflip", "Plus", "Grab", "Plus", "Backflip"])   # the spin dropped first
        self.assertEqual(j(m(R.KICKFLIP, R.HEELFLIP, R.GRAB), 360.0, -360.0), ["Kickflip", "Plus", "Heelflip", "Plus", "Grab"])
        self.assertEqual(j(0, 540.0, 360.0), ["Frontflip", "Plus", "540"])
        g = lambda *a: SM.words(SM.grind_code(*a))
        self.assertEqual(g(0, 0.0, -360.0, R.FIFTY, 1.2, 1), ["Backflip", "Plus", "5050"])          # carried into the grind
        self.assertEqual(g(m(R.KICKFLIP), 360.0, 360.0, R.SLIDE, 1.2, 1), ["Kickflip", "Plus", "Frontflip", "Plus", "Boardslide"])
        self.assertEqual(g(0, 0.0, 299.0, R.FIFTY, 1.2, 1), ["5050"])
        self.assertEqual(g(0, 0.0, 360.0, R.FIFTY, 1.2, SM.WHY_BALANCE), [])

    def test_spin_rounding(self):
        w = lambda deg: SM.word_name(SM.spin_word(deg)) if SM.spin_word(deg) else None
        for deg, want in ((0.0, None), (149.9, None), (150.0, "180"), (269.0, "180"), (270.0, "360"), (-360.0, "360"), (449.0, "360"),
                          (450.0, "540"), (629.0, "540"), (630.0, "720"), (720.0, "720"), (1440.0, "720"), (-200.0, "180")):
            self.assertEqual(w(deg), want, deg)

    def test_jump_words_in_a_fixed_order(self):
        m = lambda *kinds: __import__("functools").reduce(SM.trick_bit, kinds, 0)
        self.assertEqual(SM.words(SM.jump_code(m(R.KICKFLIP), 360.0, 0.0)), ["Kickflip", "Plus", "360"])
        self.assertEqual(SM.words(SM.jump_code(m(R.GRAB, R.KICKFLIP), 0.0, 0.0)), ["Kickflip", "Plus", "Grab"])
        self.assertEqual(SM.words(SM.jump_code(m(R.CHRIST), -540.0, 0.0)), ["ChristAir", "Plus", "540"])
        self.assertEqual(SM.words(SM.jump_code(0, 180.0, 0.0)), ["180"])
        self.assertEqual(SM.jump_code(0, 100.0, 0.0), 0)                                   # a plain ollie: no stamp
        self.assertEqual(SM.words(SM.jump_code(m(1, 2, 3, 4, 5), 720.0, 360.0)), ["Kickflip", "Plus", "Heelflip", "Plus", "ShoveIt"])  # 3 at most
        self.assertEqual(SM.trick_bit(m(R.KICKFLIP), R.KICKFLIP), m(R.KICKFLIP))       # twice the same: one word
        self.assertEqual(SM.trick_bit(5, 0), 5); self.assertEqual(SM.trick_bit(5, 9), 5)

    def test_hold_words(self):
        f = lambda *a: SM.words(SM.hold_code(*a))
        self.assertEqual(f(R.FIFTY, 0, 1.0, 1), ["5050"]); self.assertEqual(f(R.SLIDE, R.HOLD_SLIDE_NOSE, 2.0, 3), ["Boardslide"])
        self.assertEqual(f(R.FIFTY, 0, 0.99, 1), []); self.assertEqual(f(R.FIFTY, 0, 3.0, SM.WHY_BALANCE), [])
        self.assertEqual(f(0, R.HOLD_MANUAL, 1.2, 0), ["Manual"]); self.assertEqual(f(0, R.HOLD_NOSE, 1.0, 0), ["NoseManual"])
        self.assertEqual(f(0, R.HOLD_SLIDE_TAIL, 3.0, 0), []); self.assertEqual(f(0, 0, 3.0, 0), [])

    def test_grind_after_air_tricks(self):
        m = lambda *kinds: __import__("functools").reduce(SM.trick_bit, kinds, 0)
        f = lambda *a: SM.words(SM.grind_code(*a))
        self.assertEqual(f(m(R.KICKFLIP), 0.0, 0.0, R.FIFTY, 1.2, 1), ["Kickflip", "Plus", "5050"])
        self.assertEqual(f(0, 360.0, 0.0, R.SLIDE, 1.0, 3), ["360", "Plus", "Boardslide"])
        self.assertEqual(f(0, 90.0, 0.0, R.SLIDE, 1.0, 4), ["Boardslide"])                     # the boardslide's quarter turn is no word
        self.assertEqual(f(m(1, 2, 4), 360.0, 0.0, R.FIFTY, 2.0, 1), ["Kickflip", "Plus", "Heelflip", "Plus", "5050"])   # 3 words, the grind's kept
        self.assertEqual(f(m(R.KICKFLIP), 0.0, 0.0, R.FIFTY, 2.0, SM.WHY_BALANCE), [])           # the grind failed: nothing
        self.assertEqual(f(m(R.KICKFLIP), 0.0, 0.0, R.FIFTY, 0.5, 1), [])                         # too short: nothing
        self.assertEqual(f(0, 0.0, 0.0, R.FIFTY, 1.0, 1), ["5050"])

    def test_code_round_trip(self):
        for ws in ([1], [1, SM.PLUS, 7], [3, SM.PLUS, 4, SM.PLUS, 9], [13], [SM.BACK_W, SM.PLUS, SM.FRONT_W, SM.PLUS, SM.BACK_W]):
            code = SM.code_of(ws)
            self.assertEqual([SM.word_at(code, k) for k in range(SM.SLOTS)], ws + [0] * (SM.SLOTS - len(ws)))
        self.assertEqual(SM.word_at(0, 0), 0)

    def test_timing(self):
        self.assertAlmostEqual(SM.LENGTH, 0.78)
        self.assertAlmostEqual(SM.scale(0.0), 1.3); self.assertAlmostEqual(SM.scale(0.08), 1.0); self.assertAlmostEqual(SM.scale(0.5), 1.0)
        self.assertTrue(1.0 < SM.scale(0.04) < 1.3)
        self.assertAlmostEqual(SM.alpha(0.0), 0.0); self.assertAlmostEqual(SM.alpha(0.04), 1.0); self.assertAlmostEqual(SM.alpha(0.58), 1.0)
        self.assertAlmostEqual(SM.alpha(0.68), 0.5); self.assertAlmostEqual(SM.alpha(0.78), 0.0); self.assertAlmostEqual(SM.alpha(2.0), 0.0)
        self.assertAlmostEqual(SM.rise(0.3), 0.0); self.assertAlmostEqual(SM.rise(0.68), 0.0175); self.assertAlmostEqual(SM.rise(1.0), 0.035)
        for c in ("POP_T", "HOLD_T", "OUT_T", "POP_SCALE", "FLOAT_UP", "MAX_W", "TEX_H"):     # the preview draws the same
            self.assertEqual(getattr(SM, c), getattr(ds_stamp, c), c)

    def test_layout(self):
        h = SM.height(512.0, 1920.0, 1080.0, 12.0)
        self.assertAlmostEqual(h, 129.6)                                             # 12 % of the height
        h2 = SM.height(4000.0, 1920.0, 1080.0, 25.0)                                 # a long combo: capped at 80 % of the width
        self.assertAlmostEqual(SM.width(4000.0, h2), 0.8 * 1920.0)
        x = SM.left(0.0, 512.0, 1920.0, h)
        self.assertAlmostEqual(x + SM.width(512.0, h) / 2.0, 960.0)                  # centred
        self.assertAlmostEqual(SM.top(13.0, 0.0, 1080.0, 100.0), 0.13 * 1080.0 - 50.0)
        self.assertAlmostEqual(SM.top(13.0, 0.035, 1080.0, 100.0), 0.095 * 1080.0 - 50.0)

    def test_settings(self):
        self.assertEqual((SM.SIZE_RANGE, SM.SIZE_STEP, SM.SIZE_DEFAULT), ((6.0, 25.0), 1.0, 12.0))
        self.assertEqual((SM.TOP_RANGE, SM.TOP_STEP, SM.TOP_DEFAULT), ((5.0, 50.0), 1.0, 13.0))
        self.assertEqual(SM.COLOR_SRGB, (240, 230, 204))
        lin = lambda c: (c / 255.0) / 12.92 if c / 255.0 <= 0.04045 else ((c / 255.0 + 0.055) / 1.055) ** 2.4
        for a, b in zip(SM.COLOR, SM.COLOR_SRGB): self.assertAlmostEqual(a, lin(b), places=4)
        self.assertTrue(SM.ON_DEFAULT)

    def test_kit_cases_cover_every_function(self):
        self.assertEqual(set(SM.BOARD_FUNCS) | set(SM.CALLER_FUNCS), set(SM.BP_FUNCS))
        self.assertFalse(set(SM.BOARD_FUNCS) & set(SM.CALLER_FUNCS))
        self.assertEqual({c[0] for c in SM.kit_cases()}, set(SM.BP_FUNCS))
        for fn, args, want in SM.kit_cases(): self.assertEqual(BP_ARGS(fn), len(args), fn)


def BP_ARGS(fn): return len(SM.BP_FUNCS[fn][1])


def air(fps, vz=550.0, lmb=None, keys=None, spin=None, q=None, escort=False, tilt=None, most=3.0):
    """In the air from the flat ground (popped long ago), rising at vz: the trick key on frames lmb = (from, to) with keys held,
    D on frames spin = (from, to), Q on frames q, Shift with W or S on frames tilt = (from, to, "w" | "s"); until the landing
    (most s at most)."""
    st = S.Board((0.0, 0.0, 0.0), speed=500.0); st.air = True; st.vel = (500.0, 0.0, vz); st.popped = True; st.escort = escort
    dt = 1.0 / fps
    for k in range(int(most * fps)):
        kk = {}
        if lmb and lmb[0] <= k < lmb[1]: kk["lmb"] = True; kk.update(keys or {})
        if spin and spin[0] <= k < spin[1]: kk["d"] = 1.0
        if q and q[0] <= k < q[1]: kk["q"] = True
        if tilt and tilt[0] <= k < tilt[1]: kk["shift"] = True; kk[tilt[2]] = 1.0
        thr, brk = S.read_input(st, dt, **kk)
        S.tick(st, S.flat(), dt, thr, brk)
        if not st.air: break
    return st


class StampSimTest(unittest.TestCase):
    """Ride Tick counts the jump's tricks and spin, the grind's and manual's time, and hands a stamp to the caller (StampWords, StampSeq)."""
    def test_kickflip_and_360(self):
        for fps in FPS:
            n = int(round(360.0 / (R.SPIN_RATE / fps)))
            st = air(fps, lmb=(0, 2), spin=(3, 3 + n))
            self.assertEqual((st.bad, st.crash, st.tricks), (0, 0, 1), fps)
            self.assertEqual((st.stamps, st.stamp_seq), ([["Kickflip", "Plus", "360"]], 1), fps)
            self.assertEqual(SM.words(st.stamp_code), ["Kickflip", "Plus", "360"])

    def test_two_tricks_one_jump(self):
        for fps in FPS:
            later = int(0.45 * fps)
            st = air(fps, lmb=(0, 2), q=(later, later + 2))
            self.assertEqual((st.bad, st.tricks), (0, 2), fps)
            self.assertEqual(st.stamps, [["Kickflip", "Plus", "ChristAir"]], fps)

    def test_ollie_and_half_turn(self):
        for fps in FPS:
            st = air(fps, vz=343.0)
            self.assertEqual((st.bad, st.stamps), (0, []), fps)                     # a plain ollie: nothing
            n = int(round(180.0 / (R.SPIN_RATE / fps)))
            st = air(fps, spin=(2, 2 + n))
            self.assertEqual((st.bad, st.stamps), (0, [["180"]]), fps)

    def test_no_stamp_after_a_crash(self):
        for fps in FPS:
            st = air(fps, vz=120.0, lmb=(0, 2))                                      # the flip still open at the landing
            self.assertEqual(st.bad, 1, fps); self.assertEqual(st.stamps, [], fps)
            n = int(round(90.0 / (R.SPIN_RATE / fps)))
            st = air(fps, spin=(2, 2 + n))                                           # a quarter turn
            self.assertEqual((st.bad, st.stamps), (1, []), fps)

    def test_without_can_fall_a_bad_landing_gives_none(self):
        for fps in FPS:
            st = S.Board((0.0, 0.0, 0.0), speed=500.0, can_fall=False); st.air = True; st.vel = (500.0, 0.0, 120.0); st.popped = True
            for k in range(int(3.0 * fps)):
                thr, brk = S.read_input(st, 1.0 / fps, lmb=k < 2)
                S.tick(st, S.flat(), 1.0 / fps, thr, brk)
                if not st.air: break
            self.assertEqual((st.raw_crash, st.stamps), (1, []), fps)

    def test_a_follower_never_stamps(self):
        for fps in FPS:
            n = int(round(360.0 / (R.SPIN_RATE / fps)))
            st = air(fps, lmb=(0, 2), spin=(3, 3 + n), escort=True)
            self.assertEqual((st.tricks, st.stamps, st.stamp_seq), (1, [], 0), fps)

    def test_a_new_jump_starts_counting_afresh(self):
        st = air(60.0, lmb=(0, 2))
        self.assertEqual(st.stamps, [["Kickflip"]])
        self.assertEqual(st.stamp_pitch, 0.0)
        st.stamp_mask, st.stamp_spin, st.stamp_pitch = SM.trick_bit(0, R.KICKFLIP), 90.0, 200.0   # left over (e.g. a board placed in the air)
        S._take_off(st, (0.0, 0.0, 300.0), True)
        self.assertEqual((st.stamp_mask, st.stamp_spin, st.stamp_pitch), (0, 0.0, 0.0))

    def test_frontflip_and_backflip(self):
        """Shift + W held for a full forward rotation and landed cleanly: FRONTFLIP; Shift + S: BACKFLIP."""
        for fps in FPS:
            n = int(round(360.0 / (R.TILT_RATE / fps)))
            for key, word, sign in (("w", "Frontflip", 1.0), ("s", "Backflip", -1.0)):
                st = air(fps, vz=1100.0, tilt=(2, 2 + n, key))
                self.assertEqual((st.bad, st.crash, st.air), (0, 0, False), (fps, key))
                self.assertEqual(st.stamps, [[word]], (fps, key))
                self.assertEqual(st.stamp_pitch, 0.0)                                 # reset after the landing

    def test_less_than_a_flip_is_no_word(self):
        for fps in FPS:
            n = int(round(290.0 / (R.TILT_RATE / fps)))
            st = air(fps, vz=1100.0, tilt=(2, 2 + n, "w"))                           # 290 deg: lands nose down, a crash
            self.assertEqual(st.stamps, [], fps)

    def test_kickflip_backflip_and_360(self):
        for fps in FPS:
            ns = int(round(360.0 / (R.SPIN_RATE / fps))); nt = int(round(360.0 / (R.TILT_RATE / fps)))
            t0 = 3 + ns + 2
            st = air(fps, vz=1800.0, lmb=(0, 2), spin=(3, 3 + ns), tilt=(t0, t0 + nt, "s"), most=5.0)
            self.assertEqual((st.bad, st.crash, st.tricks), (0, 0, 1), fps)
            self.assertEqual(st.stamps, [["Kickflip", "Plus", "Backflip", "Plus", "360"]], fps)
            later = int(0.45 * fps)                                                  # with a second trick: the spin dropped
            st = air(fps, vz=1800.0, lmb=(0, 2), q=(later, later + 2), spin=(3, 3 + ns), tilt=(t0 + later, t0 + later + nt, "s"), most=5.0)
            self.assertEqual((st.bad, st.tricks), (0, 2), fps)
            self.assertEqual(st.stamps, [["Kickflip", "Plus", "ChristAir", "Plus", "Backflip"]], fps)


class StampGrindSimTest(unittest.TestCase):
    def test_fifty_fifty_to_the_end(self):
        import test_grind as TG
        for fps in FPS:
            st = TG.LedgeTest.start(None)
            TG.drive(st, TG.LEDGE, fps, 6.0, lambda t, st: TG.ollie_onto(t, st, rmb_from=0.5), until=lambda st: st.leave and not st.air)
            self.assertEqual((st.leave, st.crash), (1, 0), fps); self.assertGreaterEqual(st.last_grind, 1.0, fps)
            self.assertEqual(st.stamps, [["5050"]], fps)

    def test_balance_out_gives_none(self):
        import test_grind as TG
        for fps in FPS:
            st = TG.LedgeTest.start(None)
            keys = lambda t, st: {k: v for k, v in TG.ollie_onto(t, st, rmb_from=0.5).items() if k not in ("a", "d")}
            TG.drive(st, TG.LEDGE, fps, 4.0, keys, until=lambda st: st.crash > 0)
            self.assertEqual(st.leave, SM.WHY_BALANCE, fps); self.assertGreaterEqual(st.last_grind, 1.0, fps)
            self.assertEqual(st.stamps, [], fps)

    def test_short_grind_gives_none(self):
        import test_grind as TG
        for fps in FPS:
            st = TG.LedgeTest.start(None)
            def keys(t, st):
                k = TG.ollie_onto(t, st, rmb_from=0.5)
                if 1.0 <= t < 1.2: k["space"] = True                      # ollie off after about 0.4 s on the edge
                return k
            TG.drive(st, TG.LEDGE, fps, 3.0, keys, until=lambda st: st.leave and not st.air)
            self.assertEqual(st.leave, 3, fps); self.assertLess(st.last_grind, 1.0, fps)
            self.assertEqual(st.stamps, [], fps)

    def test_kickflip_into_a_fifty_fifty(self):
        import test_grind as TG
        for fps in FPS:
            st = TG.LedgeTest.start(None)
            keys = lambda t, st: dict(TG.ollie_onto(t, st, rmb_from=0.95), lmb=0.55 <= t < 0.58)     # kickflip right after the pop
            TG.drive(st, TG.LEDGE, fps, 6.0, keys, until=lambda st: st.leave and not st.air)
            self.assertEqual((st.tricks, st.grinds, st.leave, st.crash, st.bad), (1, 1, 1, 0, 0), fps)
            self.assertEqual(st.stamps, [["Kickflip", "Plus", "5050"]], fps)

    def test_kickflip_into_a_failed_grind_gives_none(self):
        import test_grind as TG
        for fps in FPS:
            st = TG.LedgeTest.start(None)
            keys = lambda t, st: dict({k: v for k, v in dict(TG.ollie_onto(t, st, rmb_from=0.95), lmb=0.55 <= t < 0.58).items() if k not in ("a", "d")},
                                      **({"d": 1.0} if st.grind else {}))                       # leaned off the edge
            TG.drive(st, TG.LEDGE, fps, 4.0, keys, until=lambda st: st.crash > 0)
            self.assertEqual((st.tricks, st.leave), (1, SM.WHY_BALANCE), fps); self.assertEqual(st.stamps, [], fps)

    def test_a_landed_jump_does_not_carry_into_a_later_grind(self):
        import test_grind as TG
        st = air(60.0, lmb=(0, 2))
        self.assertEqual((st.stamps, st.stamp_mask, st.stamp_spin), ([["Kickflip"]], 0, 0.0))     # counted afresh after the landing

    def test_manual_pressed_out_or_popped(self):
        import test_grind as TG
        for fps in FPS:
            st = S.Board((0.0, 0.0, 0.0), speed=500.0)
            TG.drive(st, S.World3D(), fps, 1.5, lambda t, st: dict(rmb=t < 0.1 or t >= 1.2, **TG.hold_balance(st)))
            self.assertEqual((st.hold, st.manuals), (R.HOLD_NONE, 1), fps)
            self.assertEqual(st.stamps, [["Manual"]], fps)
            st = S.Board((0.0, 0.0, 0.0), speed=500.0)                               # too short
            TG.drive(st, S.World3D(), fps, 0.8, lambda t, st: dict(rmb=t < 0.1 or t >= 0.5, **TG.hold_balance(st)))
            self.assertEqual((st.hold, st.stamps), (R.HOLD_NONE, []), fps)
            st = S.Board((0.0, 0.0, 0.0), speed=500.0)                               # nose manual, popped out after 1.1 s
            TG.drive(st, S.World3D(), fps, 1.6, lambda t, st: dict(rmb=t < 0.1, w=1.0 if t < 0.1 else 0.0, space=1.1 <= t < 1.2,
                                                                     **TG.hold_balance(st)))
            self.assertEqual(st.stamps[:1], [["NoseManual"]], fps)


if __name__ == "__main__":
    unittest.main()
