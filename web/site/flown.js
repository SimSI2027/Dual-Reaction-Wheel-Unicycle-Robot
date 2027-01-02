// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// Flight 13 as it was recorded on the real robot (web/build.py, CLIPS): every pose comes from its readings, 25 or 50 a second, with a straight line between two of them.
import { COUNTS, STEP } from './robot.js';
import { drawn, rolled } from './scene.js';
import { as, pictured, whileSeen } from './pictured.js';

const SPEED = 0.0133;                      // m/s for one count of the drive wheel in a tick of 5 ms
const number = (value, digits = 0) => value.toFixed(digits).replace('-', '−');

export class Clip {
  constructor(data) {
    Object.assign(this, data, { end: data.t.at(-1) });
    const lasted = i => (i ? data.t[i] - data.t[i - 1] : 0) / STEP;
    const sum = (rows, per) => { let all = 0; return rows.map((v, i) => (all += v * lasted(i) / per)); };
    this.turns = [sum(data.a, COUNTS.a), sum(data.b, COUNTS.b), sum(data.drive, COUNTS.drive)];
    let x = 0, z = 0;
    this.x = []; this.z = [];
    this.turns[2].forEach((turn, i) => {
      const [dx, dz] = rolled(i ? turn - this.turns[2][i - 1] : 0, data.yaw[i]);
      this.x.push(x += dx); this.z.push(z += dz);
    });
  }

  /** Any of its columns at a second. */
  value(rows, second) {
    const { t } = this;
    let low = 0, high = t.length - 1;
    while (low < high) { const middle = (low + high + 1) >> 1; if (t[middle] <= second) low = middle; else high = middle - 1; }
    const next = Math.min(low + 1, t.length - 1), part = next > low ? Math.min(1, (second - t[low]) / (t[next] - t[low])) : 0;
    return rows[low] + part * (rows[next] - rows[low]);
  }

  at(second) {
    const v = rows => this.value(rows, second);
    return { roll: v(this.roll), pitch: v(this.pitch), heading: v(this.yaw), speed: v(this.drive) * SPEED, pwm: v(this.pwm), turns: this.turns.map(v), place: [v(this.x), v(this.z)] };
  }
}

let asked;
/** { circle, drive, stand, loop }, fetched once. */
export const clips = () => (asked ??= fetch(new URL('flight13.json', import.meta.url)).then(answer => {
  if (!answer.ok) throw new Error(`flight13.json: ${answer.status}`);
  return answer.json();
}).then(all => Object.fromEntries(Object.entries(all).map(([name, data]) => [name, new Clip(data)]))));

/** The way from above, and where the robot is on it. */
const map = (svg, clip) => {
  const wide = Math.max(0.35, Math.max(...clip.x) - Math.min(...clip.x)), high = Math.max(0.35, Math.max(...clip.z) - Math.min(...clip.z)), edge = 0.08 * Math.max(wide, high);
  const left = (Math.max(...clip.x) + Math.min(...clip.x) - wide) / 2 - edge, top = (Math.max(...clip.z) + Math.min(...clip.z) - high) / 2 - edge, size = Math.max(wide, high) / 100;
  svg.setAttribute('viewBox', `${left} ${top} ${wide + 2 * edge} ${high + 2 * edge}`);
  svg.innerHTML = `<path class="way" stroke-width="${1.2 * size}" d="M${clip.x.map((x, i) => `${x.toFixed(4)} ${clip.z[i].toFixed(4)}`).join('L')}"/><circle class="here" r="${3.2 * size}"/>`;
  return second => { const { place } = clip.at(second), dot = svg.lastElementChild; dot.setAttribute('cx', place[0]); dot.setAttribute('cy', place[1]); };
};

/**
 * A player of the flown stretches in `root`, which holds: canvas; [data-clip] buttons; [data-play]; input[type=range]; svg.map; [data-lean], [data-front], [data-speed] and [data-clock];
 * [data-larger], if the leans may be drawn larger. Nothing in it is computed but the straight lines between two readings.
 */
export const replay = async (root, { model, still = false }) => {
  const all = await clips(), one = name => root.querySelector(name);
  const scene = pictured(one('canvas'));
  scene.drawn = as;
  await scene.load(model);
  const seek = one('input[type=range]'), play = one('[data-play]'), larger = one('[data-larger]');
  const state = { now: 0, playing: !still, clip: null, mark: null, before: [0, 0, 0] };
  const says = () => { play.textContent = state.playing ? 'Pause' : 'Play'; };
  const choose = name => {
    Object.assign(state, { clip: all[name], now: 0, name });
    state.before = state.clip.at(0).turns;
    state.mark = map(one('svg.map'), state.clip);
    seek.max = state.clip.end;
    for (const button of root.querySelectorAll('[data-clip]')) button.setAttribute('aria-pressed', String(button.dataset.clip === name));
  };
  for (const button of root.querySelectorAll('[data-clip]')) button.addEventListener('click', () => { choose(button.dataset.clip); state.playing = true; says(); });
  play.addEventListener('click', () => { state.playing = !state.playing; if (state.playing && state.now >= state.clip.end) state.now = 0; says(); });
  seek.addEventListener('input', () => { state.now = Number(seek.value); state.playing = false; says(); });
  larger?.addEventListener('change', () => { scene.drawn = larger.checked ? drawn : as; });
  choose(one('[data-clip]').dataset.clip);
  says();
  const side = (value, plus, minus) => (Math.abs(value) < 0.05 ? '0.0°' : `${number(Math.abs(value), 1)}° ${value > 0 ? plus : minus}`);
  whileSeen(root, passed => {
    if (state.playing) {
      state.now += passed;
      if (state.now > state.clip.end + 1.2) { state.now = 0; state.before = state.clip.at(0).turns; }     // a moment at its end, then again
    }
    const second = Math.min(state.now, state.clip.end), now = state.clip.at(second);
    scene.show({ lean: [now.roll, now.pitch], heading: now.heading, turns: now.turns, before: state.before, place: now.place });
    scene.render();
    state.before = now.turns;
    state.mark(second);
    if (state.playing) seek.value = second;
    one('[data-lean]').textContent = side(now.roll, 'left', 'right');
    one('[data-front]').textContent = side(now.pitch, 'forward', 'back');
    one('[data-speed]').textContent = `${number(Math.abs(now.speed), 2)} m/s`;
    one('[data-clock]').textContent = `${number(second, 1)} of ${number(state.clip.end, 1)} s`;
  });
  return state;
};
