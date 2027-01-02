// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// The problem: a broom on a hand, and the robot beside it doing the same with its wheel. A real broom of 1.3 m, at half its speed so that a hand can follow.
import { DEG, add, clamp, fromSide, ground, number, set } from './draw.js';

const FLOOR = 300, TALL = 190, W2 = 3 * 9.81 / (2 * 1.3);      // 1/s²: how fast a stick of 1.3 m falls
const PER_M = TALL / 1.3;                                      // units of the picture for a metre
const SLOW = 0.5, WIDE = 62;                                   // the hand goes this far to either side

export const broom = (figure, motion) => {
  const svg = figure.querySelector('svg'), hand = figure.querySelector('input'), says = figure.querySelector('.says'), stand = figure.querySelector('[data-do=stand]'), letGo = figure.querySelector('[data-do=let]');
  ground(svg, FLOOR, 212, 392);
  const palm = add(svg, 'g', { class: 'hand' });
  add(palm, 'path', { d: 'M-30 2 C-30 -5 -24 -7 -18 -6 L20 -6 C30 -6 32 2 26 7 C16 15 8 18 4 20 L4 44 L-16 44 L-16 22 C-26 18 -30 10 -30 2 Z' });
  const stick = add(svg, 'g');
  add(stick, 'rect', { class: 'stick', x: -3, y: -TALL + 30, width: 6, height: TALL - 30, rx: 3 });
  add(stick, 'path', { class: 'brush', d: `M-24 ${-TALL + 32} L24 ${-TALL + 32} L30 ${-TALL - 6} L-30 ${-TALL - 6} Z` });
  const robot = fromSide(svg, FLOOR, 0.86);
  add(svg, 'text', { x: 100, y: 352, class: 'name' }, 'A broom on your hand');
  add(svg, 'text', { x: 302, y: 352, class: 'name' }, 'The robot on its wheel');
  let mode = 'shown', lean = 4, rate = 0, at = 0, speed = 0, down = 0, kept = 0, best = 0, time = 0;
  const say = text => { if (says.textContent !== text) says.textContent = text; };
  const again = to => { Object.assign(figure.dataset, { mode: to }); mode = to; lean = to === 'yours' ? 2 : 4; rate = 0; speed = 0; down = 0; kept = 0; };
  const draw = () => {
    const x = 100 + at;
    set(palm, { transform: `translate(${x} ${FLOOR - 26})` });
    set(stick, { transform: `translate(${x} ${FLOOR - 32}) rotate(${lean})` });
    robot.pose({ x: 302 + at * 0.55, lean, turns: at * 0.55 / (2 * Math.PI * 33 * 0.86) });
  };
  const fall = (h, pulled) => {
    rate += (W2 * Math.sin(lean * DEG) - 1.5 * pulled / PER_M / 1.3 * Math.cos(lean * DEG)) / DEG * h;      // the hand pulls its foot away: the stick tips the other way
    lean = clamp(lean + rate * h, -84, 84);
    if (Math.abs(lean) >= 84) rate = 0;
  };
  hand.addEventListener('input', () => { if (mode !== 'yours') { again('yours'); hand.dataset.was = at; } });
  letGo.addEventListener('click', () => { mode = 'let'; speed = 0; down = 0; if (Math.abs(lean) < 1.5) lean = 1.5; say('Nobody moves the hand. It falls.'); });
  stand.addEventListener('click', () => { again('shown'); });
  draw();
  return {
    step(passed) {
      if (mode === 'shown' && !motion.on) { say('Move your hand, or let go.'); draw(); return; }
      time += passed;
      for (let left = passed * SLOW; left > 0; left -= 0.005) {
        const h = Math.min(left, 0.005);
        if (down) { down += h; continue; }
        let pulled = 0;
        if (mode === 'shown') {                                // what a practised hand does: move under the lean, and drift back to the middle
          if (Math.random() < 0.004) rate += (Math.random() - 0.5) * 40;
          pulled = clamp(62 * lean + 20 * rate + 2.2 * at + 3.4 * speed, -1800, 1800);
        } else if (mode === 'yours') pulled = 130 * (hand.value * WIDE / 100 - at) - 21 * speed;
        speed += pulled * h;
        at += speed * h;
        if (Math.abs(at) > WIDE + 8) { at = clamp(at, -WIDE - 8, WIDE + 8); speed = 0; }
        if (mode === 'let') pulled = 0;
        fall(h, pulled);
        if (mode === 'yours' && Math.abs(lean) < 84) kept += h / SLOW;
        if (Math.abs(lean) >= 84) down = h;
      }
      if (mode === 'shown' && !down) { hand.value = at / WIDE * 100; say('The hand moves under it. It stands.'); }
      if (mode === 'yours' && !down) say(`You hold it: ${number(kept, 1)} s.`);
      if (down) {
        best = Math.max(best, kept);
        say(mode === 'yours' ? `It fell after ${number(kept, 1)} s. Your best: ${number(best, 1)} s.` : 'It fell. Nothing moved under it.');
        if (down > 1.1) again(mode === 'yours' ? 'yours' : 'shown');
      }
      draw();
    },
  };
};
