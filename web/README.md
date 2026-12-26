# The demo page

**<https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/>**: the robot's model, a simulated robot to drive with any version of its firmware, two versions side by side, and real runs to watch. Static files, no server, nothing loaded from elsewhere, nothing sent to a robot.

| File | What |
|---|---|
| `site/` | the page: `main.js` (what the visitor does), `scene.js` (three.js), `plots.js`, `robot.js` (the firmware and the plant behind plain names), `measures.js` (how smooth it moves: the measures of `firmware/scripts/smoothness.py`), `room.js` (a room with cushions and the app's roam, from 2.3.0 on) |
| `sim/sim.c` | the way into the WebAssembly: the open firmware's C files and the fitted plant (`firmware/tests/model/plant_port.c`), both unchanged. One file for each version, today's from the working tree, the older ones from their own commits (`firmware/scripts/versions.py`), all on the same plant |
| `build.py` | makes `dist/`: compiles with zig, copies three.js and `model/export/robot.glb`, packs six runs of the [data pack](../docs/research/data-pack) |
| `check.py`, `check.mjs` | plays one run in the firmware's own test harness and in the page's robot and compares every step, for every version, and the page's measures with `smoothness.py`'s (Windows only, the file says why); then drives, turns and pushes ten robots |
| `look.mjs` | opens both pages in Chrome or Edge and uses them; plays what it saw again outside the browser and compares every step drawn. `node web/look.mjs - <folder>` also takes pictures; with an address it tries the published page; a third word, `demo` or `app`, tries one page only |
| `site/app/` | **the app in the browser**, `/app/` on the same site: see below |

```powershell
.\.venv\Scripts\python.exe -m pip install -r web/requirements.txt
npm ci --prefix web --ignore-scripts
.\.venv\Scripts\python.exe web/build.py
.\.venv\Scripts\python.exe web/check.py
node web/look.mjs
.\.venv\Scripts\python.exe -m http.server --directory web/dist     # http://localhost:8000
```

`.github/workflows/pages.yml` does the same and publishes `main`. The page follows the firmware's sources by itself. A new version goes into `versions.py` once it has a commit. Both need the whole git history.

**Nothing is smoothed.** The picture is the state after the last step of 5 ms, the plots hold every step, and a recording shows its last reading; one with five readings a second says so. `look.mjs` holds the page to it.

**The page's robot** (`build.py`, `robot()`) is the robot as it runs now: without its USB cable, and since F10 with the tyre fitted to flights 1 and 2 of 24 December 2026
(the middle of `firmware/scripts/motion.py`'s `flight_robot`; `check.py` holds it to that). Before, it was the robot of the days with the cable in, which turns 40 to 160° in a drive of 8 s.

## The app in the browser (`site/app/`, W1)

**<https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/app/>**: Balance Control, the Windows app, for anyone, with nothing installed. Behind it runs what the demo page has: today's firmware
(`robot.wasm`) on the fitted robot. There is no second simulator, and nothing moves the body but the firmware's own motor commands, the room's walls and a push that is asked for.

| File | What |
|---|---|
| `session.js` | what the app does round a robot, with no window (node plays it too): a run with the app's stops (8° of lean, a reaction wheel above 100, the run's time), the spin of 0.6 s, the turn buttons, "Come home" (`SafetyController.Home.cs`), a flight pattern and the flight that runs itself with the app's own words (`SafetyController.Pattern.cs`, `.Flight.cs`, `TestPattern.FlightDay`), a pair of simulated hands, and the owner's room rebuilt with its hard walls and carpet (`firmware/scripts/room.py`, in `scenario.py`'s order) |
| `app.js` | the pages: Dashboard, Drive, Robot, Telemetry, Event log, Recordings, Firmware, Settings; the keys, the pad, touch; a recording replayed through the same pictures |
| `wheels.js` | the app's wheel drawing, `WheelSchematic.cs` drawn on a canvas from the same numbers |
| `drawings.js` | the home map (`HomeMap.cs`), the room from above, the lean gauge, the charts (for each pixel the whole range of its readings) |
| `app.css`, `theme.js` | the app's tokens and both themes, from `app/src/BalanceControl.App/Resources` |

- **What was decided.** The page opens on Drive with one button, "Let go". The hands, the push, the arming checklist's confirmation and the owner of a flight are simulated and marked "Simulation"; so is the corner map of the room, which is
  the simulation's truth, while the home map shows only what the robot counts itself (its notes 6, 7 and 8), as in the app. Leans and wheel speeds are the firmware's own readings; the heading is the model's, because `sim.c` does not
  hand out the firmware's. Connecting, arming, writing firmware and the Simulator page's faults are left out and named under Settings and Firmware as "In the Windows app". The icons are our own line drawings: the app's are a Windows font
  that cannot be shipped. The fonts are the app's where the visitor's system has them.
- **`sim.c` got three doors** for it: `walls` and `ground` (the plant's own hard wall and carpet, `port_walls` and `port_ground`) and `box_at` (the law's notes, `sim_box`, from 2.3.0 on). `check.py` still compares every step with every version.
- **Recordings**: four runs of flight 2 (the firmware's fast data, 25 readings a second, each with its own time and the motor commands) and the demo page's six. Between two readings the picture stands; a wheel turns on at the speed last read.
- **`look.mjs app`** uses it as a visitor: within ten seconds let go and standing; keys, pad, mouse, touch; every button; both themes; every page on a desktop and on a phone with nothing wider than the screen; the line that says what is
  real in view on every page; a whole "Fly the day", flown again without a browser from the same seed with the same endings; no errors, nothing loaded from elsewhere. `?seed=7` gives the same run again.
- **Not claimed**: the firmware in the page (the first of `versions.json`: 2.9.0 since F13) flew on the real robot on 2026-12-26, and the page's always visible line says so; when a newer one comes first, that line must say again that it has not flown. `build.py` refuses to build
  when the page's Firmware page does not name that version and its sum.
- **Without WebGL** (F10) the page says so in one line and leaves the 3D picture out: the top view takes its place, and the wheels, the readings and every button work; `look.mjs app` plays it so.

**What is real and what is not** is said on the page: the control law is the robot's; the body is a model fitted to recordings; the runs are measurements; the picture is our own drawing with guessed parts (`model/dimensions.json`).
