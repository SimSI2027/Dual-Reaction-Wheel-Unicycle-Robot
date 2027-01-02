// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// "Algorithms for Everyone": each screen has one picture that moves and can be touched. Each draws only while it is seen.
import { whileSeen } from '../pictured.js';
import { replay } from '../flown.js';
import { broom } from './broom.js';
import { loop } from './loop.js';
import { formula, strength } from './formula.js';
import { curve } from './curve.js';
import { observer } from './observer.js';

const $ = id => document.getElementById(id);
const quiet = matchMedia('(prefers-reduced-motion: reduce)');
const motion = { on: !quiet.matches };
const figures = {};

const says = () => {
  $('motion').textContent = motion.on ? 'Pause all movement' : 'Let it move';
  document.documentElement.dataset.motion = motion.on ? 'on' : 'off';
};
$('motion').addEventListener('click', () => {
  motion.on = !motion.on;
  says();
  for (const one of document.querySelectorAll('figure')) one.dispatchEvent(new Event('motion'));
  if (figures.flown) { const button = document.querySelector('#flown [data-play]'); if ((button.textContent === 'Pause') !== motion.on) button.click(); }
});
says();

const start = (name, figure) => { figures[name] = figure; whileSeen($(name), passed => figure.step(passed)); };
/** One picture that fails takes none of the others with it, and the words stand without any. */
const careful = async (name, make) => {
  try { await make(); } catch (error) {
    $(name).classList.add('failed');
    console.error(`${name}: ${error.message}`);
  }
};

start('broom', broom($('broom'), motion));
start('curve', curve($('curve'), motion));
start('observer', observer($('observer'), motion));
await Promise.all([
  careful('loop', async () => start('loop', await loop($('loop'), motion))),
  careful('formula', async () => {
    const answer = await fetch('../algorithm/robot.json');
    if (!answer.ok) throw new Error(`robot.json: ${answer.status}`);
    const { params, gains } = await answer.json(), [w2, c, , , kv, tau] = params, [lean, rate, speed] = gains.pitch.map(k => -k);
    start('formula', formula($('formula'), motion, Math.round(lean)));
    start('strength', strength($('strength'), motion, { w2, c, kv, tau, lean, rate, speed }));
  }),
  careful('flown', async () => { figures.flown = await replay($('flown'), { model: '../robot.glb', still: !motion.on }); }),
]);
window.figures = figures;                    // for look.mjs and moving.mjs, and for whoever opens the console
window.motion = motion;
document.documentElement.dataset.ready = 'yes';
