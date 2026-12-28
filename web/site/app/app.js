// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// Balance Control in the browser: the app's pages round the simulated robot (session.js) or round a recording of the real one.
// Every picture shows one moment as it is: the simulation's last step, or a recording's last reading. Nothing is put in between and nothing is smoothed.
import * as THREE from '../three/three.module.js';
import { COUNTS, FLAGS, REASONS, ROLLS, STEP, UNIT, load } from '../robot.js';
import { Scene } from '../scene.js';
import { BATTERY, CARPET_FROM, HALF, HOLDS, LIMITS, SCALES, SHOWS, Session, TAPE, has, seeded, sentenceFor } from './session.js';
import { Conductor } from './conductor.js';
import { WheelDrawing } from './wheels.js';
import { colours, drawChart, drawGauge, drawHome, drawRoom, drawSpark, drawTimeline } from './drawings.js';

const $ = id => document.getElementById(id);
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const signed = (v, digits = 1) => `${Math.round(v * 10 ** digits) === 0 ? '' : v < 0 ? '−' : '+'}${Math.abs(v).toFixed(digits)}`;
const minus = (v, digits = 1) => `${v < 0 && Math.round(v * 10 ** digits) !== 0 ? '−' : ''}${Math.abs(v).toFixed(digits)}`;
const mmss = seconds => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;
const fetched = async (url, as) => { const answer = await fetch(url); if (!answer.ok) throw new Error(`${url}: ${answer.status}`); return answer[as](); };
const REACTION = UNIT / STEP / COUNTS.a, DRIVE = 1 / STEP / COUNTS.drive;   // turns a second for one unit of a reading
const PAGES = ['dashboard', 'drive', 'robot', 'telemetry', 'recordings', 'log', 'firmware', 'simulator', 'conductor', 'settings'];
const still = matchMedia('(prefers-reduced-motion: reduce)');
const written = new WeakMap();
/** Writes a text only when it changed: the page is touched sixty times a second. */
const say = (element, value) => { if (written.get(element) !== value) { written.set(element, value); element.textContent = value; } };
const each = (selector, act) => document.querySelectorAll(selector).forEach(act);

/** The app's robot picture needs the room: hard walls and the carpet, round the room's middle. */
class RoomScene extends Scene {
  setRoom(room) {
    this.room = room ?? null;
    if (this.walls) this.floor.remove(this.walls);
    this.walls = null;
    if (!room) return;
    const css = getComputedStyle(document.documentElement), colour = name => new THREE.Color(css.getPropertyValue(name).trim());
    const group = new THREE.Group(), high = 0.3, thick = 0.03, [ahead, left] = room.half;
    const wall = new THREE.MeshStandardMaterial({ color: colour('--edge'), roughness: 0.9, transparent: true, opacity: 0.6 });
    for (const [x, z, sx, sz] of [[ahead + thick / 2, 0, thick, 2 * left + 2 * thick], [-ahead - thick / 2, 0, thick, 2 * left + 2 * thick], [0, left + thick / 2, 2 * ahead, thick], [0, -left - thick / 2, 2 * ahead, thick]]) {
      const box = new THREE.Mesh(new THREE.BoxGeometry(sx, high, sz), wall);
      box.position.set(x, high / 2, z);
      group.add(box);
    }
    const carpet = new THREE.Mesh(new THREE.PlaneGeometry(2 * ahead, left - room.carpetFrom), new THREE.MeshStandardMaterial({ color: colour('--gauge-ground'), roughness: 1 }));
    carpet.rotation.x = -Math.PI / 2;
    carpet.position.set(0, 0.0012, -(left + room.carpetFrom) / 2);   // the robot's left is −z
    carpet.receiveShadow = true;
    group.add(carpet);
    this.walls = group;
    this.floor.add(group);
  }

  /** A little closer than the demo page looks: the app's picture is a short one. */
  look(behind) {
    super.look(behind);
    this.camera.position.sub(this.controls.target).multiplyScalar(0.8).add(this.controls.target);
    this.controls.update();
  }
}

/** A browser without WebGL (switched off, an old graphics card, a remote desktop): the 3D picture is left out and one line says so. The top view takes
    its place, and the wheels, the readings and every button work as they do with it: they never needed it. */
class NoScene {
  constructor(canvas) {
    canvas.hidden = true;
    canvas.closest('.scene').classList.add('flat');
  }

  setRoom() {} colours() {} look() {} show() {} render() {} resize() {}
  async load() {}
}
const WITHOUT = 'No WebGL in this browser: the 3D picture is left out. The top view, the wheels and every button work.';
/** The picture in 3D, or what stands in for it. The renderer is only tried where a context can be had: it would say its own error to the console. */
const pictured = canvas => {
  try {
    if (document.createElement('canvas').getContext('webgl2')) return new RoomScene(canvas);
  } catch { /* a context that is there and then fails: the same answer */ }
  return new NoScene(canvas);
};

/** A run of the real robot from the data pack: always the last reading. Between two readings a wheel turns on at the speed last read; nothing else moves. */
class Recording {
  constructor(spec, buffer) {
    this.spec = spec;
    const n = spec.count, data = new Int16Array(buffer);
    this.count = n;
    this.cols = Object.fromEntries(spec.columns.map(([name, scale], i) => [name, { scale, part: data.subarray(i * n, (i + 1) * n) }]));
    this.time = this.cols.t ? i => this.cols.t.part[i] / this.cols.t.scale : i => spec.start + i * spec.step;
    this.start = this.time(0);
    this.end = this.time(n - 1);
    this.yaw0 = this.value('yaw', 0);
    this.turns = [0, 1, 2].map(() => new Float64Array(n));
    this.way = [new Float32Array(n), new Float32Array(n)];
    for (let i = 1; i < n; i++) {       // how far each wheel has turned and where the robot is: counted up from the speed readings, as the app does
      const dt = this.time(i) - this.time(i - 1), rate = this.rates(i - 1), heading = (this.value('yaw', i - 1) - this.yaw0) * Math.PI / 180;
      for (const w of [0, 1, 2]) this.turns[w][i] = this.turns[w][i - 1] + rate[w] * dt;
      this.way[0][i] = this.way[0][i - 1] + rate[2] * dt * ROLLS * Math.cos(heading);
      this.way[1][i] = this.way[1][i - 1] - rate[2] * dt * ROLLS * Math.sin(heading);
    }
    const whole = name => ({ count: n, get: i => this.value(name, i) });
    this.whole = { t: { count: n, get: this.time }, roll: whole('roll'), pitch: whole('pitch'), a: whole('a'), b: whole('b'), drive: whole('drive') };
    const sofar = get => { const rec = this; return { get count() { return rec.index + 1; }, get }; };
    this.series = Object.fromEntries(['roll', 'pitch', 'a', 'b', 'drive'].map(name => [name, sofar(i => this.value(name, i))]));
    this.series.t = sofar(this.time);
    this.series.yaw = sofar(i => this.value('yaw', i) - this.yaw0);
    this.rate = spec.rate ?? (spec.slow ? 5 : 200);
    this.seek(this.start);
    this.playing = true;
    this.before = this.turnsNow();
  }

  value(name, i) { const c = this.cols[name]; return c ? c.part[i] / c.scale : 0; }
  rates(i) { return [this.value('a', i) * REACTION, this.value('b', i) * REACTION, this.value('drive', i) * DRIVE]; }

  seek(to) {
    this.now = clamp(to, this.start, this.end);
    let lo = 0, hi = this.count - 1;
    while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (this.time(mid) <= this.now) lo = mid; else hi = mid - 1; }
    this.index = lo;
  }

  advance(seconds) {
    this.before = this.turnsNow();
    if (!this.playing) return;
    this.now = Math.min(this.end, this.now + seconds);
    while (this.index + 1 < this.count && this.time(this.index + 1) <= this.now) this.index++;
    if (this.now >= this.end) this.playing = false;
  }

  turnsNow() {
    const i = this.index, rate = this.rates(i), gap = i + 1 < this.count ? this.time(i + 1) - this.time(i) : 0, since = clamp(this.now - this.time(i), 0, gap);
    return [0, 1, 2].map(w => this.turns[w][i] + rate[w] * since);
  }

  get mark() { return (this.spec.marks ?? []).find(([, from, to]) => this.now >= from && this.now <= to + 0.4)?.[0] ?? null; }
}

async function main() {
  const [plant, wasm, runs, versions, tests, day] = await Promise.all([fetched('../plant.json', 'json'), fetched('../robot.wasm', 'arrayBuffer'), fetched('runs.json', 'json'), fetched('../versions.json', 'json'), fetched('tests.json', 'json'), fetched('flight-patterns.json', 'json')]);
  const query = new URLSearchParams(location.search);
  const seed = Number(query.get('seed')) || (Date.now() % 1e9);      // ?seed=7: the same run again
  const FW = versions[0].id;                                         // the firmware in robot.wasm: the first of the list, the one that flies next
  each('[data-fw]', e => { e.textContent = FW; });
  let robot = await load(wasm, plant);
  const session = new Session(robot, seeded(seed), FW);
  let replay = null, look = colours(), speed = 1, page = 'drive', paused = null, logShown = -1, shownFrames = false;

  // ---- the two blocks that go with the page that is shown ------------------------------------------------------------------------------------------------
  const picture = $('picture-template').content.firstElementChild.cloneNode(true), wheelsPanel = $('wheels-template').content.firstElementChild.cloneNode(true);
  document.querySelector('#page-drive .picture-slot').append(picture);
  document.querySelector('#page-drive .wheels-slot').append(wheelsPanel);
  const scene = pictured($('scene')), flat = scene instanceof NoScene;
  for (const id of ['view-behind', 'view-front']) $(id).hidden = flat;      // nothing to look round
  const room = { half: HALF, carpetFrom: CARPET_FROM, tape: TAPE };
  scene.setRoom(room);
  const wheels = new WheelDrawing($('wheels'));
  const modelReady = scene.load('../robot.glb');

  // ---- pages ----------------------------------------------------------------------------------------------------------------------------------------------
  let themedBox = () => {};
  const go = name => {
    page = PAGES.includes(name) ? name : 'drive';
    for (const p of PAGES) $(`page-${p}`).hidden = p !== page;
    each('.pane a', a => { if (a.dataset.page === page) { a.setAttribute('aria-current', 'page'); a.scrollIntoView({ block: 'nearest', inline: 'nearest' }); } else a.removeAttribute('aria-current'); });
    const shown = $(`page-${page}`);
    shown.querySelector('.picture-slot')?.append(picture);
    shown.querySelector('.wheels-slot')?.append(wheelsPanel);
    if (page === 'conductor' && replay) endReplay();
    if (page !== 'drive' && page !== 'robot') session.keys.clear();   // leaving the Drive page releases the stick, as in the app
    $('main').scrollTop = 0;
    scene.resize();
    wheels.fit();
    logShown = -1;
  };
  addEventListener('hashchange', () => go(location.hash.slice(1)));

  // ---- the theme, the voice, the time ---------------------------------------------------------------------------------------------------------------------
  const themed = () => {
    look = colours();
    themedBox();
    scene.colours();
    wheels.colours();
    each('input[name="theme"]', input => { input.checked = input.value === document.documentElement.dataset.choice; });
  };
  addEventListener('themechange', themed);
  $('theme').addEventListener('click', () => window.setTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'));
  each('input[name="theme"]', input => input.addEventListener('change', () => window.setTheme(input.value)));
  const voices = [$('voice'), $('voice-2')];
  let voice = false;
  const speak = text => {
    say($('said'), text);
    if (!voice || !('speechSynthesis' in window)) return;
    try { speechSynthesis.speak(Object.assign(new SpeechSynthesisUtterance(text), { lang: 'en-GB', rate: 1.05 })); } catch { /* a browser without a voice: the words stay on the page */ }
  };
  session.onSay = speak;
  for (const input of voices) {
    input.addEventListener('change', () => {
      voice = input.checked;
      for (const other of voices) other.checked = voice;
      if (voice) speak('The voice is on.'); else if ('speechSynthesis' in window) speechSynthesis.cancel();
    });
  }
  const fasts = [$('fast'), $('fast-2')];
  for (const input of fasts) input.addEventListener('change', () => { speed = input.checked ? 4 : 1; for (const other of fasts) other.checked = input.checked; });
  const motion = () => say($('motion-note'), still.matches
    ? 'Your system asks for reduced motion: nothing turns in the wheel drawing. Its arrows and numbers say the same, as in the app.'
    : 'Your system asks for full motion: the wheels in the drawings turn as the wheels really turn.');
  still.addEventListener('change', motion);
  motion();

  // ---- what the visitor does ------------------------------------------------------------------------------------------------------------------------------
  const live = () => !replay;
  const letGo = () => {
    if (!live() || session.flight) return;
    if (session.phase === 'held') session.letGo(); else if (session.phase === 'down') raise();
  };
  /** Hands stand it up; a firmware before 2.2.0 starts only when it is held still, close to its balance point. */
  const near = () => (has(session.version, '2.2.0') ? undefined : [0.3, 0.2]);
  const raise = tilt => { if (!robot.powered) session.power(true); session.standUp(tilt ?? near()); };
  const stop = source => { if (live()) session.stopByOwner(source); else endReplay(); };
  $('let-go').addEventListener('click', letGo);
  $('dash-let-go').addEventListener('click', () => { location.hash = 'drive'; if (session.phase === 'down') raise(); if (live() && !session.flight) session.letGo(); });
  $('push').addEventListener('click', () => { if (live()) session.push(); });
  $('stop-large').addEventListener('click', () => stop('STOP'));
  $('stop-bar').addEventListener('click', () => stop('STOP'));
  each('input[name="limit"]', input => input.addEventListener('change', () => { session.limit = Number(input.value); }));
  each('#turns [data-turn]', button => button.addEventListener('click', () => { if (live()) session.turnBy(Number(button.dataset.turn)); }));
  $('end-turn').addEventListener('click', () => { if (live() && session.running) { session.call('endTurn'); session.log('info', 'End the turn', 'it stays where it is now'); } });
  $('come-home').addEventListener('click', () => { if (live()) session.comeHome(); });
  // The gyro's calibration at a wall: the visitor's hand turns the robot, by the mouse or by a button.
  $('gyro').addEventListener('click', () => { if (!live()) return; if (session.gyro) session.endCalibration('button'); else session.calibrate(); });
  for (const [id, turns] of [['gyro-left', 3], ['gyro-right', -3], ['gyro-two', 2]]) $(id).addEventListener('click', () => { if (live() && !session.flight) session.turnByHand(360 * turns, 4 * Math.abs(turns)); });
  {
    const dial = $('gyro-dial'), angle = event => { const box = dial.getBoundingClientRect(); return Math.atan2(event.clientY - box.top - box.height / 2, event.clientX - box.left - box.width / 2) / (Math.PI / 180); };
    let last = null;
    dial.addEventListener('pointerdown', event => { if (!live() || session.flight) return; event.preventDefault(); dial.setPointerCapture(event.pointerId); last = angle(event); });
    dial.addEventListener('pointermove', event => { if (last === null) return; const now = angle(event); session.drag(-(((now - last + 540) % 360) - 180)); last = now; });
    for (const name of ['pointerup', 'pointercancel', 'lostpointercapture']) dial.addEventListener(name, () => { if (last !== null) { last = null; session.setFlat(); } });
  }
  // "Fly the day": the day's sentence, once a day; the arming checklist, once a flight; then it runs itself.
  $('fly').addEventListener('click', () => { if (!live()) return; if (session.approved !== sentenceFor(new Date())) askDay(); else askArm(true); });
  const dayDialog = $('day-dialog'), armDialog = $('arm-dialog'), dayText = $('day-text');
  const askDay = () => { $('day-sentence').textContent = sentenceFor(new Date()); dayText.value = ''; dayTyped(); dayDialog.showModal(); dayText.focus(); };
  const dayTyped = () => {
    const wanted = sentenceFor(new Date()), typed = dayText.value.trim();
    $('day-ok').disabled = typed !== wanted;
    say($('day-hint'), typed === wanted ? 'That is today\'s sentence.' : typed && !wanted.startsWith(typed) ? 'It has to be the sentence above, letter for letter.' : 'Type the sentence above.');
  };
  dayText.addEventListener('input', dayTyped);
  $('day-fill').addEventListener('click', () => { dayText.value = sentenceFor(new Date()); dayTyped(); });
  const dayOk = () => { if (session.approve(dayText.value)) { dayDialog.close(); askArm(true); } };
  $('day-ok').addEventListener('click', dayOk);
  $('day-cancel').addEventListener('click', () => dayDialog.close());
  let forFlight = false, ticks = [];
  const askArm = flight => {
    forFlight = flight;
    const points = [...day.checklist, ...(session.holds ? [day.lostLink] : [])];
    say($('arm-intro'), 'Confirm each point, as if you stood next to the robot. In the Windows app the owner does this at the real one.');
    ticks = points.map(text => { const label = document.createElement('label'), box = Object.assign(document.createElement('input'), { type: 'checkbox' }); label.append(box, Object.assign(document.createElement('span'), { textContent: text })); box.addEventListener('change', armable); return [label, box]; });
    $('arm-confirm').replaceChildren(...ticks.map(([label]) => label));
    armable();
    armDialog.showModal();
  };
  const armable = () => {
    // in a flight the robot is stood up after the click: what it does now is not asked
    const checks = session.readiness, bad = checks.find(c => !c.ok), open = ticks.filter(([, box]) => !box.checked).length;
    $('arm-checks').replaceChildren(...checks.map(c => { const row = document.createElement('li'); row.className = c.ok ? '' : 'no'; row.append(Object.assign(document.createElement('b'), { textContent: c.title }), c.detail); return row; }));
    say($('arm-summary'), bad ? `Not ready: ${bad.detail}` : open ? 'Confirm each point to arm.' : 'Ready to arm.');
    $('arm-ok').disabled = !!bad || open > 0;
  };
  const armOk = () => {
    if ($('arm-ok').disabled) return;
    armDialog.close();
    if (forFlight) { location.hash = 'drive'; session.beginFlight({ confirmed: true }); return; }
    session.confirmed = true;
    session.log('warn', 'Armed: supervised verification', 'every point of the checklist was confirmed by the visitor');
    if (session.phase === 'down') raise();
  };
  $('arm-ok').addEventListener('click', armOk);
  $('arm-all').addEventListener('click', () => { for (const [, box] of ticks) box.checked = true; armable(); });
  $('arm-cancel').addEventListener('click', () => armDialog.close());
  $('arm').addEventListener('click', () => { if (live()) askArm(false); });
  for (const [dialog, ok] of [[dayDialog, dayOk], [armDialog, armOk]]) dialog.querySelector('form').addEventListener('submit', event => { event.preventDefault(); ok(); });

  // the shows, and the link
  for (const show of SHOWS) {
    const button = Object.assign(document.createElement('button'), { type: 'button', id: `show-${show.id}`, textContent: show.name }), box = document.createElement('div');
    button.addEventListener('click', () => { if (live()) session.beginShow(show.id); });
    box.append(button, Object.assign(document.createElement('p'), { className: 'caption', textContent: show.text }));
    $('show-list').append(box);
  }
  $('lose-link').addEventListener('click', () => { if (!live()) return; if (session.gap) session.giveLink(); else session.loseLink(); });

  // the Simulator page
  const simulated = (id, act, words) => $(id).addEventListener('click', () => { if (!live()) return; const why = act(); say($('sim-said'), typeof why === 'string' ? why : words()); });
  simulated('sim-power', () => session.power(!robot.powered), () => (robot.powered ? 'Switched on: its firmware begins anew.' : 'Switched off: no motor and no firmware. The switch works without a link.'));
  simulated('sim-down', () => session.layDown(), () => 'It lies on its mat.');
  const holdAt = (tilt, words) => () => { if (session.running || session.phase === 'asked') return 'It is running: stop it first.'; if (session.flight) return 'A flight is on: the simulated owner holds it.'; raise(tilt); return words; };
  simulated('sim-point', holdAt([0, 0], 'Simulated hands hold it at its balance point.'), () => '');
  simulated('sim-tilt', holdAt([3, 0], 'Held 3° to its left. Let go: from 2.2.0 on its firmware catches it from there; older ones refuse the start.'), () => '');
  simulated('sim-go', () => (session.flight ? 'A flight is on: the simulated owner lets go.' : session.phase !== 'held' ? 'Nobody holds it.' : session.letGo() ? null : session.patternNote), () => 'The start is asked; the hands open once a wheel turns.');
  simulated('sim-button', () => session.ownButton(), () => 'Pressed. Its firmware decides whether it starts.');
  simulated('sim-tip', () => session.tipOver(), () => 'Pushed over, harder than its wheels can catch.');
  for (const [id, volts] of [['sim-low', 22.8], ['sim-empty', 22.0], ['sim-full', 24.9]]) simulated(id, () => session.charge(volts), () => `The battery reads ${volts.toFixed(1)} V. ${volts < BATTERY.stops ? 'Running, the robot stops itself after 5 s.' : volts < BATTERY.arms ? 'The app does not arm it; a run goes on.' : 'Good to fly.'}`);
  simulated('sim-link-4', () => session.loseLink(4, 'a fault from the Simulator page'), () => 'The link is gone for 4 s.');
  simulated('sim-drop', () => session.spoil('drop'), () => 'The next 3 frames never arrive.');
  simulated('sim-garble', () => session.spoil('garble'), () => 'The next 3 frames arrive with a wrong bit: its firmware throws them away.');
  simulated('sim-blind', () => session.spoil('blind'), () => 'The app hears nothing for 2 s.');
  $('supervised').addEventListener('change', () => { session.supervised = $('supervised').checked; session.log('warn', `Supervised verification ${session.supervised ? 'ON' : 'OFF'}`, 'Settings'); if (!session.supervised && session.flight) session.endFlight('supervised verification is off'); });

  // the test conductor
  const conductor = new Conductor(tests, () => {
    const lean = session.heard, worst = Math.max(...lean.map(Math.abs)), connected = robot.powered && !session.gap;
    return { connected, live: connected && !session.blind, lean, wheels: session.wheels, volts: session.volts, left: session.limit - session.ran, running: session.running, armed: !!session.confirmed || session.running,
      lies: worst >= LIMITS.lying, upright: worst < 5, held: session.phase === 'held', supervised: session.supervised };
  }, text => { session.log('say', 'Said aloud', text); speak(text); });
  for (const test of tests) {
    const card = Object.assign(document.createElement('div'), { className: 'card record' }), button = Object.assign(document.createElement('button'), { type: 'button', textContent: 'Begin' });
    button.dataset.test = test.id;
    button.setAttribute('aria-label', `Begin: ${test.title}`);
    button.addEventListener('click', () => { endReplay(); conductor.begin(test.id); $('main').scrollTop = 0; });
    card.append(...[['strong', test.title], ['secondary', test.about], ['caption', `${test.steps.length} steps. For the real robot: ${test.needs}`]].map(([className, textContent]) => Object.assign(document.createElement('p'), { className, textContent })), button);
    $('tests').append(card);
  }
  each('[data-word]', button => button.addEventListener('click', () => conductor.word(button.dataset.word)));
  $('test-end').addEventListener('click', () => conductor.end());
  /** What the hands, or the owner at the computer, would do in this step. Arming stays the visitor's: it opens the dialog. */
  const helps = { 'settings-read': 'lay it down', lying: 'lay it down', upright: 'hold it upright', 'record-point': 'hold it at its balance point', supervised: 'switch supervised verification on', armed: 'open the arming dialog', running: 'hold it and let go', 'run-over': 'wait for the end of the run', disconnected: 'switch the robot off', live: 'switch the robot on', disarmed: 'disarm' };
  $('test-hands').addEventListener('click', () => {
    const check = conductor.step?.check;
    if (!check || session.flight) return;
    if (check === 'supervised') { $('supervised').checked = session.supervised = true; } else if (check === 'armed') { if (!session.confirmed) askArm(false); } else if (check === 'disconnected') session.power(false);
    else if (check === 'live') { if (!robot.powered) raise(); } else if (check === 'disarmed') { session.confirmed = false; if (session.running) session.stopByOwner('STOP'); } else if (check === 'run-over') { if (session.running && session.limit - session.ran > 5) session.limit = session.ran + 5; }
    else if (session.running && check !== 'running') conductor.tell('It is running. Stop it first.');
    else if (session.running) return;
    else if (check === 'settings-read' || check === 'lying') { if (!robot.powered) session.power(true); session.layDown(); } else { if (session.phase !== 'held') raise(check === 'running' ? undefined : [0, 0]); if (check === 'running') session.letGo(); }
  });
  $('end-flight').addEventListener('click', () => { if (session.running || session.phase === 'asked') session.stop('owner', 'End the flight', '"End the flight".'); session.endFlight('"End the flight"'); });
  $('reset-peaks').addEventListener('click', () => { session.peaks = [0, 0, 0]; });
  $('view-behind').addEventListener('click', () => view(true));
  $('view-front').addEventListener('click', () => view(false));
  const view = behind => { scene.look(behind); $('view-behind').setAttribute('aria-pressed', String(behind)); $('view-front').setAttribute('aria-pressed', String(!behind)); };

  // The pad: a direction lasts while it is held, by pointer, touch or key.
  const held = new Map();        // what holds a direction: a key's code, or a pointer
  const hold = (by, direction) => { held.set(by, direction); session.keys.delete(direction); session.keys.add(direction); };
  const release = by => { const direction = held.get(by); held.delete(by); if (direction && ![...held.values()].includes(direction)) session.keys.delete(direction); };
  const releaseAll = () => { held.clear(); session.keys.clear(); };
  each('.pad[data-drive]', button => {
    const direction = button.dataset.drive;
    button.addEventListener('pointerdown', event => { event.preventDefault(); button.setPointerCapture(event.pointerId); hold(`pointer${event.pointerId}`, direction); });
    for (const name of ['pointerup', 'pointercancel', 'lostpointercapture']) button.addEventListener(name, event => release(`pointer${event.pointerId}`));
    button.addEventListener('contextmenu', event => event.preventDefault());
    button.addEventListener('keydown', event => { if (event.key === 'Enter') { event.preventDefault(); hold('pad-key', direction); } });
    button.addEventListener('keyup', event => { if (event.key === 'Enter') release('pad-key'); });
    button.addEventListener('blur', () => release('pad-key'));
  });
  const KEYS = { ArrowUp: 'forward', KeyW: 'forward', ArrowDown: 'back', KeyS: 'back', ArrowLeft: 'left', KeyA: 'left', ArrowRight: 'right', KeyD: 'right' };
  addEventListener('keydown', event => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const on = event.target, field = on instanceof HTMLInputElement || on instanceof HTMLSelectElement, active = live() && (session.phase === 'running' || session.phase === 'asked' || session.flight);
    if (event.code === 'Space') {
      // Space is the stop at all times. On a switch or a box, with nothing balancing, it is only a space: it ticks the box.
      if (field && !active) return;
      event.preventDefault();
      if (!event.repeat) stop('Space');
    } else if (event.code === 'Escape') { if (!event.repeat) stop('Esc'); } else if (KEYS[event.code]) {
      if (field && event.code.startsWith('Arrow')) return;            // the arrows move within a group of choices
      if (page !== 'drive' && page !== 'robot') return;
      if (live() && session.phase !== 'down') event.preventDefault();
      if (!event.repeat) hold(event.code, KEYS[event.code]);
    } else if (event.code === 'Enter' && !event.repeat) {
      if (on instanceof HTMLButtonElement || on instanceof HTMLAnchorElement || field) return;   // Enter presses what has the focus
      if (page === 'drive' || page === 'robot') letGo();
    } else if (event.code === 'KeyP' && !event.repeat && live()) session.push();
  });
  addEventListener('keyup', event => release(event.code));
  addEventListener('blur', releaseAll);
  document.addEventListener('visibilitychange', releaseAll);

  // ---- recordings ------------------------------------------------------------------------------------------------------------------------------------------
  const records = $('records');
  for (const spec of runs) {
    const card = document.createElement('div');
    card.className = 'card record';
    card.dataset.run = spec.id;
    const title = Object.assign(document.createElement('p'), { className: 'strong', textContent: spec.title });
    const meta = Object.assign(document.createElement('p'), { className: 'meta' });
    for (const [text, kind] of [[spec.firmware, 'neutral'], [spec.day, 'neutral'], [`${spec.rates ?? spec.rate ?? (spec.slow ? 5 : 200)} readings a second`, 'neutral']]) meta.append(Object.assign(document.createElement('span'), { className: `pill ${kind}`, textContent: text }));
    const text = Object.assign(document.createElement('p'), { className: 'secondary', textContent: spec.text });
    const button = Object.assign(document.createElement('button'), { type: 'button', textContent: 'Replay' });
    button.setAttribute('aria-label', `Replay: ${spec.title}`);
    button.addEventListener('click', () => playRun(spec.id));
    if (spec.box) meta.append(Object.assign(document.createElement('span'), { className: 'pill neutral', textContent: 'black box' }));
    card.append(title, meta, text, button);
    records.append(card);
  }
  const playRun = async id => {
    const spec = runs.find(r => r.id === id);
    const recording = new Recording(spec, await fetched(`../runs/${id}.bin`, 'arrayBuffer'));
    if (session.running || session.phase === 'asked') session.stop('owner', 'a replay', 'A recording was opened.');
    if (session.flight) session.endFlight('a recording was opened');
    releaseAll();
    replay = recording;
    scene.setRoom(null);
    say($('replay-title'), spec.title);
    say($('replay-text'), `${spec.day}, ${spec.firmware}. ${spec.text}`);
    $('replay').hidden = false;
    showBox(spec.box, 0);
    each('.record', card => card.classList.toggle('playing', card.dataset.run === id));
    paused = null;
    $('main').scrollTop = 0;
  };
  /** The black box of a run: one of the moments the robot kept, every record of it. */
  let kept = null;
  const showBox = (box, which) => {
    kept = box ? { box, which } : null;
    $('box').hidden = !box;
    if (!box) { $('box-slots').replaceChildren(); return; }
    $('box-slots').replaceChildren(...box.map((slot, i) => {
      const button = Object.assign(document.createElement('button'), { type: 'button', textContent: slot.kind });
      button.setAttribute('aria-pressed', String(i === which));
      button.addEventListener('click', () => showBox(box, i));
      return button;
    }));
    drawBox();
  };
  const drawBox = () => {
    if (!kept || $('box-lean').clientWidth === 0) return;
    const slot = kept.box[kept.which], n = slot.roll.length, of = (list, scale) => ({ count: n, get: i => list[i] / scale }), times = { count: n, get: i => (i - slot.before) * slot.step };
    const span = n * slot.step, now = (n - 1 - slot.before) * slot.step, words = { startText: `${(-slot.before * slot.step).toFixed(1)} s`, nowText: `${now.toFixed(1)} s`, mark: 0 };
    drawChart($('box-lean'), look, { times, series: [{ values: of(slot.roll, 100), colour: look.roll }, { values: of(slot.pitch, 100), colour: look.pitch }], now, span, least: 2, step: 1, ...words });
    drawChart($('box-wheels'), look, { times, series: [{ values: of(slot.a, 4), colour: look['chart-wheel'] }, { values: of(slot.b, 4), colour: look['chart-gyro'] }, { values: of(slot.drive, 4), colour: look['chart-axis'] }], now, span, least: 40, step: 20, ...words });
    say($('box-text'), `${slot.kind}: ${n} records, ${span.toFixed(1)} s. From the moment to its end it turned by ${Math.abs(slot.heading.at(-1) / 10).toFixed(1)}° to the ${slot.heading.at(-1) >= 0 ? 'left' : 'right'}.`);
  };
  addEventListener('resize', drawBox);
  themedBox = drawBox;
  function endReplay() {
    if (!replay) return;
    replay = null;
    scene.setRoom(room);
    $('replay').hidden = true;
    each('.record', card => card.classList.remove('playing'));
    paused = null;
  }
  $('replay-play').addEventListener('click', () => { if (!replay) return; if (replay.now >= replay.end) replay.seek(replay.start); replay.playing = !replay.playing || replay.now <= replay.start; });
  $('replay-back').addEventListener('click', () => replay?.seek(replay.now - 10));
  $('replay-ahead').addEventListener('click', () => replay?.seek(replay.now + 10));
  $('replay-end').addEventListener('click', endReplay);
  $('seek').addEventListener('input', () => replay?.seek(replay.start + (replay.end - replay.start) * $('seek').value / 1000));
  let dragging = false, axis = null;
  const jump = event => {
    if (!replay || !axis) return;
    const box = $('timeline').getBoundingClientRect();
    replay.seek(replay.start + (replay.end - replay.start) * clamp((event.clientX - box.left - axis.x0) / (axis.x1 - axis.x0), 0, 1));
  };
  $('timeline').addEventListener('pointerdown', event => { dragging = true; $('timeline').setPointerCapture(event.pointerId); jump(event); });
  $('timeline').addEventListener('pointermove', event => { if (dragging) jump(event); });
  for (const name of ['pointerup', 'pointercancel']) $('timeline').addEventListener(name, () => { dragging = false; });

  let ownShown = -1;
  // ---- telemetry, the log, the firmware ---------------------------------------------------------------------------------------------------------------------
  $('chart-pause').addEventListener('click', () => {
    paused = paused === null ? (replay ? replay.now : session.series.t.last) : null;
    $('chart-pause').setAttribute('aria-pressed', String(paused !== null));
    say($('chart-pause'), paused === null ? 'Pause' : 'Go on');
  });
  $('csv').addEventListener('click', () => {
    const s = replay ? replay.series : session.series, lines = ['t,sideways_deg,front_to_back_deg,heading_deg,reaction_wheel_a,reaction_wheel_b,drive_wheel'];
    for (let i = 0; i < s.t.count; i++) lines.push([s.t.get(i).toFixed(3), s.roll.get(i).toFixed(2), s.pitch.get(i).toFixed(2), s.yaw.get(i).toFixed(2), s.a.get(i).toFixed(2), s.b.get(i).toFixed(2), s.drive.get(i).toFixed(0)].join(','));
    const link = Object.assign(document.createElement('a'), { href: URL.createObjectURL(new Blob([lines.join('\n')], { type: 'text/csv' })), download: replay ? `${replay.spec.id}.csv` : 'balance-control-simulation.csv' });
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  });
  $('log-frames').addEventListener('change', () => { shownFrames = $('log-frames').checked; logShown = -1; });
  $('log-clear').addEventListener('click', () => { session.journal.length = 0; logShown = -1; });
  const body = $('versions').tBodies[0];
  for (const v of versions) {
    const row = body.insertRow();
    row.insertCell().textContent = v.id;
    row.insertCell().textContent = v.ran ? `flew on ${v.ran}` : 'never';
    const cell = row.insertCell(), button = Object.assign(document.createElement('button'), { type: 'button', textContent: 'Put it on' });
    button.dataset.version = v.id;
    button.setAttribute('aria-label', `Put ${v.id} on the simulated robot`);
    button.addEventListener('click', () => putOn(v));
    cell.append(button);
  }
  /** Another firmware on the simulated robot: its own C files as WebAssembly, on the same body. */
  const putOn = async v => {
    if (v.id === session.version) return;
    if (session.flight) session.endFlight('another firmware was put on');
    if (session.running || session.phase === 'asked') session.stop('owner', 'another firmware', 'Another firmware was put on the simulated robot.');
    endReplay();
    const before = session.version, next = await load(await fetched(`../${v.file}`, 'arrayBuffer'), plant);
    robot = next;
    session.attach(next, v.id);
    session.standUp(near());
    session.log('warn', `Open firmware ${v.id} is on the simulated robot`, `before it: ${before}. No real robot was written to`);
    running();
  };
  const running = () => {
    const id = session.version;
    each('[data-running]', e => { e.textContent = id; });
    each('[data-version]', b => { const on = b.dataset.version === id; b.disabled = on; say(b, on ? 'It is on' : 'Put it on'); });
    const lacks = [[has(id, '2.9.3'), 'its gyro\'s scale, so no calibration and no flight day'], [has(id, '2.9.1'), 'holding its place without a link'], [has(id, '2.7.0'), 'driving by distance, so no shows'], [has(id, '2.5.0'), 'coming home'], [has(id, '2.2.0'), 'a start from a tilt']].filter(([ok]) => !ok).map(([, what]) => what);
    say($('fw-note'), lacks.length ? `It has not learnt yet: ${lacks.join('; ')}.` : 'It has everything this page can ask for.');
  };
  running();

  // ---- one picture -------------------------------------------------------------------------------------------------------------------------------------------
  /** The moment that shows, from the simulation or from a recording, in the same words. */
  const moment = () => {
    if (replay) {
      const i = replay.index, rates = replay.rates(i), cols = replay.cols;
      return {
        lean: [replay.value('roll', i), replay.value('pitch', i)], heading: replay.value('yaw', i) - replay.yaw0, speeds: [replay.value('a', i), replay.value('b', i), replay.value('drive', i)],
        turns: replay.turnsNow(), before: replay.before, rates, place: [replay.way[0][i], replay.way[1][i]], series: replay.series, now: replay.now,
        push: cols.pa ? [clamp(replay.value('pa', i) / SCALES.commandWheel, -1, 1), clamp(replay.value('pb', i) / SCALES.commandWheel, -1, 1), clamp(-replay.value('pc', i) / SCALES.commandDrive, -1, 1)] : null,
        on: replay.now >= replay.spec.on[0] && replay.now <= replay.spec.on[1], peaks: [0, 0, 0], rateText: `${replay.rate} readings a second`,
      };
    }
    const v = robot.view, speeds = session.wheels, on = robot.running, place = session.place;   // the picture is the simulation itself; the numbers are what the app has heard
    return {
      lean: session.lean, heading: place.faces, speeds, turns: robot.turns, before: session.before, rates: [speeds[0] * REACTION, speeds[1] * REACTION, speeds[2] * DRIVE],
      place: [place.x, -place.y], series: session.series, now: session.series.t.last,
      push: on ? [clamp(v[6] / SCALES.commandWheel, -1, 1), clamp(v[7] / SCALES.commandWheel, -1, 1), clamp(-v[8] / SCALES.commandDrive, -1, 1)] : [0, 0, 0],
      on, peaks: session.peaks, rateText: session.deaf ? 'no readings' : '200 readings a second', read: session.heard,
    };
  };
  const bandOf = speed => (Math.abs(speed) > LIMITS.wheel + session.wheelRoom ? 'stop' : Math.abs(speed) >= LIMITS.warn ? 'warn' : 'calm');
  const pill = (element, kind) => { const name = `pill ${kind}`; if (element.className !== name) element.className = name; };
  const armIcon = name => each('.arm-icon', use => { if (use.getAttribute('href') !== name) use.setAttribute('href', name); });

  const show = m => {
    const phase = session.phase, flight = session.flight, running = live() && phase === 'running', armed = live() && robot.powered && session.supervised && (phase === 'held' || phase === 'asked'), [roll, pitch] = m.read ?? m.lean, gap = live() ? session.gap : null, deaf = live() && session.deaf;
    const worst = Math.max(Math.abs(m.speeds[0]), Math.abs(m.speeds[1])), lean = Math.max(Math.abs(roll), Math.abs(pitch));

    // the truth line, the status bar, the arm state
    const flew = versions.find(v => v.id === session.version)?.ran;
    say($('truth-real'), replay ? `this run of the real robot (${replay.spec.day}, ${replay.spec.firmware}): every reading as it was recorded, ${replay.spec.rates ?? replay.rate} a second.`
      : `the open firmware ${session.version}, its own code, deciding every motor command.`);
    say($('truth-sim'), replay ? 'nothing in a replay. Between two readings the picture stands, and a wheel turns on at the speed last read.'
      : `the robot's body (a model fitted to the real one's flights), the room and the hands. ${session.version} ${flew ? `flew on the real robot on ${flew}` : 'has not flown on the real robot'}${session.version === FW && !flew ? ' yet' : ''}.`);
    const [armTitle, armSub, armKind] = replay ? ['Replay', 'A recording is playing. Nothing is sent.', 'demo'] : running ? ['Running · Supervised verification', gap ? 'No link: only the power switch stops it now.' : 'Space or Esc stops it.', 'caution']
      : armed ? ['Armed · Supervised verification', 'Space or Esc disarms.', 'caution'] : ['Disarmed', 'Nothing will be sent until you arm.', 'neutral'];
    each('.arm-title', e => say(e, armTitle));
    each('.arm-sub', e => say(e, armSub));
    each('.arm-line', e => e.classList.toggle('caution', armKind === 'caution'));
    say(document.querySelector('.arm-pill-text'), armTitle);
    pill($('pill-arm'), armKind);
    armIcon(armKind === 'neutral' ? '#i-lock' : '#i-unlock');
    const health = replay ? (m.on ? 'Balancing, in a recording' : 'No problems seen') : !robot.powered ? 'It is switched off' : gap ? 'No readings: the link is lost' : deaf ? 'No readings' : running ? (worst >= LIMITS.warn ? 'A reaction wheel is close to its limit' : lean > 5 ? 'It leans far' : 'Balancing normally') : 'No problems seen';
    const careful = /^(A reaction|It leans|No readings|It is switched)/.test(health);
    each('.health-text', e => say(e, health));
    each('.health', e => e.classList.toggle('caution', careful));
    pill($('pill-health'), careful ? 'caution' : 'safe');
    say($('rate-text'), replay ? `${replay.rate} Hz` : deaf ? '0 Hz' : '200 Hz');
    say($('volts-text'), robot.powered ? `${session.volts.toFixed(1)} V` : '—');
    pill($('pill-battery'), session.volts < BATTERY.arms ? 'caution' : 'safe');
    $('pill-battery').hidden = !!replay;       // these recordings hold no battery reading
    pill($('pill-link'), replay ? 'demo' : gap || !robot.powered ? 'caution' : 'safe');
    say($('pill-link').querySelector('span'), replay ? 'Replay · the real robot' : !robot.powered ? 'Not connected · switched off' : gap ? 'Link lost · simulated unicycle' : 'Connected · simulated unicycle');

    // the robot picture and its three axes
    scene.show({ lean: m.lean, heading: m.heading, turns: m.turns, before: m.before, place: m.place });
    scene.render();
    say($('scene-note'), flat ? WITHOUT : deaf ? 'No readings: this is the simulation itself' : lean <= 10 ? 'Leans drawn 4× larger' : 'Lean drawn as it is');
    // the room in the corner: the simulation's truth, not the robot's word
    $('room').hidden = $('room-note').hidden = !!replay;
    if (!replay) {
      drawRoom($('room'), look, room, { place: session.place, path: session.path, home: phase === 'held' ? null : session.homeAt, atWall: session.atWall });
      const truth = session.truth;
      say($('truth-home'), `The corner map is the owner's room, rebuilt, from above: hard floor, hard walls, a carpet on its left. ${session.ranSince === null ? 'Home is where the hands let go.'
        : `It truly stands ${truth.away.toFixed(2)} m from where the hands let go, facing ${Math.abs(truth.off).toFixed(0)}° ${truth.off >= 0 ? 'left' : 'right'} of that direction. Walls touched: ${session.wallHits}.`}`);
    }
    say($('tile-roll'), `${minus(roll)}°`);
    say($('tile-pitch'), `${minus(pitch)}°`);
    say($('tile-yaw'), minus(m.speeds[0] + m.speeds[1], 0));
    $('bar-roll').style.transform = `scaleX(${clamp(roll / LIMITS.lean, -1, 1)})`;
    $('bar-pitch').style.transform = `scaleX(${clamp(pitch / LIMITS.lean, -1, 1)})`;
    $('bar-yaw').style.transform = `scaleX(${clamp((m.speeds[0] + m.speeds[1]) / (2 * (LIMITS.wheel + session.wheelRoom)), -1, 1)})`;
    say($('cap-roll'), m.push ? `lean · push ${signed((m.push[0] - m.push[1]) * 50, 0)}` : 'lean');
    say($('cap-pitch'), m.push ? `lean · push ${signed(m.push[2] * 100, 0)}` : 'lean');
    say($('cap-yaw'), m.push ? `A + B · push ${signed((m.push[0] + m.push[1]) * 50, 0)}` : 'A + B');

    // the wheels
    const bands = [bandOf(m.speeds[0]), bandOf(m.speeds[1]), 'calm'], worstBand = bands.includes('stop') ? 'stop' : bands.includes('warn') ? 'warn' : 'calm';
    say($('wheels-state'), { calm: 'Calm', warn: 'Close to the limit', stop: 'At the stop limit' }[worstBand]);
    pill($('wheels-state'), { calm: 'safe', warn: 'caution', stop: 'critical' }[worstBand]);
    say($('wheels-words'), worstBand === 'calm' ? 'All wheels calm.' : `Reaction wheel ${Math.abs(m.speeds[0]) >= Math.abs(m.speeds[1]) ? 'A' : 'B'} reads ${worst.toFixed(0)}.`);
    $('reset-peaks').disabled = !live();
    if (!wheelsPanel.closest('[hidden]')) {
      wheels.draw({
        live: true, turns: m.turns, rates: m.rates, speeds: m.speeds, bands, peaks: m.peaks, push: m.push ?? [0, 0, 0], lean: pitch, still: still.matches,
        scale: { full: SCALES.wheel + session.wheelRoom, warn: LIMITS.warn, stop: LIMITS.wheel + session.wheelRoom, firmware: LIMITS.firmware.map(v => v + session.wheelRoom) }, driveFull: SCALES.drive,
        texts: m.speeds.map(v => minus(v, 0)), peakTexts: m.peaks.map(p => (p ? `peak ${minus(p, 0)}` : '')), rateText: m.rateText, commanded: m.push !== null,
      });
    }

    if (page === 'drive') showDrive(m, running, armed, flight, lean);
    else if (page === 'dashboard') showDashboard(m, lean, armed);
    else if (page === 'telemetry') showCharts(m);
    else if (page === 'log') showLog();
    else if (page === 'simulator') showSimulator(m);
    else if (page === 'conductor') showConductor();
    else if (page === 'recordings') showOwn();
    if (armDialog.open) armable();
    conductor.watch();
    if (replay) showReplay();
    each('#page-recordings .picture-slot, #page-recordings .wheels-slot', slot => { slot.hidden = !replay; });
  };

  const showDrive = (m, running, armed, flight, lean) => {
    const phase = session.phase, out = session.outcome, flags = robot.flags, turning = running && (flags & FLAGS.turning) !== 0, homing = running && session.homing !== null;
    // the hands
    const [title, note, label] = replay ? ['A recording is playing.', 'End the replay to drive the simulated robot again. Space ends it too.', 'Let go']
      : flight ? ['The flight runs itself.', session.hands.note || (running ? 'The simulated owner stands by. Space stops the run and ends the flight.' : 'The simulated owner waits for the robot to lie still.'), 'Let go']
        : !robot.powered ? ['It is switched off.', 'Stand it up: that switches it on again.', 'Stand it up']
        : phase === 'held' ? ['Simulated hands hold it at its balance point.', 'Let go: the app asks its firmware to start, and the hands open once a wheel turns.', 'Let go']
          : phase === 'asked' ? ['The start is asked.', 'The hands open once a wheel turns.', 'Let go']
            : phase === 'running' ? ['It balances by itself.', 'Push it, drive it, turn it, send it home. Space stops it.', 'Let go']
              : [out?.title ?? 'It lies on its mat.', `${out?.why ?? ''} Stand it up for the next run.`.trim(), 'Stand it up'];
    say($('hands-title'), title);
    say($('hands-note'), note);
    // one large button at a time: let go, then push it, then stand it up
    const pushes = !replay && phase === 'running';
    say($('let-go'), label);
    $('let-go').hidden = pushes;
    $('push').hidden = !pushes;
    $('let-go').disabled = !!replay || !!flight || phase === 'asked' || (phase === 'held' && session.blocked !== null);
    // the run
    const left = session.limit - session.ran;
    say($('run-text'), replay ? 'A recording is playing: nothing is sent.' : phase === 'held' && session.blocked ? session.blocked : running && session.gap ? 'Running without a link. Nothing is sent.' : running ? `Running. It stops by itself in ${left.toFixed(1)} s.` : phase === 'asked' ? 'The start is asked: its firmware takes the first moment in which it can catch itself.'
      : phase === 'held' ? 'Ready. Let go, and it balances.' : 'It lies on its mat. Stand it up for the next run.');
    $('last-run').hidden = !out || !!replay;
    if (out) { say($('last-run-title'), out.title); say($('last-run-why'), out.why); $('last-run').classList.toggle('neutral', out.by === 'owner' || out.why.startsWith('The pattern was played')); }
    say($('lean-text'), `${lean.toFixed(1)}° from the zeros`);
    say($('run-time'), `${mmss(session.ran)} of ${mmss(session.limit)}`);
    $('run-fill').style.width = `${clamp(session.ran / session.limit, 0, 1) * 100}%`;
    say($('run-until'), `Stops by itself at ${mmss(session.limit)}.`);
    each('input[name="limit"]', input => { input.disabled = running || !!flight; });
    const gap = session.gap, busy = !running || !!session.pattern || !!gap || !!session.rest;
    each('#turns [data-turn]', button => { button.disabled = busy || turning || homing; });
    $('end-turn').disabled = !turning || !!session.pattern || !!gap;
    say($('turn-note'), session.turnNote ?? '');
    $('come-home').disabled = busy || homing || !has(session.version, '2.5.0');
    $('arm').disabled = !!replay || !!flight || running || phase === 'asked';
    const shows = !has(session.version, '2.7.0') || !!replay || !!flight || !!session.pattern || !!session.next || homing || turning || !!gap || phase === 'asked' || session.blocked !== null;
    each('#show-list button', button => { button.disabled = shows; });
    say($('show-text'), session.pattern?.show ? session.patternText : session.next ? 'The hands let go, then it begins.' : has(session.version, '2.7.0') ? '' : `Open firmware ${session.version} cannot drive by distance: 2.7.0 was the first.`);
    $('lose-link').disabled = !running;
    $('lose-link').setAttribute('aria-pressed', String(!!gap));
    say($('lose-link-text'), gap ? 'Give it the link back' : 'Lose the link');
    const alone = gap ? session.clock - gap.since : 0, held = gap && (robot.flags & FLAGS.linkHeld) !== 0;
    say($('link-text'), gap ? `${alone.toFixed(1)} s without a link. ${gap.stopKept ? 'Your stop is kept and goes out first when the link is back. ' : ''}${!session.holds ? `Open firmware ${session.version} switches its motors off without one.` : held ? `It ended its order, holds its place and balances on; at ${HOLDS} s its motors go off.` : 'It has not noticed yet: after 1 s it ends its order.'}`
      : session.note?.what === 12 && running ? `The robot says: ${session.note.words}` : 'In a run: take the Bluetooth link away and see what it does without one.');
    say($('home-text'), session.homeText ?? 'In a run: it turns towards the place the hands let it go in, drives there and turns to the direction it began in.');
    drawHome($('home-map'), look, replay ? null : session.home, homing);
    const gyro = replay ? null : session.gyro, turned = session.turnedByHand;
    say($('gyro-text'), session.gyroText);
    $('gyro').textContent = gyro ? 'End the calibration' : 'Calibrate the gyro at a wall';
    $('gyro').disabled = !!replay || !!flight || (!gyro && session.whyNoCalibration !== null);
    $('gyro-hands').hidden = !gyro || !!flight;
    $('gyro-dial').toggleAttribute('hidden', !gyro);
    $('gyro-turned').hidden = !gyro;
    if (gyro) {
      $('gyro-robot').setAttribute('transform', `rotate(${(-turned).toFixed(1)})`);
      say($('gyro-turned'), `Turned by hand: ${(Math.abs(turned) / 360).toFixed(2)} turns${Math.abs(turned) > 4 ? turned > 0 ? ' to the left' : ' to the right' : ''}. ${flight ? 'The simulated owner turns it.' : 'Drag the robot round, or press a button. Let go near the wall and its side sits flat.'}`);
    }
    $('fly').hidden = !!flight;
    $('fly').disabled = !!replay;
    $('end-flight').hidden = !flight;
    say($('flight-text'), session.flightText ?? '');
    say($('pattern-text'), session.patternText ?? '');
    $('flight-words').hidden = !!replay || !(session.flightText || session.patternText);
    $('said').classList.toggle('old', session.clock - (session.said.at(-1)?.t ?? 0) > 6);
    // driving
    const key = [...session.keys].at(-1), names = { forward: 'Forward', back: 'Back', left: 'Spin left', right: 'Spin right' };
    const sends = { 270: 'Forward', 90: 'Back', 180: 'Spin left', 0: 'Spin right' }[robot.direction];
    say($('now-text'), replay || gap ? 'Nothing is sent' : !running ? (key ? `${names[key]}: not sent, nothing is running` : 'Released') : session.pattern ? `${session.pattern.show ? 'Show' : 'Test pattern'}: ${turning ? 'turning by an angle' : session.driving ? 'driving by distance' : homing ? 'coming home' : sends ?? 'released'}` : homing ? 'Coming home'
      : turning ? 'Turning by an angle' : sends ?? (key && session.spin?.over ? 'Released: a spin lasts 0.6 s, press again' : 'Released'));
    say($('last-frame'), session.lastFrame ? `${session.lastFrame.name} · ${session.lastFrame.hex}` : '—');
    say($('frames'), String(session.frames));
    say($('pad-text'), running ? 'Hold to move' : 'In a run');
    each('.pad[data-drive]', button => button.classList.toggle('held', session.keys.has(button.dataset.drive)));
    each('kbd[data-key]', k => k.classList.toggle('held', session.keys.has(k.dataset.key)));
  };

  const showDashboard = (m, lean, armed) => {
    const [roll, pitch] = m.read ?? m.lean, s = m.series;
    say($('dash-volts'), session.volts.toFixed(1));
    $('battery-fill').style.width = `${clamp((session.volts - 21) / (25.2 - 21), 0, 1) * 100}%`;
    const good = session.volts >= BATTERY.arms;
    say($('dash-ready'), good ? 'Ready to drive' : 'Charge it before driving');
    $('dash-ready').className = `strong ${good ? 'safe-text' : 'caution-text'}`;
    drawGauge($('gauge'), look, roll, LIMITS.lean, 15);
    say($('gauge-value'), `${minus(roll)}°`);
    say($('gauge-pitch'), `Front to back ${minus(pitch)}°`);
    const posture = lean >= LIMITS.lying ? 'Lying down' : !replay && robot.held ? 'Held' : lean > LIMITS.lean ? 'Leaning' : 'Upright';
    say($('gauge-posture'), posture);
    pill($('gauge-posture'), posture === 'Upright' ? 'safe' : posture === 'Leaning' ? 'caution' : 'neutral');
    say($('motion-a'), minus(m.speeds[0], 0));
    say($('motion-b'), minus(m.speeds[1], 0));
    say($('motion-drive'), minus(m.speeds[2], 0));
    const a = drawSpark($('spark-a'), look, s.t, s.a, m.now, 30, SCALES.wheel, look['chart-wheel']), b = drawSpark($('spark-b'), look, s.t, s.b, m.now, 30, SCALES.wheel, look['chart-gyro']);
    drawSpark($('spark-drive'), look, s.t, s.drive, m.now, 30, SCALES.drive, look['chart-axis']);
    const lo = Math.min(a[0], b[0]), hi = Math.max(a[1], b[1]);
    say($('motion-range'), Number.isFinite(lo) ? `Range ${minus(lo, 0)} to ${minus(hi, 0)}` : 'Range 0 to 0');
    say($('dash-note'), replay ? `A recording is playing: ${replay.spec.title}.` : session.phase === 'running' ? 'It balances. Its readings are here.' : armed ? 'Held at its balance point. Its readings are here.' : 'It lies on its mat. Its readings are here.');
    say($('dash-let-go'), !replay && session.phase === 'down' ? 'Stand it up and let go' : 'Let go');
    $('dash-let-go').disabled = !!replay || !!session.flight || session.phase === 'running' || session.phase === 'asked' || !session.supervised || !good;
    say($('dash-rate'), replay ? `Readings: ${replay.rate} a second, as recorded` : 'Readings: every step of 5 ms');
    say($('dash-firmware'), replay ? replay.spec.firmware.replace(/^o/, 'O') : `Open firmware ${session.version}`);
  };

  const showCharts = m => {
    const s = m.series, span = Number(document.querySelector('input[name="span"]:checked').value), now = paused ?? m.now, nowText = paused === null ? 'now' : 'paused';
    drawChart($('chart-lean'), look, { times: s.t, series: [{ values: s.roll, colour: look.roll }, { values: s.pitch, colour: look.pitch }], now, span, least: 10, step: 5, band: [-LIMITS.lean, LIMITS.lean], nowText });
    drawChart($('chart-wheels'), look, { times: s.t, series: [{ values: s.a, colour: look['chart-wheel'] }, { values: s.b, colour: look['chart-gyro'] }], now, span, least: 120, step: 40, nowText,
      lines: [{ at: 60, colour: look.caution, dashed: true }, { at: -60, colour: look.caution, dashed: true }, { at: 100, colour: look.critical }, { at: -100, colour: look.critical }] });
    drawChart($('chart-drive'), look, { times: s.t, series: [{ values: s.drive, colour: look['chart-axis'] }], now, span, least: 30, step: 10, nowText });
    drawChart($('chart-yaw'), look, { times: s.t, series: [{ values: s.yaw, colour: look.yaw }], now, span, least: 90, step: 90, nowText });
    const [roll, pitch] = m.read ?? m.lean;
    say($('c-roll'), `${minus(roll)}°`);
    say($('c-pitch'), `${minus(pitch)}°`);
    say($('c-a'), minus(m.speeds[0], 0));
    say($('c-b'), minus(m.speeds[1], 0));
    say($('c-drive'), minus(m.speeds[2], 0));
    say($('c-yaw'), `${minus(m.heading, 0)}°`);
  };

  const showSimulator = m => {
    const [roll, pitch] = session.lean, lean = Math.max(Math.abs(roll), Math.abs(pitch)), phase = session.phase;
    say($('sim-posture'), `${robot.held ? 'Held' : lean >= LIMITS.lying ? 'Lying' : phase === 'running' ? 'Balancing' : 'Falling'}, ${minus(robot.lean[0])}° and ${minus(robot.lean[1])}° from its balance point`);
    say($('sim-wheels'), m.speeds.map(v => minus(v, 0)).join(', '));
    say($('sim-motors'), !robot.powered ? 'off: no power' : robot.running ? 'on' : robot.reason ? `off: ${REASONS[robot.reason] ?? `reason ${robot.reason}`}` : 'off');
    say($('sim-command'), session.lastFrame ? session.lastFrame.name : '—');
    say($('sim-battery'), `${session.volts.toFixed(1)} V`);
    say($('sim-link'), !robot.powered ? 'none: it is switched off' : session.gap ? `lost for ${(session.clock - session.gap.since).toFixed(1)} s` : 'there');
    say($('sim-power'), robot.powered ? 'Switch it off' : 'Switch it on');
  };
  const showConductor = () => {
    const step = conductor.step;
    $('conduct').hidden = !step;
    $('test-result').hidden = !conductor.result;
    if (conductor.result) {
      const { title, done, of, skipped } = conductor.result;
      say($('test-result-title'), `Finished: ${title}`);
      say($('test-result-text'), `${done} of ${of} steps done, on the simulated robot.${skipped.length ? ` Left out: ${skipped.join(' ')}` : ''} It proves nothing about the real one.`);
    }
    if (!step) return;
    say($('test-title'), conductor.script.title);
    say($('test-progress'), conductor.progress);
    say($('test-say'), step.say);
    say($('test-show'), step.show ?? '');
    say($('test-note'), conductor.note);
    $('test-hands').disabled = !step.check || !!session.flight;
    say($('test-hands-note'), step.check ? `They ${helps[step.check] ?? 'help'}. ${step.auto ? 'The step goes on by itself once the app sees it.' : 'Then press Ready.'}` : 'Nothing to do on the simulated robot: press Ready.');
  };
  const showOwn = () => {
    if (ownShown === session.runs[0]) return;
    ownShown = session.runs[0];
    $('runs-empty').hidden = session.runs.length > 0;
    $('own-runs').hidden = session.runs.length === 0;
    $('own-runs').tBodies[0].replaceChildren(...session.runs.map(run => {
      const row = document.createElement('tr');
      for (const value of [run.at.toLocaleTimeString('en-GB'), `${run.name} (${run.firmware})`, `${run.title}. ${run.why}`]) row.insertCell().textContent = value;
      return row;
    }));
  };

  const showLog = () => {
    const journal = session.journal;
    if (logShown === journal.length) return;
    logShown = journal.length;
    const rows = journal.filter(e => shownFrames || e.severity !== 'tx').slice(-300).reverse(), tbody = $('log').tBodies[0];
    tbody.replaceChildren(...rows.map(e => {
      const row = document.createElement('tr');
      row.className = e.severity;
      for (const value of [`${e.t.toFixed(1)} s`, e.title, e.detail]) row.insertCell().textContent = value;
      return row;
    }));
    $('log-empty').hidden = rows.length > 0;
  };

  const showReplay = () => {
    const r = replay, w = r.whole;
    axis = drawTimeline($('timeline'), look, {
      times: w.t, start: r.start, end: r.end, now: r.now, on: r.spec.on, marks: r.spec.marks ?? [],
      lanes: [{ name: 'Sideways, °', series: [{ values: w.roll, colour: look.roll }], least: 5 }, { name: 'Front to back, °', series: [{ values: w.pitch, colour: look.pitch }], least: 5 },
        { name: 'Reaction wheels A and B', series: [{ values: w.a, colour: look['chart-wheel'] }, { values: w.b, colour: look['chart-gyro'] }], least: 60 }],
    });
    if (document.activeElement !== $('seek')) $('seek').value = String(Math.round((r.now - r.start) / (r.end - r.start) * 1000));
    say($('replay-time'), `${Math.max(0, r.now).toFixed(0)} of ${r.end.toFixed(0)} s`);
    say($('replay-play'), r.playing ? 'Pause' : r.now >= r.end ? 'Play again' : 'Play');
    say($('replay-mark'), r.mark ? `The app sent: ${r.mark}.` : r.now < r.spec.on[0] ? 'Before the start: held by hands.' : r.now > r.spec.on[1] ? 'The motors are off.' : 'It balances. Nothing is sent but the released stick.');
  };

  // ---- the clock ----------------------------------------------------------------------------------------------------------------------------------------------
  let last = null;
  const frame = at => {
    const seconds = last === null ? 0 : Math.min(0.2, (at - last) / 1000);      // a slow machine still keeps the robot's time; a page that was away does not catch up: the clock stood still
    last = at;
    if (replay) replay.advance(seconds); else session.advance(seconds * speed);
    show(moment());
    requestAnimationFrame(frame);
  };

  themed();
  go(location.hash.slice(1) || 'drive');
  window.app = {
    session, conductor, get robot() { return robot; }, scene, wheels, go, playRun, endReplay, runs, seed, get replay() { return replay; }, get page() { return page; },
    /** For the check (web/look.mjs): plays so many seconds of the simulation at once. */
    skip(seconds) { session.advance(seconds); },
  };
  await modelReady;
  requestAnimationFrame(frame);
  document.documentElement.dataset.ready = 'yes';
}

main().catch(error => {
  console.error(error);
  const note = Object.assign(document.createElement('p'), { className: 'truth', textContent: `This page could not start: ${error.message}. It needs WebAssembly.` });
  document.querySelector('main').prepend(note);
});
