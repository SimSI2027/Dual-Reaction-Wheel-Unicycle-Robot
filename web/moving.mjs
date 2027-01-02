// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// SPDX-License-Identifier: MIT
// The README's moving picture: the robot leaning into a curve as it flew it. Every pose is a line of a recording made on the robot (roll, pitch, heading
// and the three wheels, 50 times a second); the place is the robot's own count (heading and drive wheel). Nothing is simulated and no lean is drawn larger.
// And two from the page "Algorithms for Everyone", drawn by the page itself: the loop, with flight 13's numbers, and the curve with its two pushes.
//   python web/build.py && node web/moving.mjs [lean] [loop] [curve]       -> docs/assets/flown/lean-, loop- and curve-light.webp and -dark.webp
// (all three without a name; Chrome or Edge, and Python with Pillow: PYTHON names it)
import { spawn, spawnSync } from 'node:child_process';
import { createServer } from 'node:http';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
import { gunzipSync } from 'node:zlib';

const FLOWN = { file: '../docs/research/data-pack/incoming/2026-12-30-b/runs/2026-12-30-b-00.csv.gz', from: 432.4, to: 439.6, words: 'Flight 11, 30 December 2026, firmware 3.6.0' };
const EVERY = 3;                 // every third line: 17 pictures a second
const TICK = 0.005, COUNTS = { a: 4096, b: 4096, drive: 3117 }, WHEEL = 0.033;   // as web/site/robot.js and scene.js have them
const DIST = fileURLToPath(new URL('dist/', import.meta.url)), OUT = fileURLToPath(new URL('../docs/assets/flown/', import.meta.url));
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.wasm': 'application/wasm', '.svg': 'image/svg+xml' };
const programs = [process.env.ProgramFiles, process.env['ProgramFiles(x86)']].filter(Boolean);
const chrome = [process.env.CHROME, '/usr/bin/google-chrome', '/usr/bin/chromium', ...programs.flatMap(p => [join(p, 'Google/Chrome/Application/chrome.exe'), join(p, 'Microsoft/Edge/Application/msedge.exe')])].find(p => p && existsSync(p));
if (!chrome) throw new Error('No Chrome or Edge: set CHROME to its path.');

/** The stretch of the recording as poses. The balance point is where the robot stood while its motors were on and its wheel was still. */
const flown = () => {
  const lines = gunzipSync(readFileSync(fileURLToPath(new URL(FLOWN.file, import.meta.url)))).toString().trim().split('\n');
  const head = lines[0].split(','), col = name => head.indexOf(name);
  const rows = lines.slice(1).map(line => line.split(',').map(Number));
  const still = rows.filter(r => r[col('pwm_c')] !== 0 && Math.abs(r[col('drive')]) < 2);
  const middle = name => still.map(r => r[col(name)]).sort((a, b) => a - b)[still.length >> 1];
  const zero = { roll: middle('roll'), pitch: middle('pitch') };
  const part = rows.filter(r => r[0] >= FLOWN.from && r[0] <= FLOWN.to);
  const dt = (part.at(-1)[0] - part[0][0]) / (part.length - 1), DEG = Math.PI / 180;
  let x = 0, z = 0, turns = [0, 0, 0], yaw = part[0][col('yaw')], last = yaw;
  const poses = [];
  for (const r of part) {
    let d = r[col('yaw')] - last;
    d -= 360 * Math.round(d / 360);
    yaw += d; last = r[col('yaw')];
    const counts = [r[col('fly_a')], r[col('fly_b')], r[col('drive')]].map(c => c * dt / TICK);
    turns = [turns[0] + counts[0] / COUNTS.a, turns[1] + counts[1] / COUNTS.b, turns[2] + counts[2] / COUNTS.drive];
    const metres = counts[2] / COUNTS.drive * 2 * Math.PI * WHEEL;
    x += metres * Math.cos(yaw * DEG); z -= metres * Math.sin(yaw * DEG);
    poses.push({ t: r[0] - part[0][0], roll: r[col('roll')] - zero.roll, pitch: r[col('pitch')] - zero.pitch, yaw, turns, x, z, speed: r[col('drive')] * 200 * 2 * Math.PI * WHEEL / COUNTS.drive });
  }
  return poses.filter((_, i) => i % EVERY === 0);
};

/** Runs in the page once: its own scene, robot and colours, and a function that draws one pose. */
const stage = async (poses, words) => {
  const { Scene } = await import(new URL('../scene.js', location.href).href), THREE = await import(new URL('../three/three.module.js', location.href).href);
  const DEG = Math.PI / 180, LAG = 0.25, AWAY = 0.86, UP = 0.3;   // s, m, m
  document.body.innerHTML = '<div id="poster"><canvas></canvas><svg></svg></div>';
  const style = new CSSStyleSheet();
  style.replaceSync(`body { margin: 0; overflow: hidden; background: var(--ground); } #poster { position: fixed; inset: 0; } #poster canvas, #poster svg { position: absolute; inset: 0; width: 100%; height: 100%; }
    text { font-family: "Segoe UI", system-ui, sans-serif; fill: var(--ink); } .soft { fill: var(--soft); } .big { font-weight: 600; font-variant-numeric: tabular-nums; }`);
  document.adoptedStyleSheets = [style];
  const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const scene = new Scene(document.querySelector('canvas'));
  await scene.load('../robot.glb');
  scene.drawn = lean => lean;                               // as large as it was
  scene.floor.remove(scene.axes);
  Object.assign(scene.scene.fog, { near: 1.9, far: 4.2 });
  scene.scene.fog.color.set(css('--ground'));
  scene.scene.traverse(part => { if (part.isDirectionalLight) { Object.assign(part.shadow.camera, { left: -1, right: 1, top: 1, bottom: -1 }); part.shadow.camera.updateProjectionMatrix(); part.shadow.mapSize.set(4096, 4096); } });
  // The camera rides behind the robot and turns after it, half a second late: the lean is seen from behind, the curve by the floor going round.
  scene.camera.fov = 30;
  scene.camera.aspect = innerWidth / innerHeight;
  scene.camera.updateProjectionMatrix();
  let follows = poses[0].yaw;
  const behind = poses.map((p, i) => { follows += (p.yaw - follows) * Math.min(1, (i ? p.t - poses[i - 1].t : 0) / LAG); return follows; });
  scene.renderer.setSize(innerWidth, innerHeight, false);
  const dot = new THREE.CircleGeometry(0.005, 12), paint = new THREE.MeshBasicMaterial({ color: css('--yaw') }), dots = [];
  for (const p of poses) {
    const mark = new THREE.Mesh(dot, paint);
    mark.rotation.x = -Math.PI / 2;
    mark.position.set(p.x, 0.0015, p.z);
    mark.visible = false;
    scene.scene.add(mark);
    dots.push(mark);
  }
  const W = innerWidth, H = innerHeight, svg = document.querySelector('svg');
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
  const project = v => { const p = v.clone().project(scene.camera); return [(p.x + 1) / 2 * W, (1 - p.y) / 2 * H]; };
  const line = (a, b, colour, dash) => `<line x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke="var(${colour})" stroke-width="2.5" stroke-linecap="round" ${dash ? 'stroke-dasharray="6 5"' : ''}/>`;
  const top = Math.max(...poses.map(p => Math.abs(p.roll)));
  window.draw = async i => {
    const p = poses[i], before = poses[Math.max(0, i - 1)];
    scene.show({ lean: [p.roll, p.pitch], heading: p.yaw, turns: p.turns, before: before.turns, place: [0, 0] });
    scene.body.position.set(p.x, 0, p.z);
    scene.grid.position.set(0, 0, 0);
    scene.camera.position.set(p.x - AWAY * Math.cos(behind[i] * DEG), UP, p.z + AWAY * Math.sin(behind[i] * DEG));
    scene.camera.lookAt(p.x, 0.115, p.z);
    dots.forEach((mark, k) => { mark.visible = k <= i; });
    scene.camera.updateMatrixWorld(true);
    scene.scene.updateMatrixWorld(true);
    scene.renderer.render(scene.scene, scene.camera);
    const foot = new THREE.Vector3(p.x, 0, p.z), head = scene.body.localToWorld(new THREE.Vector3(0, 0.29, 0)), plumb = foot.clone().add(new THREE.Vector3(0, 0.29, 0));
    svg.innerHTML = `${line(project(foot), project(plumb), '--soft', true)}${line(project(foot), project(head), '--roll')}
      <rect x="0" y="${H - 122}" width="560" height="122" fill="var(--ground)" opacity="0.82"/><rect x="0" y="0" width="400" height="80" fill="var(--ground)" opacity="0.82"/>
      <text class="soft" x="28" y="40" font-size="17" letter-spacing="1.5">FLOWN, NOT SIMULATED</text>
      <text x="28" y="66" font-size="17">${words}</text>
      <text class="big" x="28" y="${H - 60}" font-size="54">${Math.abs(p.roll).toFixed(1)}°</text><text class="soft" x="${28 + 150}" y="${H - 60}" font-size="19">of lean into the curve</text>
      <text class="big" x="28" y="${H - 26}" font-size="26">${Math.abs(p.speed).toFixed(2)} m/s</text><text class="soft" x="${28 + 150}" y="${H - 26}" font-size="19">most in this curve: ${top.toFixed(1)}°, drawn as large as it was</text>`;
    await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
  };
  return { top, pictures: poses.length };
};

/** Runs in "Algorithms for Everyone" once: one of its pictures alone, its own clock stopped, and a function that draws the next twelfth of a second. */
const poster = async name => {
  window.requestAnimationFrame = () => 0;                   // the page's own clock stands; this file turns it
  await new Promise(done => setTimeout(done, 100));
  const figure = document.getElementById(name), one = figures[name], FPS = 12;
  document.body.replaceChildren(figure);
  const style = new CSSStyleSheet();
  style.replaceSync(`body { margin: 0; overflow: hidden; } figure { position: fixed !important; inset: 0; margin: 0 !important; border-radius: 0 !important; display: flex; flex-direction: column; justify-content: center; }
    figure > svg { max-height: none !important; } .row, .slide, .card { display: none !important; } .why { min-height: 2.8em !important; } .lean { text-align: center; } #curve .says { text-align: center; min-height: 2.6em; }
    #curve .lean .value { font-size: 44px; } #curve .lean .sum { display: none; }`);
  document.adoptedStyleSheets = [style];
  motion.on = true;
  const ride = (kind, speed, words) => () => {
    figure.querySelector(`[data-ride=${kind}]`).click();
    const input = figure.querySelector('[name=speed]');
    input.value = speed;
    input.dispatchEvent(new Event('input'));
    figure.querySelector('.says').textContent = words;
  };
  const SCENES = { curve: [[3.6, ride('motorcycle', 25, 'A motorcycle, 25 km/h on a curve of 40 m.')], [3.6, ride('motorcycle', 50, 'Twice as fast: about four times the lean.')], [3.6, ride('robot', 0.5, 'The same line for the robot: 0.5\u00a0m/s on 25\u00a0cm.')]], loop: [[14.9, () => { one.laps = 1; }]] }[name];
  const plan = SCENES.flatMap(([seconds, begin]) => Array.from({ length: Math.round(seconds * FPS) }, (_, i) => (i ? null : begin)));
  if (name === 'curve') { plan[0](); one.step(1); one.step(1); figure.removeAttribute('data-on'); figure.querySelectorAll('[data-symbol]').forEach(b => b.setAttribute('aria-pressed', 'false')); }
  window.draw = i => { plan[i]?.(); one.step(1 / FPS); };
  return { pictures: plan.length, step: 1000 / FPS };
};

const server = createServer((ask, answer) => {
  const path = join(DIST, normalize(decodeURIComponent(new URL(ask.url, 'http://x').pathname)).replace(/[\\/]$/, '/index.html'));
  if (!path.startsWith(normalize(DIST)) || !existsSync(path)) { answer.writeHead(404).end(); return; }
  answer.writeHead(200, { 'Content-Type': TYPES[extname(path)] ?? 'application/octet-stream' }).end(readFileSync(path));
});
await new Promise(done => server.listen(0, '127.0.0.1', done));
const profile = mkdtempSync(join(tmpdir(), 'moving-')), frames = mkdtempSync(join(tmpdir(), 'moving-frames-'));
const browser = spawn(chrome, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--no-first-run', '--enable-unsafe-swiftshader', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const address = await new Promise(done => { let said = ''; browser.stderr.on('data', part => { said += part; const found = said.match(/ws:\/\/\S+/); if (found) done(found[0]); }); });
const socket = new WebSocket(address), pending = new Map();
await new Promise(done => socket.addEventListener('open', done));
socket.addEventListener('message', ({ data }) => { const m = JSON.parse(data); if (m.id) { pending.get(m.id)(m); pending.delete(m.id); } });
let id = 0, sessionId;
const send = (method, params = {}) => new Promise((done, fail) => {
  pending.set(++id, m => (m.error ? fail(new Error(`${method}: ${m.error.message}`)) : done(m.result)));
  socket.send(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }));
});
const page = async expression => {
  const { result, exceptionDetails } = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
  if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text);
  return result.value;
};
const { targetInfos } = await send('Target.getTargets');
({ sessionId } = await send('Target.attachToTarget', { targetId: targetInfos.find(t => t.type === 'page').targetId, flatten: true }));
await send('Page.enable');
const wanted = process.argv.length > 2 ? process.argv.slice(2) : ['lean', 'loop', 'curve'], poses = flown();
mkdirSync(OUT, { recursive: true });
for (const name of wanted) for (const theme of ['light', 'dark']) {
  await send('Emulation.setDeviceMetricsOverride', name === 'lean' ? { width: 800, height: 400, deviceScaleFactor: 1, mobile: false } : { width: 430, height: 540, deviceScaleFactor: 1.5, mobile: false });
  await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: theme }] });
  await send('Page.navigate', { url: `http://127.0.0.1:${server.address().port}/${name === 'lean' ? 'algorithm' : 'everyone'}/` });
  for (let i = 0; i < 150 && await page(`document.documentElement?.dataset.${name === 'lean' ? 'curve' : 'ready'}`) !== 'yes'; i++) await new Promise(done => setTimeout(done, 200));
  const { top, pictures, step = 1000 * (poses[1].t - poses[0].t) } = await page(name === 'lean' ? `(${stage})(${JSON.stringify(poses)}, ${JSON.stringify(FLOWN.words)})` : `(${poster})(${JSON.stringify(name)})`);
  for (let i = 0; i < pictures; i++) {
    await page(`draw(${i})`);
    const { data } = await send('Page.captureScreenshot', { format: 'png' });
    writeFileSync(join(frames, `${name}-${theme}-${String(i).padStart(4, '0')}.png`), Buffer.from(data, 'base64'));
  }
  // The curve's last picture stays for a second and a half, then it begins again.
  const made = spawnSync(process.env.PYTHON ?? 'python', ['-c', `
import sys
from pathlib import Path
from PIL import Image
frames = [Image.open(p).convert("RGB") for p in sorted(Path(sys.argv[1]).glob(sys.argv[2] + "-*.png"))]
step = int(sys.argv[4])
frames[0].save(sys.argv[3], save_all=True, append_images=frames[1:], duration=[step] * (len(frames) - 1) + [int(sys.argv[5])], loop=0, quality=58, method=6, minimize_size=True)
print(Path(sys.argv[3]).stat().st_size // 1024)
`, frames, `${name}-${theme}`, join(OUT, `${name}-${theme}.webp`), String(Math.round(step)), name === 'lean' ? '1500' : String(Math.round(step))], { encoding: 'utf8' });
  if (made.status !== 0) throw new Error(made.stderr);
  console.log(`${name}-${theme}.webp: ${pictures} pictures, ${made.stdout.trim()} KB${top ? `, the largest lean ${top.toFixed(1)} deg` : ''}`);
}
browser.kill();
await new Promise(done => browser.on('exit', done));
server.close();
for (const folder of [profile, frames]) { try { rmSync(folder, { recursive: true, force: true }); } catch { /* the browser may still hold it */ } }
process.exit(0);
