// Copyright (c) 2026 ED. MIT licence, see LICENSE.
import { Scene, drawn, rolled } from '../scene.js';
import { COUNTS, UNIT } from '../robot.js';
import * as THREE from '../three/three.module.js';
import { STEP, SETS, load } from './bench.js';
import { Lanes } from './lanes.js';

const $ = id => document.getElementById(id);
const DEG = Math.PI / 180, MOST_LEAN = 11;                  // deg: what the firmware asks of a curve at most (firmware/core/control.c, ARC_LEAN_MOST)
const number = (value, digits = 0) => value.toFixed(digits).replace('-', '−');
const as = lean => lean;

/** Draws only while it is on the screen. */
/** A browser without WebGL (switched off, an old graphics card, a remote desktop): the robot is drawn flat, as two sticks on a wheel, with its lean sideways
    and front to back as the firmware has them. The pushes, the plots, the numbers and the curve's equation never needed the 3D picture. */
const WITHOUT = 'No WebGL in this browser: the robot is drawn flat, with its lean sideways and front to back. Everything else works.';
class Flat {
  constructor(canvas) {
    Object.assign(this, { canvas, context: canvas.getContext('2d'), drawn: as, lean: [0, 0], scene: Object.assign(new THREE.Group(), { fog: {} }),
      camera: new THREE.PerspectiveCamera(), controls: { target: new THREE.Vector3() } });
    canvas.setAttribute('aria-label', 'The simulated robot, drawn flat: its lean sideways and front to back.');
    canvas.closest('.picture').querySelector('.hint').textContent = WITHOUT;
  }

  async load() {}

  show({ lean }) { this.lean = lean; }

  render() {
    const { canvas, context: c } = this, box = canvas.getBoundingClientRect(), dots = devicePixelRatio || 1;
    if (!box.width) return;
    if (canvas.width !== Math.round(box.width * dots) || canvas.height !== Math.round(box.height * dots)) Object.assign(canvas, { width: Math.round(box.width * dots), height: Math.round(box.height * dots) });
    c.setTransform(dots, 0, 0, dots, 0, 0);
    c.clearRect(0, 0, box.width, box.height);
    c.strokeStyle = c.fillStyle = getComputedStyle(canvas).color;
    Object.assign(c, { lineWidth: 3, lineCap: 'round', font: '14px system-ui, sans-serif', textAlign: 'center' });
    [['Sideways', this.lean[0], 0.28], ['Front to back', this.lean[1], 0.72]].forEach(([name, lean, at]) => {
      const x = box.width * at, floor = box.height * 0.74, wheel = box.height * 0.07, tall = box.height * 0.42, angle = this.drawn(lean) * DEG;
      c.beginPath(); c.moveTo(x - 4 * wheel, floor); c.lineTo(x + 4 * wheel, floor); c.stroke();                                   // the floor
      c.beginPath(); c.arc(x, floor - wheel, wheel, 0, 2 * Math.PI); c.stroke();                                                     // the wheel it stands on
      c.beginPath(); c.moveTo(x, floor - wheel); c.lineTo(x + tall * Math.sin(angle), floor - wheel - tall * Math.cos(angle)); c.stroke();   // the body
      c.fillText(`${name}: ${lean.toFixed(1)}°`, x, floor + 24);
    });
  }
}
const pictured = canvas => {
  try {
    if (document.createElement('canvas').getContext('webgl2')) return new Scene(canvas);
  } catch { /* a context that is there and then fails: the same answer */ }
  return new Flat(canvas);
};

const whileSeen = (element, draw) => {
  let seen = false, last = 0;
  const frame = now => {
    if (!seen) return;
    draw(Math.min(0.1, (now - last) / 1000));
    last = now;
    requestAnimationFrame(frame);
  };
  new IntersectionObserver(([entry]) => {
    const was = seen;
    seen = entry.isIntersecting;
    if (seen && !was) { last = performance.now(); requestAnimationFrame(frame); }
  }).observe(element);
};

const get = async name => { const answer = await fetch(name); if (!answer.ok) throw new Error(`${name}: ${answer.status}`); return answer; };
const numbers = await (await get('robot.json')).json();

// ---- push it ----------------------------------------------------------------------------------------------------------------------------------------------
const pushed = async () => {
  const bench = await load(await (await get('robot.wasm')).arrayBuffer(), numbers);
  const scene = pictured($('robot')), lanes = new Lanes($('lines'));
  await scene.load('../robot.glb');
  let stood = [0, 0], owed = 0, down = 0, turns = [0, 0, 0], before = [0, 0, 0], place = [0, 0], weight = false, seed = 1, falls = 0, gone = 0;
  const size = () => Number($('size').value);
  const says = text => { if ($('status').textContent !== text) $('status').textContent = text; };
  const who = () => { const text = `Simulated, ${numbers.firmware}: ${$('law').value === 'old' ? 'the old law' : bench.law ? 'the algorithm has it' : 'the guard gave it to the old law'}`; if ($('who').textContent !== text) $('who').textContent = text; };
  const begin = () => {
    bench.stand(SETS[$('law').value], seed++);
    stood = [bench.look().balance, bench.look().balanceSeen];
    weight = false;
    $('weight').setAttribute('aria-pressed', 'false');
    turns = [0, 0, 0]; before = [0, 0, 0]; place = [0, 0]; down = 0;
    lanes.clear($('law').value !== 'old');
    gone = 0;
    who();
    says('It stands. Push it.');
  };
  $('size').addEventListener('input', () => { $('size-says').textContent = `${size()} °/s`; });
  $('size').dispatchEvent(new Event('input'));
  $('law').addEventListener('change', begin);
  $('larger').addEventListener('change', () => { scene.drawn = $('larger').checked ? drawn : as; });
  for (const button of document.querySelectorAll('[data-push]')) button.addEventListener('click', () => {
    if (bench.over) return;
    const [roll, pitch] = button.dataset.push.split(',').map(Number);
    bench.push(roll * size(), pitch * size());
    lanes.mark(bench.seconds);
    says(`Pushed at ${size()}° a second.`);
  });
  $('weight').addEventListener('click', () => {
    if (bench.over) return;
    weight = !weight;
    bench.weight(weight ? -1 : 1);
    $('weight').setAttribute('aria-pressed', String(weight));
    says(weight ? 'The balance point moved by 1° to the right. The observer looks for it.' : 'The weight is off. The balance point is back.');
  });
  const step = () => {
    before = [...turns];
    bench.step();
    const now = bench.look();
    if (!now.law && $('law').value !== 'old' && !gone) { gone = bench.seconds; says('The guard gave the robot to the old law: the shaded part of the plots.'); }
    if (now.law && gone) { gone = 0; says('The algorithm has it again.'); }
    turns = [turns[0] + now.a * UNIT / COUNTS.a, turns[1] + now.b * UNIT / COUNTS.b, turns[2] + now.drive / COUNTS.drive];
    const [x, z] = rolled(turns[2] - before[2], now.heading);
    place = [place[0] + x, place[1] + z];
    lanes.add(bench.seconds, { ...now, moved: now.balance - stood[0], movedSeen: now.balanceSeen - stood[1] });
  };
  begin();
  bench.run(1);
  document.documentElement.dataset.ready = 'yes';
  window.bench = bench;                                      // for look.mjs, and for whoever opens the console
  whileSeen($('push'), passed => {
    const pace = Number($('pace').value), first = [...turns];
    if (bench.over) {
      down += passed;
      if (down === passed) { falls++; says('It fell: the motors are off. It stands again in a moment.'); }
      if (down > 1.6) begin();
    } else {
      owed = Math.min(owed + passed * pace, 0.1);
      while (owed >= STEP && !bench.over) { step(); owed -= STEP; }
    }
    const now = bench.look();
    scene.show({ lean: [now.roll, now.pitch], heading: now.heading, turns, before: first, place });
    scene.render();
    lanes.draw();
    if (!bench.over) who();
  });
};

// ---- lean into a curve ----------------------------------------------------------------------------------------------------------------------------------------
const curved = async () => {
  const { turn, g, wheel } = numbers, best = Math.sqrt(g * wheel);
  let side = 1, rolls = !matchMedia('(prefers-reduced-motion: reduce)').matches, heading = 0, place = [0, 0], turns = 0;
  const v = () => Number($('speed').value), R = () => Number($('radius').value) / 100;
  const lean = (speed = v(), radius = R()) => Math.atan(speed * speed / (g * radius)) / DEG;
  const scene = pictured($('ring'));
  scene.drawn = as;
  const ring = new THREE.Group();
  scene.scene.add(ring);
  scene.camera.position.sub(scene.controls.target).multiplyScalar(1.75).add(scene.controls.target);
  const far = () => { Object.assign(scene.scene.fog, { near: 1.4, far: 3.2 }); };
  const draw = () => {
    ring.clear();
    const colour = new THREE.Color(getComputedStyle(document.documentElement).getPropertyValue('--yaw').trim());
    const band = new THREE.Mesh(new THREE.RingGeometry(R() - 0.004, R() + 0.004, 160), new THREE.MeshBasicMaterial({ color: colour, side: THREE.DoubleSide }));
    band.rotation.x = -Math.PI / 2;
    band.position.y = 0.0015;
    ring.add(band);
    far();
  };
  const chart = () => {
    const X = speed => 40 + speed / 0.6 * 300, most = Math.max(4, Math.ceil(lean(0.6) / 4) * 4), Y = degrees => 150 - degrees / most * 130, own = wheel / R() / DEG;
    const line = Array.from({ length: 61 }, (_, i) => `${X(i / 100).toFixed(1)} ${Y(lean(i / 100)).toFixed(1)}`).join('L');
    const words = [0, 0.2, 0.4, 0.6].map(s => `<text x="${X(s)}" y="168" text-anchor="middle">${s}</text>`).join('');
    const rows = [0, most / 2, most].map(d => `<line class="axis" x1="40" x2="340" y1="${Y(d)}" y2="${Y(d)}"/><text x="34" y="${Y(d) + 4}" text-anchor="end">${d}°</text>`).join('');
    const dashed = own <= most ? `<line class="rolls" x1="40" x2="340" y1="${Y(own)}" y2="${Y(own)}"/><text x="346" y="${Y(own) + (Math.abs(Y(own) - Y(lean(0.6))) < 30 ? 22 : 4)}">rolls itself</text>` : '';
    $('chart').innerHTML = `${rows}${words}<text x="190" y="186" text-anchor="middle">speed, m/s</text>${dashed}<path class="lean" d="M${line}"/><text x="346" y="${Y(lean(0.6)) + 4}">needed</text><circle class="now" cx="${X(v())}" cy="${Y(lean())}" r="6"/>`;
  };
  const say = () => {
    const rate = v() / R() / DEG, seconds = 90 / rate, price = turn.per_degree * 90 - side * turn.pull_a_second * seconds, spot = turn.spot_a_second * 0.75;
    $('speed-says').textContent = `${v().toFixed(2)} m/s`;
    $('radius-says').textContent = `${$('radius').value} cm`;
    $('lean').textContent = `${number(lean(), 1)}° to the ${side > 0 ? 'left' : 'right'}`;
    $('rate').textContent = `${number(rate)} °/s`;
    $('rolling').innerHTML = `${number(price)} units <small>of A + B, in ${number(seconds, 1)} s</small>`;
    $('spot').innerHTML = `${number(spot)} units <small>of A + B, in 0.8 s at 120 °/s</small>`;
    const notes = [];
    if (lean() > MOST_LEAN) notes.push(`The firmware asks for ${MOST_LEAN}° at most, so it would not roll this circle so fast.`);
    if (v() < turn.rolling_speed[0] || v() > turn.rolling_speed[1]) notes.push(`The price of a rolling turn was measured between ${turn.rolling_speed[0].toFixed(2)} and ${turn.rolling_speed[1].toFixed(2)} m/s only; here it is a guess.`);
    else notes.push(`The rolling price rests on ${turn.rolling_windows} flown seconds.`);
    notes.push(`From rest the plan may spend ${turn.purse} units, then the reaction wheels are spent. Broken line: the lean at which the wheel, like a cone, rolls round this circle by itself; the two meet at √(g r) = ${best.toFixed(2)} m/s.`);
    $('curve-note').textContent = notes.join(' ');
    chart();
    draw();
  };
  const way = to => { side = to; $('left').setAttribute('aria-pressed', String(to > 0)); $('right').setAttribute('aria-pressed', String(to < 0)); say(); };
  $('speed').addEventListener('input', say);
  $('radius').addEventListener('input', say);
  $('left').addEventListener('click', () => way(1));
  $('right').addEventListener('click', () => way(-1));
  $('stand').addEventListener('click', () => { rolls = !rolls; $('stand').textContent = rolls ? 'Pause' : 'Roll'; });
  $('stand').textContent = rolls ? 'Pause' : 'Roll';
  matchMedia('(prefers-color-scheme: light)').addEventListener('change', draw);
  say();
  await scene.load('../robot.glb');
  whileSeen($('curve'), passed => {
    const was = turns;
    if (rolls) {
      const part = v() * passed / (2 * Math.PI * wheel), [x, z] = rolled(part, heading);
      turns += part;
      heading += side * v() / R() / DEG * passed;
      place = [place[0] + x, place[1] + z];
    }
    ring.position.set(-side * R() * Math.sin(heading * DEG), 0, -side * R() * Math.cos(heading * DEG));   // the middle of the circle lies on its left or right
    scene.show({ lean: [side * lean(), 0], heading, turns: [0, 0, turns], before: [0, 0, was], place });
    scene.render();
  });
};

try {
  await pushed();
  await curved();
  document.documentElement.dataset.curve = 'yes';
} catch (error) {
  $('status').textContent = `The robot could not be loaded: ${error.message}`;
  throw error;
}
