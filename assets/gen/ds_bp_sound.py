"""BP_DS_Board, stage 7: its sounds (scripts/deadsk8/sound.py: the table and the kernel; synthetic waves from sound_synth.py, imported by
scripts/import_sounds.py into the game's SoundClass_SFX with ATT_DS_Board: spatial, full inside 4 m, natural falloff to 30 m).
- The kernel's pure functions DS_Snd* (same formulas as sound.py, kit cases in the kit and in tests/test_mirror.py).
- Sound Step(DT), every tick of every board (Jodi's, a follower's, one lying or rolling alone), after the board's own step:
  the four loops on their own AudioComponents (SndRoll, SndRail, SndLedge, SndSlide): each has a level (SdRoll ...) that moves at
  FADE_RATE towards its target: the roll on the ground (not grinding, not carried) by speed (DS_SndRoll), the grind loop of the
  grind's kind (DS_SndGrindKind: rail, ledge, boardslide) by speed; volume = level x table gain x SoundVol (the caller's "Sound
  volume"), pitch by speed; a loop plays while its volume is above SND_MIN, else it stops. Then the one-shots, from the board's state
  against the last tick's (SdAir, SdTrick, SdPushT, SdCarry): a take-off with a pop (Pop), a landing (LandSoft / LandHard by
  LandKind, level by the fall's speed; onto an edge: Clack), a trick starting (Whoosh by kind), a push stroke's foot on the ground
  (DS_SndPush), a pick-up starting and a drop ending (Clack).
- Play Cue(Sound, Gain, Pitch): a one-shot attached to the board's root, volume Gain x SoundVol, nothing below SND_MIN.
- Throw Off plays Crash (ds_bp_board.py)."""
from bpdsl import G, fn, param, var, K_GS
from ds_expr import X, num, E
from ds_bp_ride import TYPES, _clampf
from deadsk8 import sound as SN, ride as R

E_AUDIO = E + "AudioComponent"; E_SOUNDBASE = E + "SoundBase"
FUNCS = ["Sound Step", "Play Cue"]
LOOP_COMPS = [("SndRoll", "SdRoll", "Roll"), ("SndRail", "SdRail", "GrindRail"), ("SndLedge", "SdLedge", "GrindLedge"),
              ("SndSlide", "SdSlide", "Slide")]               # component, its level variable, its sound (sound.LOOPS order)
CARRY_NONE, CARRY_PICK, CARRY_DROP = 0, 1, 3                  # ds_bp_board CarryPh


# ---- the kernel's mirrors
def roll(x, s, ground):
    u = _clampf(x, x.div(x.sub(x.abs_(s), SN.ROLL_MIN), SN.ROLL_FULL - SN.ROLL_MIN), 0.0, 1.0)
    return x.sel(ground, x.sqrt(u), 0.0)


def roll_pitch(x, s): return x.add(SN.PITCH_LO, x.mul(SN.PITCH_HI - SN.PITCH_LO, _clampf(x, x.div(x.abs_(s), SN.ROLL_TOP), 0.0, 1.0)))


def grind_kind(x, grind, thin):
    fifty = x.seli(thin, SN.RAIL, SN.LEDGE)
    return x.seli(x.eqi(grind, R.SLIDE), SN.SLIDE, x.seli(x.eqi(grind, R.FIFTY), fifty, SN.NO_LOOP))


def grind_gain(x, s): return x.add(SN.GRIND_LO, x.mul(1.0 - SN.GRIND_LO, _clampf(x, x.div(x.abs_(s), SN.GRIND_FULL), 0.0, 1.0)))


def grind_pitch(x, s): return x.add(SN.GPITCH_LO, x.mul(SN.GPITCH_HI - SN.GPITCH_LO, _clampf(x, x.div(x.abs_(s), SN.GRIND_TOP), 0.0, 1.0)))


def fade(x, cur, tgt, dt): return x.m("FInterpTo_Constant", Current=cur, Target=tgt, DeltaTime=dt, InterpSpeed=num(SN.FADE_RATE))


def land(x, vz):
    return x.add(SN.LAND_LO, x.mul(1.0 - SN.LAND_LO, _clampf(x, x.div(x.sub(x.mul(vz, -1.0), SN.LAND_V0), SN.LAND_V1 - SN.LAND_V0), 0.0, 1.0)))


def pop(x, c): return x.add(SN.POP_LO, x.mul(1.0 - SN.POP_LO, _clampf(x, x.div(c, R.CHARGE_FULL), 0.0, 1.0)))


def push(x, was, now): return x.and_(x.lt(was, SN.PUSH_AT), x.ge(now, SN.PUSH_AT))


def whoosh(x, kind):
    acc = num(0.0)
    for k in sorted(SN.WHOOSH):
        if SN.WHOOSH[k]: acc = x.sel(x.eqi(kind, k), SN.WHOOSH[k], acc)
    return acc


BODIES = {"DS_SndRoll": roll, "DS_SndRollPitch": roll_pitch, "DS_SndGrindKind": grind_kind, "DS_SndGrindGain": grind_gain,
          "DS_SndGrindPitch": grind_pitch, "DS_SndFade": fade, "DS_SndLand": land, "DS_SndPop": pop, "DS_SndPush": push,
          "DS_SndWhoosh": whoosh}


def kernel_functions():
    out = []
    for name, (_, params, otype) in SN.BP_FUNCS.items():
        g = G(); x = X(g, "sk")
        res = BODIES[name](x, *["@entry." + p for p, _ in params])
        g.chain("entry", x.ret(Out=res))
        out.append(fn(name, [param(p, TYPES[t]) for p, t in params], [param("Out", TYPES[otype])], graph=g, pure=True))
    return out


# ---- the step
def f_play_cue():
    g = G(); x = X(g, "pc")
    vol = lambda: x.mul("@entry.Gain", x.var("SoundVol"))
    b = x.br(x.gt(vol(), SN.SND_MIN))
    g.chain("entry", b)
    g.chain(b + ":then", x.do(K_GS, "SpawnSoundAttached", Sound="@entry.Sound", AttachToComponent=x.var("Root"), AttachPointName="None",
                              Location="(X=0.0,Y=0.0,Z=0.0)", Rotation=x.rot(0.0), LocationType="KeepRelativeOffset",
                              bStopWhenAttachedToDestroyed="false", VolumeMultiplier=vol(), PitchMultiplier="@entry.Pitch",
                              StartTime="0.0", bAutoDestroy="true"),
            x.setv("SdCues", x.addi(x.var("SdCues"), 1)))
    return fn("Play Cue", [param("Sound", "object:" + E_SOUNDBASE), param("Gain", "float"), param("Pitch", "float")], graph=g)


def cue(x, name, level=1.0, pitch=1.0):
    """Play Cue of a table sound at level (a number or a pin) x its table gain."""
    gain = SN.by_name(name).gain
    g_ = num(level * gain) if isinstance(level, float) else x.mul(level, gain)
    return x.do_self("Play Cue", Sound=SN.obj_path(name), Gain=g_, Pitch=num(pitch) if isinstance(pitch, float) else pitch)


def _jitter(x): return x.add(0.94, x.mul(x.m("RandomFloat"), 0.12))       # one-shots vary their pitch a little (no machine gun)


def f_sound_step():
    g = G(); x = X(g, "ss"); dt = "@entry.DT"; v = x.var
    k = lambda f, **inp: x.self_fn(f, **inp)
    ground = x.and_(x.not_(v("Airborne")), x.eqi(v("Grind"), 0), x.eqi(v("CarryPh"), CARRY_NONE))
    gk = lambda: k("DS_SndGrindKind", Grind=v("Grind"), Thin=v("GrindThin"))
    gg = lambda: k("DS_SndGrindGain", Speed=v("Speed"))
    targets = {"SdRoll": k("DS_SndRoll", Speed=v("Speed"), Ground=ground)}
    for kind, (_, lv, _) in zip((SN.RAIL, SN.LEDGE, SN.SLIDE), LOOP_COMPS[1:]):
        targets[lv] = x.sel(x.and_(x.eqi(gk(), kind), x.eqi(v("CarryPh"), CARRY_NONE)), gg(), 0.0)
    steps = [x.setv(lv, k("DS_SndFade", Cur=v(lv), Target=targets[lv], DT=dt)) for _, lv, _ in LOOP_COMPS]
    g.chain("entry", *steps); src = [steps[-1]]

    def then(*ids):
        for s_ in src: g.chain(s_, *ids)
        src[:] = [ids[-1]]
    # the loops
    for comp, lv, sound in LOOP_COMPS:
        vol = lambda: x.mul(x.mul(v(lv), SN.by_name(sound).gain), v("SoundVol"))
        pitch = k("DS_SndRollPitch", Speed=v("Speed")) if sound == "Roll" else k("DS_SndGrindPitch", Speed=v("Speed"))
        playing = lambda: x.call(E_AUDIO, "IsPlaying", self=v(comp))
        loud = x.br(x.gt(vol(), SN.SND_MIN)); start = x.br(playing()); stop = x.br(playing())
        join = x.setv(lv, v(lv))                                     # where the loop's ways meet again
        g.chain(loud + ":then", x.do(E_AUDIO, "SetVolumeMultiplier", self=v(comp), NewVolumeMultiplier=vol()),
                x.do(E_AUDIO, "SetPitchMultiplier", self=v(comp), NewPitchMultiplier=pitch), start)
        g.chain(start + ":then", join)
        g.chain(start + ":else", x.do(E_AUDIO, "FadeIn", self=v(comp), FadeInDuration=num(SN.LOOP_IN), FadeVolumeLevel="1.0",
                                      StartTime="0.0", FadeCurve="Linear"), join)
        g.chain(loud + ":else", stop); g.chain(stop + ":then", x.do(E_AUDIO, "Stop", self=v(comp)), join); g.chain(stop + ":else", join)
        then(loud); src[:] = [join]
    # take-off with a pop (ollie, pop off an edge)
    bpop = x.br(x.and_(v("Airborne"), x.not_(v("SdAir")), v("Popped")))
    pj = x.setv("SdAir", v("SdAir"))
    then(bpop); g.chain(bpop + ":then", cue(x, "Pop", k("DS_SndPop", C=v("PopCharge")), _jitter(x)), pj); g.chain(bpop + ":else", pj); src[:] = [pj]
    # landing: onto an edge (a clack), hard, soft
    bland = x.br(x.and_(x.not_(v("Airborne")), v("SdAir"), x.eqi(v("CarryPh"), CARRY_NONE)))
    bedge = x.br(x.gti(v("Grind"), 0)); bhard = x.br(x.eqi(v("LandKind"), 2))
    lvl = lambda: k("DS_SndLand", VZ=x.brk(v("Vel"))[2])
    lj = x.setv("SdAir", v("SdAir"))
    then(bland)
    g.chain(bland + ":then", bedge)
    g.chain(bedge + ":then", cue(x, "Clack", SN.CLACK_SNAP[0], SN.CLACK_SNAP[1]), lj)
    g.chain(bedge + ":else", bhard)
    g.chain(bhard + ":then", cue(x, "LandHard", lvl(), _jitter(x)), lj); g.chain(bhard + ":else", cue(x, "LandSoft", lvl(), _jitter(x)), lj)
    g.chain(bland + ":else", lj); src[:] = [lj]
    # a trick starts
    btr = x.br(x.and_(x.gti(v("Trick"), 0), x.eqi(v("SdTrick"), 0)))
    tj = x.setv("SdTrick", v("Trick"))
    then(btr); g.chain(btr + ":then", cue(x, "Whoosh", k("DS_SndWhoosh", Kind=v("Trick")), _jitter(x)), tj); g.chain(btr + ":else", tj); src[:] = [tj]
    # a push stroke's foot meets the ground
    bpu = x.br(x.and_(v("Mounted"), v("PushOn"), k("DS_SndPush", Was=v("SdPushT"), Now=v("PushT"))))
    uj = x.setv("SdPushT", v("PushT"))
    then(bpu); g.chain(bpu + ":then", cue(x, "Push", 1.0, _jitter(x)), uj); g.chain(bpu + ":else", uj); src[:] = [uj]
    # carrying: a pick-up starts, a drop ends
    bpk = x.br(x.and_(x.eqi(v("CarryPh"), CARRY_PICK), x.nei(v("SdCarry"), CARRY_PICK)))
    bdr = x.br(x.and_(x.eqi(v("CarryPh"), CARRY_NONE), x.eqi(v("SdCarry"), CARRY_DROP)))
    cj = x.setv("SdCarry", v("CarryPh"))
    then(bpk); g.chain(bpk + ":then", cue(x, "Clack", SN.CLACK_PICK[0], SN.CLACK_PICK[1]), cj); g.chain(bpk + ":else", bdr)
    g.chain(bdr + ":then", cue(x, "Clack", SN.CLACK_DROP[0], SN.CLACK_DROP[1]), cj); g.chain(bdr + ":else", cj)
    g.chain(cj, x.setv("SdAir", v("Airborne")))
    return fn("Sound Step", [param("DT", "float")], graph=g)


def components(component):
    """The loops' AudioComponents on the root (silent until Sound Step starts them)."""
    return [component(comp, E_AUDIO, "Root", Sound=SN.obj_path(sound), bAutoActivate=False, Mobility="Movable") for comp, _, sound in LOOP_COMPS]


def functions(): return [f_sound_step(), f_play_cue()] + kernel_functions()


def variables():
    f = lambda n, d="0.0": var(n, "float", default=d)
    return ([f("SoundVol", "1.0")] + [f(lv) for _, lv, _ in LOOP_COMPS]
            + [var("SdAir", "bool"), var("SdTrick", "int", default="0"), f("SdPushT"), var("SdCarry", "int", default="0"),
               var("SdCues", "int", default="0")])
