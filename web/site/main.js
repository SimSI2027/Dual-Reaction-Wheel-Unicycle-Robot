// Copyright (c) 2026 ED. MIT licence, see LICENSE.
import { load, DIRECTIONS, COUNTS, REASONS, STEP, UNIT } from './robot.js';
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
const SHOWN = 20;                // seconds in the plots
const KEPT = SHOWN / 0.02;       // one reading in 20 ms
const LONGEST = 0.1;             // a picture never covers more time than this: a page in the background stands still
const TURN_A = UNIT / COUNTS.a / STEP, TURN_DRIVE = 1 / COUNTS.drive / STEP;

/** The simulated robot, its plots and what the visitor asks of it. */
class Simulation {
  constructor(robot) {
    this.robot = robot;
    this.seed = Date.now() % 1e6 + 1;
    this.data = Object.fromEntries(['t', ...KEYS].map(key => [key, []]));
    this.standUp();
  }

  standUp() {
    const { robot } = this;
    robot.powerOn(this.seed++);
    for (let i = 0; i < HANDS / STEP; i++) robot.step();
    robot.turns = [0, 0, 0];
    this.began = robot.steps;
    this.owed = 0;
    this.place = [0, 0];
    this.before = [0, 0, 0];
    this.sum = [0, 0, 0];
    this.fell = null;
    this.pushed = -Infinity;
    for (const values of Object.values(this.data)) values.length = 0;
  }

  get seconds() { return (this.robot.steps - this.began) * STEP; }

  advance(seconds) {
    const { robot, data } = this;
    this.before = [...robot.turns];
    this.owed += seconds;
    while (this.owed >= STEP) {
      this.owed -= STEP;
      if (robot.held && this.seconds >= LET_GO) { robot.start(); robot.letGo(); }
      const drive = robot.turns[2];
      robot.step();
      const [x, z] = rolled(robot.turns[2] - drive, robot.heading);
      this.place[0] += x;
      this.place[1] += z;
      if (!robot.held && robot.ran && !robot.running) this.fell ??= { reason: robot.reason, at: this.seconds };
      this.sum = this.sum.map((sum, i) => sum + robot.view[3 + i]);
      if (robot.steps % 4 === 0) {
        const [a, b, wheel] = this.sum.map((sum, i) => sum / 4 / STEP / [COUNTS.a, COUNTS.b, COUNTS.drive][i]);
        this.sum = [0, 0, 0];
        const now = { t: this.seconds, pitch: robot.lean[1], roll: robot.lean[0], yaw: robot.heading, a, b, drive: wheel };
        for (const [key, values] of Object.entries(data)) {
          values.push(now[key]);
          if (values.length > KEPT + 50) values.splice(0, 50);
        }
      }
    }
  }

  get pose() {
    const { robot } = this;
    return { lean: robot.lean, heading: robot.heading, turns: robot.turns, before: this.before, place: this.place };
  }

  get plot() { return { data: this.data, count: this.data.t.length, from: Math.max(0, this.seconds - SHOWN), to: Math.max(SHOWN, this.seconds), now: Math.max(SHOWN, this.seconds) }; }

  get words() {
    if (this.fell) return `It stopped after ${(this.fell.at - LET_GO).toFixed(0)} s: ${REASONS[this.fell.reason] ?? 'it was switched off'}.`;
    if (this.robot.held) return 'Held upright by hands. In a moment they let go.';
    if (this.seconds - this.pushed < 1.5) return 'Pushed.';
    const asked = { [DIRECTIONS.forward]: 'Forward.', [DIRECTIONS.back]: 'Back.', [DIRECTIONS.left]: 'Turning left.', [DIRECTIONS.right]: 'Turning right.' }[this.robot.direction];
    return asked ?? 'It stands on its own.';
  }

  push() {
    const way = Math.random() < 0.5 ? -1 : 1;
    this.robot.push(way * (50 + 30 * Math.random()), 60 * (Math.random() - 0.5), 0, 0.1);
    this.pushed = this.seconds;
  }
}

/** A run of the real robot, played from its recording. */
class Recording {
  constructor(spec, bytes) {
    Object.assign(this, spec);
    const whole = new Int16Array(bytes), { count, step, start } = spec;
    this.data = { t: Float64Array.from({ length: count }, (_, i) => start + (i + 0.5) * step) };
    spec.columns.forEach(([name, scale], i) => { this.data[name] = Float64Array.from(whole.subarray(i * count, (i + 1) * count), v => v / scale); });
    for (const key of ['a', 'b']) this.data[key] = this.data[key].map(v => v * TURN_A);
    this.data.drive = this.data.drive.map(v => v * TURN_DRIVE);
    // How far each wheel has turned and the robot has rolled up to each reading.
    this.turns = ['a', 'b', 'drive'].map(key => { let sum = 0; return this.data[key].map(v => (sum += v * step)); });
    let x = 0, z = 0;
    this.places = [new Float64Array(count), new Float64Array(count)];
    for (let i = 0; i < count; i++) {
      const [dx, dz] = rolled(this.data.drive[i] * step, this.data.yaw[i]);
      this.places[0][i] = x += dx;
      this.places[1][i] = z += dz;
    }
    this.end = start + count * step;
    this.seek(start);
    this.playing = true;
  }

  value(values) {
    const at = Math.min(this.count - 1, Math.max(0, (this.now - this.start) / this.step - 0.5)), i = Math.floor(at);
    return values[i] + (values[Math.min(this.count - 1, i + 1)] - values[i]) * (at - i);
  }

  seek(second) {
    this.now = Math.min(this.end, Math.max(this.start, second));
    this.before = this.turns.map(turns => this.value(turns));
  }

  advance(seconds) {
    this.before = this.turns.map(turns => this.value(turns));
    if (this.playing) {
      this.now = Math.min(this.end, this.now + seconds);
      this.playing = this.now < this.end;
    }
  }

  get pose() {
    const { data } = this;
    return { lean: [this.value(data.roll), this.value(data.pitch)], heading: this.value(data.yaw), turns: this.turns.map(turns => this.value(turns)), before: this.before, place: this.places.map(p => this.value(p)) };
  }

  get plot() { return { data: this.data, count: this.count, from: this.start, to: this.end, now: this.now }; }

  get words() { return this.now < this.on[0] ? 'Held by hands.' : this.now > this.on[1] ? 'The motors are off.' : 'It stands on its own.'; }
}

async function main() {
  const scene = new Scene($('scene')), plots = new Plots($('plots'));
  const [wasm, plant, specs] = await Promise.all([get('robot.wasm', 'arrayBuffer'), get('plant.json', 'json'), get('runs.json', 'json'), scene.load('robot.glb')]);
  const simulation = new Simulation(await load(wasm, plant));
  const recordings = new Map();
  let shown = simulation, pace = 1, awake = !matchMedia('(prefers-reduced-motion: reduce)').matches, last = performance.now(), said = '';
  $('version').textContent = plant.firmware;
  $('wake').hidden = awake;

  // ---- what is shown ----
  const describe = () => {
    const real = shown !== simulation;
    $('mode-sim').setAttribute('aria-pressed', String(!real));
    $('mode-run').setAttribute('aria-pressed', String(real));
    $('sim-controls').hidden = real;
    $('run-controls').hidden = !real;
    document.querySelector('.plots').classList.toggle('seekable', real);
    $('source').textContent = real ? `The real robot, ${shown.day}` : `Simulated: firmware ${plant.firmware} on the fitted model`;
    for (const button of $('runs').children) button.setAttribute('aria-pressed', String(button.dataset.run === shown.id));
    if (real) {
      $('run-text').textContent = `${shown.text} Made with the ${shown.firmware}.`;
      Object.assign($('seek'), { min: shown.start, max: shown.end });
    }
  };
  const playRun = async id => {
    if (!recordings.has(id)) recordings.set(id, new Recording(specs.filter(s => s.id === id)[0], await get(`runs/${id}.bin`, 'arrayBuffer')));
    shown = recordings.get(id);
    shown.seek(shown.start);
    shown.playing = true;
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
  $('mode-sim').addEventListener('click', () => { shown = simulation; describe(); });
  $('mode-run').addEventListener('click', () => { if (shown === simulation) playRun(specs[0].id); });
  $('wake').addEventListener('click', () => { awake = true; $('wake').hidden = true; });

  // ---- the simulated robot's controls: a direction lasts while it is held ----
  const held = new Set();
  const steer = () => {
    simulation.robot.drive(DIRECTIONS[[...held].at(-1) ?? 'none']);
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
    if (direction && shown === simulation && !event.ctrlKey && !event.altKey && !event.metaKey && !['SELECT', 'INPUT'].includes(event.target.tagName)) {
      event.preventDefault();
      held.add(direction);
      steer();
    }
  });
  addEventListener('keyup', event => { if (keys[event.key]) { held.delete(keys[event.key]); steer(); } });
  addEventListener('blur', release);
  document.addEventListener('visibilitychange', release);
  $('quarter-left').addEventListener('click', () => simulation.robot.turn(90));
  $('quarter-right').addEventListener('click', () => simulation.robot.turn(-90));
  $('shove').addEventListener('click', () => simulation.push());
  $('again').addEventListener('click', () => simulation.standUp());

  // ---- the recording's ----
  $('play').addEventListener('click', () => {
    if (shown.now >= shown.end) shown.seek(shown.start);
    shown.playing = !shown.playing;
  });
  $('seek').addEventListener('input', () => shown.seek(Number($('seek').value)));
  let dragging = false;
  const jump = event => {
    const { from, to } = shown.plot, [left, right] = plots.span;
    shown.seek(from + (event.offsetX - left) / (right - left) * (to - from));
  };
  $('plots').addEventListener('pointerdown', event => { if (shown !== simulation) { dragging = true; $('plots').setPointerCapture(event.pointerId); jump(event); } });
  $('plots').addEventListener('pointermove', event => { if (dragging) jump(event); });
  $('plots').addEventListener('lostpointercapture', () => { dragging = false; });

  $('pace').addEventListener('change', () => { pace = Number($('pace').value); });
  $('view').addEventListener('click', () => {
    scene.look(!scene.behind);
    $('view').textContent = scene.behind ? 'Look from the front' : 'Look from behind';
  });

  // ---- sixty times a second ----
  const frame = now => {
    const passed = Math.min(LONGEST, Math.max(0, (now - last) / 1000));
    last = now;
    shown.advance(awake ? passed * pace : 0);
    scene.show(shown.pose);
    scene.render();
    plots.draw(shown.plot);
    if (shown === simulation) {
      const standing = awake && simulation.robot.running;
      for (const id of ['quarter-left', 'quarter-right', 'shove']) $(id).disabled = !standing;
    } else {
      $('seek').value = shown.now;
      $('clock').textContent = `${shown.now.toFixed(1)} s`;
      $('play').textContent = shown.playing ? 'Pause' : shown.now >= shown.end ? 'Play again' : 'Play';
    }
    const words = shown.words;
    if (words !== said) $('status').textContent = said = words;
    requestAnimationFrame(frame);
  };
  describe();
  requestAnimationFrame(frame);
  document.documentElement.dataset.ready = 'yes';
  // For looking at the page from outside it (web/look.mjs).
  window.demo = { simulation, scene, get shown() { return shown; }, playRun };
}

main().catch(error => {
  console.error(error);
  $('status').textContent = 'The picture could not be made. It needs WebGL and WebAssembly, which this browser does not offer or has switched off.';
});
