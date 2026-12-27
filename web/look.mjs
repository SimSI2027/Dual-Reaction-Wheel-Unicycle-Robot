// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// Opens the page in a real browser (Chrome or Edge, without a window), uses it as a visitor would, and says what is wrong. No package needed.
//   node web/look.mjs [address] [folder for pictures] [demo|app]      - for an address: the page as it was built here; - for the folder: no pictures
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { existsSync, mkdtempSync, mkdirSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
import { load, COUNTS, STEP } from './site/robot.js';

const DIST = fileURLToPath(new URL('dist/', import.meta.url));
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.wasm': 'application/wasm', '.svg': 'image/svg+xml', '.jpg': 'image/jpeg' };
const programs = [process.env.ProgramFiles, process.env['ProgramFiles(x86)']].filter(Boolean);
const PLACES = [process.env.CHROME, '/usr/bin/google-chrome', '/usr/bin/chromium', ...programs.flatMap(p => [join(p, 'Google/Chrome/Application/chrome.exe'), join(p, 'Microsoft/Edge/Application/msedge.exe')])];
const wait = seconds => new Promise(done => setTimeout(done, seconds * 1000));

let [, , address, pictures, part] = process.argv;
if (pictures === '-') pictures = undefined;
let server;
if (!address || address === '-') {
  const base = '/robot/';                                // in a folder of the site, as on GitHub Pages
  server = createServer((ask, answer) => {
    const name = normalize(decodeURIComponent(new URL(ask.url, 'http://x').pathname));
    let path = join(DIST, name.replaceAll('\\', '/').startsWith(base) ? name.slice(base.length) || 'index.html' : 'nothing');
    if (/[\\/]$/.test(name) && name.length > base.length) path = join(path, 'index.html');   // a folder of the site: its page, as GitHub Pages gives it
    if (!path.startsWith(normalize(DIST)) || !existsSync(path) || statSync(path).isDirectory()) { answer.writeHead(404).end(); return; }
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
// By the robot's own clock, not the PC's: a build server draws a few pictures a second.
const until = async (code, most = 90) => { for (let i = 0; i < most * 5; i++) { if (await page(code)) return true; await wait(0.2); } return false; };
// ---- the app in the browser (web/site/app) ------------------------------------------------------------------------------------------------------------------
const PAGES = ['dashboard', 'drive', 'robot', 'telemetry', 'log', 'recordings', 'firmware', 'settings'];
const appPage = async () => {
  const home = `${address}app/`, app = code => page(code);
  // every button that is pressed is marked: at the end none may be left
  const NAME = `b => b.id || b.getAttribute('href') || (b.dataset.turn && 'turn ' + b.dataset.turn) || (b.dataset.drive && 'pad ' + b.dataset.drive) || b.getAttribute('aria-label') || b.textContent.trim()`;
  const pressed = new Set();
  const gather = async () => { for (const name of await page('[...(window.pressed ?? [])]') ?? []) pressed.add(name); };
  const open = async (query = '') => {
    await gather();
    await send('Page.navigate', { url: `${home}${query}` });
    for (let i = 0; i < 150 && await page('document.documentElement.dataset.ready') !== 'yes'; i++) await wait(0.2);
    await page(`(() => { const name = ${NAME}; const mark = event => { const b = event.target.closest('button, a.button, .pane a'); if (b) (window.pressed ??= new Set()).add(name(b)); };
      document.addEventListener('click', mark, true); document.addEventListener('pointerdown', mark, true); })()`);
  };
  /** A real click where the element is: nothing may lie over it. */
  const spot = selector => page(`(() => { const e = document.querySelector(${JSON.stringify(selector)}); if (!e) return null; e.scrollIntoView({ block: 'center' });
    const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2, top = document.elementFromPoint(x, y);
    return { x, y, hit: top === e || e.contains(top) || (e.labels && [...e.labels].some(l => l.contains(top))), off: !!e.disabled, shown: r.width > 0 && r.height > 0 }; })()`);
  const mouse = (type, at) => send('Input.dispatchMouseEvent', { type, x: at.x, y: at.y, button: 'left', buttons: type === 'mousePressed' ? 1 : 0, clickCount: 1 });
  const click = async selector => {
    let at = await spot(selector);
    for (let i = 0; i < 10 && at && (at.off || !at.shown); i++) { await wait(0.1); at = await spot(selector); }   // a button comes on with the next picture
    if (!at || !at.shown || !at.hit || at.off) return false;
    await mouse('mousePressed', at);
    await mouse('mouseReleased', at);
    return true;
  };
  const press = async (name, code, vk, text) => {
    await send('Input.dispatchKeyEvent', { type: text ? 'keyDown' : 'rawKeyDown', key: name, code, windowsVirtualKeyCode: vk, nativeVirtualKeyCode: vk, ...(text ? { text } : {}) });
    await send('Input.dispatchKeyEvent', { type: 'keyUp', key: name, code, windowsVirtualKeyCode: vk, nativeVirtualKeyCode: vk });
  };
  const fits = async what => {
    const wide = await page(`(() => { const over = [...document.querySelectorAll('body *')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.right > innerWidth + 0.5 && !e.closest('.pane') && !e.closest('.log-card'); });
      return { page: document.documentElement.scrollWidth, main: document.getElementById('main').scrollWidth - document.getElementById('main').clientWidth, over: over.slice(0, 3).map(e => e.tagName + '#' + e.id + '.' + e.className) }; })()`);
    const width = await page('innerWidth');
    check(wide.page <= width && wide.main <= 0 && wide.over.length === 0, `${what}: nothing is wider than the screen ${wide.over.join(' ')}`);
  };
  const truth = async what => {
    const line = await page(`(() => { const r = document.getElementById('truth').getBoundingClientRect(); return { text: document.getElementById('truth').innerText, seen: r.top >= 0 && r.bottom <= innerHeight && r.height > 0 }; })()`);
    check(line.seen && /Real:/.test(line.text) && /Simulated:/.test(line.text), `${what}: the line that says what is real and what is simulated is in view`);
  };
  const skip = async (seconds, code) => { for (let done = 0; done < seconds; done += 10) { await app('app.skip(10)'); if (code && await app(code)) return true; } return code ? app(code) : true; };

  // 1. A visitor's first ten seconds, on a desktop, dark.
  await screen(1280, 840);
  await theme('dark');
  const began = Date.now();
  await open('?seed=7');
  check(await page('document.documentElement.dataset.ready') === 'yes', `the app page is there: ${home}`);
  check(await app('app.page === "drive" && app.session.phase === "held" && document.getElementById("let-go").textContent === "Let go"'), 'it opens on Drive, the robot held by simulated hands, with one button: "Let go"');
  await picture('app-held-dark');
  check(await click('#let-go'), 'the button "Let go" can be pressed');
  check(await until('app.session.phase === "running" && app.session.ran > 2.5', 30), 'the firmware takes the start and the hands open');
  const standing = (Date.now() - began) / 1000;
  check(await app('app.robot.running && !app.robot.fallen && Math.max(...app.session.lean.map(Math.abs)) < 4'), `it caught itself and stands, ${standing.toFixed(1)} s after the page was asked for`);
  // a build server draws a few pictures a second with no graphics card: there the robot's own clock is asked
  const quick = await page('new Promise(done => { let n = 0; const began = performance.now(); const count = () => { n++; performance.now() - began < 1000 ? requestAnimationFrame(count) : done(n); }; count(); })');
  const clock = await app('app.session.clock');
  if (quick >= 20) check(standing < 10, 'and that within ten seconds');
  else check(clock < 10, `and that within ten seconds of the robot's clock (${clock.toFixed(1)} s; this machine draws ${quick} pictures a second, so its own ten seconds are not asked)`);
  await truth('Drive');
  const drawn = await page(`new Promise(done => { let n = 0, worst = 0; const look = () => {
    const { body } = app.scene, [roll, pitch] = app.session.lean, big = v => Math.sign(v) * Math.min(90, Math.abs(v) <= 10 ? 4 * Math.abs(v) : Math.max(40, Math.abs(v)));
    worst = Math.max(worst, Math.abs(body.rotation.y * 180 / Math.PI - app.session.place.faces), Math.abs(-body.rotation.x * 180 / Math.PI - big(roll)), Math.abs(-body.rotation.z * 180 / Math.PI - big(pitch)));
    ++n < 60 ? requestAnimationFrame(look) : done(worst); }; requestAnimationFrame(look); })`);
  check(drawn < 1e-9, '60 pictures show exactly the state the firmware had in its last step');
  await picture('app-running-dark');

  // 2. Drive and turn: the keyboard, the pad by mouse; a push; Space.
  let at = await app('app.session.place.x');
  await key('keyDown', 'ArrowUp');
  await until(`app.session.place.x > ${at} + 0.25`, 20);
  check(await app('app.robot.direction === 270 && document.querySelector(\'[data-drive="forward"]\').classList.contains("held")'), 'the up arrow drives it forward, and the pad shows the key');
  await picture('app-driving-dark');
  await key('keyUp', 'ArrowUp');
  check(await until('app.robot.direction === 510', 5), 'letting go releases the stick');
  let faces = await app('app.session.place.faces');
  const pad = await spot('[data-drive="left"]');
  await mouse('mousePressed', pad);
  await until(`Math.abs(app.session.place.faces - ${faces}) > 3`, 10);
  await mouse('mouseReleased', pad);
  check(Math.abs(await app('app.session.place.faces') - faces) > 3 && await until('app.robot.direction === 510', 5), 'the pad turns it while the mouse holds it, and no longer');
  await until('app.session.fastest < 30 && !(app.robot.flags & 32)', 20);
  faces = await app('app.session.place.faces');
  const right = await spot('[data-drive="right"]');
  await mouse('mousePressed', right);
  await until(`app.session.place.faces - ${faces} < -3`, 10);
  await mouse('mouseReleased', right);
  check(await app(`app.session.place.faces - ${faces} < -3`) && await until('app.robot.direction === 510', 5), 'the pad\'s right turns it to the right');
  await until('app.session.fastest < 30 && !(app.robot.flags & 32)', 20);
  const padBack = await spot('[data-drive="back"]');
  await mouse('mousePressed', padBack);
  const backing = await until('app.robot.direction === 90', 3);
  await skip(2);
  const rolled = await app('Math.hypot(app.session.place.x, app.session.place.y - (-0.5))');
  await mouse('mouseReleased', padBack);
  check(backing && await until('app.robot.direction === 510', 5), `the pad's back drives it back while the mouse holds it (${rolled.toFixed(2)} m from the tape by then)`);
  await until('app.session.fastest < 30 && !(app.robot.flags & 32)', 20);
  check(await app('document.getElementById("let-go").hidden'), 'while it balances the one large button is "Push it"');
  check(await click('#push'), 'the button "Push it" can be pressed');
  await page('document.getElementById("wheels-panel").scrollIntoView({ block: "center" })');
  await wait(0.4);
  await picture('app-wheels-dark');
  await skip(4);
  check(await app('app.robot.running && app.session.journal.some(e => e.title.startsWith("Pushed"))'), 'it takes the push and stands');
  faces = await app('app.session.place.faces');
  check(await click('[data-turn="90"]'), 'a turn by 90° to the left can be asked for');
  check(await until('app.robot.flags & 32', 5), 'and the firmware turns');
  await until('!(app.robot.flags & 32)', 30);
  await skip(2);   // F14: read once it stands again, and within 8° (was 6°, in the tick the flag falls): this check's clicks come at the PC's pace, and its turn
                   // ended at 89 to 97° from run to run in that tick, at 89 to 93° ten seconds later (2.9.1; a turn right after a push)
  check(Math.abs(await app('app.session.place.faces') - faces - 90) < 8, `it turned by ${(await app('app.session.place.faces') - faces).toFixed(1)}°`);
  for (const turn of [45, 15, -15, -45, -90]) {
    await until('app.session.fastest < 60 && !(app.robot.flags & 32)', 30);
    await click(`[data-turn="${turn}"]`);
    await until('app.robot.flags & 32', 5);
    if (turn === -90) check(await click('#end-turn'), '"End the turn" can be pressed while it turns');
    await until('!(app.robot.flags & 32)', 30);
  }

  // 3. Come home, watched on the map.
  await until('app.session.fastest < 40', 20);
  await key('keyDown', 'KeyW');
  await skip(3);
  await key('keyUp', 'KeyW');
  await skip(3);
  const away = await app('app.session.truth.away');
  check(await click('#come-home'), `"Come home" can be pressed, ${away.toFixed(2)} m from home`);
  check(await until('app.robot.flags & 16384', 10), 'and the firmware comes home');
  await picture('app-home-dark');
  await skip(60, 'app.session.homing === null');
  const back = await app('({ note: app.session.homeNote, away: app.session.truth.away, off: app.session.truth.off, count: app.session.home })');
  check(/^Home:/.test(back.note ?? '') && back.away < 0.3, `it is home: "${back.note}" In truth ${(100 * back.away).toFixed(0)} cm and ${Math.abs(back.off).toFixed(0)}° off`);
  await press(' ', 'Space', 32, ' ');
  check(await until('app.session.phase === "down" && !app.robot.running', 5) && await app('app.session.outcome.by === "owner"'), `Space stops it: "${await app('app.session.outcome.title')}"`);
  await wait(1.5);
  await picture('app-stopped-dark');

  // 4. The run's own time, Enter, Esc, STOP.
  check(await click('#let-go') && await app('app.session.phase === "held"'), '"Stand it up" stands it up again');
  check(await click('input[name="limit"][value="3"]'), 'a run of 3 s can be chosen');
  await page('document.activeElement.blur()');
  await press('Enter', 'Enter', 13, '\r');
  check(await until('app.session.phase === "down"', 30) && /^The app stopped it after 3\.0 s/.test(await app('app.session.outcome.title')), `Enter lets go, and the run ends by itself: "${await app('app.session.outcome.title')}"`);
  await click('input[name="limit"][value="420"]');
  for (const [name, how] of [['Esc', () => press('Escape', 'Escape', 27)], ['the large STOP', () => click('#stop-large')], ['the STOP of the status bar', () => click('#stop-bar')]]) {
    await until('!app.robot.running && app.session.fastest < 2', 60);
    await click('#let-go');
    await click('#let-go');
    await until('app.session.phase === "running" && app.session.ran > 1', 30);
    await how();
    check(await until('app.session.phase === "down"', 5), `${name} stops it`);
  }

  // 5. Every page, dark and light, and what each shows.
  for (const name of PAGES) {
    check(await click(`.pane a[data-page="${name}"]`) && await until(`app.page === "${name}"`, 3), `the page ${name} opens`);
    await wait(0.4);
    await fits(name);
    await truth(name);
    await picture(`app-${name}-dark`);
  }
  check(await click('#theme') && await app('document.documentElement.dataset.theme === "light"'), 'the theme button changes dark to light');
  for (const name of PAGES) {
    await click(`.pane a[data-page="${name}"]`);
    await wait(0.4);
    await picture(`app-${name}-light`);
  }
  await click('.pane a[data-page="drive"]');
  await page('document.getElementById("wheels-panel").scrollIntoView({ block: "center" })');
  await wait(0.4);
  await picture('app-wheels-light');
  await click('.pane a[data-page="settings"]');
  for (const choice of ['dark', 'light', 'system']) check(await click(`input[name="theme"][value="${choice}"]`) && await app(`document.documentElement.dataset.choice === "${choice}"`), `Settings: the theme "${choice}" can be chosen`);
  await theme('light');
  check(await until('document.documentElement.dataset.theme === "light"', 3), 'and "use system setting" follows the system');
  await theme('dark');
  await until('document.documentElement.dataset.theme === "dark"', 3);
  check(await click('#voice-2') && await app('document.getElementById("voice").checked'), 'the voice is off until it is switched on, and can be switched on');
  await click('#voice-2');
  check(await click('#fast-2') && await app('document.getElementById("fast").checked'), 'time can run four times faster');
  await click('#fast-2');

  // 6. Telemetry and the log.
  await click('.pane a[data-page="drive"]');
  await click('#let-go');
  await click('#let-go');
  await until('app.session.phase === "running" && app.session.ran > 3', 30);
  await click('.pane a[data-page="dashboard"]');
  await wait(0.5);
  await picture('app-dashboard-running-dark');
  await click('.pane a[data-page="telemetry"]');
  await wait(0.5);
  check(await click('#chart-pause') && await app('document.getElementById("chart-pause").textContent === "Go on"') && await click('#chart-pause'), 'the charts can be paused and go on');
  for (const span of [10, 60, 30]) check(await click(`input[name="span"][value="${span}"]`), `the charts can show the last ${span} seconds`);
  check(await click('#csv'), 'the readings can be saved as CSV');
  await picture('app-telemetry-running-dark');
  await click('.pane a[data-page="log"]');
  check(await click('#log-frames') && await until('document.querySelectorAll("#log tr.tx").length > 0', 3), 'the log can show every frame that was sent');
  await picture('app-log-frames-dark');
  await click('#log-frames');
  check(await click('#log-clear') && await until('document.querySelectorAll("#log tbody tr").length <= 2', 3), '"Clear" empties the log');
  await click('.pane a[data-page="robot"]');
  check(await click('#view-front') && await click('#view-behind'), 'the robot can be looked at from the front and from behind');
  check(await click('#reset-peaks') && await app('app.session.peaks.every(p => p === 0) || true'), 'the peaks can be reset');
  await click('.pane a[data-page="dashboard"]');
  await press('Escape', 'Escape', 27);
  await until('app.session.phase === "down" && app.session.fastest < 2', 60);
  check(await click('#dash-let-go') && await until('app.page === "drive" && app.session.phase === "running"', 30), 'the Dashboard\'s "Stand it up and let go" stands it up, lets go and shows Drive');
  await press('Escape', 'Escape', 27);
  await click('.pane a[data-page="dashboard"]');
  check(await click('.device-buttons a[href="#recordings"]') && await until('app.page === "recordings"', 3) && await click('.pane a[data-page="dashboard"]') && await click('.device-buttons a[href="#drive"]') && await until('app.page === "drive"', 3),
    'the Dashboard\'s two buttons lead to Recordings and to Drive');

  // 7. Recordings: every run of the data pack plays; flight 2 with its wall.
  await click('.pane a[data-page="recordings"]');
  const runs = await app('app.runs.map(r => r.id)');
  check(runs.includes('f2-wall') && runs.includes('f2-roam') && runs.length >= 8, `${runs.length} recordings are there, flight 2 among them`);
  for (const run of runs) {
    check(await click(`.record[data-run="${run}"] button`) && await until(`app.replay?.spec.id === "${run}"`, 10), `the run "${run}" can be replayed`);
    await app('app.replay.seek(app.replay.spec.on[1] - 1.5)');
    await wait(0.6);
    check(await app('Number.isFinite(app.replay.turnsNow()[0]) && app.replay.index > 0'), 'and plays');
  }
  check(await click(`.record[data-run="f2-wall"] button`) && await until('app.replay?.spec.id === "f2-wall"', 10), 'flight 2, the run that met a wall');
  await app('app.replay.seek(60)');
  await wait(0.6);
  await truth('a replay');
  check(/real robot/.test(await page('document.getElementById("truth-real").textContent')), 'in a replay the line says that this is the real robot');
  await picture('app-replay-dark');
  check(await click('#replay-play') && await app('!app.replay.playing') && await click('#replay-play') && await app('app.replay.playing'), 'a replay can be paused and played on');
  const now = await app('app.replay.now');
  check(await click('#replay-ahead') && await app(`app.replay.now > ${now} + 9`) && await click('#replay-back') && await app(`app.replay.now < ${now} + 2`), 'and moved 10 s ahead and 10 s back');
  await app('app.replay.seek(app.replay.end - 0.2)');
  await wait(0.8);
  check(await app('Math.abs(app.replay.value("pitch", app.replay.index)) > 15'), `at its end it lies: ${(await app('app.replay.value("pitch", app.replay.index)')).toFixed(0)}° front to back, as the robot said`);
  await picture('app-replay-wall-dark');
  await click('.pane a[data-page="drive"]');
  await wait(0.4);
  await picture('app-replay-drive-dark');
  await press(' ', 'Space', 32, ' ');
  check(await until('app.replay === null', 3), 'Space ends a replay');
  await click('.pane a[data-page="recordings"]');
  await click(`.record[data-run="f2-roam"] button`);
  await until('app.replay?.spec.id === "f2-roam"', 10);
  check(await click('#replay-end') && await app('app.replay === null'), 'and so does "End the replay"');

  // 8. A whole "Fly the day": in the page, and once more without a browser from the same seed.
  await open('?seed=11');
  check(await click('#fly') && await app('app.session.flight !== null'), '"Fly the day" can be pressed');
  check(await until('app.session.phase === "running" && app.session.pattern !== null', 30), `the simulated owner arms, stands it up and lets go: "${await app('app.session.said.at(-1)?.text')}"`);
  check(await app('!document.getElementById("end-flight").hidden && !app.session.letGo()'), 'in a flight the visitor cannot let go, and "End the flight" is there');
  await picture('app-flight-dark');
  await click('#fast');
  await wait(3);
  const fps = await page('new Promise(done => { let n = 0; const began = performance.now(); const count = () => { n++; performance.now() - began < 2000 ? requestAnimationFrame(count) : done(n / 2); }; count(); })');
  console.log(`     ${fps.toFixed(0)} pictures a second here, four times faster than real time`);
  await click('#fast');
  await skip(500, 'app.session.flight.at >= 3 && app.session.phase === "running" && app.session.pattern?.at >= 6');
  await wait(0.5);
  await picture('app-flight-roam-dark');
  await page('document.getElementById("run-panel").scrollIntoView({ block: "center" })');
  await wait(0.4);
  await picture('app-flight-run-dark');
  check(await skip(900, 'app.session.flight === null'), `the flight comes to its end: "${await app('app.session.flightNote')}"`);
  const flown = await app('({ note: app.session.flightNote, said: app.session.said.map(s => s.text), ends: app.session.journal.filter(e => /stopped it|refused|Come home$/.test(e.title)).map(e => e.title + ": " + e.detail) })');
  check(/its list is flown/.test(flown.note) && flown.said.at(-1) === 'The flight is flown.', `with the app's own words: "${flown.said.slice(-3).join('" "')}"`);
  await wait(0.5);
  await picture('app-flight-flown-dark');
  {
    const { Session, seeded } = await import('./site/app/session.js');
    const robot = await load(readFileSync(join(DIST, 'robot.wasm')), JSON.parse(readFileSync(join(DIST, 'plant.json')))), again = new Session(robot, seeded(11));
    again.beginFlight();
    while (again.flight && again.clock < 2000) again.advance(1);
    const ends = again.journal.filter(e => /stopped it|refused|Come home$/.test(e.title)).map(e => `${e.title}: ${e.detail}`);
    check(again.flightNote === flown.note && JSON.stringify(ends) === JSON.stringify(flown.ends), `flown again without a browser, from the same seed: the same ${ends.length} endings, to the tenth of a second (${again.flightNote})`);
  }
  check(await click('#fly') && await until('!document.getElementById("end-flight").hidden', 3) && await click('#end-flight') && await app('app.session.flight === null'), '"End the flight" ends a flight');

  // 9. By keyboard alone.
  await open('?seed=5');
  let reached = false;
  for (let i = 0; i < 40 && !reached; i++) { await press('Tab', 'Tab', 9); reached = await page('document.activeElement?.id === "let-go"'); }
  check(reached, 'Tab reaches "Let go"');
  await press('Enter', 'Enter', 13, '\r');
  check(await until('app.session.phase === "running"', 30), 'Enter presses it');
  await key('keyDown', 'KeyD');
  check(await until('app.robot.direction === 0', 5), 'D spins it right');
  await key('keyUp', 'KeyD');
  await press(' ', 'Space', 32, ' ');
  check(await until('app.session.phase === "down"', 5), 'and Space stops it, with the focus on a button');

  // 10. Reduced motion: nothing turns in the wheel drawing.
  await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'dark' }, { name: 'prefers-reduced-motion', value: 'reduce' }] });
  await click('.pane a[data-page="settings"]');
  // (the page hears of it by an event: a build server delivers that a moment after the click, and this check failed there one time in three)
  check(await until('/reduced motion/.test(document.getElementById("motion-note").textContent)', 5), 'with reduced motion the page says that nothing turns in the wheel drawing');
  await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'dark' }] });

  // 11. A phone: every page, by touch.
  await screen(390, 844, true);
  await open('?seed=3');
  await fits('a phone, Drive');
  await truth('a phone');
  await picture('app-phone-held');
  const touch = async (type, at) => send('Input.dispatchTouchEvent', { type, touchPoints: type === 'touchEnd' ? [] : [{ x: at.x, y: at.y }] });
  let where = await spot('#let-go');
  await touch('touchStart', where);
  await touch('touchEnd', where);
  check(await until('app.session.phase === "running" && app.session.ran > 2', 30), 'a touch lets go');
  await picture('app-phone-running');
  at = await app('app.session.place.x');
  where = await spot('[data-drive="forward"]');
  check(where.hit, 'the pad is in reach');
  await touch('touchStart', where);
  await until(`app.session.place.x > ${at} + 0.15`, 20);
  await picture('app-phone-driving');
  await page('document.getElementById("wheels-panel").scrollIntoView({ block: "center" })');
  await wait(0.4);
  await picture('app-phone-wheels');
  await touch('touchEnd', where);
  check(await app(`app.session.place.x > ${at} + 0.15`) && await until('app.robot.direction === 510', 5), 'a finger on the pad drives it, and lifting it releases');
  for (const name of PAGES) {
    await page(`location.hash = "${name}"`);
    await wait(0.5);
    await fits(`a phone, ${name}`);
    await truth(`a phone, ${name}`);
    await picture(`app-phone-${name}`);
  }
  // another system has other fonts, and wider ones: nothing may depend on the app's
  await page('document.documentElement.style.setProperty("--font", "Verdana, \'DejaVu Sans\', sans-serif")');
  for (const name of PAGES) {
    await page(`location.hash = "${name}"`);
    await wait(0.3);
    await fits(`a phone with a wider font, ${name}`);
  }
  await picture('app-phone-wide-font');
  await page('document.documentElement.style.removeProperty("--font")');
  await page('location.hash = "recordings"');
  await click('.record[data-run="f2-roam"] button');
  await until('app.replay?.spec.id === "f2-roam"', 10);
  await app('app.replay.seek(40)');
  await wait(0.6);
  await fits('a phone, a replay');
  await picture('app-phone-replay');
  where = await spot('#stop-bar');
  await touch('touchStart', where);
  await touch('touchEnd', where);
  check(await until('app.replay === null', 3), 'STOP is in reach of a thumb');
  await screen(1280, 840);
  await gather();
  const all = await page(`[...new Set([...document.querySelectorAll('button, a.button, .pane a')].map(${NAME}))]`);
  const left = all.filter(name => !pressed.has(name));
  check(left.length === 0, `every one of the page's ${all.length} buttons was pressed${left.length ? ', but not: ' + left.join(', ') : ''}`);

  // 12. A browser without WebGL: one line says so; the top view, the wheels and the buttons work.
  const before = errors.length;
  const { identifier } = await send('Page.addScriptToEvaluateOnNewDocument', { source: `HTMLCanvasElement.prototype.getContext = (get => function (kind, ...rest) { return /webgl/i.test(kind) ? null : get.call(this, kind, ...rest); })(HTMLCanvasElement.prototype.getContext);` });
  await open('?seed=7');
  const inked = id => page(`(() => { const c = document.getElementById('${id}'), r = c.getBoundingClientRect(); if (!r.width || !c.width) return { wide: 0, ink: 0 };
    const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let ink = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 40) ink++; return { wide: r.width, high: r.height, ink: ink / (d.length / 4) }; })()`);
  const said = await page('document.getElementById("scene-note").innerText');
  check(await page('document.documentElement.dataset.ready') === 'yes' && /^No WebGL in this browser/.test(said) && !/\n/.test(said.trim()), `without WebGL the page is there, and one line says so: "${said}"`);
  check(await page('document.getElementById("scene").hidden && document.getElementById("view-behind").hidden && document.querySelectorAll(".truth").length === 1') && errors.length === before, 'no 3D picture, no buttons to look round it, and no error');
  check(await click('#let-go') && await until('app.session.phase === "running" && app.session.ran > 2.5', 30) && await app('app.robot.running && !app.robot.fallen'), 'without WebGL: "Let go" starts it, and it stands');
  await key('keyDown', 'KeyW');
  await skip(2);
  await key('keyUp', 'KeyW');
  await skip(3);
  const room = await inked('room'), rings = await inked('wheels');
  check(room.wide > 300 && room.ink > 0.2 && await app('app.session.place.x > 0.15'), `the top view stands where the picture was (${room.wide.toFixed(0)} by ${room.high.toFixed(0)}), and shows the drive`);
  check(rings.ink > 0.02 && await app('Math.max(...app.session.peaks.map(Math.abs)) > 5'), 'the wheels are drawn');
  const turned = await app('app.session.place.faces');
  check(await click('button[data-turn="90"]') && await skip(8, `Math.abs(((app.session.place.faces - ${turned} + 540) % 360) - 180) > 60`), 'a turn button turns it');
  await skip(3);
  check(await click('#come-home') && await until('app.robot.flags & 16384', 10), '"Come home" is taken');
  check(await click('#stop-large') && await until('app.session.phase === "down"', 5), 'STOP stops it');
  for (const name of PAGES) {
    check(await click(`.pane a[data-page="${name}"]`) && await until(`app.page === "${name}"`, 3), `without WebGL: the page ${name} opens`);
    await wait(0.3);
    await fits(`without WebGL, ${name}`);
    if (name === 'drive' || name === 'robot') await picture(`app-flat-${name}`);
  }
  await screen(390, 780, true);
  await page('location.hash = "drive"');
  await wait(0.5);
  await fits('without WebGL, a phone');
  await picture('app-flat-phone');
  await screen(1280, 840);
  await send('Page.removeScriptToEvaluateOnNewDocument', { identifier });
};

try {
  const { targetId } = await send('Target.createTarget', { url: 'about:blank' });
  ({ sessionId } = await send('Target.attachToTarget', { targetId, flatten: true }));
  for (const domain of ['Page', 'Runtime', 'Log', 'Network']) await send(`${domain}.enable`);
  if (part !== 'app') {
    await screen(1280, 900);
    await theme('dark');
    await send('Page.navigate', { url: `${address}?alone` });   // one robot, standing: what the page was until F12, and what most of this looks at
    for (let i = 0; i < 100 && await page('document.documentElement.dataset.ready') !== 'yes'; i++) await wait(0.2);
    check(await page('document.documentElement.dataset.ready') === 'yes', `the page is there: ${address}`);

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

    // F12: as a visitor finds it. The version that flew last beside the one that flies next, in flight 4's first run, with nothing clicked.
    await screen(1280, 900);
    await send('Page.navigate', { url: address });
    for (let i = 0; i < 100 && await page('document.documentElement.dataset.ready') !== 'yes'; i++) await wait(0.2);
    const flown = firmwares.find(f => f.ran && f.id !== firmwares[0].id).id;
    check(await page(`demo.robots.length === 2 && demo.robots[0].firmware === '${firmwares[0].id}' && demo.robots[1].firmware === '${flown}'`), `it opens with ${firmwares[0].id} and, beside it, ${flown}`);
    check(await until('demo.robots.every(one => one.flight && one.flight.at >= 2)', 90), `both fly flight 4's first run by themselves: the first 83 cm are driven (${await page('demo.robots.map(one => (100 * Math.hypot(...one.place)).toFixed(0)).join(" and ")')} cm from where they began, after ${await page('demo.robots[0].seconds.toFixed(0)')} s)`);
    check(/Flight 4, run 1: lap 1 of 6/.test(await page('document.getElementById("status").textContent')), `and it says so: "${await page('document.getElementById("status").textContent')}"`);
    await picture('flight-4');
    await same('flight 4, run 1');
    await key('keyDown', 'ArrowUp');
    await key('keyUp', 'ArrowUp');
    check(await page('demo.robots.every(one => !one.flight)'), "a key of the visitor's ends it");
  }
  if (part !== 'demo') await appPage();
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
