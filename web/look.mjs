// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// Opens the page in a real browser (Chrome or Edge, without a window), uses it as a visitor would, and says what is wrong. No package needed.
//   node web/look.mjs [address] [folder for pictures]
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { existsSync, mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
import { load, COUNTS, STEP } from './site/robot.js';

const DIST = fileURLToPath(new URL('dist/', import.meta.url));
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.wasm': 'application/wasm', '.svg': 'image/svg+xml', '.jpg': 'image/jpeg' };
const programs = [process.env.ProgramFiles, process.env['ProgramFiles(x86)']].filter(Boolean);
const PLACES = [process.env.CHROME, '/usr/bin/google-chrome', '/usr/bin/chromium', ...programs.flatMap(p => [join(p, 'Google/Chrome/Application/chrome.exe'), join(p, 'Microsoft/Edge/Application/msedge.exe')])];
const wait = seconds => new Promise(done => setTimeout(done, seconds * 1000));

let [, , address, pictures] = process.argv;
let server;
if (!address || address === '-') {
  const base = '/robot/';                                // in a folder of the site, as on GitHub Pages
  server = createServer((ask, answer) => {
    const name = normalize(decodeURIComponent(new URL(ask.url, 'http://x').pathname));
    const path = join(DIST, name.replaceAll('\\', '/').startsWith(base) ? name.slice(base.length) || 'index.html' : 'nothing');
    if (!path.startsWith(normalize(DIST)) || !existsSync(path)) { answer.writeHead(404).end(); return; }
    answer.writeHead(200, { 'Content-Type': TYPES[extname(path)] ?? 'application/octet-stream' }).end(readFileSync(path));
  });
  await new Promise(done => server.listen(0, '127.0.0.1', done));
  address = `http://127.0.0.1:${server.address().port}${base}`;
}
const chrome = PLACES.filter(p => p && existsSync(p))[0];
if (!chrome) throw new Error('No Chrome or Edge: set CHROME to its path.');
const profile = mkdtempSync(join(tmpdir(), 'look-'));
const browser = spawn(chrome, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--no-first-run', '--enable-unsafe-swiftshader', '--window-size=1280,900',
  ...(process.env.CI ? ['--no-sandbox'] : []), 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const socketAddress = await new Promise((done, fail) => {
  let said = '';
  browser.stderr.on('data', part => { said += part; const found = said.match(/ws:\/\/\S+/); if (found) done(found[0]); });
  browser.on('exit', () => fail(new Error(said)));
  setTimeout(() => fail(new Error('The browser did not start.')), 30000);
});

let failed = 0, id = 0;
const check = (ok, text) => { console.log(`${ok ? 'ok  ' : 'FAIL'} ${text}`); if (!ok) failed++; };
const pending = new Map(), errors = [], asked = new Set();
const socket = new WebSocket(socketAddress);
await new Promise(done => socket.addEventListener('open', done));
socket.addEventListener('message', ({ data }) => {
  const message = JSON.parse(data);
  if (message.id) { pending.get(message.id)(message); pending.delete(message.id); return; }
  if (message.method === 'Runtime.exceptionThrown') errors.push(message.params.exceptionDetails.exception?.description ?? message.params.exceptionDetails.text);
  if (message.method === 'Runtime.consoleAPICalled' && message.params.type === 'error') errors.push(message.params.args.map(a => a.value ?? a.description).join(' '));
  if (message.method === 'Log.entryAdded' && message.params.entry.level === 'error') errors.push(message.params.entry.text);
  if (message.method === 'Network.requestWillBeSent') asked.add(message.params.request.url);
});
let sessionId;
const send = (method, params = {}) => new Promise((done, fail) => {
  pending.set(++id, answer => (answer.error ? fail(new Error(`${method}: ${answer.error.message}`)) : done(answer.result)));
  socket.send(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }));
});
const page = async code => {
  const { result, exceptionDetails } = await send('Runtime.evaluate', { expression: code, returnByValue: true, awaitPromise: true });
  if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text);
  return result.value;
};
const picture = async name => {
  if (!pictures) return;
  mkdirSync(pictures, { recursive: true });
  const { data } = await send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(join(pictures, `${name}.png`), Buffer.from(data, 'base64'));
};
const screen = (width, height, mobile = false) => send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile });
const theme = value => send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value }] });
const key = (type, name) => send('Input.dispatchKeyEvent', { type, key: name, code: name });

try {
  const { targetId } = await send('Target.createTarget', { url: 'about:blank' });
  ({ sessionId } = await send('Target.attachToTarget', { targetId, flatten: true }));
  for (const domain of ['Page', 'Runtime', 'Log', 'Network']) await send(`${domain}.enable`);
  await screen(1280, 900);
  await theme('dark');
  await send('Page.navigate', { url: address });
  for (let i = 0; i < 100 && await page('document.documentElement.dataset.ready') !== 'yes'; i++) await wait(0.2);
  check(await page('document.documentElement.dataset.ready') === 'yes', `the page is there: ${address}`);

  // By the robot's own clock, not the PC's: a build server draws a few pictures a second.
  const until = async (code, most = 90) => { for (let i = 0; i < most * 5; i++) { if (await page(code)) return true; await wait(0.2); } return false; };
  check(await until('demo.robots[0].seconds > 6'), 'the simulation runs');
  check(await page('demo.robots[0].robot.running'), 'it stands on its own');
  const before = await page('demo.robots[0].robot.turns[2]');
  await key('keyDown', 'ArrowUp');
  const from = await page('demo.robots[0].seconds');
  await until(`demo.robots[0].seconds > ${from} + 3`);
  await picture('driving-dark');
  const rolled = await page('demo.robots[0].robot.turns[2]') - before;
  await key('keyUp', 'ArrowUp');
  check(rolled > 0.4, `the arrow key drives it forward: ${rolled.toFixed(2)} turns of the wheel`);
  check(await page('demo.robots[0].robot.direction') === 510, 'and it stops driving when the key is let go');
  await page('document.getElementById("shove").click()');
  check(await page('document.getElementById("status").textContent !== ""'), `it says what happens: "${await page('document.getElementById("status").textContent')}"`);

  // The pictures and the plots against the robot itself: it is played again here, outside the browser, from the seed and what was asked at which step.
  const file = name => readFileSync(join(DIST, name)), plant = JSON.parse(file('plant.json')), firmwares = JSON.parse(file('versions.json'));
  const again = async (version, seed, tilt, log, steps) => {
    const robot = await load(file(firmwares.find(f => f.id === version).file), plant), asked = [...log], states = [];
    robot.powerOn(seed, tilt);
    while (robot.steps < steps) {
      while (asked.length && asked[0][0] === robot.steps) {
        const [, what, ...how] = asked.shift();
        if (what === 'start') { robot.start(); robot.letGo(); } else if (what === 'begin') robot.start(); else robot[what](...how);
      }
      robot.step();
      states.push([robot.lean[0], robot.lean[1], robot.heading, robot.view[3], robot.view[4], robot.view[5]]);
    }
    return states;
  };
  const kept = `demo.robots.map(({ firmware, seed, tilt, log, robot, data, began }) => ({ firmware, seed, tilt, log, steps: robot.steps, began, data }))`;
  const same = async what => {
    for (const { firmware, seed, tilt, log, steps, data } of await page(kept)) {
      const states = await again(firmware, seed, tilt, log, steps), first = steps - data.t.length;
      let worst = 0, gaps = 0;
      data.t.forEach((t, i) => {
        const [roll, pitch, yaw, a, b, drive] = states[first + i];
        worst = Math.max(worst, ...[data.roll[i] - roll, data.pitch[i] - pitch, data.yaw[i] - yaw, data.a[i] - a / COUNTS.a / STEP, data.b[i] - b / COUNTS.b / STEP, data.drive[i] - drive / COUNTS.drive / STEP].map(Math.abs));
        gaps += i > 0 && Math.abs(t - data.t[i - 1] - STEP) > 1e-6;
      });
      check(worst < 1e-9 && gaps === 0, `${what}, ${firmware}: the plots hold every one of ${data.t.length} steps as the robot had it (played again from ${log.length} commands; most apart ${worst})`);
    }
  };
  const drawnIs = `new Promise(done => { let n = 0, worst = 0, late = 0; const look = () => {
    demo.robots.forEach((one, i) => {
      const { body } = demo.scenes[i], [roll, pitch] = one.robot.lean, big = v => Math.sign(v) * Math.min(90, Math.abs(v) <= 10 ? 4 * Math.abs(v) : Math.max(40, Math.abs(v)));
      worst = Math.max(worst, Math.abs(body.rotation.y * 180 / Math.PI - one.robot.heading), Math.abs(-body.rotation.x * 180 / Math.PI - big(roll)), Math.abs(-body.rotation.z * 180 / Math.PI - big(pitch)));
      late = Math.max(late, one.owed);
    });
    ++n < 60 ? requestAnimationFrame(look) : done([worst, late]);
  }; requestAnimationFrame(look); })`;
  const drawn = async what => { const [worst, late] = await page(drawnIs); check(worst < 1e-9 && late < 0.005 + 1e-9, `${what}: 60 pictures show exactly the simulated state, never more than ${(1000 * late).toFixed(1)} ms old`); };
  await until('demo.robots[0].seconds > 14');
  await drawn('one robot');
  await same('one robot');
  check(![...asked].some(url => /robot-/.test(url)), 'the older versions were not loaded: nobody asked for them');

  // Two versions side by side.
  const set = (id, value) => page(`(() => { const s = document.getElementById('${id}'); s.value = '${value}'; s.dispatchEvent(new Event('change')); })()`);
  await set('against', '2.0.4');
  check(await until("demo.robots.length === 2 && demo.robots[1].firmware === '2.0.4' && demo.robots[1].seconds > 6"), 'version 2.0.4 stands beside it');
  check([...asked].filter(url => /robot-/.test(url)).length === 1, 'and only that one was loaded');
  await page("document.getElementById('quarter-left').click()");
  const both = await page('demo.robots.map(one => one.log)');
  check(both[0].length > 1 && JSON.stringify(both[0]) === JSON.stringify(both[1]) && await page('demo.robots[0].seed === demo.robots[1].seed'), 'both get the same commands in the same steps, and the same random numbers');
  await drawn('two robots');
  await picture('two-turning');
  check(await until('demo.robots.every(one => one.meter.turn)', 120), 'the turn of both is measured');
  await same('two robots');
  await picture('two-dark');
  // Let go at an angle: the newest starts in the hands and catches itself; the older one refuses to start so far from upright, and the hands keep it.
  await page("document.getElementById('tilted').click()");
  check(await until('demo.robots[0].released > 0 && demo.robots[0].seconds > demo.robots[0].released + 6', 60), 'held 3 and 2 degrees off, started in the hands, let go half a second later');
  check(await page('demo.robots[0].robot.running && !demo.robots[0].robot.fallen'), `and it caught itself and stands: "${await page('document.getElementById("status").textContent')}"`);
  check(await page('demo.robots[1].refused === 20 && demo.robots[1].robot.held'), `version 2.0.4 refuses to start there: "${await page('document.getElementById("status2").textContent')}"`);
  await same('let go at an angle');
  await picture('tilted');
  console.log(`     ${(await page('document.getElementById("measures").innerText')).replace(/\s*\n\s*/g, ' | ').replace(/\t/g, ' ')}`);
  for (const { id } of firmwares) {
    await set('firmware', id);
    check(await until(`demo.robots[0].firmware === '${id}' && demo.robots[0].seconds > 4`), `version ${id} can be chosen`);
  }
  await set('against', '');
  await set('firmware', firmwares[0].id);
  check(await until('demo.robots.length === 1'), 'and one robot alone again');

  // 2.3.0: its laws, a room with cushions, the roam.
  check(await page('!document.getElementById("laws").hidden && !document.getElementById("laws-note").hidden'), 'the laws of the newest version can be chosen');
  await page('document.getElementById("room").click()');
  check(await until('demo.robots[0].room && demo.robots[0].robot.running && !document.getElementById("roam").disabled', 30), 'it stands in a room');
  await page('document.getElementById("roam").click()');
  // 2.5.0 roams with its standard turn, the soft one (law 0); the versions before it with the turn that keeps its wheels (law 3)
  const roams = firmwares[0].id.localeCompare('2.5.0', undefined, { numeric: true }) >= 0 ? '0' : '3';
  check(await page(`demo.robots[0].roam !== null && document.getElementById("drive-law").value === "1" && document.getElementById("turn-law").value === "${roams}"`), `it roams, with driving law 1 and turning law ${roams}`);
  check(await until(`demo.robots[0].place[0] > 0.4 && demo.robots[0].told?.join() === "${roams},1"`, 40), `and rolls off: "${await page('document.getElementById("status").textContent')}"`);
  await picture('roam');
  check(await until('demo.robots[0].roam?.leg >= 1', 60), 'a leg, and a quarter turn to the left');
  await same('roaming in a room');
  await page("(() => { const s = document.getElementById('drive-law'); s.value = '3'; s.dispatchEvent(new Event('change')); })()");
  await page('document.getElementById("again").click()');
  await until('demo.robots[0].robot.running && demo.robots[0].seconds > 3', 30);
  await page(`document.querySelector('[data-drive="forward"]').dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter' }))`);
  check(await until('demo.robots[0].touched > 0 && demo.robots[0].seconds > demo.robots[0].touched + 2', 40), `0.3 m/s into the cushion: "${await page('document.getElementById("status").textContent')}"`);
  await picture('wall');
  await page(`document.querySelector('[data-drive="forward"]').dispatchEvent(new KeyboardEvent('keyup', { key: 'Enter' }))`);
  await same('at the wall');
  await page('document.getElementById("room").click()');
  await page("(() => { for (const id of ['turn-law', 'drive-law']) { const s = document.getElementById(id); s.value = '0'; s.dispatchEvent(new Event('change')); } })()");
  check(await until('!demo.robots[0].room && demo.robots[0].robot.running', 30), 'and out of the room again');

  await page('document.getElementById("mode-run").click()');
  check(await until('demo.recording !== null'), 'the real runs are there');
  await page("demo.playRun('stand-120')");
  check(await until('demo.recording.id === "stand-120"'), 'the 120 s run is there');
  await page('demo.recording.seek(41)');
  await wait(1);
  await picture('replay-dark');
  await theme('light');
  await wait(0.5);
  await picture('replay-light');
  await page("demo.playRun('v203-free')");
  await wait(0.7);
  check(/5 readings a second/.test(await page('document.getElementById("run-text").textContent')), 'a recording with 5 readings a second says so');
  await picture('slow-light');
  for (const run of ['v203', 'v202', 'drive-30', 'fall']) {
    await page(`demo.playRun('${run}')`);
    await page('demo.recording.seek(demo.recording.on[1] - 0.3)');
    await wait(0.7);
    check(await page(`demo.recording.id === '${run}' && Number.isFinite(demo.recording.pose.turns[0])`), `the run "${run}" plays`);
  }
  await picture('fall-light');
  await page('document.getElementById("mode-sim").click()');
  await screen(390, 844, true);
  await wait(1);
  check(await page('document.documentElement.scrollWidth <= innerWidth'), 'a phone shows all of its width');
  await picture('phone-light');
  await set('against', '2.0.3');
  await until('demo.robots.length === 2 && demo.robots[1].seconds > 5');
  check(await page('document.documentElement.scrollWidth <= innerWidth'), 'and of two robots side by side');
  await picture('phone-two');
  const fps = await page('new Promise(done => { let n = 0; const began = performance.now(); const count = () => { n++; performance.now() - began < 2000 ? requestAnimationFrame(count) : done(n / 2); }; count(); })');
  console.log(`     ${fps.toFixed(0)} pictures a second here`);
  const elsewhere = [...asked].filter(url => !url.startsWith(address) && !/^(blob|data):/.test(url));
  check(elsewhere.length === 0, `it loads nothing from elsewhere ${elsewhere}`);
  check(errors.length === 0, `no errors ${errors.join(' | ')}`);
} finally {
  await send('Browser.close').catch(() => {});
  await new Promise(done => { if (browser.exitCode !== null) done(); else { browser.on('exit', done); setTimeout(done, 5000); } });
  server?.close();
  try { rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } catch { /* the browser still holds a file: Windows clears it */ }
}
process.exit(failed ? 1 : 0);
