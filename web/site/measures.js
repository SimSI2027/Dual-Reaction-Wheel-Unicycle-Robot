// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// How smooth is it? The measures of firmware/scripts/smoothness.py, on every step of the simulated run; web/check.py holds the two against each other.
// The filters here are for the measures alone. Nothing that is drawn goes through them.

const FS = 200;                       // steps a second
const METRES = 2 * Math.PI * 0.033 / 3117;
const FLAG_TURNING = 32;              // as every version of the firmware reports it
const AFTER_TURN = 1.5, AFTER_DRIVE = 3, STANDS = 10, SETTLED = 4;

export function gauss(x, sd) {
  const n = Math.max(1, Math.ceil(4 * sd * FS)), out = new Float64Array(x.length);
  const k = Float64Array.from({ length: 2 * n + 1 }, (_, i) => Math.exp(-0.5 * ((i - n) / (sd * FS)) ** 2)), sum = k.reduce((a, b) => a + b, 0);
  for (let i = 0; i < x.length; i++) {
    let v = 0;
    for (let j = -n; j <= n; j++) v += k[j + n] * x[Math.min(x.length - 1, Math.max(0, i + j))];
    out[i] = v / sum;
  }
  return out;
}
const gradient = x => Float64Array.from(x, (_, i) => (i === 0 ? x[1] - x[0] : i === x.length - 1 ? x[i] - x[i - 1] : (x[i + 1] - x[i - 1]) / 2));
const mean = x => x.reduce((a, b) => a + b, 0) / x.length;
const rms = x => Math.sqrt(x.reduce((a, b) => a + b * b, 0) / x.length);
const spread = x => { const m = mean(x); return rms(x.map(v => v - m)); };
const range = x => { let low = Infinity, high = -Infinity; for (const v of x) { low = Math.min(low, v); high = Math.max(high, v); } return high - low; };
const most = x => x.reduce((a, b) => Math.max(a, Math.abs(b)), 0);

function starts(rate) {
  let count = 0, still = 0, ready = true;
  for (const v of rate) {
    const r = Math.abs(v);
    still = r < 3 ? still + 1 : 0;
    ready ||= still >= 0.1 * FS;
    if (ready && r > 10) { count++; ready = false; }
  }
  return count;
}

/** d: yaw, rate, drive (counts a step), pitch, roll, one value a step. from, over, end: indices. */
export function turnOf(d, from, over, end, asked) {
  const cut = x => x.slice(from, end), yaw = cut(d.yaw), rate = cut(gauss(d.rate, 0.015)), slow = cut(gauss(d.rate, 0.025));
  const bends = Array.from({ length: slow.length - 2 }, (_, i) => slow[i + 2] - 2 * slow[i + 1] + slow[i]), way = [];
  cut(d.drive).reduce((sum, v) => (way.push(sum + v), sum + v), 0);
  return { starts: starts(rate), path: rate.reduce((a, b) => a + Math.abs(b), 0) / FS / Math.abs(asked), peak: most(rate), jerk: rms(bends) * FS * FS / 1000, took: (over - from) / FS,
    off: mean(yaw.slice(-10)) - mean(yaw.slice(0, 10)) - asked, rolled: range(way) * METRES * 100 };
}

export function driveOf(d, from, released, end) {
  const jerk = gradient(gradient(gauss(d.drive, 0.025).map(v => v * METRES * FS))).map(v => v * FS * FS), yaw = d.yaw.slice(from, end);
  return { swing: range(gauss(yaw, 0.015)), left: mean(yaw.slice(-40)) - mean(yaw.slice(0, 10)), jerk_start: rms(jerk.slice(from, from + FS)), jerk_end: rms(jerk.slice(released, released + FS)) };
}

export function standOf(d, from, end) {
  const moves = Array.from(d.drive.slice(from, end)).filter(v => v !== 0).map(Math.sign);
  return { reversals: moves.filter((v, i) => i && v !== moves[i - 1]).length / ((end - from) / FS), side: spread(d.roll.slice(from, end)), front: spread(d.pitch.slice(from, end)) };
}

/** Listens to one simulated robot and measures each move once it is over, and how it stands in between. */
export class Meter {
  constructor() { this.clear(); this.turn = this.drive = this.stand = null; }

  /** The robot was stood up again: what was measured stays, what was being measured does not. */
  clear() {
    this.steps = { yaw: [], rate: [], drive: [], roll: [], pitch: [] };
    this.move = null;
    this.quiet = 0;          // the step from which it only stands
    this.before = null;
  }

  begin(kind, asked) {
    this.move = { kind, asked, from: this.steps.yaw.length, over: 0, seen: false };
    this.quiet = Infinity;
  }
  /** The key was let go. */
  release() { if (this.move?.kind === 'drive' && !this.move.over) this.move.over = this.steps.yaw.length; }
  /** Something from outside: a shove, a key for turning. What was being measured is worth nothing. */
  disturb() { this.move = null; this.quiet = this.steps.yaw.length + SETTLED * FS; }

  step(robot) {
    const { steps } = this, n = steps.yaw.length;
    steps.yaw.push(robot.heading);
    steps.rate.push((robot.heading - (this.before ?? robot.heading)) * FS);
    steps.drive.push(robot.view[5]);
    steps.roll.push(robot.lean[0]);
    steps.pitch.push(robot.lean[1]);
    this.before = robot.heading;
    const move = this.move;
    if (move?.kind === 'turn' && !move.over) {
      const turning = (robot.view[11] & FLAG_TURNING) !== 0;
      if (move.seen && !turning) move.over = n;
      move.seen ||= turning;
    }
    if (move?.over && n >= move.over + (move.kind === 'turn' ? AFTER_TURN : AFTER_DRIVE) * FS) {
      const at = Math.max(0, move.from - FS), d = Object.fromEntries(Object.entries(steps).map(([key, x]) => [key, Float64Array.from(x.slice(at))]));
      if (move.kind === 'turn') this.turn = turnOf(d, move.from - at, move.over - at, n - at, move.asked);
      else this.drive = driveOf(d, move.from - at, move.over - at, n - at);
      this.last = { ...move, end: n };
      this.move = null;
      this.quiet = n + FS;
    }
    if (!this.move && n % FS === 0 && n - this.quiet >= STANDS * FS / 2) {
      const from = Math.max(this.quiet, n - STANDS * FS);
      this.stand = standOf(Object.fromEntries(['roll', 'pitch', 'drive'].map(key => [key, Float64Array.from(steps[key].slice(from, n))])), 0, n - from);
      this.stood = { from, end: n };
    }
    if (!this.move && n > 60 * FS) {         // forget what is long over
      for (const x of Object.values(steps)) x.splice(0, 30 * FS);
      this.quiet = Math.max(0, this.quiet - 30 * FS);
      this.last = this.stood = null;
    }
  }
}

/** The rows of the page's table: [group, name, unit, digits, the value]. Less is smoother in every one. */
export const ROWS = [
  ['Last quarter turn', 'sets off', 'times', 0, m => m.turn?.starts], ['', 'took', 's', 1, m => m.turn?.took], ['', 'jerk', '1000 °/s³', 1, m => m.turn?.jerk],
  ['', 'rolled', 'cm', 1, m => m.turn?.rolled],
  ['Last drive', 'heading swings', '°', 1, m => m.drive?.swing], ['', 'jerk, setting off', 'm/s³', 1, m => m.drive?.jerk_start], ['', 'jerk, stopping', 'm/s³', 1, m => m.drive?.jerk_end],
  ['Standing', 'drive wheel turns back', 'a second', 1, m => m.stand?.reversals], ['', 'rocks sideways', '°', 2, m => m.stand?.side], ['', 'rocks front to back', '°', 2, m => m.stand?.front],
];
