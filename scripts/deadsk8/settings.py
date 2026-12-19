"""Keys and constants of calling, camera and the diagnostic panel. Stage 2: the keys are settings (AltUI page, SG_DeadSk8); KEY_CALL
and KEY_DIAG are their defaults."""
KEY_CALL = "J"            # call the board / get off (spec; free in the game and in our mods, checked 2026-12-14)
KEY_DIAG = "F6"           # diagnostic panel on / off (F7, F8 belong to an earlier map's diagnostics, F9 is the game's screenshot);
                          # play test 3: only for us - the key works only while DIAG_FILE exists (internal design notes)
DIAG_FILE = "DeadSk8/Panel.txt"   # under Saved/SaveGames/; any content. No player has it: the panel is unreachable for them
# 0.2.0: the board keys are settings too (AltUI Key fields, SG_DeadSk8; ui.KEY_FIELDS); these are their defaults (= 0.1.0)
KEY_PUSH, KEY_BRAKE, KEY_LEFT, KEY_RIGHT = "W", "S", "A", "D"
KEY_POP, KEY_TRICK = "SpaceBar", "LeftMouseButton"     # stage 3: hold to charge, release to pop; in the air the trick
KEY_TILT = "LeftShift"    # play test 2: held in the air, W / S pitch and A / D roll the board (the game's Run; its input is off on the board)
SPAWN_TRACE = 300.0       # cm down from her capsule centre to find the ground for the board
SPAWN_LIFT = 1.0          # cm above that hit
LOOK_PITCH = (-60.0, 20.0)    # camera pitch limits while riding
CAM_PITCH0 = -15.0        # camera pitch when she gets on
CAM_FOLLOW = 3.0          # RInterpTo speed: without mouse input the camera turns to the board's heading
CAM_FOLLOW_MIN = 0.3      # ... only while the heading's horizontal length is at least this (not on a vert wall)
DIAG_REFRESH = 0.1        # s between panel updates
# stage 1
SPAWN_AHEAD = 30.0        # cm: a new board's centre this far ahead of her, its +Y along her facing (she steps on from the heel side)
STEP_SIDE = 30.0          # cm: a clean step-off sets her down this far on the board's heel side (-Y)
THROW_LIFT = 100.0        # cm: thrown off, her capsule centre starts this far above the board (less under a ceiling)
CAM_IDLE = 1.0            # s without mouse input before the camera turns to the heading
# stage 2
KEY = "struct:/Script/InputCore.Key"
SAVE_SOON = 0.25          # s after the last colour change from AltUI's palette until it is saved (it arrives while the player picks)
# stage 4
KEY_GRIND = "RightMouseButton"   # a fresh press on the ground: grind an edge in reach, else a manual; held in the air: grind
# 0.2.0
KEY_CHRIST = "Q"          # Christ Air (held in the air)
TURN_PCT_RANGE = (50.0, 300.0)   # slider "Turning (%)": the carve turn rate in percent (saved so); the board's TurnMul = value / 100
TURN_PCT_STEP = 10.0
TURN_PCT_DEFAULT = 100.0          # = 0.1.0
TOP_MS_RANGE = (6.0, 25.0)       # 2026-12-19 slider "Top speed (m/s)": how fast pushing gets her (saved in m/s); the board's TopSpeed
TOP_MS_STEP = 1.0                # = value * 100 cm/s (ride.speed's top). Small maps: lower. Followers take Jodi's value (Escort Turn)
TOP_MS_DEFAULT = 18.0            # = ride.PUSH_TOP / 100 (0.1.0 and 0.2.0 before the slider)
# 2026-12-18: the board camera. Mouse wheel while Jodi rides her board (never a follower's), only without a mouse cursor (AltUI's
# panel and the game's menus show one): the factor CamZoom on the arm length (board.ARM_LEN), as AltUI's wheel zoom on foot
# (gen_manager_ui.f_play_zoom: PLAY_DIST_STEP, PLAY_DIST_MIN/MAX). Saved in SG_DeadSk8 (Save Soon), applied at once on the next mount.
WHEEL_AXIS = "MouseWheelAxis"     # GetInputAnalogKeyState: this frame's notches, up positive. The game reads it only as IA_Zoom in
                                  # its own photo cameras and panels, never in Jodi's view or her weapons (AltUI notes 2026-10-24)
CAM_ZOOM_STEP = 1.15      # factor per notch; wheel up = closer (factor ** -notches)
CAM_ZOOM_RANGE = (0.3, 4.0)       # 105 cm .. 14 m at ARM_LEN 3.5 m
CAM_ZOOM_SNAP = 0.02      # within this of 1.0 it snaps back to exactly 1.0 (the same notches up and down: no drift)
CAM_ZOOM_DEFAULT = 1.0    # = 0.1.0 (ARM_LEN)
CAM_ZOOM_GLIDE = 10.0     # FInterpTo speed of the arm towards the new length (Helm)


def cam_zoom_next(zoom, notches):
    """Python reference of Cam Zoom (BP_DS_Caller): the factor after this frame's wheel notches (up positive = closer)."""
    z = min(max(zoom * CAM_ZOOM_STEP ** (-notches), CAM_ZOOM_RANGE[0]), CAM_ZOOM_RANGE[1])
    return 1.0 if abs(z - 1.0) <= CAM_ZOOM_SNAP else z
