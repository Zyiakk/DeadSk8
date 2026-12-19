"""The riding kernel's pure functions as pure Blueprint functions DS_* of BP_DS_Board: one graph per entry of ride.BP_FUNCS, the
same formula as the reference, constants read from scripts/deadsk8/ride.py by name (no second number here). Engine nodes where
they are the reference's formula (FInterpTo_Constant, VInterpTo, RotateAngleAxis, Normal, MapRangeClamped); branches as Select
nodes, which evaluate both sides. scripts/test_ride_kit.py calls every one of them in the kit with ride.kit_cases()."""
import math
from bpdsl import G, fn, param
from ds_expr import X, VEC, num
from deadsk8 import ride as R

TYPES = {"float": "float", "bool": "bool", "int": "int", "vector": VEC}


def speed(x, s, thr, brk, fz, dt, top):
    push = x.sel(x.gt(thr, 0.5), x.sel(x.lt(s, x.fmin(R.CRUISE, top)), R.PUSH_ACC, x.sel(x.lt(s, top), R.PUSH_SLOW, 0.0)), 0.0)
    s1 = x.add(s, x.mul(x.add(x.mul(fz, -R.G), push), dt))
    return x.m("FInterpTo_Constant", Current=s1, Target="0.0", DeltaTime=dt, InterpSpeed=x.add(R.ROLL_DEC, x.mul(brk, R.BRAKE_DEC)))


def turn_rate(x, s, steer):
    return x.mul(x.mul(steer, R.TURN_MAX), x.maprc(x.abs_(s), 0.0, R.TURN_FADE, 1.0, R.TURN_MIN))


def heading(x, fwd, up, deg):
    r = x.m("RotateAngleAxis", InVect=fwd, AngleDeg=deg, Axis=up)
    return x.normal(x.vsub(r, x.vmul(up, x.dot(r, up))))


def align(x, up, n, dt): return x.normal(x.m("VInterpTo", Current=up, Target=n, DeltaTime=dt, InterpSpeed=num(R.ALIGN_RATE)))


def air(x, vel, dt): return x.vadd(vel, x.vec(0.0, 0.0, x.mul(dt, -R.G)))


def vert_lock(x, vel, lip): return x.vadd(x.vsub(vel, x.vmul(lip, x.dot(vel, lip))), x.vmul(lip, R.VERT_OUT))


def vert_turn(x, vel, lip, nl):
    vx, vy, vz = x.brk(vel); ax, ay, _ = x.brk(lip); bx, by, _ = x.brk(nl)
    c = x.add(x.mul(ax, bx), x.mul(ay, by)); s = x.sub(x.mul(ax, by), x.mul(ay, bx))
    return x.vec(x.sub(x.mul(c, vx), x.mul(s, vy)), x.add(x.mul(s, vx), x.mul(c, vy)), vz)


def is_vert(x, up):
    _, _, z = x.brk(up); return x.lt(z, R.VERT_UP)


def lip_n(x, up):
    ux, uy, _ = x.brk(up); return x.normal(x.vec(ux, uy, 0.0))


def along(x, fwd, n): return x.normal(x.vsub(fwd, x.vmul(n, x.dot(fwd, n))))


def land_ok(x, up, n): return x.ge(x.dot(up, n), math.cos(math.radians(R.LAND_MAX)))


def land_fwd(x, fwd, up, n):
    p = x.vsub(fwd, x.vmul(n, x.dot(fwd, n)))
    q = x.vsub(up, x.vmul(n, x.dot(up, n)))
    return x.normal(x.vsel(x.gt(x.m("VSize", A=p), 0.1), p, q))


def crash_kind(x, s):
    return x.seli(x.lt(x.abs_(s), R.WALL_FALL), 0, x.seli(x.ge(x.abs_(s), R.HARD_FALL), 2, 1))


def crash_vel(x, vel): return x.vadd(x.vmul(vel, R.CRASH_KEEP), x.vec(0.0, 0.0, R.CRASH_UP))


def throw_lift(x, hit, dz, hh):
    return x.fmax(x.add(hh, R.EXIT_LIFT_CM), x.sel(hit, x.fmin(R.THROW_LIFT, x.sub(dz, hh)), R.THROW_LIFT))


def fall_tilt_w(x, t):
    return x.mul(x.maprc(t, R.FALL_TILT_IN[0], R.FALL_TILT_IN[1], 0.0, 1.0), x.sub(1.0, x.maprc(t, R.FALL_TILT_OUT[0], R.FALL_TILT_OUT[1], 0.0, 1.0)))


def fall_hurt(x, kind, s):
    hard = x.maprc(x.abs_(s), R.HARD_FALL, R.PUSH_TOP, R.FALL_HURT_MIN, R.FALL_HURT_MAX)
    return x.sel(x.eqi(kind, 2), hard, x.sel(x.eqi(kind, 1), R.FALL_HURT_STUMBLE, 0.0))


def rag_try(x, t, ps): return x.or_(x.ge(t, R.RAG_MAX), x.and_(x.ge(t, R.RAG_MIN), x.lt(ps, R.RAG_REST)))


def rag_up(x, t, ps, cs): return x.or_(x.ge(t, R.RAG_MAX), x.and_(rag_try(x, t, ps), cs))


# ---- stage 3
def charge(x, c, held, ground, dt): return x.sel(x.and_(held, ground), x.fmin(x.add(c, dt), R.CHARGE_FULL), 0.0)


def ollie_v(x, c): return x.sqrt(x.mul(2.0 * R.G, x.maprc(c, 0.0, R.CHARGE_FULL, R.OLLIE_MIN, R.OLLIE_MAX)))


def pop_vel(x, along, up, s, c): return x.vadd(x.vmul(along, s), x.vmul(up, ollie_v(x, c)))


def trick_kind(x, w, s, a, d):
    lr = lambda: x.sub(d, a)
    return x.seli(x.lt(lr(), -0.5), R.KICKFLIP, x.seli(x.gt(lr(), 0.5), R.HEELFLIP,
                  x.seli(x.gt(s, 0.5), R.SHOVE_IT, x.seli(x.gt(w, 0.5), R.GRAB, R.KICKFLIP))))


def _is(x, k, *kinds): return x.or_(*[x.eqi(k, kk) for kk in kinds])


def trick_len(x, k):
    return x.sel(_is(x, k, R.KICKFLIP, R.HEELFLIP), R.FLIP_T, x.sel(_is(x, k, R.SHOVE_IT), R.SHOVE_T,
                 x.sel(_is(x, k, R.GRAB), R.GRAB_IN + R.GRAB_OUT, x.sel(_is(x, k, R.CHRIST), R.CHRIST_IN + R.CHRIST_OUT, 0.0))))


def trick_step(x, k, t, held, dt):
    t1 = lambda: x.add(t, dt)
    christ = x.sel(x.and_(_is(x, k, R.CHRIST), held, x.le(t, R.CHRIST_IN)), x.fmin(t1(), R.CHRIST_IN), t1())
    return x.sel(x.and_(_is(x, k, R.GRAB), held, x.le(t, R.GRAB_IN)), x.fmin(t1(), R.GRAB_IN), christ)


def trick_done(x, k, t): return x.ge(t, trick_len(x, k))


def trick_phase(x, k, t):
    return x.m("FClamp", Value=x.div(t, x.fmax(trick_len(x, k), R.KINDA_SMALL_NUMBER)), Min="0.0", Max="1.0")


def _clamp01(x, v): return x.m("FClamp", Value=v, Min="0.0", Max="1.0")


def _ease(x, p):
    q = lambda: _clamp01(x, p)
    return x.mul(x.mul(q(), q()), x.sub(3.0, x.mul(2.0, q())))


def _arc(x, p): return x.m("Sin", A=x.mul(_clamp01(x, p), "3.141592653589793"))


def _christ_in(x, ph): return _clamp01(x, x.sub(1.0, x.abs_(x.sub(x.mul(2.0, ph), 1.0))))


def _christ_lift(x, ph): return _ease(x, x.div(_christ_in(x, ph), R.CHRIST_GRAB))


def _christ_out(x, ph): return _ease(x, x.div(x.sub(_christ_in(x, ph), R.CHRIST_GRAB), 1.0 - R.CHRIST_GRAB))


def _turn(x, k, ph, pt):
    """deck_turn as three floats (roll, pitch, yaw)."""
    q = lambda: _ease(x, x.div(ph, R.CATCH))
    c = lambda: _is(x, k, R.CHRIST); u = lambda: _christ_out(x, ph)
    roll = x.sel(_is(x, k, R.KICKFLIP), x.mul(360.0, q()), x.sel(_is(x, k, R.HEELFLIP), x.mul(-360.0, q()),
                 x.sel(c(), x.mul(R.CHRIST_ROT[0], u()), 0.0)))
    yaw = x.sel(_is(x, k, R.SHOVE_IT), x.mul(R.SHOVE_YAW, q()), x.sel(c(), x.mul(R.CHRIST_ROT[2], u()), 0.0))
    pitch = x.add(x.sel(c(), x.mul(R.CHRIST_ROT[1], x.mul(u(), u())), 0.0), x.mul(R.POP_PITCH, _arc(x, x.div(pt, R.POP_T))))
    return roll, pitch, yaw


def _christ_wrist(x, ph):
    """ride.christ_wrist: the wrist over the toe-side edge rising, then bowed ahead of her out to CHRIST_HOLD."""
    w = R.CHRIST_WRIST; h = R.CHRIST_HOLD
    z0 = lambda: x.add(w[2], x.mul(R.CHRIST_LIFT, _christ_lift(x, ph)))
    u = lambda: _christ_out(x, ph)
    return x.vec(x.add(w[0], x.mul(h[0] - w[0], u())),
                 x.add(x.add(w[1], x.mul(h[1] - w[1], u())), x.mul(R.CHRIST_FWD, _arc(x, u()))),
                 x.add(z0(), x.mul(x.sub(h[2], z0()), u())))


def _lift(x, k, ph):
    a = lambda: _arc(x, x.div(ph, R.CATCH))
    return x.sel(_is(x, k, R.KICKFLIP, R.HEELFLIP), x.mul(R.FLIP_LIFT, a()), x.sel(_is(x, k, R.SHOVE_IT), x.mul(R.SHOVE_LIFT, a()),
                 x.sel(_is(x, k, R.GRAB), x.mul(R.GRAB_LIFT, _arc(x, ph)), 0.0)))


def deck_loc(x, k, ph, pt):
    r, p, y = _turn(x, k, ph, pt)
    rot = lambda: x.m("MakeRotator", Roll=r, Pitch=p, Yaw=y)
    pop = lambda: x.lt(pt, R.POP_T)
    cx, cz = x.sel(pop(), R.POP_PIVOT[0], R.FLIP_PIVOT[0]), x.sel(pop(), R.POP_PIVOT[2], R.FLIP_PIVOT[2])
    rc = x.vadd(x.vmul(x.m("GetForwardVector", InRot=rot()), cx), x.vmul(x.m("GetUpVector", InRot=rot()), cz))
    w = R.CHRIST_WRIST          # 0.2.0, the Christ Air: the model's wrist point on _christ_wrist
    rw = x.vadd(x.vadd(x.vmul(x.m("GetForwardVector", InRot=rot()), w[0]), x.vmul(x.m("GetRightVector", InRot=rot()), w[1])),
                x.vmul(x.m("GetUpVector", InRot=rot()), w[2]))
    return x.vsel(_is(x, k, R.CHRIST), x.vsub(_christ_wrist(x, ph), rw),
                  x.vadd(x.vsub(x.vec(cx, 0.0, cz), rc), x.vec(0.0, 0.0, _lift(x, k, ph))))


def deck_rot(x, k, ph, pt, flipped):
    r, p, y = _turn(x, k, ph, pt)
    s = x.sel(flipped, -1.0, 1.0)
    return x.vec(x.mul(r, s), x.mul(p, s), x.add(y, x.sel(flipped, 180.0, 0.0)))


def spin(x, fwd, up, steer, dt): return heading(x, fwd, up, x.mul(x.mul(steer, R.SPIN_RATE), dt))


def land_yaw_ok(x, fwd, vel, n):
    v = lambda: x.vsub(vel, x.vmul(n, x.dot(vel, n)))
    f = x.normal(x.vsub(fwd, x.vmul(n, x.dot(fwd, n))))
    sv = lambda: x.m("VSize", A=v())
    return x.or_(x.lt(sv(), R.LAND_SLOW), x.ge(x.abs_(x.dot(f, v())), x.mul(math.cos(math.radians(R.LAND_YAW)), sv())))


def hard_land(x, vel, n): return x.ge(x.mul(x.dot(vel, n), -1.0), R.HARD_LAND)


def crouch(x, s, c):
    return x.fmax(x.maprc(x.abs_(s), R.CROUCH_FROM, R.CROUCH_TO, 0.0, R.CROUCH_SPEED), _clamp01(x, x.div(c, R.CHARGE_FULL)))


def crouch_level(x, level, c):
    near = x.m("Clamp", Value=x.m("FFloor", A=x.add(x.div(c, R.CROUCH_STEP), 0.5)), Min="0", Max=str(R.CROUCH_LEVELS - 1))
    keep = x.lt(x.abs_(x.sub(c, x.mul(x.i2f(level), R.CROUCH_STEP))), R.CROUCH_STEP * 0.5 + R.CROUCH_HYST)
    return x.seli(keep, level, near)


# ---- stage 4
def _cross(x, a, b): return x.m("Cross_VectorVector", A=a, B=b)


def _flat(x, v):
    vx, vy, _ = x.brk(v); return x.vec(vx, vy, 0.0)


def _vsize(x, v): return x.m("VSize", A=v)


def _flip_to(x, t, ref):
    """t, or -t when it points away from ref."""
    return x.vsel(x.ge(x.dot(t, ref), 0.0), t, x.vmul(t, -1.0))


def probe_axis(x, fwd, up):
    f = lambda: _flat(x, fwd)
    return x.vsel(x.gt(_vsize(x, f()), 0.3), x.normal(f()), x.normal(_flat(x, up)))


def probe_center(x, pos, travel):
    h = lambda: _flat(x, travel)
    return x.vadd(pos, x.vmul(x.normal(h()), x.fmin(x.mul(_vsize(x, h()), R.PROBE_LEAD), R.PROBE_LEAD_MAX)))


def probe_at(x, i, c, ax):
    half = (R.PROBE_N - 1) / 2.0
    a = x.mul(x.sub(x.i2f(x.m("Divide_IntInt", A=i, B=str(R.PROBE_N))), half), R.PROBE_STEP)
    b = x.mul(x.sub(x.i2f(x.m("Percent_IntInt", A=i, B=str(R.PROBE_N))), half), R.PROBE_STEP)
    axx, axy, _ = x.brk(ax)
    side = x.vec(x.mul(axy, -1.0), axx, 0.0)
    return x.vadd(x.vadd(c, x.vadd(x.vmul(ax, a), x.vmul(side, b))), x.vec(0.0, 0.0, R.PROBE_UP))


def edge_near(x, imp, pos, fall):
    dz = lambda: x.sub(x.brk(imp)[2], x.brk(pos)[2])
    return x.and_(x.le(dz(), R.EDGE_UP), x.ge(dz(), x.mul(x.add(x.fmax(fall, 0.0), R.SNAP_BELOW), -1.0)))


def out_dir(x, n, e, keep):
    ef = lambda: x.normal(_flat(x, e)); nf = lambda: _flat(x, n)
    f = lambda: x.vsub(nf(), x.vmul(ef(), x.dot(nf(), ef())))
    return x.vsel(x.gt(_vsize(x, f()), R.OUT_MIN), x.normal(f()), keep)


def crease(x, imp, ok_a, z_a, ok_b, p_b, n_b, at):
    px, py, pz = x.brk(x.vsel(ok_b, p_b, imp))
    nx, ny, nz = x.brk(x.vsel(ok_b, n_b, x.vec(0.0, 0.0, 1.0)))
    ax, ay, _ = x.brk(at)
    z_top = x.sub(pz, x.div(x.add(x.mul(nx, x.sub(ax, px)), x.mul(ny, x.sub(ay, py))), x.fmax(nz, 0.05)))
    return x.and_(x.ge(nz, R.TOP_MIN_Z), x.or_(x.not_(ok_a), x.ge(x.sub(z_top, z_a), R.EDGE_STEP)))


def edge_dir(x, nt, n, travel):
    c = lambda: _cross(x, nt, n)
    e = x.vsel(x.gt(_vsize(x, c()), 0.2), x.normal(c()), x.normal(_cross(x, n, x.vec(0.0, 0.0, 1.0))))
    return _flip_to(x, e, travel)


def snap_ok(x, e, travel):
    s = lambda: x.dot(e, travel)
    return x.and_(x.ge(s(), R.GRIND_MIN), x.ge(s(), x.mul(R.ALONG_COS, _vsize(x, travel))))


def ahead_at(x, imp, e, h):
    return x.vadd(x.vsub(x.vadd(imp, x.vmul(e, R.EDGE_AHEAD)), x.vmul(h, R.TOP_IN)), x.vec(0.0, 0.0, R.TOP_PROBE))


def goes_on(x, ok, z, imp, e):
    want = x.add(x.brk(imp)[2], x.mul(x.brk(e)[2], R.EDGE_AHEAD))
    return x.and_(ok, x.le(x.abs_(x.sub(z, want)), R.EDGE_STEP))


def grind_up(x, e):
    return x.normal(x.vsub(x.vec(0.0, 0.0, 1.0), x.vmul(e, x.brk(e)[2])))


def grind_kind(x, fwd, e):
    g = lambda: grind_up(x, e)
    f = lambda: x.vsub(fwd, x.vmul(g(), x.dot(fwd, g())))
    ok = x.and_(x.ge(x.abs_(x.dot(f(), e)), x.mul(R.FIFTY_COS, _vsize(x, f()))), x.gt(_vsize(x, f()), 0.0))
    return x.seli(ok, R.FIFTY, R.SLIDE)


def grind_fwd(x, k, fwd, e, up):
    t = x.vsel(x.eqi(k, R.FIFTY), e, x.normal(_cross(x, up, e)))
    return _flip_to(x, t, fwd)


def grind_sign(x, fwd, e): return x.sel(x.lt(x.dot(fwd, e), -R.FAKIE_COS), -1.0, 1.0)


def grind_hold(x, k, thin, fwd, h):
    return x.seli(x.or_(x.nei(k, R.SLIDE), thin), R.HOLD_NONE, x.seli(x.lt(x.dot(fwd, h), 0.0), R.HOLD_SLIDE_NOSE, R.HOLD_SLIDE_TAIL))


def grind_loc(x, imp, up, k, thin):
    sink = x.sel(x.eqi(k, R.SLIDE), R.DECK_BOT_Z, x.sel(thin, R.HANGER_Z, 0.0))
    return x.vsub(imp, x.vmul(up, sink))


def grind_speed(x, s, ez, dt):
    return x.m("FInterpTo_Constant", Current=x.sub(s, x.mul(x.mul(ez, R.G), dt)), Target="0.0", DeltaTime=dt, InterpSpeed=num(R.GRIND_DEC))


def follow_at(x, c, i, h, e, ds):
    q = x.vadd(x.vadd(c, x.vmul(e, ds)), x.vmul(h, x.sub(R.FOLLOW_LAT, x.dot(x.vsub(c, i), h))))
    qx, qy, _ = x.brk(q)
    return x.vec(qx, qy, x.add(x.brk(i)[2], x.mul(x.brk(e)[2], ds)))


def edge_follow(x, e, i0, i1, dt):
    d = lambda: x.vsub(i1, i0)
    t = _flip_to(x, x.normal(d()), e)
    r = x.normal(x.m("VInterpTo", Current=e, Target=t, DeltaTime=dt, InterpSpeed=num(R.EDGE_TURN)))
    return x.vsel(x.lt(_vsize(x, d()), R.EDGE_MOVE), e, r)


def balance(x, b, t, steer, dt, manual):
    d0 = x.sel(manual, R.MAN_DRIFT, R.BAL_DRIFT); gr = x.sel(manual, R.MAN_GROW, R.BAL_GROW)
    drift = x.fmin(x.add(d0, x.mul(gr, x.add(t, x.mul(0.5, dt)))), R.BAL_DRIFT_MAX)
    side = x.sel(x.ge(b, 0.0), 1.0, -1.0)
    return x.add(b, x.mul(x.add(x.mul(side, drift), x.mul(steer, R.BAL_HOLD)), dt))


def manual_kind(x, w): return x.seli(x.gt(w, 0.5), R.HOLD_NOSE, R.HOLD_MANUAL)


def _hold_pitch(x, h):
    return x.sel(x.eqi(h, R.HOLD_MANUAL), R.MANUAL_PITCH, x.sel(x.eqi(h, R.HOLD_NOSE), -R.MANUAL_PITCH,
                 x.sel(x.eqi(h, R.HOLD_SLIDE_NOSE), R.SLIDE_PITCH, x.sel(x.eqi(h, R.HOLD_SLIDE_TAIL), -R.SLIDE_PITCH, 0.0))))


def hold_rot(x, h, flipped):
    return x.vec(0.0, x.mul(_hold_pitch(x, h), x.sel(flipped, -1.0, 1.0)), x.sel(flipped, 180.0, 0.0))


def hold_loc(x, h):
    tx = R._M.TRUCK_X * 100.0
    cx = x.sel(x.eqi(h, R.HOLD_MANUAL), -tx, x.sel(x.eqi(h, R.HOLD_NOSE), tx, 0.0))
    cz = x.sel(_is(x, h, R.HOLD_SLIDE_NOSE, R.HOLD_SLIDE_TAIL), R.DECK_BOT_Z, 0.0)
    rot = lambda: x.m("MakeRotator", Roll="0.0", Pitch=_hold_pitch(x, h), Yaw="0.0")
    rc = x.vadd(x.vmul(x.m("GetForwardVector", InRot=rot()), cx), x.vmul(x.m("GetUpVector", InRot=rot()), cz))
    return x.vsub(x.vec(cx, 0.0, cz), rc)


# ---- stage 6: autopilot
def _cz(x, a, b):
    ax, ay, _ = x.brk(a); bx, by, _ = x.brk(b)
    return x.sub(x.mul(ax, by), x.mul(ay, bx))


def _clampf(x, v, lo, hi): return x.m("FClamp", Value=v, Min=num(lo), Max=num(hi))


def ap_th(x, h, last, now, dt, seen):
    raw = x.vmul(x.vsub(now, last), x.div(1.0, x.fmax(dt, R.KINDA_SMALL_NUMBER)))
    raw2 = x.vmul(raw, x.fmin(1.0, x.div(R.AP_TVEL_MAX, x.fmax(_vsize(x, raw), 1.0))))
    h_now = x.add(x.brk(now)[2], x.div(x.dot(raw2, raw2), 2.0 * R.G))
    sm = x.add(h, x.mul(x.sub(h_now, h), x.fmin(1.0, x.mul(dt, R.AP_H_RATE))))
    return x.sel(seen, sm, x.brk(now)[2])


def ap_ts(x, h, z, vel):
    e = x.m("Sqrt", A=x.fmax(0.0, x.mul(2.0 * R.G, x.sub(h, z))))
    return x.fmax(e, _vsize(x, _flat(x, vel)))


def ap_tvel(x, vel, last, now, dt, seen):
    raw = x.vmul(x.vsub(now, last), x.div(1.0, x.fmax(dt, R.KINDA_SMALL_NUMBER)))
    raw2 = x.vmul(raw, x.fmin(1.0, x.div(R.AP_TVEL_MAX, x.fmax(_vsize(x, raw), 1.0))))
    sm = x.m("VInterpTo", Current=vel, Target=raw2, DeltaTime=dt, InterpSpeed=num(R.AP_VEL_RATE))
    return x.vsel(seen, sm, x.vec(0.0, 0.0, 0.0))


def ap_tdir(x, vel, yaw):
    h = _flat(x, vel)
    by_yaw = x.vec(x.m("DegCos", A=yaw), x.m("DegSin", A=yaw), 0.0)
    return x.vsel(x.ge(_vsize(x, h), R.AP_YAW_SPEED), x.normal(h), by_yaw)


def ap_slow_t(x, t, vel, dt): return x.sel(x.lt(_vsize(x, _flat(x, vel)), R.AP_YAW_SPEED), x.add(t, dt), 0.0)


def ap_course(x, prev, vel, yaw, slow_t):
    keep = x.and_(x.gt(slow_t, 0.0), x.lt(slow_t, R.AP_SLOW_T), x.gt(_vsize(x, prev), 0.5))
    return x.vsel(keep, prev, ap_tdir(x, vel, yaw))


def ap_rev_t(x, t, hdir, tdir, dt):
    return x.sel(x.and_(x.gt(_vsize(x, hdir), 0.5), x.lt(x.dot(hdir, tdir), R.AP_FLIP_COS)), x.add(t, dt), 0.0)


def ap_hdir(x, hdir, tdir, rev_t):
    take = x.or_(x.lt(_vsize(x, hdir), 0.5), x.ge(x.dot(hdir, tdir), R.AP_FLIP_COS), x.ge(rev_t, R.AP_FLIP_T))
    return x.vsel(take, tdir, hdir)


def ap_goal(x, tpos, tdir, hdir, off):
    dx, dy, _ = x.brk(hdir); ox, oy, oz = x.brk(off)
    right = x.vec(x.mul(dy, -1.0), dx, 0.0)
    return x.vadd(x.vadd(tpos, x.vmul(tdir, ox)), x.vadd(x.vmul(right, oy), x.vec(0.0, 0.0, oz)))


def ap_aim(x, pos, goal, tdir, ts):
    far = x.ge(_vsize(x, _flat(x, x.vsub(goal, pos))), R.AP_TURN_R)
    return x.vsel(x.or_(far, x.lt(ts, R.AP_STILL)), goal, x.vadd(goal, x.vmul(tdir, R.AP_LOOK)))


def ap_steer(x, fwd, up, pos, aim, m):
    f = x.normal(_flat(x, fwd)); b = x.normal(_flat(x, x.vsub(aim, pos)))
    ang = x.m("DegAtan2", Y=_cz(x, f, b), X=x.dot(f, b))
    return x.sel(x.ge(x.brk(up)[2], R.AP_FLAT_Z), x.div(x.m("FClamp", Value=x.div(ang, R.AP_STEER_FULL), Min=x.mul(m, -1.0), Max=m), m), 0.0)


def ap_want(x, pos, goal, fwd, ts, top):
    d = lambda: _flat(x, x.vsub(goal, pos))
    ahead = x.dot(d(), x.normal(_flat(x, fwd)))
    lim = x.sqrt(x.mul(2.0 * R.AP_DECEL, x.abs_(ahead)))
    want = _clampf(x, x.add(ts, x.m("FClamp", Value=x.mul(ahead, R.AP_POS_GAIN), Min=x.mul(lim, -1.0), Max=lim)), 0.0, x.add(top, R.AP_BAND))
    return x.sel(x.and_(x.lt(ts, R.AP_STILL), x.lt(_vsize(x, d()), R.AP_NEAR)), 0.0, want)


def ap_thr(x, s, want, up): return x.sel(x.and_(x.lt(s, x.sub(want, R.AP_BAND)), x.ge(x.brk(up)[2], R.AP_FLAT_Z)), 1.0, 0.0)


def ap_brk(x, s, want, up): return x.sel(x.and_(x.gt(s, x.add(want, R.AP_BRAKE_BAND)), x.ge(x.brk(up)[2], R.AP_FLAT_Z)), 1.0, 0.0)


def ap_see(x, s): return x.fmax(R.AP_SEE_MIN, x.mul(x.abs_(s), R.AP_SEE_T))


def ap_low(x, h): return x.le(h, R.AP_OLLIE_H)


def ap_pop(x, d, s, h):
    v0 = R.ollie_v(R.CHARGE_FULL)
    t_up = x.div(x.sub(v0, x.sqrt(x.fmax(x.sub(v0 * v0, x.mul(2.0 * R.G, x.add(h, R.AP_CLEAR))), 0.0))), R.G)
    return x.and_(ap_low(x, h), x.ge(s, R.AP_POP_MIN), x.le(d, x.add(R._B.NOSE * 100.0, x.mul(s, x.add(t_up, R.DT_MAX)))))


def ap_wall_steer(x, fwd, n, steer):
    f = lambda: x.normal(_flat(x, fwd)); h = lambda: x.normal(_flat(x, n))
    slide = lambda: x.vsub(f(), x.vmul(h(), x.dot(f(), h())))
    c = _cz(x, f(), slide())
    head_on = x.lt(x.abs_(c), 1e-3)
    return x.sel(head_on, x.sel(x.lt(steer, 0.0), -1.0, 1.0), x.sel(x.gt(c, 0.0), 1.0, -1.0))


def ap_avoid(x, t, side, steer): return x.sel(x.gt(t, 0.0), side, steer)


def ap_avoid_want(x, t, want): return x.sel(x.gt(t, 0.0), x.fmin(want, R.AP_WALL_SPEED), want)


def ap_stuck(x, t, s, dist, last, dt):
    closing = x.div(x.sub(last, dist), x.fmax(dt, R.KINDA_SMALL_NUMBER))
    slow = x.or_(x.lt(x.abs_(s), R.AP_STUCK_SPEED), x.and_(x.gt(dist, R.AP_LOST), x.lt(closing, R.AP_STUCK_SPEED)))
    return x.sel(x.and_(x.gt(dist, 2.0 * R.AP_NEAR), slow), x.add(t, dt), 0.0)


def _ap_need(x, stuck, dist): return x.or_(x.ge(stuck, R.AP_STUCK_T), x.ge(dist, R.AP_FAR))


def ap_wait(x, w, stuck, dist, dt): return x.sel(_ap_need(x, stuck, dist), x.add(w, dt), 0.0)


def ap_catch(x, stuck, dist, seen, w): return x.and_(_ap_need(x, stuck, dist), x.or_(x.not_(seen), x.ge(w, R.AP_SEEN_WAIT)))


def ap_air_t(x, vz, dh):
    q = lambda: x.sub(x.mul(vz, vz), x.mul(2.0 * R.G, dh))
    t = x.div(x.add(vz, x.sqrt(x.fmax(q(), 0.0))), R.G)
    return x.sel(x.and_(x.ge(q(), 0.0), x.gt(vz, 0.0)), t, 0.0)


def ap_trick(x, r1, r2, vz, dh, popped):
    kind = lambda: x.addi(1, x.m("Min", A=x.m("FFloor", A=x.mul(r2, 4.0)), B="3"))
    need = x.add(x.add(trick_len(x, kind()), x.sel(popped, R.POP_T, 0.0)), R.AP_TRICK_SPARE)
    return x.seli(x.and_(x.lt(r1, R.AP_TRICK_P), x.ge(ap_air_t(x, vz, dh), need)), kind(), R.NO_TRICK)


def ap_grind_roll(x, r): return x.lt(r, R.AP_GRIND_P)


def ap_grind_for(x, r): return x.add(R.AP_GRIND_MIN, x.mul(_clampf(x, r, 0.0, 1.0), R.AP_GRIND_SPAN))


def ap_bal_steer(x, b): return _clampf(x, x.mul(b, -R.AP_BAL_GAIN), -1.0, 1.0)


def ap_glance(x, vel, n):
    into = lambda: x.dot(vel, n)
    return x.vsel(x.lt(into(), 0.0), x.vadd(x.vsub(vel, x.vmul(n, into())), x.vmul(n, R.AP_GLANCE_OUT)), vel)


# play test Dead Ollie 2
def grip(x, n, nf, nb, fwd, s):
    return x.add(x.mul(x.brk(n)[2], R.G), x.div(x.mul(x.mul(s, s), x.dot(x.vsub(nb, nf), fwd)), R.WHEELBASE))


def grips(x, n, nf, nb, fwd, s): return x.ge(grip(x, n, nf, nb, fwd, s), R.GRIP_MIN)


def lie_kind(x, up, n):
    tip = x.seli(x.ge(x.dot(up, n), 0.0), R.LIE_TIP, R.LIE_FLIP)
    return x.seli(land_ok(x, up, n), R.LIE_WHEELS, x.seli(x.lt(x.brk(n)[2], R.FLOOR_Z), R.LIE_GLANCE, tip))


def lie_up(x, kind, n): return x.vsel(x.eqi(kind, R.LIE_FLIP), x.vmul(n, -1.0), n)


def lie_loc(x, kind, imp, n): return x.vsel(x.eqi(kind, R.LIE_FLIP), x.vadd(imp, x.vmul(n, R.DECK_TOP)), imp)


def lie_speed(x, kind, s):
    return x.sel(x.eqi(kind, R.LIE_FLIP), 0.0, x.sel(x.eqi(kind, R.LIE_TIP), x.mul(s, R.TIP_KEEP), s))


def mount_up(x, ok, n): return x.vsel(x.and_(ok, x.ge(x.brk(n)[2], R.FLOOR_Z)), n, x.vec(0.0, 0.0, 1.0))


def on_edge(x, n, e):
    ef = lambda: x.normal(_flat(x, e)); nf = lambda: _flat(x, n)
    return x.gt(_vsize(x, x.vsub(nf(), x.vmul(ef(), x.dot(nf(), ef())))), R.OUT_MIN)


def _tilt(x, fwd, up, pitch, roll, dt):
    right = lambda: x.normal(_cross(x, up, fwd))
    p = lambda: x.mul(x.mul(pitch, R.TILT_RATE), dt); r = lambda: x.mul(x.mul(roll, R.TILT_RATE), dt)
    f1 = lambda: x.m("RotateAngleAxis", InVect=fwd, AngleDeg=p(), Axis=right())
    u1 = lambda: x.m("RotateAngleAxis", InVect=up, AngleDeg=p(), Axis=right())
    u = lambda: x.normal(x.m("RotateAngleAxis", InVect=u1(), AngleDeg=r(), Axis=x.normal(f1())))
    return f1, u


def tilt_fwd(x, fwd, up, pitch, roll, dt):
    f1, u = _tilt(x, fwd, up, pitch, roll, dt)
    return x.normal(x.vsub(f1(), x.vmul(u(), x.dot(f1(), u()))))


def tilt_up(x, fwd, up, pitch, roll, dt): return _tilt(x, fwd, up, pitch, roll, dt)[1]()


def _ap_tilt_in(x, err, dt):
    return x.m("FClamp", Value=x.div(err, x.mul(R.TILT_RATE, x.fmax(dt, 0.001))), Min="-1.0", Max="1.0")


def _ap_land_n(x, n): return x.vsel(x.ge(x.brk(n)[2], R.WALL_COS), n, x.vec(0.0, 0.0, 1.0))


def ap_tilt_p(x, fwd, up, n, dt):
    n = _ap_land_n(x, n)
    return _ap_tilt_in(x, x.m("DegAtan2", Y=x.dot(n, fwd), X=x.dot(n, up)), dt)


def ap_tilt_r(x, fwd, up, n, dt):
    n = _ap_land_n(x, n)
    right = lambda: x.normal(_cross(x, up, fwd)); nf = lambda: x.dot(n, fwd); nu = lambda: x.dot(n, up)
    hyp = x.sqrt(x.add(x.mul(nf(), nf()), x.mul(nu(), nu())))
    return _ap_tilt_in(x, x.m("DegAtan2", Y=x.mul(x.dot(n, right()), -1.0), X=hyp), dt)


def corner_ok(x, i0, e0, i1, e1):
    d = lambda: x.dot(x.vsub(i1, i0), e0)
    return x.or_(x.gt(d(), 0.0), x.and_(x.gt(d(), -R.CORNER_BACK), x.lt(x.dot(e1, e0), R.CORNER_TURN_COS)))


BODIES = {"DS_Speed": speed, "DS_TurnRate": turn_rate, "DS_Heading": heading, "DS_Align": align, "DS_Air": air,
          "DS_VertLock": vert_lock, "DS_VertTurn": vert_turn, "DS_Along": along, "DS_IsVert": is_vert, "DS_LipN": lip_n, "DS_LandOk": land_ok, "DS_LandFwd": land_fwd,
          "DS_CrashKind": crash_kind, "DS_CrashVel": crash_vel, "DS_ThrowLift": throw_lift, "DS_FallTiltW": fall_tilt_w, "DS_FallHurt": fall_hurt, "DS_RagTry": rag_try, "DS_RagUp": rag_up,
          "DS_Charge": charge, "DS_OllieV": ollie_v, "DS_PopVel": pop_vel, "DS_TrickKind": trick_kind, "DS_TrickLen": trick_len,
          "DS_TrickStep": trick_step, "DS_TrickDone": trick_done, "DS_TrickPhase": trick_phase, "DS_DeckRot": deck_rot, "DS_DeckLoc": deck_loc,
          "DS_Spin": spin, "DS_LandYawOk": land_yaw_ok, "DS_HardLand": hard_land, "DS_Crouch": crouch, "DS_CrouchLevel": crouch_level,
          "DS_ProbeAxis": probe_axis, "DS_ProbeCenter": probe_center, "DS_ProbeAt": probe_at, "DS_EdgeNear": edge_near, "DS_OutDir": out_dir,
          "DS_Crease": crease, "DS_EdgeDir": edge_dir, "DS_SnapOk": snap_ok, "DS_AheadAt": ahead_at, "DS_GoesOn": goes_on, "DS_GrindUp": grind_up, "DS_GrindKind": grind_kind,
          "DS_GrindFwd": grind_fwd, "DS_GrindSign": grind_sign, "DS_GrindHold": grind_hold, "DS_GrindLoc": grind_loc, "DS_GrindSpeed": grind_speed,
          "DS_FollowAt": follow_at, "DS_EdgeFollow": edge_follow, "DS_Balance": balance, "DS_ManualKind": manual_kind,
          "DS_HoldRot": hold_rot, "DS_HoldLoc": hold_loc,
          # stage 6
          "DS_ApTVel": ap_tvel, "DS_ApTH": ap_th, "DS_ApTS": ap_ts, "DS_ApTDir": ap_tdir, "DS_ApGoal": ap_goal, "DS_ApAim": ap_aim, "DS_ApSteer": ap_steer, "DS_ApWant": ap_want,
          "DS_ApThr": ap_thr, "DS_ApBrk": ap_brk, "DS_ApSee": ap_see, "DS_ApLow": ap_low, "DS_ApPop": ap_pop, "DS_ApWallSteer": ap_wall_steer,
          "DS_ApAvoid": ap_avoid, "DS_ApAvoidWant": ap_avoid_want, "DS_ApStuck": ap_stuck, "DS_ApWait": ap_wait, "DS_ApCatch": ap_catch, "DS_ApAirT": ap_air_t, "DS_ApTrick": ap_trick,
          "DS_ApGrindRoll": ap_grind_roll, "DS_ApGrindFor": ap_grind_for, "DS_ApBalSteer": ap_bal_steer, "DS_ApGlance": ap_glance,
          "DS_ApSlowT": ap_slow_t, "DS_ApCourse": ap_course, "DS_ApRevT": ap_rev_t, "DS_ApHDir": ap_hdir,
          "DS_Grip": grip, "DS_Grips": grips, "DS_LieKind": lie_kind, "DS_LieUp": lie_up, "DS_LieLoc": lie_loc, "DS_LieSpeed": lie_speed,
          "DS_MountUp": mount_up, "DS_OnEdge": on_edge, "DS_CornerOk": corner_ok, "DS_TiltFwd": tilt_fwd, "DS_TiltUp": tilt_up,
          "DS_ApTiltP": ap_tilt_p, "DS_ApTiltR": ap_tilt_r}


def functions():
    out = []
    for name, (_, params, otype) in R.BP_FUNCS.items():
        g = G(); x = X(g, "dr")
        res = BODIES[name](x, *["@entry." + p for p, _ in params])
        g.chain("entry", x.ret(Out=res))
        out.append(fn(name, [param(p, TYPES[t]) for p, t in params], [param("Out", TYPES[otype])], graph=g, pure=True))
    return out
