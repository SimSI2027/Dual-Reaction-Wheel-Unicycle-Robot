// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// The README's picture of the algorithm: the robot's own model, seven times round one circle, each leaning as far as tan(phi) = v2 / (g R) says. Light and dark, from the built page.
//   python web/build.py && node web/poster.mjs        -> docs/assets/algorithm/curve-light.png and curve-dark.png (Chrome or Edge is needed, no package)
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';

const DIST = fileURLToPath(new URL('dist/', import.meta.url)), OUT = fileURLToPath(new URL('../docs/assets/algorithm/', import.meta.url));
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.wasm': 'application/wasm', '.svg': 'image/svg+xml' };
const programs = [process.env.ProgramFiles, process.env['ProgramFiles(x86)']].filter(Boolean);
const chrome = [process.env.CHROME, '/usr/bin/google-chrome', '/usr/bin/chromium', ...programs.flatMap(p => [join(p, 'Google/Chrome/Application/chrome.exe'), join(p, 'Microsoft/Edge/Application/msedge.exe')])].find(p => p && existsSync(p));
if (!chrome) throw new Error('No Chrome or Edge: set CHROME to its path.');

/** Runs in the page: its own scene, robot and colours. */
const paint = async () => {
  const { Scene } = await import(new URL('../scene.js', location.href).href), THREE = await import(new URL('../three/three.module.js', location.href).href);
  const { g } = await (await fetch('robot.json')).json(), DEG = Math.PI / 180;
  const speed = 0.5, radius = 0.25, copies = 7, lean = Math.atan(speed ** 2 / (g * radius)) / DEG;
  document.body.innerHTML = '<div id="poster" style=""><canvas></canvas><svg></svg></div>';
  const style = new CSSStyleSheet();
  style.replaceSync(`body { margin: 0; overflow: hidden; background: var(--ground); } #poster { position: fixed; inset: 0; } #poster canvas, #poster svg { position: absolute; inset: 0; width: 100%; height: 100%; }
    text { font-family: "Segoe UI", system-ui, sans-serif; fill: var(--ink); } .maths { font-family: "Cambria Math", Cambria, serif; } .soft { fill: var(--soft); }`);
  document.adoptedStyleSheets = [style];
  const scene = new Scene(document.querySelector('canvas'));
  await scene.load('../robot.glb');
  scene.floor.remove(scene.axes);
  Object.assign(scene.scene.fog, { near: 1.7, far: 3.6 });
  scene.scene.fog.color.set(getComputedStyle(document.documentElement).getPropertyValue('--ground').trim());
  const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  scene.show({ lean: [0, 0], heading: 0, turns: [0, 0, 0], before: [0, 0, 0], place: [0, 0] });
  const model = scene.body.children[0];
  scene.scene.remove(scene.body);
  const bodies = [];
  for (let i = 0; i < copies; i++) {                       // rolling to the left round the middle, seen from above counter-clockwise
    const at = (i / copies * 360 + 343) * DEG, body = new THREE.Group();
    body.add(model.clone());
    body.position.set(radius * Math.cos(at), 0, -radius * Math.sin(at));
    body.rotation.set(-lean * DEG, at + Math.PI / 2, 0, 'YZX');
    scene.scene.add(body);
    bodies.push(body);
  }
  const ring = new THREE.Mesh(new THREE.RingGeometry(radius - 0.004, radius + 0.004, 200), new THREE.MeshBasicMaterial({ color: css('--yaw') }));
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.0015;
  scene.scene.add(ring);
  scene.scene.traverse(part => { if (part.isDirectionalLight) { Object.assign(part.shadow.camera, { left: -0.7, right: 0.7, top: 0.7, bottom: -0.7 }); part.shadow.camera.updateProjectionMatrix(); part.shadow.mapSize.set(4096, 4096); } });
  scene.camera.position.set(0.1, 0.4, 1.32);
  scene.camera.fov = 27;
  scene.camera.lookAt(0.16, 0.085, 0);
  scene.camera.updateProjectionMatrix();
  scene.camera.updateMatrixWorld(true);
  scene.scene.updateMatrixWorld(true);
  scene.renderer.render(scene.scene, scene.camera);
  const W = innerWidth, H = innerHeight, project = v => { const p = v.clone().project(scene.camera); return [(p.x + 1) / 2 * W, (1 - p.y) / 2 * H]; };
  document.querySelector('svg').setAttribute('viewBox', `0 0 ${W} ${H}`);
  return { lean, speed, radius, foot: project(bodies[0].position), top: project(bodies[0].localToWorld(new THREE.Vector3(0, 0.29, 0))), plumb: project(bodies[0].position.clone().add(new THREE.Vector3(0, 0.29, 0))), W, H };
};
const words = ({ lean, speed, radius, foot, top, plumb, W }) => {
  const line = (a, b, colour, dash) => `<line x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke="var(${colour})" stroke-width="2.5" stroke-linecap="round" ${dash ? 'stroke-dasharray="7 6"' : ''}/>`;
  const x = W - 380;
  document.querySelector('svg').innerHTML = `${line(foot, plumb, '--soft', true)}${line(foot, top, '--roll')}<text class="maths" x="${plumb[0] + 14}" y="${plumb[1] + 12}" font-size="30">φ = ${lean.toFixed(1)}°</text>
    <text class="maths" x="${x}" y="262" font-size="42">tan φ = v² / (g R)</text><text class="soft" x="${x}" y="298" font-size="19">v = ${speed} m/s, R = ${Math.round(radius * 100)} cm: a turn in ${(2 * Math.PI * radius / speed).toFixed(1)} s</text>
    <text class="soft" x="${x}" y="324" font-size="19">Computed, and drawn as large as it is.</text>`;
};

const server = createServer((ask, answer) => {
  const path = join(DIST, normalize(decodeURIComponent(new URL(ask.url, 'http://x').pathname)).replace(/[\\/]$/, '/index.html'));
  if (!path.startsWith(normalize(DIST)) || !existsSync(path)) { answer.writeHead(404).end(); return; }
  answer.writeHead(200, { 'Content-Type': TYPES[extname(path)] ?? 'application/octet-stream' }).end(readFileSync(path));
});
await new Promise(done => server.listen(0, '127.0.0.1', done));
const profile = mkdtempSync(join(tmpdir(), 'poster-'));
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
await send('Emulation.setDeviceMetricsOverride', { width: 1200, height: 600, deviceScaleFactor: 1.5, mobile: false });
for (const theme of ['light', 'dark']) {
  await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: theme }] });
  await send('Page.navigate', { url: `http://127.0.0.1:${server.address().port}/algorithm/` });
  for (let i = 0; i < 150 && await page('document.documentElement?.dataset.curve') !== 'yes'; i++) await new Promise(done => setTimeout(done, 200));
  await page(`(${paint})().then(${words})`);
  await new Promise(done => setTimeout(done, 300));
  const { data } = await send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(join(OUT, `curve-${theme}.png`), Buffer.from(data, 'base64'));
  console.log(`curve-${theme}.png: ${(data.length * 0.75 / 1024).toFixed(0)} KB`);
}
browser.kill();
await new Promise(done => browser.on('exit', done));
server.close();
try { rmSync(profile, { recursive: true, force: true }); } catch { /* the browser may still hold it */ }
process.exit(0);
