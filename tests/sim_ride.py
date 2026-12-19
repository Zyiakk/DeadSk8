"""A second implementation of BP_DS_Board's Ride Tick (assets/gen/ds_bp_board.py, f_ride_tick) on a 2D profile: x ahead, z up,
y = 0. The world is a polyline whose open side is on the left of its direction (normal = direction turned +90 deg in x-z).
Same order of steps, same kernel functions from scripts/deadsk8/ride.py, the wheel traces as segment hits. Steering is not
simulated on the ground (a 2D world); the kernel test covers it. Whoever changes Ride Tick changes this too.
Stage 3: read_input() is Read Input (pop key, trick key, directions -> charge, PopNow, TrickQ, the spin lock); tick() adds the pop
after the ground step, and in the air the trick queue, the trick's time, the spin (3D vectors: a spun board's heading leaves the
x-z plane, the world's lines ignore y) and the landing's checks (heading against the travel, no trick open, hard landing)."""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from deadsk8 import ride as R, board as B, stamp as SM


def octagon_rim(r=320.0, rim_w=40.0, rim_h=45.0, sides=8):
    """Play test 2: Dead Ollie's dead fountain (DeadOllie fill_kit.fountain: octagonal basin, circumradius 3.2 m, rim 0.4 m wide and
    0.45 m high) as turned boxes, one per side, each reaching the outer corners (they overlap inside the rim). Centred on (0, 0)."""
    a_o = r * math.cos(math.pi / sides); half = a_o * math.tan(math.pi / sides)
    out = []
    for k in range(sides):
        yaw = 360.0 * k / sides + 90.0                                   # the side's direction; its outward normal at 360 k / sides
        ang = math.radians(360.0 * k / sides); mid = a_o - rim_w / 2.0
        out.append(((mid * math.cos(ang), mid * math.sin(ang), rim_h / 2.0), yaw, (half, rim_w / 2.0, rim_h / 2.0)))
    return out


def flat(length=10000.0): return [(-length / 2.0, 0.0), (length / 2.0, 0.0)]


def wall(height=300.0): return [(-5000.0, 0.0), (0.0, 0.0), (0.0, height), (500.0, height)]


def halfpipe(radius=500.0, ext=50.0, flat=800.0, deck=400.0, n=64):
    """Dead Ollie's halfpipe: deck, vert extension, quarter circle down, flat, quarter circle up, extension, deck."""
    h = flat / 2.0; top = radius + ext
    pts = [(-h - radius - deck, top), (-h - radius, top)]
    for i in range(n + 1):                                   # left: from vertical down to the flat
        a = math.pi / 2.0 * (n - i) / n
        pts.append((-h - radius * math.sin(a), radius * (1.0 - math.cos(a))))
    for i in range(n + 1):                                   # right: from the flat up to vertical
        a = math.pi / 2.0 * i / n
        pts.append((h + radius * math.sin(a), radius * (1.0 - math.cos(a))))
    pts += [(h + radius, top), (h + radius + deck, top)]
    return pts


def _face(p, lo, hi):
    """Stage 6: the normal of the box face nearest to a point on (or in) the box (a line ends exactly on a face)."""
    best = None
    for k in range(3):
        for sgn, dist in ((-1.0, p[k] - lo[k]), (1.0, hi[k] - p[k])):
            if best is None or dist < best[0]: best = (dist, k, sgn)
    n = [0.0, 0.0, 0.0]; n[best[1]] = best[2]
    return tuple(n)


class World3D:
    """Stage 4: a 3D test world for the edge probes: the ground (z = ground), boxes (min, max corners) and rods (a segment and its
    radius: rails, coping pipes). Lines and spheres are cast by sphere tracing against the exact distance: (t, contact, normal,
    started inside) like LineTraceSingle / SphereTraceSingle (contact = the closest point of the surface, normal towards the centre)."""
    def __init__(self, boxes=(), rods=(), ground=0.0, oboxes=()):
        self.boxes, self.rods, self.ground = list(boxes), list(rods), ground
        self.oboxes = list(oboxes)          # play test 2: boxes turned about z: (centre, yaw in degrees, half sizes)

    def nearest(self, p):
        best = (p[2] - self.ground, (p[0], p[1], self.ground), (0.0, 0.0, 1.0)) if self.ground is not None else (1e9, p, (0.0, 0.0, 1.0))
        for lo, hi in self.boxes:
            q = tuple(min(max(p[k], lo[k]), hi[k]) for k in range(3)); d = R.size(R.vsub(p, q))
            if d < best[0]: best = (d, q, R.normal(R.vsub(p, q)) if d > 0.05 else _face(p, lo, hi))
        for c, yaw, hs in self.oboxes:
            cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            d0 = R.vsub(p, c); loc = (d0[0] * cy + d0[1] * sy, -d0[0] * sy + d0[1] * cy, d0[2])
            ql = tuple(min(max(loc[k], -hs[k]), hs[k]) for k in range(3))
            q = R.vadd(c, (ql[0] * cy - ql[1] * sy, ql[0] * sy + ql[1] * cy, ql[2])); d = R.size(R.vsub(p, q))
            if d < best[0]:
                if d > 0.05: nn = R.normal(R.vsub(p, q))
                else:
                    fl = _face(loc, tuple(-h for h in hs), hs); nn = (fl[0] * cy - fl[1] * sy, fl[0] * sy + fl[1] * cy, fl[2])
                best = (d, q, nn)
        for a, b, rho in self.rods:
            ab = R.vsub(b, a); t = min(max(R.dot(R.vsub(p, a), ab) / R.dot(ab, ab), 0.0), 1.0); q = R.vadd(a, R.vmul(ab, t))
            off = R.vsub(p, q); d = R.size(off)
            n = R.vmul(off, 1.0 / d) if d > 1e-9 else (0.0, 0.0, 1.0)
            if d - rho < best[0]: best = (d - rho, R.vadd(q, R.vmul(n, rho)), n)
        return best

    def cast(self, a, b, r):
        d0 = self.nearest(a)
        if d0[0] - r <= 0.0: return (0.0, d0[1], d0[2], True)
        ab = R.vsub(b, a); length = R.size(ab)
        if length <= 0.0: return None
        u = R.vmul(ab, 1.0 / length); t = 0.0
        while t <= length:
            p = R.vadd(a, R.vmul(u, t)); d, q, n = self.nearest(p)
            if d - r <= 1e-3: return (t / length, q, n, False)
            t += max(d - r, 1e-3)
        return None


def ray(world, a, b):
    """Nearest hit of the segment a -> b (3D tuples, y ignored) with the polyline: (t, point, normal) or None. A World3D: its line cast."""
    if hasattr(world, "ray"):                                  # a test world with its own line cast (tests/test_vert_bowl.py)
        return world.ray(a, b)
    if isinstance(world, World3D):
        h = world.cast(a, b, 0.0)
        return None if (h is None or h[3]) else h[:3]          # stage 6: a line starting inside a body does not hit it (LineTraceSingle)
    ax, az, dx, dz = a[0], a[2], b[0] - a[0], b[2] - a[2]
    best = None
    for (p0x, p0z), (p1x, p1z) in zip(world, world[1:]):
        ex, ez = p1x - p0x, p1z - p0z
        den = dx * ez - dz * ex
        if abs(den) < 1e-12: continue
        t = ((p0x - ax) * ez - (p0z - az) * ex) / den
        u = ((p0x - ax) * dz - (p0z - az) * dx) / den
        if 0.0 <= t <= 1.0 and 0.0 <= u <= 1.0 and (best is None or t < best[0]):
            ln = math.hypot(ex, ez)
            best = (t, (ax + dx * t, 0.0, az + dz * t), (-ez / ln, 0.0, ex / ln))
    return best


class Board:
    def __init__(self, pos, fwd=(1.0, 0.0, 0.0), up=(0.0, 0.0, 1.0), speed=0.0, turn_mul=1.0, can_fall=True, top=None):
        self.pos, self.fwd, self.up, self.speed = pos, fwd, up, speed
        # 0.2.0: the player's settings on BP_DS_Board (TurnMul: the Turning slider, 1.0 = 100 %; CanFall: Can fall off)
        self.turn_mul, self.can_fall = turn_mul, can_fall
        self.top = R.PUSH_TOP if top is None else top     # 2026-12-19: TopSpeed (slider "Top speed", cm/s)
        self.vel, self.lip = (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
        self.air = self.vert = False
        self.launch = self.peak = 0.0
        self.bad = self.walls = self.hits = 0
        self.crash = 0                                       # the last tick's crash kind (0 none, 1 stumble, 2 hard fall)
        # stage 3 (names of BP_DS_Board's variables in snake case)
        self.charge = self.pop_charge = 0.0; self.pop_now = self.popped = False; self.pop_t = R.POP_T; self.air_t = 0.0
        self.trick = self.trick_q = 0; self.trick_t = 0.0; self.grab_held = False; self.in_spin = 0.0; self.spin_lock = False
        self.deck_flip = False; self.land_kind = 0; self.last_air = 0.0; self.in_steer = 0.0
        self.space_was = self.lmb_was = self.q_was = False; self.tricks = 0
        # stage 4
        self.grind = 0; self.grind_i = self.grind_c = (0.0, 0.0, 0.0); self.grind_e = (1.0, 0.0, 0.0); self.grind_h = (0.0, 1.0, 0.0)
        self.grind_thin = False; self.grind_sign = 1.0; self.hold = 0; self.bal = 0.0; self.bal_t = 0.0; self.bal_side = 1.0
        self.rmb_was = self.grind_now = self.grind_arm = self.grind_lock = False; self.man_kind = R.HOLD_MANUAL
        self.grinds = self.manuals = 0; self.grind_dist = 0.0; self.leave = 0; self.last_grind = 0.0
        # stage 6: a follower's board (escort) and its autopilot (BP_DS_Board's Auto Step)
        self.escort = False; self.along = fwd
        self.f_vel = self.f_last = (0.0, 0.0, 0.0); self.f_seen = False; self.f_h = 0.0
        self.stuck = self.wait = 0.0; self.edge_t = 0.0; self.grind_for = 0.0; self.ap_grind = self.ap_air = self.ap_hop = False; self.ap_dh = 0.0
        self.rng = lambda: 0.5; self.offset = (-300.0, 300.0, 0.0)
        self.avoid_t = 0.0; self.avoid_side = 1.0; self.ap_dist = 0.0; self.ap_last_ok = False
        self.esc_stop = False; self.catches = self.pops = self.glances = self.raw_crash = 0; self.goal = (0.0, 0.0, 0.0)
        # stage 7: the course held through a target's reversals (the side of the place)
        self.tdir = self.hdir = (0.0, 0.0, 0.0); self.slow_t = self.rev_t = 0.0
        # play test Dead Ollie 2: nobody on it (BP_DS_Board's Idle Tick: not Mounted), lying still (Resting), how its last flight met
        # a surface (lie), the axles' normals, grind corners taken
        self.in_pitch = self.in_roll = 0.0                  # air control (Shift held in the air: W / S pitch, A / D roll)
        self.loose = False; self.resting = False; self.lie = R.LIE_WHEELS; self.nf = self.nb = (0.0, 0.0, 1.0); self.corners = 0
        # 0.2.0 task 7b: the trick stamp (BP_DS_Board's StampMask, StampSpin, StampWords, StampSeq); stamps: every stamp's words
        self.stamp_mask = 0; self.stamp_spin = 0.0; self.stamp_code = 0; self.stamp_seq = 0; self.stamps = []
        self.stamp_pitch = 0.0                  # 0.2.0: the pitch air control turned this jump (StampPitch; + nose down)


def stamp_it(st, code):
    """Stamp It of BP_DS_Board: a stamp for the caller (StampWords, StampSeq + 1), only the player's ridden board."""
    if code > 0 and not st.escort and not st.loose:
        st.stamp_code = code; st.stamp_seq += 1; st.stamps.append(SM.words(code))


def read_input(st, dt, space=False, lmb=False, w=0.0, s=0.0, a=0.0, d=0.0, rmb=False, shift=False, q=False):
    """Read Input of BP_DS_Board after the keys: returns (thr, brk) for tick(); sets the pop, the trick queue and the spin; stage 4:
    a fresh grind key press on the ground (GrindNow), the key held in the air (GrindArm, unless locked since the last grind or
    manual), the manual's kind; no push or brake while grinding or in a manual (A/D are the balance then). 0.2.0: q, the Christ
    Air's key: a fresh press in the air queues it (no trick open or queued, no grind or manual; also with air control held, the spin
    stays free); grab_held is then q."""
    ground = not st.air
    charging = space and ground
    holding = st.grind > 0 or st.hold > 0
    thr, brk = (0.0, 0.0) if (charging or holding) else (w, s)
    st.grind_now = rmb and not st.rmb_was and ground and st.grind == 0
    st.grind_lock = st.grind_lock and rmb
    st.grind_arm = rmb and st.air and not st.grind_lock
    st.man_kind = R.manual_kind(w); st.rmb_was = rmb
    st.in_steer = d - a
    st.pop_now = st.space_was and not space and ground and st.charge > 0.0
    st.pop_charge = st.charge if st.pop_now else st.pop_charge
    st.charge = R.charge(st.charge, space, ground, dt)
    tilt = shift and st.air                     # air control: the directions tilt the board, no trick starts, no spin
    st.in_pitch = (w - s) if tilt else 0.0; st.in_roll = (a - d) if tilt else 0.0
    fresh = lmb and not st.lmb_was and st.air and st.trick == 0 and st.trick_q == 0 and not tilt
    christ = q and not st.q_was and st.air and st.trick == 0 and st.trick_q == 0 and not fresh and st.grind == 0 and st.hold == 0
    st.trick_q = R.trick_kind(w, s, a, d) if fresh else (R.CHRIST if christ else st.trick_q)
    st.spin_lock = st.spin_lock and (a > 0.5 or d > 0.5)       # 2026-12-18: a trick no longer locks the spin
    st.in_spin = 0.0 if (st.spin_lock or tilt) else st.in_steer
    held_christ = st.trick == R.CHRIST or st.trick_q == R.CHRIST
    st.grab_held = q if held_christ else lmb; st.space_was = space; st.lmb_was = lmb; st.q_was = q
    return thr, brk


def _take_off(st, vel, popped):
    stamp_it(st, SM.hold_code(0, st.hold, st.bal_t, 0))          # 0.2.0: a manual popped or rolled out of
    st.stamp_mask = 0; st.stamp_spin = 0.0; st.stamp_pitch = 0.0  # a new jump counts afresh
    st.hold = 0
    st.vel = vel; st.vert = R.is_vert(st.up); st.lip = R.lip_n(st.up)
    st.air = True; st.launch = st.peak = st.pos[2]
    st.popped = popped; st.pop_t = 0.0 if popped else R.POP_T; st.air_t = 0.0
    st.spin_lock = st.in_steer != 0.0 and (not popped or st.escort); st.in_spin = 0.0 if st.spin_lock else st.in_steer


def probe(st, world, travel, fall):
    """Find Edge of BP_DS_Board: the grid of sphere probes, line A under each, line B on the top, the two-plane test, line D ahead
    along the contact's edge (no end's corner), the nearest valid contact; then line C (rail or top) and the edge's direction. Returns (contact, normal, outer side, thin, direction) or None."""
    ax = R.probe_axis(st.fwd, st.up); c = R.probe_center(st.pos, travel)
    best, best_d = None, 1e9
    for i in range(R.PROBE_N * R.PROBE_N):
        at = R.probe_at(i, c, ax); end = R.vsub(at, (0.0, 0.0, R.PROBE_UP + R.PROBE_DOWN))
        hs = world.cast(at, end, R.PROBE_R)
        if hs is None or hs[3] or not R.edge_near(hs[1], st.pos, fall): continue
        imp, n = hs[1], hs[2]
        ha = world.cast(at, end, 0.0); za = ha[1][2] if ha else 0.0
        if ha and imp[2] - za < R.EDGE_STEP: continue                  # the crease test needs at least this
        h = R.out_dir(n, (0.0, 0.0, 0.0), ax)
        b0 = R.vadd(R.vsub(imp, R.vmul(h, R.TOP_IN)), (0.0, 0.0, R.TOP_PROBE))
        hb = world.cast(b0, R.vsub(b0, (0.0, 0.0, 2.0 * R.TOP_PROBE)), 0.0)
        pb, nb = (hb[1], hb[2]) if hb else (imp, st.up)
        if not R.crease(imp, ha is not None, za, hb is not None, pb, nb, at): continue
        dd = R.size(R.vsub(imp, st.pos))
        if dd >= best_d: continue
        nt = nb if hb else (0.0, 0.0, 1.0)
        e = R.edge_dir(nt, n, travel); d0 = R.ahead_at(imp, e, h)                  # the edge goes on: no end's corner
        hd = world.cast(d0, R.vsub(d0, (0.0, 0.0, 2.0 * R.TOP_PROBE)), 0.0)
        if not R.goes_on(hd is not None, hd[1][2] if hd else 0.0, imp, e): continue
        best_d, best = dd, (imp, n, h, nt)
    if best is None: return None
    imp, n, h, nt = best
    c0 = R.vadd(R.vsub(imp, R.vmul(h, R.THIN_IN)), (0.0, 0.0, R.TOP_PROBE))
    thin = world.cast(c0, R.vsub(c0, (0.0, 0.0, R.TOP_PROBE + R.THIN_STEP)), 0.0) is None
    e = R.edge_dir(nt, n, travel)
    return (imp, n, h, thin, e) if R.snap_ok(e, travel) else None


def snap(st, edge, travel):
    """Snap of BP_DS_Board: onto the edge found."""
    imp, n, h, thin, e = edge
    st.grind = R.grind_kind(st.fwd, e); st.grind_sign = R.grind_sign(st.fwd, e)
    st.grind_e, st.grind_h, st.grind_i, st.grind_thin = e, h, imp, thin
    st.grind_c = R.vadd(imp, R.vmul(h, R.FOLLOW_LAT))
    st.up = R.grind_up(e); st.fwd = R.grind_fwd(st.grind, st.fwd, e, st.up)
    st.hold = R.grind_hold(st.grind, thin, st.fwd, h)
    st.speed = R.dot(e, travel); st.bal = R.BAL_START * st.bal_side; st.bal_t = 0.0; st.grind_dist = 0.0
    st.air = False; st.popped = False; st.pop_now = False; st.grind_lock = True; st.grinds += 1
    st.pos = R.grind_loc(imp, st.up, st.grind, thin)
    st.grind_for = R.ap_grind_for(st.rng()); st.ap_air = st.ap_grind = False      # stage 6: the autopilot's grind length


def leave_grind(st, vel, popped, why):
    """Leave Grind of BP_DS_Board: back to the heading it came with, then the take-off (the air step follows in the same tick)."""
    stamp_it(st, SM.grind_code(st.stamp_mask, st.stamp_spin, st.stamp_pitch, st.grind, st.bal_t, why))   # 0.2.0: a grind left cleanly (with an air snap's tricks)
    st.fwd = R.vmul(st.grind_e, st.grind_sign); st.leave = why; st.last_grind = st.bal_t
    st.grind = 0; _take_off(st, vel, popped)


def grind_step(st, world, dt):
    """Grind Step of BP_DS_Board: speed, balance (off: crash), pop, follow the edge (lost: it ends), stall. True while it grinds on."""
    e = st.grind_e
    st.speed = R.grind_speed(st.speed, e[2], dt)
    st.bal = R.balance(st.bal, st.bal_t, st.in_steer, dt, False); st.bal_t += dt; st.grind_dist += st.speed * dt
    if abs(st.bal) >= 1.0:
        st.crash = R.crash_kind(max(st.speed, R.BAD_LAND_MIN)); leave_grind(st, R.vmul(e, st.speed), False, 2); return False
    if st.pop_now:
        st.pop_now = False; leave_grind(st, R.pop_vel(e, st.up, st.speed, st.pop_charge), True, 3); return False
    c = R.follow_at(st.grind_c, st.grind_i, st.grind_h, e, st.speed * dt)
    h = world.cast(R.vadd(c, (0.0, 0.0, R.FOLLOW_UP)), R.vsub(c, (0.0, 0.0, R.FOLLOW_DOWN)), R.FOLLOW_R)
    if h is None or h[3] or not R.on_edge(h[2], e):                     # play test 2: a contact on a flat top past a corner is none
        travel = R.vmul(e, st.speed); edge = probe(st, world, travel, 0.0)
        if edge and R.corner_ok(st.grind_i, e, edge[0], edge[4]):                   # the edge goes on round a corner (a polygon's rim)
            corner(st, edge); return True
        leave_grind(st, R.vmul(e, st.speed), False, 1); return False
    st.grind_e = R.edge_follow(e, st.grind_i, h[1], dt); st.grind_h = R.out_dir(h[2], st.grind_e, st.grind_h); st.grind_i = h[1]; st.grind_c = c
    st.up = R.grind_up(st.grind_e); st.fwd = R.grind_fwd(st.grind, st.fwd, st.grind_e, st.up)
    st.pos = R.grind_loc(st.grind_i, st.up, st.grind, st.grind_thin)
    if st.speed < R.GRIND_STALL:
        leave_grind(st, R.vadd(R.vmul(st.grind_e, st.speed), R.vmul(st.grind_h, R.STALL_OUT)), False, 4); return False
    return True


def corner(st, edge):
    """Corner Snap of BP_DS_Board: on round a corner onto the edge Find Edge found, the grind's kind, speed and balance kept."""
    imp, n, h, thin, e = edge
    st.grind_e, st.grind_h, st.grind_i, st.grind_thin = e, h, imp, thin
    st.grind_c = R.vadd(imp, R.vmul(h, R.FOLLOW_LAT))
    st.up = R.grind_up(e); st.fwd = R.grind_fwd(st.grind, st.fwd, e, st.up)
    st.hold = R.grind_hold(st.grind, thin, st.fwd, h); st.corners += 1
    st.pos = R.grind_loc(imp, st.up, st.grind, thin)


def mount(st, world):
    """Start Mount of BP_DS_Board (play test 2): the board stands upright on the ground under it (a line straight down from
    REL_TRACE above to REL_TRACE below, DS_MountUp), its heading laid onto that (DS_LandFwd), still."""
    from deadsk8 import carry as C
    h = ray(world, R.vadd(st.pos, (0.0, 0.0, C.REL_TRACE)), R.vsub(st.pos, (0.0, 0.0, C.REL_TRACE)))
    up = R.mount_up(h is not None, h[2] if h else (0.0, 0.0, 1.0))
    st.fwd = R.land_fwd(st.fwd, st.up, up); st.up = up
    if h: st.pos = h[1]
    st.loose = False; st.resting = False; st.air = False; st.speed = 0.0; st.lie = R.LIE_WHEELS


def idle(st, world, dt):
    """Idle Tick of BP_DS_Board: nobody on it, it rolls (and falls) on without input until it rests on the ground."""
    st.loose = True
    if st.resting: return
    tick(st, world, dt)
    if not st.air and abs(st.speed) < R.REST_SPEED: st.speed = 0.0; st.resting = True


def start_manual(st):
    st.hold = st.man_kind; st.bal = R.BAL_START * st.bal_side; st.bal_t = 0.0; st.manuals += 1


def tick(st, world, dt, thr=0.0, brk=0.0, steer=0.0):
    """Ride Tick; stage 6: steer (A/D, the autopilot's InSteer) turns on the ground; an escort (Rider Tick) never crashes: the crash
    kind is counted in raw_crash and cleared, a flight into a surface it may not land on glances off it (ap_glance); 0.2.0: the
    same for the player's board with can_fall False (while ridden), plus Reset Tricks; turn_mul scales the carve (TurnMul)."""
    dt = min(dt, R.DT_MAX)
    st.crash = 0
    _ride(st, world, dt, thr, brk, steer)
    if (st.escort or (not st.can_fall and not st.loose)) and st.crash > 0:                 # 0.2.0: Can fall off unticked: the player's crash as well
        st.raw_crash += 1; st.crash = 0
        if not st.escort: reset_tricks(st)                                 # a trick open at the landing ends (Reset Tricks)


def reset_tricks(st):
    """BP_DS_Board's Reset Tricks: no pop, trick or landing left over."""
    st.trick = st.trick_q = 0; st.trick_t = 0.0; st.popped = False; st.pop_t = R.POP_T; st.pop_now = False; st.charge = 0.0
    st.land_kind = 0; st.spin_lock = False; st.hold = 0


def _ride(st, world, dt, thr, brk, steer):
    if st.grind > 0:
        if grind_step(st, world, dt): return
    elif not st.air:
        hits, sn, sp, sf, sb = 0, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
        right = R.cross(st.up, st.fwd)
        for cx, cy, _ in B.CONTACTS:                         # 2D: the left and right wheel of an axle see the same ground
            w = R.vadd(R.vadd(st.pos, R.vmul(st.fwd, cx * 100.0)), R.vmul(right, cy * 100.0))
            h = ray(world, R.vadd(w, R.vmul(st.up, B.TRACE_UP * 100.0)), R.vsub(w, R.vmul(st.up, B.TRACE_DOWN * 100.0)))
            if h and R.dot(h[2], st.up) >= R.WALL_COS:                                                  # an edge is no ground
                hits += 1; sn = R.vadd(sn, h[2]); sp = R.vadd(sp, R.vsub(h[1], R.vsub(w, st.pos)))   # stage 6: the origin each wheel puts
                if cx > 0.0: sf = R.vadd(sf, h[2])                                                     # play test 2: the axles' normals
                else: sb = R.vadd(sb, h[2])
        st.hits = hits
        n = R.normal(sn); st.nf, st.nb = R.normal(sf), R.normal(sb)
        if hits >= 3 and st.loose and not R.grips(n, st.nf, st.nb, st.fwd, st.speed):
            _take_off(st, R.vmul(st.fwd, st.speed), False)                                   # play test 2: nothing holds it on: it falls
        elif hits >= 3:
            p = R.vmul(sp, 1.0 / hits)
            st.up = R.align(st.up, n, dt)
            st.fwd = R.heading(st.fwd, st.up, R.turn_rate(st.speed, 0.0 if st.hold > 0 else steer * st.turn_mul) * dt)
            a = R.along(st.fwd, n); st.along = a
            st.speed = R.speed(st.speed, thr, brk, a[2], dt, st.top)
            start = R.vadd(p, R.vmul(st.up, B.CENTER_Z * 100.0))
            reach = st.speed * dt + (B.NOSE * 100.0 if st.speed >= 0.0 else -B.NOSE * 100.0)
            h = ray(world, start, R.vadd(start, R.vmul(a, reach)))
            if h and R.dot(h[2], st.up) < R.WALL_COS:
                st.crash = R.crash_kind(st.speed); st.speed = 0.0; st.walls += 1; st.pos = p; st.pop_now = False
                return
            st.pos = R.vadd(p, R.vmul(a, st.speed * dt))
            if st.hold > 0:                                                                            # Manual Step
                st.bal = R.balance(st.bal, st.bal_t, st.in_steer, dt, True); st.bal_t += dt
                if abs(st.bal) >= 1.0:
                    st.crash = R.crash_kind(max(abs(st.speed), R.BAD_LAND_MIN)); st.hold = 0
            if st.grind_now and st.crash == 0:                                                         # Press Grind
                st.grind_now = False
                if st.hold > 0: stamp_it(st, SM.hold_code(0, st.hold, st.bal_t, 0)); st.hold = 0
                else:
                    travel = R.vmul(a, st.speed); edge = probe(st, world, travel, 0.0)
                    if edge: snap(st, edge, travel); return
                    if not R.is_vert(st.up): start_manual(st)
            if not st.pop_now: return
            st.pop_now = False; _take_off(st, R.pop_vel(a, st.up, st.speed, st.pop_charge), True)       # the pop, then the air step
        else:
            _take_off(st, R.vmul(st.fwd, st.speed), False)                                               # rolled off, then the air step
    st.air_t += dt; st.pop_t += dt
    if st.trick_q > 0 and st.trick == 0 and st.pop_t >= R.POP_T:
        st.trick = st.trick_q; st.trick_t = 0.0; st.trick_q = 0; st.tricks += 1
        st.stamp_mask = SM.trick_bit(st.stamp_mask, st.trick)
    if st.trick > 0:
        st.trick_t = R.trick_step(st.trick, st.trick_t, st.grab_held, dt)
        if R.trick_done(st.trick, st.trick_t):
            st.deck_flip = st.deck_flip != (st.trick == R.SHOVE_IT); st.trick = 0
    st.fwd = R.spin(st.fwd, st.up, st.in_spin, dt)
    st.stamp_spin = SM.spin_add(st.stamp_spin, st.in_spin, dt)
    if st.in_pitch != 0.0 or st.in_roll != 0.0:                                                         # air control
        f, u = R.tilt_fwd(st.fwd, st.up, st.in_pitch, st.in_roll, dt), R.tilt_up(st.fwd, st.up, st.in_pitch, st.in_roll, dt)
        st.fwd, st.up = f, u
        st.stamp_pitch = SM.pitch_add(st.stamp_pitch, st.in_pitch, dt)                                # 0.2.0: Frontflip / Backflip
    st.vel = R.air(st.vel, dt)
    if st.vert:                                                                                        # vert lock, along the wall
        a = R.vadd((st.pos[0], st.pos[1], st.launch - R.VERT_PROBE_DOWN), R.vmul(st.lip, R.VERT_PROBE_IN))
        h = ray(world, a, R.vsub(a, R.vmul(st.lip, R.VERT_PROBE_LEN)))
        if h and R.is_vert(h[2]) and R.dot(st.lip, R.lip_n(h[2])) > R.VERT_TURN_COS:
            nl = R.lip_n(h[2]); st.vel = R.vert_turn(st.vel, st.lip, nl); st.lip = nl
        st.vel = R.vert_lock(st.vel, st.lip)
    if st.grind_arm and st.trick == 0:                                                                 # Air Grind
        edge = probe(st, world, st.vel, max(0.0, -st.vel[2] * dt))
        if edge: snap(st, edge, st.vel); return
    start = R.vadd(st.pos, R.vmul(st.up, B.AIR_CLEAR * 100.0))     # off the surface it just left
    h = ray(world, start, R.vadd(start, R.vmul(st.vel, dt)))
    # 0.2.0: Can fall off unticked (the ridden player's board): only a face steeper than WALL_COS glances off; any other surface it lands
    # on, on its wheels (up = the surface's normal), the crash cleared in tick()
    nofall = not st.escort and not st.loose and not st.can_fall
    if h and (st.escort or (nofall and h[2][2] < R.WALL_COS)) and not R.land_ok(st.up, h[2]):          # stage 6: glances off
        st.vel = R.ap_glance(st.vel, h[2]); st.glances += 1; st.bad += 1
        st.pos = R.vadd(st.pos, R.vmul(st.vel, dt)); st.peak = max(st.peak, st.pos[2])
    elif h:
        bad = not (R.land_ok(st.up, h[2]) and R.land_yaw_ok(st.fwd, st.vel, h[2]) and st.trick == 0)
        if bad:
            st.bad += 1; st.crash = R.crash_kind(max(R.size(st.vel), R.BAD_LAND_MIN))
        st.lie = R.LIE_WHEELS if nofall else R.lie_kind(st.up, h[2])                     # play test 2: how the board meets it
        if st.lie == R.LIE_GLANCE:
            st.vel = R.ap_glance(st.vel, h[2]); st.glances += 1
            st.pos = R.vadd(st.pos, R.vmul(st.vel, dt)); st.peak = max(st.peak, st.pos[2])
            return
        st.land_kind = 2 if R.hard_land(st.vel, h[2]) else (1 if st.air_t >= R.LAND_POSE else 0)
        st.fwd = R.land_fwd(st.fwd, st.up, h[2]); st.up = R.lie_up(st.lie, h[2])
        st.speed = R.lie_speed(st.lie, R.dot(st.vel, st.fwd)); st.air = False; st.pos = R.lie_loc(st.lie, h[1], h[2])
        st.trick = st.trick_q = 0; st.popped = False; st.last_air = st.air_t
        if st.lie == R.LIE_FLIP: st.resting = True
        if not bad and st.lie == R.LIE_WHEELS: stamp_it(st, SM.jump_code(st.stamp_mask, st.stamp_spin, st.stamp_pitch))   # 0.2.0: a clean landing
        st.stamp_mask = 0; st.stamp_spin = 0.0; st.stamp_pitch = 0.0  # a later grind from the ground carries nothing of this jump
    else:
        st.pos = R.vadd(st.pos, R.vmul(st.vel, dt)); st.peak = max(st.peak, st.pos[2])


def run(st, world, secs, fps, **inp):
    """Ticks st for secs at fps; returns (highest z on the ground, highest air height over the take-off, ever airborne)."""
    top, air_h, flew = st.pos[2], 0.0, False
    for _ in range(int(round(secs * fps))):
        tick(st, world, 1.0 / fps, **inp)
        if st.air: flew = True; air_h = max(air_h, st.peak - st.launch)
        else: top = max(top, st.pos[2])
    return top, air_h, flew


# ---- stage 6: the autopilot (BP_DS_Board's Auto Step, same order) and a follow run
def _top(world, imp, along, pos):
    """The obstacle's top over the board: a line from AP_TOP_UP above the face's hit, AP_TOP_IN behind it, down to the board's height."""
    a = R.vadd(R.vadd(imp, R.vmul(along, R.AP_TOP_IN)), (0.0, 0.0, R.AP_TOP_UP))
    h = ray(world, a, (a[0], a[1], pos[2]))
    return h[1][2] - pos[2] if h else 1.0e4


def catch_up(st, world, goal, tdir, tspeed):
    """Catch Up: the board onto the ground under its place (a line from AP_TOP_UP above to AP_CATCH_DOWN below), its heading the
    target's course laid onto the ground, the target's speed; nothing when there is no ground."""
    a = R.vadd(goal, (0.0, 0.0, R.AP_TOP_UP)); h = ray(world, a, R.vsub(goal, (0.0, 0.0, R.AP_CATCH_DOWN)))
    if not h: return False
    st.up = h[2]; st.fwd = R.along(tdir, h[2]); st.pos = h[1]; st.speed = min(tspeed, R.PUSH_TOP)
    st.air = False; st.grind = 0; st.hold = 0; st.trick = st.trick_q = 0; st.pop_now = False
    st.stuck = st.wait = 0.0; st.ap_last_ok = False; st.catches += 1
    return True


def auto_step(st, world, tpos, tyaw, dt, rng, seen=False):
    """Auto Step of BP_DS_Board (only while riding): returns (thr, brk, steer) for tick(); sets the pop, the trick queue, the grind
    arm, may snap onto an edge or catch up. rng(): random 0 .. 1 (RandomFloat)."""
    dt = min(dt, R.DT_MAX)
    st.f_h = R.ap_th(st.f_h, st.f_last, tpos, dt, st.f_seen)   # 2026-12-18 (BP: Z = her rider's height, both actors stand alike)
    st.f_vel = R.ap_tvel(st.f_vel, st.f_last, tpos, dt, st.f_seen); st.f_last = tpos; st.f_seen = True
    ts = R.ap_ts(st.f_h, st.pos[2], st.f_vel)
    st.slow_t = R.ap_slow_t(st.slow_t, st.f_vel, dt); tdir = st.tdir = R.ap_course(st.tdir, st.f_vel, tyaw, st.slow_t)   # stage 7
    st.rev_t = R.ap_rev_t(st.rev_t, st.hdir, tdir, dt); st.hdir = R.ap_hdir(st.hdir, tdir, st.rev_t)
    st.goal = R.ap_goal(tpos, tdir, st.hdir, st.offset)
    dist = R.size((st.goal[0] - st.pos[0], st.goal[1] - st.pos[1], 0.0))
    last = st.ap_dist if st.ap_last_ok else dist; st.ap_last_ok = True; st.ap_dist = dist
    st.stuck = R.ap_stuck(st.stuck, st.speed, dist, last, dt); st.wait = R.ap_wait(st.wait, st.stuck, dist, dt)
    st.in_spin = 0.0; st.grab_held = False; st.grind_arm = False; st.in_pitch = st.in_roll = 0.0
    if R.ap_catch(st.stuck, dist, seen, st.wait) and catch_up(st, world, st.goal, tdir, ts): return 0.0, 0.0, 0.0
    if st.grind > 0:                                                               # holds the balance, pops off after GrindFor
        st.in_steer = R.ap_bal_steer(st.bal)
        if st.bal_t >= st.grind_for or st.esc_stop: st.pop_now = True; st.pop_charge = R.CHARGE_FULL * 0.5
        return 0.0, 0.0, st.in_steer
    if st.air:
        if not st.ap_air:                                                          # the first tick of a flight: its trick
            st.ap_air = True
            if not st.ap_hop:                                                      # not jumping onto an obstacle: the ground below
                g = ray(world, st.pos, R.vsub(st.pos, (0.0, 0.0, R.AP_DROP)))
                st.ap_dh = (g[1][2] - st.pos[2]) if g else -R.AP_DROP
            r1, r2 = rng(), rng()
            st.trick_q = R.NO_TRICK if st.ap_grind else R.ap_trick(r1, r2, st.vel[2], st.ap_dh, st.popped)
        st.grind_arm = st.ap_grind; st.in_steer = 0.0
        if not st.vert and st.trick == 0 and st.trick_q == 0 and not st.ap_grind:     # play test 3: air control towards the landing
            a = R.vadd(st.pos, R.vmul((st.vel[0], st.vel[1], 0.0), R.AP_TILT_LEAD))
            g = ray(world, a, R.vsub(a, (0.0, 0.0, R.AP_DROP))); n = g[2] if g else (0.0, 0.0, 1.0)
            st.in_pitch = R.ap_tilt_p(st.fwd, st.up, n, dt); st.in_roll = R.ap_tilt_r(st.fwd, st.up, n, dt)
        return 0.0, 0.0, 0.0
    st.ap_hop = False; st.ap_air = False; st.ap_grind = False; st.avoid_t -= dt
    aim = R.ap_aim(st.pos, st.goal, tdir, ts)
    steer = R.ap_steer(st.fwd, st.up, st.pos, aim, st.turn_mul); want = R.ap_want(st.pos, st.goal, st.fwd, ts, st.top)
    start = R.vadd(st.pos, R.vmul(st.up, B.CENTER_Z * 100.0))
    h = ray(world, start, R.vadd(start, R.vmul(st.along, R.ap_see(st.speed))))
    if h and R.dot(h[2], st.up) < R.WALL_COS:
        d = R.size((h[1][0] - st.pos[0], h[1][1] - st.pos[1], 0.0)); top = _top(world, h[1], st.along, st.pos)
        if R.ap_low(top):
            if R.ap_pop(d, st.speed, top) and not st.esc_stop:
                st.pop_now = True; st.pop_charge = R.CHARGE_FULL; st.ap_grind = R.ap_grind_roll(rng()); st.ap_dh = top; st.ap_hop = True; st.pops += 1
        else:
            st.avoid_side = R.ap_wall_steer(st.fwd, h[2], R.ap_avoid(st.avoid_t, st.avoid_side, steer)); st.avoid_t = R.AP_AVOID_T
    steer = R.ap_avoid(st.avoid_t, st.avoid_side, steer); want = R.ap_avoid_want(st.avoid_t, want)
    st.edge_t -= dt
    if st.edge_t <= 0.0 and st.speed >= R.GRIND_MIN and not st.esc_stop and not st.pop_now:
        travel = R.vmul(st.along, st.speed); edge = probe(st, world, travel, 0.0) if isinstance(world, World3D) else None
        st.edge_t = R.AP_EDGE_SKIP if edge else R.AP_EDGE_EVERY
        if edge and R.ap_grind_roll(rng()):
            snap(st, edge, travel); return 0.0, 0.0, 0.0
    if st.esc_stop: want = 0.0; steer = 0.0
    st.in_steer = steer
    return R.ap_thr(st.speed, want, st.up), R.ap_brk(st.speed, want, st.up), steer


def follow(st, world, secs, fps, target, rng, offset=(-300.0, 300.0, 0.0), seen=False, on_tick=None):
    """Runs a follower for secs at fps behind target(t) -> (pos, yaw): auto_step then tick, every frame. Returns the place
    distances (2D, cm) per tick."""
    out = []
    st.escort = True; st.offset = offset; st.rng = rng
    for i in range(int(round(secs * fps))):
        t = i / fps; tpos, tyaw = target(t)
        thr, brk, steer = auto_step(st, world, tpos, tyaw, 1.0 / fps, rng, seen)
        tick(st, world, 1.0 / fps, thr, brk, steer)
        out.append(R.size((st.goal[0] - st.pos[0], st.goal[1] - st.pos[1], 0.0)))
        if on_tick: on_tick(t, st)
    return out
