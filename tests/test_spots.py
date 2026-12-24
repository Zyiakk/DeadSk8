"""Vehicle spots (scripts/deadsk8/spots.py, assets/gen/ds_bp_vspot.py, the caller's Scan Spots and the board's Racked / LookFixed /
FromSpot): the kernel against hand-made values, every kit case offline on the mirrors (test_mirror's evaluator plus the string nodes
of UE 4.27's KismetStringLibrary as they behave there), and the generated graphs."""
import math, os, re, sys, unittest
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(W, "scripts"), os.path.join(W, "assets", "gen")]
from deadsk8.paths import altui_dev
sys.path.insert(0, os.path.join(altui_dev(), "assets", "gen"))
from deadsk8 import spots as SP, look as L
from tests import test_mirror as TM
from tests.test_gen import funcs, vars_, text, calls, calls_self, sets, reaches


def _atoi(s): return SP._atoi(s)
def _cs(case): return case != "IgnoreCase"
def _find(SearchIn, Substring, bUseCase, bSearchFromEnd, StartPosition):
    a, b = (SearchIn, Substring) if bUseCase else (SearchIn.lower(), Substring.lower())
    return a.rfind(b) if bSearchFromEnd else a.find(b)


STR_NODES = {
    "FindSubstring": _find, "Left": lambda SourceString, Count: SourceString[:max(Count, 0)],
    "RightChop": lambda SourceString, Count: SourceString[max(Count, 0):],
    "GetSubstring": lambda SourceString, StartIndex, Length: SourceString[max(StartIndex, 0):max(StartIndex, 0) + max(Length, 0)],
    "Trim": lambda SourceString: SourceString.lstrip(), "TrimTrailing": lambda SourceString: SourceString.rstrip(),
    "ToLower": lambda SourceString: SourceString.lower(), "Len": lambda S: len(S),
    "StartsWith": lambda SourceString, InPrefix, SearchCase: (SourceString if _cs(SearchCase) else SourceString.lower()).startswith(InPrefix if _cs(SearchCase) else InPrefix.lower()),
    "EndsWith": lambda SourceString, InSuffix, SearchCase: (SourceString if _cs(SearchCase) else SourceString.lower()).endswith(InSuffix if _cs(SearchCase) else InSuffix.lower()),
    "Contains": lambda SearchIn, Substring, bUseCase, bSearchFromEnd: _find(SearchIn, Substring, bUseCase, bSearchFromEnd, -1) >= 0,
    "EqualEqual_StrStr": lambda A, B: A == B, "EqualEqual_StriStri": lambda A, B: A.lower() == B.lower(),
    "Conv_StringToInt": lambda InString: _atoi(InString), "Conv_IntToString": lambda InInt: str(InInt),
    "Concat_StrStr": lambda A, B: str(A) + str(B), "MultiplyMultiply_FloatFloat": lambda Base, Exp: Base ** Exp,
    "LessEqual_IntInt": lambda A, B: A <= B, "Less_IntInt": lambda A, B: A < B,
}


def _same(got, want):
    if isinstance(want, tuple): return all(abs(a - b) < 1e-4 for a, b in zip(got, want))
    if isinstance(want, bool): return bool(got) is want
    if isinstance(want, str): return got == want
    return got == want


class KernelTest(unittest.TestCase):
    def test_tags(self):
        self.assertEqual((SP.tag_key(" Color = #C83A2E "), SP.tag_val(" Color = #C83A2E ")), ("color", "#C83A2E"))
        self.assertEqual((SP.tag_key("VehicleSpot.DeadSk8"), SP.tag_val("VehicleSpot.DeadSk8")), ("", ""))
        self.assertEqual(SP.tag_val("Id=a=b"), "a=b")

    def test_pose(self):
        self.assertEqual([SP.spot_pose(v) for v in ("Rack", "RACK", "Ground", "Parked", "x", "")], [2, 2, 1, 1, 1, 1])

    def test_hex_is_the_engines_srgb_curve(self):
        self.assertTrue(SP.hex_ok("#C83A2E") and SP.hex_ok("c83a2e"))
        self.assertFalse(SP.hex_ok("#12345") or SP.hex_ok("12345g") or SP.hex_ok("#"))
        r, g, b = SP.hex_lin("#C83A2E")
        self.assertAlmostEqual(r, ((200 / 255 + 0.055) / 1.055) ** 2.4, 6)
        self.assertEqual(SP.hex_lin("#ffffff"), (1.0, 1.0, 1.0)); self.assertEqual(SP.hex_lin("#000000"), (0.0, 0.0, 0.0))
        self.assertAlmostEqual(SP.hex_lin("#0a0a0a")[0], 10 / 255 / 12.92, 9)        # the linear foot of the curve

    def test_deck(self):
        self.assertEqual([SP.deck_index(v) for v in ("3", "30", "100", "101", "0", "03", "-2", "3.0", "x")], [3, 30, 100, 0, 0, 0, 0, 0, 0])
        self.assertEqual(SP.deck_base("3"), "Deck_3"); self.assertEqual(SP.deck_base("my.png"), "my.png")
        for bad in ("../x.png", "a/b.png", "a\\b.png", "C:x.png"): self.assertEqual(SP.deck_base(bad), "", bad)
        self.assertTrue(SP.has_ext("A.JPG")); self.assertFalse(SP.has_ext("Deck_3"))

    def test_rack_centre(self):
        self.assertTrue(5.0 < SP.RACK_Z < 10.0)                   # half the board's height (board.bounds), cm


class MirrorTest(unittest.TestCase):
    def test_every_kit_case_offline(self):
        import ds_bp_vspot as VS
        fs = {f["name"]: f for f in VS.functions()}
        self.assertEqual(sorted(fs), sorted(SP.BP_FUNCS)); self.assertTrue(all(f.get("pure") for f in fs.values()))
        old = dict(TM.NODES); TM.NODES.update(STR_NODES)
        try:
            bad = []
            for fn, args, want in SP.kit_cases():
                got = TM.evaluate(fs[fn], args)
                if not _same(got, want): bad.append("%s%r -> %r, want %r" % (fn, args, got, want))
        finally:
            TM.NODES.clear(); TM.NODES.update(old)
        self.assertEqual(bad[:10], [], "%d deviations" % len(bad))

    def test_numbers_and_names_come_from_the_kernel(self):
        with open(os.path.join(W, "assets", "gen", "ds_bp_vspot.py")) as fh: src = fh.read()
        for c in ('"Deck_"', '".png"', '"0123456789abcdef"', '"VehicleSpot'): self.assertNotIn(c, src, c)


class GenTest(unittest.TestCase):
    def setUp(self):
        import ds_bp_board as BD, ds_bp_caller as CA
        self.BD = BD; self.board = BD.board_bp(); self.caller = CA.caller_bp(); self.cf = funcs(self.caller); self.bf = funcs(self.board)

    def test_scan_at_begin_play_by_tag(self):
        eg = self.caller["event_graph"]; self.assertIn('"function": "Scan Spots"', text(eg))
        f = self.cf["Scan Spots"]
        ga = calls(f, "GetAllActorsWithTag"); self.assertEqual([n["in"]["Tag"] for n in ga], [SP.SPOT_TAG])
        t = text(f)
        for k in ('"Conv_NameToString"', '"DS_TagKey"', '"DS_TagVal"', '"DS_SpotPose"', '"DS_SpotHexOk"', '"DS_SpotHex"', '"Spot Board"', '"Tags"'):
            self.assertIn(k, t)
        keys = sorted(n["in"]["B"] for n in calls(f, "EqualEqual_StrStr"))
        self.assertEqual(keys, ["color", "deck", "pose"])                 # keys arrive lower case (DS_TagKey)

    def test_spot_board_rack_and_ground(self):
        f = self.cf["Spot Board"]
        spawns = [n for n in f["graph"]["nodes"] if n["kind"] == "spawn"]
        self.assertEqual(len(spawns), 2)
        self.assertTrue(all(n["class"] == "/Game/Mod/DeadSk8/BP_DS_Board.BP_DS_Board_C" for n in spawns))
        self.assertTrue(calls(f, "LineTraceSingle")); self.assertTrue(calls(f, "GetActorUpVector"))
        racked = [n for n in sets(f, "Racked") if n["in"]["Racked"] == "true"]; self.assertEqual(len(racked), 1)
        self.assertEqual(len([n for n in f["graph"]["nodes"] if n.get("function") == "Dress Spot"]), 2)
        self.assertIn(repr(SP.RACK_Z), text(f))

    def test_dress_spot_fixes_the_look(self):
        f = self.cf["Dress Spot"]; t = text(f)
        for v in ("LookFixed", "FromSpot", "LookTex", "LookGrip", "LookDirty"): self.assertTrue(sets(f, v), v)
        self.assertTrue(calls_self(f, "Pic Tex")); self.assertIn('"DS_SpotDeck"', t); self.assertIn('"FileExists"', t)
        self.assertNotIn('"Sync Looks"', t)
        self.assertIn('"LookFixed"', text(self.cf["Sync Looks"]))

    def test_spot_without_picture_takes_an_own_one(self):
        """Play test 2026-12-18: Dead Ollie's rack showed the built-in deck though the folder held many own pictures."""
        f = self.cf["Dress Spot"]; t = text(f)
        own = [n["id"] for n in f["graph"]["nodes"] if n.get("function") == "Spot Own Pic"]; self.assertEqual(len(own), 1)
        pt = [n["id"] for n in f["graph"]["nodes"] if n.get("function") == "Pic Tex"][0]
        self.assertIn([own[0], pt], [ch[:2] for ch in f["graph"]["exec"]])            # always just before Pic Tex
        so = self.cf["Spot Own Pic"]; ts = text(so)
        for k in ('"SpOwnN"', '"SpNext"', '"Own Pic"', '"Percent_IntInt"', '"FileExists"'): self.assertIn(k, ts)
        self.assertTrue(sets(so, "SpPic")); self.assertTrue(sets(so, "SpNext"))
        op = self.cf["Own Pic"]; self.assertTrue(op.get("pure"))
        self.assertEqual(sorted(n["in"]["B"] for n in calls(op, "Concat_StrStr") if n["in"].get("B", "").startswith(".")), sorted(L.PIC_EXT))
        self.assertEqual(len(calls(op, "SelectString")), len(L.PIC_EXT))
        sc = self.cf["Scan Spots"]; self.assertTrue(sets(sc, "SpOwnN")); self.assertTrue(calls(sc, "RandomIntegerInRange"))

    def test_board_hangs_still_until_picked(self):
        self.assertTrue({"Racked", "LookFixed", "FromSpot"} <= vars_(self.board))
        eg = self.board["event_graph"]; t = text(eg); self.assertIn('"Racked"', t)
        idle = [n for n in eg["nodes"] if n.get("function") == "Idle Tick"][0]["id"]
        racked = {n["id"] for n in eg["nodes"] if n.get("var") == "Racked"}
        br = [n for n in eg["nodes"] if n["kind"] == "branch" and n["in"]["Condition"].lstrip("@").split(".")[0] in racked]
        self.assertEqual(len(br), 1); self.assertIn([br[0]["id"] + ":else", idle], [ch[:2] for ch in eg["exec"]])
        self.assertTrue([n for n in sets(self.bf["Start Pick"], "Racked") if n["in"]["Racked"] == "false"])

    def test_keys(self):
        fl = self.cf["Find Lying"]; self.assertIn('"Racked"', text(fl)); self.assertIn("Racks", [p["name"] for p in fl["inputs"]])
        rk = lambda f: [n["in"].get("Racks") for n in f["graph"]["nodes"] if n.get("function") == "Find Lying"]
        self.assertEqual(rk(self.cf["Call Board"]), ["false"]); self.assertEqual(rk(self.cf["Call Hold"]), ["true"])
        self.assertEqual(rk(self.cf["Use Press"]), ["true"])
        up = self.cf["Use Press"]
        self.assertTrue([n for n in sets(up, "Cmd") if n["in"]["Cmd"] == str(self.BD.CMD_PICK)])
        self.assertTrue(sets(up, "Carrier"))
        for f in ("Call Board", "Call Hold"): self.assertIn('"FromSpot"', text(self.cf[f]), f)

    def test_pure_mirrors_on_the_caller(self):
        for n in SP.BP_FUNCS: self.assertTrue(self.cf[n].get("pure"), n)


if __name__ == "__main__":
    unittest.main()
