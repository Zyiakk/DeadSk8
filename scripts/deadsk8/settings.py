"""Keys and constants of calling, camera and the diagnostic panel. Stage 2: the keys are settings (AltUI page, SG_DeadSk8); KEY_CALL
and KEY_DIAG are their defaults."""
KEY_CALL = "J"            # call the board / get off (spec; free in the game and in our mods, checked 2026-12-14)
KEY_DIAG = "F6"           # diagnostic panel on / off (F7, F8 belong to an earlier map's diagnostics, F9 is the game's screenshot);
                          # play test 3: only for us - the key works only while DIAG_FILE exists (internal design notes)
DIAG_FILE = "DeadSk8/Panel.txt"   # under Saved/SaveGames/; any content. No player has it: the panel is unreachable for them
KEY_PUSH, KEY_BRAKE, KEY_LEFT, KEY_RIGHT = "W", "S", "A", "D"
KEY_POP, KEY_TRICK = "SpaceBar", "LeftMouseButton"     # stage 3: hold to charge, release to pop; in the air the trick (fixed keys for now)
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
KEY_GRIND = "RightMouseButton"   # a fresh press on the ground: grind an edge in reach, else a manual; held in the air: grind (fixed key for now)
