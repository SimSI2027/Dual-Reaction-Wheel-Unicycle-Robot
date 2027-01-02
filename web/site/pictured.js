// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// The robot in a picture: in three dimensions, or drawn flat where the browser has no WebGL. And what draws only while it is seen.
import { Scene } from './scene.js';
import * as THREE from './three/three.module.js';

const DEG = Math.PI / 180;
export const as = lean => lean;

/** A browser without WebGL (switched off, an old graphics card, a remote desktop): the robot is drawn flat, as two sticks on a wheel, with its lean sideways
    and front to back as the firmware has them. */
const WITHOUT = 'No WebGL in this browser: the robot is drawn flat, with its lean sideways and front to back. Everything else works.';
class Flat {
  constructor(canvas) {
    Object.assign(this, { canvas, context: canvas.getContext('2d'), drawn: as, lean: [0, 0], scene: Object.assign(new THREE.Group(), { fog: {} }),
      camera: new THREE.PerspectiveCamera(), controls: { target: new THREE.Vector3() } });
    canvas.setAttribute('aria-label', 'The robot, drawn flat: its lean sideways and front to back.');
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
export const pictured = canvas => {
  try {
    if (document.createElement('canvas').getContext('webgl2')) return new Scene(canvas);
  } catch { /* a context that is there and then fails: the same answer */ }
  return new Flat(canvas);
};

/** Draws only while it is on the screen. */
export const whileSeen = (element, draw) => {
  let seen = false, last = 0;
  const frame = now => {
    if (!seen) return;
    draw(Math.min(0.1, Math.max(0, now - last) / 1000));   // the first picture may bear a time before it was asked for
    last = now;
    requestAnimationFrame(frame);
  };
  new IntersectionObserver(([entry]) => {
    const was = seen;
    seen = entry.isIntersecting;
    if (seen && !was) { last = performance.now(); requestAnimationFrame(frame); }
  }).observe(element);
};
