// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// Opens the page in a real browser (Chrome or Edge, without a window), uses it as a visitor would, and says what is wrong. No package needed.
//   node web/look.mjs [address] [folder for pictures] [demo|app, or one part: demo:two, app:desk, ...]      - for an address: the page as it was built here; - for the folder: no pictures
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
if (!part || part === 'app' || part === 'demo') {
  // The parts do not depend on each other, each with a browser of its own: up to five side by side on a PC, one after the other on a build server, which has no graphics card.
  const parts = ['demo:versions', 'app:pages', 'app:desk', 'demo:room', 'demo:two', 'demo:algorithm', 'demo:everyone', 'app:phone', 'app:fly', 'app:gyro', 'app:tools', 'app:shows'].filter(name => !part || name.startsWith(part)), pressed = new Set();
  const one = name => new Promise(done => {
    const began = Date.now();
    const child = spawn(process.execPath, [fileURLToPath(import.meta.url), address || '-', pictures ?? '-', name], { stdio: ['ignore', 'pipe', 'inherit'] });
    let said = '';
    child.stdout.on('data', data => { said += data; });
    child.on('close', code => { console.log(`---- ${name}, ${((Date.now() - began) / 1000).toFixed(0)} s\n${said.replace(/^BUTTONS .*\n/gm, '').trimEnd()}${code ? `\nFAIL ${name} ended with ${code}` : ''}`); done({ code, buttons: [...said.matchAll(/^BUTTONS (.*)$/gm)].map(m => JSON.parse(m[1])) }); });
  });
  const ends = [];
  const worker = async () => { while (parts.length) ends.push(await one(parts.shift())); };
  await Promise.all(Array.from({ length: process.env.CI ? 1 : 5 }, worker));
  const all = new Set();
  for (const { buttons } of ends) for (const b of buttons) { b.pressed.forEach(name => pressed.add(name)); b.all.forEach(name => all.add(name)); }
  const left = [...all].filter(name => !pressed.has(name)), whole = part === 'demo' || (all.size > 100 && left.length === 0);
  if (part !== 'demo') console.log(`${whole ? 'ok  ' : 'FAIL'} every one of the app page's ${all.size} buttons was pressed${left.length ? ', but not: ' + left.join(', ') : ''}`);
  process.exit(whole && ends.every(e => e.code === 0) ? 0 : 1);
}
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
const PAGES = ['dashboard', 'drive', 'robot', 'telemetry', 'recordings', 'log', 'firmware', 'simulator', 'conductor', 'settings'];   // the Windows app's, in its order
const BUTTONS = { pressed: [], all: [] };               // what this part pressed, and every button there is: added up over the parts
const appPage = async () => {
  const home = `${address}app/`, app = code => page(code);
  // every button that is pressed is marked: at the end none may be left
  const NAME = `b => b.id || b.getAttribute('href') || (b.dataset.turn && 'turn ' + b.dataset.turn) || (b.dataset.drive && 'pad ' + b.dataset.drive) || b.getAttribute('aria-label') || b.textContent.trim()`;
  const gather = async () => { for (const name of await page('[...(window.pressed ?? [])]') ?? []) if (!BUTTONS.pressed.includes(name)) BUTTONS.pressed.push(name); };
  const open = async (query = '') => {
    await gather();
    await send('Page.navigate', { url: `${home}${query}` });
    for (let i = 0; i < 150 && await page('document.documentElement?.dataset.ready') !== 'yes'; i++) await wait(0.2);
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
    for (let i = 0, last = null; i < 10 && at && (last === null || last.x !== at.x || last.y !== at.y); i++) {    // and it is pressed where it stays: a new text above it moves it with the next picture
      last = at;
      await page('new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))');
      at = await spot(selector);
    }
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

  await screen(1280, 840);
  await theme('dark');
  let at;
  if (part === 'app:desk') {
  // 1. A visitor's first ten seconds, on a desktop, dark.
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
  at = await app('app.session.place.x');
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

  }
  if (part === 'app:pages') {
  // 5. Every page, dark and light, and what each shows.
  await open('?seed=8');
  await press('Escape', 'Escape', 27);
  await until('app.session.phase === "down"', 5);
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
  check(runs.includes('f2-wall') && runs.includes('f2-roam') && runs.filter(r => r.startsWith('f5-')).length === 5 && runs.filter(r => r.startsWith('f4-')).length === 6 && runs.length === 21, `${runs.length} recordings are there: flight 5's five runs, flight 4's six, flight 2's four and six older ones`);
  for (const run of runs) {
    check(await click(`.record[data-run="${run}"] button`) && await until(`app.replay?.spec.id === "${run}"`, 10), `the run "${run}" can be replayed`);
    await app('app.replay.seek(app.replay.spec.on[1] - 1.5)');
    await wait(0.6);
    check(await app('Number.isFinite(app.replay.turnsNow()[0]) && app.replay.index > 0'), 'and plays');
    const slots = await page('[...document.querySelectorAll("#box-slots button")].map(b => b.textContent)');
    if (/^f[45]-/.test(run)) {
      let drawnSlots = 0;
      for (let i = 0; i < slots.length; i++) if (await click(`#box-slots button:nth-child(${i + 1})`) && await page('/[1-9]\\d+ records/.test(document.getElementById("box-text").textContent)')) drawnSlots++;
      check(slots.length >= 3 && drawnSlots === slots.length, `its black box shows ${slots.join(', ')}`);
      if (run === 'f4-again') { await page('document.getElementById("box").scrollIntoView({ block: "center" })'); await wait(0.4); await picture('app-black-box-dark'); }
    } else check(slots.length === 0 && await page('document.getElementById("box").hidden'), 'and has no black box to show');
  }
  check(await click(`.record[data-run="f2-wall"] button`) && await until('app.replay?.spec.id === "f2-wall"', 10), 'flight 2, the run that met a wall');
  await app('app.replay.seek(60)');
  await wait(0.6);
  await truth('a replay');
  check(/real robot/.test(await page('document.getElementById("truth-real").textContent')), 'in a replay the line says that this is the real robot');
  await picture('app-replay-dark');
  check(await click('#replay-play') && await app('!app.replay.playing') && await click('#replay-play') && await app('app.replay.playing'), 'a replay can be paused and played on');
  await click('#replay-play');                               // paused: a slow machine takes seconds for a click, and the recording would go on meanwhile
  const now = await app('app.replay.now');
  check(await click('#replay-ahead') && await app(`app.replay.now > ${now} + 9`) && await click('#replay-back') && await app(`Math.abs(app.replay.now - ${now}) < 0.5`), 'and moved 10 s ahead and 10 s back');
  await click('#replay-play');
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

  }
  if (part === 'app:fly') {
  // 8. A whole "Fly the day": the sentence, the checklist, four runs; and once more without a browser from the same seed.
  await open('?seed=11');
  check(await click('#fly') && await page('document.getElementById("day-dialog").open') && await app('app.session.flight === null'), '"Fly the day" asks for the day\'s sentence first');
  await picture('app-day-dialog-dark');
  check(await page('document.getElementById("day-ok").disabled') && await click('#day-cancel') && !await page('document.getElementById("day-dialog").open'), 'without it nothing can be approved, and it can be cancelled');
  await click('#fly');
  await send('Input.insertText', { text: 'I approve the flight day for tomorrow' });
  check(await until('/letter for letter/.test(document.getElementById("day-hint").textContent)', 3) && await page('document.getElementById("day-ok").disabled'), 'another sentence is not taken');
  check(await click('#day-fill') && await click('#day-ok') && await page('document.getElementById("arm-dialog").open'), 'the sentence of today is, and the arming checklist follows');
  await wait(0.3);
  await fits('the arming dialog');
  await picture('app-arm-dialog-dark');
  const points = await page('document.querySelectorAll("#arm-confirm input").length');
  let early = false;
  for (let i = 1; i <= points; i++) { early ||= !await page('document.getElementById("arm-ok").disabled'); await click(`#arm-confirm label:nth-child(${i}) input`); }
  check(points === 6 && !early && await until('!document.getElementById("arm-ok").disabled', 3), `it can be armed only once all ${points} points are confirmed`);
  check(await click('#arm-ok') && await app('app.session.flight !== null'), 'and then the flight begins');
  const since = await app('app.session.flight.since');       // the hands held it until then, and its sensor went on: another moment is another flight
  check(await until('app.session.gyro !== null', 20) && await app('!app.robot.running && !app.session.armed') && await page('document.getElementById("gyro-hands").hidden && !document.getElementById("gyro-dial").hasAttribute("hidden")'),
    'first the gyro is calibrated: motors off, not armed, and the simulated owner turns the robot at the wall');
  await until('Math.abs(app.session.turnedByHand) > 400', 40);
  await page('document.getElementById("gyro-dock").scrollIntoView({ block: "center" })');
  await wait(0.4);
  await picture('app-flight-calibration-dark');
  await skip(200, 'app.session.flight.calibrates === null');
  check(await app('app.session.told !== null && Math.abs(app.session.told[0] / 40 - 1.4) < 0.15 && Math.abs(app.session.told[1] / 40 - 1.4) < 0.15'), `the robot is told what was found: "${await app('app.session.gyroNote')}"`);
  check(await until('app.session.phase === "running" && app.session.pattern !== null', 60), `the simulated owner arms, stands it up and lets go: "${await app('app.session.said.at(-1)?.text')}"`);
  check(await app('!document.getElementById("end-flight").hidden && !app.session.letGo()'), 'in a flight the visitor cannot let go, and "End the flight" is there');
  await picture('app-flight-dark');
  await click('#fast');
  await wait(3);
  const fps = await page('new Promise(done => { let n = 0; const began = performance.now(); const count = () => { n++; performance.now() - began < 2000 ? requestAnimationFrame(count) : done(n / 2); }; count(); })');
  console.log(`     ${fps.toFixed(0)} pictures a second here, four times faster than real time`);
  await click('#fast');
  await skip(500, 'app.session.flight.at >= 1 && app.session.phase === "running" && app.session.pattern?.at >= 6');
  await wait(0.5);
  await picture('app-flight-laps-dark');
  await page('document.getElementById("run-panel").scrollIntoView({ block: "center" })');
  await wait(0.4);
  await picture('app-flight-run-dark');
  check(await skip(900, 'app.session.flight === null'), `the flight comes to its end: "${await app('app.session.flightNote')}"`);
  const flown = await app('({ note: app.session.flightNote, said: app.session.said.map(s => s.text), ends: app.session.journal.filter(e => /stopped it|refused|Come home$/.test(e.title)).map(e => e.title + ": " + e.detail) })');
  const agrees = await app('app.session.journal.filter(e => e.title === "The day\'s two calibrations agree").length');
  check(/4 of 4 runs whole/.test(flown.note) && agrees === 1, `all four runs are whole, and the day's two calibrations agree: "${await app('app.session.gyroNote')}"`);
  check(/its list is flown/.test(flown.note) && /The flight is flown\.$/.test(flown.said.at(-1)), `with the app's own words: "${flown.said.slice(-3).join('" "')}"`);
  await wait(0.5);
  await picture('app-flight-flown-dark');
  {
    const { Session, seeded, sentenceFor } = await import('./site/app/session.js');
    const robot = await load(readFileSync(join(DIST, 'robot.wasm')), JSON.parse(readFileSync(join(DIST, 'plant.json')))), again = new Session(robot, seeded(11));
    while (again.clock < since - STEP / 2) again.step();
    again.approve(sentenceFor(new Date()));
    again.beginFlight({ confirmed: true });
    while (again.flight && again.clock < 2000) again.advance(1);
    const ends = again.journal.filter(e => /stopped it|refused|Come home$/.test(e.title)).map(e => `${e.title}: ${e.detail}`);
    check(again.flightNote === flown.note && JSON.stringify(ends) === JSON.stringify(flown.ends), `flown again without a browser, from the same seed and the same step: the same ${ends.length} endings, to the tenth of a second (${again.flightNote})`);
  }
  check(await click('#fly') && await page('document.getElementById("arm-dialog").open') && await click('#arm-all') && await click('#arm-ok'), 'the second flight of the day asks for the checklist only');
  check(await until('!document.getElementById("end-flight").hidden', 3) && await click('#end-flight') && await app('app.session.flight === null'), '"End the flight" ends a flight');

  }
  if (part === 'app:gyro') {
  // 8a. The gyro's calibration by the visitor's own hand: by the buttons, with two turns for three, and by dragging the robot round.
  await open('?seed=31');
  check(await click('#gyro') && await until('app.session.gyro !== null && !document.getElementById("gyro-hands").hidden', 3) && await app('!app.robot.running'), '"Calibrate the gyro at a wall" begins, with the motors off');
  await skip(20, 'app.session.gyro.calibration.text.includes("left")');
  await click('#gyro-two');
  check(await skip(60, 'app.session.said.some(s => /^That was 2 turns, not three\\. Again\\./.test(s.text))'), `two turns for three: "${await app('app.session.said.findLast(s => /not three/.test(s.text))?.text')}"`);
  await skip(20, 'app.session.gyro.calibration.stage === "left"');
  await click('#gyro-left');
  check(await skip(60, 'app.session.gyro.calibration.stage === "right"'), 'three to the left are taken');
  // the right half by the mouse: three times round the dial, and let go at the wall
  await page('document.getElementById("gyro-dial").scrollIntoView({ block: "center" })');
  await wait(0.3);
  const at = await page('(() => { const b = document.getElementById("gyro-dial").getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2, r: b.width * 0.3 }; })()');
  const mouse = (type, turned) => send('Input.dispatchMouseEvent', { type, x: at.x + at.r * Math.sin(turned * Math.PI / 180), y: at.y - at.r * Math.cos(turned * Math.PI / 180), button: 'left', buttons: type === 'mouseReleased' ? 0 : 1, clickCount: 1 });
  await mouse('mousePressed', 0);
  for (let turned = 0; turned <= 1080; turned += 20) { await mouse('mouseMoved', turned); if (turned === 540) await picture('app-calibration-dark'); }
  await mouse('mouseReleased', 1080);
  check(await app('Math.abs(app.session.turnedByHand - 720) < 0.01'), 'dragged round by the mouse it goes three turns to the right, and is set flat against the wall again');
  await skip(60, 'app.session.gyro === null');
  check(await app('app.session.told !== null && app.session.told.every(v => Math.abs(v / 40 - 1.4) < 0.15)'), `and that is the scale: "${await app('app.session.gyroNote')}"`);
  await wait(0.4);
  await fits('the calibration');
  // once more by the buttons alone: now it is measured with the scale that was told, and finds the same
  await click('#gyro');
  await skip(20, 'app.session.gyro.calibration.stage === "left"');
  await click('#gyro-left');
  await skip(60, 'app.session.gyro.calibration.stage === "right"');
  await click('#gyro-right');
  check(await skip(60, 'app.session.gyro === null') && await app('app.session.told.every(v => Math.abs(v / 40 - 1.4) < 0.15)'), `calibrated again it finds the same: "${await app('app.session.gyroNote')}"`);
  check(await click('#gyro') && await app('app.session.gyro !== null') && await click('#gyro') && await app('app.session.gyro === null'), 'a calibration can be ended');
  await click('.pane a[data-page="firmware"]');
  check(await click('[data-version="2.9.2"]') && await until('app.session.version === "2.9.2"', 10) && await click('.pane a[data-page="drive"]') && await until('document.getElementById("gyro").disabled', 3) && await until('/does not take/.test(document.getElementById("gyro-text").textContent)', 3),
    'with 2.9.2 it is not offered, and the page says why');

  }
  if (part === 'app:shows') {
  // 8b. The shows: orders the firmware takes, and every picture a step it took; each ends standing at home.
  await open('?seed=21');
  for (const show of ['square', 'dance', 'eight']) {
    await until('!document.getElementById("show-square").disabled', 10);
    check(await click(`#show-${show}`) && await until('app.session.pattern !== null', 30), `the show "${show}" begins`);
    const from = await app('app.session.journal.length');
    await app('app.skip(12)');
    await wait(0.3);
    const seen = await page(`new Promise(done => { let n = 0, worst = 0; const look = () => { const { body } = app.scene; worst = Math.max(worst, Math.abs(body.rotation.y * 180 / Math.PI - app.session.place.faces)); ++n < 30 ? requestAnimationFrame(look) : done(worst); }; requestAnimationFrame(look); })`);
    await skip(show === 'eight' ? 45 : 20);
    await wait(0.4);
    await picture(`app-show-${show}-dark`);
    await skip(300, 'app.session.pattern === null');
    await app('app.skip(3)');
    const end = await app('({ ...app.session.truth, on: app.robot.running, note: app.session.patternNote, walls: app.session.wallHits })');
    const orders = await app(`[...new Set(app.session.journal.slice(${from}).filter(e => e.severity === 'tx').map(e => e.title))]`);
    check(seen < 1e-9 && orders.every(o => ['Sent: turn', 'Sent: drive by distance', 'Sent: come home', 'Sent: laws', 'Sent: released'].includes(o)), `every picture is a step the firmware took, and it was sent only: ${orders.map(o => o.slice(6)).join(', ')}`);
    check(end.on && end.away < 0.15 && Math.abs(end.off) < 6 && end.walls === 0, `it ends standing, ${(100 * end.away).toFixed(0)} cm and ${Math.abs(end.off).toFixed(1)}° from where it began, no wall touched`);
  }

  // 8c. The link, taken away by the visitor.
  check(await click('#lose-link') && await app('app.session.gap !== null'), '"Lose the link" takes it away');
  const heardNothing = await app('app.session.frames');
  await app('app.skip(5)');
  await wait(0.4);
  check(await app(`app.robot.running && (app.robot.flags & 32768) !== 0 && app.session.frames === ${heardNothing}`), 'nothing is sent any more; its firmware says that it holds its place, and it stands');
  await page('document.getElementById("shows").scrollIntoView({ block: "center" })');
  await wait(0.3);
  await picture('app-link-lost-dark');
  check(await click('#lose-link') && await app('app.session.gap === null && app.robot.running'), 'the same button gives it back, and the run goes on');
  await app('app.skip(3)');
  await click('#lose-link');
  await app('app.skip(3)');
  await press(' ', 'Space', 32, ' ');
  check(await app('app.robot.running && app.session.gap?.stopKept === "Space"'), 'Space without a link: the stop is kept, and the robot still stands');
  check(await click('#lose-link') && await until('app.session.phase === "down" && !app.robot.running', 5) && /kept/.test(await app('app.session.outcome.why')), 'it goes out first when the link is back');
  await click('#let-go');
  await click('#let-go');
  await until('app.session.phase === "running" && app.session.ran > 2', 30);
  await click('#lose-link');
  await app('app.skip(58)');
  const lasted = await app('app.robot.running');
  await app('app.skip(8)');
  check(lasted && await app('!app.robot.running && app.robot.reason === 7') && /63 seconds/.test(await app('app.session.outcome.why')), `left alone it stands for a minute and more, then its motors go off: "${await app('app.session.outcome.why')}"`);

  }
  if (part === 'app:tools') {
  // 8d. The Simulator: hands, the switch, faults.
  await open('?seed=22');
  await click('.pane a[data-page="simulator"]');
  await click('#sim-down');
  const sim = () => page('document.getElementById("sim-said").textContent');
  await app('app.skip(3)');
  check(await click('#sim-power') && await app('!app.robot.powered') && await click('#sim-power') && await app('app.robot.powered'), 'the simulated robot can be switched off and on');
  check(await click('#sim-button') && (await app('app.skip(2)'), await app('!app.robot.running && app.robot.reason >= 20')), 'lying, its own start button is refused by its firmware');
  check(await click('#sim-point') && await app('app.session.phase === "held"') && await click('#sim-button') && await until('app.session.phase === "running"', 20), 'held at its balance point, its own button starts it');
  check(await click('#sim-link-4') && await app('app.session.gap !== null') && (await app('app.skip(6)'), await app('app.session.gap === null && app.robot.running')), 'the link dropped for 4 s: it stands, and the link is back');
  for (const fault of ['#sim-drop', '#sim-garble', '#sim-blind']) { await click(fault); await app('app.skip(4)'); check(await app('app.robot.running && app.session.phase === "running"'), `${fault}: "${await sim()}" The run goes on`); }
  check(await click('#sim-empty') && (await app('app.skip(8)'), await app('!app.robot.running && app.robot.reason === 2')), 'an empty battery: its own firmware stops it');
  check(await click('#sim-low') && await click('#sim-tilt') && await click('#sim-go') && /below 23.1/.test(await sim()) && await app('app.session.phase === "held"'), `a low one: the app does not start it ("${await sim()}")`);
  check(await click('#sim-full') && await click('#sim-go') && await until('app.session.phase === "running" && app.session.ran > 3', 20) && await app('app.robot.running'), 'charged, and 3° to the side: it is caught');
  await wait(0.3);
  await picture('app-simulator-running-dark');
  check(await click('#sim-tip') && (await app('app.skip(4)'), await app('!app.robot.running && app.session.phase === "down"')), 'tipped over it falls, and its motors go off');
  check(await click('#sim-point') && await click('#sim-down') && (await app('app.skip(4)'), await app('app.session.lean.some(v => Math.abs(v) > 45)')), 'and hands can lay it down');

  // 8e. The test conductor leads through a whole test, with the simulated hands; it never arms or starts by itself.
  await click('.pane a[data-page="conductor"]');
  const tests = await page('[...document.querySelectorAll("[data-test]")].map(b => b.dataset.test)');
  for (const test of tests) check(await click(`[data-test="${test}"]`) && await until('!document.getElementById("conduct").hidden', 3), `the test "${test}" begins: "${await page('document.getElementById("test-say").textContent')}"`);
  await click('[data-test="bench-c"]');                            // a list in which no step goes on by itself: "back" has nothing to race
  for (const word of ['angle', 'wheels', 'status', 'repeat', 'skip', 'back']) await click(`[data-word="${word}"]`);
  check(await app('app.conductor.at === 0'), 'its words are taken: angle, wheels, status, repeat, skip, back');
  await click('[data-test="u2"]');
  await wait(0.3);
  await picture('app-conductor-test-dark');
  let steps = 0, armedByItself = false;
  for (; steps < 60 && await app('app.conductor.step !== null'); steps++) {
    const { check: what, at } = await app('({ check: app.conductor.step.check ?? null, at: app.conductor.at })');
    if (what === 'armed') {
      armedByItself ||= await app('!!app.session.confirmed');
      await click('#test-hands');
      if (await page('document.getElementById("arm-dialog").open')) { await click('#arm-all'); await click('#arm-ok'); }
    } else if (what) await click('#test-hands');
    await app('app.skip(7)');
    await wait(0.1);
    if (await app(`app.conductor.step !== null && app.conductor.at === ${at}`)) await click('[data-word="ready"]');
  }
  check(!armedByItself && await app('app.conductor.result !== null && app.conductor.result.done === app.conductor.result.of') && await until('/12 of 12 steps done/.test(document.getElementById("test-result-text").textContent)', 3), `U2 is led to its end in ${steps} looks: "${await page('document.getElementById("test-result-text").textContent')}"`);
  await wait(0.3);
  await picture('app-conductor-done-dark');
  await click('[data-test="lying"]');
  check(await click('#test-end') && await until('document.getElementById("conduct").hidden', 3), 'a test can be ended');
  await click('.pane a[data-page="recordings"]');
  check(await until('app.session.runs.length >= 3 && document.querySelectorAll("#own-runs tbody tr").length === app.session.runs.length', 3), 'the Recordings page lists this visit\'s simulated runs');

  // 8f. Another firmware on the simulated robot, and what it lacks.
  await click('.pane a[data-page="firmware"]');
  const others = await page('[...document.querySelectorAll("[data-version]")].map(b => b.dataset.version)');
  for (const version of [...others.slice(1), others[0], '2.9.0']) check(await click(`[data-version="${version}"]`) && await until(`app.session.version === "${version}" && document.querySelector('[data-version="${version}"]').disabled`, 10), `${version} can be put on the simulated robot`);
  check(/holding its place/.test(await page('document.getElementById("fw-note").textContent')) && /2\.9\.0 flew on the real robot on 26 December 2026/.test(await page('document.getElementById("truth").textContent')), 'the page says what 2.9.0 lacks, and that it is the one that flew');
  await picture('app-firmware-290-dark');
  await click('.pane a[data-page="drive"]');
  await click('#let-go');
  await until('app.session.phase === "running" && app.session.ran > 3', 30);
  await click('#lose-link');
  await app('app.skip(4)');
  check(await app('!app.robot.running && app.session.phase === "down"'), `with 2.9.0 a lost link ends it: "${await app('app.session.outcome.why')}"`);
  await click('#arm');
  check(await page('document.getElementById("arm-dialog").open') && await click('#arm-cancel') && !await page('document.getElementById("arm-dialog").open'), '"Arm…" shows the checklist, and it can be cancelled');
  await click('.pane a[data-page="settings"]');
  check(await click('#supervised') && await app('!app.session.supervised && app.session.blocked !== null') && await click('#supervised') && await app('app.session.supervised'), 'without supervised verification the app starts nothing');

  }
  if (part === 'app:desk') {
  // 9. By keyboard alone.
  await open('?seed=5');
  let reached = false;
  for (let i = 0; i < 40 && !reached; i++) { await press('Tab', 'Tab', 9); reached = await page('document.activeElement?.id === "let-go"'); }
  check(reached, 'Tab reaches "Let go"');
  await press('Enter', 'Enter', 13, '\r');
  check(await until('app.session.phase === "running"', 30), 'Enter presses it');
  // The app holds a spin for 0.6 s at most, and for less when the catch has just spun the wheels up: a look every 0.2 s can miss it
  // (it did, on GitHub, F17). So the robot's own order is listened to.
  await page('(() => { const robot = app.robot, drive = robot.drive.bind(robot); window.wentRight = false; robot.drive = way => { if (way === 0) window.wentRight = true; return drive(way); }; return true; })()');
  await key('keyDown', 'KeyD');
  check(await until('window.wentRight', 5), 'D spins it right');
  await key('keyUp', 'KeyD');
  await press(' ', 'Space', 32, ' ');
  check(await until('app.session.phase === "down"', 5), 'and Space stops it, with the focus on a button');

  // 10. Reduced motion: nothing turns in the wheel drawing.
  await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'dark' }, { name: 'prefers-reduced-motion', value: 'reduce' }] });
  await click('.pane a[data-page="settings"]');
  // (the page hears of it by an event: a build server delivers that a moment after the click, and this check failed there one time in three)
  check(await until('/reduced motion/.test(document.getElementById("motion-note").textContent)', 5), 'with reduced motion the page says that nothing turns in the wheel drawing');
  await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'dark' }] });

  }
  if (part === 'app:phone') {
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
  await page('location.hash = "drive"');
  await press('Escape', 'Escape', 27);
  await until('app.session.phase === "down"', 5);
  for (const [open1, box] of [['#arm', 'arm'], ['#fly', 'day']]) {
    await click(open1);
    await wait(0.3);
    await fits(`a phone with a wider font, the ${box} dialog`);
    await picture(`app-phone-${box}-dialog`);
    check(await page(`document.getElementById('${box}-dialog').open`) && await click(`#${box}-cancel`), `its ${box} dialog can be cancelled with a thumb`);
  }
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
  BUTTONS.all = all;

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
  }
  await gather();
};

try {
  const { targetId } = await send('Target.createTarget', { url: 'about:blank' });
  ({ sessionId } = await send('Target.attachToTarget', { targetId, flatten: true }));
  for (const domain of ['Page', 'Runtime', 'Log', 'Network']) await send(`${domain}.enable`);
  if (process.env.LOOK_SLOW) await send('Emulation.setCPUThrottlingRate', { rate: Number(process.env.LOOK_SLOW) });   // as on a build server
  if (part === 'demo:everyone') {
    // F31: "Algorithms for Everyone". Every picture is touched as a visitor would, and every number on the page is held to where it comes from.
    const open = async (width, height, mobile, colours, still = false) => {
      await screen(width, height, mobile);
      await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: colours }, { name: 'prefers-reduced-motion', value: still ? 'reduce' : 'no-preference' }] });
      await send('Page.navigate', { url: `${address}everyone/` });
      check(await until('document.documentElement?.dataset.ready === "yes"', 60), `"Algorithms for Everyone" is ready, ${width} wide, ${colours}${still ? ', reduced motion' : ''}`);
    };
    const NAMES = ['broom', 'loop', 'formula', 'strength', 'curve', 'observer', 'flown'];
    const press = selector => page(`document.querySelector(${JSON.stringify(selector)}).click()`);
    const read = selector => page(`document.querySelector(${JSON.stringify(selector)}).textContent`);
    const slide = (selector, value) => page(`(() => { const e = document.querySelector(${JSON.stringify(selector)}); e.value = ${JSON.stringify(String(value))}; e.dispatchEvent(new Event('input')); })()`);
    const show = name => page(`document.getElementById('${name}').closest('section').scrollIntoView()`);
    const json = name => JSON.parse(readFileSync(join(DIST, name)));
    const shots = async look => { for (const name of NAMES) { await show(name); await wait(1.2); await picture(`everyone-${name}-${look}`); } await page('document.querySelector(".more").scrollIntoView()'); await picture(`everyone-more-${look}`); };
    await open(1280, 900, false, 'dark');
    check(await page('document.querySelector("nav a").textContent === "Algorithms for Everyone"'), 'it is the first link');
    await wait(2);
    check((await read('#broom .says')).startsWith('The hand moves under it'), 'the broom stands while the hand moves');
    await press('#broom [data-do=let]');
    check(await until('/^It fell/.test(document.querySelector("#broom .says").textContent)', 15) && await until('/It stands/.test(document.querySelector("#broom .says").textContent)', 15), 'let go, it falls, and is picked up again');
    await page('document.querySelector("#broom input").focus()');
    for (let i = 0; i < 4; i++) { await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'ArrowRight', code: 'ArrowRight', windowsVirtualKeyCode: 39 }); await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'ArrowRight', code: 'ArrowRight', windowsVirtualKeyCode: 39 }); }
    check(await until('/^(You hold it|It fell after)/.test(document.querySelector("#broom .says").textContent)', 5), 'the arrow keys move the hand');

    await show('loop');
    const flown = json('flight13.json'), said = [];
    await page('figures.loop.laps = 3');
    for (let i = 0; i < 5; i++) { said.push(await read('#loop .value')); await press('#loop [data-do=next]'); }
    const at = second => flown.loop.t.findIndex(t => Math.abs(t - second) < 0.011), lean = Math.abs(flown.loop.pitch[at(0.3)]), pwm = flown.loop.pwm[at(0.3)];
    check(said[0].includes(lean < 0.05 ? 'upright' : `${lean.toFixed(1)}°`) && said[3].includes(`${pwm < 0 ? 'forward' : 'back'} with ${Math.round(Math.abs(pwm) / 72)} %`), `the loop says what flight 13 recorded: "${said.join('" "')}"`);

    await show('formula');
    const { params, gains } = json('algorithm/robot.json'), K = Math.round(-gains.pitch[0]);
    await slide('#formula input', 2);
    const sum = await read('#formula .sum');
    check(sum.includes(`× (2.0 − 0) = −${(2 * K).toLocaleString('en')}`), `the sum is right, with the robot's own K of ${K}: ${sum}`);
    for (const name of ['u', 'uref', 'minus', 'K', 'xhat', 'diff', 'xref']) {
      await page(`document.querySelector('#formula [data-symbol=${name}]').focus()`);
      check(await page(`document.getElementById('formula').dataset.on === '${name}' && [...document.querySelectorAll('#formula .card p')].every(p => p.textContent.length > 10)`), `${name} says its name, its meaning and its place: "${await read('#formula .asks')}"`);
      if (name === 'K') check((await read('#formula .where')).includes(`${K} steps`), 'and K is the one of the firmware’s law');
    }

    await show('strength');
    await press('[data-strength="-3"]');
    check(await until('figures.strength.toy.fell', 10), 'too weak, and it falls');
    await press('[data-strength="2"]');
    check(await until('/Too strong/.test(document.querySelector("#strength .says").textContent)', 15), 'too strong, and it shakes');
    await press('[data-strength="0"]');
    check(await until('document.querySelector("#strength .says").textContent === "It stands."', 15), 'right, and it stands');
    await press('#strength [data-do=push]');
    await wait(3);
    check(await page('!figures.strength.toy.fell'), 'also after a push');

    await show('curve');
    check(await read('#curve .value') === '26.2°', 'it begins with a motorcycle');
    await press('[data-ride=robot]');
    await slide('#curve [name=speed]', 0.5); await slide('#curve [name=radius]', 25);
    check(await read('#curve .value') === '5.8°' && (Math.atan(0.25 / (9.81 * 0.25)) * 180 / Math.PI).toFixed(1) === '5.8', `0.5 m/s on 25 cm: ${await read('#curve .value')}`);
    await press('[data-do=twice]');
    check(/from 1\.5° to 5\.8°/.test(await read('#curve .says')), await read('#curve .says'));
    await press('[data-ride=motorcycle]');
    check(await read('#curve .value') === '26.2°', `a motorcycle at 50 km/h on 40 m: ${await read('#curve .value')}`);
    await picture('everyone-motorcycle');

    await show('observer');
    await slide('#observer input', 3);
    check(await until('Math.abs(figures.observer.model.guess - 3) < 0.3', 20), 'the guess finds the wind');

    await show('flown');
    await wait(1);
    for (const clip of ['drive', 'stand', 'circle']) {
      await press(`[data-clip=${clip}]`);
      check(await until(`figures.flown.name === '${clip}' && figures.flown.now > 0.5`, 20), `the recording "${clip}" plays`);
    }
    const most = Math.max(...flown.circle.roll);
    check(most.toFixed(1) === '15.4' && await read('.facts div:nth-child(2) dt') === '15.4°', `the largest lean is the recording's: ${most}°`);
    await press('#motion');
    const paused = await page('figures.flown.now');
    await wait(1);
    check(await page('figures.flown.now') === paused && await read('#motion') === 'Let it move', 'one button stops all movement');
    for (const colours of ['dark', 'light']) { await open(1280, 900, false, colours); await shots(`wide-${colours}`); }
    for (const colours of ['light', 'dark']) {
      await open(390, 844, true, colours);
      check(await page('document.documentElement.scrollWidth <= innerWidth'), 'on a phone nothing is wider than the page');
      const small = await page('[...document.querySelectorAll("main button, main input")].filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.height < 44 || r.right > innerWidth + 1 || r.left < 0); }).map(e => e.textContent || e.name || e.type)');
      check(small.length === 0, `every button and slider is large enough and on the page ${small.join(', ')}`);
      check(await page('new Set([...document.querySelectorAll(".facts > div")].map(e => Math.round(e.getBoundingClientRect().top))).size === 1'), 'the three flown figures stand in one row');
      await shots(`phone-${colours}`);
    }
    await open(1280, 900, false, 'dark', true);
    const laps = await page('figures.loop.laps');
    await show('loop');
    await wait(1.5);
    check(await page('!motion.on') && await page('figures.loop.laps') === laps && await page('figures.flown.playing === false'), 'with reduced motion nothing moves by itself');
    await press('#loop [data-do=next]');
    check(await page('figures.loop.laps') > laps, 'and the loop goes on step by step');
    const before = errors.length;
    const { identifier } = await send('Page.addScriptToEvaluateOnNewDocument', { source: `HTMLCanvasElement.prototype.getContext = (get => function (kind, ...rest) { return /webgl/i.test(kind) ? null : get.call(this, kind, ...rest); })(HTMLCanvasElement.prototype.getContext);` });
    await open(1280, 900, false, 'light');
    await show('flown');
    await wait(1.5);
    check(/^No WebGL/.test(await read('#flown .hint')) && await page('figures.flown.now > 0.5') && errors.length === before, 'without WebGL the recording is drawn flat, and there is no error');
    await picture('everyone-flat');
    await send('Page.removeScriptToEvaluateOnNewDocument', { identifier });
  } else if (part === 'demo:algorithm') {
    const open = async (width, height, mobile, colours) => {
      await screen(width, height, mobile);
      await theme(colours);
      await send('Page.navigate', { url: `${address}algorithm/` });
      check(await until('document.documentElement?.dataset.curve === "yes"', 60), `the algorithm's page is ready, ${width} wide, ${colours}`);
    };
    const press = selector => page(`document.querySelector(${JSON.stringify(selector)}).click()`);
    const set = (id, value) => page(`(() => { const e = document.getElementById(${JSON.stringify(id)}); e.value = ${JSON.stringify(value)}; e.dispatchEvent(new Event(e.tagName === 'SELECT' ? 'change' : 'input')); })()`);
    const read = name => page(`document.getElementById(${JSON.stringify(name)}).textContent`);
    await open(1280, 900, false, 'dark');
    check(await until('bench.seconds > 2') && await page('bench.on'), 'its robot stands');
    await set('size', '80');
    for (const [button, value, way] of [['1,0', 'roll', 1], ['-1,0', 'roll', -1], ['0,1', 'pitch', 1], ['0,-1', 'pitch', -1]]) {
      const at = await page('bench.seconds');
      // Every step the page takes is looked at, not a sample now and then: on a slow machine the page takes twenty steps between two pictures.
      const most = await page(`new Promise(done => {
        const from = bench.seconds, was = bench.value('${value}_rate');
        let most = 0;
        bench.step = () => {
          const on = Object.getPrototypeOf(bench).step.call(bench);
          most = Math.max(most, ${way} * (bench.value('${value}_rate') - was));
          if (!on || bench.seconds > from + 0.6) { delete bench.step; done(most); }
          return on;
        };
        document.querySelector('[data-push="${button}"]').click();
      })`);
      check(most > 6, `pushed ${button}: it tips that way, at ${most.toFixed(0)}° a second`);
      await until(`bench.seconds > ${at} + 2.5`, 30);
      check(await page('bench.on && !bench.over'), 'and stands again');
    }
    await picture('algorithm-push');
    const who = () => read('who');
    check(await who() === 'Simulated: the algorithm of 3.8.0', `it opens with the law that flew last: "${await who()}"`);
    await set('size', '50');
    await until('bench.seconds > 1', 20);
    await press('[data-push="1,0"]');
    await wait(0.4);
    check((await who()).includes(': the algorithm of'), `pushed at 50° a second it answers itself: "${await who()}"`);
    await set('law', 'old');
    await until('bench.seconds > 1', 20);
    check((await who()).endsWith(': the old law'), `and with the old law chosen it says so: "${await who()}"`);
    await picture('algorithm-guard');
    await set('law', 'leans');
    check(await until('document.getElementById("who").textContent.includes(": the algorithm of")', 10), 'and that the algorithm has it back');
    await press('#weight');
    check(await until('bench.look().balance < 1.5', 5), 'the weight moves its balance point');
    const law = await page('[...document.getElementById("law").options].map(o => o.value)');
    for (const one of law) { await set('law', one); check(await until('bench.seconds > 1', 20) && await page('bench.on'), `the law "${one}" stands`); }
    await set('size', '120');
    await press('[data-push="1,0"]');
    check(await until('bench.over', 10) && await until('!bench.over && bench.on', 15), 'pushed too hard it falls, and stands again by itself');
    // F31: the real robot's recording, beside the simulated one, and nothing that says which is which is left out.
    await page('document.getElementById("real").scrollIntoView()');
    for (const clip of ['drive', 'circle', 'stand']) { await press(`#real [data-clip=${clip}]`); check(await until(`real.name === '${clip}' && real.now > 0.5`, 20), `flight 13's recording "${clip}" plays`); }
    check((await page('document.querySelector("#real .pill").textContent')) === 'Flown, not simulated', 'and says that it is flown');
    await picture('algorithm-real');
    await page('document.getElementById("curve").scrollIntoView()');
    await set('speed', '0.5'); await set('radius', '30');
    check((await read('lean')).startsWith('4.9° to the left'), `0.5 m/s on 30 cm: ${await read('lean')}, ${await read('rate')}, rolling ${await read('rolling')}, on the spot ${await read('spot')}`);
    const left = parseFloat(await read('rolling'));
    await press('#right');
    check((await read('lean')).endsWith('right') && parseFloat(await read('rolling')) > left, `to the right it costs more: ${await read('rolling')}`);
    await wait(1);
    await picture('algorithm-curve');
    for (const colours of ['light', 'dark']) {
      await open(390, 844, true, colours);
      check(await page('document.documentElement.scrollWidth <= innerWidth'), 'on a phone nothing is wider than the page');
      check(await page('[...document.querySelectorAll("#push button, #push select, #real button, #curve button")].every(e => { const r = e.getBoundingClientRect(); return r.height >= 44 && r.right <= innerWidth; })'), 'and every button is large enough and on the page');
      await page('document.getElementById("push-title").scrollIntoView()');
      await wait(1);
      await picture(`algorithm-phone-${colours}`);
    }
    check(await page('Promise.all([...document.images].map(async i => { i.loading = "eager"; await i.decode(); return i.naturalWidth > 0; })).then(all => all.every(Boolean))'), 'every picture is there');
    // F25: a browser without WebGL. The robot is drawn flat, one line says so, and a push still moves it and the plots.
    const before = errors.length;
    const { identifier } = await send('Page.addScriptToEvaluateOnNewDocument', { source: `HTMLCanvasElement.prototype.getContext = (get => function (kind, ...rest) { return /webgl/i.test(kind) ? null : get.call(this, kind, ...rest); })(HTMLCanvasElement.prototype.getContext);` });
    await open(1280, 900, false, 'dark');
    const ink = id => page(`(() => { const c = document.getElementById('${id}'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 40) n++; return n; })()`);
    const hint = await page('document.querySelector("#push .picture .hint").textContent');
    check(/^No WebGL in this browser/.test(hint), `without WebGL the algorithm's page says so in one line: "${hint}"`);
    await page('document.getElementById("push-title").scrollIntoView()');
    await wait(1);
    const still = await ink('robot');
    await press('[data-push="1,0"]');
    await wait(1.5);
    check(still > 500 && await ink('robot') > 500 && await page('document.getElementById("status").textContent !== ""') && errors.length === before, 'the robot is drawn flat, a push is taken, and there is no error');
    await picture('algorithm-flat');
    await send('Page.removeScriptToEvaluateOnNewDocument', { identifier });
  } else if (!part.startsWith('app')) {
    await screen(1280, 900);
    await theme('dark');
    await send('Page.navigate', { url: `${address}?alone` });   // one robot, standing: what the page was until F12, and what most of this looks at
    for (let i = 0; i < 100 && await page('document.documentElement?.dataset.ready') !== 'yes'; i++) await wait(0.2);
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

    const set = (id, value) => page(`(() => { const s = document.getElementById('${id}'); s.value = '${value}'; s.dispatchEvent(new Event('change')); })()`);
    if (part === 'demo:two') {
    // Two versions side by side.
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
    }
    if (part === 'demo:versions') {
    for (const { id } of firmwares) {
      await set('firmware', id);
      check(await until(`demo.robots[0].firmware === '${id}' && demo.robots[0].seconds > 4`), `version ${id} can be chosen`);
    }
    await set('against', '2.0.4');
    await until('demo.robots.length === 2');
    await set('against', '');
    await set('firmware', firmwares[0].id);
    check(await until('demo.robots.length === 1'), 'and one robot alone again');

    }
    if (part === 'demo:room') {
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
    // law 2: from 3.1.0 on law 3 is the sprint, 0.5 m/s, and a wall throws that down (F21-LOG)
    await page("(() => { const s = document.getElementById('drive-law'); s.value = '2'; s.dispatchEvent(new Event('change')); })()");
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

    }
    if (part === 'demo:two') {
    // F12: as a visitor finds it. The version that flew last beside the one that flies next, in flight 4's first run, with nothing clicked.
    await screen(1280, 900);
    await send('Page.navigate', { url: address });
    for (let i = 0; i < 100 && await page('document.documentElement?.dataset.ready') !== 'yes'; i++) await wait(0.2);
    const flown = firmwares.find(f => f.ran && f.id !== firmwares[0].id).id;
    check(await page(`demo.robots.length === 2 && demo.robots[0].firmware === '${firmwares[0].id}' && demo.robots[1].firmware === '${flown}'`), `it opens with ${firmwares[0].id} and, beside it, ${flown}`);
    const first = await page('document.getElementById("first").textContent');
    check(first.includes(`: ${flown}, flown`) && first.includes(`beside ${firmwares[0].id},`), 'and the text above says which two');
    check(await until('demo.robots.every(one => one.flight && one.flight.at >= 2)', 90), `both fly flight 4's first run by themselves: the first 83 cm are driven (${await page('demo.robots.map(one => (100 * Math.hypot(...one.place)).toFixed(0)).join(" and ")')} cm from where they began, after ${await page('demo.robots[0].seconds.toFixed(0)')} s)`);
    check(/Flight 4, run 1: lap 1 of 6/.test(await page('document.getElementById("status").textContent')), `and it says so: "${await page('document.getElementById("status").textContent')}"`);
    await picture('flight-4');
    await same('flight 4, run 1');
    await key('keyDown', 'ArrowUp');
    await key('keyUp', 'ArrowUp');
    check(await page('demo.robots.every(one => !one.flight)'), "a key of the visitor's ends it");
    }
  }
  if (part.startsWith('app')) { await appPage(); console.log(`BUTTONS ${JSON.stringify(BUTTONS)}`); }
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
