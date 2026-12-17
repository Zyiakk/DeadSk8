"""The board's measure table in metres: x ahead (nose), y right, z up, origin on the ground in the middle between the four wheels.
The one source for the wheel contacts the traces start from, the seat, the camera and the trace lengths; the board's shapes (deck,
trucks, wheels) are in model.py, which stands on CONTACTS and SEAT.
Plain Python (the Blender script, the editor scripts, the generators and the simulation read it)."""

CONTACTS = [(0.18, -0.095, 0.0), (0.18, 0.095, 0.0), (-0.18, -0.095, 0.0), (-0.18, 0.095, 0.0)]   # where the wheels touch
SEAT = (0.0, 0.0, 0.101)     # deck top: her mesh origin (feet) goes here
ARM_PIVOT = (0.0, 0.0, 1.2)  # the camera arm's pivot (her chest)
ARM_LEN = 3.5                # camera arm length
CENTER_Z = 0.15              # height over the ground of the line that looks for walls ahead
NOSE = 0.40                  # that line reaches this far past the travelled step (half the deck)
TRACE_UP = 0.30              # wheel traces start this far above the contact along the board's up ...
TRACE_DOWN = 0.40            # ... and end this far below it
AIR_CLEAR = 0.05             # in flight the line along the path starts this far above the wheels (off the surface just left)
EXIT_LIFT = 0.05             # she is set down this far above her capsule half height over the board


def bounds():
    """((x0, x1), (y0, y1), (z0, z1)) of the whole board (model.bounds())."""
    from . import model
    return model.bounds()


def cm(v): return tuple(float(x) * 100.0 for x in v)
