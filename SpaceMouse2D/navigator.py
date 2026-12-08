"""Motion math, kept free of Fusion and Windows imports so it can be tested."""

import math

AXES = ("x", "y", "z")


def shape(value, deadzone, exponent):
    """Deadzone, rescale to 0..1 past it, then a power curve for fine control."""
    a = abs(value)
    if a <= deadzone:
        return 0.0
    a = min(1.0, (a - deadzone) / (1.0 - deadzone))
    return math.copysign(a ** exponent, value)


def map_axes(axes, mode="object", axis_map=None, inverts=(False, False, False)):
    """Turn device axes into view motion.

    axes: (x, y, z) device values. x = cap right, y = cap pushed forward,
    z = cap pulled up (pyspacemouse sign convention).
    axis_map: which device axis drives horizontal pan, vertical pan and zoom.
    The default matches 3DxWare's 3D layout: x pans sideways, up/down pans
    vertically, forward/back zooms.

    Returns (cam_dx, cam_dy, zoom_in): how the view center moves (+ = right/up)
    and how fast to zoom in (+ = in).

    In object mode the drawing follows the cap, so the camera moves the other
    way and pushing the cap away zooms out. In camera mode the view follows it.
    """
    m = {"pan_x": "x", "pan_y": "z", "zoom": "y"}
    if axis_map:
        m.update(axis_map)
    v = dict(zip(AXES, axes))
    sign = -1.0 if mode == "object" else 1.0
    out = [sign * v[m["pan_x"]], sign * v[m["pan_y"]], sign * v[m["zoom"]]]
    return tuple(-o if inv else o for o, inv in zip(out, inverts))


class Smoother:
    """First-order low-pass on velocity: removes sensor jitter and gives a
    short ease-in/ease-out instead of an instant start and stop."""

    def __init__(self, tau):
        self.tau = max(0.0, tau)
        self.v = [0.0, 0.0, 0.0]

    def reset(self):
        self.v = [0.0, 0.0, 0.0]

    def update(self, target, dt):
        a = 1.0 if self.tau <= 0 else 1.0 - math.exp(-dt / self.tau)
        self.v = [v + (t - v) * a for v, t in zip(self.v, target)]
        self.v = [0.0 if abs(v) < 1e-3 and t == 0 else v for v, t in zip(self.v, target)]
        return tuple(self.v)

    def moving(self):
        return any(self.v)


class NotchScheduler:
    """Turns a zoom speed (-1..1) into whole wheel notches, evenly spaced.

    * Full push gives max_rate notches per second; less push, proportionally
      fewer (after the zoom response curve).
    * The first notch of a push comes quickly (lead = fraction of a notch
      already "charged"), so zoom feels responsive instead of waiting a
      whole notch interval.
    * Letting go, or reversing, discards the partial notch, so there are
      never stray notches after you stop.
    """

    def __init__(self, max_rate=3.0, lead=0.7):
        self.max_rate = max_rate
        self.lead = lead
        self.acc = 0.0
        self.sign = 0

    def reset(self):
        self.acc = 0.0
        self.sign = 0

    def update(self, speed, dt):
        """Returns the whole notches to send now (+ = zoom in)."""
        if not speed:
            self.reset()
            return 0
        s = 1 if speed > 0 else -1
        if s != self.sign:
            self.sign = s
            self.acc = s * self.lead
        self.acc += speed * self.max_rate * dt
        n = int(self.acc)          # truncates toward zero
        self.acc -= n
        return n
