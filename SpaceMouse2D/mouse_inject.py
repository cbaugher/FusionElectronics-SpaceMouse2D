"""Mouse input for Fusion's main window (Windows, ctypes only).

Pan and zoom are sent as window messages straight to Fusion, so Fusion pans
and zooms natively and the real cursor never moves. The one exception is a
1 px real-input "nudge" before each new pan (see VirtualMouse).
"""

import ctypes
import math
import os
import time
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)

WM_MOUSEMOVE, WM_MBUTTONDOWN, WM_MBUTTONUP, WM_MOUSEWHEEL = 0x0200, 0x0207, 0x0208, 0x020A
MK_MBUTTON = 0x0010
WHEEL_NOTCH = 120
GA_ROOT, GA_ROOTOWNER = 2, 3

INPUT_MOUSE = 0
MOUSEEVENTF_MOVE, MOUSEEVENTF_VIRTUALDESK, MOUSEEVENTF_ABSOLUTE = 0x0001, 0x4000, 0x8000
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 76, 77, 78, 79
REAL_BUTTONS = (0x01, 0x02, 0x04, 0x05, 0x06)   # left, right, middle, X1, X2


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("_pad", ctypes.c_byte * 32)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
user32.WindowFromPoint.argtypes = [wintypes.POINT]
user32.WindowFromPoint.restype = wintypes.HWND
user32.ScreenToClient.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.PostMessageW.restype = wintypes.BOOL
user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short

_PID = os.getpid()


# --------------------------------------------------------------------------- helpers
def _lp(x, y):
    return (int(y) & 0xFFFF) << 16 | (int(x) & 0xFFFF)


def cursor_pos():
    p = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def point_in_rect(pt, rect, margin=0):
    l, t, r, b = rect
    return l + margin <= pt[0] <= r - margin and t + margin <= pt[1] <= b - margin


def real_button_down():
    """True while any PHYSICAL mouse button is held (posted messages don't count)."""
    return any(user32.GetAsyncKeyState(vk) & 0x8000 for vk in REAL_BUTTONS)


def fusion_main_if_foreground():
    """(hwnd, rect) of Fusion's MAIN window when any Fusion window is active,
    including a tool dialog (a dialog's root owner is the main window).
    None when another program is active."""
    fg = user32.GetForegroundWindow()
    if not fg:
        return None
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(fg, ctypes.byref(pid))
    if pid.value != _PID:
        return None
    main = user32.GetAncestor(fg, GA_ROOTOWNER) or fg
    r = wintypes.RECT()
    user32.GetWindowRect(main, ctypes.byref(r))
    return main, (r.left, r.top, r.right, r.bottom)


def resolve_target(anchor="cursor"):
    """Messages always go to Fusion's MAIN window: a posted message reaches it
    even under a dialog, and focus doesn't matter. They act at the real
    cursor when it's over the main window itself (so a part being moved stays
    under it), otherwise at the main window's center (for example when the
    cursor is over a tool dialog).
    Returns (hwnd, (screen_x, screen_y), (client_x, client_y)) or None."""
    m = fusion_main_if_foreground()
    if not m:
        return None
    hwnd, (l, t, r, b) = m
    cur = cursor_pos()
    over_main = False
    if anchor == "cursor" and point_in_rect(cur, (l, t, r, b), 10):
        hit = user32.WindowFromPoint(wintypes.POINT(*cur))
        over_main = bool(hit) and user32.GetAncestor(hit, GA_ROOT) == hwnd
    sx, sy = cur if over_main else ((l + r) // 2, (t + b) // 2)
    p = wintypes.POINT(sx, sy)
    user32.ScreenToClient(hwnd, ctypes.byref(p))
    return hwnd, (sx, sy), (p.x, p.y)


def _real_move_to(x, y):
    """Real-input move to screen pixel (x, y), exact (no pointer acceleration)."""
    vx = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
    vy = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
    vw = max(1, user32.GetSystemMetrics(SM_CXVIRTUALSCREEN))
    vh = max(1, user32.GetSystemMetrics(SM_CYVIRTUALSCREEN))
    nx = ((x - vx) * 65536 + vw // 2) // vw     # lands on the pixel's center
    ny = ((y - vy) * 65536 + vh // 2) // vh
    inp = INPUT(type=INPUT_MOUSE)
    inp.u.mi = MOUSEINPUT(nx, ny, 0, MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK, 0, 0)
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def real_nudge():
    """1 px real-input move and straight back, like touching the mouse.
    The cursor ends exactly where it was."""
    x, y = cursor_pos()
    _real_move_to(x + 1, y)
    _real_move_to(x, y)
    if cursor_pos() != (x, y):       # guard against rounding
        user32.SetCursorPos(x, y)


# --------------------------------------------------------------------------- virtual mouse
class VirtualMouse:
    """One gesture's virtual mouse: a middle-button drag for panning and wheel
    notches for zooming, posted to Fusion's main window at the same spot.

    * Before each new press: a 1 px real-input nudge, then a short wait.
      Fusion resets where a drag starts only from real mouse input; without
      the nudge the board snaps when a new pan starts. The wait is needed
      because Windows hands Fusion posted messages before real input, so an
      immediate press would overtake the nudge.
    * The middle button only goes down once there are at least min_px of
      motion, so a gesture never becomes a middle *click* (which some tools,
      such as Move, may use for mirroring).
    * While the button is held Fusion captures the drag, so coordinates may
      run far outside the window.
    * user_input() reports real mouse movement or clicks so the caller can
      give way at once.
    """

    def __init__(self, anchor="cursor", nudge_wait_s=0.05, min_px=4, yield_tolerance=2,
                 limit_px=20000, log=None):
        self.anchor = anchor
        self.nudge_wait_s = nudge_wait_s
        self.min_px = min_px
        self.yield_tolerance = yield_tolerance
        self.limit_px = limit_px
        self.log = log
        self.active = False
        self.pressed = False
        self.target = None
        self._real = None
        self._nudged = False
        self._ready_at = 0.0
        self._pending = [0.0, 0.0]
        self._x = self._y = 0.0
        self._sent = None
        self._press_at = None

    def begin(self):
        self.target = resolve_target(self.anchor)
        self._real = cursor_pos()
        self._pending = [0.0, 0.0]
        self.active = self.target is not None
        if self.log and self.active:
            self.log("begin: target=%s real=%s" % (self.target, self._real))
        return self.active

    def user_input(self):
        """Real mouse moved, or a real mouse button is pressed."""
        if not self.active or self._real is None:
            return False
        if real_button_down():
            return True
        cx, cy = cursor_pos()
        return (abs(cx - self._real[0]) > self.yield_tolerance or
                abs(cy - self._real[1]) > self.yield_tolerance)

    def _post(self, msg, wparam, x, y):
        user32.PostMessageW(self.target[0], msg, wparam, _lp(x, y))

    def _press(self):
        cx, cy = self.target[2]
        self._x, self._y = float(cx), float(cy)
        self._post(WM_MBUTTONDOWN, MK_MBUTTON, cx, cy)
        self._sent = self._press_at = (cx, cy)
        self.pressed = True
        self._nudged = False        # the next press gets a fresh nudge
        if self.log:
            self.log("MDOWN at client %s" % ((cx, cy),))

    def pan(self, dx, dy):
        if not self.active:
            return
        if not self.pressed:
            if not self._nudged:
                real_nudge()
                self._real = cursor_pos()
                self._nudged = True
                self._ready_at = time.perf_counter() + self.nudge_wait_s
                if self.log:
                    self.log("nudge at %s" % (self._real,))
                return
            if time.perf_counter() < self._ready_at:
                return
            self._pending[0] += dx
            self._pending[1] += dy
            if math.hypot(*self._pending) < self.min_px:
                return
            self._press()
            dx, dy = self._pending
            self._pending = [0.0, 0.0]
        self._x += dx
        self._y += dy
        cx, cy = self._press_at
        if abs(self._x - cx) > self.limit_px or abs(self._y - cy) > self.limit_px:
            self.end()              # practically never
            return
        p = (int(round(self._x)), int(round(self._y)))
        if p != self._sent:
            self._post(WM_MOUSEMOVE, MK_MBUTTON, *p)
            self._sent = p

    def zoom_notches(self, n):
        """n whole notches; + = zoom in. In Fusion's 2D editors the wheel
        toward you (negative delta) zooms in, so the sign is flipped here.
        For WM_MOUSEWHEEL the position is in screen coordinates."""
        if self.active and n:
            hwnd, (sx, sy), _ = self.target
            user32.PostMessageW(hwnd, WM_MOUSEWHEEL, (-n * WHEEL_NOTCH & 0xFFFF) << 16, _lp(sx, sy))

    def end(self):
        if not self.active:
            return
        if self.pressed:
            self._post(WM_MBUTTONUP, 0, *self._sent)
            self.pressed = False
            if self.log:
                self.log("MUP at client %s (moved %+d,%+d)" % (self._sent,
                         self._sent[0] - self._press_at[0], self._sent[1] - self._press_at[1]))
            # Tell Fusion where the real cursor is again, so a part being
            # moved returns under it.
            m = fusion_main_if_foreground()
            real = cursor_pos()
            if m and point_in_rect(real, m[1]):
                p = wintypes.POINT(*real)
                user32.ScreenToClient(self.target[0], ctypes.byref(p))
                self._post(WM_MOUSEMOVE, 0, p.x, p.y)
        self.active = False
        self._pending = [0.0, 0.0]
