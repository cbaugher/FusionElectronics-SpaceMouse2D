"""SpaceMouse2D: smooth pan and zoom in Fusion Electronics' 2D board and
schematic editors with a 3Dconnexion Space Explorer.

How it works:
  * hid_reader.py reads the device through hidapi.dll on a background thread.
  * A 125 Hz motion thread turns the cap into a virtual middle-drag (pan) and
    wheel notches (zoom), posted as messages straight to Fusion's main window
    (mouse_inject.py). Fusion pans natively and the real cursor never moves,
    apart from an invisible 1 px real-input nudge before each new pan.
  * Nothing goes through Fusion's command system while you move, so open tool
    dialogs don't lag. Fusion's main thread is used only for one "which editor
    is active?" check at the start of each movement, and for button presses.
  * Only active while a 2D board or schematic is the active product and a
    Fusion window is in front. 3DxWare keeps the 3D PCB and everything else.
"""

import ctypes
import json
import os
import threading
import time
import traceback

import adsk.core

try:
    import adsk.electron  # noqa: F401
except Exception:  # pragma: no cover
    pass

from . import hid_reader, mouse_inject
from .navigator import Smoother, NotchScheduler, shape, map_axes

HERE = os.path.dirname(os.path.abspath(__file__))
EVENT_ID = "SpaceMouse2D_Tick"
LOG_PATH = os.path.join(HERE, "SpaceMouse2D.log")

DEFAULTS = {
    "mode": "object",           # object: the board follows the cap; camera: the view does
    "axis_map": {"pan_x": "x", "pan_y": "z", "zoom": "y"},
    "invert_x": False,          # horizontal pan
    "invert_y": False,          # vertical pan
    "invert_zoom": False,

    # pan
    "deadzone": 0.06,
    "exponent": 1.3,
    "pan_speed_px": 4000,       # screen pixels per second at full push
    "pan_smoothing": 0.03,      # seconds of ease-in/out, 0 = off

    # zoom (Fusion zooms in whole wheel notches)
    "zoom_notches_per_s": 60.0, # at full push
    "zoom_deadzone": 0.15,
    "zoom_exponent": 1.05,
    "zoom_first_notch": 0.01,   # 0..1: how soon the first notch comes (1 = immediately)

    "anchor": "cursor",         # act at the real cursor when it's over Fusion, else window center
    "hold_s": 0.4,              # keep the virtual button held this long after the cap stops,
                                # so reversals are one continuous drag
    "nudge_wait_s": 0.05,       # wait after the 1 px real-input nudge before a new press
    "rate_hz": 125,

    "board_object_types": ["adsk::electron::Board"],
    "schematic_object_types": ["adsk::electron::Schematic"],
    "switch_to_board_cmd": "SwitchPcbDocCmd",
    "switch_to_schematic_cmd": "SwitchSchDocCmd",
    "button_zoom_factor": 1.5,
    "buttons": {
        "FIT": "fit",
        "PLUS": "zoom_in",
        "MINUS": "zoom_out",
        "BTN_2D": "toggle_sch_brd",
    },
    "debug": False,
}

_app = None
_ui = None
_cfg = dict(DEFAULTS)
_reader = None
_threads = []
_stop = threading.Event()
_pending = threading.Event()
_ctx_ok = threading.Event()        # a 2D board/schematic is active
_ctx_request = threading.Event()   # motion thread asks the main thread to check
_last_ctx_check = [0.0]
_last_object_type = [None]
_event = None
_handlers = []
_timer_res_set = False


# --------------------------------------------------------------------------- utils
def _log(msg):
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S ") + str(msg) + "\n")
    except Exception:
        pass


def _dbg(msg):
    if _cfg.get("debug"):
        _log(msg)


def _load_config():
    cfg = json.loads(json.dumps(DEFAULTS))
    try:
        with open(os.path.join(HERE, "config.json"), "r", encoding="utf-8") as f:
            user = json.load(f)
        for k, v in user.items():
            if k.startswith("_"):
                continue
            if k in ("buttons", "axis_map") and isinstance(v, dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    except FileNotFoundError:
        pass
    except Exception as e:
        _log("config.json ignored: %s" % e)
    return cfg


def _run(cmd):
    if not cmd.endswith(";"):
        cmd += ";"
    return _app.executeTextCommand("Electron.run " + cmd)


def _motion(axes):
    """Device axes -> (cam_dx, cam_dy, zoom_in), each shaped by its own curve."""
    raw = map_axes(axes, _cfg["mode"], _cfg["axis_map"],
                   (_cfg["invert_x"], _cfg["invert_y"], _cfg["invert_zoom"]))
    dz, ex = float(_cfg["deadzone"]), float(_cfg["exponent"])
    zdz, zex = float(_cfg["zoom_deadzone"]), float(_cfg["zoom_exponent"])
    return shape(raw[0], dz, ex), shape(raw[1], dz, ex), shape(raw[2], zdz, zex)


# --------------------------------------------------------------------------- main thread
def _context():
    prod = _app.activeProduct
    ot = prod.objectType if prod else ""
    if ot != _last_object_type[0]:
        _last_object_type[0] = ot
        _log("Active product: objectType=%s" % ot)
    kind = None
    if ot in _cfg["board_object_types"]:
        kind = "board"
    elif ot in _cfg["schematic_object_types"]:
        kind = "schematic"
    if kind:
        _ctx_ok.set()
    else:
        _ctx_ok.clear()
    _last_ctx_check[0] = time.perf_counter()
    return kind


def _button(name, kind):
    action = _cfg["buttons"].get(name)
    _dbg("Button %s -> %s" % (name, action))
    if not action:
        return
    f = float(_cfg["button_zoom_factor"])
    if action == "fit":
        _run("WINDOW FIT")
    elif action == "zoom_in":
        _run("WINDOW %.4f" % f)
    elif action == "zoom_out":
        _run("WINDOW %.4f" % (1.0 / f))
    elif action == "toggle_sch_brd":
        cmd_id = _cfg["switch_to_schematic_cmd"] if kind == "board" else _cfg["switch_to_board_cmd"]
        cd = _ui.commandDefinitions.itemById(cmd_id)
        if cd:
            cd.execute()
        else:
            _log("Command %s not found." % cmd_id)
    elif action.startswith("eagle:"):
        _run(action[len("eagle:"):].strip())
    else:
        _log("Unknown button action: %s" % action)


def _tick():
    _axes, presses = _reader.snapshot()
    kind = _context()
    _ctx_request.clear()
    if kind:
        for name in presses:
            _button(name, kind)


class _TickHandler(adsk.core.CustomEventHandler):
    def notify(self, args):
        try:
            _tick()
        except Exception:
            _log("Tick failed:\n" + traceback.format_exc())
        finally:
            _pending.clear()


def _dispatcher():
    """Wakes Fusion's main thread only for button presses and the editor
    check at the start of a movement."""
    while not _stop.wait(0.01):
        if _pending.is_set():
            continue
        _axes, has_presses = _reader.peek()
        if has_presses or _ctx_request.is_set():
            _pending.set()
            try:
                _app.fireCustomEvent(EVENT_ID, "")
            except Exception:
                _pending.clear()


# --------------------------------------------------------------------------- motion thread
def _check_context_now(timeout=0.3):
    asked = time.perf_counter()
    _ctx_request.set()
    while time.perf_counter() - asked < timeout and not _stop.is_set():
        if _last_ctx_check[0] >= asked:
            break
        time.sleep(0.005)
    return _ctx_ok.is_set()


def _motion_loop():
    vm = mouse_inject.VirtualMouse(str(_cfg["anchor"]), float(_cfg["nudge_wait_s"]),
                                   log=_dbg if _cfg.get("debug") else None)
    pan_sm = Smoother(float(_cfg["pan_smoothing"]))
    notches = NotchScheduler(float(_cfg["zoom_notches_per_s"]), float(_cfg["zoom_first_notch"]))
    period = 1.0 / max(10.0, float(_cfg["rate_hz"]))
    speed = float(_cfg["pan_speed_px"])
    hold_s = float(_cfg["hold_s"])
    idle_since = None
    touch = min(float(_cfg["deadzone"]), float(_cfg["zoom_deadzone"]))
    gesture = False
    gesture_ok = False
    next_t = time.perf_counter()
    last_t = None

    def stop_all():
        vm.end()
        pan_sm.reset()
        notches.reset()

    try:
        while not _stop.is_set():
            next_t += period
            delay = next_t - time.perf_counter()
            if delay > 0:
                if _stop.wait(delay):
                    break
            else:
                next_t = time.perf_counter()
            now = time.perf_counter()
            dt = period if last_t is None else min(now - last_t, 0.05)
            last_t = now

            if vm.user_input():
                stop_all()                     # the real mouse wins
                _dbg("Real mouse used: virtual drag released")
                continue

            axes, _ = _reader.peek()
            touched = any(abs(a) > touch for a in axes)
            if not gesture and touched:
                gesture = True
                # One editor check per movement, not a steady stream.
                gesture_ok = (_ctx_ok.is_set() and now - _last_ctx_check[0] < 0.2) \
                    or _check_context_now()
                next_t = time.perf_counter()

            allowed = (gesture and gesture_ok and
                       mouse_inject.fusion_main_if_foreground() is not None)
            if not allowed:
                stop_all()
                if not touched:
                    gesture = False
                continue

            cam_dx, cam_dy, zoom = _motion(axes)
            vx, vy, _ = pan_sm.update((cam_dx, cam_dy, 0.0), dt)
            moving = bool(vx or vy or zoom)
            if moving and not vm.active:
                if not vm.begin():
                    continue
            if vm.active:
                if vx or vy:
                    # A grab drag moves the drawing with the mouse; screen y points down.
                    vm.pan(-vx * speed * dt, vy * speed * dt)
                vm.zoom_notches(notches.update(zoom, dt))
                if moving:
                    idle_since = None
                else:
                    # Keep the button held through short pauses (such as the cap
                    # passing through center when you reverse), so the drag
                    # never restarts from the original grab point.
                    if idle_since is None:
                        idle_since = now
                    elif now - idle_since >= hold_s:
                        stop_all()
                        idle_since = None
            if not (touched or moving or vm.active):
                gesture = False
    except Exception:
        _log("Motion thread failed:\n" + traceback.format_exc())
    finally:
        vm.end()   # never leave the virtual middle button held


# --------------------------------------------------------------------------- entry
def run(context):
    global _app, _ui, _cfg, _reader, _event, _timer_res_set
    try:
        _app = adsk.core.Application.get()
        _ui = _app.userInterface
        _cfg = _load_config()
        _log("---- SpaceMouse2D starting")

        dll = os.path.join(HERE, "hidapi.dll")
        if not os.path.exists(dll):
            _ui.messageBox("SpaceMouse2D: hidapi.dll (x64) is missing.\n\nCopy it into:\n" + HERE)
            return

        try:
            ctypes.windll.winmm.timeBeginPeriod(1)   # even update spacing
            _timer_res_set = True
        except Exception:
            pass

        _event = _app.registerCustomEvent(EVENT_ID)
        h = _TickHandler()
        _event.add(h)
        _handlers.append(h)

        _stop.clear()
        _pending.clear()
        _reader = hid_reader.SpaceExplorerReader(dll, _log)
        _reader.start()
        for target, name in ((_dispatcher, "SpaceMouse2DDispatch"), (_motion_loop, "SpaceMouse2DMotion")):
            t = threading.Thread(target=target, name=name, daemon=True)
            t.start()
            _threads.append(t)
    except Exception:
        _log(traceback.format_exc())
        if _ui:
            _ui.messageBox("SpaceMouse2D failed to start:\n" + traceback.format_exc())


def stop(context):
    global _reader, _event, _timer_res_set
    try:
        _stop.set()
        for t in _threads:
            t.join(1.0)
        _threads.clear()
        if _reader:
            _reader.stop()
            _reader.join(1.0)
        if _event:
            for h in _handlers:
                _event.remove(h)
        _handlers.clear()
        if _app:
            _app.unregisterCustomEvent(EVENT_ID)
        if _timer_res_set:
            ctypes.windll.winmm.timeEndPeriod(1)
            _timer_res_set = False
        _log("---- SpaceMouse2D stopped")
    except Exception:
        _log(traceback.format_exc())
    finally:
        _reader = None
        _event = None
