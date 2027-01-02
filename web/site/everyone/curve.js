// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// The curve: tan(phi) = v^2 / (g R). The robot, or a motorcycle, from behind and from above; the two pushes on it meet along the leaning body.
import { DEG, add, arrow, clamp, fromBehind, ground, motorcycle, number, set } from './draw.js';

export const G = 9.81;
/** The lean a curve needs, in degrees. speed in m/s, radius in m. */
export const leanOf = (speed, radius) => Math.atan(speed * speed / (G * radius)) / DEG;
export const SYMBOLS = {
  phi: ['The lean', 'How far to lean into the curve. “tan” only turns an angle into a slope.'],
  v: ['The speed', 'It counts twice, v times v. That is why speed matters so much.'],
  g: ['Gravity', 'What pulls everything down. The same for the robot, for a motorcycle and for you.'],
  R: ['The size of the curve', 'From its middle to the wheel. A tighter curve needs more lean.'],
};
const RIDES = {
  robot: { speed: [0.1, 0.6, 0.01, 0.5], radius: [15, 100, 1, 25], unit: [1, 0.01], says: [v => `${number(v, 2)} m/s`, r => `${number(r)} cm`], twice: 0.25 },
  motorcycle: { speed: [10, 90, 1, 50], radius: [20, 120, 1, 40], unit: [1 / 3.6, 1], says: [v => `${number(v)} km/h`, r => `${number(r)} m`], twice: 25 },
};

export const curve = (figure, motion) => {
  const svg = figure.querySelector('svg'), one = name => figure.querySelector(name), speed = one('[name=speed]'), radius = one('[name=radius]');
  const FLOOR = 300, X = 150, TOP = [340, 196];
  ground(svg, FLOOR, 30, 262);
  add(svg, 'line', { class: 'should', x1: X, x2: X, y1: FLOOR, y2: FLOOR - 220 });
  const robot = fromBehind(svg, FLOOR, 1.08), bike = motorcycle(svg, FLOOR, 1.08);
  const meet = arrow(svg, 'roll', 7), weight = arrow(svg, 'ink part-g', 4), push = arrow(svg, 'yaw part-v', 4);
  const angle = add(svg, 'path', { class: 'angle part-phi' });
  add(svg, 'text', { class: 'name', x: X, y: 334 }, 'From behind');
  const pulls = add(svg, 'text', { class: 'name force' }, 'weight'), pushes = add(svg, 'text', { class: 'name force out' }, 'push');
  const ring = add(svg, 'circle', { class: 'ring', cx: TOP[0], cy: TOP[1] }), spoke = add(svg, 'line', { class: 'radius part-R', x1: TOP[0], y1: TOP[1] }), rider = add(svg, 'g', { class: 'rider-above' });
  add(rider, 'rect', { x: -5, y: -13, width: 10, height: 26, rx: 4 });
  add(rider, 'path', { d: 'M-5 -13 L0 -20 L5 -13 Z' });
  const above = add(svg, 'text', { class: 'name', x: TOP[0], y: 334 }, 'From above');
  let ride = 'motorcycle', around = 0, shown = 0, touched = false;
  const buttons = [...figure.querySelectorAll('[data-symbol]')];
  const show = name => {
    figure.dataset.on = name;
    buttons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.symbol === name)));
    [one('.asks').textContent, one('.means').textContent] = SYMBOLS[name];
  };
  const now = () => { const { unit } = RIDES[ride]; return [Number(speed.value) * unit[0], Number(radius.value) * unit[1]]; };
  const draw = lean => {
    (ride === 'robot' ? robot : bike).pose({ x: X, lean });
    const a = lean * DEG, high = 105, down = high * Math.cos(a) - 1, x = X - high * Math.sin(a), y = FLOOR - high * Math.cos(a), out = down * Math.tan(a);   // the two meet where the wheel stands
    weight.to(x, y, x, y + down);
    push.to(x, y, x + out, y);
    meet.to(x, y, x + out, y + down);
    set(pulls, { x: x - 44, y: y + down - 12 });
    set(pushes, { x: Math.max(x + out, X) + 62, y: y + 5 });
    const r = 205;
    set(angle, { d: lean > 0.4 ? `M${X} ${FLOOR - r}A${r} ${r} 0 0 0 ${X - r * Math.sin(a)} ${FLOOR - r * Math.cos(a)}` : '' });
    const share = (radius.value - radius.min) / (radius.max - radius.min), size = 32 + 34 * share, [cx, cy] = [TOP[0] + size * Math.cos(around), TOP[1] - size * Math.sin(around)];
    set(ring, { r: size });
    set(spoke, { x2: cx, y2: cy });
    set(rider, { transform: `translate(${cx} ${cy}) rotate(${-around / DEG})` });
    above.setAttribute('y', 334);
  };
  const say = () => {
    const [v, R] = now(), lean = leanOf(v, R), { says } = RIDES[ride];
    one('[data-of=speed]').textContent = says[0](Number(speed.value));
    one('[data-of=radius]').textContent = says[1](Number(radius.value));
    one('.value').textContent = `${number(lean, 1)}°`;
    one('.sum').textContent = `${number(v, 2)} × ${number(v, 2)} ÷ (${number(G, 2)} × ${number(R, 2)}) = ${number(v * v / (G * R), 3)}`;
    one('.says').textContent = lean > 45 ? 'That is more than a tyre can hold on a road.' : ride === 'robot' ? 'The same line, for the robot.' : 'Lean less and it tips outward. Lean more and it falls in.';
  };
  const choose = to => {
    ride = to;
    for (const [input, [min, max, step, value]] of [[speed, RIDES[to].speed], [radius, RIDES[to].radius]]) Object.assign(input, { min, max, step, value });
    robot.node.style.display = to === 'robot' ? '' : 'none';
    bike.node.style.display = to === 'motorcycle' ? '' : 'none';
    figure.querySelectorAll('[data-ride]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.ride === to)));
    say();
  };
  for (const input of [speed, radius]) input.addEventListener('input', () => { touched = true; say(); });
  for (const b of buttons) for (const kind of ['click', 'focus', 'pointerenter']) b.addEventListener(kind, () => show(b.dataset.symbol));
  figure.querySelectorAll('[data-ride]').forEach(b => b.addEventListener('click', () => choose(b.dataset.ride)));
  one('[data-do=twice]').addEventListener('click', () => {
    const { twice } = RIDES[ride], [v, R] = [twice * RIDES[ride].unit[0], now()[1]], before = leanOf(v, R);
    speed.value = 2 * twice;
    touched = true;
    say();
    one('.says').textContent = `From ${RIDES[ride].says[0](twice)} to ${RIDES[ride].says[0](2 * twice)}: from ${number(before, 1)}° to ${number(leanOf(2 * v, R), 1)}°. Twice as fast, about four times the lean.`;
  });
  show('phi');
  choose('motorcycle');
  shown = leanOf(...now());
  draw(shown);
  return { step(passed) {
    const [v, R] = now(), lean = leanOf(v, R);
    shown += (lean - shown) * Math.min(1, passed * 7);
    if (motion.on) around += clamp(v / R, 0.2, 3) * passed;
    draw(motion.on || touched ? shown : lean);
  } };
};
