import math, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from deadsk8 import ride as R


def close(a, b, tol=1e-6): return all(abs(x - y) <= tol for x, y in zip(a, b))


class SpeedTest(unittest.TestCase):
    def test_push_until_cruise(self):
        self.assertAlmostEqual(R.speed(0.0, 1.0, 0.0, 0.0, 0.1), 0.0 + (R.PUSH_ACC * 0.1) - R.ROLL_DEC * 0.1)
        self.assertAlmostEqual(R.speed(R.CRUISE, 1.0, 0.0, 0.0, 0.1), R.CRUISE + (R.PUSH_SLOW - R.ROLL_DEC) * 0.1)   # stage 5: slower on
        self.assertLess(R.speed(R.PUSH_TOP, 1.0, 0.0, 0.0, 0.1), R.PUSH_TOP)      # no push at the top: only rolling resistance

    def test_gravity_along_the_slope(self):
        self.assertLess(R.speed(500.0, 0.0, 0.0, 0.5, 0.1), 500.0 - R.G * 0.5 * 0.1 + 1e-6)   # uphill slows
        self.assertGreater(R.speed(0.0, 0.0, 0.0, -0.5, 0.1), 0.0)                       # downhill starts rolling

    def test_brake_and_friction_never_cross_zero(self):
        self.assertEqual(R.speed(10.0, 0.0, 1.0, 0.0, 0.1), 0.0)
        self.assertEqual(R.speed(-10.0, 0.0, 1.0, 0.0, 0.1), 0.0)
        self.assertEqual(R.speed(0.0, 0.0, 0.0, 0.0, 0.1), 0.0)

    def test_rolls_backwards(self):
        self.assertLess(R.speed(-300.0, 0.0, 0.0, 0.0, 0.1), 0.0)


class TurnTest(unittest.TestCase):
    def test_rate_falls_with_speed(self):
        self.assertAlmostEqual(R.turn_rate(0.0, 1.0), R.TURN_MAX)
        self.assertAlmostEqual(R.turn_rate(R.TURN_FADE * 2, -1.0), -R.TURN_MAX * R.TURN_MIN)
        self.assertAlmostEqual(R.turn_rate(-R.TURN_FADE / 2, 1.0), R.TURN_MAX * (1 + R.TURN_MIN) / 2)

    def test_heading_turns_right_around_up(self):
        f = R.heading((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 90.0)
        self.assertTrue(close(f, (0.0, 1.0, 0.0)), f)                 # yaw +90 in Unreal: x towards y (right)

    def test_heading_stays_in_the_plane(self):
        up = R.normal((-0.3, 0.0, 1.0))
        f = R.heading((1.0, 0.0, 0.0), up, 0.0)
        self.assertAlmostEqual(R.dot(f, up), 0.0); self.assertAlmostEqual(R.size(f), 1.0)


class AlignTest(unittest.TestCase):
    def test_moves_towards_the_normal(self):
        n = (-1.0, 0.0, 0.0); a = R.align((0.0, 0.0, 1.0), n, 1 / 60.0)
        self.assertGreater(R.dot(a, n), 0.0); self.assertAlmostEqual(R.size(a), 1.0)
        self.assertTrue(close(R.align((0.0, 0.0, 1.0), n, 1.0), n))  # dt * rate >= 1: there


class AirTest(unittest.TestCase):
    def test_gravity(self):
        self.assertTrue(close(R.air((100.0, 0.0, 0.0), 0.5), (100.0, 0.0, -R.G * 0.5)))

    def test_vert_lock_keeps_the_wall_plane(self):
        lip = (-1.0, 0.0, 0.0)
        v = R.vert_lock((35.0, 4.0, 500.0), lip)
        self.assertTrue(close(v, (-R.VERT_OUT, 4.0, 500.0)), v)

    def test_vert_and_lip(self):
        self.assertTrue(R.is_vert((-1.0, 0.0, 0.0))); self.assertFalse(R.is_vert((0.0, 0.0, 1.0)))
        self.assertTrue(close(R.lip_n((-0.9, 0.0, 0.2)), (-1.0, 0.0, 0.0)))


class LandTest(unittest.TestCase):
    def test_angle(self):
        c = math.cos(math.radians(R.LAND_MAX))
        self.assertTrue(R.land_ok((0.0, 0.0, 1.0), (0.0, 0.0, 1.0)))
        self.assertTrue(R.land_ok((0.0, 0.0, 1.0), (0.0, math.sqrt(1 - c * c) * 0.99, c + 0.002)))
        self.assertFalse(R.land_ok((0.0, 0.0, 1.0), (-1.0, 0.0, 0.0)))

    def test_land_fwd_on_the_surface(self):
        f = R.land_fwd((1.0, 0.0, 0.2), (0.0, 0.0, 1.0), (0.0, 0.0, 1.0))
        self.assertTrue(close(f, R.normal((1.0, 0.0, 0.0))))

    def test_land_fwd_falls_back_to_up(self):
        # board up (0,0,1), heading straight into a wall whose normal is the heading: the heading has no part in the wall plane
        f = R.land_fwd((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))
        self.assertTrue(close(f, (0.0, 0.0, 1.0)))


class OllieTest(unittest.TestCase):
    def test_height_follows_the_charge(self):
        h = lambda c: R.ollie_v(c) ** 2 / (2 * R.G)
        self.assertAlmostEqual(h(0.0), R.OLLIE_MIN); self.assertAlmostEqual(h(R.CHARGE_FULL), R.OLLIE_MAX)
        self.assertAlmostEqual(h(9.0), R.OLLIE_MAX); self.assertLess(h(0.1), h(0.3))
        self.assertAlmostEqual(R.OLLIE_MAX, 60.0)                                      # spec: about 0.6 m

    def test_charge_only_held_on_the_ground(self):
        self.assertAlmostEqual(R.charge(0.1, True, True, 0.05), 0.15)
        self.assertEqual(R.charge(0.49, True, True, 0.05), R.CHARGE_FULL)
        self.assertEqual(R.charge(0.3, False, True, 0.05), 0.0); self.assertEqual(R.charge(0.3, True, False, 0.05), 0.0)

    def test_pop_goes_along_the_boards_up(self):
        up = R.normal((-0.5, 0.0, 1.0)); al = R.normal((1.0, 0.0, 0.5))
        v = R.pop_vel(al, up, 500.0, 0.0)
        self.assertAlmostEqual(R.dot(v, up), R.ollie_v(0.0)); self.assertAlmostEqual(R.dot(v, al), 500.0)


class TrickTest(unittest.TestCase):
    def test_kind_of_the_keys(self):
        k = R.trick_kind
        self.assertEqual((k(0, 0, 1, 0), k(0, 0, 0, 1), k(0, 1, 0, 0), k(1, 0, 0, 0), k(0, 0, 0, 0)),
                         (R.KICKFLIP, R.HEELFLIP, R.SHOVE_IT, R.GRAB, R.KICKFLIP))
        self.assertEqual(k(1, 1, 1, 1), R.SHOVE_IT)                    # A and D cancel, S before W
        self.assertEqual(k(1, 0, 1, 0), R.KICKFLIP)                    # a side wins over W

    def test_grab_holds_while_held(self):
        t = 0.0
        for _ in range(100): t = R.trick_step(R.GRAB, t, True, 0.01)
        self.assertAlmostEqual(t, R.GRAB_IN); self.assertFalse(R.trick_done(R.GRAB, t))
        self.assertAlmostEqual(R.trick_phase(R.GRAB, t), 0.5)
        for _ in range(25): t = R.trick_step(R.GRAB, t, False, 0.01)
        self.assertTrue(R.trick_done(R.GRAB, t))
        self.assertAlmostEqual(R.trick_step(R.KICKFLIP, 0.1, True, 0.01), 0.11)     # a flip does not wait

    def test_no_trick_is_done(self): self.assertTrue(R.trick_done(R.NO_TRICK, 0.0))

    def test_christ_air_holds_while_held(self):
        """0.2.0: held at CHRIST_IN (the middle) while its key is held, then CHRIST_OUT back; done only after the way out."""
        t = 0.0
        for _ in range(100): t = R.trick_step(R.CHRIST, t, True, 0.01)
        self.assertAlmostEqual(t, R.CHRIST_IN); self.assertAlmostEqual(R.trick_phase(R.CHRIST, t), 0.5)
        self.assertFalse(R.trick_done(R.CHRIST, t))
        for _ in range(int(round(R.CHRIST_OUT / 0.01)) - 1): t = R.trick_step(R.CHRIST, t, False, 0.01)
        self.assertFalse(R.trick_done(R.CHRIST, t))
        t = R.trick_step(R.CHRIST, t, False, 0.011); self.assertTrue(R.trick_done(R.CHRIST, t))
        self.assertEqual(R.TRICK_NAMES[R.CHRIST], "christ air")

    def test_christ_air_board_path(self):
        """Under her feet at both ends, at the wrist point held out at the middle (the nose up), the wrist point on christ_wrist
        all the way (the hand holds the same spot of the board), the way out symmetric to the way in."""
        def wrist(ph):
            x, y, z = R.rot_axes(R.deck_rot(R.CHRIST, ph, R.POP_T, False)); w = R.CHRIST_WRIST
            return R.vadd(R.vadd(R.vadd(R.vmul(x, w[0]), R.vmul(y, w[1])), R.vmul(z, w[2])), R.deck_loc(R.CHRIST, ph, R.POP_T))
        for ph in (0.0, 1.0):
            self.assertTrue(close(R.deck_loc(R.CHRIST, ph, R.POP_T), (0.0, 0.0, 0.0), 1e-9), ph)
            self.assertTrue(close(R.deck_rot(R.CHRIST, ph, R.POP_T, False), (0.0, 0.0, 0.0), 1e-9), ph)
        self.assertTrue(close(wrist(0.5), R.CHRIST_HOLD, 1e-6))
        self.assertTrue(close(R.deck_rot(R.CHRIST, 0.5, R.POP_T, False), R.CHRIST_ROT, 1e-9))
        self.assertGreater(R.rot_axes(R.CHRIST_ROT)[0][2], 0.95)                         # the nose up
        for ph in (0.1, 0.2, 0.3, 0.4):
            self.assertTrue(close(wrist(ph), R.christ_wrist(ph), 1e-6), ph)
            self.assertTrue(close(R.deck_loc(R.CHRIST, ph, R.POP_T), R.deck_loc(R.CHRIST, 1.0 - ph, R.POP_T), 1e-6), ph)
        # till the grab the board only rises towards her hand (no turn); flipped it turns round its own up only
        self.assertTrue(close(R.deck_loc(R.CHRIST, R.CHRIST_GRAB / 2.0, R.POP_T), (0.0, 0.0, R.CHRIST_LIFT), 1e-9))
        a = R.rot_axes(R.deck_rot(R.CHRIST, 0.4, R.POP_T, False)); b = R.rot_axes(R.deck_rot(R.CHRIST, 0.4, R.POP_T, True))
        self.assertTrue(close(b[0], R.vmul(a[0], -1.0), 1e-6) and close(b[2], a[2], 1e-6))

    def test_deck_rest_at_both_ends(self):
        for k in (R.KICKFLIP, R.HEELFLIP, R.SHOVE_IT, R.GRAB):
            self.assertTrue(close(R.deck_loc(k, 0.0, R.POP_T), (0.0, 0.0, 0.0), 1e-9), k)
            self.assertTrue(close(R.deck_loc(k, 1.0, R.POP_T), (0.0, 0.0, 0.0), 1e-9), k)
        self.assertTrue(close(R.deck_rot(R.KICKFLIP, 1.0, R.POP_T, False), (360.0, 0.0, 0.0)))
        self.assertTrue(close(R.deck_rot(R.HEELFLIP, R.CATCH, R.POP_T, False), (-360.0, 0.0, 0.0)))
        self.assertTrue(close(R.deck_rot(R.SHOVE_IT, 1.0, R.POP_T, False), (0.0, 0.0, 180.0)))

    def test_flip_rises_towards_her_feet(self):
        for k, lift in ((R.KICKFLIP, R.FLIP_LIFT), (R.SHOVE_IT, R.SHOVE_LIFT)):     # the pivot goes up by the lift, the board turns about it
            r, loc = R.deck_rot(k, R.CATCH / 2, R.POP_T, False), R.deck_loc(k, R.CATCH / 2, R.POP_T)
            x, y, z = R.rot_axes(r); c = R.FLIP_PIVOT
            self.assertTrue(close(R.vadd(R.vadd(R.vmul(x, c[0]), R.vmul(z, c[2])), loc), (0.0, 0.0, c[2] + lift), 1e-9), k)
        self.assertAlmostEqual(R.deck_loc(R.GRAB, 0.5, R.POP_T)[2], R.GRAB_LIFT)

    def test_pop_turns_about_the_back_foot(self):
        for pt in (0.05, R.POP_T / 2, 0.25):
            r = R.deck_rot(R.NO_TRICK, 0.0, pt, False); loc = R.deck_loc(R.NO_TRICK, 0.0, pt)
            x, y, z = R.rot_axes(r)
            c = R.POP_PIVOT
            moved = R.vadd(R.vadd(R.vmul(x, c[0]), R.vmul(z, c[2])), loc)
            self.assertTrue(close(moved, c, 1e-9), pt)
            self.assertGreater(r[1], 0.0)                              # the nose up
        self.assertAlmostEqual(R.deck_rot(R.NO_TRICK, 0.0, R.POP_T / 2, False)[1], R.POP_PITCH)

    def test_flipped_model_turns_the_same_in_the_world(self):
        for k, ph, pt in ((R.NO_TRICK, 0.0, 0.1), (R.KICKFLIP, 0.3, R.POP_T), (R.SHOVE_IT, 0.4, R.POP_T)):
            a, b = R.rot_axes(R.deck_rot(k, ph, pt, False)), R.rot_axes(R.deck_rot(k, ph, pt, True))
            for i in range(3): self.assertTrue(close(R.vmul(a[i], -1.0 if i < 2 else 1.0), b[i], 1e-9), (k, i))

    def test_axes_are_unreals(self):
        x, y, z = R.rot_axes((0.0, 0.0, 90.0)); self.assertTrue(close(x, (0.0, 1.0, 0.0)))     # yaw: x to y
        x, y, z = R.rot_axes((0.0, 90.0, 0.0)); self.assertTrue(close(x, (0.0, 0.0, 1.0)))     # pitch: nose up
        x, y, z = R.rot_axes((90.0, 0.0, 0.0)); self.assertTrue(close(y, (0.0, 0.0, -1.0)))    # roll: right side down


class SpinLandTest(unittest.TestCase):
    def test_spin(self):
        f = (1.0, 0.0, 0.0)
        for _ in range(10): f = R.spin(f, (0.0, 0.0, 1.0), 1.0, 0.01)
        self.assertGreater(f[1], 0.6)                                   # D turns right (x towards y)
        for _ in range(35): f = R.spin(f, (0.0, 0.0, 1.0), 1.0, 0.01)
        self.assertTrue(close(f, (-1.0, 0.0, 0.0), 1e-6), f)           # 400 deg/s: 180 deg in 0.45 s

    def test_landing_heading(self):
        n = (0.0, 0.0, 1.0); v = lambda deg: (600.0 * math.cos(math.radians(deg)), 600.0 * math.sin(math.radians(deg)), -300.0)
        f = (1.0, 0.0, 0.0)
        self.assertTrue(R.land_yaw_ok(f, v(34.0), n)); self.assertFalse(R.land_yaw_ok(f, v(36.0), n))
        self.assertTrue(R.land_yaw_ok(f, v(180.0 - 34.0), n))          # fakie
        self.assertFalse(R.land_yaw_ok(f, v(90.0), n))
        self.assertTrue(R.land_yaw_ok(f, (0.0, 90.0, -500.0), n))      # slow over the surface

    def test_hard_landing(self):
        self.assertTrue(R.hard_land((300.0, 0.0, -R.HARD_LAND), (0.0, 0.0, 1.0)))
        self.assertFalse(R.hard_land((300.0, 0.0, -R.HARD_LAND + 1.0), (0.0, 0.0, 1.0)))


class CrouchTest(unittest.TestCase):
    def test_crouch(self):
        self.assertEqual(R.crouch(0.0, 0.0), 0.0); self.assertEqual(R.crouch(R.CROUCH_TO + 500.0, 0.0), R.CROUCH_SPEED)
        self.assertEqual(R.crouch(-R.CROUCH_TO, 0.0), R.CROUCH_SPEED); self.assertEqual(R.crouch(0.0, R.CHARGE_FULL), 1.0)
        self.assertEqual(R.crouch(R.CROUCH_FROM, 0.0), 0.0)

    def test_level_with_hysteresis(self):
        L = R.crouch_level
        self.assertEqual((L(0, 0.3), L(0, 0.36), L(1, 0.16), L(1, 0.14), L(1, 0.84), L(1, 0.86), L(2, 1.0)), (0, 1, 1, 0, 1, 2, 2))
        self.assertEqual(L(0, 1.0), 2)


class ThrowLiftTest(unittest.TestCase):
    """2026-12-16: thrown off among zombies, the ceiling line hit a zombie (the game's CharacterMesh blocks Visibility) right over the
    board; her capsule centre went below the board and she fell through the floor. Her capsule bottom never goes below the board."""
    HH = 88.0
    def floor(self): return self.HH + R.EXIT_LIFT_CM

    def test_open_sky(self):
        self.assertEqual(R.throw_lift(False, 0.0, self.HH), R.THROW_LIFT)

    def test_high_ceiling_keeps_the_full_lift(self):
        self.assertEqual(R.throw_lift(True, 500.0, self.HH), R.THROW_LIFT)

    def test_ceiling_just_over_her_lowers_her(self):
        self.assertAlmostEqual(R.throw_lift(True, self.HH + 97.0, self.HH), 97.0)

    def test_a_zombie_over_the_board_never_puts_her_into_the_floor(self):
        for dz in (5.0, 0.0, 40.0, self.HH):           # 5: the line started inside a zombie's body (hit at its start)
            self.assertEqual(R.throw_lift(True, dz, self.HH), self.floor(), dz)


class FallHurtTest(unittest.TestCase):
    """0.2.0 Task 5: the share of her maximum health a fall costs (Falls hurt Jodi)."""
    def test_values(self):
        self.assertEqual((R.FALL_HURT_STUMBLE, R.FALL_HURT_MIN, R.FALL_HURT_MAX), (0.03, 0.08, 0.25))

    def test_no_crash_costs_nothing(self):
        for s in (0.0, 900.0, 3000.0): self.assertEqual(R.fall_hurt(0, s), 0.0)

    def test_stumble_is_flat(self):
        for s in (0.0, R.WALL_FALL, 599.0, 2000.0): self.assertEqual(R.fall_hurt(1, s), R.FALL_HURT_STUMBLE)

    def test_hard_fall_grows_with_the_speed(self):
        self.assertAlmostEqual(R.fall_hurt(2, R.HARD_FALL), R.FALL_HURT_MIN)
        self.assertAlmostEqual(R.fall_hurt(2, R.PUSH_TOP), R.FALL_HURT_MAX)
        self.assertAlmostEqual(R.fall_hurt(2, 5000.0), R.FALL_HURT_MAX)
        self.assertAlmostEqual(R.fall_hurt(2, 0.0), R.FALL_HURT_MIN)          # clamped below HARD_FALL
        mid = (R.HARD_FALL + R.PUSH_TOP) / 2.0
        self.assertAlmostEqual(R.fall_hurt(2, mid), (R.FALL_HURT_MIN + R.FALL_HURT_MAX) / 2.0)
        self.assertAlmostEqual(R.fall_hurt(2, -R.PUSH_TOP), R.FALL_HURT_MAX)   # speed as a size


class RagUpTest(unittest.TestCase):
    """0.2.0 Task 6: when her ragdoll gets up (the game's get-up): lying at least RAG_MIN, then once her pelvis is slower than
    RAG_REST and the game's Can I Stand says yes; after RAG_MAX in any case (never stuck lying)."""
    def test_never_before_rag_min(self):
        self.assertFalse(R.rag_up(R.RAG_MIN - 0.01, 0.0, True))

    def test_rests_and_can_stand(self):
        self.assertTrue(R.rag_up(R.RAG_MIN, 0.0, True))
        self.assertFalse(R.rag_up(R.RAG_MIN + 1.0, R.RAG_REST + 1.0, True))   # still sliding
        self.assertFalse(R.rag_up(R.RAG_MIN + 1.0, 0.0, False))               # no room to stand

    def test_rag_max_in_any_case(self):
        self.assertTrue(R.rag_up(R.RAG_MAX, 500.0, False))
        self.assertLess(R.RAG_MIN, R.RAG_MAX)


class RagTryTest(unittest.TestCase):
    """Review fix: when to try the get-up (Update Actor Location for Ragdoll, then the game's Can I Stand): lying still after RAG_MIN,
    or RAG_MAX reached."""
    def test_try(self):
        self.assertFalse(R.rag_try(R.RAG_MIN - 0.01, 0.0))
        self.assertTrue(R.rag_try(R.RAG_MIN, 0.0))
        self.assertFalse(R.rag_try(R.RAG_MIN + 1.0, R.RAG_REST))
        self.assertTrue(R.rag_try(R.RAG_MAX, 900.0))

    def test_up_needs_the_try(self):
        for t in (0.0, 1.0, R.RAG_MIN, 3.0, R.RAG_MAX):
            for ps in (0.0, R.RAG_REST + 5.0):
                for cs in (False, True):
                    if R.rag_up(t, ps, cs): self.assertTrue(R.rag_try(t, ps))


class KitCasesTest(unittest.TestCase):
    def test_every_function_has_cases(self):
        cases = R.kit_cases()
        self.assertEqual({c[0] for c in cases}, set(R.BP_FUNCS))
        for fn, args, want in cases: self.assertEqual(len(args), len(R.BP_FUNCS[fn][1]), fn)

    def test_types(self):
        self.assertTrue(all(t in ("float", "bool", "vector", "int") for _, ps, o in R.BP_FUNCS.values() for _, t in ps + [("o", o)]))


if __name__ == "__main__":
    unittest.main()


class TopSpeedTest(unittest.TestCase):
    """2026-12-19: the slider "Top speed" (board TopSpeed): pushing stops at top; below CRUISE the quick push ends there; followers
    want at most top + AP_BAND."""
    def test_push_stops_at_top(self):
        for top in (600.0, 1000.0, 1800.0, 2500.0):
            self.assertLess(R.speed(top, 1.0, 0.0, 0.0, 0.1, top), top)                       # no push at the top
            self.assertGreater(R.speed(top - 50.0, 1.0, 0.0, 0.0, 0.1, top), top - 50.0)     # still pushing below it
    def test_low_top_ends_the_quick_push(self):
        self.assertAlmostEqual(R.speed(500.0, 1.0, 0.0, 0.0, 0.1, 800.0), 500.0 + (R.PUSH_ACC - R.ROLL_DEC) * 0.1)
        self.assertLess(R.speed(800.0, 1.0, 0.0, 0.0, 0.1, 800.0), 800.0)
    def test_default_is_push_top(self):
        for s in (0.0, 999.0, 1500.0, 1800.0):
            self.assertEqual(R.speed(s, 1.0, 0.0, 0.0, 0.1), R.speed(s, 1.0, 0.0, 0.0, 0.1, R.PUSH_TOP))
    def test_follower_wants_at_most_top(self):
        w = R.ap_want((0.0, 0.0, 0.0), (5000.0, 0.0, 0.0), (1.0, 0.0, 0.0), 1800.0, 700.0)
        self.assertEqual(w, 700.0 + R.AP_BAND)
