"""BP_DS_Board, stage 6: the board of one of AltUI's followers (an escort; internal design notes).
AltUI spawns further instances of BP_DS_Board for its followers and calls them through BPI_AltUIVehicle (AltUI's MOD_UI.md, "Your
vehicle for followers"); the events here and the two functions with an output carry the contract. An escort's rider is the follower
(Pilot): no key, no mouse, no camera, no player input is touched (Mount / Unseat skip those steps for an escort, Rider Tick runs Auto
Step instead of Read Input and no Helm); it never falls (Rider Tick clears every crash kind, Ride Tick lets a flight glance off a
surface it may not land on). Jodi's caller never takes an escort for hers (Find Lying skips it). Its look: the caller's Sync Looks
dresses every board by its rider's or carrier's figure (stage 2), so a follower's board shows his picture and grip.
- Auto Step(DT) (tests/sim_ride.py auto_step, same order): the target's velocity from its change of place (DS_ApTVel), its course
  (DS_ApTDir; stage 7: DS_ApCourse keeps it through a brief slow moment, DS_ApSlowT), the held course (DS_ApRevT / DS_ApHDir: the
  place keeps its side through a halfpipe's reversals), the place (DS_ApGoal), stuck time and catching up (DS_ApStuck / DS_ApWait / DS_ApCatch: Catch Up where the player does
  not see it); grinding: balance against the drift (DS_ApBalSteer), pop off after GrindFor; flying: on its first tick the trick
  (DS_ApTrick, the landing's height from a line down unless it jumps onto an obstacle) or the grind arm; on the ground: aim and steer
  (DS_ApAim / DS_ApSteer), the speed wanted (DS_ApWant), a line ahead (DS_ApSee): a low obstacle is jumped (DS_ApPop; a grind with
  DS_ApGrindRoll), a wall is turned away from (DS_ApWallSteer, held AP_AVOID_T: DS_ApAvoid / DS_ApAvoidWant); every AP_EDGE_EVERY an
  edge search (Find Edge) and with DS_ApGrindRoll a grind (Snap); then push and brake (DS_ApThr / DS_ApBrk). Leaving (EscStop): it
  brakes and gets off below AP_STOP_SPEED with the board picked up (CMD_LEAVE_PICK, as J held).
- Escort Step(DT), every tick of an escort: its pilot gone: state 4, the board goes; state 0 -> 1 once riding; a carried board asked to
  drop (Board) asks again until it drops; state 2 -> 3 once the pilot is off (carrying it, or it lies when the pick failed); play test 3:
  in state 0 or 1 a board lying without her (a drop cut short, no ground) comes to her feet again and she gets on (Remounts).
  Play test 2026-12-24: parked and carrying while Jodi has no board (JodiHas): state 4 and CMD_STOW (stowed like hers; AltUI forgets
  it, a new one comes with Summon).
- Summon(Pilot) -> Accepted: Escort Place (the ground SPAWN_AHEAD before his feet, across his facing, as the caller places Jodi's) and
  he gets on; state 1 at once (spec). No ground: false (AltUI destroys the board).
- Follow(Target, Offset), Disembark (state 2: stops, gets off, carries the board), Board (state 0: drops it and gets on; a lying board
  comes to his feet), Dismiss (state 4: off and gone), State.
- Play test 2026-12-15 22:32, down: Pilot Check every tick (PilotLying: the game's Is Ragdoll ? or no health; PilotBusy: lying or a montage
  of the game on her). Lying on the board she lets go of it (Unseat; carried: Lay Down) and the game gets her up; no board comes to her
  feet and nobody mounts her while she is busy (a mount took a ragdolled follower: lying, bouncing, the board at her feet). Escort Place
  refuses a lying pilot.
- Play test 2026-12-15 22:32, fight: AltUI Vehicle Fight(Fight) from AltUI's Veh Fight (the game's enemy search). Fight: riding, she
  brakes and gets off without picking the board up (CMD_LEAVE, state 2 -> 3); carrying, she drops it beside her (Release without the
  mount); AltUI gives her AI back at state 3, Weapon Back Check her weapon, and she fights. Fight over: parked, she picks a board lying
  within REPICK_NEAR up again; when Jodi rides, AltUI's Board puts her back on as before."""
from bpdsl import G, fn, param, var, K_GS, K_SYS, E_ACTOR
from ds_expr import X, num, VEC, E_CHAR, E_SKMC, E_ANIMI
E_PRIM = "/Script/Engine.PrimitiveComponent"
from bpdsl import P_CB as BD_P_CB
from deadsk8 import carry as C
import vehicles as vh
from deadsk8 import ride as R, board as B, settings as ST

FUNCS = ["Auto Step", "Catch Up", "Escort Place", "Pilot Check", "Escort Step", vh.FN_SUMMON, vh.FN_STATE]


def _k(x, f, **inp): return x.self_fn(f, **inp)
def _z(x, v): return x.brk(v)[2]


def _inputs(x, thr, brk, steer):
    return [x.setv("InThr", thr), x.setv("InBrk", brk), x.setv("InSteer", steer)]


def f_auto_step():
    import ds_bp_board as BD
    g = G(); x = X(g, "au"); v = x.var; dt = "@entry.DT"
    tg = lambda: v("FollowTarget")
    ign = lambda: [v("Rider"), tg()]
    # the end of every way: leaving (EscStop) gets off once slow on the ground, riding, not on an edge
    blv = x.br(x.and_(v("EscStop"), x.eqi(v("Phase"), BD.PH_RIDE), x.not_(v("Airborne")), x.eqi(v("Grind"), 0),
                      x.le(x.abs_(v("Speed")), R.AP_STOP_SPEED), x.eqi(v("Cmd"), BD.CMD_NONE)))
    g.chain(blv + ":then", x.setv("Cmd", x.seli(v("Fight"), BD.CMD_LEAVE, BD.CMD_LEAVE_PICK)))   # a fight: the board stays where she got off
    bt = x.br(x.call(K_SYS, "IsValid", Object=tg()))
    g.chain("entry", x.setv("InSpin", 0.0), x.setv("GrabHeld", False), x.setv("GrindArm", False), x.setv("InPitch", 0.0), x.setv("InRoll", 0.0), bt)
    g.chain(bt + ":else", *_inputs(x, 0.0, 1.0, 0.0), blv)                         # no target (yet): it stops
    # the target, its velocity and course, the place
    tpos = lambda: v("ApTPos")
    head = [x.setv("ApTPos", x.loc(tg())),
            # 2026-12-18: her energy as a height (DS_ApTH) before FollowLast moves on; the speed wanted rides up as high as she does
            x.setv("ApTH", _k(x, "DS_ApTH", H=v("ApTH"), Last=v("FollowLast"), Now=tpos(), DT=dt, Seen=v("FollowSeen"))),
            x.setv("FollowVel", _k(x, "DS_ApTVel", Vel=v("FollowVel"), Last=v("FollowLast"), Now=tpos(), DT=dt, Seen=v("FollowSeen"))),
            x.setv("FollowLast", tpos()), x.setv("FollowSeen", True),
            x.setv("ApTS", _k(x, "DS_ApTS", H=v("ApTH"), Z=_z(x, x.loc(v("Rider"))), Vel=v("FollowVel"))),
            # stage 7: the course kept through a brief slow moment, the held course (the place's side) through a halfpipe's reversals
            x.setv("ApSlowT", _k(x, "DS_ApSlowT", T=v("ApSlowT"), Vel=v("FollowVel"), DT=dt)),
            x.setv("ApTDir", _k(x, "DS_ApCourse", Prev=v("ApTDir"), Vel=v("FollowVel"),
                                Yaw=x.yaw_of(x.call(E_ACTOR, "K2_GetActorRotation", self=tg())), SlowT=v("ApSlowT"))),
            x.setv("ApRevT", _k(x, "DS_ApRevT", T=v("ApRevT"), HDir=v("ApHDir"), TDir=v("ApTDir"), DT=dt)),
            x.setv("ApHDir", _k(x, "DS_ApHDir", HDir=v("ApHDir"), TDir=v("ApTDir"), RevT=v("ApRevT"))),
            x.setv("ApGoal", _k(x, "DS_ApGoal", TPos=tpos(), TDir=v("ApTDir"), HDir=v("ApHDir"), Off=v("FollowOffset"))),
            x.setv("ApLast", x.sel(v("ApLastOk"), v("ApDist"), x.dist2d(x.loc(), v("ApGoal")))), x.setv("ApLastOk", True),
            x.setv("ApDist", x.dist2d(x.loc(), v("ApGoal"))),
            x.setv("StuckT", _k(x, "DS_ApStuck", T=v("StuckT"), Speed=v("Speed"), Dist=v("ApDist"), Last=v("ApLast"), DT=dt)),
            x.setv("WaitT", _k(x, "DS_ApWait", W=v("WaitT"), Stuck=v("StuckT"), Dist=v("ApDist"), DT=dt))]
    seen = x.call(E_ACTOR, "WasRecentlyRendered", self=x.me(), Tolerance="0.2")
    bc = x.br(_k(x, "DS_ApCatch", Stuck=v("StuckT"), Dist=v("ApDist"), Seen=seen, W=v("WaitT")))
    cu = x.do_self("Catch Up"); bco = x.br(v("CatchOk"))
    g.chain(bt + ":then", *head, bc)
    g.chain(bc + ":then", cu, bco); g.chain(bco + ":then", *_inputs(x, 0.0, 0.0, 0.0), blv)
    # grinding: the balance held, off with a pop after GrindFor (or at once when leaving)
    bgr = x.br(x.gti(v("Grind"), 0))
    g.chain(bc + ":else", bgr); g.chain(bco + ":else", bgr)
    bpo = x.br(x.or_(x.ge(v("BalT"), v("GrindFor")), v("EscStop")))
    g.chain(bgr + ":then", *_inputs(x, 0.0, 0.0, _k(x, "DS_ApBalSteer", B=v("Bal"))), bpo)
    g.chain(bpo + ":then", x.setv("PopNow", True), x.setv("PopCharge", R.CHARGE_FULL * 0.5), blv); g.chain(bpo + ":else", blv)
    # flying: on the first tick its trick (or the grind it jumped for)
    bair = x.br(v("Airborne")); bfirst = x.br(x.not_(v("ApAir"))); bhop = x.br(x.not_(v("ApHop")))
    td, okd, hd = x.trace(x.loc(), x.up(x.loc(), -R.AP_DROP), ignore=ign()); hbd = x.hit(hd)
    s_dh = x.setv("ApDH", x.sel(okd, x.sub(_z(x, "@%s.ImpactPoint" % hbd), _z(x, x.loc())), -R.AP_DROP))
    trick = _k(x, "DS_ApTrick", R1=x.m("RandomFloat"), R2=x.m("RandomFloat"), VZ=_z(x, v("Vel")), DH=v("ApDH"), Popped=v("Popped"))
    s_tq = x.setv("TrickQ", x.seli(v("ApGrind"), R.NO_TRICK, trick))
    air_end = [x.setv("GrindArm", v("ApGrind"))] + _inputs(x, 0.0, 0.0, 0.0)
    g.chain(bgr + ":else", bair)
    g.chain(bair + ":then", bfirst)
    g.chain(bfirst + ":then", x.setv("ApAir", True), bhop); g.chain(bhop + ":then", td, s_dh, s_tq); g.chain(bhop + ":else", s_tq)
    # play test 3: air control as the player's Shift (DS_ApTiltP / DS_ApTiltR towards the surface under the board AP_TILT_LEAD ahead
    # along its flight; nothing there: level), not in a vert air (the lock brings it back into the pipe), a trick or a grind it jumps for
    btl = x.br(x.and_(x.not_(v("Vert")), x.eqi(v("Trick"), 0), x.eqi(v("TrickQ"), 0), x.not_(v("ApGrind"))))
    vx, vy, _ = x.brk(v("Vel"))
    lead = lambda: x.vadd(x.loc(), x.vmul(x.vec(vx, vy, 0.0), R.AP_TILT_LEAD))
    tl, okl, hl = x.trace(lead(), x.up(lead(), -R.AP_DROP), ignore=ign()); hbl = x.hit(hl)
    s_n = x.setv("ApTiltN", x.vsel(okl, "@%s.ImpactNormal" % hbl, x.vec(0.0, 0.0, 1.0)))
    tilt = [x.setv("InPitch", _k(x, "DS_ApTiltP", Fwd=v("Fwd"), Up=v("Up"), N=v("ApTiltN"), DT=dt)),
            x.setv("InRoll", _k(x, "DS_ApTiltR", Fwd=v("Fwd"), Up=v("Up"), N=v("ApTiltN"), DT=dt))]
    g.chain(s_tq, *air_end); g.chain(bfirst + ":else", air_end[0]); g.chain(air_end[-1], btl)
    g.chain(btl + ":then", tl, s_n, *tilt, blv); g.chain(btl + ":else", blv)
    # on the ground: aim, steer, speed; the line ahead
    ground = [x.setv("ApHop", False), x.setv("ApAir", False), x.setv("ApGrind", False), x.setv("AvoidT", x.sub(v("AvoidT"), dt)),
              x.setv("ApSteer", _k(x, "DS_ApSteer", Fwd=v("Fwd"), Up=v("Up"), Pos=x.loc(),
                                   Aim=_k(x, "DS_ApAim", Pos=x.loc(), Goal=v("ApGoal"), TDir=v("ApTDir"), TSpeed=v("ApTS")), M=v("TurnMul"))),
              x.setv("ApWant", _k(x, "DS_ApWant", Pos=x.loc(), Goal=v("ApGoal"), Fwd=v("Fwd"), TSpeed=v("ApTS"), Top=v("TopSpeed")))]
    start = lambda: x.vadd(x.loc(), x.vmul(v("Up"), B.CENTER_Z * 100.0))
    ts_, oks, hs = x.trace(start(), x.vadd(start(), x.vmul(v("Along"), _k(x, "DS_ApSee", Speed=v("Speed")))), ignore=ign()); hbs = x.hit(hs)
    imp, nrm = "@%s.ImpactPoint" % hbs, "@%s.ImpactNormal" % hbs
    bw = x.br(x.and_(oks, x.lt(x.dot(nrm, v("Up")), R.WALL_COS)))
    a0 = lambda: x.vadd(x.vadd(imp, x.vmul(v("Along"), R.AP_TOP_IN)), x.vec(0.0, 0.0, R.AP_TOP_UP))
    ax, ay, _ = x.brk(a0())
    tt, okt, ht = x.trace(a0(), x.vec(ax, ay, _z(x, x.loc())), ignore=ign()); hbt = x.hit(ht)
    s_top = x.setv("ApTop", x.sel(okt, x.sub(_z(x, "@%s.ImpactPoint" % hbt), _z(x, x.loc())), 1.0e4))
    blow = x.br(_k(x, "DS_ApLow", H=v("ApTop")))
    bpop = x.br(x.and_(_k(x, "DS_ApPop", D=x.dist2d(imp, x.loc()), Speed=v("Speed"), H=v("ApTop")), x.not_(v("EscStop"))))
    pop = [x.setv("PopNow", True), x.setv("PopCharge", R.CHARGE_FULL), x.setv("ApGrind", _k(x, "DS_ApGrindRoll", R=x.m("RandomFloat"))),
           x.setv("ApDH", v("ApTop")), x.setv("ApHop", True), x.setv("ApPops", x.addi(v("ApPops"), 1))]
    wall = [x.setv("AvoidSide", _k(x, "DS_ApWallSteer", Fwd=v("Fwd"), N=nrm, Steer=_k(x, "DS_ApAvoid", T=v("AvoidT"), Side=v("AvoidSide"), Steer=v("ApSteer")))),
            x.setv("AvoidT", R.AP_AVOID_T)]
    avoid = [x.setv("ApSteer", _k(x, "DS_ApAvoid", T=v("AvoidT"), Side=v("AvoidSide"), Steer=v("ApSteer"))),
             x.setv("ApWant", _k(x, "DS_ApAvoidWant", T=v("AvoidT"), Want=v("ApWant")))]
    g.chain(bair + ":else", *ground, ts_, bw)
    g.chain(bw + ":then", tt, s_top, blow)
    g.chain(blow + ":then", bpop); g.chain(bpop + ":then", *pop, avoid[0]); g.chain(bpop + ":else", avoid[0])
    g.chain(blow + ":else", *wall, avoid[0])
    g.chain(bw + ":else", avoid[0])
    g.chain(*avoid)
    # an edge on the way: searched every AP_EDGE_EVERY, ground with AP_GRIND_P (one roll per edge: AP_EDGE_SKIP)
    travel = lambda: x.vmul(v("Along"), v("Speed"))
    s_et = x.setv("EdgeT", x.sub(v("EdgeT"), dt))
    be = x.br(x.and_(x.le(v("EdgeT"), 0.0), x.ge(v("Speed"), R.GRIND_MIN), x.not_(v("EscStop")), x.not_(v("PopNow"))))
    fe = x.do_self("Find Edge", Travel=travel(), Fall="0.0")
    bsn = x.br(x.and_(v("EdgeFound"), _k(x, "DS_ApGrindRoll", R=x.m("RandomFloat"))))
    sn = x.do_self("Snap", Travel=travel())
    g.chain(avoid[-1], s_et, be)
    g.chain(be + ":then", fe, x.setv("EdgeT", x.sel(v("EdgeFound"), R.AP_EDGE_SKIP, R.AP_EDGE_EVERY)), bsn)
    g.chain(bsn + ":then", sn, *_inputs(x, 0.0, 0.0, 0.0), blv)
    # leaving: no push, no steer; then the inputs
    bst = x.br(v("EscStop"))
    fin = _inputs(x, _k(x, "DS_ApThr", Speed=v("Speed"), Want=v("ApWant"), Up=v("Up")), _k(x, "DS_ApBrk", Speed=v("Speed"), Want=v("ApWant"), Up=v("Up")),
                  v("ApSteer"))
    g.chain(be + ":else", bst); g.chain(bsn + ":else", bst)
    g.chain(bst + ":then", x.setv("ApWant", 0.0), x.setv("ApSteer", 0.0), fin[0]); g.chain(bst + ":else", fin[0])
    g.chain(*fin, blv)
    return fn("Auto Step", [param("DT", "float")], graph=g)


def f_catch_up():
    """tests/sim_ride.py catch_up(): the board onto the ground under its place (a line from AP_TOP_UP above to AP_CATCH_DOWN below,
    past its rider and the target), level on it, heading the target's course, the target's speed (at most PUSH_TOP); CatchOk. No
    ground there: nothing (it tries again next tick)."""
    g = G(); x = X(g, "cu"); v = x.var
    tr, ok, hr = x.trace(x.up(v("ApGoal"), R.AP_TOP_UP), x.up(v("ApGoal"), -R.AP_CATCH_DOWN), ignore=[v("Rider"), v("FollowTarget")]); hb = x.hit(hr)
    n = "@%s.ImpactNormal" % hb
    b = x.br(ok)
    g.chain("entry", x.setv("CatchOk", False), tr, b)
    g.chain(b + ":then", x.setv("Up", n), x.setv("Fwd", _k(x, "DS_Along", Fwd=v("ApTDir"), N=n)), x.do_self("Place", Loc="@%s.ImpactPoint" % hb),
            x.setv("Speed", x.fmin(v("ApTS"), R.PUSH_TOP)), x.setv("Airborne", False), x.setv("Grind", R.NO_GRIND), x.do_self("Reset Tricks"),
            x.setv("StuckT", 0.0), x.setv("WaitT", 0.0), x.setv("ApLastOk", False), x.setv("Catches", x.addi(v("Catches"), 1)), x.setv("CatchOk", True))
    return fn("Catch Up", graph=g)


def f_escort_place():
    """The board on the ground SPAWN_AHEAD before the pilot's feet, across his facing (yaw = his - 90: he steps on from the heel side,
    as BP_DS_Caller places Jodi's), lying still; Rider = Pilot, CMD_MOUNT. No ground, or the pilot lies (ragdoll, dead): EscOk false, nothing moves."""
    import ds_bp_board as BD
    g = G(); x = X(g, "ep"); v = x.var; who = lambda: v("Pilot")
    fx, fy, _ = x.brk(x.call(E_ACTOR, "GetActorForwardVector", self=who()))
    ahead = lambda: x.vadd(x.loc(who()), x.vmul(x.normal(x.vec(fx, fy, 0.0)), ST.SPAWN_AHEAD))
    tr, ok, hr = x.trace(ahead(), x.up(ahead(), -ST.SPAWN_TRACE), ignore=who()); hb = x.hit(hr)
    yaw = x.sub(x.yaw_of(x.call(E_ACTOR, "K2_GetActorRotation", self=who())), 90.0)
    n = "@%s.ImpactNormal" % hb
    b = x.br(ok)
    fwd = _k(x, "DS_Along", Fwd=x.m("GetForwardVector", InRot=x.rot(yaw)), N=n)
    bly = x.br(x.not_(_lying(x, who())))                          # 2026-12-15: never under a pilot lying on the ground
    g.chain("entry", x.setv("EscOk", False), bly); g.chain(bly + ":then", tr, b)
    g.chain(b + ":then", x.setv("Up", n), x.setv("Fwd", fwd), x.do_self("Place", Loc=x.up("@%s.Location" % hb, ST.SPAWN_LIFT)),
            x.setv("Speed", 0.0), x.setv("Airborne", False), x.setv("Resting", False), x.setv("Grind", R.NO_GRIND), x.setv("Hold", R.HOLD_NONE),
            x.setv("Rider", who()), x.setv("Cmd", BD.CMD_MOUNT), x.setv("EscOk", True))
    return fn("Escort Place", graph=g)


def _lying(x, who):
    """The game's Is Ragdoll ? of a valid character, or no health left (2026-12-15); a pure cast to Character_Base first (the pin is a
    Character)."""
    c = x.nid("cb"); x.g.cast(c, BD_P_CB, who, pure=True); cb = "@%s.AsCharacter Base" % c
    # 2026-12-19 (play test video: a follower lay on her back and was dragged along by her board): also her body in physics (pelvis
    # simulated) without the game's ragdoll state (AltUI's ragdolls, a hit)
    sim = x.call(E_PRIM, "IsSimulatingPhysics", self=x.var("Mesh", cls=E_CHAR, obj=who), BoneName="pelvis")
    return x.or_(x.call(BD_P_CB, "Is Ragdoll ?", out="yes", self=cb), x.le(x.var("Health", cls=BD_P_CB, obj=cb), 0.0), sim)


def f_pilot_check():
    """2026-12-15: PilotLying (Is Ragdoll ? or no health) and PilotBusy (lying, or any montage plays on her while she neither rides nor
    carries: the game's knock-down, get-up, hit, draw ...) of a valid pilot; none: both false."""
    g = G(); x = X(g, "pc"); v = x.var; who = lambda: v("Pilot")
    bv = x.br(x.call(K_SYS, "IsValid", Object=who()))
    anim = x.call(E_SKMC, "GetAnimInstance", self=x.var("Mesh", cls=E_CHAR, obj=who()))
    busy = x.and_(x.not_(v("Mounted")), x.eqi(v("CarryPh"), 0), x.call(E_ANIMI, "IsAnyMontagePlaying", self=anim))
    # 2026-12-19: riding, the game's knock-down (Female_KnockDown, a hit ...) is the active montage on her, not our pose: she is down too
    act = x.call(E_ANIMI, "GetCurrentActiveMontage", self=anim)
    knocked = x.and_(v("Mounted"), x.call(K_SYS, "IsValid", Object=act), x.not_(x.m("EqualEqual_ObjectObject", A=act, B=v("Pose"))))
    g.chain("entry", bv)
    g.chain(bv + ":then", x.setv("PilotLying", x.or_(_lying(x, who()), knocked)), x.setv("PilotBusy", x.or_(v("PilotLying"), busy)))
    g.chain(bv + ":else", x.setv("PilotLying", False), x.setv("PilotBusy", False))
    return fn("Pilot Check", graph=g)


def f_escort_step():
    import ds_bp_board as BD
    g = G(); x = X(g, "es"); v = x.var
    bv = x.br(x.call(K_SYS, "IsValid", Object=v("Pilot")))
    b0 = x.br(x.and_(x.eqi(v("EscState"), vh.ST_ARRIVING), v("Mounted"), x.eqi(v("Phase"), BD.PH_RIDE)))
    bd = x.br(x.and_(x.eqi(v("EscState"), vh.ST_ARRIVING), x.eqi(v("CarryPh"), BD.CARRY_ON), x.eqi(v("Cmd"), BD.CMD_NONE)))
    b2 = x.br(x.and_(x.eqi(v("EscState"), vh.ST_LANDING), x.not_(v("Mounted")),
                     x.or_(x.eqi(v("CarryPh"), BD.CARRY_NONE), x.eqi(v("CarryPh"), BD.CARRY_ON))))
    # play test 3: arriving or following, she must be on it. The board lies (a drop cut short or without ground: Lay Down; anything
    # else that left her standing beside it) and nothing is under way: it comes to her feet again and she gets on (Escort Place);
    # no ground there: it tries again next tick. Before, such a board lay there and she stood beside it until AltUI gave up.
    bre = x.br(x.and_(x.or_(x.eqi(v("EscState"), vh.ST_ARRIVING), x.eqi(v("EscState"), vh.ST_FOLLOWING)), x.not_(v("Mounted")),
                      x.eqi(v("CarryPh"), BD.CARRY_NONE), x.eqi(v("Cmd"), BD.CMD_NONE), x.not_(v("PilotBusy")), x.not_(v("Fight"))))
    # 2026-12-15: down (ragdoll, dead) on the board or with it on her back: she lets go, the game gets her up (before, she stayed seated
    # and Rider Tick held her on the Seat against the game's ragdoll every tick: lying, bouncing, the board at her feet)
    bdm = x.br(x.and_(v("Mounted"), v("PilotLying")))
    bdc = x.br(x.and_(x.gti(v("CarryPh"), BD.CARRY_NONE), v("PilotLying")))
    # 2026-12-15: AltUI wants her to fight (AltUI Vehicle Fight): riding or arriving -> landing (she brakes, gets off, the board stays);
    # carrying -> she drops it beside her (Release without the mount); then Weapon Back Check, and AltUI gives her AI back at state 3
    bfr = x.br(x.and_(v("Fight"), x.or_(x.eqi(v("EscState"), vh.ST_ARRIVING), x.eqi(v("EscState"), vh.ST_FOLLOWING))))
    bfc = x.br(x.and_(v("Fight"), x.eqi(v("CarryPh"), BD.CARRY_ON), x.eqi(v("Cmd"), BD.CMD_NONE)))
    # 2026-12-15: parked, no fight, she is up and her board lies near: she picks it up again (after a fight or a fall)
    near = x.le(x.dist2d(x.loc(), x.loc(v("Pilot"))), C.REPICK_NEAR)
    brp = x.br(x.and_(x.eqi(v("EscState"), vh.ST_PARKED), x.not_(v("Fight")), x.not_(v("Mounted")), x.eqi(v("CarryPh"), BD.CARRY_NONE),
                      x.eqi(v("Cmd"), BD.CMD_NONE), x.not_(v("PilotBusy")), near))
    # play test 2026-12-24 (DeadInline, the same here): Jodi stowed hers (no board of her own any more, JodiHas from the caller's Sync
    # Looks): parked and carrying, she stows hers too (CMD_STOW: gone, her weapon back in EndPlay) and says state 4 at once, so AltUI
    # forgets it and summons a fresh board when Jodi rides again
    bst = x.br(x.and_(x.eqi(v("EscState"), vh.ST_PARKED), x.eqi(v("CarryPh"), BD.CARRY_ON), x.not_(v("JodiHas")), x.eqi(v("Cmd"), BD.CMD_NONE),
                      x.not_(v("Fight")), x.not_(v("PilotBusy"))))
    g.chain("entry", bv)
    g.chain(bv + ":else", x.setv("EscState", vh.ST_GONE), x.do_self("Vanish"))
    g.chain(bv + ":then", x.do_self("Pilot Check"), bst)
    g.chain(bst + ":then", x.setv("EscState", vh.ST_GONE), x.setv("Cmd", BD.CMD_STOW), x.setv("Stows", x.addi(v("Stows"), 1)))
    g.chain(bst + ":else", bdm)
    g.chain(bdm + ":then", x.do_self("Unseat"), x.setv("Downs", x.addi(v("Downs"), 1)), bdc); g.chain(bdm + ":else", bdc)
    g.chain(bdc + ":then", x.do_self("Lay Down"), x.setv("Downs", x.addi(v("Downs"), 1)), bfr); g.chain(bdc + ":else", bfr)
    g.chain(bfr + ":then", x.setv("EscState", vh.ST_LANDING), x.setv("EscStop", True), x.setv("Fights", x.addi(v("Fights"), 1)), bfc)
    g.chain(bfr + ":else", bfc)
    g.chain(bfc + ":then", x.setv("Cmd", BD.CMD_DROP), b0); g.chain(bfc + ":else", b0)
    g.chain(b0 + ":then", x.setv("EscState", vh.ST_FOLLOWING), bd); g.chain(b0 + ":else", bd)
    g.chain(bd + ":then", x.setv("Cmd", BD.CMD_DROP), b2); g.chain(bd + ":else", b2)
    g.chain(b2 + ":then", x.setv("EscState", vh.ST_PARKED), x.setv("EscStop", False), bre); g.chain(b2 + ":else", bre)
    g.chain(bre + ":then", x.do_self("Escort Place"), x.setv("Remounts", x.addi(v("Remounts"), x.seli(v("EscOk"), 1, 0))), brp)
    g.chain(bre + ":else", brp)
    g.chain(brp + ":then", x.setv("Carrier", v("Pilot")), x.setv("Cmd", BD.CMD_PICK), x.setv("Repicks", x.addi(v("Repicks"), 1)))
    return fn("Escort Step", [param("DT", "float")], graph=g)


def f_summon():
    g = G(); x = X(g, "vs"); who = "@entry.Pilot"
    bv = x.br(x.call(K_SYS, "IsValid", Object=who)); bo = x.br(x.var("EscOk"))
    g.chain("entry", bv)
    g.chain(bv + ":then", x.setv("Pilot", who), x.setv("Escort", True), x.setv("EscStop", False), x.setv("FollowSeen", False),
            x.setv("ApHDir", x.vec(0.0, 0.0, 0.0)), x.setv("ApRevT", 0.0), x.setv("ApSlowT", 0.0), x.do_self("Escort Place"), bo)
    g.chain(bo + ":then", x.setv("EscState", vh.ST_FOLLOWING), x.ret(Accepted="true"))
    g.chain(bo + ":else", x.setv("EscState", vh.ST_GONE), x.ret(Accepted="false"))
    g.chain(bv + ":else", x.ret(Accepted="false"))
    return fn(vh.FN_SUMMON, [param("Pilot", "object:" + E_CHAR)], [param("Accepted", "bool")], graph=g)


def f_state():
    g = G(); x = X(g, "vt")
    g.chain("entry", x.ret(State=x.var("EscState")))
    return fn(vh.FN_STATE, outputs=[param("State", "int")], graph=g)


def events(g):
    """Follow, Disembark, Board, Dismiss in the board's event graph (interface events without an output)."""
    import ds_bp_board as BD
    x = X(g, "vh"); v = x.var
    fo = "vh_fo"; g.event(fo, vh.BPI, vh.FN_FOLLOW)
    g.chain(fo, x.setv("FollowSeen", x.and_(v("FollowSeen"), x.m("EqualEqual_ObjectObject", A=v("FollowTarget"), B="@%s.Target" % fo))),
            x.setv("FollowTarget", "@%s.Target" % fo), x.setv("FollowOffset", "@%s.Offset" % fo))
    # Disembark: arriving or following -> landing: it stops and gets off with the board (a drop still asked for is cancelled)
    di = "vh_di"; g.event(di, vh.BPI, vh.FN_DISEMBARK)
    bd = x.br(x.or_(x.eqi(v("EscState"), vh.ST_ARRIVING), x.eqi(v("EscState"), vh.ST_FOLLOWING)))
    bca = x.br(x.eqi(v("CarryPh"), BD.CARRY_ON))
    g.chain(di, bd); g.chain(bd + ":then", x.setv("EscState", vh.ST_LANDING), x.setv("EscStop", True), bca)
    g.chain(bca + ":then", x.setv("Cmd", BD.CMD_NONE))
    # Board: parked with a pilot -> arriving: a carried board drops and he gets on (Escort Step asks until it drops); a lying board
    # comes to his feet; no ground there: state 4, gone
    bo = "vh_bo"; g.event(bo, vh.BPI, vh.FN_BOARD)
    bb = x.br(x.and_(x.eqi(v("EscState"), vh.ST_PARKED), x.call(K_SYS, "IsValid", Object=v("Pilot"))))
    bc = x.br(x.eqi(v("CarryPh"), BD.CARRY_ON))
    bl = x.br(x.and_(x.eqi(v("CarryPh"), BD.CARRY_NONE), x.not_(v("Mounted")), x.not_(v("PilotBusy"))))   # busy (down): Escort Step later
    bok = x.br(v("EscOk"))
    g.chain(bo, bb); g.chain(bb + ":then", x.setv("EscStop", False), x.setv("Fight", False), x.setv("EscState", vh.ST_ARRIVING), bc)
    g.chain(bc + ":then", x.setv("Cmd", BD.CMD_DROP)); g.chain(bc + ":else", bl)
    g.chain(bl + ":then", x.do_self("Escort Place"), bok); g.chain(bok + ":else", x.setv("EscState", vh.ST_GONE), x.do_self("Vanish"))
    # 2026-12-15: Fight (AltUI's Veh Fight): Escort Step lands her, or she drops the board she carries; false: the fight is over
    fi = "vh_fi"; g.event(fi, vh.BPI, vh.FN_FIGHT)
    g.chain(fi, x.setv("Fight", "@%s.Fight" % fi))
    # Dismiss: off (riding: set down over the board; carrying: the board goes with it) and gone
    dm = "vh_dm"; g.event(dm, vh.BPI, vh.FN_DISMISS)
    g.chain(dm, x.setv("EscState", vh.ST_GONE), x.do_self("Vanish"))


ESC_COUNTS = [("Tricks", "tricks"), ("Grinds", "grinds"), ("ApPops", "ollies"), ("Glances", "glances"), ("Catches", "catch-ups"),
              ("RawCrash", "crashes cleared"), ("Remounts", "remounts"), ("Downs", "let go lying"), ("Fights", "fights"), ("Repicks", "picked up again"),
              ("Stows", "stowed")]          # (the board's counter, its label)


def functions(): return [f_auto_step(), f_catch_up(), f_escort_place(), f_pilot_check(), f_escort_step(), f_summon(), f_state()]


def variables():
    f = lambda n, d="0.0": var(n, "float", default=d)
    b = lambda n: var(n, "bool")
    return [b("Escort"), var("Pilot", "object:" + E_CHAR), var("EscState", "int", default=str(vh.ST_ARRIVING)), b("EscStop"), b("EscOk"),
            var("FollowTarget", "object:" + E_ACTOR), var("FollowOffset", VEC), var("FollowVel", VEC), var("FollowLast", VEC), b("FollowSeen"),
            var("ApTPos", VEC), var("ApTDir", VEC), f("ApTS"), f("ApTH"), var("ApGoal", VEC), f("ApDist"), f("ApLast"), b("ApLastOk"), f("StuckT"), f("WaitT"), f("AvoidT"),
            f("AvoidSide", "1.0"), f("EdgeT"), f("GrindFor"), b("ApGrind"), b("ApAir"), b("ApHop"), f("ApDH"), f("ApTop"), f("ApSteer"),
            f("ApWant"), b("CatchOk"), var("ApPops", "int", default="0"), var("Catches", "int", default="0"), var("RawCrash", "int", default="0"),
            var("Glances", "int", default="0"), var("Remounts", "int", default="0"),
            # 2026-12-15: down and fight
            b("PilotLying"), b("PilotBusy"), b("Fight"), var("Downs", "int", default="0"), var("Fights", "int", default="0"),
            var("Repicks", "int", default="0"),
            # stage 7: the course held through reversals
            f("ApSlowT"), f("ApRevT"), var("ApHDir", VEC),
            # play test 3: the surface its air control aims at
            var("ApTiltN", VEC),
            # play test 2026-12-24: Jodi has a board of her own (BP_DS_Caller's Sync Looks); none -> a parked, carried board is stowed too
            var("JodiHas", "bool", default="true"), var("Stows", "int", default="0")]
