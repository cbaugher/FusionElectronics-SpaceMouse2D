"""Reads a 3Dconnexion Space Explorer through hidapi.dll using ctypes.

No pip packages are needed: ctypes is part of Python, and hidapi.dll
(x64) sits next to this file.

Report layout (same as pyspacemouse's devices.toml for SpaceExplorer):
  report 1: translation x, y, z  (int16 little-endian, bytes 1-6)
  report 2: rotation             (not used)
  report 3: buttons              (bitmask, bytes 1-2)
"""

import collections
import ctypes
import threading

VENDOR_ID = 0x046D
PRODUCT_ID = 0xC627  # Space Explorer

AXIS_SCALE = 350.0

# Bit index (byte1 bits 0-7, then byte2 bits 0-7) -> button name.
BUTTON_NAMES = {
    0: "BTN_1", 1: "BTN_2", 2: "T", 3: "L", 4: "R", 5: "F", 6: "ESC", 7: "ALT",
    8: "SHIFT", 9: "CTRL", 10: "FIT", 11: "PANEL", 12: "PLUS", 13: "MINUS",
    14: "BTN_2D",
}


def _i16(lo, hi):
    v = lo | (hi << 8)
    return v - 0x10000 if v >= 0x8000 else v


def parse_report(data):
    """Return ('axes', (x, y, z)), ('buttons', mask) or None.

    Axes are scaled to roughly -1..+1. Signs follow pyspacemouse:
    x as reported, y and z negated.
    """
    if len(data) < 3:
        return None
    rid = data[0]
    if rid == 1 and len(data) >= 7:
        a = _i16(data[1], data[2]) / AXIS_SCALE
        b = _i16(data[3], data[4]) / AXIS_SCALE
        c = _i16(data[5], data[6]) / AXIS_SCALE
        return ("axes", (a, -b, -c))
    if rid == 3:
        return ("buttons", data[1] | (data[2] << 8))
    return None


class _HidApi:
    def __init__(self, dll_path):
        lib = ctypes.CDLL(dll_path)
        lib.hid_init.restype = ctypes.c_int
        lib.hid_exit.restype = ctypes.c_int
        lib.hid_open.argtypes = [ctypes.c_ushort, ctypes.c_ushort, ctypes.c_wchar_p]
        lib.hid_open.restype = ctypes.c_void_p
        lib.hid_read_timeout.argtypes = [
            ctypes.c_void_p, ctypes.POINTER(ctypes.c_ubyte), ctypes.c_size_t, ctypes.c_int]
        lib.hid_read_timeout.restype = ctypes.c_int
        lib.hid_close.argtypes = [ctypes.c_void_p]
        lib.hid_close.restype = None
        lib.hid_init()
        self.lib = lib


class SpaceExplorerReader(threading.Thread):
    """Background thread that keeps the latest axis values and queues button presses."""

    def __init__(self, dll_path, log=print):
        super().__init__(name="SpaceExplorerReader", daemon=True)
        self._dll_path = dll_path
        self._log = log
        self._lock = threading.Lock()
        self._stop_evt = threading.Event()
        self._axes = (0.0, 0.0, 0.0)
        self._buttons = 0
        self._presses = collections.deque()
        self.connected = False
        self.error = None

    # -- called from other threads -------------------------------------------
    def stop(self):
        self._stop_evt.set()

    def snapshot(self):
        """Return (axes, list_of_pressed_button_names) and clear the press queue."""
        with self._lock:
            presses = list(self._presses)
            self._presses.clear()
            return self._axes, presses

    def peek(self):
        with self._lock:
            return self._axes, bool(self._presses)

    # -- thread body ---------------------------------------------------------
    def process(self, data):
        parsed = parse_report(data)
        if not parsed:
            return
        kind, value = parsed
        with self._lock:
            if kind == "axes":
                self._axes = value
            else:
                newly = value & ~self._buttons
                self._buttons = value
                for bit in range(16):
                    if newly & (1 << bit):
                        self._presses.append(BUTTON_NAMES.get(bit, "BIT_%d" % bit))

    def run(self):
        try:
            api = _HidApi(self._dll_path)
        except OSError as e:
            self.error = "Could not load %s: %s" % (self._dll_path, e)
            self._log(self.error)
            return
        lib = api.lib
        buf = (ctypes.c_ubyte * 64)()
        warned = False
        while not self._stop_evt.is_set():
            dev = lib.hid_open(VENDOR_ID, PRODUCT_ID, None)
            if not dev:
                if not warned:
                    self._log("Space Explorer not found (VID 046D PID C627). Retrying...")
                    warned = True
                self._stop_evt.wait(2.0)
                continue
            warned = False
            self.connected = True
            self._log("Space Explorer opened.")
            try:
                while not self._stop_evt.is_set():
                    n = lib.hid_read_timeout(dev, buf, 64, 100)
                    if n < 0:
                        self._log("Read error; device unplugged? Reconnecting.")
                        break
                    if n:
                        self.process(bytes(buf[:n]))
            finally:
                lib.hid_close(dev)
                self.connected = False
                with self._lock:
                    self._axes = (0.0, 0.0, 0.0)
        lib.hid_exit()
