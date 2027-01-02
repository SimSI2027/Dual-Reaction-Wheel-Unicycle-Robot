# The demo page

**<https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/>**: the robot's model, a simulated robot to drive with any version of its firmware, two versions side by side, and real runs to watch. Static files, no server, nothing loaded from elsewhere, nothing sent to a robot.

| File | What |
|---|---|
| `site/` | the page: `main.js` (what the visitor does), `scene.js` (three.js), `plots.js`, `robot.js` (the firmware and the plant behind plain names), `measures.js` (how smooth it moves: the measures of `firmware/scripts/smoothness.py`), `room.js` (a room with cushions and the app's roam, from 2.3.0 on) |
| `sim/sim.c` | the way into the WebAssembly: the open firmware's C files and the fitted plant (`firmware/tests/model/plant_port.c`), both unchanged. One file for each version, today's from the working tree, the older ones from their own commits (`firmware/scripts/versions.py`), all on the same plant |
| `build.py` | makes `dist/`: compiles with zig, copies three.js and `model/export/robot.glb`, packs real runs of the [data pack](../docs/research/data-pack) |
| `check.py`, `check.mjs` | plays one run in the firmware's own test harness and in the page's robot and compares every step, for every version, and the page's measures with `smoothness.py`'s (Windows only, the file says why); then drives, turns and pushes ten robots |
| `look.mjs` | opens both pages in Chrome or Edge and uses them; plays what it saw again outside the browser and compares every step drawn. `node web/look.mjs - <folder>` also takes pictures; with an address it tries the published page; a third word, `demo` or `app`, tries one page only, or one part of it |
| `moving.mjs` | makes the moving picture at the top of the repository's README and of the demo page, `docs/assets/flown/lean-light.webp` and `-dark.webp`: seven seconds of flight 11's own recording (a curve at 0.4 m/s, 7° of lean), drawn by the page's 3D scene with the camera riding behind, every third reading, nothing smoothed or added. `PYTHON=<an interpreter with Pillow> node web/moving.mjs`; `build.py` copies the two files into the page. And the README's two small ones, `loop-` and `curve-`, which "Algorithms for Everyone" draws itself: `node web/moving.mjs loop curve` |
| `site/everyone/` | **"Algorithms for Everyone"**, `/everyone/`: for someone who has never seen an equation. One idea a screen, each with a picture that moves and can be touched: `broom.js`, `loop.js`, `formula.js` (the line taken apart, and K to try), `curve.js`, `observer.js`; drawn as SVG by `draw.js`. Only the gains come from the algorithm's page (`robot.json`), and only flight 13 is called flown |
| `site/flown.js`, `site/pictured.js` | the replay of flight 13 (`flight13.json`: four stretches of the data pack, cut by `build.py`'s `clips()`, every reading as it was), and the drawing it shares with the algorithm's page, in 3D or flat where there is no WebGL |
| `site/algorithm/` | **the algorithm's page**, `/algorithm/`: `bench.js` (the robot), `page.js`, `lanes.js` (the plots), with flight 13's recording beside it. `check.mjs` holds its robot to the calm of the real one. Its robot is another one than the demo page's: the live bench of [`algorithm/live`](../algorithm/live), the firmware's C code round the model fitted in F23, compiled from `sim/algorithm.c`; its numbers and prices come from [`algorithm/page.py`](../algorithm/page.py), its pictures from `algorithm/pictures.py` |
| `poster.mjs` | the README's picture of the algorithm, from the built page: `node web/poster.mjs` |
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
W1 made it, W2 (F15, 2026-12-26) made it the whole app.

| File | What |
|---|---|
| `session.js` | what the app does round a robot, with no window (node plays it too): a run with the app's stops (8° of lean, a reaction wheel above 100, or 120 with firmware 2.9.2 and later, the run's time), the spin of 0.6 s, the turn buttons, "Come home" (`SafetyController.Home.cs`), a flight pattern and the flight that runs itself with the app's own words (`SafetyController.Pattern.cs`, `.Flight.cs`, `TestPattern.FlightDay`), a pair of simulated hands, and the owner's room rebuilt with its hard walls and carpet (`firmware/scripts/room.py`, in `scenario.py`'s order) |
| `app.js` | the ten pages of the Windows app, in its order, and its two dialogs (the day's sentence, the arming checklist); the keys, the pad, touch; a recording replayed through the same pictures, with its black box |
| `conductor.js` | the test conductor (`TestConductor.cs`): the app's own scripts, its words and its checks. It reads the state and can neither arm nor start |
| `gyro.js` | the calibration of the gyro at a wall (`GyroCalibration.cs`): fed 25 readings a second it says what is to be said and works out the scale; it sends nothing itself |
| `wheels.js` | the app's wheel drawing, `WheelSchematic.cs` drawn on a canvas from the same numbers |
| `drawings.js` | the home map (`HomeMap.cs`), the room from above, the lean gauge, the charts (for each pixel the whole range of its readings) |
| `app.css`, `theme.js` | the app's tokens and both themes, from `app/src/BalanceControl.App/Resources` |

- **What was decided (W1).** The page opens on Drive with one button, "Let go". The hands, the push and the owner of a flight are simulated and marked "Simulation"; so is the corner map of the room, which is
  the simulation's truth, while the home map shows only what the robot counts itself (its notes 6, 7 and 8), as in the app. Leans and wheel speeds are the firmware's own readings; the heading is the model's, because `sim.c` does not
  hand out the firmware's. The icons are our own line drawings: the app's are a Windows font that cannot be shipped. The fonts are the app's where the visitor's system has them.
- **What was decided (W2, F15).** Every page of the Windows app is there and works; where the app has a robot, the page has the simulation, and Simulator, Test conductor, Firmware and both dialogs say "Simulated" at their top.
  - **The day** is the app's (flight 6's four runs between two calibrations of the gyro, `TestPattern.FlightDay`), behind the typed sentence and the six points; a run that breaks off is not flown again. Both apps are held to
    [`protocol/flight-patterns.json`](../protocol/flight-patterns.json): `FlightPatternsFileTests` on the C# side, `check.mjs` here. Whoever changes a pattern changes all three.
  - **"Let go" needs no dialog**: the simulated owner has confirmed the list. "Arm…" shows it. A visitor should see the robot stand within ten seconds.
  - **A lost link** takes the readings away as well: the numbers stay at the last the app heard, the pills say so, and the picture says that it is the simulation itself. A stop pressed then is kept and goes out first.
  - **The shows** (a square, a dance, a figure of eight) are lists of the firmware's own orders: turn by an angle, drive by distance, come home. The figure of eight has corners, because no order drives a clean arc.
  - **Any firmware** can be put on the simulated robot; what it has not learnt is switched off and named. The words of the test conductor are buttons: the page never asks for a microphone.
  - **Left to the Windows app**, and named under Settings: finding, connecting and writing a real robot, the calm settings and belt values, a spoken "stop", recording, the game controller, the bike (its firmware is not open).
- **What was decided (F18).** The simulated robot's gyro reads 1.4 % too little and creeps, so that a calibration has something to find: the firmware's own count is off by it until it is told (`robot.js`, `misses` and `scale`).
  The visitor turns the robot by dragging it round a dial, or by a button: three turns, or two to see the app ask again. In a flight the simulated owner does it. The demo page's robot keeps an exact gyro, so that its versions are compared alike.
- **`sim.c` got six doors** for it: `walls` and `ground` (the plant's own hard wall and carpet, `port_walls` and `port_ground`), `box_at` (the law's notes, `sim_box`, from 2.3.0 on), and for the Simulator page `charge`, `power` and `button`
  (the battery's voltage, the switch, the robot's own start button). Unused they change nothing: `check.py` still compares every step with every version.
- **Recordings**: flight 5's five runs (2.9.2; 50 readings a second; run 2 is laid together from the nine pieces its four lost links left), flight 4's six (2.9.0; 25 readings a second, run 1 partly 50) with the moments each black box kept, at 200 a second, four runs of flight 2, and the demo page's six. Between two readings the picture stands; a wheel turns on at the speed last read.
- **`look.mjs app`** uses it as a visitor: within ten seconds let go and standing; keys, pad, mouse, touch; every button; both themes; every page and both dialogs on a desktop or a phone with nothing wider than the screen; the line that says what is
  real in view on every page; a whole "Fly the day" between its two calibrations, flown again without a browser from the same seed and the same step with the same endings; a calibration by button and by mouse, with two turns for three; the shows, sent only the orders above and ending at home; the link lost, given back, lost with a stop kept, lost for good; every fault of the
  Simulator; a whole test led by the conductor; all versions of the firmware; no errors, nothing loaded from elsewhere. `?seed=7` gives the same run again. It runs in parts, up to five browsers side by side (about 90 s for both pages on a PC with eight cores), one after the other on a build server;
  `node web/look.mjs - - app:shows` runs one part, and `LOOK_SLOW=8` makes the browser as slow as a build server's.
- **Not claimed**: the firmware in the page (the first of `versions.json`, now 3.6.0) has not flown on the real robot, and the page's always visible line says so, for the version that is on the simulated robot at that moment. `build.py` refuses to build
  when the page's Firmware page does not name that version and its sum. The catch out of the hands rolls 2.5 cm in the model and rolled 8 cm on flight 4: here the model is kinder than the robot.
- **Without WebGL** (F10) the page says so in one line and leaves the 3D picture out: the top view takes its place, and the wheels, the readings and every button work; `look.mjs app` plays it so.

**What is real and what is not** is said on the page: the control law is the robot's; the body is a model fitted to recordings; the runs are measurements; the picture is our own drawing with guessed parts (`model/dimensions.json`).
