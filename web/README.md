# The demo page

**<https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/>**: the robot's model, a simulated robot to drive, and real runs to watch. Static files, no server, nothing loaded from elsewhere, nothing sent to a robot.

| File | What |
|---|---|
| `site/` | the page: `main.js` (what the visitor does), `scene.js` (three.js), `plots.js`, `robot.js` (the firmware and the plant behind plain names) |
| `sim/sim.c` | the way into the WebAssembly: the open firmware's C files and the fitted plant (`firmware/tests/model/plant_port.c`), both unchanged |
| `build.py` | makes `dist/`: compiles with zig, copies three.js and `model/export/robot.glb`, packs three runs of the [data pack](../docs/research/data-pack) |
| `check.py`, `check.mjs` | plays one run in the firmware's own test harness and in the page's robot and compares every step (Windows only, the file says why); then drives, turns and pushes ten robots |
| `look.mjs` | opens the page in Chrome or Edge and uses it. `node web/look.mjs - <folder>` also takes pictures; with an address it tries the published page |

```powershell
.\.venv\Scripts\python.exe -m pip install -r web/requirements.txt
npm ci --prefix web --ignore-scripts
.\.venv\Scripts\python.exe web/build.py
.\.venv\Scripts\python.exe web/check.py
node web/look.mjs
.\.venv\Scripts\python.exe -m http.server --directory web/dist     # http://localhost:8000
```

`.github/workflows/pages.yml` does the same and publishes `main`. The page follows the firmware's sources by itself.

**What is real and what is not** is said on the page: the control law is the robot's; the body is a model fitted to recordings; the runs are measurements; the picture is our own drawing with guessed parts (`model/dimensions.json`).
