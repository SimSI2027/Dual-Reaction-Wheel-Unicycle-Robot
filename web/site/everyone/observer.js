// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// The observer: a wind that no sensor shows, found from what the body does and should not do. A model of a few lines; the robot's own observer finds a weight on its side this way.
import { add, arrow, fromBehind, ground, set } from './draw.js';

const W2 = 60.4, H = 0.005;                        // 1/s²: how fast the robot falls sideways (algorithm/params.json, w2r)
const FIRST = 1.1;                                 // how fast the guess follows what it missed
export class Wind {
  constructor() { Object.assign(this, { wind: 0, lean: 0, rate: 0, guess: 0, seenLean: 0, seenRate: 0, missed: 0 }); }
  /** wind and guess: the degrees of lean that would stand against it, plus = from the left. */
  step() {
    const push = W2 * (this.seenLean - this.guess) + 110 * (this.seenLean - this.guess) + 21 * this.seenRate;         // it holds the lean that it believes stands against the wind
    this.rate += (W2 * (this.lean - this.wind) - push) * H;
    this.lean += this.rate * H;
    // What the robot expected to happen with the wind it believes in; what it missed by is the news.
    this.seenRate += (W2 * (this.seenLean - this.guess) - push) * H;
    this.seenLean += this.seenRate * H;
    this.missed = this.lean - this.seenLean;
    this.seenLean += 30 * H * this.missed;
    this.seenRate += 300 * H * this.missed;
    this.guess -= FIRST * 300 / W2 * H * this.missed;
  }
}

export const observer = (figure, motion) => {
  const svg = figure.querySelector('svg'), slider = figure.querySelector('input'), says = figure.querySelector('.says'), model = new Wind();
  const FLOOR = 232, X = 210, WIDE = 380, LEFT = 20, SECONDS = 8, MIDDLE = 318, TALL = 40, MOST = 4;
  ground(svg, FLOOR, 90, 330);
  const robot = fromBehind(svg, FLOOR, 0.98), gusts = [0, 1, 2].map(() => arrow(svg, 'ghost', 4));
  add(svg, 'line', { class: 'axis', x1: LEFT, x2: LEFT + WIDE, y1: MIDDLE, y2: MIDDLE });
  const truth = add(svg, 'path', { class: 'truth' }), guess = add(svg, 'path', { class: 'guess' }), dot = add(svg, 'circle', { class: 'guess-dot', r: 6 });
  let owed = 0, time = 0, calm = 3.5, touched = false, rows = [[0, 0, 0]];
  const draw = () => {
    robot.pose({ x: X, lean: model.lean * 4 });
    const { wind } = model;
    gusts.forEach((gust, i) => {
      const y = 70 + i * 46, from = wind > 0 ? 34 + ((time * 50 + i * 17) % 26) : 386 - ((time * 50 + i * 17) % 26);
      gust.to(from, y, from + wind * 22, y);
    });
    const Xof = t => LEFT + WIDE * (1 - (time - t) / SECONDS), Y = v => MIDDLE - v / MOST * TALL;
    const line = k => `M${rows.map(r => `${Xof(r[0]).toFixed(1)} ${Y(r[k]).toFixed(1)}`).join('L')}`;
    set(truth, { d: line(1) });
    set(guess, { d: line(2) });
    set(dot, { cx: Xof(time), cy: Y(model.guess) });
  };
  const blow = value => { model.wind = value; calm = 0; figure.querySelector('output').textContent = value ? `from the ${value > 0 ? 'left' : 'right'}, ${Math.abs(value) > 2 ? 'strong' : 'light'}` : 'none'; };
  slider.addEventListener('input', () => { touched = true; blow(Number(slider.value)); });
  blow(0);
  draw();
  return { model, step(passed) {
    if (!motion.on && !touched) { says.textContent = 'Let the wind blow.'; return; }
    if (!touched && (calm += passed) > 5) { const to = model.wind > 0 ? -3 : 3; slider.value = to; blow(to); }
    for (owed = Math.min(0.1, owed + passed); owed >= H; owed -= H) {
      model.step();
      time += H;
      if (time - rows.at(-1)[0] >= 0.04) { rows.push([time, model.wind, model.guess]); if (rows[0][0] < time - SECONDS) rows.shift(); }
    }
    const off = Math.abs(model.wind - model.guess);
    says.textContent = off > 0.8 ? 'It tips, and it should not. Something is pushing. The guess moves.' : Math.abs(model.wind) > 0.2 ? `Found: a push from the ${model.wind > 0 ? 'left' : 'right'}. It leans against it, like you would.` : 'Nothing pushes. The guess says so too.';
    draw();
  } };
};
