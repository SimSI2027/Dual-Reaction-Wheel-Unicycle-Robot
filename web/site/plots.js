// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// The leans, the heading and the three wheels over time. Drawn by hand on one canvas: a few lines need no library.
// Every value is drawn as it is. Where several fall on one point across, the line goes through the lowest and the highest of them: nothing is averaged or left out.

const LANES = [
  { name: 'Front to back', sub: 'pitch', unit: '°', lines: [{ key: 'pitch', colour: '--pitch' }], least: 2, digits: 1 },
  { name: 'Sideways', sub: 'roll', unit: '°', lines: [{ key: 'roll', colour: '--roll' }], least: 2, digits: 1 },
  { name: 'Turning', sub: 'yaw', unit: '°', lines: [{ key: 'yaw', colour: '--yaw' }], least: 20, digits: 0, moves: true },
  { name: 'Reaction wheels', sub: 'turns/s', unit: '', lines: [{ key: 'a', colour: '--roll', label: 'A' }, { key: 'b', colour: '--roll', label: 'B', dashed: true }], least: 20, digits: 0 },
  { name: 'Drive wheel', sub: 'turns/s', unit: '', lines: [{ key: 'drive', colour: '--pitch' }], least: 0.5, digits: 2 },
];
export const KEYS = LANES.flatMap(lane => lane.lines.map(line => line.key));
const NICE = [0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000];
const HEAD = 20;

export const signed = (value, digits) => {
  const text = Math.abs(value).toFixed(digits);
  return (Number(text) === 0 ? '' : value < 0 ? '−' : '+') + text;
};

export class Plots {
  constructor(canvas) {
    this.canvas = canvas;
    this.context = canvas.getContext('2d');
    new ResizeObserver(() => this.resize()).observe(canvas.parentElement);
    this.resize();
  }

  resize() {
    const { clientWidth, clientHeight } = this.canvas.parentElement;
    this.scale = window.devicePixelRatio || 1;
    this.canvas.width = Math.round(clientWidth * this.scale);
    this.canvas.height = Math.round(clientHeight * this.scale);
    if (this.last) this.draw(this.last);
  }

  /** Where the plots begin and end across, for a click. */
  get span() { return [12, this.canvas.width / this.scale - 12]; }

  /**
   * data: t and one array for each of KEYS, `count` readings; from, to: the seconds shown; now: the second of the picture;
   * zero: the second the scale calls 0. dots: readings too far apart for a line. other: a second robot's data, drawn over the first in ink.
   */
  draw(what) {
    this.last = what;
    const { data, count, from, to, now, zero = 0, dots = false, other = null } = what;
    const missing = lane => lane.lines.every(line => !data[line.key]);
    const c = this.context, css = getComputedStyle(document.documentElement), colour = name => css.getPropertyValue(name).trim();
    const width = this.canvas.width / this.scale, height = this.canvas.height / this.scale;
    const [left, right] = this.span, bottom = height - 22, tall = bottom / LANES.length;
    const x = t => left + (t - from) / (to - from) * (right - left);
    const text = (words, at, y, { font = '12px', face = '--text', ink = '--soft', align = 'left' } = {}) => {
      c.font = `${font} ${colour(face)}`;
      c.fillStyle = colour(ink);
      c.textAlign = align;
      c.fillText(words, at, y);
      return c.measureText(words).width;
    };
    const stroke = (x0, y0, x1, y1, ink, thick = 1) => {
      c.strokeStyle = colour(ink);
      c.lineWidth = thick;
      c.beginPath(); c.moveTo(x0, y0); c.lineTo(x1, y1); c.stroke();
    };
    c.setTransform(this.scale, 0, 0, this.scale, 0, 0);
    c.clearRect(0, 0, width, height);

    const first = after(data.t, count, from), end = after(data.t, count, to), at = Math.max(0, after(data.t, count, now) - 1);
    const step = [1, 2, 5, 10, 20, 30].filter(s => s / (to - from) * (right - left) >= 46)[0] ?? 60;
    c.globalAlpha = 0.5;
    for (let s = Math.ceil((from - zero) / step) * step; s <= to - zero + 1e-6; s += step) stroke(x(s + zero), 0, x(s + zero), bottom, '--edge');
    c.globalAlpha = 1;
    for (let s = Math.ceil((from - zero) / step) * step; s <= to - zero + 1e-6; s += step) {
      const place = x(s + zero);
      text(`${s} s`, place, height - 7, { align: place < left + 14 ? 'left' : place > right - 14 ? 'right' : 'center' });
    }

    LANES.forEach((lane, i) => {
      const top = i * tall, middle = top + HEAD + (tall - HEAD) / 2, half = (tall - HEAD) / 2 - 4;
      if (i) stroke(0, top, width, top, '--edge');
      let low = Infinity, high = -Infinity;
      for (let k = first; k < end; k++) {
        for (const { key } of missing(lane) ? [] : lane.lines) {
          for (const from of other ? [data, other] : [data]) { low = Math.min(low, from[key][k]); high = Math.max(high, from[key][k]); }
        }
      }
      // The smallest nice number that holds what is shown. A heading is drawn round where it is, everything else round nothing.
      const centre = lane.moves && low <= high ? Math.round((low + high) / 20) * 10 : 0;
      const range = NICE.filter(n => n >= Math.max(lane.least, high - centre, centre - low))[0] ?? NICE.at(-1);
      stroke(left, middle, right, middle, '--edge');
      const y = v => middle - Math.max(-1, Math.min(1, (v - centre) / range)) * half;
      const draw = (values, ink, dashed) => {
        c.strokeStyle = c.fillStyle = colour(ink);
        c.lineWidth = other ? 1.25 : 1.5;
        if (dots) {
          for (let k = first; k < end; k++) c.fillRect(x(data.t[k]) - 1, y(values[k]) - 1, 2, 2);
          return;
        }
        c.setLineDash(dashed ? [5, 3] : []);
        c.beginPath();
        for (let k = first; k < end;) {
          const column = Math.floor(x(data.t[k]) * this.scale);
          let least = k, greatest = k, last = k;
          while (last + 1 < end && Math.floor(x(data.t[last + 1]) * this.scale) === column) {
            last++;
            if (values[last] < values[least]) least = last;
            if (values[last] > values[greatest]) greatest = last;
          }
          for (const i of [...new Set([k, least, greatest, last])].sort((a, b) => a - b)) c.lineTo(x(data.t[i]), y(values[i]));
          k = last + 1;
        }
        c.stroke();
        c.setLineDash([]);
      };
      if (!missing(lane)) {
        for (const line of lane.lines) {
          draw(data[line.key], line.colour, line.dashed);
          if (other) draw(other[line.key], '--ink', line.dashed);
        }
      }
      const wide = text(lane.name, left, top + 15, { font: '600 13px', ink: lane.lines[0].colour });
      if (missing(lane)) { text('not recorded', right, top + 15, { align: 'right' }); return; }
      if (width > 340) text(`${lane.sub}, ${centre ? `${signed(centre, 0)} ` : ''}± ${range}${lane.unit}`, left + wide + 6, top + 15);
      if (count && !other) {
        const values = lane.lines.map(line => `${line.label ? line.label + ' ' : ''}${signed(data[line.key][at], lane.digits)}${lane.unit}`);
        text(values.join('   '), right, top + 16, { font: '600 16px', face: '--readout', ink: '--ink', align: 'right' });
      }
    });
    if (now < to) stroke(x(now), 0, x(now), bottom, '--ink', 2);
  }
}

/** The first reading later than t. */
function after(times, count, t) {
  let low = 0, high = count;
  while (low < high) {
    const middle = (low + high) >> 1;
    if (times[middle] <= t + 1e-9) low = middle + 1; else high = middle;
  }
  return low;
}
