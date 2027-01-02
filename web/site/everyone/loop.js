// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// The loop: sense, estimate, compare, correct, move. A dot runs round it in slow motion; the robot in the middle is a stretch of flight 13's recording, and so is every number.
import { clips } from '../flown.js';
import { DEG, add, clamp, fromSide, ground, number, set } from './draw.js';

export const STATIONS = ['Sense', 'Estimate', 'Compare', 'Correct', 'Move'];
const LAP = 7.5, STEP = 0.1, LARGER = 8, POWER = 7200;          // s for a round of the dot; s of the recording from one round to the next; how much larger leans are drawn; the command's full scale
const X = 210, Y = 196, R = 150;
const spot = part => { const a = (-90 + 360 * part) * DEG; return [X + R * Math.cos(a), Y + R * Math.sin(a)]; };
const lean = value => (Math.abs(value) < 0.05 ? 'upright' : `${number(Math.abs(value), 1)}° ${value > 0 ? 'forward' : 'back'}`);

/** What each station says, from two readings of the recording that lie a tenth of a second apart. */
export const words = (now, next, rate) => {
  const way = now.pwm < 0 ? 'forward' : 'back', rolls = Math.abs(next.speed) < 0.005 ? 'The wheel stands still and holds.' : `The wheel rolls ${next.speed > 0 ? 'forward' : 'back'}, ${number(Math.abs(next.speed) * 100, 0)} cm a second.`;
  return [
    ['What do the sensors say?', `Lean: ${lean(now.pitch)}.`, 'A gyroscope and the wheels’ counters. A glance, not yet the truth.'],
    ['What is really going on?', `${lean(now.pitch)}, tipping ${Math.abs(rate) < 0.5 ? 'hardly at all' : `${rate > 0 ? 'forward' : 'back'} at ${number(Math.abs(rate), 0)}° a second`}.`, 'From glances it works out the whole story: how far, and how fast.'],
    ['What should be?', `Upright. So it is ${Math.abs(now.pitch) < 0.05 ? 'right where it should be' : `${number(Math.abs(now.pitch), 1)}° off`}.`, 'What is, less what should be. That difference is all that counts.'],
    ['How hard to answer?', `Push ${way} with ${number(Math.abs(now.pwm) / POWER * 100, 0)} % of full power.`, 'Further off means a stronger answer.'],
    ['Do it.', rolls, `Now the lean is: ${lean(next.pitch)}. And round again.`],
  ];
};

export const loop = async (figure, motion) => {
  const svg = figure.querySelector('svg'), { loop: clip } = await clips();
  const title = figure.querySelector('.asks'), value = figure.querySelector('.value'), why = figure.querySelector('.why'), nextButton = figure.querySelector('[data-do=next]');
  add(svg, 'circle', { class: 'track', cx: X, cy: Y, r: R });
  ground(svg, Y + 92, X - 72, X + 72);
  const robot = fromSide(svg, Y + 92, 0.86);
  const dot = add(svg, 'circle', { class: 'dot', r: 9 });
  const stations = STATIONS.map((name, i) => {
    const [cx, cy] = spot(i / 5), one = add(svg, 'g', { class: 'station', transform: `translate(${cx} ${cy})` });
    add(one, 'rect', { x: -46, y: -19, width: 92, height: 38, rx: 19 });
    add(one, 'text', { y: 6 }, name);
    one.addEventListener('click', () => { laps = Math.floor(laps) + i / 5 + 0.02; hold = true; draw(); });
    return one;
  });
  const rounds = Math.floor((clip.end - 0.001) / STEP);
  let laps = 0, hold = false, shown = '';
  const draw = () => {
    const lap = Math.floor(laps) % rounds, part = laps % 1, at = Math.floor(part * 5), here = lap * STEP;
    const now = clip.at(here), next = clip.at(here + STEP), rate = (next.pitch - clip.at(Math.max(0, here - STEP)).pitch) / (here ? 2 * STEP : STEP);
    // The dot waits at each station; the robot goes on to the next reading while the last one does its work.
    const inside = part * 5 - at, moved = at + clamp((inside - 0.72) / 0.28, 0, 1), goes = at === 4 ? clamp(inside / 0.72, 0, 1) : 0, pose = clip.at(here + STEP * goes);
    const [cx, cy] = spot(moved / 5);
    set(dot, { cx, cy });
    robot.pose({ x: X + pose.place[0] * 700, lean: pose.pitch * LARGER, turns: pose.place[0] * 700 / (2 * Math.PI * 33 * 0.86) });
    const key = `${lap} ${at}`;
    if (key === shown) return;
    shown = key;
    stations.forEach((one, i) => one.classList.toggle('on', i === at));
    [title.textContent, value.textContent, why.textContent] = words(now, next, rate)[at];
  };
  nextButton.addEventListener('click', () => { laps = (Math.floor(laps * 5 + 1e-6) + 1) / 5 + 0.002; hold = true; draw(); });
  figure.addEventListener('motion', () => { hold = false; });
  draw();
  return { step(passed) { if (!motion.on || hold) return; laps += passed / LAP; draw(); }, get laps() { return laps; }, set laps(value) { laps = value; draw(); } };
};
