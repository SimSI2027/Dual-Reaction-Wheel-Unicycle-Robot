// Copyright (c) 2026 ED. MIT licence, see LICENSE.
import { load, DIRECTIONS, COUNTS, FLAGS, REASONS, STEP, UNIT } from './robot.js';
import { LAPS, ROOM, cushions, flies, lap, roams, wander } from './room.js';
import { Meter, ROWS } from './measures.js';
import { Plots, KEYS } from './plots.js';
import { Scene, rolled } from './scene.js';

const $ = id => document.getElementById(id);
const get = async (name, how) => {
  const answer = await fetch(name);
  if (!answer.ok) throw new Error(`${name}: ${answer.status}`);
  return answer[how]();
};

const HANDS = 6;                 // seconds the hands hold it while its firmware settles: over before the first picture
const LET_GO = 1.2;              // and this long with the picture there
const IN_HANDS = 0.5;            // held at an angle: started in the hands (firmware 2.2.0 on), and let go this much later
const TILT = [3, 2];             // that angle, degrees sideways and front to back, either way
const SHOWN = 20;                // seconds in the plots
const KEPT = SHOWN / STEP;       // every step
const LONGEST = 0.1;             // a picture never covers more time than this: a page in the background stands still
const TURN_A = UNIT / COUNTS.a / STEP, TURN_DRIVE = 1 / COUNTS.drive / STEP;
const LAWS_EVERY = 200, LAWS_AT = 20;   // steps: the laws are asked for once a second while it stands, between two of the joystick's frames
const newer = (version, than) => version.localeCompare(than, undefined, { numeric: true }) >= 0;

/**
 * One simulated robot, its plots and what the visitor asks of it. Two of them with the same seed, asked the same at the same step, differ in their firmware alone.
 * What is drawn is the state after the last whole step of 5 ms, and the plots keep every step: nothing is smoothed and nothing is put in between.
 */
class Simulation {
  constructor(robot, firmware) {
    this.robot = robot;
    this.firmware = firmware;
    this.meter = new Meter();
    this.data = Object.fromEntries(['t', ...KEYS].map(key => [key, []]));
    this.lawful = newer(firmware, '2.3.0');   // it has laws to choose from, and feels a wall
    this.wanted = [0, 0];
    this.room = false;
  }

  /** tilt: held so far off its balance point, started there and let go half a second later. Without it: upright, started and let go at once. */
  standUp(seed, tilt = [0, 0]) {
    const { robot } = this;
    robot.powerOn(this.seed = seed, this.tilt = tilt);
    this.tilted = tilt.some(Boolean);
    this.asked = false;
    this.refused = null;
    this.released = -Infinity;
    for (let i = 0; i < HANDS / STEP; i++) robot.step();
    robot.turns = [0, 0, 0];
    this.began = robot.steps;
    this.owed = 0;
    this.place = [0, 0];
    this.before = [0, 0, 0];
    this.fell = null;
    this.pushed = -Infinity;
    this.touched = -Infinity;
    this.roam = null;
    this.flight = null;          // flight 4's first run, played by the page
    this.told = null;            // the laws it was last asked for: none since it was switched on
    this.log = [];               // what was asked at which step: enough to play it again (web/look.mjs does)
    this.meter.clear();
    for (const values of Object.values(this.data)) values.length = 0;
  }

  get seconds() { return (this.robot.steps - this.began) * STEP; }

  advance(seconds) {
    const { robot, data } = this;
    this.before = [...robot.turns];
    this.owed += seconds;
    while (this.owed >= STEP) {
      this.owed -= STEP;
      if (robot.held && !this.asked && this.seconds >= LET_GO) {
        this.asked = true;
        if (this.tilted) { this.log.push([robot.steps, 'begin']); robot.start(); }
        else { this.log.push([robot.steps, 'start']); robot.start(); robot.letGo(); }
      }
      if (robot.held && this.tilted && this.refused === null && this.seconds >= LET_GO + IN_HANDS) {
        if (robot.running) { this.log.push([robot.steps, 'letGo']); robot.letGo(); this.released = this.seconds; }
        else this.refused = robot.reason;   // the hands keep it: nobody lets go of a robot whose motors are off
      }
      this.tend();
      const drive = robot.turns[2];
      robot.step();
      const [x, z] = rolled(robot.turns[2] - drive, robot.heading);
      this.place[0] += x;
      this.place[1] += z;
      if (!robot.held && robot.ran && !robot.running && !this.fell) { this.fell = { reason: robot.reason, at: this.seconds }; this.meter.disturb(); }
      if (robot.running) this.meter.step(robot);
      data.t.push(this.seconds);
      data.roll.push(robot.lean[0]);
      data.pitch.push(robot.lean[1]);
      data.yaw.push(robot.heading);
      data.a.push(robot.view[3] / COUNTS.a / STEP);
      data.b.push(robot.view[4] / COUNTS.b / STEP);
      data.drive.push(robot.view[5] / COUNTS.drive / STEP);
    }
    if (data.t.length > 1.2 * KEPT) for (const values of Object.values(data)) values.splice(0, values.length - KEPT);
  }

  /** Before each step: the laws that were chosen, the roam's next command, the cushions. Each is written down, so that the run can be played again. */
  tend() {
    const { robot } = this, [turn, drive] = this.wanted;
    const stands = robot.direction === DIRECTIONS.none && !(robot.flags & FLAGS.turning);
    if (this.lawful && stands && robot.steps % LAWS_EVERY === LAWS_AT && (turn || drive || this.told)) {
      this.log.push([robot.steps, 'laws', turn, drive]);
      robot.laws(turn, drive);
      this.told = [turn, drive];
    }
    const next = this.roam && robot.running ? wander(this.roam, robot, this.seconds) : null;
    if (next === 'turn') this.turn(90);
    else if (next) this.drive(next === 'forward' ? DIRECTIONS.forward : DIRECTIONS.none);
    const act = this.flight && robot.running && !robot.held ? lap(this.flight, robot, this.seconds, this.place, newer(this.firmware, '2.7.0')) : null;
    if (act) {
      const [what, how] = act;
      if (what === 'go') this.go(how);
      else if (what === 'turn') this.turn(how);
      else if (what === 'home') this.home();
      else this.drive(what === 'forward' ? DIRECTIONS.forward : DIRECTIONS.none);
    }
    const push = this.room && !robot.held ? cushions(robot, this.place) : 0;
    if (push) {
      this.log.push([robot.steps, 'push', 0, push, 0, STEP]);
      robot.push(0, push, 0, STEP);
      this.touched = this.seconds;
    }
  }

  /** on: it roams from now on. Off: the stick is released, and it stands. */
  roams(on) {
    if (!on && this.roam) this.drive(DIRECTIONS.none);
    this.roam = on ? roams(this.seconds) : null;
  }

  /** on: it flies flight 4's first run from now on. Off: the stick is released, and it stands. */
  flies(on) {
    if (!on && this.flight && !this.flight.over) this.drive(DIRECTIONS.none);
    this.flight = on ? flies(this.seconds) : null;
  }

  get pose() {
    const { robot } = this;
    return { lean: robot.lean, heading: robot.heading, turns: robot.turns, before: this.before, place: this.place };
  }

  get plot() { return { data: this.data, count: this.data.t.length, from: Math.max(0, this.seconds - SHOWN), to: Math.max(SHOWN, this.seconds), now: Math.max(SHOWN, this.seconds) }; }

  get words() {
    if (this.fell) return `It stopped after ${(this.fell.at - LET_GO).toFixed(0)} s: ${REASONS[this.fell.reason] ?? 'it was switched off'}.`;
    if (this.refused !== null) return `This version does not start here: ${REASONS[this.refused] ?? 'it refuses'}. The hands keep holding it.`;
    if (this.robot.held && this.tilted) return this.asked ? 'Its motors are on, gently, in the hands. Now they let go.' : `Held ${Math.abs(this.tilt[0])}° to the side and ${Math.abs(this.tilt[1])}° ${this.tilt[1] > 0 ? 'forward' : 'back'}. In a moment it is started there.`;
    if (this.robot.held) return 'Held upright by hands. In a moment they let go.';
    if (this.seconds - this.released < 2) return 'Let go at an angle. It catches itself.';
    if (this.seconds - this.pushed < 1.5) return 'Pushed.';
    if (this.robot.flags & FLAGS.bumped) return this.seconds - this.touched < 3 ? 'It felt the wall and let go. It rolls back.' : 'It ended the drive by itself: its reaction wheels are used up.';
    if (this.seconds - this.touched < 0.3) return 'At the cushion.';
    if (this.flight) {
      const { steps, at, over } = this.flight, away = `${(100 * Math.hypot(...this.place)).toFixed(0)} cm from where it began`;
      if (over !== null) return `Flight 4, run 1 is over after ${(over - LET_GO).toFixed(0)} s: it stands ${away}.`;
      const laps = Math.min(LAPS.laps, 1 + Math.floor(Math.max(0, at - 1) / 6)), [what] = steps[at];
      if (at === 0) return 'Flight 4, run 1: it stands six seconds, then six laps of 83 cm out and back.';
      if (at >= steps.length - 2) return `Flight 4, run 1: "come home", then it stands. Now ${away}.`;
      return `Flight 4, run 1: lap ${laps} of ${LAPS.laps}, ${{ go: 'driving 83 cm', stand: 'standing', turn: 'a half turn' }[what]}.`;
    }
    if (this.roam) return { drive: 'Roaming: forward.', settle: 'Roaming: it stands, then turns.', turn: 'Roaming: a quarter turn to the left.', rest: 'Roaming: it stands, then drives on.' }[this.roam.state];
    const asked = { [DIRECTIONS.forward]: 'Forward.', [DIRECTIONS.back]: 'Back.', [DIRECTIONS.left]: 'Turning left.', [DIRECTIONS.right]: 'Turning right.' }[this.robot.direction];
    return asked ?? 'It stands on its own.';
  }

  drive(direction) {
    const { robot, meter } = this;
    if (direction === robot.direction) return;
    this.log.push([robot.steps, 'drive', direction]);
    robot.drive(direction);
    if (direction === DIRECTIONS.none) meter.release();
    else if (robot.running && (direction === DIRECTIONS.forward || direction === DIRECTIONS.back)) meter.begin('drive');
    else meter.disturb();
  }

  turn(degrees) {
    this.log.push([this.robot.steps, 'turn', degrees]);
    this.robot.turn(degrees);
    if (this.robot.running) this.meter.begin('turn', degrees);
  }

  go(quarters) {
    this.log.push([this.robot.steps, 'go', quarters]);
    this.robot.go(quarters);
    this.meter.disturb();
  }

  home() {
    this.log.push([this.robot.steps, 'home']);
    this.robot.home();
    this.meter.disturb();
  }

  push(roll, pitch) {
    this.log.push([this.robot.steps, 'push', roll, pitch, 0, 0.1]);
    this.robot.push(roll, pitch, 0, 0.1);
    this.meter.disturb();
    this.pushed = this.seconds;
  }
}

/** A run of the real robot, played from its recording: always the last reading, never something between two. */
class Recording {
  constructor(spec, bytes) {
    Object.assign(this, spec);
    const whole = new Int16Array(bytes), { count, step, start } = spec;
    this.data = {};
    spec.columns.forEach(([name, scale], i) => { this.data[name] = Float64Array.from(whole.subarray(i * count, (i + 1) * count), v => v / scale); });
    this.data.t ??= Float64Array.from({ length: count }, (_, i) => start + i * step);
    const { t } = this.data;
    for (const key of ['a', 'b']) this.data[key] = this.data[key].map(v => v * TURN_A);
    this.data.drive = this.data.drive.map(v => v * TURN_DRIVE);
    // How far each wheel has turned and the robot has rolled up to each reading.
    const lasted = i => (i ? t[i] - t[i - 1] : 0);
    this.turns = ['a', 'b', 'drive'].map(key => { let sum = 0; return this.data[key].map((v, i) => (sum += v * lasted(i))); });
    let x = 0, z = 0;
    this.places = [new Float64Array(count), new Float64Array(count)];
    for (let i = 0; i < count; i++) {
      const [dx, dz] = rolled(this.data.drive[i] * lasted(i), this.data.yaw?.[i] ?? 0);
      this.places[0][i] = x += dx;
      this.places[1][i] = z += dz;
    }
    this.end = t[count - 1];
    this.start = t[0];
    this.seek(this.start);
    this.playing = true;
  }

  get at() {
    const { t } = this.data;
    let low = 0, high = this.count - 1;
    while (low < high) { const middle = (low + high + 1) >> 1; if (t[middle] <= this.now + 1e-9) low = middle; else high = middle - 1; }
    return low;
  }

  seek(second) {
    this.now = Math.min(this.end, Math.max(this.start, second));
    this.before = this.turns.map(turns => turns[this.at]);
  }

  advance(seconds) {
    this.before = this.turns.map(turns => turns[this.at]);
    if (this.playing) {
      this.now = Math.min(this.end, this.now + seconds);
      this.playing = this.now < this.end;
    }
  }

  get pose() {
    const { data, at } = this;
    return { lean: [data.roll[at], data.pitch[at]], heading: data.yaw?.[at] ?? 0, turns: this.turns.map(turns => turns[at]), before: this.before, place: this.places.map(p => p[at]) };
  }

  get plot() { return { data: this.data, count: this.count, from: this.start, to: this.end, now: this.now, dots: this.slow }; }

  get words() { return this.now < this.on[0] ? 'Held by hands.' : this.now > this.on[1] ? 'The motors are off.' : 'It stands on its own.'; }
}

async function main() {
  const scene = new Scene($('scene')), plots = new Plots($('plots'));
  const [plant, firmwares, specs] = await Promise.all([get('plant.json', 'json'), get('versions.json', 'json'), get('runs.json', 'json'), scene.load('robot.glb')]);
  /** A robot with that firmware, new each time: two may have the same. Its file is fetched when it is first asked for. */
  const files = new Map();
  const simulate = async id => {
    if (!files.has(id)) files.set(id, await get(firmwares.find(f => f.id === id).file, 'arrayBuffer'));
    return new Simulation(await load(files.get(id), plant), id);
  };
  const scenes = [scene];
  let robots = [await simulate(firmwares[0].id)], seed = Date.now() % 1e6 + 1;
  // ---- 2.3.0: the laws, a room, the roam. They are the page's, and go to every robot shown; an older firmware has its one law and feels no wall. ----
  let room = false;
  const lawsChosen = () => { for (const one of robots) one.wanted = [Number($('turn-law').value), Number($('drive-law').value)]; };
  const fly = on => {                 // flight 4's first run: turning law 1, driving law 1, as the app's pattern
    if (on) { $('turn-law').value = '1'; $('drive-law').value = '1'; lawsChosen(); }
    for (const one of robots) one.flies(on);
    $('flight4').setAttribute('aria-pressed', String(on));
  };
  const roam = on => {
    if (on || robots.some(one => one.roam)) fly(false);
    for (const one of robots) one.roams(on);
    $('roam').setAttribute('aria-pressed', String(on));
  };
  const standUp = tilt => {
    seed++;
    for (const one of robots) { one.room = room; one.standUp(seed, tilt); }
    lawsChosen();
    $('roam').setAttribute('aria-pressed', 'false');
    $('flight4').setAttribute('aria-pressed', 'false');
  };
  standUp();
  const recordings = new Map();
  let recording = null, pace = 1, awake = !matchMedia('(prefers-reduced-motion: reduce)').matches, last = performance.now(), measured = '';
  const said = ['', ''];
  $('wake').hidden = awake;

  // ---- which firmware ----
  for (const { id, ran } of firmwares) {
    const words = `${id}${ran ? ', ran on the robot' : ', only simulated'}`;
    $('firmware').add(new Option(words, id));
    $('against').add(new Option(words, id));
  }
  $('against').value = '';
  // F12: the page opens with the version that flew last beside the one that flies next, in flight 4's first run. "?alone": one robot, standing, as before.
  const opens = new URLSearchParams(location.search).has('alone') ? null : firmwares.find(f => f.ran && f.id !== firmwares[0].id)?.id ?? null;
  let choosing = 0;
  const choose = async () => {
    const mine = ++choosing, ids = [$('firmware').value, $('against').value].filter(Boolean);
    $('told').textContent = 'Loading…';
    const next = await Promise.all(ids.map(simulate));
    if (ids[1] && !scenes[1]) {
      $('second').hidden = false;
      const other = new Scene($('scene2'));
      await other.load('robot.glb');
      scenes[1] ??= other;
      scenes[1].setRoom(room ? ROOM : null);
    }
    if (mine !== choosing) return;     // chosen again meanwhile
    release();
    robots = next;
    recording = null;
    standUp();
    describe();
    for (const one of scenes) one.look(scene.behind);
  };
  $('firmware').addEventListener('change', choose);
  $('against').addEventListener('change', choose);

  // The laws' names are the first robot's: 2.4.0 made the turn that keeps its wheels the standard and put the dash in the stride's place (flight 1).
  const LAW_NAMES = {
    '2.3.0': [['0: wound up first, as 2.2.0', '1: at once', '2: rolling a little meanwhile', "3: keeps its wheels' speed"],
      ['0: the walk, as 2.2.0', '1: the stride, twice as fast', '2: a run that holds its line', '3: a run that keeps its speed']],
    '2.4.0': [["0: keeps its wheels' speed", '1: the same, on a rolling tyre', '2: the same, softer', '3: softer, on a rolling tyre'],
      ['0: the walk', '1: the dash, at 0.3 m/s in 1.5 s', '2: a run that holds its line', '3: a run that keeps its speed']],
    // 2.5.0 (flight 2): the soft turn is the standard, the brisk one beside it; the turn on a rolling tyre is gone
    '2.5.0': [['0: soft: winds up first, then one sweep', '1: brisk', '2: brisk, as 1', '3: brisk, as 1'],
      ['0: the walk', '1: the dash, at 0.3 m/s in 1.5 s', '2: a run that holds its line', '3: a run that keeps its speed']],
    // 2.6.0 (F10, the tyre fitted to flights 1 and 2): a turn sweeps at once when its wheels can pay, and lets them down after the sweep
    '2.6.0': [['0: soft: one sweep, at once if its wheels can pay', '1: brisk, at once', '2: brisk, as 1', '3: brisk, as 1'],
      ['0: the walk', '1: the dash, at 0.3 m/s in 1.5 s', '2: a run that holds its line', '3: a run that keeps its speed']],
    // 3.1.0 (F20): turning laws 1 to 3 are also the radius of a turn asked for in a drive; driving law 3 is the sprint
    '3.1.0': [['0: soft: one sweep, at once if its wheels can pay', '1: brisk, at once', '2: brisk, as 1', '3: fast'],
      ['0: the walk', '1: the dash, at 0.3 m/s', '2: a run that holds its line', '3: the sprint, 0.5 m/s: a wall throws it down']],
  };
  const lawNames = () => {
    const first = robots[0] && robots[0].firmware;
    const names = LAW_NAMES[first && newer(first, '3.1.0') ? '3.1.0' : first && newer(first, '2.6.0') ? '2.6.0' : first && newer(first, '2.5.0') ? '2.5.0' : first && newer(first, '2.4.0') ? '2.4.0' : '2.3.0'];
    ['turn-law', 'drive-law'].forEach((id, which) => [...$(id).options].forEach((option, law) => { option.textContent = names[which][law]; }));
    $('home').hidden = !(first && newer(first, '2.5.0'));   // only a firmware that keeps its home can come back to it
  };

  // ---- what is shown ----
  const describe = () => {
    const real = recording !== null, two = !real && robots.length > 1;
    $('mode-sim').setAttribute('aria-pressed', String(!real));
    $('mode-run').setAttribute('aria-pressed', String(real));
    for (const id of ['sim-controls', 'choice', 'smooth']) $(id).hidden = real;
    $('laws').hidden = $('laws-note').hidden = !robots.some(one => one.lawful);
    lawNames();
    $('run-controls').hidden = !real;
    $('second').hidden = !two;
    document.querySelector('.pictures').classList.toggle('two', two);
    document.querySelector('.plots').classList.toggle('seekable', real);
    $('source').textContent = real ? `The real robot, ${recording.day}` : two ? `${robots[0].firmware}, coloured lines` : `Simulated: firmware ${robots[0].firmware}`;
    if (two) $('source2').textContent = `${robots[1].firmware}, ${matchMedia('(prefers-color-scheme: light)').matches ? 'black' : 'white'} lines`;
    for (const button of $('runs').children) button.setAttribute('aria-pressed', String(button.dataset.run === recording?.id));
    if (real) {
      const rate = recording.slow
        ? 'Only about 5 readings a second came over Bluetooth, and no heading: the picture jumps from one to the next, and what happened in between nobody knows. It cannot show how smooth a move was.'
        : '200 readings a second, each drawn as it was recorded.';
      $('run-text').textContent = `${recording.text} Made with the ${recording.firmware}. ${rate}`;
      Object.assign($('seek'), { min: recording.start, max: recording.end });
      return;
    }
    $('told').replaceChildren(...robots.flatMap(({ firmware }) => {
      const { ran } = firmwares.find(f => f.id === firmware), run = specs.find(s => s.firmware.endsWith(` ${firmware}`));
      const parts = [ran ? `${firmware} ran on the real robot on ${ran}. ` : `${firmware} has never run on the real robot. `];
      if (run) {
        const watch = document.createElement('button');
        Object.assign(watch, { type: 'button', className: 'link', textContent: `Watch it there` });
        watch.addEventListener('click', () => playRun(run.id));
        parts.push(watch, ' ');
      }
      return parts;
    }), robots.length > 1 ? 'Both are the same simulated robot with the same random pushes, and get every command in the same step. ' : '');
  };
  const playRun = async id => {
    if (!recordings.has(id)) recordings.set(id, new Recording(specs.find(s => s.id === id), await get(`runs/${id}.bin`, 'arrayBuffer')));
    recording = recordings.get(id);
    recording.seek(recording.start);
    recording.playing = true;
    release();
    describe();
  };
  for (const spec of specs) {
    const button = document.createElement('button');
    button.textContent = spec.title;
    button.dataset.run = spec.id;
    button.addEventListener('click', () => playRun(spec.id));
    $('runs').append(button);
  }
  $('mode-sim').addEventListener('click', () => { recording = null; describe(); });
  $('mode-run').addEventListener('click', () => { if (!recording) playRun(specs[0].id); });
  $('wake').addEventListener('click', () => { awake = true; $('wake').hidden = true; });

  // ---- how smooth ----
  const measures = () => {
    const cells = ROWS.map(([group, name, unit, digits, value]) => [group, `${name}, ${unit}`, ...robots.map(one => value(one.meter)?.toFixed(digits) ?? '–')]);
    const text = JSON.stringify([robots.map(one => one.firmware), cells]);
    if (text === measured) return;
    measured = text;
    const row = (kind, values) => { const tr = document.createElement('tr'); for (const v of values) { const cell = document.createElement(kind); cell.textContent = v; tr.append(cell); } return tr; };
    $('measures').replaceChildren(row('th', ['', '', ...robots.map(one => one.firmware)]), ...cells.map(values => row('td', values)));
  };

  // ---- the simulated robot's controls: a direction lasts while it is held ----
  const held = new Set();
  const steer = () => {
    if (held.size) { roam(false); fly(false); }   // a key of the visitor's ends the roam, and the flight
    if (!held.size && robots.some(one => one.roam || (one.flight && !one.flight.over))) return;
    for (const one of robots) one.drive(DIRECTIONS[[...held].at(-1) ?? 'none']);
    for (const button of document.querySelectorAll('[data-drive]')) button.classList.toggle('held', held.has(button.dataset.drive));
  };
  const release = () => { held.clear(); steer(); };
  for (const button of document.querySelectorAll('[data-drive]')) {
    const { drive } = button.dataset;
    button.addEventListener('pointerdown', event => { button.setPointerCapture(event.pointerId); held.add(drive); steer(); });
    for (const over of ['pointerup', 'pointercancel', 'lostpointercapture']) button.addEventListener(over, () => { held.delete(drive); steer(); });
    button.addEventListener('contextmenu', event => event.preventDefault());
    for (const [name, change] of [['keydown', 'add'], ['keyup', 'delete']]) {
      button.addEventListener(name, event => { if (event.key === ' ' || event.key === 'Enter') { event.preventDefault(); held[change](drive); steer(); } });
    }
    button.addEventListener('blur', () => { held.delete(drive); steer(); });
  }
  const keys = { ArrowUp: 'forward', ArrowDown: 'back', ArrowLeft: 'left', ArrowRight: 'right' };
  addEventListener('keydown', event => {
    const direction = keys[event.key];
    if (direction && !recording && !event.ctrlKey && !event.altKey && !event.metaKey && !['SELECT', 'INPUT'].includes(event.target.tagName)) {
      event.preventDefault();
      held.add(direction);
      steer();
    }
  });
  addEventListener('keyup', event => { if (keys[event.key]) { held.delete(keys[event.key]); steer(); } });
  addEventListener('blur', release);
  document.addEventListener('visibilitychange', release);
  const quarter = degrees => { roam(false); fly(false); for (const one of robots) if (one.robot.running) one.turn(degrees); };
  $('quarter-left').addEventListener('click', () => quarter(90));
  $('quarter-right').addEventListener('click', () => quarter(-90));
  $('home').addEventListener('click', () => { roam(false); fly(false); held.clear(); steer(); for (const one of robots) if (one.robot.running && newer(one.firmware, '2.5.0')) one.home(); });
  $('shove').addEventListener('click', () => {
    const roll = (Math.random() < 0.5 ? -1 : 1) * (50 + 30 * Math.random()), pitch = 60 * (Math.random() - 0.5);
    for (const one of robots) one.push(roll, pitch);
  });
  $('again').addEventListener('click', () => standUp());
  $('tilted').addEventListener('click', () => standUp(TILT.map(degrees => (Math.random() < 0.5 ? -degrees : degrees))));
  $('turn-law').addEventListener('change', lawsChosen);
  $('drive-law').addEventListener('change', lawsChosen);
  $('room').addEventListener('click', () => {        // the room is put round a robot where it starts: it is stood up again in it
    room = !room;
    $('room').setAttribute('aria-pressed', String(room));
    for (const one of scenes) one.setRoom(room ? ROOM : null);
    standUp();
  });
  $('flight4').addEventListener('click', () => {
    const on = !robots.some(one => one.flight);
    held.clear();
    roam(false);
    if (on) standUp();                  // from the tape, both alike
    fly(on);
  });
  $('roam').addEventListener('click', () => {
    const on = !robots.some(one => one.roam);
    if (on && $('drive-law').value === '0') {        // as the app's roam was on flight 1: 2.3.0's turn that keeps its wheels and its stride; with 2.4.0 the soft turn on a rolling tyre and the dash
      $('turn-law').value = robots[0] && newer(robots[0].firmware, '2.5.0') ? '0' : '3';   // 2.5.0: the soft turn, its standard
      $('drive-law').value = '1';
      lawsChosen();
    }
    held.clear();
    roam(on);
  });

  // ---- the recording's ----
  $('play').addEventListener('click', () => {
    if (recording.now >= recording.end) recording.seek(recording.start);
    recording.playing = !recording.playing;
  });
  $('seek').addEventListener('input', () => recording.seek(Number($('seek').value)));
  let dragging = false;
  const jump = event => {
    const { from, to } = recording.plot, [left, right] = plots.span;
    recording.seek(from + (event.offsetX - left) / (right - left) * (to - from));
  };
  $('plots').addEventListener('pointerdown', event => { if (recording) { dragging = true; $('plots').setPointerCapture(event.pointerId); jump(event); } });
  $('plots').addEventListener('pointermove', event => { if (dragging) jump(event); });
  $('plots').addEventListener('lostpointercapture', () => { dragging = false; });

  $('pace').addEventListener('change', () => { pace = Number($('pace').value); });
  $('view').addEventListener('click', () => {
    const behind = !scene.behind;
    for (const one of scenes) one.look(behind);
    $('view').textContent = scene.behind ? 'Look from the front' : 'Look from behind';
  });

  // ---- sixty times a second ----
  let slow = 0;
  const frame = now => {
    const whole = Math.max(0, (now - last) / 1000), passed = Math.min(LONGEST, whole);
    last = now;
    slow += 0.02 * ((whole > LONGEST && whole < 2 ? whole / LONGEST - 1 : 0) - slow);
    const seen = recording ? [recording] : robots;
    seen.forEach((one, i) => {
      one.advance(awake ? passed * pace : 0);
      scenes[i].show(one.pose);
      scenes[i].render();
      const words = one.words;
      if (words !== said[i]) $(i ? 'status2' : 'status').textContent = said[i] = words;
    });
    plots.draw({ ...seen[0].plot, other: seen[1]?.data });
    $('slow').hidden = slow < 0.2;
    if (recording) {
      $('seek').value = recording.now;
      $('clock').textContent = `${recording.now.toFixed(1)} s`;
      $('play').textContent = recording.playing ? 'Pause' : recording.now >= recording.end ? 'Play again' : 'Play';
    } else {
      const standing = awake && robots.some(one => one.robot.running);
      for (const id of ['quarter-left', 'quarter-right', 'shove', 'roam', 'flight4']) $(id).disabled = !standing;
      measures();
    }
    requestAnimationFrame(frame);
  };
  describe();
  if (opens) {
    $('against').value = opens;
    await choose();
    fly(true);
  }
  requestAnimationFrame(frame);
  document.documentElement.dataset.ready = 'yes';
  // For looking at the page from outside it (web/look.mjs).
  window.demo = { scenes, plots, choose, fly, get robots() { return robots; }, get recording() { return recording; }, playRun, ROOM };
}

main().catch(error => {
  console.error(error);
  $('status').textContent = 'The picture could not be made. It needs WebGL and WebAssembly, which this browser does not offer or has switched off.';
});
