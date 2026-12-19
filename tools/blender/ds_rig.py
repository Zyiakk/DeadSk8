"""Blender: the two-bone solver and the foot setting of Jodi's kit rig, posed by numbers. Copied from an earlier vehicle mod's
tools/blender/eh_pilot.py (class Rig, lines 37-150, and feet()), without the ship; this repo depends on no other mod's repo at run time.
Changes against the original: a hand target may be given in the chest's frame (an offset from the shoulder that turns with the
trunk) and blended into a target in mesh space; a knee's pole is given in the pelvis' frame; a foot may follow its calf (lying,
falling) instead of keeping its turn in mesh space; feet() takes an extra toe tilt and turn and returns the foot's skin points.

Rig facts (armature space, cm): she faces -Y, +X is her left, +Z up; bones have their UE axes, mirrored on the right; the elbow and
knee hinge is -localZ on both sides. Pose = delta rotation in armature space on top of the rest: a child's head
p = p_parent + Q_parent (r - r_parent). Values "own side" have x towards her own side (mirrored for the right)."""
import math
import bpy
from mathutils import Matrix, Quaternion, Vector

FINGERS = ("index", "middle", "ring", "pinky", "thumb")
SPINE = ("spine_01", "spine_02", "spine_03")
SPINE_SHARE = (0.3, 0.35, 0.35)          # how a trunk turn is shared over the three spine bones


def R(axis, deg): return Quaternion(Vector(axis).normalized(), math.radians(deg))
def E(rx=0.0, ry=0.0, rz=0.0): return R((1, 0, 0), rx) @ R((0, 1, 0), ry) @ R((0, 0, 1), rz)
def mirror(v, s): return Vector((v[0] * s, v[1], v[2]))


class Rig:
    def __init__(self, arm, animlib):
        self.arm = arm; self.pbs = arm.pose.bones; self.r0 = {}; self.h = {}
        for b in arm.data.bones: self.r0[b.name] = b.matrix_local.to_3x3(); self.h[b.name] = b.head_local.copy()
        for pb in self.pbs: pb.rotation_mode = "QUATERNION"
        self.rest_local = {pb.name: animlib.local_rest(pb.bone) for pb in self.pbs}
        self.parent = {pb.name: (pb.parent.name if pb.parent else None) for pb in self.pbs}
        self.len = {}; self.frame0 = {}
        for s in "lr":
            for up, lo, end, kind in (("upperarm_", "lowerarm_", "hand_", "arm"), ("thigh_", "calf_", "foot_", "leg")):
                u, l, e = up + s, lo + s, end + s
                a0, a1 = (self.h[l] - self.h[u]).normalized(), (self.h[e] - self.h[l]).normalized()
                self.len[kind + s] = ((self.h[l] - self.h[u]).length, (self.h[e] - self.h[l]).length)
                self.frame0[u] = self.frame(a0, -self.r0[u].col[2]); self.frame0[l] = self.frame(a1, -self.r0[l].col[2])

    @staticmethod
    def frame(a, h):
        a = a.normalized(); h = (h - a * h.dot(a)).normalized()
        return Matrix((a, h, a.cross(h))).transposed()

    def child(self, res, name, parent, q):
        res[name] = (res[parent][0] + res[parent][1] @ (self.h[name] - self.h[parent]), q)

    def limb(self, res, up, lo, parent, target, pole, lens, straight=176.0):
        """Two-bone IK: the joint bends towards pole in the plane through root and target; returns (Q upper, Q lower)."""
        self.child(res, up, parent, Quaternion()); root = res[up][0]; l1, l2 = lens
        reach = math.sqrt(l1 * l1 + l2 * l2 - 2 * l1 * l2 * math.cos(math.radians(straight)))
        d = target - root; dist = max(min(d.length, reach), abs(l1 - l2) + 1.0); dn = d.normalized()
        bend = (pole - dn * pole.dot(dn)).normalized()
        a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist); hg = math.sqrt(max(l1 * l1 - a * a, 0.0))
        joint = root + dn * a + bend * hg; end = root + dn * dist; hinge = bend.cross(dn).normalized()
        qu = (self.frame(joint - root, hinge) @ self.frame0[up].inverted()).to_quaternion()
        ql = (self.frame(end - joint, hinge) @ self.frame0[lo].inverted()).to_quaternion()
        res[up] = (root, qu); res[lo] = (joint, ql)
        return qu, ql

    @staticmethod
    def twist_part(q_rel, axis):
        p = Vector(q_rel[1:]); proj = axis * p.dot(axis); ang = 2.0 * math.atan2(proj.dot(axis), q_rel.w)
        return math.degrees(math.atan2(math.sin(ang), math.cos(ang)))

    def solve(self, P):
        """Pose parameters -> armature-space (position, delta rotation) of every driven bone.
        P: pos (pelvis head), body (pelvis rotation), spine (3 eulers), neck, head (eulers, chained);
        per side s: clav (elevation, protraction), hand_chest (offset from the shoulder in the chest's frame, own side), hand_abs (mesh
        space, own side), hand_w (0 chest .. 1 mesh space), pole (elbow pole in the chest's frame, own side), roll, flex, fingers;
        ankle (mesh space, own side), kpole (knee pole in the pelvis' frame, own side), foot_q / ball_q (delta rotations in mesh space),
        foot_rel (0 .. 1: the foot turns with its calf from its rest angle, foot_q then a turn on top in the calf's frame)."""
        res = {"pelvis": (Vector(P["pos"]), P["body"])}; q = P["body"]; prev = "pelvis"
        for name, e in zip(SPINE + ("neck_01", "head"), list(P["spine"]) + [P["neck"], P["head"]]):
            q = q @ E(*e); self.child(res, name, prev, q); prev = name
        chest = res["spine_03"][1]; pelvis_q = P["body"]
        for s, sg in (("l", 1.0), ("r", -1.0)):
            elev, prot = P["clav"][s]
            self.child(res, "clavicle_" + s, "spine_03", chest @ R((0, 0, 1), -sg * prot) @ R((0, 1, 0), -sg * elev))
            sh = res["clavicle_" + s][0] + res["clavicle_" + s][1] @ (self.h["upperarm_" + s] - self.h["clavicle_" + s])
            t_chest = sh + chest @ mirror(P["hand_chest"][s], sg); t_abs = mirror(P["hand_abs"][s], sg); w = P["hand_w"][s]
            target = t_chest * (1.0 - w) + t_abs * w
            pole = chest @ mirror(P["pole"][s], sg)
            qu, ql = self.limb(res, "upperarm_" + s, "lowerarm_" + s, "clavicle_" + s, target, pole, self.len["arm" + s])
            al = (self.h["hand_" + s] - self.h["lowerarm_" + s]).normalized()
            roll = sg * P["roll"][s]; qr = ql @ Quaternion(al, math.radians(roll))
            a_now = ql @ al
            palm = qr @ (sg * self.r0["hand_" + s].col[1]); axis = a_now.cross(palm).normalized()
            self.child(res, "hand_" + s, "lowerarm_" + s, Quaternion(axis, math.radians(P["flex"][s])) @ qr)
            self.child(res, "lowerarm_twist_01_" + s, "lowerarm_" + s, ql @ Quaternion(al, math.radians(roll * 0.5)))
            au = (self.h["lowerarm_" + s] - self.h["upperarm_" + s]).normalized()
            tw = self.twist_part(res["clavicle_" + s][1].inverted() @ qu, au)
            self.child(res, "upperarm_twist_01_" + s, "upperarm_" + s, qu @ Quaternion(au, math.radians(-0.5 * tw)))
            kpole = pelvis_q @ mirror(P["kpole"][s], sg)
            qt, qc = self.limb(res, "thigh_" + s, "calf_" + s, "pelvis", mirror(P["ankle"][s], sg), kpole, self.len["leg" + s])
            at = (self.h["calf_" + s] - self.h["thigh_" + s]).normalized()
            tw = self.twist_part(pelvis_q.inverted() @ qt, at)
            self.child(res, "thigh_twist_01_" + s, "thigh_" + s, qt @ Quaternion(at, math.radians(-0.5 * tw)))
            fq, bq, rel = P["foot_q"][s], P["ball_q"][s], P["foot_rel"][s]
            if rel > 0.0:
                fq_rel = qc @ fq; bq_rel = fq_rel @ (fq.inverted() @ bq)
                fq, bq = fq.slerp(fq_rel, rel), bq.slerp(bq_rel, rel)
            self.child(res, "foot_" + s, "calf_" + s, fq); self.child(res, "ball_" + s, "foot_" + s, bq)
        return res

    def key(self, P, f):
        res = self.solve(P); mats = {}
        for name in self._driven(res):
            p, q = res[name]; par = self.parent[name]
            mats[name] = Matrix.Translation(p) @ (q.to_matrix() @ self.r0[name]).to_4x4()
            basis = self.rest_local[name].inverted() @ (mats[par].inverted() if par else Matrix.Identity(4)) @ mats[name]
            pb = self.pbs[name]; pb.rotation_quaternion = basis.to_quaternion().normalized()
            pb.keyframe_insert("rotation_quaternion", frame=f)
            if name == "pelvis": pb.location = basis.to_translation(); pb.keyframe_insert("location", frame=f)
        for s in "lr":
            c = P["fingers"][s]; tc, ty, tx = P.get("thumb", {}).get(s, (0.0, 0.0, 0.0))
            for fi, fn in enumerate(FINGERS):
                k = 0.45 if fn == "thumb" else 1.0; spread = (fi - 1.5) * 1.5; close = 0.0 if fn == "thumb" else (fi - 1.5) * 2.5   # the rest pose fans the fingers wide
                for j in range(3):
                    pb = self.pbs["%s_%02d_%s" % (fn, j + 1, s)]
                    q = Quaternion((0, 0, 1), math.radians(k * (c[j] + spread))) @ Quaternion((0, 1, 0), math.radians(close if j == 0 else 0.0))
                    if fn == "thumb":       # DeadSk8 0.2.0: the thumb's own curl on top, and at its root a turn about local y and x
                        q = q @ Quaternion((0, 0, 1), math.radians(tc))
                        if j == 0: q = Quaternion((0, 1, 0), math.radians(ty)) @ Quaternion((1, 0, 0), math.radians(tx)) @ q
                    pb.rotation_quaternion = q
                    pb.keyframe_insert("rotation_quaternion", frame=f)
        return res

    def _driven(self, res):
        if not hasattr(self, "_ord"):
            order = []

            def walk(b):
                if b.name in res: order.append(b.name)
                for c in b.children: walk(c)
            for b in self.arm.data.bones:
                if b.parent is None: walk(b)
            self._ord = order
        return self._ord


FOOT = None     # the kit's left foot at rest: (skin points of the foot from the ankle, of the toes from the ball joint, ankle -> ball), cm


def setup_feet(rig, body):
    """Reads the left foot's skin at rest for feet() (vertex groups foot* / ball*, strongest weight)."""
    global FOOT
    dom = dominant(body); rest = [body.matrix_world @ v.co * 100.0 for v in body.data.vertices]
    left = lambda kind: [rest[i] for i, d in enumerate(dom) if d.startswith(kind) and d.endswith(("_l", "_L"))]
    FOOT = ([p - rig.h["foot_l"] for p in left("foot")], [p - rig.h["ball_l"] for p in left("ball")], rig.h["ball_l"] - rig.h["foot_l"])
    if not FOOT[0] or not FOOT[1]: raise RuntimeError("the kit's foot skin was not found (vertex groups foot* / ball*)")
    return dom


def feet(ratio, lift, flat_foot, flat_ball, tilt=0.0, yaw=0.0, ball=0.0, slope=0.0):
    """Her foot for a shoe, as rotations from rest in mesh space: the game's own flattening (rest is the highest heel; the foot turned
    by -flat_foot x (1 - ratio) about the lateral axis, the ball by +flat_ball x (1 - ratio)), then the toes tilted down by `tilt` and the
    ball bent up by `ball` (degrees), then the foot turned by `yaw` about the vertical (toes towards +X for positive), then (stage 4)
    tipped by `slope` about the mesh's Y axis (+X side up: the sole flush on a deck tipped about the board's lateral axis). Returns
    (foot, ball, ankle height over the lowest sole point, the foot's skin points from the ankle): her bare sole's lowest point rests
    on the shoe's sole, which is `lift` thick. A right foot uses the same rotations (the lateral axis is the same)."""
    k = 1.0 - ratio
    qf = R((0, 1, 0), -slope) @ R((0, 0, 1), yaw) @ R((1, 0, 0), tilt) @ R((1, 0, 0), -flat_foot * k); qb = R((1, 0, 0), flat_ball * k + ball)
    foot_pts, ball_pts, to_ball = FOOT
    pts = [qf @ p for p in foot_pts] + [qf @ (to_ball + qb @ p) for p in ball_pts]
    low = min(p.z for p in pts)
    return qf, qf @ qb, -low + lift, pts


def dominant(body):
    vg = {g.index: g.name for g in body.vertex_groups}; out = []
    for v in body.data.vertices:
        best = max(v.groups, key=lambda g: g.weight, default=None); out.append(vg[best.group] if best else "")
    return out


def skin(body):
    """Her skin's vertices at the scene's frame, in pose mesh space (cm)."""
    dg = bpy.context.evaluated_depsgraph_get(); ob = body.evaluated_get(dg); me = ob.to_mesh()
    pts = [ob.matrix_world @ v.co * 100.0 for v in me.vertices]; ob.to_mesh_clear()
    return pts
