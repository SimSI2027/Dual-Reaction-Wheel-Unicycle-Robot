// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// Four plots under one another over the last six seconds, drawn by hand on one canvas. Every step of 5 ms is in them; nothing is averaged.

const SPAN = 6, KEEP = 1300;                               // seconds across; steps kept
const LANES = [
  { name: 'Sideways lean, °', least: 3, digits: 1, lines: [{ key: 'roll', colour: '--roll', label: 'as it is' }, { key: 'rollSeen', colour: '--ink', label: 'what it believes', dash: [2, 4] }] },
  { name: 'Lean front to back, °', least: 3, digits: 1, lines: [{ key: 'pitch', colour: '--pitch', label: 'as it is' }, { key: 'pitchSeen', colour: '--ink', label: 'what it believes', dash: [2, 4] }] },
  { name: 'Drive command, PWM: all of it, and what it answers', least: 2000, digits: 0, lines: [{ key: 'command', colour: '--ink', label: 'all' }, { key: 'lean', colour: '--pitch', label: 'lean', law: true }, { key: 'tipping', colour: '--pitch', label: 'tipping', dash: [6, 3], law: true }, { key: 'rest', colour: '--soft', label: 'wheel', law: true }] },
  { name: 'Balance point has moved sideways, °', least: 1.5, digits: 1, lines: [{ key: 'moved', colour: '--roll', label: 'as it is' }, { key: 'movedSeen', colour: '--ink', label: 'what it believes', dash: [2, 4] }] },
];
const signed = (value, digits) => (Number(value.toFixed(digits)) === 0 ? (0).toFixed(digits) : value.toFixed(digits)).replace('-', '−');

export class Lanes {
  constructor(canvas) {
    Object.assign(this, { canvas, context: canvas.getContext('2d'), rows: [], marks: [], law: true, over: null });
    new ResizeObserver(() => this.resize()).observe(canvas.parentElement);
    this.resize();
    canvas.addEventListener('pointermove', event => { this.over = event.offsetX; });
    canvas.addEventListener('pointerleave', () => { this.over = null; });
  }

  resize() {
    const { clientWidth, clientHeight } = this.canvas.parentElement;
    this.scale = window.devicePixelRatio || 1;
    Object.assign(this, { width: clientWidth, height: clientHeight });
    this.canvas.width = Math.round(clientWidth * this.scale);
    this.canvas.height = Math.round(clientHeight * this.scale);
  }

  /** law: the algorithm commands, so its command can be taken apart. */
  clear(law) { Object.assign(this, { rows: [], marks: [], law }); }
  add(t, row) { this.rows.push({ t, ...row }); if (this.rows.length > KEEP) this.rows.splice(0, this.rows.length - KEEP); }
  mark(t) { this.marks.push(t); }

  draw() {
    const { context: c, width, height, rows } = this, css = getComputedStyle(document.documentElement), colour = name => css.getPropertyValue(name).trim();
    c.setTransform(this.scale, 0, 0, this.scale, 0, 0);
    c.clearRect(0, 0, width, height);
    if (!rows.length) return;
    const left = 48, right = width - 12, tall = (height - 14) / LANES.length, until = Math.max(SPAN, rows.at(-1).t), X = t => right - (until - t) / SPAN * (right - left);
    const shown = rows.filter(r => r.t >= until - SPAN), font = '13px "Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif';
    const at = this.over === null ? null : shown.reduce((best, r) => (Math.abs(X(r.t) - this.over) < Math.abs(X(best.t) - this.over) ? r : best), shown[0]);
    LANES.forEach((lane, i) => {
      const lines = lane.lines.filter(line => this.law || !line.law), top = 14 + i * tall, y0 = top + 38, y1 = top + tall - 12, middle = 0;
      const reach = Math.max(lane.least, ...shown.map(r => Math.max(...lines.map(line => Math.abs(r[line.key] - middle)))));
      const most = lane.least * 2 ** Math.max(0, Math.ceil(Math.log2(Math.min(reach, lane.least * 32) / lane.least))), Y = v => (y0 + y1) / 2 - (v - middle) / most * (y1 - y0) / 2;
      c.font = font;
      c.textBaseline = 'middle';
      c.textAlign = 'left';
      c.fillStyle = colour('--ink');
      c.fillText(lane.name, 12, top + 6);
      let x = 12;
      for (const line of lines) {                            // the key: a piece of the line, its name, and the value under the pointer
        c.strokeStyle = colour(line.colour);
        c.lineWidth = 2;
        c.setLineDash(line.dash ?? []);
        c.beginPath(); c.moveTo(x, top + 24); c.lineTo(x + 16, top + 24); c.stroke();
        c.setLineDash([]);
        const words = at ? `${line.label} ${signed(at[line.key], lane.digits)}` : line.label;
        c.fillStyle = colour('--soft');
        c.fillText(words, x + 21, top + 24);
        x += 21 + c.measureText(words).width + 12;
      }
      c.lineWidth = 1;
      c.textAlign = 'right';
      for (const v of [middle - most, middle, middle + most]) {
        c.strokeStyle = colour('--edge');
        c.beginPath(); c.moveTo(left, Y(v)); c.lineTo(right, Y(v)); c.stroke();
        c.fillStyle = colour('--soft');
        c.fillText(signed(v, most < 2 ? 1 : 0), left - 6, Y(v));
      }
      c.save();
      c.beginPath(); c.rect(left, y0 - 1, right - left, y1 - y0 + 2); c.clip();
      for (const t of this.marks) {                          // where it was pushed
        c.strokeStyle = colour('--soft');
        c.beginPath(); c.moveTo(X(t), y0); c.lineTo(X(t), y1); c.stroke();
      }
      c.fillStyle = colour('--edge');                          // while the guard has given the robot to the old law
      c.globalAlpha = 0.45;
      shown.forEach((r, n) => { if (this.law && !r.law && n) c.fillRect(X(shown[n - 1].t), y0, X(r.t) - X(shown[n - 1].t) + 0.3, y1 - y0); });
      c.globalAlpha = 1;
      for (const line of [...lines].reverse()) {
        c.strokeStyle = colour(line.colour);
        c.lineWidth = line.dash || line.key === 'command' ? 1.6 : 2;
        c.setLineDash(line.dash ?? []);
        c.beginPath();
        shown.forEach((r, n) => (n && !(line.law && !r.law) ? c.lineTo(X(r.t), Y(r[line.key])) : c.moveTo(X(r.t), Y(r[line.key]))));   // (the parts are the command's only while the algorithm commands)
        c.stroke();
        c.setLineDash([]);
      }
      if (at) { c.strokeStyle = colour('--ink'); c.lineWidth = 1; c.beginPath(); c.moveTo(X(at.t), y0); c.lineTo(X(at.t), y1); c.stroke(); }
      c.restore();
    });
  }
}
