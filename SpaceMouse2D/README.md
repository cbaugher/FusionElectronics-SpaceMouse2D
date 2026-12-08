# SpaceMouse2D

Smooth pan and zoom with a 3Dconnexion Space Explorer in Fusion Electronics' **2D board** and **schematic** editors. The 3D PCB and the rest of Fusion stay with 3DxWare.

Full instructions, the installer and updates:
https://github.com/cbaugher/FusionElectronics-SpaceMouse2D

This file is the settings reference.

## Controls

| Input | Action |
|---|---|
| Push cap left/right | Board moves left/right |
| Pull cap up / push down | Board moves up/down |
| Push cap forward / pull back | Zoom out / zoom in |
| FIT | Fit the drawing in the window |
| + / - | Zoom one step |
| 2D | Switch between schematic and board |

## How it works

- The device is read directly over USB HID through `hidapi.dll`, alongside 3DxWare.
- Pan is a virtual middle-drag and zoom is wheel notches, both sent as messages straight to Fusion's main window. Fusion pans and zooms natively, and **the real cursor doesn't move**.
- Before each new pan, the add-in sends a 1 px real mouse move and straight back (invisible). Fusion only resets where a drag starts from *real* mouse input; without this, the board snaps when a new pan starts.
- Nothing goes through Fusion's command system while you move, so open tool dialogs don't lag, and they don't need focus.
- Pan and zoom act at the real cursor when it's over the board, so a part you're moving stays under it. When the cursor is over a dialog, they act at the window center.
- Moving or clicking the real mouse takes over immediately.
- Only active while a 2D board or schematic is active and a Fusion window is in front.

## Settings (`config.json`)

Edit the file, then Stop and Run the add-in again.

**Pan**
- `pan_speed_px`: pixels per second at full push.
- `deadzone`, `exponent`: response curve. A higher exponent gives finer control on light pushes; full push is always full speed.
- `pan_smoothing`: seconds of ease-in/out (0 = off).

**Zoom** (Fusion zooms in whole wheel notches)
- `zoom_notches_per_s`: notches per second at full push.
- `zoom_deadzone`, `zoom_exponent`: zoom's own response curve.
- `zoom_first_notch` (0–1): how soon the first notch comes after you start pushing.

**Other**
- `mode`: `object` (the board follows the cap, like 3DxWare in 3D) or `camera`.
- `axis_map`: which cap motion drives horizontal pan, vertical pan and zoom.
- `invert_x`, `invert_y`, `invert_zoom`: flip a direction.
- `anchor`: `cursor` or `center`.
- `hold_s`: how long the virtual middle button stays held after you let go, so reversals are one continuous drag.
- `nudge_wait_s`: wait between the 1 px nudge and a new press.
- `buttons`: map any button to `fit`, `zoom_in`, `zoom_out`, `toggle_sch_brd`, or `eagle:<command>` (for example `"T": "eagle:RATSNEST"`).
- `debug`: log button presses, nudges and virtual presses/releases to `SpaceMouse2D.log`.

## Troubleshooting

Check `SpaceMouse2D.log` in this folder.

- **"Space Explorer not found"**: the device isn't plugged in, or another program has opened it exclusively.
- **Nothing happens**: the log's "Active product: objectType=..." line shows what Fusion reports for your editor. If it isn't `adsk::electron::Board` or `adsk::electron::Schematic`, add it to `board_object_types` or `schematic_object_types` in `config.json`.
- **The board snaps when a new pan starts**: raise `nudge_wait_s` (0.1), or `hold_s`.
- **A direction is backwards**: set `invert_x`, `invert_y` or `invert_zoom`, or try `"mode": "camera"`.

## Files

| File | What it does |
|---|---|
| `SpaceMouse2D.py` | Add-in entry point, settings, motion loop, buttons |
| `hid_reader.py` | Reads the Space Explorer over HID |
| `mouse_inject.py` | Virtual middle-drag, wheel notches and the nudge |
| `navigator.py` | Response curves, axis mapping, smoothing, zoom notch timing |
