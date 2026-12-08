"""Offline tests for the parts that don't need Fusion or Windows."""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "SpaceMouse2D"))
import hid_reader as h  # noqa: E402
import navigator as n   # noqa: E402


def rep(rid, a, b, c):
    return bytes([rid]) + struct.pack('<hhh', a, b, c)


# HID parsing and button edges
assert h.parse_report(rep(1, 350, -350, 175)) == ('axes', (1.0, 1.0, -0.5))
r = h.SpaceExplorerReader('x')
r.process(bytes([3, 0, 0b100]))      # FIT down
r.process(bytes([3, 0, 0b100]))      # held: no new press
r.process(bytes([3, 0, 0b1000100]))  # BTN_2D added
assert r.snapshot()[1] == ['FIT', 'BTN_2D']
assert h.parse_report(rep(2, 1, 2, 3)) is None      # rotation ignored

# curves and mapping (object mode: push right -> camera left, pull up -> camera down,
# push forward -> zoom out)
assert n.shape(0.05, 0.06, 1.6) == 0 and n.shape(1.0, 0.06, 1.6) == 1.0
assert n.map_axes((1, 0, 0))[0] == -1
assert n.map_axes((0, 0, 1))[1] == -1
assert n.map_axes((0, 1, 0))[2] == -1
assert n.map_axes((1, 1, 1), 'camera') == (1, 1, 1)

# notch scheduler: full push at 3/s for 2 s -> ~6 notches, first one quickly
ns = n.NotchScheduler(3.0, 0.7)
times, t = [], 0.0
for _ in range(250):
    t += 0.008
    k = ns.update(1.0, 0.008)
    times += [t] * k
assert len(times) == 6, times
assert times[0] < 0.11, times[0]                    # first notch after ~0.1 s, not 0.33 s
gaps = [b - a for a, b in zip(times, times[1:])]
assert max(gaps) - min(gaps) < 0.01, gaps           # evenly spaced
assert ns.update(0.0, 0.008) == 0 and ns.acc == 0   # let go: no stray notch
assert ns.update(-1.0, 0.06) == 0 and ns.update(-1.0, 0.06) == -1   # reverse: fresh lead
print("all tests passed")
