"""BP_DS_Board: the board as a plain Actor (no possess). The caller spawns it in front of Jodi and commands it through variables
(Rider, Cmd = CMD_MOUNT / CMD_LEAVE / CMD_GONE, DiagOn). Mounted, it moves itself every tick (Ride Tick): four wheel traces along the board's
-up give ground normal and contact (only surfaces within 60 deg of the board, at least 3 wheels); the up follows the normal, the
heading turns about the up, the speed follows push, brake, rolling resistance and gravity along the slope of the heading laid into
the ground plane; a line ahead at CENTER_Z stops it at walls; without ground it flies (gravity, vert
lock after a vert wall) until a line along the flight hits something, where it lands. Ride Tick sets Crash (DS_CrashKind) at a
wall and at a bad landing; tests/sim_ride.py is the same order of steps in 2D.
Stage 1 (Phase): PH_MOUNT plays the Mount clip, PH_RIDE rides (clip per tick: Brake, Push cycle or Lean), PH_DISMOUNT plays the
Dismount clip and steps her off on the heel side; a crash or a fast J throws her off (Throw Off: launched along the flight, Stumble
or Fall animation, after a hard fall her move input stays off for HARD_FALL_HOLD). Without a rider (PH_IDLE) the board rolls on
without input until it rests (Resting); CMD_GONE destroys it. Her pose is our montage held in DefaultSlot (ds_bp_pose / Hold Pose). Rider attached to Seat in MOVE_None (AltUI's rule for vehicles), her move
input ignored, collision off; the board is the view target, Helm applies her look input like an earlier vehicle mod's ship and turns the view
to the heading when the mouse rests. The diagnostic panel W_DS_Diag shows the values ten times a second while DiagOn.
Stage 2: the caller hands the look of the board's rider over (LookTex, LookFitA, LookFitB, LookGrip, LookFig, LookRev, LookDirty);
Apply Look puts it onto the mesh at the next tick. Without a rider the board keeps what it shows.
Stage 3: Read Input charges the pop (space, on the ground; no push or brake then), a release on the ground sets PopNow, a fresh trick
key press in the air queues the trick of the held directions (TrickQ), A/D spin unless locked (a key held at the take-off or the
one that chose the trick spins only after its release). Ride Tick pops after the ground step (DS_PopVel), in the air starts the
queued trick after the pop, runs and ends it (a shove-it turns the model round: DeckFlip), spins (DS_Spin), and lands only within
LAND_MAX of the surface, LAND_YAW of the nose or tail line and with no trick open (else a crash); LandKind picks the landing clip.
Deck Pose puts the model where the trick has it (DS_DeckRot / DS_DeckLoc); she stays on Seat. Clip Step picks pop, trick, air,
landing, charge crouch, brake, push or the lean at the crouch level (DS_Crouch, DS_CrouchLevel); Hold Pose plays a new montage with
a short cross-fade when the clip changes. While she rides, the game's input on Jodi is off (Jodi."Set Input Control Enabled", as
an earlier vehicle mod): no jump, no shot, no aim; menus give it back, Hold Game Input takes it again.
Stage 4: the right mouse button. Read Input: a fresh press on the ground (GrindNow), held in the air (GrindArm; locked after a grind
until let go), the manual's kind (W: nose manual); no push or brake in a grind or manual (A/D are the balance). Find Edge sweeps a
grid of spheres down round the board, reads the ground under each and the top inside each contact, keeps the nearest contact that
passes the two-plane test (DS_Crease), then reads whether it is a rail (line C) and the edge's direction; Snap puts the board on it
(50-50 or boardslide, DS_Grind*). Ride Tick: while Grind, Grind Step (speed, balance, pop, follow the edge with one sphere, end,
stall; Leave Grind turns it back to its travel and takes off, the air step follows); on the ground Manual Step and Press Grind (grind
or manual); in the air Air Grind before the landing line. Deck Pose holds the model tipped (DS_HoldRot / DS_HoldLoc) for manuals and
boardslides on an edge with a top; Clip Step shows the balance clips; Balance Hud keeps W_DS_Balance on screen for the player."""
from bpdsl import G, blueprint, component, fn, param, var, K_GS, K_SYS, K_STR, K_WBL, E_ACTOR, E_USERWIDGET, E_WIDGET, P_JODI, P_PC
from ds_expr import X, num, VEC, ROT, E, E_CHAR, E_CMC, E_MOVE, E_PAWN, E_PC, E_SCENECOMP, E_SPRINGARM, E_CTRL
from bpdsl import P_CPB, P_CB, P_GS2, P_HUD, E_IMAGE
from ds_expr import E_SKMC, E_ANIMI, E_PRIM
import math
import ds_bp_ride, ds_bp_pose, ds_bp_carry, ds_bp_escort, ds_bp_sound, ds_bp_stamp
import vehicles as vh
from deadsk8 import names, board as B, settings as ST, ride as R, pose as P, carry as C, sound as SN, ui as UI, stamp as SM

CMD_NONE, CMD_MOUNT, CMD_LEAVE, CMD_GONE = 0, 1, 2, 3
CMD_PICK, CMD_DROP, CMD_STOW, CMD_LEAVE_PICK = 4, 5, 6, 7     # stage 5: pick up (Carrier set), drop and jump on, stow, get off and pick up
CARRY_NONE, CARRY_PICK, CARRY_ON, CARRY_DROP = 0, 1, 2, 3     # CarryPh
CARRY_IN = 0.25                   # s: the carry pose blends in (and the pick blends out) this long before the pick's end
CARRY_STOP = 0.2                  # s: the carry pose blends out
CARRY_GRACE = 0.1                 # s: a pick or drop montage not playing after this is taken as interrupted (knock-down, death ...)
P_ITEMCOMP_C = "/Game/Project/Classes/Items/ItemComponent.ItemComponent_C"
P_WEAPON_C = "/Game/Project/Actors/Weapons/Weapon_Base.Weapon_Base_C"
P_CNPC = "/Game/Project/Character/Npc/Character_NPC"     # play test 2: a follower (AltUI's BP_AltUIFollower / BP_AltUIJason are its children)
# play test 2: the keys whose game actions draw her weapon (DefaultInput.ini: Fire, Aim, Reload, ToggleWeapon, Pose); while Jodi carries
# the board, the board's own input (above her pawn's on the stack) takes them, so the draw never starts. Walking, Space, E, C ... go on
DRAW_KEYS = ["LeftMouseButton", "RightMouseButton", "R", "Q", "X"]
E_NAVMOVE = E + "NavMovementComponent"
PH_IDLE, PH_MOUNT, PH_RIDE, PH_DISMOUNT = 0, 1, 2, 3
CLIP_NAMES = [n for n, _, _ in P.CLIPS]
POSE_SLOT = "DefaultSlot"         # her AnimBP's slot the game's own montages play in
POSE_LOOPS = 9999                 # the held pose never runs out
POSE_BLEND = 0.2                  # s blend in / out of the held pose
POSE_XFADE = 0.1                  # s cross-fade when the clip changes (stage 3; before, the position jumped)
FALL_BLEND = (0.15, 0.25)         # s blend in / out of a fall animation
CPB_CAST = "AsCharacter Player Base"
HARD_OVER = "Hard Fall Over"      # custom event the hard-fall timer calls
NOCOL = '(CollisionEnabled=NoCollision,CollisionProfileName="NoCollision")'
# 0.2.0 Falls hurt Jodi / Ragdoll on hard falls (modtools internal design notes)
CB_CAST = "AsCharacter Base"
GS_CAST = "AsTKA Game State"      # the cast's output pin as the engine names it (an earlier vehicle mod's eh_bp_ship.py)
# 2026-12-18 (play test: the zombie get-up looked like a zombie and took 5.5 s): Jodi's own knock-down montage, whose sections end
# with her own get-up; played from the last still lying frame. Section "Back" (Female_Fall_B, montage 3.1667 .. 6.7667 s; she lies on
# her back from 0.5 s, still until 2.1 s) for the game's "Default" (pelvis roll >= 0, face up); "Front" (Female_Fall_F, 0 .. 3.1667 s;
# on her belly, still until 1.0 s) for "Second" (face down). The root does not move in these parts (measured 2026-12-18).
GETUP_MONTAGE = "/Game/Project/Character/Jodi/Montages/Female_KnockDown.Female_KnockDown"
GETUP_BACK = ("Back", 3.1667 + 2.1, 6.7667)       # section, start in the montage (s), its end
GETUP_FRONT = ("Front", 1.0, 3.1667)
# 2026-12-19: the montage's sections are these two sequences (Back = Female_Fall_B: face DOWN, Front = Female_Fall_F: on her back);
# played directly as a dynamic montage with no blend in from the still lying frame. Play Montage blended in from the riding pose
# for a moment: her legs looked twisted (screenshot 2026-12-19). (sequence, start s, end s)
GETUP_SEQ_BACK = ("/Game/Project/Character/Jodi/Animations/Female_Fall_B.Female_Fall_B", 2.1, 3.6)
GETUP_SEQ_FRONT = ("/Game/Project/Character/Jodi/Animations/Female_Fall_F.Female_Fall_F", 1.0, 3.1667)
GETUP_BLEND_OUT = 0.25
RAG_NONE, RAG_LYING, RAG_GETUP = 0, 1, 2      # RagPh


def _loc(v): return "(X=%r,Y=%r,Z=%r)" % B.cm(v)
def _pc(x): return x.call(K_GS, "GetPlayerController", PlayerIndex="0")
def _cmc(x, who): return x.var("CharacterMovement", cls=E_CHAR, obj=who)
def _k(x, fn, **inp): return x.self_fn(fn, **inp)                       # a pure DS_* call, output "Out"
def _z(x, v): return x.brk(v)[2]


def _seat_tf(x, who):
    """Her capsule's transform relative to Seat so that her mesh stands on it: the inverse of the mesh's relative transform."""
    rl = x.var("RelativeLocation", cls=E_SCENECOMP, obj=x.var("Mesh", cls=E_CHAR, obj=who))
    rr = x.var("RelativeRotation", cls=E_SCENECOMP, obj=x.var("Mesh", cls=E_CHAR, obj=who))
    return x.m("InvertTransform", T=x.m("MakeTransform", Location=rl, Rotation=rr, Scale="1.0,1.0,1.0"))


def _heading_yaw(x): return x.yaw_of(x.m("Conv_VectorToRotator", InVec=x.var("Fwd")))


def _arm_target(x):
    """2026-12-18: the arm length the camera wants: ARM_LEN in cm times CamZoom (the mouse wheel, set by the caller)."""
    return x.mul(B.ARM_LEN * 100.0, x.var("CamZoom"))


def _arm_len(x, v): return x.setv("TargetArmLength", v, cls=E_SPRINGARM, obj=x.var("Arm"))


def f_mount():
    g = G(); x = X(g, "mt"); who = lambda: x.var("Rider")
    bv = x.br(x.call(K_SYS, "IsValid", Object=who()))
    steps = [
        x.do_self("Fall Tilt Off"),                                     # 2026-12-19: her mesh upright before the seat reads it
        x.do(E_MOVE, "StopMovementImmediately", self=_cmc(x, who())), x.do(E_CMC, "DisableMovement", self=_cmc(x, who())),   # MOVE_None
        x.setv("SavedYaw", x.var("bUseControllerRotationYaw", cls=E_PAWN, obj=who())),
        x.setv("bUseControllerRotationYaw", "false", cls=E_PAWN, obj=who()),
        x.do(E_ACTOR, "SetActorEnableCollision", self=who(), bNewActorEnableCollision="false"),
        x.do(E_ACTOR, "K2_AttachToComponent", self=who(), Parent=x.var("Seat"), SocketName="None", LocationRule="KeepWorld",
             RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies="false"),
        x.do(E_ACTOR, "K2_SetActorRelativeTransform", self=who(), NewRelativeTransform=_seat_tf(x, who()), bSweep="false", bTeleport="true"),
    ]
    # the player's rider only (stage 6: a follower's board touches no input, control rotation or view of the player)
    player = [
        x.do(E_CTRL, "SetIgnoreMoveInput", self=_pc(x), bNewMoveInput="true"),                    # a counter: paired in Unseat
        x.do_self("Game Input", On="false"),                                                     # stage 3: no jump, shot, aim
        x.do(E_CTRL, "SetControlRotation", self=_pc(x), NewRotation=x.m("MakeRotator", Roll="0.0", Pitch=num(ST.CAM_PITCH0), Yaw=_heading_yaw(x))),
        x.do(E_PC, "SetViewTargetWithBlend", self=_pc(x), NewViewTarget=x.me(), BlendTime="0.4", BlendFunc="VTBlend_EaseInOut", BlendExp="2.0",
             bLockOutgoing="false"),
        _arm_len(x, _arm_target(x)),                                                             # 2026-12-18: the saved zoom at once
    ]
    done = x.setv("Mounted", True)
    bp = x.br(x.not_(x.var("Escort")))
    g.chain("entry", bv); g.chain(bv + ":then", *steps, bp); g.chain(bp + ":then", *player, done); g.chain(bp + ":else", done)
    return fn("Mount", graph=g)


def f_unseat():
    """Her pose out, detached, standing over the board's spot, falling, input and view back (Step Off / Throw Off then place her)."""
    g = G(); x = X(g, "us"); who = lambda: x.var("Rider")
    bv = x.br(x.and_(x.var("Mounted"), x.call(K_SYS, "IsValid", Object=who())))
    hh = x.call(E + "CapsuleComponent", "GetScaledCapsuleHalfHeight", self=x.var("CapsuleComponent", cls=E_CHAR, obj=who()))
    spot = x.up(x.loc(), x.add(hh, B.EXIT_LIFT * 100.0))
    steps = [
        x.do_self("Drop Pose"), x.do_self("Bal Off"),
        x.do(E_ACTOR, "K2_DetachFromActor", self=who(), LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld"),
        x.do(E_ACTOR, "SetActorEnableCollision", self=who(), bNewActorEnableCollision="true"),
        x.do_self("Put Clear", Who=who(), Loc=spot, Rot=x.rot(_heading_yaw(x))),
        x.setv("bUseControllerRotationYaw", x.var("SavedYaw"), cls=E_PAWN, obj=who()),
        x.do(E_CMC, "SetMovementMode", self=_cmc(x, who()), NewMovementMode="MOVE_Falling", NewCustomMode="0"),
    ]
    player = [                                     # stage 6: only for the player's rider (Mount took them only from her)
        x.do(E_CTRL, "SetIgnoreMoveInput", self=_pc(x), bNewMoveInput="false"),
        x.do_self("Game Input", On="true"),
        # stage 5: the blend starts at the board camera's last view (locked). Live, its pivot (ARM_PIVOT, her chest) and its arm, shortened
        # against a ramp or a wall, pulled the view into her body while she was thrown off (ds-test-1 video)
        x.do(E_PC, "SetViewTargetWithBlend", self=_pc(x), NewViewTarget=who(), BlendTime="0.4", BlendFunc="VTBlend_EaseInOut", BlendExp="2.0",
             bLockOutgoing="true"),
        x.do_self("Free Game Dot"),                # 2026-12-18: the game's crosshair back (Hide the crosshair while riding)
    ]
    tail = [x.setv("Mounted", False), x.setv("Phase", PH_IDLE), x.setv("Resting", False)]
    bp = x.br(x.not_(x.var("Escort")))
    g.chain("entry", bv); g.chain(bv + ":then", *steps, bp); g.chain(bp + ":then", *player, tail[0]); g.chain(bp + ":else", tail[0])
    g.chain(*tail)
    return fn("Unseat", graph=g)


def f_put_clear():
    """2026-12-19 (play test: thrown off on a ramp she and the ramp flickered, the camera saw through it, until she stood up and walked
    out): the rider set down with the engine's TeleportTo, which moves her capsule out of whatever it would overlap (a ramp's face, a
    wall the board ran into); only where it finds no free place nearby the plain set as before (no sweep)."""
    g = G(); x = X(g, "pc")
    tp = x.do(E_ACTOR, "K2_TeleportTo", self="@entry.Who", DestLocation="@entry.Loc", DestRotation="@entry.Rot")
    b = x.br("@%s.ReturnValue" % tp)
    g.chain("entry", tp, b)
    g.chain(b + ":else", x.do(E_ACTOR, "K2_SetActorLocationAndRotation", self="@entry.Who", NewLocation="@entry.Loc", NewRotation="@entry.Rot",
                              bSweep="false", bTeleport="true"))
    return fn("Put Clear", [param("Who", "object:" + E_ACTOR), param("Loc", VEC), param("Rot", ROT)], graph=g)


def f_vanish():
    """CMD_GONE: the board goes (the caller has summoned a new one); never with her on it."""
    g = G(); x = X(g, "vn")
    g.chain("entry", x.do_self("Unseat"), x.do_self("Carry Off"), x.setv("DiagOn", False), x.do_self("Diag Off"),
            x.do(E_ACTOR, "K2_DestroyActor", self=x.me()))
    return fn("Vanish", graph=g)


def _set_clip(x, name, phase):
    """Steps: Clip (index in pose.CLIPS), its first frame and frame count for DS_PoseTime, and the phase."""
    return [x.setv("Clip", CLIP_NAMES.index(name)), x.setv("ClipStart", P.clip_start(name)), x.setv("ClipFrames", P.clip_frames(name)),
            x.setv("ClipPhase", phase)]


def f_start_mount():
    """Play test 2: first the board stands upright on the ground under it (a line straight down from REL_TRACE above to REL_TRACE
    below, DS_MountUp; its heading laid onto that, DS_LandFwd): never a ride on its edge or upside down. Then Mount."""
    g = G(); x = X(g, "sm"); v = x.var
    tr, ok, hr = x.trace(x.up(x.loc(), C.REL_TRACE), x.up(x.loc(), -C.REL_TRACE), ignore=v("Rider")); hb = x.hit(hr)
    nu = lambda: _k(x, "DS_MountUp", Ok=ok, N="@%s.ImpactNormal" % hb)
    bok = x.br(ok)
    upright = [x.setv("Fwd", _k(x, "DS_LandFwd", Fwd=v("Fwd"), Up=v("Up"), N=nu())), x.setv("Up", nu()), x.setv("Speed", 0.0),
               x.setv("Airborne", False), x.setv("LieKind", R.LIE_WHEELS)]
    bm = x.br(x.var("Mounted"))                         # Mount refuses without a valid rider: no mount phase then
    mt = x.do_self("Mount")
    g.chain("entry", tr, *upright, bok)
    g.chain(bok + ":then", x.do_self("Place", Loc="@%s.ImpactPoint" % hb), mt); g.chain(bok + ":else", x.do_self("Place", Loc=x.loc()), mt)
    g.chain(mt, bm)
    g.chain(bm + ":then", x.setv("Phase", PH_MOUNT), *_set_clip(x, "Mount", 0.0), x.setv("PushOn", False),
            x.setv("LeanNow", 0.0), x.setv("LookIdle", 0.0), x.setv("Resting", False), x.do_self("Reset Tricks"))
    return fn("Start Mount", graph=g)


def f_do_command():
    """CMD_MOUNT (not mounted): Start Mount. CMD_LEAVE (riding): slow and on the ground the Dismount clip, else thrown off (stumble).
    CMD_GONE: Vanish. Stage 5: CMD_LEAVE_PICK as CMD_LEAVE, then pick up; CMD_PICK (lying, Carrier set): Start Pick; CMD_DROP (carried):
    Start Drop; CMD_STOW (carried): gone. Any other command is cleared."""
    g = G(); x = X(g, "dc"); v = x.var
    # 2026-12-15: never onto a follower lying on the ground (ragdoll, dead): the command is dropped, Escort Step puts her on once she is up
    bm = x.br(x.and_(x.eqi(v("Cmd"), CMD_MOUNT), x.not_(v("Mounted")), x.not_(x.and_(v("Escort"), v("PilotLying")))))
    bg = x.br(x.eqi(v("Cmd"), CMD_GONE))
    bs = x.br(x.and_(x.le(x.abs_(v("Speed")), R.STEP_OFF_MAX), x.not_(v("Airborne")), x.eqi(v("Grind"), 0)))   # stage 4: on an edge: thrown off
    # stage 5: CMD_LEAVE_PICK leaves like CMD_LEAVE and picks the board up after a clean step-off (PickAfter; thrown off: not)
    leave = lambda: x.or_(x.eqi(v("Cmd"), CMD_LEAVE), x.eqi(v("Cmd"), CMD_LEAVE_PICK))
    bl = x.br(x.and_(leave(), v("Mounted"), x.eqi(v("Phase"), PH_RIDE)))
    bpk = x.br(x.and_(x.eqi(v("Cmd"), CMD_PICK), x.not_(v("Mounted")), x.eqi(v("CarryPh"), CARRY_NONE)))
    bdr = x.br(x.and_(x.eqi(v("Cmd"), CMD_DROP), x.eqi(v("CarryPh"), CARRY_ON)))
    bsw = x.br(x.and_(x.eqi(v("Cmd"), CMD_STOW), x.eqi(v("CarryPh"), CARRY_ON)))
    g.chain("entry", bm); g.chain(bm + ":then", x.setv("Cmd", CMD_NONE), x.do_self("Start Mount"))
    g.chain(bm + ":else", bl)
    g.chain(bl + ":then", x.setv("PickAfter", x.eqi(v("Cmd"), CMD_LEAVE_PICK)), x.setv("Cmd", CMD_NONE), bs)
    g.chain(bs + ":then", x.setv("Phase", PH_DISMOUNT), *_set_clip(x, "Dismount", 0.0))
    g.chain(bs + ":else", x.setv("PickAfter", False), x.setv("CrashV", x.vsel(v("Airborne"), v("Vel"), x.vmul(v("Fwd"), v("Speed")))),
            x.do_self("Throw Off", Kind="1"))
    g.chain(bl + ":else", bg); g.chain(bg + ":then", x.setv("Cmd", CMD_NONE), x.do_self("Vanish"))
    g.chain(bg + ":else", bpk); g.chain(bpk + ":then", x.setv("Cmd", CMD_NONE), x.do_self("Start Pick"))
    g.chain(bpk + ":else", bdr); g.chain(bdr + ":then", x.setv("Cmd", CMD_NONE), x.do_self("Start Drop"))
    g.chain(bdr + ":else", bsw); g.chain(bsw + ":then", x.setv("Cmd", CMD_NONE), x.do_self("Carry Off"), x.do(E_ACTOR, "K2_DestroyActor", self=x.me()))
    g.chain(bsw + ":else", x.setv("Cmd", CMD_NONE))
    return fn("Do Command", graph=g)


def f_step_off():
    """After the Dismount clip: she stands STEP_SIDE on the heel side (board -Y) on the ground there, facing as she rode, walking."""
    g = G(); x = X(g, "so"); who = lambda: x.var("Rider")
    bv = x.br(x.and_(x.var("Mounted"), x.call(K_SYS, "IsValid", Object=who())))
    right = x.call(E_ACTOR, "GetActorRightVector", self=x.me())
    rx, ry, _ = x.brk(right)
    side = x.normal(x.vec(rx, ry, 0.0))
    spot = lambda: x.vsub(x.loc(), x.vmul(side, ST.STEP_SIDE))
    tr, ok, hr = x.trace(x.up(spot(), ST.THROW_LIFT), x.up(spot(), -ST.SPAWN_TRACE), ignore=who()); hb = x.hit(hr)
    hh = x.call(E + "CapsuleComponent", "GetScaledCapsuleHalfHeight", self=x.var("CapsuleComponent", cls=E_CHAR, obj=who()))
    face = x.yaw_of(x.m("Conv_VectorToRotator", InVec=side))
    put = lambda at: x.do(E_ACTOR, "K2_SetActorLocationAndRotation", self=who(), NewLocation=x.up(at, x.add(hh, B.EXIT_LIFT * 100.0)),
                          NewRotation=x.rot(face), bSweep="false", bTeleport="true")
    bh = x.br(ok)
    walk = x.do(E_CMC, "SetMovementMode", self=_cmc(x, who()), NewMovementMode="MOVE_Walking", NewCustomMode="0")
    bp = x.br(x.var("PickAfter"))                                        # stage 5: J held on the board: she picks it up now
    g.chain("entry", bv); g.chain(bv + ":then", tr, x.do_self("Unseat"), bh)
    g.chain(bh + ":then", put("@%s.ImpactPoint" % hb), walk); g.chain(bh + ":else", put(spot()), walk)
    g.chain(walk, bp); g.chain(bp + ":then", x.setv("PickAfter", False), x.setv("Carrier", who()), x.do_self("Start Pick"))
    return fn("Step Off", graph=g)


def f_throw_off():
    """A crash or a fast J: her pose out, detached, her capsule THROW_LIFT over the board (lower under a ceiling), turned to where she
    flies (the falls pitch forward along her facing), launched with DS_CrashVel(CrashV), then the stumble or the hard fall."""
    g = G(); x = X(g, "to"); who = lambda: x.var("Rider"); v = x.var
    bv = x.br(x.and_(v("Mounted"), x.call(K_SYS, "IsValid", Object=who())))
    hh = lambda: x.call(E + "CapsuleComponent", "GetScaledCapsuleHalfHeight", self=x.var("CapsuleComponent", cls=E_CHAR, obj=who()))
    base = lambda: x.up(x.loc(), B.AIR_CLEAR * 100.0)
    tr, ok, hr = x.trace(base(), x.up(base(), x.add(ST.THROW_LIFT, hh())), ignore=who()); hb = x.hit(hr)
    _, _, hz = x.brk("@%s.ImpactPoint" % hb); _, _, bz = x.brk(x.loc())
    lift = _k(x, "DS_ThrowLift", Hit=ok, CeilDz=x.sub(hz, bz), HH=hh())   # 2026-12-16: never into the floor (a zombie over the board)
    lx, ly, _ = x.brk(v("LaunchV"))
    flat = lambda: x.vec(lx, ly, 0.0)
    yaw = x.sel(x.ge(x.m("VSize", A=flat()), 1.0), x.yaw_of(x.m("Conv_VectorToRotator", InVec=flat())), _heading_yaw(x))
    steps = [ds_bp_sound.cue(x, "Crash", SN.CRASH_GAIN),                       # stage 7: the board clatters away
             x.setv("LaunchV", _k(x, "DS_CrashVel", Vel=v("CrashV"))), x.setv("LastCrash", "@entry.Kind"), tr, x.do_self("Unseat"),
             x.do_self("Put Clear", Who=who(), Loc=x.up(x.loc(), lift), Rot=x.rot(yaw)),
             x.do(E_CHAR, "LaunchCharacter", self=who(), LaunchVelocity=v("LaunchV"), bXYOverride="true", bZOverride="true"),
             x.do_self("Fall Hurt", Kind="@entry.Kind"),                       # 0.2.0: placed and launched, then hurt (Falls hurt Jodi)
             x.do_self("Play Fall", Kind="@entry.Kind"), x.do_self("Reset Tricks")]
    g.chain("entry", bv); g.chain(bv + ":then", *steps)
    return fn("Throw Off", [param("Kind", "int")], graph=g)


def f_clear_input():
    g = G(); x = X(g, "ci")
    g.chain("entry", x.setv("InThr", 0.0), x.setv("InBrk", 0.0), x.setv("InSteer", 0.0), x.setv("InSpin", 0.0), x.setv("PopNow", False),
            x.setv("GrabHeld", False), x.setv("Charge", 0.0), x.setv("InPitch", 0.0), x.setv("InRoll", 0.0))
    return fn("Clear Input", graph=g)


def f_reset_tricks():
    """No pop, trick or landing left over (a new mount, a crash): the model back on the board (DeckFlip stays: it is how it lies)."""
    g = G(); x = X(g, "rs")
    g.chain("entry", x.setv("Trick", 0), x.setv("TrickQ", 0), x.setv("TrickT", 0.0), x.setv("Popped", False), x.setv("PopT", R.POP_T),
            x.setv("PopNow", False), x.setv("Charge", 0.0), x.setv("LandKind", 0), x.setv("SpinLock", False), x.setv("Hold", R.HOLD_NONE),
            x.do_self("Deck Pose"))
    return fn("Reset Tricks", graph=g)


def f_deck_pose():
    """The board's model where the pop or the trick has it (DS_DeckRot / DS_DeckLoc against the board), stage 4: or tipped for a held
    pose (DS_HoldRot / DS_HoldLoc); at rest: none, or turned round after a shove-it."""
    g = G(); x = X(g, "dk"); v = x.var
    ph = lambda: _k(x, "DS_TrickPhase", Kind=v("Trick"), T=v("TrickT"))
    held = lambda: x.gti(v("Hold"), 0)                                       # stage 4: manuals, tipped boardslides
    r = x.vsel(held(), _k(x, "DS_HoldRot", Hold=v("Hold"), Flipped=v("DeckFlip")),
               _k(x, "DS_DeckRot", Kind=v("Trick"), Phase=ph(), PopT=v("PopT"), Flipped=v("DeckFlip"))); rr, rp, ry = x.brk(r)
    loc = x.vsel(held(), _k(x, "DS_HoldLoc", Hold=v("Hold")), _k(x, "DS_DeckLoc", Kind=v("Trick"), Phase=ph(), PopT=v("PopT")))
    g.chain("entry", x.do(E_SCENECOMP, "K2_SetRelativeLocationAndRotation", self=v("Deck"),
                          NewLocation=loc,
                          NewRotation=x.m("MakeRotator", Roll=rr, Pitch=rp, Yaw=ry), bSweep="false", bTeleport="true"))
    return fn("Deck Pose", graph=g)


def _jodi_cast(x, who):
    c = x.nid("cj"); x.g.cast(c, P_JODI, who, pure=False, miss="ignore"); return c, "@%s.AsJodi" % c


def f_game_input():
    """The game's own switch for Jodi's input (an earlier vehicle mod's notes 2026-11-25-eingabe-im-schiff.md): off while she rides (no jump,
    shot, aim, reload ...), on again when she gets off. Not Jodi (a follower): nothing."""
    g = G(); x = X(g, "gi")
    c, jodi = _jodi_cast(x, x.var("Rider"))
    g.chain("entry", c, x.do(P_JODI, "Set Input Control Enabled", self=jodi, control="@entry.On"))
    return fn("Game Input", [param("On", "bool")], graph=g)


def f_hold_game_input():
    """Every tick on the board: a closed menu gives Jodi her input back (Input Enabled true), so it goes off again then."""
    g = G(); x = X(g, "hg")
    c, jodi = _jodi_cast(x, x.var("Rider"))
    b = x.br(x.var("Input Enabled", cls=P_JODI, obj=jodi))
    g.chain("entry", c, b); g.chain(b + ":then", x.do(P_JODI, "Set Input Control Enabled", self=jodi, control="false"))
    return fn("Hold Game Input", graph=g)


def _set_clip_at(x, idx, start, frames, phase):
    """Like _set_clip with computed index, first frame and frame count (ints)."""
    return [x.setv("Clip", idx), x.setv("ClipStart", start), x.setv("ClipFrames", frames), x.setv("ClipPhase", phase)]


def _by_trick(x, kind, of):
    """of(clip name) for the clip of a trick kind (pose.TRICK_CLIPS), as nested int selects."""
    acc = of(P.TRICK_CLIPS[R.CHRIST])
    for k in (R.GRAB, R.SHOVE_IT, R.HEELFLIP, R.KICKFLIP): acc = x.seli(x.eqi(kind, k), of(P.TRICK_CLIPS[k]), acc)
    return acc


def _by_hold(x, of):
    """of(clip name) of the balance clip: the held pose's (manuals, tipped boardslides), else the grind's (pose.HOLD_CLIPS, GRIND_CLIPS)."""
    v = x.var
    acc = x.seli(x.eqi(v("Grind"), R.SLIDE), of(P.GRIND_CLIPS[R.SLIDE]), of(P.GRIND_CLIPS[R.FIFTY]))
    for h in (R.HOLD_SLIDE_TAIL, R.HOLD_SLIDE_NOSE, R.HOLD_NOSE, R.HOLD_MANUAL): acc = x.seli(x.eqi(v("Hold"), h), of(P.HOLD_CLIPS[h]), acc)
    return acc


def f_clip_step():
    """PH_MOUNT / PH_DISMOUNT: the once clip runs 0..1 in its length at FPS, then riding / Step Off. PH_RIDE: the shown lean follows
    the steer input (DS_Lean); the push cycle starts on W on the ground below PUSH_TOP (stage 5; CRUISE before) and runs whole cycles of PUSH_S while that holds;
    stage 3: the crouch level follows DS_Crouch (speed, charge) through DS_CrouchLevel. Clip: in the air the pop (while PopT < POP_T
    after a pop), the trick, the air pose (after a pop or AIR_POSE s); on the ground the landing (LandKind, LAND_T / HARD_T), charging
    (lean at the crouch level, no push), braking, pushing, else the lean at the crouch level."""
    g = G(); x = X(g, "cs"); v = x.var; dt = "@entry.DT"
    once = lambda name: x.setv("ClipPhase", x.add(v("ClipPhase"), x.div(dt, P.clip_frames(name) / float(P.FPS))))
    bmo = x.br(x.eqi(v("Phase"), PH_MOUNT)); bdi = x.br(x.eqi(v("Phase"), PH_DISMOUNT)); bri = x.br(x.eqi(v("Phase"), PH_RIDE))
    endm = x.br(x.ge(v("ClipPhase"), 1.0)); endd = x.br(x.ge(v("ClipPhase"), 1.0))
    g.chain("entry", bmo)
    g.chain(bmo + ":then", once("Mount"), endm); g.chain(endm + ":then", x.setv("ClipPhase", 1.0), x.setv("Phase", PH_RIDE))
    g.chain(bmo + ":else", bdi)
    g.chain(bdi + ":then", once("Dismount"), endd); g.chain(endd + ":then", x.setv("ClipPhase", 1.0), x.do_self("Step Off"))
    g.chain(bdi + ":else", bri)
    start = lambda: x.and_(x.gt(v("InThr"), 0.5), x.not_(v("Airborne")), x.lt(v("Speed"), R.PUSH_TOP))
    s_lean = x.setv("LeanNow", _k(x, "DS_Lean", Cur=v("LeanNow"), Steer=v("InSteer"), DT=dt))
    s_pt = x.setv("PushT", x.sel(v("PushOn"), x.add(v("PushT"), dt), v("PushT")))
    s_lt = x.setv("LandT", x.add(v("LandT"), dt))
    s_cl = x.setv("CrouchLv", _k(x, "DS_CrouchLevel", Level=v("CrouchLv"), C=_k(x, "DS_Crouch", Speed=v("Speed"), C=v("Charge"))))
    bend = x.br(x.and_(v("PushOn"), x.ge(v("PushT"), P.PUSH_S)))
    bst = x.br(x.and_(x.not_(v("PushOn")), start()))
    air, gnd = lambda: v("Airborne"), lambda: x.not_(v("Airborne"))
    bpop = x.br(x.and_(air(), v("Popped"), x.lt(v("PopT"), R.POP_T)))
    btr = x.br(x.and_(air(), x.gti(v("Trick"), 0)))
    bair = x.br(x.and_(air(), x.or_(v("Popped"), x.ge(v("AirT"), R.AIR_POSE))))
    land_len = lambda: x.sel(x.eqi(v("LandKind"), 2), P.HARD_T, P.LAND_T)
    bland = x.br(x.and_(gnd(), x.gti(v("LandKind"), 0), x.lt(v("LandT"), land_len())))
    bchg = x.br(x.and_(gnd(), x.gt(v("Charge"), 0.0)))
    bbr = x.br(x.and_(x.gt(v("InBrk"), 0.5), gnd())); bpu = x.br(v("PushOn"))
    g.chain(bri + ":then", s_lean, s_pt, s_lt, s_cl, bend)
    g.chain(bend + ":then", x.setv("PushT", x.sub(v("PushT"), P.PUSH_S)), x.setv("PushOn", start()), bpop)
    g.chain(bend + ":else", bst); g.chain(bst + ":then", x.setv("PushOn", True), x.setv("PushT", 0.0), bpop); g.chain(bst + ":else", bpop)
    g.chain(bpop + ":then", *_set_clip(x, "Pop", x.div(v("PopT"), R.POP_T)))
    g.chain(bpop + ":else", btr)
    kind = lambda: v("Trick")
    g.chain(btr + ":then", *_set_clip_at(x, _by_trick(x, kind(), CLIP_NAMES.index), _by_trick(x, kind(), P.clip_start),
                                         _by_trick(x, kind(), P.clip_frames), _k(x, "DS_TrickPhase", Kind=kind(), T=v("TrickT"))))
    g.chain(btr + ":else", bair)
    g.chain(bair + ":then", *_set_clip(x, "Air", 0.5))
    bgr = x.br(x.and_(gnd(), x.or_(x.gti(v("Grind"), 0), x.gti(v("Hold"), 0))))
    g.chain(bair + ":else", bgr)
    g.chain(bgr + ":then", x.setv("PushOn", False), *_set_clip_at(x, _by_hold(x, CLIP_NAMES.index), _by_hold(x, P.clip_start),
                                                                 _by_hold(x, P.clip_frames), x.mul(x.add(v("Bal"), 1.0), 0.5)))   # pose.bal_phase
    g.chain(bgr + ":else", bland)
    hard = lambda: x.eqi(v("LandKind"), 2)
    g.chain(bland + ":then", *_set_clip_at(x, x.seli(hard(), CLIP_NAMES.index("HardLand"), CLIP_NAMES.index("Land")),
                                           x.seli(hard(), P.clip_start("HardLand"), P.clip_start("Land")),
                                           x.seli(hard(), P.clip_frames("HardLand"), P.clip_frames("Land")), x.div(v("LandT"), land_len())))
    lean = lambda: _set_clip_at(x, x.addi(CLIP_NAMES.index("Lean"), v("CrouchLv")),
                                x.addi(P.clip_start("Lean"), x.m("Multiply_IntInt", A=v("CrouchLv"), B=str(P.clip_frames("Lean")))),
                                P.clip_frames("Lean"), x.mul(x.add(v("LeanNow"), 1.0), 0.5))      # pose.lean_phase
    g.chain(bland + ":else", bchg)
    g.chain(bchg + ":then", x.setv("PushOn", False), *lean())
    g.chain(bchg + ":else", bbr)
    g.chain(bbr + ":then", *_set_clip(x, "Brake", 0.5))
    g.chain(bbr + ":else", bpu)
    g.chain(bpu + ":then", *_set_clip(x, "Push", x.div(v("PushT"), P.PUSH_S)))
    g.chain(bpu + ":else", *lean())
    return fn("Clip Step", [param("DT", "float")], graph=g)


def f_rider_tick():
    """Mounted: input only while riding -> Ride Tick -> a crash throws her off, else the clip, Helm and her pose (while still on)."""
    g = G(); x = X(g, "rk"); v = x.var; dt = "@entry.DT"
    bri = x.br(x.eqi(v("Phase"), PH_RIDE)); rt = x.do_self("Ride Tick", DT=dt)
    bc = x.br(x.gti(v("Crash"), 0)); bon = x.br(v("Mounted"))
    # stage 6: a follower's board (Escort) runs its autopilot instead of the keys and never throws its rider off (the crash kind is
    # counted and cleared: Ride Tick has already stopped the board at the wall or put it on the ground); no Helm, no balance bar
    # 0.2.0: Can fall off unticked (CanFall false, the player's board; a follower's is never set): her crash is counted and cleared
    # as well, and a trick still open at the landing ends (Reset Tricks) instead of throwing her off
    bes = x.br(v("Escort")); bes2 = x.br(x.and_(x.or_(v("Escort"), x.not_(v("CanFall"))), x.gti(v("Crash"), 0))); bes3 = x.br(v("Escort"))
    bnf = x.br(v("Escort"))
    # play test 3: her weapon stays away the whole ride (a follower rode with her shotgun in hand; Jodi could mount with one drawn)
    g.chain("entry", x.do_self("Hold Game Input"), x.do_self("Holster", Who=v("Rider")), bri)
    g.chain(bri + ":then", bes); g.chain(bes + ":then", x.do_self("Auto Step", DT=dt), rt); g.chain(bes + ":else", x.do_self("Read Input", DT=dt), rt)
    g.chain(bri + ":else", x.do_self("Clear Input"), rt)
    g.chain(rt, bes2); g.chain(bes2 + ":then", x.setv("RawCrash", x.addi(v("RawCrash"), 1)), x.setv("Crash", 0), bnf); g.chain(bes2 + ":else", bc)
    g.chain(bnf + ":then", bc); g.chain(bnf + ":else", x.do_self("Reset Tricks"), bc)
    g.chain(bc + ":then", x.do_self("Throw Off", Kind=v("Crash")))
    g.chain(bc + ":else", x.do_self("Clip Step", DT=dt), bon)
    g.chain(bon + ":then", bes3)
    g.chain(bes3 + ":then", x.do(E_ACTOR, "K2_SetActorRelativeTransform", self=v("Rider"), NewRelativeTransform=_seat_tf(x, v("Rider")), bSweep="false",
                                 bTeleport="true"), x.do_self("Hold Pose"), x.do_self("Deck Pose"))
    bdot = x.br(v("HideDotOn"))                                 # 2026-12-18: Hide the crosshair while riding (Jodi only)
    g.chain(bes3 + ":else", x.do_self("Helm", DT=dt), x.do_self("Hold Pose"), x.do_self("Deck Pose"), x.do_self("Balance Hud"), bdot)
    g.chain(bdot + ":then", x.do_self("Hold Game Dot")); g.chain(bdot + ":else", x.do_self("Free Game Dot"))
    return fn("Rider Tick", [param("DT", "float")], graph=g)


def f_idle_tick():
    """Nobody on it: it rolls on without input until it rests on the ground slower than REST_SPEED (then no ticking until a mount)."""
    g = G(); x = X(g, "it"); v = x.var; dt = "@entry.DT"
    br = x.br(x.not_(v("Resting")))
    bs = x.br(x.and_(x.not_(v("Airborne")), x.lt(x.abs_(v("Speed")), R.REST_SPEED)))
    g.chain("entry", br); g.chain(br + ":then", x.do_self("Clear Input"), x.do_self("Ride Tick", DT=dt), bs)
    g.chain(bs + ":then", x.setv("Speed", 0.0), x.setv("Resting", True))
    return fn("Idle Tick", [param("DT", "float")], graph=g)


def _anim(x): return x.call(E_SKMC, "GetAnimInstance", self=x.var("Mesh", cls=E_CHAR, obj=x.var("Rider")))


def f_hold_pose():
    """Every tick on the board: A_DS_Ride held in DefaultSlot (play rate 0) at DS_PoseTime of the clip, its phase and her shoes (the
    game's "Heels Height Ratio" / "Heel Height"; not a Character_Player_Base: ratio 1, lift 0). A montage something stopped plays again."""
    g = G(); x = X(g, "hp"); v = x.var
    c = x.nid("cb"); g.cast(c, P_CPB, v("Rider"), pure=False); who = "@%s.%s" % (c, CPB_CAST)
    at = lambda: _k(x, "DS_PoseTime", Start=v("ClipStart"), Frames=v("ClipFrames"), Phase=v("ClipPhase"), Ratio=v("HeelRatio"), Lift=v("HeelLift"))
    bv = x.br(x.call(K_SYS, "IsValid", Object=v("Rider")))
    live = lambda: x.and_(x.call(K_SYS, "IsValid", Object=v("Pose")), x.call(E_ANIMI, "Montage_IsPlaying", self=_anim(x), Montage=v("Pose")))
    playing = x.br(x.and_(live(), x.eqi(v("ClipStart"), v("PoseStart"))))       # stage 3: another clip -> a new montage, cross-faded
    play = x.do(E_ANIMI, "PlaySlotAnimationAsDynamicMontage", self=_anim(x), Asset=names.obj(names.ANIM_RIDE), SlotNodeName=POSE_SLOT,
                BlendInTime=x.sel(live(), POSE_XFADE, POSE_BLEND), BlendOutTime=num(POSE_BLEND), InPlayRate="1.0", LoopCount=str(POSE_LOOPS),
                BlendOutTriggerTime="-1.0", InTimeToStartMontageAt=at())
    g.chain("entry", bv); g.chain(bv + ":then", c)
    g.chain(c, x.setv("HeelRatio", x.var("Heels Height Ratio", cls=P_CPB, obj=who)), x.setv("HeelLift", x.var("Heel Height", cls=P_CPB, obj=who)), playing)
    g.chain(c + ":CastFailed", x.setv("HeelRatio", 1.0), x.setv("HeelLift", 0.0), playing)
    g.chain(playing + ":then", x.do(E_ANIMI, "Montage_SetPosition", self=_anim(x), Montage=v("Pose"), NewPosition=at()))
    g.chain(playing + ":else", play, x.setv("Pose", "@%s.ReturnValue" % play), x.setv("PoseStart", v("ClipStart")),
            x.do(E_ANIMI, "Montage_SetPlayRate", self=_anim(x), Montage=v("Pose"), NewPlayRate="0.0"))
    return fn("Hold Pose", graph=g)


def f_drop_pose():
    """Blends our held montage out; only ours (Montage_Stop with None would stop every montage of the game)."""
    g = G(); x = X(g, "dp"); v = x.var
    bv = x.br(x.and_(x.call(K_SYS, "IsValid", Object=v("Rider")), x.call(K_SYS, "IsValid", Object=v("Pose"))))
    g.chain("entry", bv); g.chain(bv + ":then", x.do(E_ANIMI, "Montage_Stop", self=_anim(x), InBlendOutTime=num(POSE_BLEND), Montage=v("Pose")))
    return fn("Drop Pose", graph=g)


def f_play_fall():
    """On the thrown-off rider: kind 2 the hard fall (lies, gets up; her move input off for HARD_FALL_HOLD, once: a counter), else the
    stumble. 0.2.0: kind 2 with Ragdoll on (the player's board only) is the game's ragdoll instead (Start Ragdoll; Rag Done ends the
    hold, no timer)."""
    g = G(); x = X(g, "pf"); v = x.var
    fall = lambda anim: x.do(E_ANIMI, "PlaySlotAnimationAsDynamicMontage", self=_anim(x), Asset=names.obj(anim), SlotNodeName=POSE_SLOT,
                             BlendInTime=num(FALL_BLEND[0]), BlendOutTime=num(FALL_BLEND[1]), InPlayRate="1.0", LoopCount="1",
                             BlendOutTriggerTime="-1.0", InTimeToStartMontageAt="0.0")
    bv = x.br(x.call(K_SYS, "IsValid", Object=v("Rider"))); bk = x.br(x.eqi("@entry.Kind", 2))
    brag = x.br(x.and_(v("RagdollOn"), x.not_(v("Escort"))))
    tm = x.timer(HARD_OVER, P.HARD_FALL_HOLD)
    g.chain("entry", bv); g.chain(bv + ":then", bk)
    g.chain(bk + ":then", brag)
    g.chain(brag + ":then", x.do_self("Start Ragdoll"))
    g.chain(brag + ":else", fall(names.ANIM_FALL), x.do_self("Fall Tilt Start"), x.do_self("Hold Input"), tm)
    g.chain(bk + ":else", fall(names.ANIM_STUMBLE))
    return fn("Play Fall", [param("Kind", "int")], graph=g)


def _wmesh(x): return x.var("Mesh", cls=E_CHAR, obj=x.var("FallWho"))


def f_fall_tilt_start():
    """2026-12-19: a hard fall as A_DS_Fall: her mesh's relative rotation kept (FallRel0; not again while a tilt runs: it would keep a
    tilted one), the tilt's clock started (Fall Tilt Tick)."""
    g = G(); x = X(g, "fs"); v = x.var
    b = x.br(x.lt(v("FallT"), 0.0))
    g.chain("entry", b)
    g.chain(b + ":then", x.setv("FallWho", v("Rider")), x.setv("FallRel0", x.var("RelativeRotation", cls=E_SCENECOMP, obj=x.var("Mesh", cls=E_CHAR, obj=v("Rider")))),
            x.setv("FallT", 0.0))
    g.chain(b + ":else", x.setv("FallT", 0.0))
    return fn("Fall Tilt Start", graph=g)


def f_fall_tilt_tick():
    """2026-12-19 (play test: after a hard fall on a ramp she lay half inside it, the ramp see-through): while A_DS_Fall runs her mesh is
    tilted about its origin (on the ground under her capsule) so that its up is the ground's normal under her, with DS_FallTiltW of the
    clip's time; ground steeper than FALL_TILT_MAX_DEG or none: no tilt. Past FALL_TILT_END: Fall Tilt Off."""
    g = G(); x = X(g, "ft"); v = x.var; who = lambda: v("FallWho")
    ba = x.br(x.ge(v("FallT"), 0.0))
    s_t = x.setv("FallT", x.add(v("FallT"), "@entry.DT"))
    bend = x.br(x.or_(x.ge(v("FallT"), R.FALL_TILT_END), x.not_(x.call(K_SYS, "IsValid", Object=who()))))
    tr, ok, hr = x.trace(x.loc(who()), x.up(x.loc(who()), -R.FALL_TILT_TRACE), ignore=who()); hb = x.hit(hr)
    n = "@%s.ImpactNormal" % hb
    use = x.and_(ok, x.ge(_z(x, n), math.cos(math.radians(R.FALL_TILT_MAX_DEG))))
    up = x.m("SelectVector", A=n, B=x.vec(0.0, 0.0, 1.0), bPickA=use)
    nl = x.m("InverseTransformDirection", T=x.call(E_ACTOR, "GetTransform", self=who()), Direction=up)
    tgt = x.m("ComposeRotators", A=v("FallRel0"), B=x.m("MakeRotFromZX", Z=nl, X=x.vec(1.0, 0.0, 0.0)))
    rel = x.m("RLerp", A=v("FallRel0"), B=tgt, Alpha=_k(x, "DS_FallTiltW", T=v("FallT")), bShortestPath="true")
    put = x.do(E_SCENECOMP, "K2_SetRelativeRotation", self=_wmesh(x), NewRotation=rel, bSweep="false", bTeleport="true")
    g.chain("entry", ba); g.chain(ba + ":then", s_t, bend)
    g.chain(bend + ":then", x.do_self("Fall Tilt Off")); g.chain(bend + ":else", tr, put)
    return fn("Fall Tilt Tick", [param("DT", "float")], graph=g)


def f_fall_tilt_off():
    """The tilt ends: her mesh's kept rotation back (a valid FallWho), the clock stopped. Also at a mount and at EndPlay."""
    g = G(); x = X(g, "fo"); v = x.var
    ba = x.br(x.ge(v("FallT"), 0.0)); bv = x.br(x.call(K_SYS, "IsValid", Object=v("FallWho")))
    g.chain("entry", ba); g.chain(ba + ":then", bv)
    g.chain(bv + ":then", x.do(E_SCENECOMP, "K2_SetRelativeRotation", self=_wmesh(x), NewRotation=v("FallRel0"), bSweep="false", bTeleport="true"),
            x.setv("FallT", -1.0))
    g.chain(bv + ":else", x.setv("FallT", -1.0))
    return fn("Fall Tilt Off", graph=g)


def f_hold_input():
    """A hard fall (the clip or the ragdoll): the player's move input off until End Hold, once (a counter; stage 6: never the
    player's input for a follower)."""
    g = G(); x = X(g, "hi"); v = x.var
    bh = x.br(x.and_(x.not_(v("HardHold")), x.not_(v("Escort"))))
    g.chain("entry", bh); g.chain(bh + ":then", x.do(E_CTRL, "SetIgnoreMoveInput", self=_pc(x), bNewMoveInput="true"), x.setv("HardHold", True))
    return fn("Hold Input", graph=g)


def _cb_cast(x, who):
    c = x.nid("cb"); x.g.cast(c, P_CB, who, pure=False, miss="ignore"); return c, "@%s.%s" % (c, CB_CAST)


def f_fall_hurt():
    """0.2.0 Falls hurt Jodi (the player's board only, a crash): the game's Got Hurt(DS_FallHurt(Kind, impact speed) x Health Max, no
    murderer, no forced ragdoll, no headshot): pain voice, screen effect, can kill. The game tears clothes in Got Hurt only with its
    option Allow Scars (Character_Player_Base.Got Hurt): remembered, set to TearOn for this call, put back. No game state: Got Hurt
    alone (the game's own reading of it then finds none either)."""
    g = G(); x = X(g, "fh"); v = x.var
    b = x.br(x.and_(v("HurtOn"), x.not_(v("Escort")), x.gti("@entry.Kind", 0), x.call(K_SYS, "IsValid", Object=v("Rider"))))
    cb, who = _cb_cast(x, v("Rider"))
    dmg = lambda: x.mul(_k(x, "DS_FallHurt", Kind="@entry.Kind", Speed=x.m("VSize", A=v("CrashV"))), x.var("Health Max", cls=P_CB, obj=who))
    hurt = lambda: x.do(P_CB, "Got Hurt", self=who, damage=dmg(), murderer="None", **{"force ragdoll": "false", "headshot": "false"})
    cg = x.nid("cg"); g.cast(cg, P_GS2, x.call(K_GS, "GetGameState"), pure=False); gs = "@%s.%s" % (cg, GS_CAST)
    g.chain("entry", b); g.chain(b + ":then", cb); g.chain(cb, cg)
    g.chain(cg, x.setv("ScarsWas", x.var("Allow Scars", cls=P_GS2, obj=gs)), x.setv("Allow Scars", v("TearOn"), cls=P_GS2, obj=gs), hurt(),
            x.setv("Allow Scars", v("ScarsWas"), cls=P_GS2, obj=gs))
    g.chain(cg + ":CastFailed", hurt())
    return fn("Fall Hurt", [param("Kind", "int")], graph=g)


def _mesh(x): return x.var("Mesh", cls=E_CHAR, obj=x.var("Rider"))


def f_start_ragdoll():
    """0.2.0 Ragdoll on hard falls: the game's ragdoll (Change Ragdoll State: Enable Ragdoll Ex, montages stopped, capsule without
    collision, no movement), her bodies carry on with the launch velocity; move and game input off until Rag Done. Killed by the fall
    (Fall Hurt): nothing; the game's death has its own ragdoll and must not get her input switched off."""
    g = G(); x = X(g, "sr"); v = x.var
    cb, who = _cb_cast(x, v("Rider"))
    ba = x.br(x.gt(x.var("Health", cls=P_CB, obj=who), 0.0))
    g.chain("entry", cb); g.chain(cb, ba)
    g.chain(ba + ":then", x.do(P_CB, "Change Ragdoll State", self=who, enabled="true"),
            x.do(E_SKMC, "SetAllUseCCD", self=_mesh(x), InUseCCD="true"),     # 2026-12-19: fast limbs fell through ramps (hollow trimesh)
            x.do(E_SKMC, "SetAllPhysicsLinearVelocity", self=_mesh(x), NewVel=v("LaunchV"), bAddToCurrent="false"),
            x.do_self("Hold Input"), x.do_self("Game Input", On="false"), x.setv("RagInputOff", True), x.setv("RagT", 0.0),
            x.setv("RagPh", RAG_LYING))
    return fn("Start Ragdoll", graph=g)


def f_rag_tick():
    """Every tick while her ragdoll runs (RagPh): dead (the fall's Got Hurt, a zombie) -> the game's death, only the hold ends (the
    game's input stays off; Rag Off gives it back at EndPlay). Alive: Hold Game Input (a closed pause menu gave it back). Lying: her
    capsule follows her pelvis (as Zombie_Controller keeps a ragdolled zombie's actor; the view follows); when DS_RagTry (still after
    RAG_MIN, or RAG_MAX) the game's order: Update Actor Location for Ragdoll (capsule on the floor under the pelvis), then Can I Stand
    (asked with the capsule centred on the pelvis it is half under the floor: always no), DS_RagUp -> Rag Get Up; no: the next tick
    follows the pelvis again and retries. Getting up: after the get-up montage's length, Rag Done."""
    g = G(); x = X(g, "rt"); v = x.var; dt = "@entry.DT"
    b0 = x.br(x.gti(v("RagPh"), RAG_NONE))
    cb, who = _cb_cast(x, v("Rider"))
    ba = x.br(x.gt(x.var("Health", cls=P_CB, obj=who), 0.0))
    bl = x.br(x.eqi(v("RagPh"), RAG_LYING))
    pelvis = x.call(E_SCENECOMP, "GetSocketLocation", self=_mesh(x), InSocketName="pelvis")
    follow = x.do(E_ACTOR, "K2_SetActorLocation", self=v("Rider"), NewLocation=pelvis, bSweep="false", bTeleport="false")
    pv = x.do(E_PRIM, "GetPhysicsLinearVelocity", self=_mesh(x), BoneName="pelvis")   # impure in 4.27: chained, kept in RagPelS
    ps = lambda: v("RagPelS")
    tr = x.br(_k(x, "DS_RagTry", T=v("RagT"), PelvisSpeed=ps()))
    floor = x.do(P_CB, "Update Actor Location for Ragdoll", self=who)
    can = x.do(P_CB, "Can I Stand", self=who)
    up = x.br(_k(x, "DS_RagUp", T=v("RagT"), PelvisSpeed=ps(), CanStand="@%s.yes" % can))
    bdone = x.br(x.ge(v("RagT"), v("RagUpT")))
    g.chain("entry", b0); g.chain(b0 + ":then", cb)
    g.chain(cb + ":CastFailed", x.do_self("Rag Done"))
    g.chain(cb, ba)
    g.chain(ba + ":else", x.setv("RagPh", RAG_NONE), x.do_self("End Hold"))
    g.chain(ba + ":then", x.do_self("Hold Game Input"), x.setv("RagT", x.add(v("RagT"), dt)), bl)
    g.chain(bl + ":then", follow, pv, x.setv("RagPelS", x.m("VSize", A="@%s.ReturnValue" % pv)), tr); g.chain(tr + ":then", floor, can, up); g.chain(up + ":then", x.do_self("Rag Get Up"))
    g.chain(bl + ":else", bdone); g.chain(bdone + ":then", x.do_self("Rag Done"))
    return fn("Rag Tick", [param("DT", "float")], graph=g)


def f_rag_get_up():
    """The game's get-up order (Zombie_Controller's): Update Actor Location for Ragdoll (capsule over the pelvis, turned as she lies),
    the side she lies on (Get Section for Getup Montage, read before the bodies stop: pelvis roll < 0 = "Second" = on her back,
    else "Default" = face down), Change Ragdoll State(false) (Jodi's Disable Ragdoll: physics off, capsule Pawn, walking), then her own
    get-up: the sequence of that side (GETUP_SEQ_FRONT for "Second", else GETUP_SEQ_BACK) as a dynamic montage in DefaultSlot from its
    still lying frame with no blend in (2026-12-19: Play Montage with Female_KnockDown blended in from the riding pose, legs twisted
    for a moment); Change Nomontage Time(0.3) first, as her Play Montage does; RagUpT = the rest of the sequence."""
    g = G(); x = X(g, "ru"); v = x.var
    cb, who = _cb_cast(x, v("Rider"))
    cp = x.nid("cp"); g.cast(cp, P_CPB, v("Rider"), pure=False, miss="ignore"); cpb = "@%s.%s" % (cp, CPB_CAST)
    front = lambda: x.m("EqualEqual_NameName", A=v("RagSec"), B="Second")
    sp = x.call(K_SYS, "MakeSoftObjectPath", PathString=x.m("SelectString", A=GETUP_SEQ_FRONT[0], B=GETUP_SEQ_BACK[0], bPickA=front()))
    ld = x.do(K_SYS, "LoadAsset_Blocking", Asset=x.call(K_SYS, "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=sp))
    cm = x.nid("cm"); g.cast(cm, E + "AnimSequenceBase", "@%s.ReturnValue" % ld)
    at = lambda: x.sel(front(), GETUP_SEQ_FRONT[1], GETUP_SEQ_BACK[1])
    nm = x.do(P_CB, "Change Nomontage Time", self=who, time="0.3")
    pm = x.do(E_ANIMI, "PlaySlotAnimationAsDynamicMontage", self=_anim(x), Asset="@%s.AsAnim Sequence Base" % cm, SlotNodeName="DefaultSlot",
              BlendInTime="0.0", BlendOutTime=num(GETUP_BLEND_OUT), InPlayRate="1.0", LoopCount="1", BlendOutTriggerTime="-1.0",
              InTimeToStartMontageAt=at())
    g.chain("entry", cb)
    g.chain(cb, x.do(P_CB, "Update Actor Location for Ragdoll", self=who), x.setv("RagSec", x.call(P_CB, "Get Section for Getup Montage", self=who)),
            x.do(P_CB, "Change Ragdoll State", self=who, enabled="false"), x.do(E_SKMC, "SetAllUseCCD", self=_mesh(x), InUseCCD="false"),
            x.setv("RagT", 0.0), x.setv("RagUpT", 0.0), x.setv("RagPh", RAG_GETUP), cp)
    g.chain(cp, ld, nm, pm, x.setv("RagUpT", x.sel(front(), GETUP_SEQ_FRONT[2] - GETUP_SEQ_FRONT[1], GETUP_SEQ_BACK[2] - GETUP_SEQ_BACK[1])))
    return fn("Rag Get Up", graph=g)


def f_rag_done():
    """Up again (or the ragdoll could not go on): move input (End Hold) and the game's input back."""
    g = G(); x = X(g, "rd")
    g.chain("entry", x.setv("RagPh", RAG_NONE), x.do_self("End Hold"), x.do_self("Game Input", On="true"), x.setv("RagInputOff", False))
    return fn("Rag Done", graph=g)


GAME_DOT = "Image_crosshair_point"    # PlayingHud's centre dot, an Image (an earlier vehicle mod eh_bp_ship.py; its play test 2)


def _game_dot(x):
    """The game's crosshair (centre dot), step by step: the game state (GetGameState cast to TKA_GameState), its UserInterface
    (PlayingHud), the image. Returns the first branch, the last branch and the image getter; a missing step ends silently."""
    cg = x.nid("cg"); x.g.cast(cg, P_GS2, x.call(K_GS, "GetGameState"))
    gs = lambda: "@%s.%s" % (cg, GS_CAST)
    ui = lambda: x.var("UserInterface", cls=P_GS2, obj=gs())
    img = lambda: x.var(GAME_DOT, cls=P_HUD, obj=ui())
    valid = lambda o: x.br(x.call(K_SYS, "IsValid", Object=o))
    b1, b2, b3 = valid(gs()), valid(ui()), valid(img())
    x.g.chain(b1 + ":then", b2); x.g.chain(b2 + ":then", b3)
    return b1, b3, img


def f_hold_game_dot():
    """2026-12-18, every tick she rides with Hide the crosshair while riding (HideDotOn): the game's centre dot invisible through its
    render opacity, which the game never writes (Jodi's tick sets it visible every tick). Not 0: the value remembered once
    (DotHidden, DotOpacity), then 0. As an earlier vehicle mod's Hold Game Dot."""
    g = G(); x = X(g, "hd")
    b1, b3, img = _game_dot(x)
    shown = x.br(x.m("NotEqual_FloatFloat", A=x.call(E_WIDGET, "GetRenderOpacity", self=img()), B="0.0"))
    first = x.br(x.var("DotHidden"))
    hide = x.do(E_WIDGET, "SetRenderOpacity", self=img(), InOpacity="0.0")
    g.chain("entry", b1); g.chain(b3 + ":then", shown); g.chain(shown + ":then", first)
    g.chain(first + ":then", hide)
    g.chain(first + ":else", x.setv("DotOpacity", x.call(E_WIDGET, "GetRenderOpacity", self=img())), x.setv("DotHidden", "true"), hide)
    return fn("Hold Game Dot", graph=g)


def f_free_game_dot():
    """Off the board (Unseat, EndPlay) or the option turned off while riding: the remembered render opacity back, once."""
    g = G(); x = X(g, "fd")
    bh = x.br(x.var("DotHidden"))
    b1, b3, img = _game_dot(x)
    g.chain("entry", bh); g.chain(bh + ":then", x.setv("DotHidden", "false"), b1)
    g.chain(b3 + ":then", x.do(E_WIDGET, "SetRenderOpacity", self=img(), InOpacity=x.var("DotOpacity")))
    return fn("Free Game Dot", graph=g)


def f_rag_off():
    """EndPlay (level change, the board goes): a living ragdoll gets up now, input back; after her death (Rag Tick left the game's
    input off) the game's input back too (RagInputOff)."""
    g = G(); x = X(g, "ro"); v = x.var
    cb, who = _cb_cast(x, v("Rider"))
    bl = x.br(x.and_(x.eqi(v("RagPh"), RAG_LYING), x.gt(x.var("Health", cls=P_CB, obj=who), 0.0)))
    bo = x.br(x.gti(v("RagPh"), RAG_NONE))
    g.chain("entry", cb); g.chain(cb, bl); g.chain(cb + ":CastFailed", bo)
    g.chain(bl + ":then", x.do_self("Rag Get Up"), bo); g.chain(bl + ":else", bo)
    bi = x.br(v("RagInputOff"))
    g.chain(bo + ":then", x.do_self("Rag Done"), bi); g.chain(bo + ":else", bi)
    g.chain(bi + ":then", x.do_self("Game Input", On="true"), x.setv("RagInputOff", False))
    return fn("Rag Off", graph=g)


def f_end_hold():
    """The hard fall's hold ends (timer) or the board goes (EndPlay): her move input back, exactly once."""
    g = G(); x = X(g, "eh")
    b = x.br(x.var("HardHold"))
    g.chain("entry", b); g.chain(b + ":then", x.do(E_CTRL, "SetIgnoreMoveInput", self=_pc(x), bNewMoveInput="false"), x.setv("HardHold", False))
    return fn("End Hold", graph=g)


def f_read_input():
    """The keys (tests/sim_ride.py read_input is the same): W / S / A / D; stage 3: the pop key charges on the ground (no push or
    brake meanwhile) and pops at its release on the ground; a fresh trick key press in the air queues the trick of the directions
    held (DS_TrickKind); the spin follows A/D unless locked (SpinLock: set by A/D held at a take-off without a pop,
    cleared once neither is held; since 2026-12-18 a trick no longer locks it). 0.2.0: the keys are the variables Key* (settings, mirrored by the caller's Poll Keys); a fresh
    KeyChrist press in the air queues the Christ Air (no trick open or queued, no grind or manual; also with air control held; the
    spin stays free), GrabHeld is then that key (the held trick's key: DS_TrickStep holds the Christ Air while it is down)."""
    g = G(); x = X(g, "ri"); v = x.var; dt = "@entry.DT"
    down = lambda k: x.call(E_PC, "IsInputKeyDown", self=_pc(x), Key=v(k))
    key = lambda k: x.i2f(x.b2i(down(k)))
    ground = lambda: x.not_(v("Airborne"))
    charging = lambda: x.and_(down("KeyPop"), ground())
    tilt = lambda: x.and_(down("KeyTilt"), v("Airborne"))     # play test 2: air control, no trick starts, no spin meanwhile
    fresh = x.and_(down("KeyTrick"), x.not_(v("LmbWas")), v("Airborne"), x.eqi(v("Trick"), 0), x.eqi(v("TrickQ"), 0), x.not_(tilt()))
    side = lambda: x.or_(down("KeyLeft"), down("KeyRight"))
    kind = _k(x, "DS_TrickKind", W=key("KeyPush"), S=key("KeyBrake"), A=key("KeyLeft"), D=key("KeyRight"))
    holding = lambda: x.or_(charging(), x.gti(v("Grind"), 0), x.gti(v("Hold"), 0))
    christ = lambda: x.or_(x.eqi(v("Trick"), R.CHRIST), x.eqi(v("TrickQ"), R.CHRIST))     # the held trick is the Christ Air
    g.chain("entry", x.setv("InThr", x.sel(holding(), 0.0, key("KeyPush"))), x.setv("InBrk", x.sel(holding(), 0.0, key("KeyBrake"))),
            # stage 4: the grind key (read before RmbWas changes)
            x.setv("GrindNow", x.and_(down("KeyGrind"), x.not_(v("RmbWas")), ground(), x.eqi(v("Grind"), 0))),
            x.setv("GrindLock", x.and_(v("GrindLock"), down("KeyGrind"))),
            x.setv("GrindArm", x.and_(down("KeyGrind"), v("Airborne"), x.not_(v("GrindLock")))),
            x.setv("ManKind", _k(x, "DS_ManualKind", W=key("KeyPush"))), x.setv("RmbWas", down("KeyGrind")),
            x.setv("InSteer", x.sub(key("KeyRight"), key("KeyLeft"))),
            x.setv("PopNow", x.and_(v("SpaceWas"), x.not_(down("KeyPop")), ground(), x.gt(v("Charge"), 0.0))),
            x.setv("PopCharge", x.sel(v("PopNow"), v("Charge"), v("PopCharge"))),
            x.setv("Charge", _k(x, "DS_Charge", C=v("Charge"), Held=down("KeyPop"), Ground=ground(), DT=dt)),
            x.setv("TrickFresh", fresh),
            x.setv("ChristFresh", x.and_(down("KeyChrist"), x.not_(v("QWas")), v("Airborne"), x.eqi(v("Trick"), 0), x.eqi(v("TrickQ"), 0),
                                         x.not_(v("TrickFresh")), x.eqi(v("Grind"), 0), x.eqi(v("Hold"), 0))),
            x.setv("TrickQ", x.seli(v("TrickFresh"), kind, x.seli(v("ChristFresh"), R.CHRIST, v("TrickQ")))),
            x.setv("SpinLock", x.and_(v("SpinLock"), side())),     # 2026-12-18: a trick no longer locks the spin (play test, Ben)
            x.setv("InSpin", x.sel(x.or_(v("SpinLock"), tilt()), 0.0, v("InSteer"))),
            x.setv("InPitch", x.sel(tilt(), x.sub(key("KeyPush"), key("KeyBrake")), 0.0)),
            x.setv("InRoll", x.sel(tilt(), x.sub(key("KeyLeft"), key("KeyRight")), 0.0)),
            x.setv("GrabHeld", x.or_(x.and_(christ(), down("KeyChrist")), x.and_(x.not_(christ()), down("KeyTrick")))),
            x.setv("SpaceWas", down("KeyPop")), x.setv("LmbWas", down("KeyTrick")), x.setv("QWas", down("KeyChrist")))
    return fn("Read Input", [param("DT", "float")], graph=g)


# ---- stage 4: grinds and manuals
def _bal_start(x):
    """The balance's start: BAL_START to a random side."""
    return x.sel(x.m("RandomBool"), R.BAL_START, -R.BAL_START)


def f_find_edge():
    """tests/sim_ride.py probe(): the grid of sphere probes (DS_ProbeAt) down round the board; per contact near enough (DS_EdgeNear)
    line A under the probe, the cheap step filter, line B on the top just inside the contact (DS_OutDir), the two-plane test
    (DS_Crease), line D ahead along the contact's edge (DS_EdgeDir, DS_AheadAt, DS_GoesOn: no end's corner); the nearest passing
    contact wins (Edge*). Then line C inside it (a rail when it hits nothing), the direction
    (DS_EdgeDir) and whether the travel runs along it (DS_SnapOk: EdgeFound)."""
    g = G(); x = X(g, "fe"); v = x.var; travel = "@entry.Travel"
    ign = lambda: v("Rider")
    lp = x.loop(R.PROBE_N * R.PROBE_N - 1)
    s_at = x.setv("ProbeAt", _k(x, "DS_ProbeAt", I="@%s.Index" % lp, C=v("ProbeC"), Ax=v("ProbeAx")))
    end = lambda: x.vsub(v("ProbeAt"), x.vec(0.0, 0.0, R.PROBE_UP + R.PROBE_DOWN))
    ts, oks, hs = x.sweep(v("ProbeAt"), end(), R.PROBE_R, ignore=ign()); hbs = x.hit(hs)
    imp, nrm = "@%s.ImpactPoint" % hbs, "@%s.ImpactNormal" % hbs
    b1 = x.br(x.and_(oks, x.not_("@%s.bInitialOverlap" % hbs), _k(x, "DS_EdgeNear", Imp=imp, Pos=x.loc(), Fall="@entry.Fall")))
    ta, oka, ha = x.trace(v("ProbeAt"), end(), ignore=ign()); hba = x.hit(ha)
    za = _z(x, "@%s.ImpactPoint" % hba)
    b2 = x.br(x.or_(x.not_(oka), x.ge(x.sub(_z(x, imp), za), R.EDGE_STEP)))          # the crease test needs at least this
    s_h = x.setv("ProbeH", _k(x, "DS_OutDir", N=nrm, E=x.vec(0.0, 0.0, 0.0), Keep=v("ProbeAx")))
    b0 = lambda: x.vadd(x.vsub(imp, x.vmul(v("ProbeH"), R.TOP_IN)), x.vec(0.0, 0.0, R.TOP_PROBE))
    tb, okb, hb = x.trace(b0(), x.vsub(b0(), x.vec(0.0, 0.0, 2.0 * R.TOP_PROBE)), ignore=ign()); hbb = x.hit(hb)
    d = lambda: x.dist(imp, x.loc())
    ok = x.and_(_k(x, "DS_Crease", Imp=imp, OkA=oka, ZA=za, OkB=okb, PB="@%s.ImpactPoint" % hbb, NB="@%s.ImpactNormal" % hbb, At=v("ProbeAt")),
                x.lt(d(), v("BestD")))
    b3 = x.br(ok)
    nt = lambda: x.vsel(okb, "@%s.ImpactNormal" % hbb, x.vec(0.0, 0.0, 1.0))
    s_e = x.setv("ProbeE", _k(x, "DS_EdgeDir", NT=nt(), N=nrm, Travel=travel))           # line D: the edge goes on (no end's corner)
    d0 = lambda: _k(x, "DS_AheadAt", Imp=imp, E=v("ProbeE"), H=v("ProbeH"))
    td, okd, hd = x.trace(d0(), x.vsub(d0(), x.vec(0.0, 0.0, 2.0 * R.TOP_PROBE)), ignore=ign()); hbd = x.hit(hd)
    b4 = x.br(_k(x, "DS_GoesOn", Ok=okd, Z=_z(x, "@%s.ImpactPoint" % hbd), Imp=imp, E=v("ProbeE")))
    best = [x.setv("BestD", d()), x.setv("EdgeI", imp), x.setv("EdgeN", nrm), x.setv("EdgeH", v("ProbeH")),
            x.setv("EdgeNT", nt())]
    g.chain("entry", x.setv("EdgeFound", False), x.setv("BestD", 1.0e9), x.setv("ProbeAx", _k(x, "DS_ProbeAxis", Fwd=v("Fwd"), Up=v("Up"))),
            x.setv("ProbeC", _k(x, "DS_ProbeCenter", Pos=x.loc(), Travel=travel)), lp)
    g.chain(lp, s_at, ts, b1); g.chain(b1 + ":then", ta, b2); g.chain(b2 + ":then", s_h, tb, b3); g.chain(b3 + ":then", s_e, td, b4); g.chain(b4 + ":then", *best)
    done = x.br(x.lt(v("BestD"), 1.0e8))
    c0 = lambda: x.vadd(x.vsub(v("EdgeI"), x.vmul(v("EdgeH"), R.THIN_IN)), x.vec(0.0, 0.0, R.TOP_PROBE))
    tc, okc, _ = x.trace(c0(), x.vsub(c0(), x.vec(0.0, 0.0, R.TOP_PROBE + R.THIN_STEP)), ignore=ign())
    g.chain(lp + ":Completed", done)
    g.chain(done + ":then", tc, x.setv("EdgeThin", x.not_(okc)), x.setv("EdgeE", _k(x, "DS_EdgeDir", NT=v("EdgeNT"), N=v("EdgeN"), Travel=travel)),
            x.setv("EdgeFound", _k(x, "DS_SnapOk", E=v("EdgeE"), Travel=travel)), x.setv("EdgesFound", x.addi(v("EdgesFound"), 1)))
    return fn("Find Edge", [param("Travel", VEC), param("Fall", "float")], graph=g)


def f_snap():
    """tests/sim_ride.py snap(): onto the edge Find Edge found (Edge*), travelling at Travel."""
    g = G(); x = X(g, "sn"); v = x.var
    g.chain("entry", x.setv("Grind", _k(x, "DS_GrindKind", Fwd=v("Fwd"), E=v("EdgeE"))), x.setv("GrindSign", _k(x, "DS_GrindSign", Fwd=v("Fwd"), E=v("EdgeE"))),
            x.setv("GrindE", v("EdgeE")), x.setv("GrindH", v("EdgeH")), x.setv("GrindI", v("EdgeI")), x.setv("GrindThin", v("EdgeThin")),
            x.setv("GrindC", x.vadd(v("EdgeI"), x.vmul(v("EdgeH"), R.FOLLOW_LAT))), x.setv("Up", _k(x, "DS_GrindUp", E=v("EdgeE"))),
            x.setv("Fwd", _k(x, "DS_GrindFwd", Kind=v("Grind"), Fwd=v("Fwd"), E=v("EdgeE"), Up=v("Up"))),
            x.setv("Hold", _k(x, "DS_GrindHold", Kind=v("Grind"), Thin=v("GrindThin"), Fwd=v("Fwd"), H=v("GrindH"))),
            x.setv("Speed", x.dot(v("EdgeE"), "@entry.Travel")), x.setv("Bal", _bal_start(x)), x.setv("BalT", 0.0), x.setv("GrindDist", 0.0),
            x.setv("Airborne", False), x.setv("Popped", False), x.setv("PopNow", False), x.setv("GrindLock", True),
            x.setv("Grinds", x.addi(v("Grinds"), 1)), x.setv("LastGrind", v("Grind")), x.setv("PushOn", False), x.setv("Leave", 0),
            # stage 6: how long a follower's autopilot grinds this edge; its flight's plan is done
            x.setv("GrindFor", x.self_fn("DS_ApGrindFor", R=x.m("RandomFloat"))), x.setv("ApAir", False), x.setv("ApGrind", False),
            x.do_self("Place", Loc=_k(x, "DS_GrindLoc", Imp=v("GrindI"), Up=v("Up"), Kind=v("Grind"), Thin=v("GrindThin"))))
    return fn("Snap", [param("Travel", VEC)], graph=g)


def f_leave_grind():
    """tests/sim_ride.py leave_grind(): heading back along the travel (or fakie as it came), the grind's numbers kept for F6, the
    take-off (the air step follows in Ride Tick's tick)."""
    g = G(); x = X(g, "lg"); v = x.var
    # 0.2.0 task 7b: a grind left cleanly, with the tricks, flip and spin of the flight it was snapped from (StampMask / StampPitch /
    # StampSpin)
    st = x.do_self("Stamp It", Code=_k(x, "DS_GrindCode", Mask=v("StampMask"), Spin=v("StampSpin"), Pitch=v("StampPitch"), Grind=v("Grind"),
                                       T=v("BalT"), Why="@entry.Why"))
    g.chain("entry", st, x.setv("Fwd", x.vmul(v("GrindE"), v("GrindSign"))), x.setv("Leave", "@entry.Why"), x.setv("LastGrindT", v("BalT")),
            x.setv("LastGrindD", v("GrindDist")), x.setv("Grind", R.NO_GRIND), *_take_off(x, "@entry.Vel", "@entry.Popped"))
    return fn("Leave Grind", [param("Vel", VEC), param("Popped", "bool"), param("Why", "int")], graph=g)


def f_grind_step():
    """tests/sim_ride.py grind_step(): speed along the edge, balance (at the stop: a crash, at least a stumble), the pop, then one
    sphere follows the edge (DS_FollowAt): a contact moves the board on (DS_EdgeFollow, DS_OutDir, DS_GrindUp / Fwd / Loc; too slow:
    it drops off outwards), none: the edge has ended (rolls off)."""
    g = G(); x = X(g, "gs"); v = x.var; dt = "@entry.DT"
    e = lambda: v("GrindE")
    lv = lambda vel, popped, why: x.do_self("Leave Grind", Vel=vel, Popped="true" if popped is True else ("false" if popped is False else popped), Why=str(why))
    pre = [x.setv("Speed", _k(x, "DS_GrindSpeed", Speed=v("Speed"), EZ=_z(x, e()), DT=dt)),
           x.setv("Bal", _k(x, "DS_Balance", B=v("Bal"), T=v("BalT"), Steer=v("InSteer"), DT=dt, Manual="false")),
           x.setv("BalT", x.add(v("BalT"), dt)), x.setv("GrindDist", x.add(v("GrindDist"), x.mul(v("Speed"), dt)))]
    bout = x.br(x.ge(x.abs_(v("Bal")), 1.0)); bpop = x.br(v("PopNow"))
    s_c = x.setv("FollowC", _k(x, "DS_FollowAt", C=v("GrindC"), I=v("GrindI"), H=v("GrindH"), E=e(), DS=x.mul(v("Speed"), dt)))
    tf, okf, hf = x.sweep(x.vadd(v("FollowC"), x.vec(0.0, 0.0, R.FOLLOW_UP)), x.vsub(v("FollowC"), x.vec(0.0, 0.0, R.FOLLOW_DOWN)), R.FOLLOW_R,
                          ignore=v("Rider")); hbf = x.hit(hf)
    imp, nrm = "@%s.ImpactPoint" % hbf, "@%s.ImpactNormal" % hbf
    bhit = x.br(x.and_(okf, x.not_("@%s.bInitialOverlap" % hbf), _k(x, "DS_OnEdge", N=nrm, E=e())))   # play test 2: not a flat top
    on = [x.setv("GrindE", _k(x, "DS_EdgeFollow", E=e(), I0=v("GrindI"), I1=imp, DT=dt)),
          x.setv("GrindH", _k(x, "DS_OutDir", N=nrm, E=e(), Keep=v("GrindH"))), x.setv("GrindI", imp), x.setv("GrindC", v("FollowC")),
          x.setv("Up", _k(x, "DS_GrindUp", E=e())), x.setv("Fwd", _k(x, "DS_GrindFwd", Kind=v("Grind"), Fwd=v("Fwd"), E=e(), Up=v("Up"))),
          x.do_self("Place", Loc=_k(x, "DS_GrindLoc", Imp=v("GrindI"), Up=v("Up"), Kind=v("Grind"), Thin=v("GrindThin")))]
    bst = x.br(x.lt(v("Speed"), R.GRIND_STALL))
    g.chain("entry", *pre, bout)
    g.chain(bout + ":then", x.setv("Crash", _k(x, "DS_CrashKind", Speed=x.fmax(v("Speed"), R.BAD_LAND_MIN))), x.setv("CrashV", x.vmul(e(), v("Speed"))),
            lv(x.vmul(e(), v("Speed")), False, 2))
    g.chain(bout + ":else", bpop)
    g.chain(bpop + ":then", x.setv("PopNow", False), lv(_k(x, "DS_PopVel", Along=e(), Up=v("Up"), Speed=v("Speed"), C=v("PopCharge")), True, 3))
    g.chain(bpop + ":else", s_c, tf, bhit)
    g.chain(bhit + ":then", *on, bst)
    g.chain(bst + ":then", lv(x.vadd(x.vmul(e(), v("Speed")), x.vmul(v("GrindH"), R.STALL_OUT)), False, 4))
    # play test 2: the edge ended: one Find Edge there; an edge going on from it (a polygon's corner: the fountain's rim) carries on
    fe = x.do_self("Find Edge", Travel=x.vmul(e(), v("Speed")), Fall="0.0")
    bco = x.br(x.and_(v("EdgeFound"), _k(x, "DS_CornerOk", I0=v("GrindI"), E0=e(), I1=v("EdgeI"), E1=v("EdgeE"))))
    g.chain(bhit + ":else", fe, bco); g.chain(bco + ":then", x.do_self("Corner Snap"))
    g.chain(bco + ":else", lv(x.vmul(e(), v("Speed")), False, 1))
    return fn("Grind Step", [param("DT", "float")], graph=g)


def f_corner_snap():
    """tests/sim_ride.py corner(): on round a corner onto the edge Find Edge found (Edge*); the grind's kind, speed and balance stay."""
    g = G(); x = X(g, "cs"); v = x.var
    g.chain("entry", x.setv("GrindE", v("EdgeE")), x.setv("GrindH", v("EdgeH")), x.setv("GrindI", v("EdgeI")), x.setv("GrindThin", v("EdgeThin")),
            x.setv("GrindC", x.vadd(v("EdgeI"), x.vmul(v("EdgeH"), R.FOLLOW_LAT))), x.setv("Up", _k(x, "DS_GrindUp", E=v("EdgeE"))),
            x.setv("Fwd", _k(x, "DS_GrindFwd", Kind=v("Grind"), Fwd=v("Fwd"), E=v("EdgeE"), Up=v("Up"))),
            x.setv("Hold", _k(x, "DS_GrindHold", Kind=v("Grind"), Thin=v("GrindThin"), Fwd=v("Fwd"), H=v("GrindH"))),
            x.setv("Corners", x.addi(v("Corners"), 1)),
            x.do_self("Place", Loc=_k(x, "DS_GrindLoc", Imp=v("GrindI"), Up=v("Up"), Kind=v("Grind"), Thin=v("GrindThin"))))
    return fn("Corner Snap", graph=g)


def f_start_manual():
    g = G(); x = X(g, "sm4"); v = x.var
    g.chain("entry", x.setv("Hold", v("ManKind")), x.setv("Bal", _bal_start(x)), x.setv("BalT", 0.0), x.setv("Manuals", x.addi(v("Manuals"), 1)),
            x.setv("PushOn", False))
    return fn("Start Manual", graph=g)


def f_manual_step():
    """In a manual (Hold, on the ground): the balance (at the stop: a crash, at least a stumble; the manual ends)."""
    g = G(); x = X(g, "ms"); v = x.var; dt = "@entry.DT"
    bh = x.br(x.gti(v("Hold"), 0)); bo = x.br(x.ge(x.abs_(v("Bal")), 1.0))
    g.chain("entry", bh)
    g.chain(bh + ":then", x.setv("Bal", _k(x, "DS_Balance", B=v("Bal"), T=v("BalT"), Steer=v("InSteer"), DT=dt, Manual="true")),
            x.setv("BalT", x.add(v("BalT"), dt)), bo)
    g.chain(bo + ":then", x.setv("Crash", _k(x, "DS_CrashKind", Speed=x.fmax(x.abs_(v("Speed")), R.BAD_LAND_MIN))),
            x.setv("CrashV", x.vmul(v("Along"), v("Speed"))), x.setv("Hold", R.HOLD_NONE))
    return fn("Manual Step", [param("DT", "float")], graph=g)


def f_press_grind():
    """A fresh press on the ground: in a manual it ends; else an edge in reach is ground (Snap), without one a manual starts (not on
    a vert wall)."""
    g = G(); x = X(g, "pg"); v = x.var
    travel = lambda: x.vmul(v("Along"), v("Speed"))
    b = x.br(x.and_(v("GrindNow"), x.eqi(v("Crash"), 0))); bh = x.br(x.gti(v("Hold"), 0)); bf = x.br(v("EdgeFound"))
    bv = x.br(x.not_(_k(x, "DS_IsVert", Up=v("Up"))))
    g.chain("entry", b); g.chain(b + ":then", x.setv("GrindNow", False), bh)
    g.chain(bh + ":then", x.do_self("Stamp It", Code=_k(x, "DS_HoldCode", Grind="0", Hold=v("Hold"), T=v("BalT"), Why="0")),  # 0.2.0 task 7b
            x.setv("Hold", R.HOLD_NONE))
    g.chain(bh + ":else", x.do_self("Find Edge", Travel=travel(), Fall="0.0"), bf)
    g.chain(bf + ":then", x.do_self("Snap", Travel=travel())); g.chain(bf + ":else", bv); g.chain(bv + ":then", x.do_self("Start Manual"))
    return fn("Press Grind", graph=g)


def f_stamp_it():
    """0.2.0 task 7b: a stamp for the caller (tests/sim_ride.py stamp_it): Code (stamp.py) into StampWords and StampSeq + 1, which the
    caller watches; only for a code, only the player's ridden board (never a follower's, never a loose one)."""
    g = G(); x = X(g, "si"); v = x.var
    b = x.br(x.and_(x.gti("@entry.Code", 0), x.and_(v("Mounted"), x.not_(v("Escort")))))
    g.chain("entry", b); g.chain(b + ":then", x.setv("StampWords", "@entry.Code"), x.setv("StampSeq", x.addi(v("StampSeq"), 1)))
    return fn("Stamp It", [param("Code", "int")], graph=g)


def f_air_grind():
    """The grind key held in the air (GrindArm), no trick running: an edge in reach (this tick's fall counts) is ground."""
    g = G(); x = X(g, "ag"); v = x.var; dt = "@entry.DT"
    b = x.br(x.and_(v("GrindArm"), x.eqi(v("Trick"), 0))); bf = x.br(v("EdgeFound"))
    fall = x.fmax(x.mul(x.mul(_z(x, v("Vel")), -1.0), dt), 0.0)
    g.chain("entry", b); g.chain(b + ":then", x.do_self("Find Edge", Travel=v("Vel"), Fall=fall), bf)
    g.chain(bf + ":then", x.do_self("Snap", Travel=v("Vel")))
    return fn("Air Grind", [param("DT", "float")], graph=g)


BAL_WHITE, BAL_RED = "(R=1.0,G=1.0,B=1.0,A=1.0)", "(R=1.0,G=0.12,B=0.06,A=1.0)"


def f_balance_hud():
    """W_DS_Balance in the viewport while the player's rider grinds or rides a manual (made once); the marker at the balance, whiter
    in the middle, red towards the stops. Else off."""
    g = G(); x = X(g, "bh"); v = x.var
    me = x.m("EqualEqual_ObjectObject", A=v("Rider"), B=x.call(K_GS, "GetPlayerPawn", PlayerIndex="0"))
    show = x.br(x.and_(x.or_(x.gti(v("Grind"), 0), x.gti(v("Hold"), 0)), me))
    bv = x.br(x.call(K_SYS, "IsValid", Object=v("BalHud")))
    g.call("bh_cr", K_WBL, "Create", inp={"WidgetType": names.BALANCE_CLASS, "OwningPlayer": _pc(x)})
    g.cast("bh_cw", names.BALANCE, "@bh_cr.ReturnValue", pure=False, miss="ignore")
    bsh = x.br(x.and_(x.not_(v("BalShown")), x.call(K_SYS, "IsValid", Object=v("BalHud"))))
    tint = x.m("LinearColorLerp", A=BAL_WHITE, B=BAL_RED, Alpha=x.maprc(x.abs_(v("Bal")), 0.5, 1.0, 0.0, 1.0))
    st = x.do(names.BALANCE_CLASS, "Set Balance", self=v("BalHud"), B=x.m("FClamp", Value=v("Bal"), Min="-1.0", Max="1.0"), Tint=tint)
    bset = x.br(x.call(K_SYS, "IsValid", Object=v("BalHud")))
    g.chain("entry", show); g.chain(show + ":then", bv); g.chain(show + ":else", x.do_self("Bal Off"))
    g.chain(bv + ":else", "bh_cr", "bh_cw", x.setv("BalHud", "@bh_cw.AsW DS Balance"), bsh); g.chain(bv + ":then", bsh)
    g.chain(bsh + ":then", x.do(E_USERWIDGET, "AddToViewport", self=v("BalHud"), ZOrder="900"), x.setv("BalShown", True), bset)
    g.chain(bsh + ":else", bset); g.chain(bset + ":then", st)
    return fn("Balance Hud", graph=g)


def f_bal_off():
    g = G(); x = X(g, "bo"); v = x.var
    b = x.br(x.and_(v("BalShown"), x.call(K_SYS, "IsValid", Object=v("BalHud"))))
    g.chain("entry", b); g.chain(b + ":then", x.do(E_WIDGET, "RemoveFromParent", self=v("BalHud")), x.setv("BalShown", False))
    return fn("Bal Off", graph=g)


def f_wheel_traces():
    """One line per wheel contact from TRACE_UP above to TRACE_DOWN below along the board's up; sums normals and points of the hits
    on surfaces at most 60 deg from the board (a steeper hit is an edge, e.g. the deck behind a coping, not ground)."""
    g = G(); x = X(g, "wt")
    tf = lambda: x.call(E_ACTOR, "GetTransform", self=x.me())
    up = lambda: x.var("Up")
    s0 = x.setv("Hits", 0); s1 = x.setv("SumN", x.vec(0.0, 0.0, 0.0)); s2 = x.setv("SumP", x.vec(0.0, 0.0, 0.0))
    s3 = x.setv("SumF", x.vec(0.0, 0.0, 0.0)); s4 = x.setv("SumB", x.vec(0.0, 0.0, 0.0))   # play test 2: each axle's normals (DS_Grip)
    g.chain("entry", s0, s1, s2, s3, s4)
    prev = [s4]
    for cx, cy, cz in B.CONTACTS:
        w = x.m("TransformLocation", T=tf(), Location=x.vec(cx * 100.0, cy * 100.0, cz * 100.0))
        tr, ok, hr = x.trace(x.vadd(w, x.vmul(up(), B.TRACE_UP * 100.0)), x.vsub(w, x.vmul(up(), B.TRACE_DOWN * 100.0)), ignore=x.var("Rider"))
        hb = x.hit(hr); b = x.br(x.and_(ok, x.ge(x.dot("@%s.ImpactNormal" % hb, up()), R.WALL_COS)))   # an edge is no ground
        for src in prev: g.chain(src, tr)
        g.chain(tr, b)
        # stage 6: each wheel adds the origin its hit puts (the hit less the wheel's offset): with three wheels on the ground the mean
        # is still the board's middle (the mean of three hits pulled it back a quarter wheelbase a tick: at 144 fps it stuck at a lip)
        put = x.vsub("@%s.ImpactPoint" % hb, x.vsub(w, x.loc()))
        axle = "SumF" if cx > 0.0 else "SumB"
        add = [x.setv("Hits", x.addi(x.var("Hits"), 1)), x.setv("SumN", x.vadd(x.var("SumN"), "@%s.ImpactNormal" % hb)),
               x.setv("SumP", x.vadd(x.var("SumP"), put)), x.setv(axle, x.vadd(x.var(axle), "@%s.ImpactNormal" % hb))]
        g.chain(b + ":then", *add)
        prev = [add[-1], b + ":else"]
    return fn("Wheel Traces", graph=g)


def f_place():
    g = G(); x = X(g, "pl")
    g.chain("entry", x.do(E_ACTOR, "K2_SetActorLocationAndRotation", self=x.me(), NewLocation="@entry.Loc",
                           NewRotation=x.m("MakeRotFromXZ", X=x.var("Fwd"), Z=x.var("Up")), bSweep="false", bTeleport="true"))
    return fn("Place", [param("Loc", VEC)], graph=g)


def _take_off(x, vel, popped):
    """The take-off's steps (Ride Tick, Leave Grind): flight state, pop, spin lock; stage 4: no manual any more."""
    v = x.var
    pop_t = (0.0 if popped else R.POP_T) if isinstance(popped, bool) else x.sel(popped, 0.0, R.POP_T)
    lock_ok = ("true" if not popped else v("Escort")) if isinstance(popped, bool) else x.or_(x.not_(popped), v("Escort"))
    # 0.2.0 task 7b: a manual popped or rolled out of gives its stamp; the new jump counts its tricks, flip and spin afresh
    stamp = [x.do_self("Stamp It", Code=_k(x, "DS_HoldCode", Grind="0", Hold=v("Hold"), T=v("BalT"), Why="0")),
             x.setv("StampMask", 0), x.setv("StampSpin", 0.0), x.setv("StampPitch", 0.0)]
    return stamp + [x.setv("Vel", vel), x.setv("Vert", _k(x, "DS_IsVert", Up=v("Up"))), x.setv("LipN", _k(x, "DS_LipN", Up=v("Up"))),
            x.setv("Airborne", True), x.setv("LaunchZ", _z(x, x.loc())), x.setv("PeakZ", _z(x, x.loc())), x.setv("Popped", popped),
            x.setv("PopT", pop_t), x.setv("AirT", 0.0),
            # 2026-12-18 (play test, Ben): A/D held at an ollie spins at once; only a take-off without a pop (rolled off an edge or
            # a lip) locks it until both are let go, so steering on the ground or up a wall does not turn into a spin; a follower's take-off
            # always (her autopilot's steering is no spin)
            x.setv("SpinLock", x.and_(x.not_(x.m("EqualEqual_FloatFloat", A=v("InSteer"), B="0.0")), lock_ok)),
            x.setv("InSpin", x.sel(v("SpinLock"), 0.0, v("InSteer"))), x.setv("Hold", R.HOLD_NONE)]


def f_ride_tick():
    """The order of tests/sim_ride.py tick(): ground (wheel traces -> at least 3 hits -> align -> heading -> direction in the ground
    plane -> speed with its slope -> wall line -> place along it -> stage 3: the pop when PopNow); else take-off and, in the same tick,
    the air step (stage 3: air and pop time -> the queued trick after the pop -> the trick's time, its end -> the spin; then gravity ->
    vert lock (following a curving wall, DS_VertTurn) -> line from AIR_CLEAR above the wheels to the next spot -> land (board within LAND_MAX of the surface, heading within
    LAND_YAW of the travel, no trick open; else a crash) or fly on)."""
    g = G(); x = X(g, "rt"); dt = "@entry.DT"
    v = x.var
    ba = x.br(v("Airborne"))
    bgr = x.br(x.gti(v("Grind"), 0)); gst = x.do_self("Grind Step", DT=dt); bgs = x.br(x.gti(v("Grind"), 0))
    g.chain("entry", x.setv("Crash", 0), bgr)                                # st.crash = 0
    g.chain(bgr + ":then", gst, bgs); g.chain(bgr + ":else", ba)             # stage 4: grinding (left: the air step follows)
    # ---- ground
    wt = x.do_self("Wheel Traces"); bg = x.br(x.gei(v("Hits"), 3))          # both axles carry
    g.chain(ba + ":else", wt, bg)
    n = lambda: x.normal(v("SumN"))
    p = lambda: x.vmul(v("SumP"), x.div(1.0, x.i2f(v("Hits"))))
    s_up = x.setv("Up", _k(x, "DS_Align", Up=v("Up"), N=n(), DT=dt))
    # stage 4: A/D are the manual's balance; 0.2.0: the Turning slider (TurnMul) scales the carve only (not the spin, not the balance)
    steer = x.sel(x.gti(v("Hold"), 0), 0.0, x.mul(v("InSteer"), v("TurnMul")))
    s_fwd = x.setv("Fwd", _k(x, "DS_Heading", Fwd=v("Fwd"), Up=v("Up"), Deg=x.mul(_k(x, "DS_TurnRate", Speed=v("Speed"), Steer=steer), dt)))
    s_al = x.setv("Along", _k(x, "DS_Along", Fwd=v("Fwd"), N=n()))
    s_spd = x.setv("Speed", _k(x, "DS_Speed", Speed=v("Speed"), Thr=v("InThr"), Brk=v("InBrk"), FwdZ=_z(x, v("Along")), DT=dt, Top=v("TopSpeed")))
    start = lambda: x.vadd(p(), x.vmul(v("Up"), B.CENTER_Z * 100.0))
    reach = x.add(x.mul(v("Speed"), dt), x.sel(x.ge(v("Speed"), 0.0), B.NOSE * 100.0, -B.NOSE * 100.0))
    tr, ok, hr = x.trace(start(), x.vadd(start(), x.vmul(v("Along"), reach)), ignore=v("Rider"))
    hb = x.hit(hr)
    bw = x.br(x.and_(ok, x.lt(x.dot("@%s.ImpactNormal" % hb, v("Up")), R.WALL_COS)))
    # play test 2: a loose board (nobody on it) the surface no longer presses on (a steep wall, a convex corner) comes off and falls
    bgrip = x.br(x.and_(x.not_(v("Mounted")), x.not_(_k(x, "DS_Grips", N=n(), NF=x.normal(v("SumF")), NB=x.normal(v("SumB")), Fwd=v("Fwd"),
                                                       Speed=v("Speed")))))
    g.chain(bg + ":then", bgrip); g.chain(bgrip + ":else", s_up, s_fwd, s_al, s_spd, tr, bw)
    g.chain(bw + ":then", x.setv("Crash", _k(x, "DS_CrashKind", Speed=v("Speed"))), x.setv("CrashV", x.vmul(v("Along"), v("Speed"))),
            x.setv("Speed", 0.0), x.setv("Walls", x.addi(v("Walls"), 1)), x.do_self("Place", Loc=p()), x.setv("PopNow", False))
    bpop = x.br(v("PopNow"))
    bsn = x.br(x.gti(v("Grind"), 0))
    g.chain(bw + ":else", x.do_self("Place", Loc=x.vadd(p(), x.vmul(v("Along"), x.mul(v("Speed"), dt)))), x.do_self("Manual Step", DT=dt),
            x.do_self("Press Grind"), bsn)
    g.chain(bsn + ":else", bpop)                                             # stage 4: snapped: nothing more this tick

    # ---- take-off (state; the air step follows in the same tick)
    take_off = lambda vel, popped: _take_off(x, vel, popped)
    # ---- air step: times, trick queue, trick, spin, then gravity and the line
    a_t = x.setv("AirT", x.add(v("AirT"), dt)); a_p = x.setv("PopT", x.add(v("PopT"), dt))
    bq = x.br(x.and_(x.gti(v("TrickQ"), 0), x.eqi(v("Trick"), 0), x.ge(v("PopT"), R.POP_T)))
    bt = x.br(x.gti(v("Trick"), 0))
    s_tt = x.setv("TrickT", _k(x, "DS_TrickStep", Kind=v("Trick"), T=v("TrickT"), Held=v("GrabHeld"), DT=dt))
    bdn = x.br(_k(x, "DS_TrickDone", Kind=v("Trick"), T=v("TrickT")))
    s_spin = x.setv("Fwd", _k(x, "DS_Spin", Fwd=v("Fwd"), Up=v("Up"), Steer=v("InSpin"), DT=dt))
    g.chain(a_t, a_p, bq)
    g.chain(bq + ":then", x.setv("Trick", v("TrickQ")), x.setv("TrickT", 0.0), x.setv("TrickQ", 0), x.setv("LastTrick", v("Trick")),
            x.setv("Tricks", x.addi(v("Tricks"), 1)), x.setv("StampMask", _k(x, "DS_StampMask", Mask=v("StampMask"), Kind=v("Trick"))), bt)
    g.chain(bq + ":else", bt)
    g.chain(bt + ":then", s_tt, bdn)
    g.chain(bdn + ":then", x.setv("DeckFlip", x.m("NotEqual_BoolBool", A=v("DeckFlip"), B=x.eqi(v("Trick"), R.SHOVE_IT))), x.setv("Trick", 0), s_spin)
    g.chain(bdn + ":else", s_spin); g.chain(bt + ":else", s_spin)
    # play test 2: air control (Shift): pitch and roll the board, rider and board together (she hangs on Seat)
    btl = x.br(x.or_(x.not_(x.m("EqualEqual_FloatFloat", A=v("InPitch"), B="0.0")), x.not_(x.m("EqualEqual_FloatFloat", A=v("InRoll"), B="0.0"))))
    s_tf = x.setv("TiltF", _k(x, "DS_TiltFwd", Fwd=v("Fwd"), Up=v("Up"), Pitch=v("InPitch"), Roll=v("InRoll"), DT=dt))
    s_tu = x.setv("Up", _k(x, "DS_TiltUp", Fwd=v("Fwd"), Up=v("Up"), Pitch=v("InPitch"), Roll=v("InRoll"), DT=dt))
    s_air = x.setv("Vel", _k(x, "DS_Air", Vel=v("Vel"), DT=dt)); bv = x.br(v("Vert"))
    s_sacc = x.setv("StampSpin", _k(x, "DS_StampSpin", Acc=v("StampSpin"), Steer=v("InSpin"), DT=dt))      # 0.2.0 task 7b
    s_pacc = x.setv("StampPitch", _k(x, "DS_StampPitch", Acc=v("StampPitch"), Pitch=v("InPitch"), DT=dt))  # 0.2.0: Frontflip / Backflip
    g.chain(s_spin, s_sacc, btl); g.chain(btl + ":then", s_tf, s_tu, x.setv("Fwd", v("TiltF")), s_pacc, s_air); g.chain(btl + ":else", s_air)
    s_lock = x.setv("Vel", _k(x, "DS_VertLock", Vel=v("Vel"), Lip=v("LipN")))
    a0 = lambda: x.vadd(x.loc(), x.vmul(v("Up"), B.AIR_CLEAR * 100.0))   # off the surface it just left
    ta, oka, hra = x.trace(a0(), x.vadd(a0(), x.vmul(v("Vel"), dt)), ignore=v("Rider")); ha = x.hit(hra)
    hn = lambda: "@%s.ImpactNormal" % ha
    bh = x.br(oka)
    bl = x.br(x.and_(_k(x, "DS_LandOk", Up=v("Up"), N=hn()), _k(x, "DS_LandYawOk", Fwd=v("Fwd"), Vel=v("Vel"), N=hn()), x.eqi(v("Trick"), 0)))
    agr = x.do_self("Air Grind", DT=dt); bag = x.br(x.gti(v("Grind"), 0))
    # Dead Ollie play test 2026-12-16: the vert lock follows a curving wall (a line under the take-off height back to the wall; a
    # vertical face turns the flight with it, DS_VertTurn), as tests/sim_ride.py tick()
    lx, ly, _ = x.brk(x.loc())
    pa = lambda: x.vadd(x.vec(lx, ly, x.sub(v("LaunchZ"), R.VERT_PROBE_DOWN)), x.vmul(v("LipN"), R.VERT_PROBE_IN))
    tv, okv, hrv = x.trace(pa(), x.vsub(pa(), x.vmul(v("LipN"), R.VERT_PROBE_LEN)), ignore=v("Rider")); hv = x.hit(hrv)
    nlip = lambda: _k(x, "DS_LipN", Up="@%s.ImpactNormal" % hv)
    bvt = x.br(x.and_(okv, x.and_(_k(x, "DS_IsVert", Up="@%s.ImpactNormal" % hv), x.gt(x.dot(v("LipN"), nlip()), R.VERT_TURN_COS))))
    s_turn = x.setv("Vel", _k(x, "DS_VertTurn", Vel=v("Vel"), Lip=v("LipN"), NewLip=nlip())); s_lip = x.setv("LipN", nlip())
    g.chain(s_air, bv); g.chain(bv + ":then", tv, bvt); g.chain(bvt + ":then", s_turn, s_lip, s_lock); g.chain(bvt + ":else", s_lock)
    g.chain(s_lock, agr); g.chain(bv + ":else", agr); g.chain(agr, bag); g.chain(bag + ":else", ta)
    # stage 6: a follower's flight into a surface it may not land on glances off it (no crash: it slides down and lands on the ground)
    # 0.2.0: so does the player's with Can fall off unticked (CanFall false, while she rides; a loose board keeps DS_LieKind), but only
    # off a face steeper than WALL_COS: any other surface it lands on, on its wheels (LieKind below), the crash cleared in Rider Tick
    nofall = lambda: x.and_(x.and_(v("Mounted"), x.not_(v("CanFall"))), x.not_(v("Escort")))
    bgl = x.br(x.and_(x.or_(v("Escort"), x.and_(nofall(), x.lt(_z(x, hn()), R.WALL_COS))), x.not_(_k(x, "DS_LandOk", Up=v("Up"), N=hn()))))
    glance = [x.setv("Vel", _k(x, "DS_ApGlance", Vel=v("Vel"), N=hn())), x.setv("Glances", x.addi(v("Glances"), 1)),
              x.setv("BadLand", x.addi(v("BadLand"), 1)), x.do_self("Place", Loc=x.vadd(x.loc(), x.vmul(v("Vel"), dt))),
              x.setv("PeakZ", x.fmax(v("PeakZ"), _z(x, x.loc())))]
    g.chain(ta, bh)
    # play test 2: how the board meets the surface (DS_LieKind): on its wheels, tipping over onto them, upside down (it lies still),
    # or it glances off a steep one and falls on (it used to take any surface's normal as its up: it rolled on along a wall)
    s_lie = x.setv("LieKind", x.seli(nofall(), R.LIE_WHEELS, _k(x, "DS_LieKind", Up=v("Up"), N=hn()))); blg = x.br(x.eqi(v("LieKind"), R.LIE_GLANCE))
    glance2 = [x.setv("Vel", _k(x, "DS_ApGlance", Vel=v("Vel"), N=hn())), x.setv("Glances", x.addi(v("Glances"), 1)),
               x.do_self("Place", Loc=x.vadd(x.loc(), x.vmul(v("Vel"), dt))), x.setv("PeakZ", x.fmax(v("PeakZ"), _z(x, x.loc())))]
    land = [x.setv("LandKind", x.seli(_k(x, "DS_HardLand", Vel=v("Vel"), N=hn()), 2, x.seli(x.ge(v("AirT"), R.LAND_POSE), 1, 0))),
            x.setv("LandT", 0.0), x.setv("LastAir", v("AirT")),
            x.setv("Fwd", _k(x, "DS_LandFwd", Fwd=v("Fwd"), Up=v("Up"), N=hn())),
            x.setv("Up", _k(x, "DS_LieUp", Kind=v("LieKind"), N=hn())),
            x.setv("Speed", _k(x, "DS_LieSpeed", Kind=v("LieKind"), Speed=x.dot(v("Vel"), v("Fwd")))), x.setv("Airborne", False),
            x.do_self("Place", Loc=_k(x, "DS_LieLoc", Kind=v("LieKind"), Imp="@%s.ImpactPoint" % ha, N=hn())),
            x.setv("Trick", 0), x.setv("TrickQ", 0), x.setv("Popped", False),
            # 0.2.0 task 7b: a clean landing on its wheels stamps the jump's tricks, flip and spin
            x.do_self("Stamp It", Code=x.seli(x.and_(v("StampOk"), x.eqi(v("LieKind"), R.LIE_WHEELS)),
                                              _k(x, "DS_JumpCode", Mask=v("StampMask"), Spin=v("StampSpin"), Pitch=v("StampPitch")), 0)),
            x.setv("StampMask", 0), x.setv("StampSpin", 0.0), x.setv("StampPitch", 0.0)]          # a later grind from the ground carries nothing of this jump
    bflip = x.br(x.eqi(v("LieKind"), R.LIE_FLIP))
    g.chain(bh + ":then", bgl); g.chain(bgl + ":then", *glance); g.chain(bgl + ":else", bl)
    g.chain(bl + ":else", x.setv("StampOk", False), x.setv("BadLand", x.addi(v("BadLand"), 1)),
            x.setv("Crash", _k(x, "DS_CrashKind", Speed=x.fmax(x.m("VSize", A=v("Vel")), R.BAD_LAND_MIN))), x.setv("CrashV", v("Vel")), s_lie)
    g.chain(bl + ":then", x.setv("StampOk", True), s_lie)
    g.chain(s_lie, blg); g.chain(blg + ":then", *glance2); g.chain(blg + ":else", land[0])
    g.chain(*land, bflip); g.chain(bflip + ":then", x.setv("Resting", True))
    g.chain(bh + ":else", x.do_self("Place", Loc=x.vadd(x.loc(), x.vmul(v("Vel"), dt))), x.setv("PeakZ", x.fmax(v("PeakZ"), _z(x, x.loc()))))
    # ---- the air step's sources: flying on, the pop after the ground step, rolling off an edge
    g.chain(ba + ":then", a_t); g.chain(bgs + ":else", a_t)
    g.chain(bpop + ":then", x.setv("PopNow", False), *take_off(_k(x, "DS_PopVel", Along=v("Along"), Up=v("Up"), Speed=v("Speed"), C=v("PopCharge")), True), a_t)
    g.chain(bg + ":else", *take_off(x.vmul(v("Fwd"), v("Speed")), False), a_t)
    g.chain(bgrip + ":then", *take_off(x.vmul(v("Fwd"), v("Speed")), False), a_t)
    return fn("Ride Tick", [param("DT", "float")], graph=g)


def f_helm():
    """Her look input into the control rotation (as Jodi.Local Update View Input does it), pitch clamped; after CAM_IDLE s without
    mouse input (LookIdle) the view turns to the heading (not on a vert wall; 2026-12-18: only with CamFollowOn, "Camera follows the
    board"); the arm takes that rotation and glides to its length (CamZoom, CAM_ZOOM_GLIDE); her capsule so that her mesh stands on Seat."""
    g = G(); x = X(g, "hm"); who = lambda: x.var("Rider"); dt = "@entry.DT"
    g.cast("hm_cpc", P_PC, _pc(x)); g.cast("hm_cj", P_JODI, who())
    lx, ly, _ = x.brk(x.var("Input Look Values", cls=P_PC, obj="@hm_cpc.AsTKA Controller"))
    k = lambda: x.var("View Sensitivity", cls=P_JODI, obj="@hm_cj.AsJodi")
    ay = x.do(E_PAWN, "AddControllerYawInput", self=who(), Val=x.mul(lx, k()))
    ap = x.do(E_PAWN, "AddControllerPitchInput", self=who(), Val=x.mul(ly, k()))
    fx, fy, _ = x.brk(x.var("Fwd"))
    still = x.and_(x.m("EqualEqual_FloatFloat", A=lx, B="0.0"), x.m("EqualEqual_FloatFloat", A=ly, B="0.0"))
    s_idle = x.setv("LookIdle", x.sel(still, x.add(x.var("LookIdle"), dt), 0.0))
    rest = x.and_(x.var("CamFollowOn"), x.ge(x.var("LookIdle"), ST.CAM_IDLE), x.ge(x.m("VSize", A=x.vec(fx, fy, 0.0)), ST.CAM_FOLLOW_MIN))
    cr = lambda: x.call(E_CTRL, "GetControlRotation", self=_pc(x))
    i = x.nid("br"); g.call(i, "/Script/Engine.KismetMathLibrary", "BreakRotator", inp={"InRot": cr()})
    follow = x.do(E_CTRL, "SetControlRotation", self=_pc(x), NewRotation=x.m(
        "RInterpTo", Current=cr(), Target=x.m("MakeRotator", Roll="0.0", Pitch="@%s.Pitch" % i, Yaw=_heading_yaw(x)), DeltaTime=dt,
        InterpSpeed=num(ST.CAM_FOLLOW)))
    j = x.nid("br"); g.call(j, "/Script/Engine.KismetMathLibrary", "BreakRotator", inp={"InRot": cr()})
    pit = x.m("ClampAngle", AngleDegrees=x.m("NormalizeAxis", Angle="@%s.Pitch" % j), MinAngleDegrees=num(ST.LOOK_PITCH[0]),
              MaxAngleDegrees=num(ST.LOOK_PITCH[1]))
    rot = lambda: x.m("MakeRotator", Roll="0.0", Pitch=pit, Yaw="@%s.Yaw" % j)
    bv = x.br(x.call(K_SYS, "IsValid", Object=who())); bf = x.br(rest)
    tail = [x.do(E_CTRL, "SetControlRotation", self=_pc(x), NewRotation=rot()),
            x.do(E_SCENECOMP, "K2_SetWorldRotation", self=x.var("Arm"), NewRotation=rot(), bSweep="false", bTeleport="false"),
            _arm_len(x, x.m("FInterpTo", Current=x.var("TargetArmLength", cls=E_SPRINGARM, obj=x.var("Arm")), Target=_arm_target(x),
                            DeltaTime=dt, InterpSpeed=num(ST.CAM_ZOOM_GLIDE))),          # 2026-12-18: the mouse wheel's zoom
            x.do(E_ACTOR, "K2_SetActorRelativeTransform", self=who(), NewRelativeTransform=_seat_tf(x, who()), bSweep="false", bTeleport="true")]
    g.chain("entry", bv); g.chain(bv + ":then", ay, ap, s_idle, bf)
    g.chain(bf + ":then", follow, tail[0]); g.chain(bf + ":else", tail[0]); g.chain(*tail)
    return fn("Helm", [param("DT", "float")], graph=g)


def _s(x, f, digits=1):
    """A float rounded to `digits` decimals as text (SanitizeFloat drops trailing zeros)."""
    k = 10.0 ** digits
    return x.call(K_STR, "Conv_FloatToString", InFloat=x.div(x.i2f(x.m("Round", A=x.mul(f, k))), k))


def _cat(x, *parts):
    acc = parts[0]
    for q in parts[1:]: acc = x.call(K_STR, "Concat_StrStr", A=acc, B=q)
    return acc


def _pick(x, i, labels):
    """labels[i] as a string (nested SelectString; past the end: the last label)."""
    acc = labels[-1]
    for k in range(len(labels) - 2, -1, -1): acc = x.m("SelectString", A=labels[k], B=acc, bPickA=x.eqi(i, k))
    return acc


def f_diag_text():
    g = G(); x = X(g, "dx"); v = x.var
    state = x.m("SelectString", A=x.m("SelectString", A="air (vert)", B="air", bPickA=v("Vert")), B="ground", bPickA=v("Airborne"))
    slope = x.m("DegAcos", A=x.fmin(x.fmax(_z(x, v("Up")), -1.0), 1.0))
    names_of = lambda i, labels: _pick(x, i, labels)
    txt = _cat(x, "DeadSk8 probe   F6 off\n",
               "phase ", names_of(v("Phase"), ["lying", "mount", "ride", "dismount"]), "   clip ", names_of(v("Clip"), CLIP_NAMES),
               " ", _s(x, v("ClipPhase"), 2), "   crash ", names_of(v("LastCrash"), ["none", "stumble", "hard fall"]), "\n",
               "speed ", _s(x, x.div(v("Speed"), 100.0)), " m/s   max ", _s(x, x.div(v("MaxSpeed"), 100.0)), " m/s\n",
               "state ", state, "   wheels hit ", x.call(K_STR, "Conv_IntToString", InInt=v("Hits")), "\n",
               "slope ", _s(x, slope, 0), " deg   heading z ", _s(x, _z(x, v("Fwd")), 2), "\n",
               "height ", _s(x, x.div(_z(x, x.loc()), 100.0), 2), " m   last air ", _s(x, x.div(v("AirMax"), 100.0), 2), " m\n",
               "bad landings ", x.call(K_STR, "Conv_IntToString", InInt=v("BadLand")), "   walls ",
               x.call(K_STR, "Conv_IntToString", InInt=v("Walls")), "   glances ", x.call(K_STR, "Conv_IntToString", InInt=v("Glances")),
               "   last meets ", names_of(v("LieKind"), R.LIE_NAMES), "   fps ", _s(x, x.div(1.0, x.fmax(v("LastDT"), 0.0001)), 0), "\n",
               "charge ", _s(x, v("Charge"), 2), " s   crouch ", x.call(K_STR, "Conv_IntToString", InInt=v("CrouchLv")),
               "   air ", _s(x, x.sel(v("Airborne"), v("AirT"), 0.0), 2), " s   last air ", _s(x, v("LastAir"), 2), " s\n",
               "trick ", names_of(v("Trick"), R.TRICK_NAMES), " ", _s(x, v("TrickT"), 2), " s   queued ", names_of(v("TrickQ"), R.TRICK_NAMES),
               "   last ", names_of(v("LastTrick"), R.TRICK_NAMES), "   tricks ", x.call(K_STR, "Conv_IntToString", InInt=v("Tricks")), "\n",
               "landing ", names_of(v("LandKind"), ["soft", "clean", "hard"]), "   spin lock ",
               x.m("SelectString", A="on", B="off", bPickA=v("SpinLock")), "   deck turned ", x.m("SelectString", A="yes", B="no", bPickA=v("DeckFlip")), "\n",
               "grind ", names_of(v("Grind"), R.GRIND_NAMES), " ", x.m("SelectString", A="rail", B="edge", bPickA=v("GrindThin")),
               "   hold ", names_of(v("Hold"), R.HOLD_NAMES), "   balance ", _s(x, v("Bal"), 2), "  ", _s(x, v("BalT"), 1), " s   ",
               _s(x, x.div(v("GrindDist"), 100.0), 1), " m\n",
               "grinds ", x.call(K_STR, "Conv_IntToString", InInt=v("Grinds")), "   manuals ", x.call(K_STR, "Conv_IntToString", InInt=v("Manuals")),
               "   last ", names_of(v("LastGrind"), R.GRIND_NAMES), " ", _s(x, v("LastGrindT"), 1), " s ", _s(x, x.div(v("LastGrindD"), 100.0), 1),
               " m   end ", names_of(v("Leave"), ["-", "edge end", "balance", "ollie", "stall"]), "   corners ",
               x.call(K_STR, "Conv_IntToString", InInt=v("Corners")), "   armed ",
               x.m("SelectString", A="yes", B="no", bPickA=v("GrindArm")), "\n",
               "carry ", names_of(v("CarryPh"), ["-", "picking up", "on her back", "dropping"]), " ", _s(x, v("CarryT"), 2), " s   pose ",
               x.m("SelectString", A="on", B="off", bPickA=x.call(K_SYS, "IsValid", Object=v("CarryPose"))), "   game wants ",
               x.m("SelectString", A="yes", B="no", bPickA=v("GameWants")), "   picks ", x.call(K_STR, "Conv_IntToString", InInt=v("Picks")),
               "   push top ", _s(x, R.PUSH_TOP / 100.0, 0), " m/s\n",
               v("EscLine"), "\n",                                    # stage 7: every follower's board summed (Escort Line)
               "sound ", _s(x, v("SoundVol"), 1), "   roll ", _s(x, v("SdRoll"), 2), "   grind ", _s(x, x.fmax(x.fmax(v("SdRail"), v("SdLedge")), v("SdSlide")), 2),
               "   cues ", x.call(K_STR, "Conv_IntToString", InInt=v("SdCues")))
    g.chain("entry", x.ret(Out=txt))
    return fn("Diag Text", outputs=[param("Out", "string")], graph=g, pure=True)


def f_diag_tick():
    """Keeps the panel in the viewport while DiagOn (created once) and refreshes it every DIAG_REFRESH; tracks max speed and air height."""
    g = G(); x = X(g, "dg"); v = x.var; dt = "@entry.DT"
    stats = [x.setv("LastDT", dt), x.setv("MaxSpeed", x.fmax(v("MaxSpeed"), x.abs_(v("Speed")))),
             x.setv("AirMax", x.sel(v("Airborne"), x.fmax(v("AirMax"), x.sub(v("PeakZ"), v("LaunchZ"))), v("AirMax"))),
             x.setv("DiagLeft", x.sub(v("DiagLeft"), dt))]
    bon = x.br(v("DiagOn"))
    g.chain("entry", *stats, bon)
    # on: create once, show once, refresh on time
    bhv = x.br(x.call(K_SYS, "IsValid", Object=v("DiagHud")))
    g.call("dg_cr", K_WBL, "Create", inp={"WidgetType": names.DIAG_CLASS, "OwningPlayer": _pc(x)})
    g.cast("dg_cw", names.DIAG, "@dg_cr.ReturnValue", pure=False, miss="ignore")
    bsh = x.br(x.not_(v("DiagShown")))
    show = [x.do(E_USERWIDGET, "AddToViewport", self=v("DiagHud"), ZOrder="1000"), x.setv("DiagShown", True)]
    bt = x.br(x.le(v("DiagLeft"), 0.0))
    g.chain(bon + ":then", bhv); g.chain(bhv + ":else", "dg_cr", "dg_cw", x.setv("DiagHud", "@dg_cw.AsW DS Diag"), bsh)
    g.chain(bhv + ":then", bsh); g.chain(bsh + ":then", *show, bt); g.chain(bsh + ":else", bt)
    g.chain(bt + ":then", x.setv("DiagLeft", ST.DIAG_REFRESH),
            x.do(names.DIAG_CLASS, "SetLines", self=v("DiagHud"), Lines=x.self_fn("Diag Text")))
    g.chain(bon + ":else", x.do_self("Diag Off"))
    return fn("Diag Tick", [param("DT", "float")], graph=g)


def f_diag_off():
    g = G(); x = X(g, "do"); v = x.var
    b = x.br(x.and_(v("DiagShown"), x.call(K_SYS, "IsValid", Object=v("DiagHud"))))
    g.chain("entry", b); g.chain(b + ":then", x.do(E_WIDGET, "RemoveFromParent", self=v("DiagHud")), x.setv("DiagShown", False))
    return fn("Diag Off", graph=g)


E_MID = E + "MaterialInstanceDynamic"
LOOK_FIG_NONE = "?"               # LookFig before the first look: no figure id equals it, so the caller dresses a new board at once


def f_apply_look():
    """Stage 2: the look the caller handed over (LookTex, LookFitA, LookFitB, LookGrip; LookDirty) onto the mesh: one dynamic material
    instance per slot Deck and Grip, made the first time, then only their parameters. Without a texture the picture stays as it is."""
    g = G(); x = X(g, "al"); v = x.var
    deck = lambda: v("Deck")
    mk = []
    for var_, slot in (("MatDeck", "Deck"), ("MatGrip", "Grip")):
        b = x.br(x.not_(x.call(K_SYS, "IsValid", Object=v(var_))))
        cm = x.do(E_PRIM, "CreateDynamicMaterialInstance", self=deck(), ElementIndex=str(names.SLOTS.index(slot)), SourceMaterial="None",
                  OptionalName="None")
        s_ = x.setv(var_, "@%s.ReturnValue" % cm); mk.append((b, cm, s_))
    lin = lambda vec: x.m("Conv_VectorToLinearColor", InVec=vec)
    bt = x.br(x.call(K_SYS, "IsValid", Object=v("LookTex")))
    st = x.do(E_MID, "SetTextureParameterValue", self=v("MatDeck"), ParameterName=names.DECK_PARAM, Value=v("LookTex"))
    fa = x.do(E_MID, "SetVectorParameterValue", self=v("MatDeck"), ParameterName=names.FIT_A, Value=lin(v("LookFitA")))
    fb = x.do(E_MID, "SetVectorParameterValue", self=v("MatDeck"), ParameterName=names.FIT_B, Value=lin(v("LookFitB")))
    gc = x.do(E_MID, "SetVectorParameterValue", self=v("MatGrip"), ParameterName=names.GRIP_PARAM, Value=v("LookGrip"))
    done = x.setv("LookDirty", False)
    (b1, c1, s1), (b2, c2, s2) = mk
    g.chain("entry", b1); g.chain(b1 + ":then", c1, s1, b2); g.chain(b1 + ":else", b2)
    g.chain(b2 + ":then", c2, s2, bt); g.chain(b2 + ":else", bt)
    g.chain(bt + ":then", st, fa, fb, gc, done); g.chain(bt + ":else", gc)
    return fn("Apply Look", graph=g)


# ---- stage 5: picking up, carrying, dropping (scripts/deadsk8/carry.py)
def _cmesh(x): return x.var("Mesh", cls=E_CHAR, obj=x.var("Carrier"))
def _canim(x): return x.call(E_SKMC, "GetAnimInstance", self=_cmesh(x))
def _cvalid(x): return x.call(K_SYS, "IsValid", Object=x.var("Carrier"))
def _is_me(x, who): return x.m("EqualEqual_ObjectObject", A=who, B=x.call(K_GS, "GetPlayerPawn", PlayerIndex="0"))


def _play(x, anim, slot, loops, blend_in, blend_out):
    return x.do(E_ANIMI, "PlaySlotAnimationAsDynamicMontage", self=_canim(x), Asset=names.obj(anim), SlotNodeName=slot,
                BlendInTime=num(blend_in), BlendOutTime=num(blend_out), InPlayRate="1.0", LoopCount=str(loops), BlendOutTriggerTime="-1.0",
                InTimeToStartMontageAt="0.0")


def _table(x, loc, rot):
    """(location, rotator) in the world of a place in her mesh space (DS_PickLoc / DS_PickRot ...): the mesh's transform composed."""
    rx, ry, rz = x.brk(rot)
    tf = x.m("ComposeTransforms", A=x.m("MakeTransform", Location=loc, Rotation=x.m("MakeRotator", Roll=rx, Pitch=ry, Yaw=rz), Scale="1.0,1.0,1.0"),
             B=x.call(E_SCENECOMP, "K2_GetComponentToWorld", self=_cmesh(x)))
    i = x.nid("bt"); x.g.call(i, "/Script/Engine.KismetMathLibrary", "BreakTransform", inp={"InTransform": tf})
    return "@%s.Location" % i, "@%s.Rotation" % i


def f_hold_still():
    """Her move input and the game's input (jump, shot: Set Input Control Enabled, as on the board) off while she picks up or drops
    (paired: CarryIgn), she stops."""
    g = G(); x = X(g, "hs"); v = x.var
    b = x.br(x.and_(_cvalid(x), x.not_(v("CarryIgn"))))
    bm = x.br(_is_me(x, v("Carrier")))
    c, jodi = _jodi_cast(x, v("Carrier"))
    g.chain("entry", b); g.chain(b + ":then", x.do(E_MOVE, "StopMovementImmediately", self=_cmc(x, v("Carrier"))), bm)
    g.chain(bm + ":then", x.do(E_CTRL, "SetIgnoreMoveInput", self=_pc(x), bNewMoveInput="true"), x.setv("CarryIgn", True), c,
            x.do(P_JODI, "Set Input Control Enabled", self=jodi, control="false"))
    return fn("Hold Still", graph=g)


def f_free_still():
    g = G(); x = X(g, "fs"); v = x.var
    b = x.br(v("CarryIgn"))
    c, jodi = _jodi_cast(x, v("Carrier"))
    g.chain("entry", b); g.chain(b + ":then", x.do(E_CTRL, "SetIgnoreMoveInput", self=_pc(x), bNewMoveInput="false"), x.setv("CarryIgn", False), c,
                                 x.do(P_JODI, "Set Input Control Enabled", self=jodi, control="true"))
    return fn("Free Still", graph=g)


def f_holster():
    """Play test 2, every tick of carrying (pick, carried, drop), play test 3 also every tick of riding (Rider Tick), for Jodi and a
    follower alike (Who: the Carrier or the Rider): the game's "Wanna Equip" held false (her controller or her own Update Action draws
    whenever it differs from her hand: once is not enough, an earlier map's swimming found that); a weapon still in her hand goes into
    its holster at once: Jodi's own Holster Weapon(true), a follower's Ani Notify Grab Weapon(false) (her Holster Weapon is empty); a
    follower's weapon is remembered (StowedWeapon, StowedBy) for Give Weapon Back."""
    g = G(); x = X(g, "ho"); v = x.var; who = "@entry.Who"
    cp = x.nid("cp"); g.cast(cp, P_CPB, who, pure=False, miss="ignore"); cpb = "@%s.AsCharacter Player Base" % cp
    held = lambda: x.var("in hand weapon", cls=P_CPB, obj=cpb)
    b = x.br(x.call(K_SYS, "IsValid", Object=held()))
    c, jodi = _jodi_cast(x, who)
    cn = x.nid("cn"); g.cast(cn, P_CNPC, who, pure=False, miss="ignore")
    bs = x.br(x.call(K_SYS, "IsValid", Object=v("StowedWeapon")))
    g.chain("entry", cp, x.setv("Wanna Equip", False, cls=P_CPB, obj=cpb), b)
    g.chain(b + ":then", c, x.do(P_JODI, "Holster Weapon", self=jodi, immediately="true"))
    g.chain(c + ":CastFailed", bs); g.chain(bs + ":else", x.setv("StowedWeapon", held()), x.setv("StowedBy", who), cn); g.chain(bs + ":then", cn)
    g.chain(cn, x.do(P_CNPC, "Ani Notify Grab Weapon", self="@%s.AsCharacter NPC" % cn, equip="false"))
    return fn("Holster", [param("Who", "object:" + E_CHAR)], graph=g)


def f_give_weapon_back():
    """Play test 2: a follower's weapon back as her current one (the game's Equip This Weapon) to the one it was taken from (StowedBy);
    her controller draws it with the game's montage when it wants (as after an earlier map's swimming). Not when her hand holds one
    already. Jodi: nothing (her weapon comes on her next click, as after the game's own holstering). Play test 3: only once she is
    off the board for good (Weapon Back Check: neither riding, nor carrying, nor about to get on; EndPlay); before, Release gave it
    back just before she got on, and she rode with it in her hand."""
    g = G(); x = X(g, "gw"); v = x.var
    cp = x.nid("cp"); g.cast(cp, P_CPB, v("StowedBy"), pure=False, miss="ignore"); cpb = "@%s.AsCharacter Player Base" % cp
    b = x.br(x.and_(x.call(K_SYS, "IsValid", Object=v("StowedWeapon")),
                    x.not_(x.call(K_SYS, "IsValid", Object=x.var("in hand weapon", cls=P_CPB, obj=cpb)))))
    g.chain("entry", cp, b); g.chain(b + ":then", x.do(P_CPB, "Equip This Weapon", self=cpb, weapon=v("StowedWeapon")), x.setv("StowedWeapon", "None"),
                                     x.setv("StowedBy", "None"))
    g.chain(b + ":else", x.setv("StowedWeapon", "None"), x.setv("StowedBy", "None"))
    g.chain(cp + ":CastFailed", x.setv("StowedWeapon", "None"), x.setv("StowedBy", "None"))
    return fn("Give Weapon Back", graph=g)


def f_weapon_back_check():
    """Play test 3, every tick: a weapon taken away comes back once its owner neither rides this board, nor carries it, nor is about
    to get on (CMD_MOUNT after a drop or a fresh place; a follower's board in state 0 or 1, which Escort Step puts her back on). A
    step-off that picks the board up goes straight into carrying (same tick)."""
    g = G(); x = X(g, "wb"); v = x.var
    # a follower's board arriving or following puts her back on (Escort Step): no weapon in between
    getting_on = x.and_(v("Escort"), x.or_(x.eqi(v("EscState"), vh.ST_ARRIVING), x.eqi(v("EscState"), vh.ST_FOLLOWING)))
    b = x.br(x.and_(x.call(K_SYS, "IsValid", Object=v("StowedWeapon")), x.not_(v("Mounted")), x.eqi(v("CarryPh"), CARRY_NONE),
                    x.not_(x.eqi(v("Cmd"), CMD_MOUNT)), x.not_(getting_on), x.eqi(v("RagPh"), RAG_NONE)))   # 0.2.0: after her get-up
    g.chain("entry", b); g.chain(b + ":then", x.do_self("Give Weapon Back"))
    return fn("Weapon Back Check", graph=g)


def f_draw_block():
    """Play test 2: On (Jodi carries): the board's input goes on top of the player's input stack (Enable Input); its key events take
    DRAW_KEYS from the game (left click no longer starts a draw that the holster then breaks off), Fire Button Holding cleared (a held
    click's release is taken too). Off: Disable Input. Only for the player's carrier; followers have no keys."""
    g = G(); x = X(g, "db"); v = x.var
    bon = x.br("@entry.On")
    bme = x.br(x.and_(_cvalid(x), _is_me(x, v("Carrier")), x.not_(v("DrawBlock"))))
    c, jodi = _jodi_cast(x, v("Carrier"))
    boff = x.br(v("DrawBlock"))
    g.chain("entry", bon); g.chain(bon + ":then", bme)
    g.chain(bme + ":then", x.do(E_ACTOR, "EnableInput", self=x.me(), PlayerController=_pc(x)), x.setv("DrawBlock", True), c,
            x.setv("Fire Button Holding", False, cls=P_JODI, obj=jodi))
    g.chain(bon + ":else", boff); g.chain(boff + ":then", x.do(E_ACTOR, "DisableInput", self=x.me(), PlayerController=_pc(x)), x.setv("DrawBlock", False))
    return fn("Draw Block", [param("On", "bool")], graph=g)


def f_start_pick():
    """CMD_PICK or a step-off with J held: the Carrier on the ground picks this lying board up: A_DS_Pick in DefaultSlot, she stands
    still; Carry Tick flies the board into her hand and follows the table."""
    g = G(); x = X(g, "sp5"); v = x.var
    ok = x.and_(_cvalid(x), x.not_(v("Mounted")), x.call(E_NAVMOVE, "IsMovingOnGround", self=_cmc(x, v("Carrier"))))
    b = x.br(ok); pl = _play(x, names.ANIM_PICK, POSE_SLOT, 1, 0.15, CARRY_IN)
    g.chain("entry", b)
    g.chain(b + ":then", x.setv("StartLoc", x.loc()), x.setv("StartRot", x.call(E_ACTOR, "K2_GetActorRotation", self=x.me())),
            x.setv("CarryPh", CARRY_PICK), x.setv("Racked", False), x.setv("CarryT", 0.0), x.setv("Speed", 0.0), x.setv("Resting", True), x.setv("Airborne", False),
            x.setv("Hold", R.HOLD_NONE), x.setv("Grind", R.NO_GRIND), x.do_self("Hold Still"), x.do_self("Draw Block", On="true"),
            x.do_self("Holster", Who=v("Carrier")), pl, x.setv("CarryMont", "@%s.ReturnValue" % pl), x.setv("Picks", x.addi(v("Picks"), 1)))
    g.chain(b + ":else", x.setv("Carrier", "None"))
    return fn("Start Pick", graph=g)


def f_start_drop():
    """CMD_DROP: off her back, A_DS_Drop in DefaultSlot, she stands still; Carry Tick follows the table and lets go at REL_T."""
    g = G(); x = X(g, "sd5"); v = x.var
    b = x.br(x.and_(_cvalid(x), x.call(E_NAVMOVE, "IsMovingOnGround", self=_cmc(x, v("Carrier")))))
    pl = _play(x, names.ANIM_DROP, POSE_SLOT, 1, 0.15, 0.2)
    g.chain("entry", b)
    g.chain(b + ":then", x.do(E_ACTOR, "K2_DetachFromActor", self=x.me(), LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld"),
            x.do_self("Pose Off"), x.setv("CarryPh", CARRY_DROP), x.setv("CarryT", 0.0), x.do_self("Hold Still"), pl,
            x.setv("CarryMont", "@%s.ReturnValue" % pl))
    return fn("Start Drop", graph=g)


def f_pose_off():
    """The carry pose out (only ours)."""
    g = G(); x = X(g, "po"); v = x.var
    b = x.br(x.and_(_cvalid(x), x.call(K_SYS, "IsValid", Object=v("CarryPose"))))
    g.chain("entry", b); g.chain(b + ":then", x.do(E_ANIMI, "Montage_Stop", self=_canim(x), InBlendOutTime=num(CARRY_STOP), Montage=v("CarryPose")),
                                 x.setv("CarryPose", "None"))
    return fn("Pose Off", graph=g)


def f_carry_off():
    """No carrying any more (stowed, gone, EndPlay): our montages out, her input back, detached."""
    g = G(); x = X(g, "co"); v = x.var
    b = x.br(x.gti(v("CarryPh"), CARRY_NONE))
    bm = x.br(x.and_(_cvalid(x), x.call(K_SYS, "IsValid", Object=v("CarryMont"))))
    g.chain("entry", x.do_self("Draw Block", On="false"), b)
    g.chain(b + ":then", x.do_self("Pose Off"), bm)          # play test 3: the weapon comes back in Weapon Back Check / EndPlay
    g.chain(bm + ":then", x.do(E_ANIMI, "Montage_Stop", self=_canim(x), InBlendOutTime=num(CARRY_STOP), Montage=v("CarryMont")), x.setv("CarryMont", "None"),
            x.do_self("Free Still"))
    g.chain(bm + ":else", x.do_self("Free Still"))
    g.chain(b + ":else", x.do_self("Free Still"))
    return fn("Carry Off", graph=g)


def f_lay_down():
    """She lost it (interrupted, gone): the board falls from where it is as a lying board (the air step and the landing of Idle Tick)."""
    g = G(); x = X(g, "ld"); v = x.var
    g.chain("entry", x.do(E_ACTOR, "K2_DetachFromActor", self=x.me(), LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld"),
            x.do_self("Carry Off"), x.setv("CarryPh", CARRY_NONE), x.setv("Carrier", "None"),
            x.setv("Up", x.call(E_ACTOR, "GetActorUpVector", self=x.me())), x.setv("Fwd", x.call(E_ACTOR, "GetActorForwardVector", self=x.me())),
            *_take_off(x, x.vec(0.0, 0.0, 0.0), False), x.setv("Speed", 0.0), x.setv("Resting", False), x.setv("Trick", 0), x.setv("TrickQ", 0),
            x.setv("Vert", False))
    return fn("Lay Down", graph=g)


def f_release():
    """The drop's end (REL_T): the board onto the ground under its place (a line REL_TRACE up and down), level on it, its heading its
    nose laid onto the ground; then she gets on (Rider = Carrier, CMD_MOUNT) - not a follower who is to fight (Fight, 2026-12-15): the
    board stays lying beside her. No ground: it falls (Lay Down)."""
    g = G(); x = X(g, "rl"); v = x.var
    at = lambda: x.loc()
    tr, ok, hr = x.trace(x.up(at(), C.REL_TRACE), x.up(at(), -C.REL_TRACE), ignore=v("Carrier")); hb = x.hit(hr)
    n = "@%s.ImpactNormal" % hb
    b = x.br(ok)
    fwd = _k(x, "DS_Along", Fwd=x.call(E_ACTOR, "GetActorForwardVector", self=x.me()), N=n)
    bf = x.br(v("Fight"))
    g.chain("entry", tr, b)
    g.chain(b + ":then", x.setv("Up", n), x.setv("Fwd", fwd), x.do_self("Place", Loc=x.up("@%s.ImpactPoint" % hb, ST.SPAWN_LIFT)),
            x.setv("Speed", 0.0), x.setv("Airborne", False), x.setv("Resting", False), x.do_self("Draw Block", On="false"),
            x.setv("CarryPh", CARRY_NONE), x.do_self("Free Still"), bf)
    g.chain(bf + ":then", x.setv("Carrier", "None"))                    # 2026-12-15: a follower about to fight leaves it lying beside her
    g.chain(bf + ":else", x.setv("Rider", v("Carrier")), x.setv("Carrier", "None"), x.setv("Cmd", CMD_MOUNT))
    g.chain(b + ":else", x.do_self("Lay Down"))
    return fn("Release", graph=g)


def f_carry_tuck():
    """2026-12-19 (play test: carried, the board's top end hid her right forearm; it should lie under the arm, the arm wedging it):
    once, as the board goes onto her back, it is turned about its nose end (the low end, behind her left thigh, stays) so its tail end
    (at her right hand) moves carry.TUCK_CM along her facing, in under the forearm. Its grip side's direction is kept as near as the
    turn allows (MakeRotFromXZ)."""
    g = G(); x = X(g, "tk")
    tf = lambda: x.call(E_ACTOR, "GetTransform", self=x.me())
    nose = x.m("TransformLocation", T=tf(), Location=x.vec(*C.NOSE_END))
    tail = x.m("TransformLocation", T=tf(), Location=x.vec(*C.TAIL_END))
    fwd = x.call(E_ACTOR, "GetActorForwardVector", self=x.var("Carrier"))
    tail2 = x.vadd(tail, x.vmul(fwd, C.TUCK_CM))
    rot = x.m("MakeRotFromXZ", X=x.vsub(nose, tail2), Z=x.call(E_ACTOR, "GetActorUpVector", self=x.me()))
    org = x.vsub(nose, x.m("GreaterGreater_VectorRotator", A=x.vec(*C.NOSE_END), B=rot))
    put = x.do(E_ACTOR, "K2_SetActorLocationAndRotation", self=x.me(), NewLocation=org, NewRotation=rot, bSweep="false", bTeleport="true")
    bv = x.br(_cvalid(x))
    g.chain("entry", bv); g.chain(bv + ":then", put)
    return fn("Carry Tuck", graph=g)


def f_carry_tick():
    """CarryPh > 0 instead of riding or lying. Pick: the board flies from where it lay into her hand (DS_PickAlpha, until GRAB_T) and then
    follows the table (DS_PickLoc / DS_PickRot on her mesh); the carry pose starts CARRY_IN before the end; at PICK_T it hangs on
    CARRY_SOCKET (keeping its world place). Carried: the pose plays while nothing of the game wants her (another montage, an action
    or a use the game is about to play: then ours steps aside), her weapon stays away. Drop: the table DS_DropLoc / DS_DropRot, at REL_T
    Release. A pick or drop montage that stopped early (knock-down ...) or a carrier gone: Lay Down."""
    g = G(); x = X(g, "ct"); v = x.var; dt = "@entry.DT"
    bv = x.br(_cvalid(x))
    s_t = x.setv("CarryT", x.add(v("CarryT"), dt))
    bph = x.br(x.eqi(v("CarryPh"), CARRY_PICK)); bdr = x.br(x.eqi(v("CarryPh"), CARRY_DROP))
    lost = lambda: x.and_(x.gt(v("CarryT"), CARRY_GRACE), x.not_(x.and_(x.call(K_SYS, "IsValid", Object=v("CarryMont")),
                                                                       x.call(E_ANIMI, "Montage_IsPlaying", self=_canim(x), Montage=v("CarryMont")))))
    # pick
    bpl = x.br(x.and_(lost(), x.lt(v("CarryT"), C.PICK_T - CARRY_IN)))
    loc, rot = _table(x, _k(x, "DS_PickLoc", T=v("CarryT")), _k(x, "DS_PickRot", T=v("CarryT")))
    a = lambda: _k(x, "DS_PickAlpha", T=v("CarryT"))
    put = x.do(E_ACTOR, "K2_SetActorLocationAndRotation", self=x.me(), NewLocation=x.m("VLerp", A=v("StartLoc"), B=loc, Alpha=a()),
               NewRotation=x.m("RLerp", A=v("StartRot"), B=rot, Alpha=a(), bShortestPath="true"), bSweep="false", bTeleport="true")
    bin_ = x.br(x.and_(x.ge(v("CarryT"), C.PICK_T - CARRY_IN), x.not_(x.call(K_SYS, "IsValid", Object=v("CarryPose")))))
    pose = _play(x, names.ANIM_CARRY, C.CARRY_SLOT, POSE_LOOPS, CARRY_IN, CARRY_STOP)
    bend = x.br(x.ge(v("CarryT"), C.PICK_T))
    attach = x.do(E_ACTOR, "K2_AttachToComponent", self=x.me(), Parent=_cmesh(x), SocketName=C.CARRY_SOCKET, LocationRule="KeepWorld",
                  RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies="false")
    g.chain("entry", bv); g.chain(bv + ":then", s_t, x.do_self("Holster", Who=v("Carrier")), bph); g.chain(bv + ":else", x.do_self("Lay Down"))
    g.chain(bph + ":then", bpl); g.chain(bpl + ":then", x.do_self("Lay Down"))
    g.chain(bpl + ":else", put, bin_)
    g.chain(bin_ + ":then", pose, x.setv("CarryPose", "@%s.ReturnValue" % pose), bend); g.chain(bin_ + ":else", bend)

    g.chain(bend + ":then", x.do_self("Carry Tuck"), attach, x.setv("CarryPh", CARRY_ON), x.setv("CarryMont", "None"), x.do_self("Free Still"))
    # drop
    g.chain(bph + ":else", bdr)
    bdl = x.br(x.and_(lost(), x.lt(v("CarryT"), C.REL_T)))
    dloc, drot = _table(x, _k(x, "DS_DropLoc", T=v("CarryT")), _k(x, "DS_DropRot", T=v("CarryT")))
    dput = x.do(E_ACTOR, "K2_SetActorLocationAndRotation", self=x.me(), NewLocation=dloc, NewRotation=drot, bSweep="false", bTeleport="true")
    brel = x.br(x.ge(v("CarryT"), C.REL_T))
    g.chain(bdr + ":then", bdl); g.chain(bdl + ":then", x.do_self("Lay Down")); g.chain(bdl + ":else", dput, brel)
    g.chain(brel + ":then", x.do_self("Release"))
    # carried
    c, jodi = _jodi_cast(x, v("Carrier"))
    wants = x.or_(x.m("NotEqual_NameName", A=x.var("Action Animation Name Next", cls=P_JODI, obj=jodi), B="None"),
                  x.m("NotEqual_NameName", A=x.var("Action Animation Name Current", cls=P_JODI, obj=jodi), B="None"),
                  x.var("Wanna Use Focused Item", cls=P_JODI, obj=jodi))
    ours = lambda: x.and_(x.call(K_SYS, "IsValid", Object=v("CarryPose")), x.call(E_ANIMI, "Montage_IsPlaying", self=_canim(x), Montage=v("CarryPose")))
    s_w = x.setv("GameWants", wants)
    bstep = x.br(x.and_(v("GameWants"), ours()))
    bplay = x.br(x.and_(x.not_(v("GameWants")), x.not_(ours()), x.not_(x.call(E_ANIMI, "IsAnyMontagePlaying", self=_canim(x)))))
    pose2 = _play(x, names.ANIM_CARRY, C.CARRY_SLOT, POSE_LOOPS, CARRY_STOP, CARRY_STOP)
    g.chain(bdr + ":else", c)
    g.chain(c, s_w, bstep)
    g.chain(c + ":CastFailed", x.setv("GameWants", False), bstep)      # stage 6: a follower carries it (no Jodi: nothing of hers to step aside for)
    g.chain(bstep + ":then", x.do_self("Pose Off"))
    g.chain(bstep + ":else", bplay); g.chain(bplay + ":then", pose2, x.setv("CarryPose", "@%s.ReturnValue" % pose2))
    return fn("Carry Tick", [param("DT", "float")], graph=g)


STAGE5_FUNCS = [f_fall_tilt_start, f_fall_tilt_tick, f_fall_tilt_off, f_carry_tuck, f_hold_still, f_free_still, f_holster, f_give_weapon_back, f_weapon_back_check, f_draw_block, f_start_pick, f_start_drop, f_pose_off, f_carry_off, f_lay_down, f_release, f_carry_tick]



def event_graph():
    g = G(); x = X(g, "eg"); v = x.var
    g.event("bp", E_ACTOR, "ReceiveBeginPlay")
    g.chain("bp", x.setv("Up", x.vec(0.0, 0.0, 1.0)), x.setv("Fwd", x.call(E_ACTOR, "GetActorForwardVector", self=x.me())))
    g.event("tk", E_ACTOR, "ReceiveTick")
    dt = x.fmin("@tk.DeltaSeconds", R.DT_MAX)
    bm = x.br(v("Mounted"))
    dg = x.do_self("Diag Tick", DT=dt)
    bl = x.br(v("LookDirty"))                                    # stage 2: a look from the caller
    bc = x.br(x.gti(v("CarryPh"), CARRY_NONE))                  # stage 5: picked up, carried or dropped
    bes = x.br(v("Escort"))                                     # stage 6: a follower's board (AltUI's BPI_AltUIVehicle)
    g.chain("tk", bl); g.chain(bl + ":then", x.do_self("Apply Look"), x.do_self("Do Command"), bes); g.chain(bl + ":else", x.do_self("Do Command"), bes)
    g.chain(bes + ":then", x.do_self("Escort Step", DT=dt), bc); g.chain(bes + ":else", bc)
    g.chain(bc + ":then", x.do_self("Carry Tick", DT=dt), dg); g.chain(bc + ":else", bm)
    g.chain(bm + ":then", x.do_self("Rider Tick", DT=dt), dg)
    # vehicle spots (2026-12-15): a board hanging in a map's rack (Racked) stays where the spot put it, no physics, until picked
    brk = x.br(v("Racked"))
    g.chain(bm + ":else", brk); g.chain(brk + ":then", dg); g.chain(brk + ":else", x.do_self("Idle Tick", DT=dt), dg)
    g.chain(dg, x.do_self("Sound Step", DT=dt), x.do_self("Weapon Back Check"), x.do_self("Rag Tick", DT=dt), x.do_self("Fall Tilt Tick", DT=dt))   # stage 7: loops and one-shots; play test 3: the weapon
    g.custom("hfo", HARD_OVER); g.chain("hfo", x.do_self("End Hold"))
    g.event("ep", E_ACTOR, "ReceiveEndPlay")                     # level change / Vanish: she must not stay attached or without input
    g.chain("ep", x.do_self("Fall Tilt Off"), x.do_self("Unseat"), x.do_self("Free Game Dot"), x.do_self("Rag Off"), x.do_self("Carry Off"), x.do_self("Give Weapon Back"), x.do_self("End Hold"), x.do_self("Diag Off"),
            x.do_self("Bal Off"))
    ds_bp_escort.events(g)                                       # stage 6: Follow, Disembark, Board, Dismiss
    # play test 2: while Draw Block has the board's input on (Jodi carries it), these keys never reach the game. Pressed and Released
    # both bound: an unbound Pressed is not taken (AltUI's BP_HeightInput)
    for i, key in enumerate(DRAW_KEYS):
        k = "dk%d" % i; g.key(k, key)
        g.chain(k + ":Pressed", x.setv("Swallowed", True)); g.chain(k + ":Released", x.setv("Swallowed", False))
    return g


def augments():
    """What the kit's stubs of the game's classes lack for Helm (names and types as in the game, as an earlier vehicle mod adds them)."""
    return [blueprint(P_PC, mode="augment", variables=[var("Input Look Values", "struct:/Script/CoreUObject.Vector")]),
            blueprint(P_JODI, mode="augment", variables=[var("View Sensitivity", "float"), var("Input Enabled", "bool")],
                      functions=[fn("Set Input Control Enabled", [param("control", "bool")])]),       # stage 3: the game's input switch
            # her shoes for the held pose (modtools internal design notes): ratio 0..1, sole lift in cm
            blueprint(P_CPB, mode="augment", variables=[var("Heels Height Ratio", "float"), var("Heel Height", "float"),
                                                         # stage 5: what the game focuses (E is the game's then), her weapon (stowed while carrying)
                                                         var("Focus Item Component", "object:" + P_ITEMCOMP_C), var("in hand weapon", "object:" + P_WEAPON_C)]),
            # stage 5: the game wants an action or a use (the carry pose steps aside, as AltUI's poses and JodisFlight do); weapon away
            # (the kit's Jodi stub has them from AltUI's build; an augment skips what exists; never on Character_Player_Base: a child's
            # variable of the same name would not compile)
            blueprint(P_JODI, mode="augment", variables=[var("Wanna Use Focused Item", "bool"), var("Action Animation Name Next", "name"),
                                                          var("Action Animation Name Current", "name"), var("Fire Button Holding", "bool")],
                      functions=[fn("Holster Weapon", [param("immediately", "bool")])]),
            # play test 2: the weapon of any carrier (Jodi or a follower; names and types as in the game, an earlier map's swim_bp.py)
            blueprint(P_CPB, mode="augment", variables=[var("Wanna Equip", "bool")],
                      functions=[fn("Equip This Weapon", [param("weapon", "object:" + P_WEAPON_C)])]),
            blueprint(P_CNPC, mode="augment", functions=[fn("Ani Notify Grab Weapon", [param("equip", "bool")])]),
            # 2026-12-15: a follower down (Pilot Check): the game's ragdoll test and her health
            blueprint(P_CB, mode="augment", variables=[var("Health", "float")], functions=[fn("Is Ragdoll ?", outputs=[param("yes", "bool")], pure=True)]),
            # 0.2.0 Falls hurt Jodi / Ragdoll on hard falls (Character_Base declares them in the game; Play Montage stays on
            # Character_Player_Base, where AltUI's kit stub has it: never the same name on parent and child)
            blueprint(P_CB, mode="augment", variables=[var("Health Max", "float")],
                      functions=[fn("Got Hurt", [param("damage", "float"), param("murderer", "object:" + P_CB), param("force ragdoll", "bool"),
                                                 param("headshot", "bool")], [param("dead", "bool")]),
                                 fn("Change Ragdoll State", [param("enabled", "bool")]), fn("Update Actor Location for Ragdoll"),
                                 fn("Get Section for Getup Montage", outputs=[param("ReturnValue", "name")], pure=True),
                                 fn("Can I Stand", outputs=[param("yes", "bool")]),
                                 fn("Change Nomontage Time", [param("time", "float")])]),   # 2026-12-19: as her Play Montage does
            blueprint(P_CPB, mode="augment", functions=[fn("Play Montage", [param("AnimMontage", "object:" + E + "AnimMontage"),
                                                                            param("StartSectionName", "name")], [param("duration", "float")])]),
            # 2026-12-18 the game's crosshair (PlayingHud before the game state, whose UserInterface it types)
            blueprint(P_HUD, mode="augment", variables=[var(GAME_DOT, "object:" + E_IMAGE)]),
            blueprint(P_GS2, mode="augment", variables=[var("Allow Scars", "bool"), var("UserInterface", "object:" + P_HUD)])]


def board_bp():
    comps = [
        component("Root", E + "SceneComponent", Mobility="Movable"),
        component("Deck", E + "StaticMeshComponent", "Root", StaticMesh=names.obj(names.MESH_BOARD), Mobility="Movable", BodyInstance=NOCOL,
                  bCanEverAffectNavigation=False),
        # her mesh faces +Y like the game's figures: Yaw 0 keeps it towards the board's right side (regular stance)
        component("Seat", E + "SceneComponent", "Root", Mobility="Movable", RelativeLocation=_loc(B.SEAT)),
        component("Arm", E + "SpringArmComponent", "Root", Mobility="Movable", RelativeLocation=_loc(B.ARM_PIVOT),
                  TargetArmLength=repr(B.ARM_LEN * 100.0), bDoCollisionTest=True, ProbeSize="12.0", bEnableCameraLag=True, CameraLagSpeed="10.0",
                  bAbsoluteRotation=True),
        component("Cam", E + "CameraComponent", "Arm", Mobility="Movable", FieldOfView="90.0"),
    ] + ds_bp_sound.components(component)          # stage 7: the loops' AudioComponents
    vs = [var("Rider", "object:" + E_CHAR), var("Cmd", "int", default=str(CMD_NONE)), var("DiagOn", "bool"), var("Mounted", "bool"),
          var("SavedYaw", "bool"), var("Up", VEC), var("Fwd", VEC), var("Vel", VEC), var("Along", VEC), var("LipN", VEC), var("SumN", VEC), var("SumP", VEC),
          var("Speed", "float", default="0.0"), var("InThr", "float", default="0.0"), var("InBrk", "float", default="0.0"),
          var("InSteer", "float", default="0.0"), var("Hits", "int", default="0"), var("Airborne", "bool"), var("Vert", "bool"),
          var("LaunchZ", "float", default="0.0"), var("PeakZ", "float", default="0.0"), var("AirMax", "float", default="0.0"),
          var("MaxSpeed", "float", default="0.0"), var("BadLand", "int", default="0"), var("Walls", "int", default="0"),
          var("LastDT", "float", default="0.0"), var("DiagLeft", "float", default="0.0"), var("DiagShown", "bool"),
          var("DiagHud", "object:" + names.DIAG_CLASS),
          # stage 1
          var("Phase", "int", default=str(PH_IDLE)), var("Clip", "int", default="0"), var("ClipStart", "int", default="0"),
          var("ClipFrames", "int", default=str(P.clip_frames(CLIP_NAMES[0]))), var("ClipPhase", "float", default="0.5"),
          var("PushOn", "bool"), var("PushT", "float", default="0.0"), var("LeanNow", "float", default="0.0"),
          var("LookIdle", "float", default="0.0"), var("Crash", "int", default="0"), var("RagPelS", "float", default="0.0"), var("LastCrash", "int", default="0"),
          var("CrashV", VEC), var("LaunchV", VEC), var("Resting", "bool"), var("HardHold", "bool"),
          var("HeelRatio", "float", default="1.0"), var("HeelLift", "float", default="0.0"), var("Pose", "object:" + E + "AnimMontage"),
          # stage 2: the look, set by the caller (Sync Looks / Dress); LookFig / LookRev = whose look and which revision it shows
          var("LookTex", "object:" + E + "Texture2D"), var("LookFitA", VEC), var("LookFitB", VEC),
          var("LookGrip", "struct:/Script/CoreUObject.LinearColor", default="(R=%r,G=%r,B=%r,A=1.0)" % tuple(names.GRIP_DEFAULT)),
          var("LookFig", "string", default=LOOK_FIG_NONE), var("LookRev", "int", default="-1"), var("LookDirty", "bool"),
          var("MatDeck", "object:" + E_MID), var("MatGrip", "object:" + E_MID),
          # stage 3: pop, tricks, spin, landing, crouch, the clip the montage plays
          var("Charge", "float", default="0.0"), var("PopCharge", "float", default="0.0"), var("PopNow", "bool"), var("Popped", "bool"),
          var("PopT", "float", default=num(R.POP_T)), var("AirT", "float", default="0.0"), var("LastAir", "float", default="0.0"),
          var("Trick", "int", default="0"), var("TrickT", "float", default="0.0"), var("TrickQ", "int", default="0"),
          var("TrickFresh", "bool"), var("ChristFresh", "bool"), var("QWas", "bool"), var("LastTrick", "int", default="0"), var("Tricks", "int", default="0"), var("GrabHeld", "bool"),
          var("InSpin", "float", default="0.0"), var("SpinLock", "bool"), var("DeckFlip", "bool"), var("LandKind", "int", default="0"),
          var("LandT", "float", default="0.0"), var("SpaceWas", "bool"), var("LmbWas", "bool"), var("CrouchLv", "int", default="0"),
          var("PoseStart", "int", default="-1"),
          # stage 4: grinds, manuals, balance
          var("Grind", "int", default="0"), var("GrindE", VEC), var("GrindH", VEC), var("GrindI", VEC), var("GrindC", VEC), var("FollowC", VEC),
          var("GrindThin", "bool"), var("GrindSign", "float", default="1.0"), var("Hold", "int", default="0"), var("Bal", "float", default="0.0"),
          var("BalT", "float", default="0.0"), var("GrindDist", "float", default="0.0"), var("LastGrindT", "float", default="0.0"),
          var("LastGrindD", "float", default="0.0"), var("LastGrind", "int", default="0"), var("Leave", "int", default="0"),
          var("Grinds", "int", default="0"), var("Manuals", "int", default="0"), var("EdgesFound", "int", default="0"),
          var("RmbWas", "bool"), var("GrindNow", "bool"), var("GrindArm", "bool"), var("GrindLock", "bool"), var("ManKind", "int", default="1"),
          var("EdgeFound", "bool"), var("EdgeI", VEC), var("EdgeN", VEC), var("EdgeH", VEC), var("EdgeNT", VEC), var("EdgeE", VEC),
          var("EdgeThin", "bool"), var("BestD", "float", default="0.0"), var("ProbeAx", VEC), var("ProbeC", VEC), var("ProbeAt", VEC),
          var("ProbeH", VEC), var("ProbeE", VEC), var("BalHud", "object:" + names.BALANCE_CLASS), var("BalShown", "bool"),
          # stage 5: carrying (set by the caller: Carrier, Cmd)
          var("Carrier", "object:" + E_CHAR), var("CarryPh", "int", default=str(CARRY_NONE)), var("CarryT", "float", default="0.0"), var("FallT", "float", default="-1.0"), var("FallRel0", ROT), var("FallWho", "object:" + E_CHAR),
          var("CarryMont", "object:" + E + "AnimMontage"), var("CarryPose", "object:" + E + "AnimMontage"), var("CarryIgn", "bool"),
          var("PickAfter", "bool"), var("StartLoc", VEC), var("StartRot", ROT), var("GameWants", "bool"),
          var("Picks", "int", default="0"),
          # play test 2: each axle's wheel normals, how the last flight met a surface, grind corners taken
          var("StowedWeapon", "object:" + P_WEAPON_C), var("StowedBy", "object:" + E_CHAR), var("DrawBlock", "bool"), var("Swallowed", "bool"),
          var("InPitch", "float", default="0.0"), var("InRoll", "float", default="0.0"), var("TiltF", VEC),
          var("SumF", VEC), var("SumB", VEC), var("LieKind", "int", default=str(R.LIE_WHEELS)), var("Corners", "int", default="0"),
          # vehicle spots (2026-12-15, set by the caller's Spot Board / Dress Spot): hangs in a rack; keeps the spot's look; never sent away
          var("Racked", "bool"), var("LookFixed", "bool"), var("FromSpot", "bool"),
          # 0.2.0: her keys and riding options, set by the caller (Poll Keys, every tick); the defaults are 0.1.0's behaviour.
          # RagdollOn: Play Fall / Start Ragdoll; HurtOn, TearOn: Fall Hurt; KeyChrist: Read Input
          *[var(k, ST.KEY, default=d) for k, _, d in UI.KEY_FIELDS],
          var("TurnMul", "float", default="1.0"), var("TopSpeed", "float", default=repr(R.PUSH_TOP)), var("CanFall", "bool", default="true"), var("RagdollOn", "bool", default="false"),
          var("HurtOn", "bool", default="false"), var("TearOn", "bool", default="false"),
          # 2026-12-18: the camera (Helm): CamFollowOn = "Camera follows the board"; CamZoom = the arm length factor (mouse wheel, Cam Zoom
          # in the caller)
          var("CamFollowOn", "bool", default="true"), var("HideDotOn", "bool", default="true"), var("DotHidden", "bool"),
          var("DotOpacity", "float", default="1.0"), var("CamZoom", "float", default=num(ST.CAM_ZOOM_DEFAULT)),
          # 0.2.0 tasks 5 + 6: the game's Allow Scars before Got Hurt; the ragdoll's phase, time, get-up length and section
          var("ScarsWas", "bool"), var("RagPh", "int", default=str(RAG_NONE)), var("RagT", "float", default="0.0"),
          var("RagUpT", "float", default="0.0"), var("RagSec", "name"), var("RagInputOff", "bool"),
          # 0.2.0 task 7b: the trick stamp: this jump's tricks (bits) and spin (deg), whether it landed cleanly; for the caller the last
          # stamp's code and a counter it watches
          var("StampMask", "int", default="0"), var("StampSpin", "float", default="0.0"), var("StampOk", "bool"),
          var("StampPitch", "float", default="0.0"),       # 0.2.0: the pitch air control turned this jump (+ nose down): Frontflip / Backflip
          var("StampWords", "int", default="0"), var("StampSeq", "int", default="0")] + ds_bp_escort.variables() + ds_bp_sound.variables()
    fns = [f_mount(), f_unseat(), f_put_clear(), f_vanish(), f_start_mount(), f_do_command(), f_step_off(), f_throw_off(), f_read_input(), f_clear_input(),
           f_wheel_traces(), f_place(), f_ride_tick(), f_clip_step(), f_rider_tick(), f_idle_tick(), f_helm(), f_hold_pose(), f_drop_pose(),
           f_play_fall(), f_end_hold(), f_diag_text(), f_diag_tick(), f_diag_off(), f_apply_look(), f_reset_tricks(), f_deck_pose(),
           f_game_input(), f_hold_game_input(), f_find_edge(), f_snap(), f_leave_grind(), f_grind_step(), f_start_manual(), f_manual_step(),
           f_press_grind(), f_air_grind(), f_balance_hud(), f_bal_off(), f_corner_snap(), f_hold_input(), f_fall_hurt(), f_start_ragdoll(),
           f_rag_tick(), f_rag_get_up(), f_rag_done(), f_rag_off(), f_stamp_it(), f_hold_game_dot(), f_free_game_dot()] + [f() for f in STAGE5_FUNCS] \
        + ds_bp_ride.functions() + ds_bp_pose.functions() + ds_bp_carry.functions("board") + ds_bp_escort.functions() + ds_bp_sound.functions() \
        + ds_bp_stamp.functions("board")
    return blueprint(names.BOARD, E_ACTOR, event_graph=event_graph(), defaults={"bCanBeDamaged": False}, components=comps,
                     functions=fns, variables=vs, interfaces=[vh.BPI])
