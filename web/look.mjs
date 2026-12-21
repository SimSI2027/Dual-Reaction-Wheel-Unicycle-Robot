// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// Opens the page in a real browser (Chrome or Edge, without a window), uses it as a visitor would, and says what is wrong. No package needed.
//   node web/look.mjs [address] [folder for pictures]
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { existsSync, mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';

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
  check(await until('demo.simulation.seconds > 6'), 'the simulation runs');
  check(await page('demo.simulation.robot.running'), 'it stands on its own');
  const before = await page('demo.simulation.robot.turns[2]');
  await key('keyDown', 'ArrowUp');
  const from = await page('demo.simulation.seconds');
  await until(`demo.simulation.seconds > ${from} + 3`);
  await picture('driving-dark');
  const rolled = await page('demo.simulation.robot.turns[2]') - before;
  await key('keyUp', 'ArrowUp');
  check(rolled > 0.4, `the arrow key drives it forward: ${rolled.toFixed(2)} turns of the wheel`);
  check(await page('demo.simulation.robot.direction') === 510, 'and it stops driving when the key is let go');
  await page('document.getElementById("shove").click()');
  check(await page('document.getElementById("status").textContent !== ""'), `it says what happens: "${await page('document.getElementById("status").textContent')}"`);
  await page('document.getElementById("mode-run").click()');
  check(await until('demo.shown.id === "stand-120"'), 'the 120 s run is there');
  await page('demo.shown.seek(41)');
  await wait(1);
  await picture('replay-dark');
  await theme('light');
  await wait(0.5);
  await picture('replay-light');
  for (const run of ['drive-30', 'fall']) {
    await page(`demo.playRun('${run}')`);
    await page('demo.shown.seek(demo.shown.on[1] - 0.3)');
    await wait(0.7);
    check(await page(`demo.shown.id === '${run}' && Number.isFinite(demo.shown.pose.turns[0])`), `the run "${run}" plays`);
  }
  await picture('fall-light');
  await page('document.getElementById("mode-sim").click()');
  await screen(390, 844, true);
  await wait(1);
  check(await page('document.documentElement.scrollWidth <= innerWidth'), 'a phone shows all of its width');
  await picture('phone-light');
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
