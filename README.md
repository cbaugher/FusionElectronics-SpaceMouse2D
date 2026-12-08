# SpaceMouse2D for Fusion Electronics

Use a **3Dconnexion Space Explorer** to pan and zoom in Autodesk Fusion's **2D PCB board** and **schematic** editors, the same way it already works in Fusion's 3D views.

Out of the box, Fusion ignores the SpaceMouse in the 2D Electronics editors. This free add-in fills that gap:

- **Smooth panning.** Push the cap and the board slides with it.
- **Zooming.** Push the cap forward or pull it back.
- **The device's buttons work:** fit to window, zoom in/out, and switch between schematic and board.
- **It works while tools are open**, such as Move or Route, without slowing them down.
- **Your mouse works normally.** The add-in never moves your cursor, and touching the mouse always takes over.
- **3D keeps working.** 3Dconnexion's own driver (3DxWare) keeps handling the 3D PCB view and the rest of Fusion.

---

## What you need

- **Windows 10 or 11** (64-bit)
- **Autodesk Fusion**
- **A 3Dconnexion Space Explorer**, connected by USB. Other SpaceMouse models aren't supported yet. See [Other devices](#other-devices).

You can keep the 3DxWare driver installed. The add-in works alongside it.

---

## Install

1. **Download the installer.** Go to the [**latest release**](https://github.com/cbaugher/FusionElectronics-SpaceMouse2D/releases/latest) and click **`SpaceMouse2D-Setup-<version>.exe`** under *Assets*.
2. **Close Fusion** if it's open.
3. **Run the installer** you downloaded and click through it: **Next → Install → Finish**. It doesn't need administrator rights.
   > **"Windows protected your PC"?** Windows shows this for small free programs that haven't paid for a code-signing certificate. Click **More info**, then **Run anyway**.
4. **Start Fusion**, open an electronics design, and switch to the **2D board** or **schematic**. Move the Space Explorer cap. The board should move.

The add-in starts automatically every time Fusion starts.

<details>
<summary><b>Nothing moves? Check that the add-in is running</b></summary>

1. In Fusion, open **Utilities → Add-Ins → Scripts and Add-Ins** (or press **Shift+S**).
2. Click the **Add-Ins** tab.
3. Find **SpaceMouse2D** in the list. If it isn't running, select it and click **Run**.
4. Tick **Run on Startup** so it starts automatically from now on.

</details>

---

## Using it

Keep the mouse cursor over the board or schematic. Pan and zoom happen around the cursor.

| Space Explorer | What happens |
|---|---|
| Push the cap **left / right** | The board moves left / right |
| **Pull the cap up / push it down** | The board moves up / down |
| Push the cap **forward / pull it back** | Zoom out / zoom in |
| **FIT** button | Fit the whole design in the window |
| **+ / −** buttons | Zoom in / out one step |
| **2D** button | Switch between schematic and board |

This is the same layout 3DxWare uses in 3D: you "hold" the board and move it.

**Tips**
- **Light pushes** move slowly and precisely. **Push harder** to move quickly.
- **Moving or clicking the mouse** always takes over right away. The puck waits until you let go of the mouse.
- **During a Move or Route,** the part you're placing stays under your cursor while the board moves beneath it.
- **The 3D PCB view** is still handled by 3DxWare, as before.

---

## Adjusting the settings

The settings live in a file called **`config.json`**. To change them:

1. Press **Windows key + R**, paste the line below, and press **Enter**. A folder opens.
   ```
   %APPDATA%\Autodesk\Autodesk Fusion\API\AddIns\SpaceMouse2D
   ```
2. Right-click **`config.json`** → **Open with** → **Notepad**.
3. Change a number, keeping the commas and quotes as they are, then save (**Ctrl+S**).
4. In Fusion, open **Scripts and Add-Ins → Add-Ins**, select **SpaceMouse2D**, and click **Stop**, then **Run**.

The most useful settings:

| Setting | Default | What it does |
|---|---|---|
| `pan_speed_px` | `4000` | Pan speed at full push. Lower is slower. |
| `exponent` | `1.3` | Sensitivity curve. Higher gives more fine control on light pushes; full push is always full speed. |
| `zoom_notches_per_s` | `60` | Zoom speed at full push. |
| `zoom_deadzone` | `0.15` | How far you push before zoom starts. Raise it if panning sometimes zooms by accident. |
| `invert_x`, `invert_y`, `invert_zoom` | `false` | Set to `true` to flip a direction. |
| `mode` | `"object"` | `"object"`: you move the board. `"camera"`: you move the view (directions reverse). |
| `buttons` | | What each button does. Use `fit`, `zoom_in`, `zoom_out`, `toggle_sch_brd`, or `eagle:` plus any EAGLE command (for example `"T": "eagle:RATSNEST"`). |

Every setting is explained inside `config.json` itself and in the add-in's own [README](SpaceMouse2D/README.md).

**Messed something up?** The same folder has **`config.default.json`** with the original settings. Copy it over `config.json`.

---

## Updating

Download the newer installer from [Releases](https://github.com/cbaugher/FusionElectronics-SpaceMouse2D/releases) and run it, the same as installing. **Your settings are kept.**

## Uninstalling

Open **Windows Settings → Apps → Installed apps**, find **SpaceMouse2D for Fusion Electronics**, and choose **Uninstall**. It asks whether to delete your settings too.

---

## Troubleshooting

The add-in keeps a log file, **`SpaceMouse2D.log`**, in the settings folder above. It's the first place to look.

| Problem | Try this |
|---|---|
| Nothing moves at all | Check the add-in is running (see [Install](#install)). Make sure the 2D board or schematic is active, not the 3D PCB. |
| Log says **"Space Explorer not found"** | Check the USB cable. Unplug it and plug it back in. |
| A direction feels backwards | Set `invert_x`, `invert_y` or `invert_zoom` to `true`, or try `"mode": "camera"`. |
| The board snaps when a new pan starts | Raise `nudge_wait_s` to `0.1`. |
| Zoom is too fast or too slow | Change `zoom_notches_per_s`. |
| Panning is too fast or too slow | Change `pan_speed_px`, or `exponent` for light pushes. |

Still stuck? [Open an issue](https://github.com/cbaugher/FusionElectronics-SpaceMouse2D/issues) and attach `SpaceMouse2D.log`. Turning on `"debug": true` in `config.json` first makes the log more detailed.

---

## Other devices

Only the **Space Explorer** (USB ID 046D:C627) is supported and tested so far. Other SpaceMouse models (Navigator, Compact, Pro, Enterprise, Wireless) use different USB IDs and, on newer models, a different data format. Support is possible, but needs someone with the device to test it. If you have one and want to help, please open an issue.

---

## How it works

For the curious:

- Fusion's API can't move the 2D editor's view smoothly. Its `WINDOW` command manages only ~14 updates per second and makes open tool dialogs lag.
- Instead, the add-in reads the Space Explorer directly over USB (through the bundled `hidapi.dll`). It turns cap motion into a **virtual middle-mouse drag** (pan) and **mouse-wheel notches** (zoom), sent as messages straight to Fusion's window. Fusion then pans and zooms with its own fast native handling, and your real cursor doesn't move.
- Before each new pan, it sends an invisible 1-pixel real mouse "nudge". Fusion only resets where a drag starts from real mouse input; without the nudge, the board would snap when a new pan starts.
- Real mouse movement or clicks release the virtual drag immediately, so the two never fight.

---

## Manual installation (advanced)

If you can't run the installer:

1. Download this repository (**Code → Download ZIP**) and copy the **`SpaceMouse2D`** folder to `%APPDATA%\Autodesk\Autodesk Fusion\API\AddIns\`.
2. Download **`hidapi-win.zip`** from the [hidapi releases](https://github.com/libusb/hidapi/releases), and copy **`x64\hidapi.dll`** into that `SpaceMouse2D` folder.
3. In Fusion, open **Scripts and Add-Ins → Add-Ins**, select **SpaceMouse2D**, click **Run**, and tick **Run on Startup**.

---

## For developers

| Path | What it is |
|---|---|
| `SpaceMouse2D/` | The Fusion add-in, exactly as installed |
| `SpaceMouse2D/SpaceMouse2D.py` | Entry point, settings, motion loop, buttons |
| `SpaceMouse2D/hid_reader.py` | Reads the Space Explorer over HID |
| `SpaceMouse2D/mouse_inject.py` | Virtual middle-drag, wheel notches and the nudge |
| `SpaceMouse2D/navigator.py` | Response curves, axis mapping, smoothing, zoom timing |
| `tests.py` | Offline tests: `python tests.py` |
| `installer/SpaceMouse2D.iss` | Inno Setup script for the installer |
| `.github/workflows/release.yml` | Builds the installer and publishes releases |

**Making a release:** change `version` in `SpaceMouse2D/SpaceMouse2D.manifest` (for example to `0.9.2`), then commit and push to `main`. GitHub Actions runs the tests, downloads `hidapi.dll`, builds `SpaceMouse2D-Setup-0.9.2.exe`, creates the tag `v0.9.2` and publishes the release. If a release for that version already exists, it only builds the installer, which you can download from the run's artifacts. Pushing a `v*` tag yourself also works.

---

## License

MIT. See [LICENSE](LICENSE).

The installer includes [hidapi](https://github.com/libusb/hidapi) (`hidapi.dll`), used under its BSD license. The license text is installed alongside it as `LICENSE-hidapi.txt`.

*Autodesk and Fusion are trademarks of Autodesk, Inc. 3Dconnexion, SpaceMouse and Space Explorer are trademarks of 3Dconnexion. This project isn't affiliated with or endorsed by either company.*
