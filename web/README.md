# The demo page

**<https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/>**: the robot's model, a simulated robot to drive with any version of its firmware, two versions side by side, and real runs to watch. Static files, no server, nothing loaded from elsewhere, nothing sent to a robot.

| File | What |
|---|---|
| `site/` | the page: `main.js` (what the visitor does), `scene.js` (three.js), `plots.js`, `robot.js` (the firmware and the plant behind plain names), `measures.js` (how smooth it moves: the measures of `firmware/scripts/smoothness.py`), `room.js` (a room with cushions and the app's roam, from 2.3.0 on) |
| `sim/sim.c` | the way into the WebAssembly: the open firmware's C files and the fitted plant (`firmware/tests/model/plant_port.c`), both unchanged. One file for each version, today's from the working tree, the older ones from their own commits (`firmware/scripts/versions.py`), all on the same plant |
| `build.py` | makes `dist/`: compiles with zig, copies three.js and `model/export/robot.glb`, packs six runs of the [data pack](../docs/research/data-pack) |
| `check.py`, `check.mjs` | plays one run in the firmware's own test harness and in the page's robot and compares every step, for every version, and the page's measures with `smoothness.py`'s (Windows only, the file says why); then drives, turns and pushes ten robots |
| `look.mjs` | opens the page in Chrome or Edge and uses it; plays what it saw again outside the browser and compares every step drawn. `node web/look.mjs - <folder>` also takes pictures; with an address it tries the published page |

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

**The page's robot** (`build.py`, `robot()`) is, since F7, the robot as it runs now: without its USB cable, on the hard and smooth floor of the flight of 23 December 2026
(the middle of `firmware/scripts/motion.py`'s `flight_robot`). Before, it was the robot of the days with the cable in, which turns 40 to 160° in a drive of 8 s.

**What is real and what is not** is said on the page: the control law is the robot's; the body is a model fitted to recordings; the runs are measurements; the picture is our own drawing with guessed parts (`model/dimensions.json`).
