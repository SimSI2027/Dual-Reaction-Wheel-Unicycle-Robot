// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// The one line, u = u_ref - K (x_hat - x_ref): its symbols one by one, the sum with numbers, and the strength K to try out.
import { DEG, add, arrow, clamp, fromSide, ground, number, set } from './draw.js';

const FULL = 7200, FLOOR = 292, X = 190;
/** What each symbol is called, what it means, where it is on the robot. */
export const SYMBOLS = {
  u: ['What the motors are told', 'The answer: how hard to push, and which way.', 'On the robot: the drive wheel under the body. Two more wheels do the same sideways.'],
  uref: ['What the plan needs anyway', 'To drive off you must push, even if nothing goes wrong. Standing still, it is zero.', 'On the robot: the order it was given. Stand, drive, turn.'],
  minus: ['Push against the error', 'It leans forward? Push it back. Without the minus, the robot would help itself to fall.', 'On the robot: to push the body back, the wheel rolls forward, under it.'],
  K: ['How strongly to answer', 'A little too far off: a little push. Far off: a big one. K says how big.', 'On the robot: 930 steps of power for each degree of lean, of 7,200 it has. Worked out from its weight and its size.'],
  xhat: ['The best guess of what is happening', 'The little hat means “estimated”. Sensors are late and they rattle, so the robot keeps a best guess.', 'On the robot: how far the body leans, how fast it tips, how fast it rolls.'],
  diff: ['How far off it is', 'What is, less what should be. If nothing is off, nothing extra is done.', 'On the robot: the angle between the body and the broken line.'],
  xref: ['What should be happening', 'Standing: upright and still. In a curve: leaning in, by just the right amount.', 'On the robot: the broken line.'],
};

/** The picture both use: the robot, where it should be, the angle between, the push. */
const picture = svg => {
  ground(svg, FLOOR, 20, 360);
  const should = add(svg, 'line', { class: 'should part-xref', x1: X, x2: X, y1: FLOOR, y2: FLOOR - 232 });
  const robot = fromSide(svg, FLOOR, 1.12);
  const wedge = add(svg, 'path', { class: 'wedge part-diff' });
  const push = arrow(svg, 'pitch part-u', 6), back = arrow(svg, 'ink part-minus', 4);
  const draw = (x, lean, drawn, command, turns) => {
    robot.pose({ x, lean: drawn, turns });
    set(should, { x1: x, x2: x });
    const r = 214, a = drawn * DEG;
    set(wedge, { d: `M${x} ${FLOOR}L${x} ${FLOOR - r}A${r} ${r} 0 0 ${drawn > 0 ? 1 : 0} ${x + r * Math.sin(a)} ${FLOOR - r * Math.cos(a)}Z` });
    const long = clamp(-command / FULL * 260, -130, 130);                       // minus: the wheel drives forward, to the right
    push.to(x, FLOOR + 22, x + long, FLOOR + 22);
    const top = [x + 190 * Math.sin(a), FLOOR - 190 * Math.cos(a)], tip = clamp(command / FULL * 200, -90, 90);
    back.to(top[0] - Math.sign(tip) * 14, top[1], top[0] - Math.sign(tip) * 14 + tip, top[1]);
  };
  return { draw, robot };
};

export const formula = (figure, motion, gain) => {
  const svg = figure.querySelector('svg'), { draw } = picture(svg), slider = figure.querySelector('input'), names = Object.keys(SYMBOLS);
  const [title, means, where] = ['.asks', '.means', '.where'].map(one => figure.querySelector(one));
  const sum = figure.querySelector('.sum'), says = figure.querySelector('.says'), buttons = [...figure.querySelectorAll('[data-symbol]')];
  let waited = 0, touched = false;
  const show = name => {
    figure.dataset.on = name;
    buttons.forEach(one => one.setAttribute('aria-pressed', String(one.dataset.symbol === name)));
    [title.textContent, means.textContent, where.textContent] = SYMBOLS[name];
  };
  const reckon = () => {
    const lean = Number(slider.value), command = -Math.round(gain * lean);
    figure.querySelector('output').textContent = lean ? `${number(Math.abs(lean), 1)}° ${lean > 0 ? 'forward' : 'back'}` : 'upright';
    sum.textContent = `u = 0 − ${number(gain)} × (${number(lean, 1)} − 0) = ${number(command)}`;
    says.textContent = command ? `So the wheel drives ${command < 0 ? 'forward' : 'back'}, under the body, with ${number(Math.min(100, Math.abs(command) / FULL * 100))} % of its power.` : 'Nothing is off, so there is nothing to correct.';
    draw(X, lean, lean * 4, command, 0);
  };
  for (const one of buttons) for (const kind of ['click', 'focus', 'pointerenter']) one.addEventListener(kind, () => { touched = true; show(one.dataset.symbol); });
  slider.addEventListener('input', reckon);
  show('u');
  reckon();
  return { step(passed) {
    if (!motion.on || touched) return;
    waited += passed;
    if (waited > 4) { waited = 0; show(names[(names.indexOf(figure.dataset.on) + 1) % names.length]); }
  } };
};

/**
 * The robot front to back in a few lines, with its own numbers (algorithm/params.json): it falls with w2, a wheel that speeds up forward tips it back, the drive is slow, and what
 * it knows is 20 ms old. Strength 1 is the robot's own answer. No friction and no observer: a toy that fails as the robot would, not the robot's program.
 */
export class Toy {
  constructor(numbers) { this.p = numbers; this.start(); }
  start() { Object.assign(this, { lean: 1.5, rate: 0, v: 0, x: 0, command: 0, seen: [], time: 0, swing: 0, fell: false }); }
  step(strength) {
    const { p } = this, h = 0.005;
    this.seen.push([this.lean, this.rate, this.v, this.x]);
    const [lean, rate, v, x] = this.seen[Math.max(0, this.seen.length - 5)];
    if (this.seen.length > 8) this.seen.shift();
    this.command = clamp(strength * (p.lean * lean + p.rate * rate + p.speed * v) + 0.12 * strength * x, -6000, 6000);
    const faster = (p.kv * this.command - this.v) / p.tau;
    this.rate += (p.w2 * Math.sin(this.lean * DEG) / DEG + p.c * faster) * h;
    this.v += faster * h;
    this.x += this.v;
    this.lean += this.rate * h;
    this.time += h;
    this.swing += (Math.abs(faster) - this.swing) * h / 0.6;       // how hard the wheel jerks, over the last half second or so
    this.fell = Math.abs(this.lean) > 60;
  }
}

export const strength = (figure, motion, numbers) => {
  const svg = figure.querySelector('svg'), { draw } = picture(svg), slider = figure.querySelector('input'), says = figure.querySelector('.says'), toy = new Toy(numbers);
  const buttons = [...figure.querySelectorAll('[data-strength]')];
  let owed = 0, down = 0, touched = false;
  const value = () => 2 ** Number(slider.value);
  const say = text => { if (says.textContent !== text) says.textContent = text; };
  const chosen = () => {
    figure.querySelector('output').textContent = `${number(value(), 2)} times the robot’s own`;
    buttons.forEach(one => one.setAttribute('aria-pressed', String(Math.abs(Number(one.dataset.strength) - Number(slider.value)) < 0.01)));
  };
  const begin = () => { toy.start(); down = 0; };
  slider.addEventListener('input', () => { touched = true; chosen(); if (toy.fell) begin(); });
  buttons.forEach(one => one.addEventListener('click', () => { touched = true; slider.value = one.dataset.strength; chosen(); begin(); }));
  figure.querySelector('[data-do=push]').addEventListener('click', () => { touched = true; if (!toy.fell) toy.rate += 18; });
  chosen();
  const show = () => {
    const x = X + clamp(toy.x * 6.65e-5 * 600, -130, 130), lean = clamp(toy.lean, -62, 62), drawn = Math.sign(lean) * (Math.abs(lean) < 10 ? 4 * Math.abs(lean) : Math.max(40, Math.abs(lean)));
    draw(x, lean, drawn, -toy.command, toy.x / 3117);
  };
  show();
  return { toy, step(passed) {
    if (!motion.on && !touched) { say('Choose a strength, or push it.'); return; }
    if (toy.fell) { down += passed; say('Too weak. It fell.'); if (down > 1.6) begin(); show(); return; }
    for (owed = Math.min(0.1, owed + passed); owed >= 0.005 && !toy.fell; owed -= 0.005) toy.step(value());
    say(toy.time < 1.2 && !toy.fell ? 'It starts a little off.' : toy.swing > 60 ? 'Too strong. It never stops shaking.' : Math.abs(toy.lean) > 2.5 ? 'It catches itself.' : 'It stands.');
    show();
  } };
};
