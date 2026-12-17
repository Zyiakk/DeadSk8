"""The rider's animations for BPGen: animimport entries of the FBX files tools/blender/ds_rider.py builds on her kit skeleton. The
animations are ours (posed by script); the skeleton they are imported on is the game's own asset, named by path and never packed.
  python3 scripts/deadsk8/anims.py spec [<dir with the FBX files>]   -> anims.json + manifest.txt there (default build/deadsk8/anim),
                                                                         run with BPGen -manifest=<dir>/manifest.txt
How the game puts heels on her (modtools internal design notes): her animations are made for the highest heel; her AnimBP
turns each foot and ball back towards flat, weighted (1 - ratio), and lifts the mesh by the sole's thickness. A_DS_Ride carries the
curves "Ignore Heel" and "Ignore Heel Blend" = 1 over its whole length (no lift, no flattening) and sets her feet itself per shoe
block; the falls and stage 5's A_DS_Pick, A_DS_Carry, A_DS_Drop carry no curves (made for the highest heel, the game does the heels). fbx_sha1 makes BPGen import a changed file."""
import hashlib, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from deadsk8 import names, pose as P

CURVES = ("Ignore Heel", "Ignore Heel Blend")
SPEC = "anims.json"


W = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def anim_dir(): return os.path.join(names.build_dir(W), "anim")


def entry(path, fbx_dir, curves):
    name = path.rsplit("/", 1)[1]; fbx = os.path.join(fbx_dir, name + ".fbx")
    if not os.path.exists(fbx): sys.exit("anims: %s missing, run tools/blender/ds_rider.py first" % fbx)
    with open(fbx, "rb") as fh: sha = hashlib.sha1(fh.read()).hexdigest()
    return {"type": "animimport", "path": path, "skeleton": names.SKELETON, "fbx": name + ".fbx", "fbx_sha1": sha,
            "curves": curves, "markers": [], "notifies": []}


def spec(fbx_dir):
    end = (P.TOTAL - 1) / float(P.FPS)
    ride = {c: [[0.0, 1.0], [end, 1.0]] for c in CURVES}
    plain = (names.ANIM_STUMBLE, names.ANIM_FALL, names.ANIM_PICK, names.ANIM_CARRY, names.ANIM_DROP)    # no curves: the game sets the heels
    return {"assets": [entry(names.ANIM_RIDE, fbx_dir, ride)] + [entry(p, fbx_dir, {}) for p in plain]}


def write(fbx_dir):
    with open(os.path.join(fbx_dir, SPEC), "w") as fh: json.dump(spec(fbx_dir), fh, indent=1)
    with open(os.path.join(fbx_dir, "manifest.txt"), "w") as fh: fh.write(SPEC + "\n")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "spec":
        d = sys.argv[2] if len(sys.argv) > 2 else anim_dir()
        write(d); print("ANIMS SPEC OK %s" % d)
    else: sys.exit(__doc__)
