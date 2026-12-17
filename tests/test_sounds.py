"""Stage 7, the synthesis of the board's sounds (scripts/deadsk8/sound_synth.py) against its table (scripts/deadsk8/sound.py), as far as
numbers can judge them: one WAV per sound, 16-bit mono at RATE, lengths and peaks as stated, loops without a step at the seam, one-shots
from zero to zero, no offset, the same bytes every time, and each sound's energy roughly where its recipe puts it. How they sound
only the owner can judge."""
import os, sys, shutil, tempfile, unittest, wave, contextlib, io
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from deadsk8 import sound as SN
from deadsk8 import sound_synth as SY


def run(out):
    with contextlib.redirect_stdout(io.StringIO()) as buf: SY.main(out)
    return buf.getvalue()


def centroid(x):
    p = np.abs(np.fft.rfft(x)) ** 2; f = np.fft.rfftfreq(len(x), 1.0 / SN.RATE)
    return float((f * p).sum() / p.sum())


def rms(x): return float(np.sqrt(np.mean(x ** 2)))


class SoundSynthTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="ds_sounds_")
        cls.a, cls.b = os.path.join(cls.tmp, "a"), os.path.join(cls.tmp, "b")
        cls.out = run(cls.a); run(cls.b)
        cls.x, cls.fmt = {}, {}
        for s in SN.SOUNDS:
            w = wave.open(os.path.join(cls.a, SN.asset(s.name) + ".wav"))
            try:
                cls.fmt[s.name] = (w.getnchannels(), w.getsampwidth(), w.getframerate())
                cls.x[s.name] = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32767.0
            finally: w.close()

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_one_file_per_sound(self):
        self.assertEqual(sorted(os.listdir(self.a)), sorted("S_DS_%s.wav" % s.name for s in SN.SOUNDS))
        self.assertEqual(self.out.strip().splitlines()[-1], "SOUNDS OK %d" % len(SN.SOUNDS))
        self.assertEqual(set(SY.RECIPES), {s.name for s in SN.SOUNDS})

    def test_format_length_peak(self):
        for s in SN.SOUNDS:
            self.assertEqual(self.fmt[s.name], (1, 2, SN.RATE), s.name)
            x = self.x[s.name]
            self.assertEqual(len(x), int(round(s.seconds * SN.RATE)), s.name)
            self.assertLess(abs(np.max(np.abs(x)) - s.peak), 0.01 * s.peak, s.name)

    def test_no_offset(self):
        for s in SN.SOUNDS: self.assertLess(abs(np.mean(self.x[s.name])), 0.005, s.name)

    def test_one_shots_start_and_end_at_zero(self):
        for s in SN.SOUNDS:
            if not s.loop: self.assertEqual((self.x[s.name][0], self.x[s.name][-1]), (0.0, 0.0), s.name)

    def test_loops_close_without_a_step(self):
        for s in SN.SOUNDS:
            if not s.loop: continue
            x = self.x[s.name]
            self.assertLessEqual(abs(x[-1] - x[0]), np.percentile(np.abs(np.diff(x)), 99.0), s.name)
            n = int(0.02 * SN.RATE)                                 # the level around the seam is the loop's own
            lev = 20 * np.log10(rms(np.concatenate([x[-n:], x[:n]])) / rms(x))
            self.assertTrue(-6.0 < lev < 3.0, (s.name, lev))

    def test_same_bytes_every_time(self):
        for s in SN.SOUNDS:
            f = SN.asset(s.name) + ".wav"
            with open(os.path.join(self.a, f), "rb") as p, open(os.path.join(self.b, f), "rb") as q:
                self.assertEqual(p.read(), q.read(), s.name)

    def test_spectral_order(self):
        c = {name: centroid(self.x[name]) for name in ("Roll", "GrindRail", "GrindLedge", "Slide")}
        self.assertGreater(c["GrindRail"], c["GrindLedge"]); self.assertGreater(c["GrindLedge"], c["Slide"])
        self.assertLess(c["Roll"], c["GrindLedge"])

    def test_whoosh_is_soft(self):
        self.assertLess(rms(self.x["Whoosh"]), rms(self.x["Pop"]))


if __name__ == "__main__":
    unittest.main()
