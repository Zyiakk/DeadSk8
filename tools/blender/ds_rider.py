# blender -b --factory-startup --python-exit-code 1 --python tools/blender/ds_rider.py -- <fbx out dir> [--sheets <png dir>] [--draft]
"""Jodi's riding animations, posed by numbers (scripts/deadsk8/rider.py) on her kit rig: no animation of the game or of a mod goes in.
The rig is read at build time from AltUI's kit export ($EXTRACTED/kit/female.fbx, never in this repo); what is written is our own
keys as animation FBX files (armature only, the root never keyed):
  A_DS_Ride.fbx     pose.TOTAL frames: one block per shoe (pose.shoe_of), each block the clips of pose.CLIPS one after the other;
                    the feet are set for that shoe as the game would (foot and ball flattened by (1 - ratio), the sole `lift` thick)
  A_DS_Stumble.fbx  A_DS_Fall.fbx   the falls, for the highest heel like the game's own animations (the game sets the heels)
Checks (each stops the build), at the shoes CHECK_SHOES: soles of standing feet 0 .. SOLE_HIGH cm over the deck (model.deck_z) or the
ground, no skin under the ground, no foot in the deck; in the falls the same against the floor; the FBX round trip (joints within
0.5 cm, root unmoved, frame count). Stage 3: in the air clips (rider.AIR_CLIPS) the board's model moves under her (rider.Deck: the
pop's pitch, the flips, the shove-it, the grab's lift): her feet rest on it where they stand (DECK) and never go into it; the grab's
back hand reaches the toe-side edge (GRAB_REACH). --sheets renders her on the board's model (build/deadsk8/SM_DS_Board.fbx): the
stance around, the lean, the push, the brake, mount and dismount, the falls, the feet per shoe; stage 3 the crouch, the ollie and
landings, and each trick with the board in its trick pose. --draft: report the checks without stopping.
Stage 5: A_DS_Pick.fbx, A_DS_Carry.fbx, A_DS_Drop.fbx (rider.carry_clip, like the falls: her origin on the ground, the highest heel,
no curves); checked for the feet on the floor, her right wrist on the board's grip point (carry.py's keys, WRIST_TOL) from the grab
on and until the release, and the board's model never in her body (BOARD_TOL; her right hand holds it and is left out). --new with
--sheets renders only the stage 5 sheets (pick, carry, drop with the mount, manual, nosemanual).
0.2.0: the Christ clip (rider.christ_clip): the board comes off her feet into her left hand (rider.Deck of the trick's phase); checked
for her left wrist on the board's wrist point (ride.christ_wrist, WRIST_TOL) wherever the hand holds it, the board clear of her body
(BOARD_TOL, her left hand left out), her feet as in the other air clips, and held, her grip (christ_grip: finger tips on the grip,
thumb tip on the bottom, GRIP_GAP); --christ with --sheets renders only christ.png.
Prints RIDER OK frames=<TOTAL> falls=2."""
import json, math, os, sys
import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "scripts")); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from deadsk8 import pose as PO, rider as RD, model as M, board as B, names, carry as CA
from deadsk8.paths import altui_dev, extracted
ALTUI = altui_dev()
sys.path[:0] = [os.path.join(ALTUI, "assets", "anim", "blender"), os.path.join(ALTUI, "assets", "anim")]
import animlib
import ds_rig as DR
from ds_rig import R, E

ARGS = sys.argv[sys.argv.index("--") + 1:]
DRAFT = "--draft" in ARGS
CHRIST_ONLY = "--christ" in ARGS             # --sheets: only the Christ Air's sheet
NEW_ONLY = "--new" in ARGS                   # --sheets: only the stage 5 sheets (pick, carry, drop, manual, nosemanual)
CHECK_SHOES = ((0.0, 0.0), (0.5, 4.0), (1.0, 0.0), (1.0, 12.0))
SOLE_LOW, SOLE_HIGH = -0.3, 2.0      # cm: a standing sole's lowest point over its surface (the skin's blend may sink it a few mm)
SKIN_LOW = 0.5                       # cm a skin point may sink under the ground (skin blending at a lying hip)
SEAT_CM = B.SEAT[2] * 100.0
TIP_CLEAR = 1.0                      # cm a foot rests above a tipped deck (held pose): the foot's sample points are sparse on a slope
MANUAL_CLEAR = 0.5                   # cm the same in the manuals (stage 5: the soles flush, no visible float; the slides need the 1 cm)
MANUAL_FLOAT = 1.5                   # cm: stage 5, the highest a manual's sole half may float over the tipped deck
GRAB_REACH = 8.0                     # cm: the grab's back wrist at most this far from its target over the toe-side edge (plus the shoe's raise)
WRIST_TOL = 3.0                      # cm: stage 5, her right wrist at most this far from the board's grip point while she holds it
BOARD_TOL = 1.0                      # cm: stage 5, the board's model at most this deep in her body (or her skin in it), the right hand left out
CARRY_ANIMS = {"Pick": names.ANIM_PICK, "Carry": names.ANIM_CARRY, "Drop": names.ANIM_DROP}


def deck_top(x, y):
    """Deck top at rig (x, y) cm, in rig z (cm over the seat). Rig -Y is the board's right (+y)."""
    return (M.deck_z(x / 100.0, -y / 100.0) - B.SEAT[2]) * 100.0


def surface(x, y, ground, deck=None):
    """The surface under (x, y): with a moving board (in the air) only that board, else the deck at rest or the ground."""
    if deck is not None:
        t = deck.top(x, y); return -1e9 if t is None else t
    if ground == RD.GROUND and RD.on_deck(x, y): return deck_top(x, y)
    return ground


class Shoe:
    """A shoe's numbers for the poses: ratio, lift, the sole's height L under the bare foot's lowest point (the lift; in the falls
    the game's standing foot: the bare sole ANKLE_REST under the ankle) and the raise of her body against a flat bare foot."""

    def __init__(self, ratio, lift, fall=False):
        self.ratio, self.fall = ratio, fall
        flat = DR.feet(0.0, 0.0, RD.FLAT_FOOT, RD.FLAT_BALL)[2]
        here = DR.feet(ratio, 0.0, RD.FLAT_FOOT, RD.FLAT_BALL)[2]
        if fall: self.L = RD.ANKLE_REST - here; self.raise_z = 0.0; self.ground = RD.FLOOR
        else: self.L = lift; self.raise_z = here + lift - flat; self.ground = RD.GROUND


def foot_set(shoe, f, deck=None, slope=0.0):
    """(foot rotation, ball rotation, ankle position) of a foot (x, y, z, yaw, tilt) for a shoe: the lowest bare point at z + L, raised
    where any point of the foot would go into the deck or the ground; stage 4: on a moving deck a foot at DECK rests on it (also lower
    than at rest), tipped by `slope` (pose key slope_<s>) to lie flush on a tipped deck."""
    x, y, z, yaw, tilt = f
    qf, qb, az, pts = DR.feet(shoe.ratio, 0.0, RD.FLAT_FOOT, RD.FLAT_BALL, tilt, yaw, slope=slope)
    ankle = z + az + shoe.L
    on = max(surface(x + p.x, y + p.y, shoe.ground, deck) + shoe.L - p.z for p in pts)
    if deck is not None and abs(z - RD.DECK) < 1e-6 and on > -1e8:                   # stage 4: on the moving deck, also down
        return qf, qb, Vector((x, y, on + tip_clear(getattr(deck, "hold", 0))))
    return qf, qb, Vector((x, y, max(ankle, on)))


def tip_clear(hold):
    from deadsk8 import ride as RI
    if not hold: return 0.0
    return MANUAL_CLEAR if hold in (RI.HOLD_MANUAL, RI.HOLD_NOSE) else TIP_CLEAR


def rig_params(pose, shoe, deck=None):
    """A rider.py pose -> the solver's parameters (ds_rig.Rig.solve)."""
    up = Vector((0.0, 0.0, shoe.raise_z * (1.0 - pose["free"])))      # 0.2.0: the Christ Air's free feet take the raise off
    yaw, pitch, roll = pose["prot"]
    Pm = {"pos": Vector(pose["pel"]) + up, "body": R((0, 0, 1), yaw) @ R((1, 0, 0), pitch) @ R((0, 1, 0), roll)}
    sy, sp, sr = pose["spine"]
    Pm["spine"] = [(sp * w, sr * w, sy * w) for w in DR.SPINE_SHARE]
    Pm["neck"] = (pose["neck"][1], 0.0, pose["neck"][0]); hy, hp, hr = pose["head"]; Pm["head"] = (hp, hr, hy)
    for k in ("clav", "hand_chest", "hand_abs", "hand_w", "pole", "roll", "flex", "fingers", "ankle", "kpole", "foot_q", "ball_q", "foot_rel"):
        Pm[k] = {}
    for s, sg in (("l", 1.0), ("r", -1.0)):
        Pm["clav"][s] = pose["clav_" + s]; Pm["hand_chest"][s] = Vector(pose["hand_" + s])
        ax, ay, az, w = pose["habs_" + s]; Pm["hand_abs"][s] = Vector((ax * sg, ay, az)); Pm["hand_w"][s] = w   # mesh space: a point of the board or the ground
        Pm["pole"][s] = Vector(pose["elb_" + s]); Pm["roll"][s] = pose["roll_" + s]; Pm["flex"][s] = pose["flex_" + s]
        c = pose["curl_" + s]; Pm["fingers"][s] = (c, c * 1.2, c * 0.8); Pm.setdefault("thumb", {})[s] = pose["thumb_" + s]
        qf, qb, ank = foot_set(shoe, pose["foot_" + s], deck, pose["slope_" + s])
        Pm["ankle"][s] = Vector((ank.x * sg, ank.y, ank.z)); Pm["kpole"][s] = Vector(pose["knee_" + s])
        Pm["foot_q"][s] = qf; Pm["ball_q"][s] = qb; Pm["foot_rel"][s] = pose["frel_" + s]
    return Pm


# ------------------------------------------------------------------------------------------------------------- build
def new_action(rig, name):
    act = bpy.data.actions.new(name); rig.arm.animation_data_create(); rig.arm.animation_data.action = act
    return act


def use(rig, act):
    rig.arm.animation_data.action = act
    if act.slots: rig.arm.animation_data.action_slot = act.slots[0]
    sc = bpy.context.scene; r = act.frame_range; sc.frame_start, sc.frame_end = int(r[0]), int(r[1])


def build(rig, decks):
    acts = {}
    act = new_action(rig, names.ANIM_RIDE.rsplit("/", 1)[1]); blk = RD.block()
    for i in range(PO.SHOES):
        shoe = Shoe(*PO.shoe_of(i))
        for j, p in enumerate(blk): rig.key(rig_params(p, shoe, decks[j]), i * PO.BLOCK + j)
    acts["Ride"] = act
    for name, n in PO.FALLS:
        act = new_action(rig, {"Stumble": names.ANIM_STUMBLE, "Fall": names.ANIM_FALL}[name].rsplit("/", 1)[1]); shoe = Shoe(1.0, 0.0, True)
        for j, p in enumerate(RD.fall_clip(name)): rig.key(rig_params(p, shoe), j)
        acts[name] = act
    acts.update(build_carry(rig))
    sc = bpy.context.scene; sc.render.fps, sc.render.fps_base = PO.FPS, 1.0
    return acts


def build_carry(rig):
    """Stage 5: A_DS_Pick, A_DS_Carry, A_DS_Drop for the highest heel (the game sets the heels), her origin on the ground."""
    acts = {}; shoe = Shoe(1.0, 0.0, True)
    for name, _ in RD.CARRY_CLIPS:
        act = new_action(rig, CARRY_ANIMS[name].rsplit("/", 1)[1])
        for j, p in enumerate(RD.carry_clip(name)): rig.key(rig_params(p, shoe), j)
        acts[name] = act
    return acts


# ------------------------------------------------------------------------------------------------------------- checks
def check_board(fp_of, p, shoe, deck, tag, j, out):
    """In the air: no sole point inside the moving board (between its bottom and top), standing feet resting on it."""
    bad = []
    for s in "lr":
        fp = fp_of(s); into, gap = -99.0, 99.0
        for q in fp:
            z = q.z - shoe.L; t, b = deck.top(q.x, q.y), deck.bottom(q.x, q.y)
            if t is None: continue
            if z > b - 1.0: into = max(into, t - z)
            gap = min(gap, z - t)
        out["board_into"] = max(out.get("board_into", -99.0), into)
        if into > -SOLE_LOW: bad.append("%s frame %d: foot_%s goes %.1f cm into the moving board" % (tag, j, s, into))
        if RD.standing(p, s, shoe.ground) == "deck":
            lo, hi = out.get("sole_board", (99.0, -99.0)); out["sole_board"] = (min(lo, gap), max(hi, gap))
            if not SOLE_LOW <= gap <= SOLE_HIGH: bad.append("%s frame %d: standing foot_%s sole %.2f cm over the moving board" % (tag, j, s, gap))
    return bad


def check_frames(body, sides, poses, frame0, shoe, tag, out, decks=None):
    """Soles of standing feet against their surface, skin against the ground, feet against the deck, over a run of frames; frames with
    a moving board (decks[j]) against that board instead (in the air: no ground)."""
    sc = bpy.context.scene; bad = []
    for j, p in enumerate(poses):
        sc.frame_set(frame0 + j); pts = DR.skin(body)
        if decks and decks[j] is not None:
            bad += check_board(lambda s: [pts[i] for i in sides[s]], p, shoe, decks[j], tag, j, out); continue
        lowest = min(sides["body"], key=lambda i: pts[i].z); low_body = pts[lowest].z - shoe.ground
        out["skin_low"] = min(out.get("skin_low", 99.0), low_body)
        if low_body < -SKIN_LOW: bad.append("%s frame %d: her %s is %.1f cm under the ground" % (tag, j, sides["dom"][lowest], -low_body))
        for s in "lr":
            fp = [pts[i] for i in sides[s]]
            low_foot = min(q.z for q in fp) - shoe.L - shoe.ground
            out["foot_low"] = min(out.get("foot_low", 99.0), low_foot)
            if low_foot < SOLE_LOW: bad.append("%s frame %d: foot_%s is %.1f cm under the ground" % (tag, j, s, -low_foot))
            if shoe.ground == RD.GROUND:
                into = max([deck_top(q.x, q.y) - (q.z - shoe.L) for q in fp if RD.on_deck(q.x, q.y)] or [-99.0])
                out["deck_into"] = max(out.get("deck_into", -99.0), into)
                if into > -SOLE_LOW: bad.append("%s frame %d: foot_%s goes %.1f cm into the deck" % (tag, j, s, into))
            where = RD.standing(p, s, shoe.ground)
            if where:
                gap = min([q.z - shoe.L - surface(q.x, q.y, shoe.ground if where == "ground" else RD.GROUND) for q in fp
                          if where == "ground" or RD.on_deck(q.x, q.y)] or [99.0])
                key = "sole_" + where
                lo, hi = out.get(key, (99.0, -99.0)); out[key] = (min(lo, gap), max(hi, gap))
                if not SOLE_LOW <= gap <= SOLE_HIGH: bad.append("%s frame %d: standing foot_%s sole %.2f cm over the %s" % (tag, j, s, gap, where))
    return bad


def manual_feet(body, sides, frame0, shoe, decks, out, bad):
    """Stage 5: in the manuals (barefoot) each sole lies flush on the tipped deck: the lowest gap of its nose-side and of its tail-side
    half (split at the ankle along the board) both between SOLE_LOW and MANUAL_FLOAT."""
    sc = bpy.context.scene
    for name in ("Manual", "NoseManual"):
        s0 = PO.clip_start(name)
        for j in range(PO.BAL_FRAMES):
            sc.frame_set(frame0 + s0 + j); pts = DR.skin(body); deck = decks[s0 + j]
            for s in "lr":
                fp = [pts[i] for i in sides[s]]; ax = sum(q.x for q in fp) / len(fp)
                for half, sel in (("nose", lambda q: q.x >= ax), ("tail", lambda q: q.x < ax)):
                    g = min([q.z - shoe.L - deck.top(q.x, q.y) for q in fp if sel(q) and deck.top(q.x, q.y) is not None] or [99.0])
                    k = "%s_%s_%s" % (name, s, half); lo, hi = out.get(k, (99.0, -99.0)); out[k] = (min(lo, g), max(hi, g))
                    if not SOLE_LOW <= g <= MANUAL_FLOAT:
                        bad.append("%s frame %d: foot_%s's %s half %.2f cm over the tipped deck" % (name, j, s, half, g))


def grab_reach(rig, frame0):
    """cm between the back wrist and its target at the grab's held frame."""
    bpy.context.scene.frame_set(frame0 + PO.clip_start("Grab") + (PO.clip_frames("Grab") - 1) // 2)
    ax, ay, az, _ = RD.GRAB_HOLD["habs_r"]
    w = rig.arm.pose.bones["hand_r"].head
    return (Vector((w.x, w.y, w.z)) - Vector((ax, ay, az))).length          # habs x is absolute (rig_params mirrors it twice)


def carry_keys(name, j):
    """(origin, rotator) of the board in her UE mesh space at frame j of a stage 5 clip (carry.py), and whether her hand holds it."""
    t = j / float(CA.FPS)
    if name == "Pick": return (CA.pick_loc(t), CA.pick_rot(t)) if j >= CA.PICK_GRAB else CA.LYING, j >= CA.PICK_GRAB
    if name == "Drop": return (CA.drop_loc(t), CA.drop_rot(t)), j <= CA.DROP_REL
    return (CA.pick_loc(CA.PICK_T), CA.pick_rot(CA.PICK_T)), True


def is_right_hand(d): return is_hand(d, "r")


def is_hand(d, s): return d == "hand_" + s or (d.endswith("_" + s) and d.split("_")[0] in DR.FINGERS)


GRIP_GAP = (-0.5, 2.5)               # cm: 0.2.0, at the held Christ Air her finger tips over the grip, her thumb tip under the bottom


def christ_grip(rig, j):
    """0.2.0: where her left finger tips (index .. pinky) and thumb tip lie against the held board at frame j of the Christ clip:
    {name: (gap, inside)} with gap = cm over the deck top (fingers) or under the deck bottom (thumb) at that spot of the model, inside
    = over the board's outline past the held (toe-side) edge. The edge sits in the web of her hand: fingers on one face, thumb on the
    other."""
    from deadsk8 import ride as RI
    r, loc = RD.deck_tf(RD.deck_of("Christ", j)); ax = RI.rot_axes(r); res = {}
    for f in ("index", "middle", "ring", "pinky", "thumb"):
        v = rig.arm.pose.bones["%s_03_l" % f].tail
        b = (v.x - loc[0], -v.y - loc[1], v.z + SEAT_CM - loc[2])                  # rig -> the board's frame -> the model's
        q = [sum(ax[i][k] * b[k] for k in range(3)) for i in range(3)]
        y = max(min(q[1] / 100.0, M.HALF_W), -M.HALF_W)
        top, bot = M.deck_z(q[0] / 100.0, y) * 100.0, M.deck_bottom(q[0] / 100.0, y) * 100.0
        res[f] = ((bot - q[2]) if f == "thumb" else (q[2] - top), RD.on_deck(q[0], q[1]))
    return res


def christ_checks(rig, body, sides, board, frame0, shoe, out, bad):
    """0.2.0: in the Christ clip her left wrist on the board's wrist point (rider.christ_wrist) where the keys hold it (weight 1),
    and the board (placed as Deck Pose has it) clear of her body, the left hand left out, in the frames her feet are off it."""
    sc = bpy.context.scene; hand = [is_hand(d, "l") for d in sides["dom"]]; DR_dom[:] = sides["dom"]
    s0 = PO.clip_start("Christ"); tag = "shoe %.1f/%.0f Christ" % (shoe.ratio, shoe.L if not shoe.fall else 0.0)
    wr, cl = 0.0, 99.0
    for j, p in enumerate(RD.christ_clip()):
        sc.frame_set(frame0 + s0 + j)
        if p["habs_l"][3] >= 1.0 - 1e-6:
            w = rig.arm.pose.bones["hand_l"].head; d = (Vector((w.x, w.y, w.z)) - Vector(p["habs_l"][:3])).length; wr = max(wr, d)
            if d > WRIST_TOL: bad.append("%s frame %d: the left wrist is %.1f cm from the board" % (tag, j, d))
        if any(RD.standing(p, s) == "deck" for s in "lr"): continue      # her feet on it: check_board has them (a shoe's sole between)
        place_board(board, RD.deck_of("Christ", j)); bpy.context.view_layer.update()
        who = []; c = board_clear(board, body, hand, DR.skin(body), who); cl = min(cl, c)
        if c < -BOARD_TOL: bad.append("%s frame %d: %s by %.1f cm" % (tag, j, who[0], -c))
    place_board(board, None)
    out["christ_wrist"] = wr; out["christ_clear"] = cl
    mid = (PO.clip_frames("Christ") - 1) // 2; sc.frame_set(frame0 + s0 + mid)
    for f, (gap, inside) in christ_grip(rig, mid).items():
        lo, hi = out.get("christ_grip", (99.0, -99.0)); out["christ_grip"] = (min(lo, gap), max(hi, gap))
        if not (inside and GRIP_GAP[0] <= gap <= GRIP_GAP[1]):
            bad.append("%s held: the %s tip is %.1f cm off the board's %s face%s" % (tag, f, gap, "bottom" if f == "thumb" else "top",
                                                                                     "" if inside else ", outside its edge"))


def board_clear(board, body, hand, pts, who=None):
    """cm the board's model is clear of her skin (negative: how deep one is in the other), her right hand left out (it holds the
    board): the board's vertices against her skin, where the nearest skin is not her right hand's, and her skin's vertices near the
    board against the board's model, both signed by the nearest face's normal. who: a list that gets the deepest part's name."""
    bv = board_verts(board); polys = [list(p.vertices) for p in body.data.polygons]
    in_hand = [any(hand[i] for i in p) for p in polys]
    skin_t = BVHTree.FromPolygons(pts, polys); board_t = BVHTree.FromPolygons(bv, [list(p.vertices) for p in board.data.polygons])
    reach = 6.0; worst, part = -reach, ""
    for p in bv:
        loc, n, i, d = skin_t.find_nearest(p, reach)
        if loc is None or in_hand[i]: continue
        d = d if (p - loc).dot(n) < 0.0 else -d
        if d > worst: worst, part = d, "board in " + DR_dom[polys[i][0]]
    lo = Vector([min(v[i] for v in bv) - 3.0 for i in range(3)]); hi = Vector([max(v[i] for v in bv) + 3.0 for i in range(3)])
    for k, p in enumerate(pts):
        if hand[k] or not all(lo[j] <= p[j] <= hi[j] for j in range(3)): continue
        loc, n, _, d = board_t.find_nearest(p, reach)
        if loc is None: continue
        d = d if (p - loc).dot(n) < 0.0 else -d
        if d > worst: worst, part = d, DR_dom[k] + " in the board"
    if who is not None: who.append(part)
    return -worst


DR_dom = []          # her skin's dominant groups (checks fills it)


def board_verts(board):
    m = board.matrix_world
    return [m @ v.co * 100.0 for v in board.data.vertices]


def checks_carry(rig, body, acts, sides, board, res, bad):
    """Stage 5: the feet on the floor (as the falls), her right wrist on the grip point while she holds the board, the board clear of
    her body on every frame."""
    hand = [is_right_hand(d) for d in sides["dom"]]; sc = bpy.context.scene; DR_dom[:] = sides["dom"]
    for name, _ in RD.CARRY_CLIPS:
        use(rig, acts[name]); out = {}; poses = RD.carry_clip(name)
        bad += check_frames(body, sides, poses, 0, Shoe(1.0, 0.0, True), name, out)
        wr, cl = 0.0, 99.0
        for j in range(len(poses)):
            (loc, rot), held = carry_keys(name, j)
            sc.frame_set(j); place_carry(board, loc, rot)
            if held:
                g = CA.key_value(CA.DROP_KEYS if name == "Drop" else CA.PICK_KEYS, 1, CA.PICK_T if name == "Carry" else j / float(CA.FPS))
                w = rig.arm.pose.bones["hand_r"].head; d = (Vector((w.x, w.y, w.z)) - Vector((g[0], -g[1], g[2]))).length
                wr = max(wr, d)
                if d > WRIST_TOL: bad.append("%s frame %d: the right wrist is %.1f cm from the grip" % (name, j, d))
            who = []; c = board_clear(board, body, hand, DR.skin(body), who); cl = min(cl, c)
            if c < -BOARD_TOL: bad.append("%s frame %d: %s by %.1f cm" % (name, j, who[0], -c))
        out["wrist"] = wr; out["board_clear"] = cl; res[name] = out


def checks(rig, body, acts, dom, decks, board):
    foot = lambda d: d.startswith(("foot", "ball"))          # the kit's groups footWeight_L, ballWeight_L ...
    sides = {s: [i for i, d in enumerate(dom) if foot(d) and d.lower().endswith("_" + s)] for s in "lr"}
    sides["body"] = [i for i, d in enumerate(dom) if not foot(d)]; sides["dom"] = dom
    res = {}; bad = []; blk = RD.block()
    use(rig, acts["Ride"])
    for ratio, lift in CHECK_SHOES:
        out = {}; i = PO.shoe(ratio, lift)
        shoe = Shoe(ratio, lift)
        bad += check_frames(body, sides, blk, i * PO.BLOCK, shoe, "shoe %.1f/%.0f" % (ratio, lift), out, decks)
        out["grab_reach"] = grab_reach(rig, i * PO.BLOCK); out["raise"] = shoe.raise_z
        if (ratio, lift) == (0.0, 0.0):
            mf = {}; manual_feet(body, sides, i * PO.BLOCK, shoe, decks, mf, bad); res["manual feet"] = mf
        christ_checks(rig, body, sides, board, i * PO.BLOCK, shoe, out, bad)
        # a heel raises her body, the board stays: the hand ends that much higher
        if out["grab_reach"] > GRAB_REACH + shoe.raise_z: bad.append("shoe %.1f/%.0f: the grab's wrist is %.1f cm from the edge" % (ratio, lift, out["grab_reach"]))
        res["shoe %.1f/%.0f" % (ratio, lift)] = out
    for name, _ in PO.FALLS:
        use(rig, acts[name]); out = {}
        bad += check_frames(body, sides, RD.fall_clip(name), 0, Shoe(1.0, 0.0, True), name, out); res[name] = out
    checks_carry(rig, body, acts, sides, board, res, bad)
    for k, v in res.items():
        print("RIDER CHECK %-14s %s" % (k, " ".join("%s=%s" % (a, ("%.2f..%.2f" % b) if isinstance(b, tuple) else "%.2f" % b) for a, b in sorted(v.items()))))
    for b in bad[:40]: print("RIDER BAD " + b)
    if bad and not DRAFT: raise RuntimeError("%d pose checks failed, first: %s" % (len(bad), bad[0]))
    res["_sides"] = sides
    return res


# ------------------------------------------------------------------------------------------------------------- sheets
def sheet(files, cols, path):
    import numpy as np
    tiles = []
    for f in files:
        im = bpy.data.images.load(f); w, h = im.size
        a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); tiles.append(a.reshape(h, w, 4)[::-1]); bpy.data.images.remove(im)
    h, w = tiles[0].shape[:2]; rows = (len(tiles) + cols - 1) // cols
    out = np.ones((rows * h + (rows - 1) * 6, cols * w + (cols - 1) * 6, 4), np.float32)
    for i, t in enumerate(tiles):
        r, c = divmod(i, cols); out[r * (h + 6):r * (h + 6) + h, c * (w + 6):c * (w + 6) + w] = t
    im = bpy.data.images.new("sheet", out.shape[1], out.shape[0], alpha=True)
    im.pixels.foreach_set(out[::-1].ravel()); im.filepath_raw = path; im.file_format = "PNG"; im.save()
    bpy.data.images.remove(im)


def load_board():
    path = os.path.join(names.build_dir(REPO), "SM_DS_Board.fbx")
    if not os.path.exists(path): raise RuntimeError("the board's model is missing: %s (tools/blender/ds_board.py)" % path)
    before = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]; ob = next(o for o in new if o.type == "MESH")
    for o in new:
        if o is not ob: bpy.data.objects.remove(o, do_unlink=True)
    ob.parent = None; bpy.context.view_layer.update()
    ob["m0"] = [list(r) for r in ob.matrix_world]                                      # the board at rest, origin on the ground
    ob.matrix_world = Matrix.Translation((0.0, 0.0, -B.SEAT[2])) @ ob.matrix_world   # deck top on the rig's origin
    colours = {"Grip": (0.05, 0.05, 0.06, 1), "Wood": (0.72, 0.5, 0.28, 1), "Deck": (0.78, 0.22, 0.16, 1), "Metal": (0.62, 0.63, 0.66, 1), "Wheel": (0.9, 0.86, 0.7, 1),
               "Bush": (0.9, 0.3, 0.08, 1)}
    for sl in ob.material_slots:
        sl.material.diffuse_color = colours.get(sl.material.name.split(".")[0], (0.5, 0.5, 0.5, 1))
    bpy.context.view_layer.update()
    bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    print("RIDER board bounds x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f" % (min(v.x for v in bb), max(v.x for v in bb), min(v.y for v in bb),
          max(v.y for v in bb), min(v.z for v in bb), max(v.z for v in bb)))
    return ob


def place_board(board, deck):
    """The board's model as Ride Tick shows it at (kind, phase, pop time): ride.deck_rot / deck_loc (Unreal, cm, y right) turned into
    Blender (m, y left), on the rig's origin like load_board; None: at rest."""
    m0 = Matrix([list(r) for r in board["m0"]])
    d = Matrix.Identity(4)
    if deck is not None:
        from deadsk8 import ride as RI
        r, loc = RD.deck_tf(deck); ax = RI.rot_axes(r)
        sg = (1.0, -1.0, 1.0)
        for i in range(3):
            for j in range(3): d[i][j] = sg[i] * ax[j][i] * sg[j]
            d[i][3] = sg[i] * loc[i] / 100.0
    board.matrix_world = Matrix.Translation((0.0, 0.0, -B.SEAT[2])) @ d @ m0


def place_carry(board, origin, rot):
    """Stage 5: the board's model at (origin, rotator) in her UE mesh space (carry.py: cm, +Y her facing, +X her left) in the rig of
    the carry clips (Blender, m: (x, -y, z), her origin on the ground): M R M with M = diag(1, -1, 1), no seat shift."""
    from deadsk8 import ride as RI
    m0 = Matrix([list(r) for r in board["m0"]]); ax = RI.rot_axes(rot); sg = (1.0, -1.0, 1.0); d = Matrix.Identity(4)
    for i in range(3):
        for j in range(3): d[i][j] = sg[i] * ax[j][i] * sg[j]
        d[i][3] = sg[i] * origin[i] / 100.0
    board.matrix_world = d @ m0


def shoe_soles(body, spec):
    """For the feet close-ups: a schematic shoe sole (dark slab, `lift` thick) under each bare foot's lowest part, so a raised foot
    reads as standing on its shoe. Not a model of any shoe; the game's shoe meshes do this in the game."""
    sides, lift = spec
    if lift <= 0.0: return []
    pts = DR.skin(body); obs = []
    mat = bpy.data.materials.get("sole") or bpy.data.materials.new("sole"); mat.diffuse_color = (0.12, 0.1, 0.1, 1)
    for s in "lr":
        fp = [pts[i] for i in sides[s]]; low = min(p.z for p in fp)
        base = [p for p in fp if p.z < low + 2.5]
        cx = sum(p.x for p in base) / len(base); cy = sum(p.y for p in base) / len(base)
        r = max(math.hypot(p.x - cx, p.y - cy) for p in base)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=max(r, 3.0) / 100.0, depth=lift / 100.0,
                                            location=(cx / 100.0, cy / 100.0, (low - lift / 2.0) / 100.0))
        o = bpy.context.active_object; o.data.materials.append(mat); obs.append(o)
    return obs


def grind_props():
    """Stage 4 sheets: what the board grinds on, in rig space (m; the board's origin, its wheels' plane, at z = GROUND / 100): a ledge
    under the board's middle line (50-50: the top at the wheels' plane, on the heel side), a rail across under the deck's middle
    (boardslide: its top at the deck's underside), ledges with their edge under the deck's middle on the nose or the tail side
    (tipped boardslides: the top level with the edge)."""
    from deadsk8 import ride as RI
    g = RD.GROUND / 100.0; under = g + RI.DECK_BOT_Z / 100.0
    mat = bpy.data.materials.new("concrete"); mat.diffuse_color = (0.62, 0.6, 0.56, 1)
    steel = bpy.data.materials.new("steel"); steel.diffuse_color = (0.35, 0.36, 0.4, 1)

    def box(name, x0, x1, y0, y1, z1):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=((x0 + x1) / 2, (y0 + y1) / 2, (z1 - 0.9) / 2))
        o = bpy.context.active_object; o.scale = (x1 - x0, y1 - y0, z1 + 0.9); o.name = name; o.data.materials.append(mat); return o
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.03, depth=1.6, location=(0.0, 0.0, under - 0.03), rotation=(math.pi / 2, 0.0, 0.0))
    rail = bpy.context.active_object; rail.data.materials.append(steel)
    return {"ledge_fifty": box("lf", -1.2, 1.2, 0.0, 0.6, g), "rail_slide": rail, "ledge_nose": box("ln", 0.0, 0.9, -0.7, 0.7, under),
            "ledge_tail": box("lt", -0.9, 0.0, -0.7, 0.7, under)}


def sheets(rig, body, acts, out, sides, board):
    sc = bpy.context.scene; sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "MATERIAL"; sc.display.shading.show_cavity = True; sc.display.shading.show_shadows = True
    sc.render.resolution_x, sc.render.resolution_y = 520, 520
    sc.world = bpy.data.worlds.new("w"); sc.world.color = (0.55, 0.6, 0.66)
    clay = bpy.data.materials.new("clay"); clay.diffuse_color = (0.8, 0.62, 0.52, 1); body.data.materials.clear(); body.data.materials.append(clay)
    gm = bpy.data.materials.new("ground"); gm.diffuse_color = (0.42, 0.42, 0.4, 1)
    bpy.ops.mesh.primitive_plane_add(size=8.0); ground = bpy.context.active_object; ground.data.materials.append(gm)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 40
    views = os.path.join(out, "views"); os.makedirs(views, exist_ok=True)

    def shot(tag, frame, az, el=12.0, dist=2.6, tgt=(0.0, 0.0, 0.6), lens=40, ride=True, soles=None, deck=None, low=False, carry=None):
        """One view: azimuth 0 = camera in front of her (-Y, the toe side), 90 = at the nose (+X), 180 behind her. low: the ground
        well under the board (it stands on a ledge or a rail). carry: stage 5, the board at (origin, rotator) of carry.py (her origin
        on the ground)."""
        ground.location.z = (-0.9 if low else RD.GROUND / 100.0) if ride else 0.0; board.hide_render = not (ride or carry)
        if carry: place_carry(board, *carry)
        else: place_board(board, deck)
        sc.frame_set(frame); t = Vector(tgt)
        made_soles = shoe_soles(body, soles) if soles else []
        a, e = math.radians(az), math.radians(el)
        cam.location = t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist
        cam.rotation_euler = (t - cam.location).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = lens
        f = os.path.join(views, tag + ".png"); sc.render.filepath = f; bpy.ops.render.render(write_still=True)
        for o in made_soles: bpy.data.objects.remove(o, do_unlink=True)
        return f

    made = []
    use(rig, acts["Ride"]); s0 = 0                         # barefoot block
    st = PO.clip_start
    stance = s0 + st("Lean") + 10
    # 0.2.0: the Christ Air: in (0..6), held (6), out (6..12) from the front (toe side), the nose, behind her and the tail; a high view;
    # close at the hand on the held board from the front and behind; the held cross at the highest heel
    n = PO.clip_frames("Christ"); fr = (0, 2, 3, 4, 5, 6, 8, 10, 12); c0 = s0 + st("Christ"); ct = (0.0, 0.0, 0.85)
    dk = lambda f: RD.deck_of("Christ", f)
    files = []
    for az, el in ((0, 10), (90, 10), (180, 10), (-90, 10), (-40, 35)):
        files += [shot("christ_%02d_%03d" % (f, az % 360), c0 + f, az, el=el, dist=3.4, tgt=ct, deck=dk(f)) for f in fr]
    wr = RD.christ_wrist(n // 2); hc = (wr[0] / 100.0 + 0.08, wr[1] / 100.0, wr[2] / 100.0)          # the rig in Blender, m
    files += [shot("christ_hand_%03d" % az, c0 + n // 2, az, el=8, dist=1.0, tgt=hc, lens=50, deck=dk(n // 2)) for az in (0, 60, 180, 120)]
    hi = PO.shoe(1.0, 12.0) * PO.BLOCK + c0
    files += [shot("christ_heel_%02d_%03d" % (f, az), hi + f, az, el=el, dist=d, tgt=t, deck=dk(f))
              for az, el, d, t in ((0, 10, 3.4, ct), (-150, 25, 1.6, (0.0, 0.0, 0.3))) for f in (3, 4, 6)]
    made.append(os.path.join(out, "christ.png")); sheet(files, len(fr), made[-1])
    if CHRIST_ONLY:
        print("RIDER SHEETS " + " ".join(made)); bpy.data.objects.remove(ground, do_unlink=True); return
    if not NEW_ONLY:
        # azimuth: 0 = camera in front of her (-Y, the toe side), 90 = at the nose (+X), 180 behind her (heel side)
        files = [shot("stance_%03d" % az, stance, az) for az in range(0, 360, 45)]
        made.append(os.path.join(out, "stance_around.png")); sheet(files, 4, made[-1])
        files = [shot("lean_%s_front" % k, s0 + st("Lean") + f, 0) for k, f in (("m1", 0), ("0", 10), ("p1", 20))]
        files += [shot("lean_%s_nose" % k, s0 + st("Lean") + f, 90) for k, f in (("m1", 0), ("0", 10), ("p1", 20))]
        made.append(os.path.join(out, "lean.png")); sheet(files, 3, made[-1])
        fr = (0, 5, 10, 15, 20)
        files = [shot("push_%02d_front" % f, s0 + st("Push") + f, 0, dist=3.0) for f in fr]
        files += [shot("push_%02d_tail" % f, s0 + st("Push") + f, -90, el=14, dist=3.0) for f in fr]     # behind her: she faces the nose
        files += [shot("push_%02d_nose" % f, s0 + st("Push") + f, 90, el=14, dist=3.0) for f in fr]
        made.append(os.path.join(out, "push.png")); sheet(files, 5, made[-1])
        files = [shot("brake_%d" % az, s0 + st("Brake"), az) for az in (0, -45, 90, 180)]
        files += [shot("mount_%02d_%d" % (f, az), s0 + st("Mount") + f, az) for az in (0, 135) for f in (0, 5, 11)]
        files += [shot("dismount_%02d" % f, s0 + st("Dismount") + f, 135) for f in (0, 6, 11)]
        made.append(os.path.join(out, "brake_mount.png")); sheet(files, 4, made[-1])
        # the feet on the deck per shoe, close
        files = []
        for ratio, lift in CHECK_SHOES:
            b = PO.shoe(ratio, lift) * PO.BLOCK + stance
            sole = (sides, lift)
            files.append(shot("feet_%.1f_%02.0f_front" % (ratio, lift), b, 0, el=6, dist=1.3, tgt=(-0.02, 0.0, 0.08), lens=50, soles=sole))
            files.append(shot("feet_%.1f_%02.0f_heel" % (ratio, lift), b, 150, el=20, dist=1.3, tgt=(-0.02, 0.0, 0.08), lens=50, soles=sole))
        made.append(os.path.join(out, "feet_shoes.png")); sheet(files, 4, made[-1])
        files = []
        for ratio, lift in CHECK_SHOES:
            b = PO.shoe(ratio, lift) * PO.BLOCK
            files.append(shot("shoe_%.1f_%02.0f_stance" % (ratio, lift), b + stance, 30))
            files.append(shot("shoe_%.1f_%02.0f_push" % (ratio, lift), b + st("Push") + 10, 0, dist=3.0))
        made.append(os.path.join(out, "shoes.png")); sheet(files, 4, made[-1])

    # stage 4: the balance poses on a ledge (50-50, tipped boardslides), on a rail (boardslide) and the manuals on the ground; each
    # at balance -1, 0, +1, from the front (toe side), the nose and behind
    props = grind_props()
    nb = PO.BAL_FRAMES - 1
    bal = (("Fifty", "ledge_fifty", (0, 90, 160)), ("Slide", "rail_slide", (0, 90, 200)), ("SlideNose", "ledge_nose", (0, 60, 160)),
           ("SlideTail", "ledge_tail", (0, 120, 200)), ("Manual", None, (0, 90, 160)), ("NoseManual", None, (0, 90, 160)))
    for name, prop, azs in bal[4:] if NEW_ONLY else bal:
        for o in props.values(): o.hide_render = True
        if prop: props[prop].hide_render = False
        files = [shot("%s_%02d_%03d" % (name.lower(), f, az), s0 + st(name) + f, az, el=14, deck=RD.deck_of(name, f), low=prop is not None)
                 for az in azs for f in (0, nb // 2, nb)]
        if prop is None:     # stage 5: the manuals' tipped board in pure side views (toe side, heel side) and close at the feet
            files += [shot("%s_%02d_side%03d" % (name.lower(), f, az), s0 + st(name) + f, az, el=0.0, deck=RD.deck_of(name, f))
                      for az in (0, 180) for f in (0, nb // 2, nb)]
            files += [shot("%s_%02d_feet%03d" % (name.lower(), f, az), s0 + st(name) + f, az, el=0.0, dist=1.4, tgt=(0.0, 0.0, 0.02), lens=50,
                           deck=RD.deck_of(name, f)) for az in (0, 180) for f in (nb // 2,)] + [
                     shot("%s_%02d_feethigh" % (name.lower(), nb // 2), s0 + st(name) + nb // 2, 200, el=35.0, dist=1.4, tgt=(0.0, 0.0, 0.02),
                          lens=50, deck=RD.deck_of(name, nb // 2))]
        made.append(os.path.join(out, name.lower() + ".png")); sheet(files, 3, made[-1])
    for o in props.values(): bpy.data.objects.remove(o, do_unlink=True)

    # stage 3: the crouch levels, the ollie and the landings, each trick with the board in its pose
    for name in () if NEW_ONLY else ("Kickflip", "Heelflip", "Shove", "Grab"):     # (the Christ Air has its own sheet above)
        n = PO.clip_frames(name); fr = sorted({round(k * (n - 1) / 6.0) for k in range(7)})
        files = [shot("%s_%02d_front" % (name.lower(), f), s0 + st(name) + f, 0, deck=RD.deck_of(name, f)) for f in fr]
        files += [shot("%s_%02d_high" % (name.lower(), f), s0 + st(name) + f, 140, el=35, deck=RD.deck_of(name, f)) for f in fr]
        made.append(os.path.join(out, name.lower() + ".png")); sheet(files, len(fr), made[-1])
    if not NEW_ONLY:
        files = [shot("crouch_%s_front" % c, s0 + st(c) + 10, 0) for c in PO.LEAN_CLIPS]
        files += [shot("crouch_low_%02d" % f, s0 + st("LeanLow") + f, az) for f, az in ((0, 0), (20, 0), (10, 90))]
        made.append(os.path.join(out, "crouch.png")); sheet(files, 3, made[-1])
        pf = list(range(PO.clip_frames("Pop")))
        files = [shot("pop_%02d_front" % f, s0 + st("Pop") + f, 0, deck=RD.deck_of("Pop", f)) for f in pf]
        files += [shot("pop_%02d_nose" % f, s0 + st("Pop") + f, 60, el=18, deck=RD.deck_of("Pop", f)) for f in pf]
        files += [shot("air_front", s0 + st("Air"), 0, deck=RD.deck_of("Air", 0)), shot("air_nose", s0 + st("Air"), 90, deck=RD.deck_of("Air", 0))]
        files += [shot("land_%02d" % f, s0 + st("Land") + f, 30) for f in (0, 3, 9)]
        files += [shot("hard_%02d" % f, s0 + st("HardLand") + f, 30) for f in (3, 7)]
        made.append(os.path.join(out, "ollie.png")); sheet(files, 7, made[-1])
    place_board(board, None)
    carry_sheets(rig, acts, out, shot, made)
    if not NEW_ONLY:
        for name, n in PO.FALLS:
            use(rig, acts[name]); fr = [round(k * (n - 1) / 5.0) for k in range(6)]
            files = [shot("%s_%02d_side" % (name.lower(), f), f, 90, dist=3.0, tgt=(0.15, 0.0, 0.45), ride=False) for f in fr]
            files += [shot("%s_%02d_front" % (name.lower(), f), f, -30, el=22, dist=3.0, tgt=(0.15, 0.0, 0.45), ride=False) for f in fr]
            made.append(os.path.join(out, name.lower() + ".png")); sheet(files, 6, made[-1])
    print("RIDER SHEETS " + " ".join(made))
    bpy.data.objects.remove(ground, do_unlink=True)


def carry_sheets(rig, acts, out, shot, made):
    """Stage 5: the pick (front right and her right side), the carry pose around her, the drop and then the first frames of the
    mount (A_DS_Ride's Mount clip, at the highest heel, its rig moved onto the lying board: her origin on the ground at the drop's)."""
    tgt = (0.0, -0.1, 0.75); view = dict(ride=False, dist=3.0, tgt=tgt)
    use(rig, acts["Pick"])
    fr = (0, 4, 9, 12, 16, 22, CA.PICK_FRAMES - 1)
    files = [shot("pick_%02d_%d" % (f, -az), f, az, carry=carry_keys("Pick", f)[0], **view) for az in (-45, -90) for f in fr]
    made.append(os.path.join(out, "pick.png")); sheet(files, len(fr), made[-1])
    use(rig, acts["Carry"])
    files = [shot("carry_%03d" % (az % 360), 0, az, ride=False, dist=2.5, tgt=(0.0, 0.0, 0.95), carry=carry_keys("Carry", 0)[0])
             for az in (0, -90, 180, -135, 90, -45)]
    made.append(os.path.join(out, "carry.png")); sheet(files, 3, made[-1])
    use(rig, acts["Drop"])
    fr = (0, 5, 8, 10, 12, CA.DROP_REL, 16, CA.DROP_FRAMES - 1)
    files = [shot("drop_%02d" % f, f, -45, carry=carry_keys("Drop", f)[0], **view) for f in fr]
    here = DR.feet(1.0, 0.0, RD.FLAT_FOOT, RD.FLAT_BALL)[2]; b0 = PO.shoe(1.0, 0.0) * PO.BLOCK + PO.clip_start("Mount")
    for az in (-45, -90):          # the drop's end, then the mount on the lying board, in the same view
        use(rig, acts["Drop"])
        files += [shot("drop_%02d_%d" % (f, -az), f, az, carry=carry_keys("Drop", f)[0], **view) for f in fr[4:]]
        use(rig, acts["Ride"])
        rig.arm.location = (0.0, -CA.LYING[0][1] / 100.0, B.SEAT[2] + (RD.ANKLE_REST - here) / 100.0)   # the ride rig on the lying board
        files += [shot("mount_%02d_%d" % (f, -az), b0 + f, az, carry=CA.LYING, **view) for f in (0, 3, 5, 11)]
        rig.arm.location = (0.0, 0.0, 0.0)
    made.append(os.path.join(out, "drop.png")); sheet(files, 8, made[-1])


# ------------------------------------------------------------------------------------------------------------- export
def verify_fbx(path, reference):
    """Round trip: the exported FBX in a separate armature must put the joints where this session has them (cm), with an unkeyed root."""
    before = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=path); new = [o for o in bpy.data.objects if o not in before]
    src = next(o for o in new if o.type == "ARMATURE"); sc = bpy.context.scene; worst = 0.0; rng = src.animation_data.action.frame_range
    curves = [c for c in src.animation_data.action.layers[0].strips[0].channelbags[0].fcurves if not c.data_path.startswith("pose.bones")]
    moved = max((abs(c.evaluate(f) - c.evaluate(0)) for c in curves for f in range(int(rng[1]) + 1)), default=0.0)
    for f, row in reference:
        sc.frame_set(f + int(rng[0])); bpy.context.view_layer.update()
        for b, p in row.items():
            q = src.matrix_world @ src.pose.bones[b].head * 100.0 if src.matrix_world.to_scale().x < 0.5 else src.matrix_world @ src.pose.bones[b].head
            worst = max(worst, (q - p).length)
    frames = int(rng[1] - rng[0]) + 1
    for o in new: bpy.data.objects.remove(o, do_unlink=True)
    return worst, moved, frames


REF_BONES = ("pelvis", "hand_r", "hand_l", "foot_r", "foot_l", "ball_l", "head", "calf_l")


def main():
    out = ARGS[0]; os.makedirs(out, exist_ok=True)
    shots = ARGS[ARGS.index("--sheets") + 1] if "--sheets" in ARGS else None
    fbx = os.path.join(extracted(), "kit", "female.fbx")
    if not os.path.exists(fbx): raise RuntimeError("the kit's rig is missing: %s (AltUI's kit export)" % fbx)
    arm, body = animlib.load_jodi(fbx)
    rig = DR.Rig(arm, animlib); dom = DR.setup_feet(rig, body)
    decks = [RD.Deck(*d) if d else None for d in RD.block_decks()]
    acts = build(rig, decks)
    board = load_board()
    res = checks(rig, body, acts, dom, decks, board)
    if shots: os.makedirs(shots, exist_ok=True); sheets(rig, body, acts, shots, res.pop("_sides"), board)
    else: res.pop("_sides")
    bpy.data.objects.remove(board, do_unlink=True)
    lengths = {"Ride": PO.TOTAL, "Stumble": dict(PO.FALLS)["Stumble"], "Fall": dict(PO.FALLS)["Fall"]}
    lengths.update(RD.CARRY_CLIPS)
    refs = {}
    for k, act in acts.items():
        use(rig, act); n = lengths[k]; refs[k] = []
        for f in sorted({0, n // 3, n // 2, (2 * n) // 3, n - 1}):
            bpy.context.scene.frame_set(f)
            refs[k].append((f, {b: arm.pose.bones[b].matrix.to_translation() for b in REF_BONES}))
    for o in list(bpy.data.objects):
        if o.type == "MESH": bpy.data.objects.remove(o, do_unlink=True)
    trip = {}
    # an FBX import (the board's model in the carry checks and the sheets) sets the scene's rate to the file's: back to ours before the
    # export, or the animations come out at 24 fps (the kit test caught every length x 1.25)
    sc = bpy.context.scene; sc.render.fps, sc.render.fps_base = PO.FPS, 1.0
    for k, act in acts.items():
        use(rig, act); sc = bpy.context.scene; sc.frame_start, sc.frame_end = 0, lengths[k] - 1
        sc.render.fps, sc.render.fps_base = PO.FPS, 1.0                 # verify_fbx's import of the last file may have changed it
        path = os.path.join(out, act.name + ".fbx"); animlib.export_fbx(arm, path)
        if sc.render.fps != PO.FPS: raise RuntimeError("%s exported at %g fps" % (k, sc.render.fps))
        use(rig, act)
        worst, moved, frames = verify_fbx(path, refs[k]); trip[k] = (worst, moved, frames)
        print("RIDER TRIP %-8s joints %.4f cm, root %.6f, frames %d, fps %g" % (k, worst, moved, frames, bpy.context.scene.render.fps))
        if worst > 0.5 or moved > 1e-3 or frames != lengths[k]:
            raise RuntimeError("%s FBX round trip: joints off by %.2f cm, root moved %.4f, %d frames (want %d)" % (k, worst, moved, frames, lengths[k]))
    with open(os.path.join(out, "rider.json"), "w") as fh:
        json.dump({"checks": res, "trip": trip, "frames": PO.TOTAL}, fh, indent=1, default=list)
    print("RIDER CARRY OK " + " ".join("%s=%d" % (k.lower(), trip[k][2]) for k, _ in RD.CARRY_CLIPS))
    print("RIDER OK frames=%d falls=%d" % (trip["Ride"][2], len(PO.FALLS)))


if __name__ == "__main__":
    main()
