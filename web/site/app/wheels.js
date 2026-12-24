// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// The app's wheel drawing (app/src/BalanceControl.App/Controls/WheelSchematic.cs), drawn on a canvas from the same numbers: the robot from its left, the two
// reaction wheels each in a view of its own, a ring for each reading, an arrow at each motor for its command. Here every picture is the simulation's own
// moment, or a recording's last reading: nothing glides between two.
const DEG = Math.PI / 180;
const W = 780, H = 420, PER_MM = 1.3, SWEEP = 135, FLOOR_SCALE = 150, LEAN_GAIN = 4, MOST_LEAN = 16, PUSH_SWEEP = 110, GHOSTS = 6, EXPOSURE = 0.035, BLURRING = 6, BLURRED = 12;
const LEAN_RADIUS = 206, MIDDLE = W / 2, FLOOR_Y = 380, FLOOR_HALF = 165, MARK_EVERY = 22, NO_DATA = 0.45, PLATE = 0.8;
const MOTOR_R = 18, MOTOR_LONG = 26, WHEEL_PULLEY = 16, MOTOR_PULLEY = 8, MOTOR_HIGH = 89, DRIVE_MOTOR_R = 19;
// The robot in millimetres (app/src/BalanceControl.Core/Telemetry/Axes.cs, RobotShape).
const SHAPE = { wheel: 33, rim: 23, half: 77, gap: 14, thick: 3, low: 23, top: 179, cut: 34, foot: 36, rise: 26, step: 60, depth: 42, reaction: 47.5, wide: 6, high: 89, offset: 31, tilt: 30 };
const CENTRES = [[116, 134], [664, 134], [MIDDLE, FLOOR_Y - SHAPE.wheel * PER_MM]];
const WAY = [-1, -1, -1];        // a positive reading turns each wheel anticlockwise as it is drawn
const SEEN = ['seen from the front', 'seen from behind'];
const wrap = (value, period) => ((value % period) + period) % period;
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

/** The length of a wheel's smear in degrees and how even it is, for its turns a second. */
export function smearOf(rate) {
  rate = Math.abs(rate);
  const even = clamp((rate - BLURRING) / (BLURRED - BLURRING), 0, 1), tail = Math.min(rate * 360 * EXPOSURE, 110);
  return [tail + (120 * GHOSTS / (GHOSTS + 1) - tail) * even, even];
}

const rgb = colour => {
  const hex = colour.trim().match(/^#([0-9a-f]{6})$/i);
  if (hex) return [0, 2, 4].map(i => parseInt(hex[1].slice(i, i + 2), 16));
  return (colour.match(/[\d.]+/g) ?? [128, 128, 128]).slice(0, 3).map(Number);
};

export class WheelDrawing {
  constructor(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.width = 0;
    new ResizeObserver(() => this.fit()).observe(canvas.parentElement);
    this.colours();
    this.fit();
  }

  /** The page's own colours, as the app binds them: Gauge.Tick, Pad, the text's, Gauge.Rim, Caution, Critical. */
  colours() {
    const css = getComputedStyle(this.canvas), v = name => css.getPropertyValue(name).trim();
    this.look = { body: v('--gauge-tick'), surface: v('--pad'), rotor: v('--text'), track: v('--gauge-rim'), warn: v('--caution'), stop: v('--critical'), ink: v('--text'), subtle: v('--text-2'), font: css.fontFamily };
    const [a, b] = [rgb(this.look.surface), rgb(this.look.body)];
    this.shade = share => `rgb(${a.map((x, i) => Math.round(x + (b[i] - x) * share)).join(',')})`;
    this.dirty = true;
  }

  fit() {
    const width = this.canvas.clientWidth;
    if (!width || width === this.width) return;
    this.width = width;
    this.below = Math.ceil(20 * 1.4) + 6;
    this.height = Math.round(width * H / W + this.below);
    this.dpr = Math.min(window.devicePixelRatio || 1, 2);
    this.canvas.style.height = `${this.height}px`;
    this.canvas.width = Math.round(width * this.dpr);
    this.canvas.height = Math.round(this.height * this.dpr);
    this.dirty = true;
  }

  /**
   * state: live (there are readings), turns [A, B, drive] as the readings count them, rates in turns a second, speeds as the robot's readings, bands
   * ('calm', 'warn', 'stop'), peaks, push (each motor's command as a share, −1 to 1, in the way of a positive reading), lean (front to back, degrees),
   * scale { full, warn, stop, firmware[] } and driveFull, texts, still (reduced motion: nothing turns).
   */
  draw(state) {
    if (!this.width) return;
    const { ctx, look, width, dpr } = this, s = width / W, shade = this.shade, live = state.live;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, this.height);
    const at = (x, y) => [x * s, y * s];
    const side = (forward, up) => [(MIDDLE - forward * PER_MM) * s, (FLOOR_Y - up * PER_MM) * s];
    const mm = v => v * PER_MM * s;
    const polar = (c, r, deg) => [c[0] + r * Math.sin(deg * DEG), c[1] - r * Math.cos(deg * DEG)];
    const pen = (colour, wide, round = true, dash = null, offset = 0, least = 0.75) => {
      const t = Math.max(least, wide * s);
      Object.assign(ctx, { strokeStyle: colour, lineWidth: t, lineCap: round && !dash ? 'round' : 'butt', lineJoin: round ? 'round' : 'miter', lineDashOffset: offset * t });
      ctx.setLineDash(dash ? dash.map(d => d * t) : []);
      return t;
    };
    const chain = () => pen(look.subtle, 0.9, false, [12, 2.5, 3, 2.5]);            // a centre line: long dash, short dash (the app's pen has square dash ends)
    const seg = (a, b) => { ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke(); };
    const arc = (c, r, from, to) => { ctx.beginPath(); ctx.arc(c[0], c[1], r, (from - 90) * DEG, (to - 90) * DEG); ctx.stroke(); };
    const round = (c, r, fill, stroke = false) => { ctx.beginPath(); ctx.arc(c[0], c[1], r, 0, 2 * Math.PI); if (fill) { ctx.fillStyle = fill; ctx.fill(); } if (stroke) ctx.stroke(); };
    const path = (points, close = true) => { ctx.moveTo(points[0][0], points[0][1]); for (const p of points.slice(1)) ctx.lineTo(p[0], p[1]); if (close) ctx.closePath(); };
    const shape = (points, fill, stroke = false) => { ctx.beginPath(); path(points); if (fill) { ctx.fillStyle = fill; ctx.fill(); } if (stroke) ctx.stroke(); };
    const box = (a, b, fill, stroke = false) => shape([a, [b[0], a[1]], b, [a[0], b[1]]], fill, stroke);
    const faded = (alpha, draw) => { const was = ctx.globalAlpha; ctx.globalAlpha = was * alpha; draw(); ctx.globalAlpha = was; };
    const turned = (c, degrees, draw) => { ctx.save(); ctx.translate(c[0], c[1]); ctx.rotate(degrees * DEG); ctx.translate(-c[0], -c[1]); draw(); ctx.restore(); };
    const dial = (speed, full) => (full <= 0 ? 0 : clamp(speed / full, -1, 1) * SWEEP);
    const floorOffset = (speed, full) => (full <= 0 ? 0 : clamp(speed / full, -1, 1) * -FLOOR_SCALE);
    const band = name => (name === 'stop' ? look.stop : name === 'warn' ? look.warn : look.rotor);
    const still = state.still, turns = still ? [0, 0, 0] : state.turns, rates = still ? [0, 0, 0] : state.rates;
    const lean = clamp((state.lean ?? 0) * LEAN_GAIN, -MOST_LEAN, MOST_LEAN);
    const axle = at(...CENTRES[2]), shaft = side(0, MOTOR_HIGH), R = mm(SHAPE.reaction), tilt = SHAPE.tilt * DEG;
    const scale = state.scale;

    // ---- behind everything: the floor, the lean's scale, each wheel's ring and what looks the same at every angle ---------------------------------------
    pen(look.body, 1.6);
    seg(at(MIDDLE - FLOOR_HALF, FLOOR_Y), at(MIDDLE + FLOOR_HALF, FLOOR_Y));
    pen(look.track, 1.2);
    arc(axle, LEAN_RADIUS * s, -MOST_LEAN, MOST_LEAN);
    for (let degree = -MOST_LEAN / LEAN_GAIN; degree <= MOST_LEAN / LEAN_GAIN; degree++) {
      const reach = degree === 0 ? 7 : 3.5;
      pen(look.body, degree === 0 ? 1.4 : 1);
      seg(polar(axle, (LEAN_RADIUS - reach) * s, degree * LEAN_GAIN), polar(axle, (LEAN_RADIUS + reach) * s, degree * LEAN_GAIN));
    }
    for (const wheel of [0, 1]) {
      const c = at(...CENTRES[wheel]), inner = R + 9 * s, outer = R + 16 * s;
      pen(look.track, 5, false);
      arc(c, inner, -SWEEP, SWEEP);
      pen(look.body, 1);
      seg(polar(c, inner - 5 * s, 0), polar(c, inner + 5 * s, 0));
      if (scale && scale.stop != null) {                      // the bands on both sides, the stop's tick and the firmware's own limits
        for (const way of [1, -1]) {
          const angle = speed => way * dial(speed, scale.full), [warn, stop, end] = [angle(scale.warn), angle(scale.stop), way * SWEEP];
          if (scale.warn < scale.stop) { pen(look.warn, 3.5, false, [2.1, 0.1], 0, 1.5); arc(c, outer, Math.min(warn, stop), Math.max(warn, stop)); }
          pen(look.stop, 3.5, false);
          arc(c, outer, Math.min(stop, end), Math.max(stop, end));
          pen(look.ink, 1.6);
          seg(polar(c, inner - 4 * s, stop), polar(c, outer + 4 * s, stop));
          for (const limit of scale.firmware.filter(f => f !== scale.stop)) seg(polar(c, outer + 3 * s, angle(limit)), polar(c, outer + 8 * s, angle(limit)));
        }
      }
      // behind the clear wheel: the two side plates it passes through, seen on edge
      ctx.save();
      ctx.beginPath();
      ctx.arc(c[0], c[1], R, 0, 2 * Math.PI);
      ctx.clip();
      faded(0.55, () => {
        pen(look.body, 0.9);
        for (const way of [-1, 1]) { const x = c[0] + way * mm(SHAPE.gap); box([x - mm(SHAPE.thick) / 2, c[1] - R], [x + mm(SHAPE.thick) / 2, c[1] + R], look.surface, true); }
      });
      ctx.restore();
      faded(live ? 1 : NO_DATA, () => {
        const rimOuter = R - mm(0.6), rimInner = R * 0.8;
        faded(0.1, () => { ctx.beginPath(); ctx.arc(c[0], c[1], rimOuter, 0, 2 * Math.PI); ctx.arc(c[0], c[1], rimInner, 0, 2 * Math.PI, true); ctx.fillStyle = look.rotor; ctx.fill(); });
        pen(look.rotor, 1.7); round(c, rimOuter, null, true);
        pen(look.rotor, 1); round(c, rimInner, null, true);
        pen(look.rotor, 0.8); round(c, R * 0.25, null, true);
      });
    }
    {
      // the drive wheel's scale, straight, under the floor it rolls on: forward to the left
      const track = FLOOR_Y + 23, bandY = FLOOR_Y + 30;
      pen(look.track, 5, false);
      seg(at(MIDDLE - FLOOR_SCALE, track), at(MIDDLE + FLOOR_SCALE, track));
      pen(look.body, 1);
      seg(at(MIDDLE, track - 5), at(MIDDLE, track + 5));
    }

    // ---- the floor's marks: they slide by as the wheel rolls --------------------------------------------------------------------------------------------
    ctx.save();
    ctx.beginPath();
    ctx.rect((MIDDLE - FLOOR_HALF) * s, FLOOR_Y * s, 2 * FLOOR_HALF * s, 16 * s);
    ctx.clip();
    ctx.translate(wrap(turns[2] * 2 * Math.PI * SHAPE.wheel * PER_MM, MARK_EVERY * 5) * s, 0);
    for (let i = 0; i < Math.ceil((2 * FLOOR_HALF + MARK_EVERY * 10) / MARK_EVERY) + 2; i++) {
      const x = MIDDLE - FLOOR_HALF - MARK_EVERY * 5 + i * MARK_EVERY, fifth = i % 5 === 0;
      pen(look.body, fifth ? 1.6 : 1);
      seg(at(x, FLOOR_Y + 2), at(x - (fifth ? 10 : 6), FLOOR_Y + (fifth ? 13 : 9)));
    }
    ctx.restore();

    // ---- the body, leaning about the drive wheel's axle ----------------------------------------------------------------------------------------------------
    const driveAngle = wrap(turns[2] * WAY[2], 1) * 360;
    const hubOf = way => {      // a reaction wheel in the side view: a point along the wheel and along its axle, from its hub
      const [hubX, hubZ] = [way * SHAPE.offset, SHAPE.high], [alongX, alongZ] = [-way * Math.sin(tilt), Math.cos(tilt)], [outX, outZ] = [way * Math.cos(tilt), Math.sin(tilt)];
      return (along, outward) => side(hubX + along * alongX + outward * outX, hubZ + along * alongZ + outward * outZ);
    };
    turned(axle, -lean, () => {
      // between the plates: the battery at the top front and the flat drive motor
      pen(look.body, 1);
      const top = SHAPE.top - 7, [bx, by] = side(SHAPE.half - 15, top), [cx, cy] = side(SHAPE.half - 75, top - 34);
      ctx.beginPath();
      ctx.roundRect(Math.min(bx, cx), Math.min(by, cy), Math.abs(cx - bx), Math.abs(cy - by), mm(3));
      ctx.fillStyle = shade(0.12); ctx.fill(); ctx.stroke();
      round(shaft, mm(DRIVE_MOTOR_R), shade(0.12), true);
      round(shaft, mm(DRIVE_MOTOR_R - 4), null, true);

      // the drive wheel: a tyre with a light tread on a rim with five hollows, and a mark on the rim
      turned(axle, driveAngle, () => faded(live ? 1 : NO_DATA, () => {
        const r = mm(SHAPE.wheel), rim = mm(SHAPE.rim);
        faded(0.88, () => { ctx.beginPath(); ctx.arc(axle[0], axle[1], r, 0, 2 * Math.PI); ctx.arc(axle[0], axle[1], rim, 0, 2 * Math.PI, true); ctx.fillStyle = look.ink; ctx.fill(); });
        pen(look.surface, 1.5, false);
        for (let a = 0; a < 360; a += 15) seg(polar(axle, r - mm(3.2), a + 5), polar(axle, r + mm(0.3), a));
        pen(look.surface, 0.8); round(axle, r - mm(4.4), null, true);
        pen(look.body, 1.2); round(axle, rim, shade(0.08), true);
        pen(look.body, 0.8); round(axle, rim - mm(2.5), null, true);
        for (let a = 0; a < 360; a += 72) round(polar(axle, mm(13.2), a), mm(3.6), shade(0.3), true);
        round(polar(axle, rim - mm(5), 36), mm(1.4), look.ink);
      }));

      // the near side plate with its openings
      const { half: L, low, top: high, cut, foot, rise, step, depth } = SHAPE;
      const outline = [[L - foot, low], [-L + foot, low], [-L, low + rise], [-L, high - depth], [-L + step, high - depth], [-L + step, high], [L - cut, high], [L, high - cut], [L, low + rise]];
      const opening = way => {
        const reach = SHAPE.gap - SHAPE.thick / 2, wide = Math.sqrt(SHAPE.reaction ** 2 - reach ** 2) + 3, slot = SHAPE.wide / 2 + 2, window = MOTOR_R - 3, far = slot + MOTOR_LONG + 2, P = hubOf(way);
        return [[-wide, -slot], [wide, -slot], [wide, slot], [window, slot], [window, far], [-window, far], [-window, slot], [-wide, slot]].map(([u, v]) => P(u, v));
      };
      ctx.beginPath();
      path(outline.map(([x, z]) => side(x, z)));
      for (const way of [1, -1]) path(opening(way));
      ctx.fillStyle = look.surface;
      faded(PLATE, () => ctx.fill('evenodd'));
      pen(look.body, 1.6);
      ctx.stroke();
      pen(look.body, 0.9);
      for (const [x, z] of [[L - 11, low + 39], [-L + 11, low + 39], [L - 9, high - 29], [-L + step + 8, high - 7], [-L + 9, high - depth - 9]]) {   // the screws
        const p = side(x, z);
        round(p, mm(3), look.surface, true);
        seg([p[0] - mm(1.7), p[1] - mm(1.7)], [p[0] + mm(1.7), p[1] + mm(1.7)]);
      }
      // the body's own centre line: it leans with the body, and its end is the pointer on the lean's scale
      chain();
      seg(side(0, MOTOR_HIGH + 24), side(0, 180));
      const tip = side(0, SHAPE.wheel + (LEAN_RADIUS - 9) / PER_MM);
      shape([tip, [tip[0] - 3.5 * s, tip[1] + 9 * s], [tip[0] + 3.5 * s, tip[1] + 9 * s]], look.ink);
      // each reaction wheel's motor: a can at its hub on the wheel's outer side, in a window of the plate, with its end cap
      for (const way of [1, -1]) {
        const P = hubOf(way), start = SHAPE.wide / 2 + 2;
        const [g0, g1] = [P(-MOTOR_R, start), P(MOTOR_R, start)], can = ctx.createLinearGradient(g0[0], g0[1], g1[0], g1[1]);
        [[0.34, 0], [0.02, 0.34], [0.1, 0.62], [0.42, 1]].forEach(([share, stop]) => can.addColorStop(stop, shade(share)));
        pen(look.body, 1.3);
        shape([P(-MOTOR_R, start), P(MOTOR_R, start), P(MOTOR_R, start + MOTOR_LONG), P(-MOTOR_R, start + MOTOR_LONG)], can, true);
        pen(look.body, 0.9);
        for (const a of [start + 4, start + MOTOR_LONG - 4]) seg(P(-MOTOR_R, a), P(MOTOR_R, a));
        const capped = MOTOR_R * 0.9;
        pen(look.body, 1);
        shape([P(-capped, start + MOTOR_LONG), P(capped, start + MOTOR_LONG), P(capped, start + MOTOR_LONG + 4), P(-capped, start + MOTOR_LONG + 4)], shade(0.45), true);
        chain();
        seg(P(0, -6), P(0, start + MOTOR_LONG + 12));
      }
      {
        // the control board in the step at the back: two boards on posts, the rows of pins between them, the display on top
        const middle = -SHAPE.half + SHAPE.step / 2, wide = 25, upper = 164, lower = 151, seat = SHAPE.top - SHAPE.depth;
        pen(look.body, 2);
        for (const x of [middle - wide + 6, middle + wide - 6]) seg(side(x, seat), side(x, lower - 1.6));
        pen(look.body, 0.9);
        box(side(middle - 18, upper - 1.6), side(middle + 18, lower), shade(0.3), true);
        for (let x = middle - 15; x <= middle + 15; x += 3) seg(side(x, upper - 1.6), side(x, lower));
        for (const z of [upper, lower]) box(side(middle - wide, z), side(middle + wide, z - 1.6), shade(0.7));
        box(side(middle + 19.5, upper + 3.4), side(middle + 14.5, upper), look.surface, true);
        box(side(middle + 3.5, upper + 1.4), side(middle - 7.5, upper), shade(0.5));
        seg(side(middle - 5, upper), side(middle - 5, upper + 6));
        box(side(middle - 3.5, upper + 7.6), side(middle - 20.5, upper + 6), shade(0.7));
        box(side(middle - 6.5, upper + 9.2), side(middle - 19.5, upper + 7.6), look.ink);
      }
      // where the drive motor's push is shown: a faint arc round the small pulley, with a tick at nothing
      const reach = mm(MOTOR_PULLEY + 7);
      pen(look.track, 1.2); arc(shaft, reach, -PUSH_SWEEP, PUSH_SWEEP);
      pen(look.body, 1); seg(polar(shaft, reach - 3 * s, 0), polar(shaft, reach + 3 * s, 0));

      // the toothed belt round both pulleys: its teeth run with the drive wheel
      {
        const low = SHAPE.wheel, high = MOTOR_HIGH, big = WHEEL_PULLEY + 0.9, small = MOTOR_PULLEY + 0.9, off = Math.asin((big - small) / (high - low)), points = [];
        for (let a = off; a <= Math.PI - off + 0.001; a += (Math.PI - 2 * off) / 14) points.push(side(small * Math.cos(a), high + small * Math.sin(a)));
        for (let a = Math.PI - off; a <= 2 * Math.PI + off + 0.001; a += (Math.PI + 2 * off) / 28) points.push(side(big * Math.cos(a), low + big * Math.sin(a)));
        pen(look.ink, 1.3);
        ctx.beginPath(); path(points); ctx.stroke();
        const wide = Math.max(2.2, 3.4 * s), travel = turns[2] * 2 * Math.PI * mm(WHEEL_PULLEY);
        Object.assign(ctx, { strokeStyle: look.ink, lineWidth: wide, lineCap: 'butt', lineDashOffset: wrap(travel / wide, 1.3) * wide });
        ctx.setLineDash([0.55 * wide, 0.75 * wide]);
        ctx.beginPath(); path(points); ctx.stroke();
        ctx.setLineDash([]);
      }
      // the two wheels seen on edge, with their arms as they pass
      for (const wheel of [0, 1]) {
        const way = wheel === 0 ? 1 : -1, P = hubOf(way), radius = SHAPE.reaction, half = SHAPE.wide / 2, disc = [P(-radius, -half), P(radius, -half), P(radius, half), P(-radius, half)];
        faded(live ? 1 : NO_DATA, () => {
          faded(0.14, () => shape(disc, look.rotor));
          pen(look.rotor, 1.2);
          shape(disc, null, true);
          const sharp = clamp(1 - (Math.abs(rates[wheel]) - 1.5) / 4.5, 0, 1);
          if (sharp > 0) {
            const angle = wrap(turns[wheel] * WAY[wheel], 1) * 360;
            for (let arm = 0; arm < 3; arm++) {
              const a = (angle + 180 + arm * 120) * DEG, near = Math.sin(a) * way > 0;
              faded(sharp * (near ? 0.9 : 0.35), () => { pen(look.rotor, 2.6, false); seg(P(radius * 0.25 * Math.cos(a), 0), P(radius * 0.8 * Math.cos(a), 0)); });
            }
          }
          pen(look.body, 0.9);
          round(P(0, 0), mm(2.2), shade(0.5), true);
        });
      }
      if (live) push(shaft, mm(MOTOR_PULLEY + 7), state.push[2] * WAY[2]);

      // the two pulleys with their marks: the plates hide the drive wheel's hub, so its turning shows here
      const pulley = (c, radius, angle) => turned(c, angle, () => {
        const r = mm(radius);
        pen(look.body, 1.3); round(c, r + mm(2.4), look.surface, true);
        pen(look.body, 0.8); round(c, r, null, true);
        faded(live ? 1 : NO_DATA, () => { pen(look.ink, 2); seg(polar(c, r * 0.3, 0), polar(c, r * 0.9, 0)); });
        pen(look.body, 0.9); round(c, mm(2.6), shade(0.35), true);
      });
      pulley(axle, WHEEL_PULLEY, driveAngle);
      pulley(shaft, MOTOR_PULLEY, wrap(turns[2] * (WHEEL_PULLEY / MOTOR_PULLEY) * WAY[2], 1) * 360);
    });

    /** A motor's push: an arrow from the tick at nothing round the motor, as long as the push's share and pointing the way it pushes. */
    function push(c, radius, clockwise) {
      const sweep = Math.sign(clockwise) * Math.sqrt(Math.min(Math.abs(clockwise), 1)) * PUSH_SWEEP;
      if (Math.abs(sweep) < 6) return;
      const head = 13 * Math.sign(sweep) * Math.min(1, 26 * s / radius), body = sweep - head;
      pen(look.ink, 2.6, false);
      arc(c, radius, Math.min(0, body), Math.max(0, body));
      const reach = Math.max(3, 4.2 * s);
      shape([polar(c, radius - reach, body), polar(c, radius + reach, body), polar(c, radius, sweep)], look.ink);
    }

    // ---- each reaction wheel in its own view: the haze, the smear, the arms, the tape, and in front its motor seen on its end ---------------------------------
    for (const wheel of [0, 1]) {
      const c = at(...CENTRES[wheel]), angle = wrap(turns[wheel] * WAY[wheel], 1) * 360, rate = rates[wheel] * WAY[wheel], [length, even] = smearOf(rate);
      const arms = edges => faded(live ? 1 : NO_DATA, () => {
        const from = R * 0.25, to = R * 0.8, half = R * 0.075;
        for (let a = 180; a < 540; a += 120) {
          turned(c, a, () => {
            faded(0.2, () => box([c[0] - half, c[1] - to], [c[0] + half, c[1] - from], look.rotor));
            if (edges) { pen(look.rotor, 1); seg([c[0] - half, c[1] - to], [c[0] - half, c[1] - from]); seg([c[0] + half, c[1] - to], [c[0] + half, c[1] - from]); }
          });
        }
      });
      if (even > 0 && live) faded(even * 0.13, () => { ctx.beginPath(); ctx.arc(c[0], c[1], R * 0.8, 0, 2 * Math.PI); ctx.arc(c[0], c[1], R * 0.25, 0, 2 * Math.PI, true); ctx.fillStyle = look.rotor; ctx.fill(); });
      const strength = clamp(length / 40, 0, 1);
      for (let ghost = GHOSTS - 1; ghost >= 0; ghost--) {
        const tail = 0.7 * strength * (1 - (ghost + 1) / (GHOSTS + 1)), opacity = length < 2 ? 0 : tail + (0.35 - tail) * even;
        if (opacity > 0.01) faded(opacity, () => turned(c, angle - Math.sign(rate) * length * (ghost + 1) / GHOSTS, () => arms(false)));
      }
      faded(1 - 0.5 * clamp(length / 110, 0, 1) - 0.38 * even, () => turned(c, angle, () => arms(true)));
      const tape = clamp(1 - (Math.abs(rate) - 1.5) / 4.5, 0, 1);       // the strip of tape on one arm, half light and half dark: it shows which way a clear wheel turns
      if (tape > 0) {
        faded(tape * (live ? 1 : NO_DATA), () => turned(c, angle + 180, () => {
          const from = R * 0.25 + mm(2), to = R * 0.8 - mm(2), wide = R * 0.063;
          box([c[0] - wide, c[1] - to], [c[0], c[1] - from], look.ink);
          pen(look.ink, 0.7);
          box([c[0], c[1] - to], [c[0] + wide, c[1] - from], look.surface, true);
        }));
      }
    }
    const pushRadius = mm(MOTOR_R + 5.5);
    for (const wheel of [0, 1]) {
      const c = at(...CENTRES[wheel]), r = mm(MOTOR_R), can = ctx.createLinearGradient(c[0] - r, c[1] - r, c[0] + r, c[1] + r);
      [[0.34, 0], [0.02, 0.34], [0.1, 0.62], [0.42, 1]].forEach(([share, stop]) => can.addColorStop(stop, shade(share)));
      pen(look.body, 1.4); round(c, r, can, true);
      pen(look.body, 0.9); round(c, r * 0.9, null, true);
      round(c, r * 0.3, shade(0.4), true);
      for (let a = 45; a < 360; a += 90) round(polar(c, r * 0.64, a), mm(1.1), look.body);
      pen(look.track, 1.2); arc(c, pushRadius, -PUSH_SWEEP, PUSH_SWEEP);
      pen(look.body, 1); seg(polar(c, pushRadius - 3 * s, 0), polar(c, pushRadius + 3 * s, 0));
    }

    // ---- what the readings say: from each hub to its own view, the filled part of each ring, the peaks, the direction arrows, each motor's push ---------------
    for (const wheel of [0, 1]) {
      const hub0 = side((wheel === 0 ? 1 : -1) * SHAPE.offset, SHAPE.high), turn = -lean * DEG, dx = hub0[0] - axle[0], dy = hub0[1] - axle[1];
      const hub = [axle[0] + dx * Math.cos(turn) - dy * Math.sin(turn), axle[1] + dx * Math.sin(turn) + dy * Math.cos(turn)];
      const c = at(...CENTRES[wheel]), way = [c[0] - hub[0], c[1] - hub[1]], far = Math.hypot(...way), near = mm(46) / far, end = (R + 27 * s) / far;
      chain();
      seg([hub[0] + way[0] * near, hub[1] + way[1] * near], [c[0] - way[0] * end, c[1] - way[1] * end]);
    }
    if (live) {
      for (const wheel of [0, 1]) {
        const c = at(...CENTRES[wheel]), inner = R + 9 * s, speed = state.speeds[wheel];
        if (Math.abs(speed) >= 0.2) {
          const to = dial(speed, scale.full) * WAY[wheel];
          pen(band(state.bands[wheel]), 5, false);
          arc(c, inner, Math.min(0, to), Math.max(0, to));
          const clockwise = speed * WAY[wheel] > 0, [from, tip] = clockwise ? [152, 208] : [208, 152];
          pen(look.ink, 2);
          arc(c, inner, Math.min(from, tip), Math.max(from, tip));
          const head = polar(c, inner, tip), back = clockwise ? tip - 14 : tip + 14;
          seg(head, polar(c, inner + 6 * s, back));
          seg(head, polar(c, inner - 6 * s, back));
        }
        const peak = state.peaks[wheel];
        if (peak) { const a = dial(peak, scale.full) * WAY[wheel]; pen(look.ink, 2.4); seg(polar(c, inner - 5 * s, a), polar(c, inner + 5 * s, a)); }
        push(c, pushRadius, state.push[wheel] * WAY[wheel]);
      }
      const track = FLOOR_Y + 23, speed = state.speeds[2];
      if (Math.abs(speed) >= 0.2) {
        const to = MIDDLE + floorOffset(speed, state.driveFull);
        pen(band(state.bands[2]), 5, false);
        seg(at(MIDDLE, track), at(to, track));
        const ahead = speed > 0 ? -1 : 1;
        shape([at(to, track - 6), at(to, track + 6), at(to + ahead * 9, track)], look.ink);
      }
      if (state.peaks[2]) { const x = MIDDLE + floorOffset(state.peaks[2], state.driveFull); pen(look.ink, 2.4); seg(at(x, track - 6), at(x, track + 6)); }
    }

    // ---- words: each piece keeps clear of the others; what has no room is left out ------------------------------------------------------------------------------
    const labels = [], LABEL = 12, VALUE = 20;
    const text = (string, size, colour, strong = false) => {
      ctx.font = `${strong ? 600 : 400} ${size}px ${look.font}`;
      const lines = string.split('\n');
      return { lines, size, colour, strong, width: Math.max(...lines.map(l => ctx.measureText(l).width)), height: Math.round(size * 1.33) * lines.length, line: Math.round(size * 1.33), baseline: size * 1.07 };
    };
    const put = (t, x, y) => {
      ctx.font = `${t.strong ? 600 : 400} ${t.size}px ${look.font}`;
      Object.assign(ctx, { fillStyle: t.colour, textBaseline: 'alphabetic', textAlign: 'center' });
      t.lines.forEach((line, i) => ctx.fillText(line, x + t.width / 2, y + i * t.line + t.baseline));
      labels.push([x, y, t.width, t.height]);
    };
    const free = (t, x, y) => {
      const [l, top, r, b] = [x - 3, y - 1, x + t.width + 3, y + t.height + 1];
      return l >= 0 && top >= -1 && r <= width && b <= this.height + 1 && !labels.some(([lx, ly, lw, lh]) => l < lx + lw && r > lx && top < ly + lh && b > ly);
    };
    const putIfFree = (t, x, y) => { if (free(t, x, y)) put(t, x, y); };
    const fit = (x, wide) => clamp(x, 2, Math.max(2, width - wide - 2));
    const ring = R + 25 * s, names = ['Reaction wheel A', 'Reaction wheel B', 'Drive wheel'];
    for (const wheel of [0, 1]) {
      const c = at(...CENTRES[wheel]), room = Math.min(2 * Math.min(c[0], width - c[0]), 190 * s) - 4;
      let name = text(names[wheel], LABEL, look.subtle);
      if (name.width > room) name = text(names[wheel].replace(' ', '\n'), LABEL, look.subtle);
      let y = c[1] + ring - 9 * s + 4;
      for (const line of [name, text(live ? state.texts[wheel] : '—', VALUE, look.ink, true), text(state.peakTexts[wheel] || ' ', LABEL, look.subtle)]) {
        put(line, fit(c[0] - line.width / 2, line.width), y);
        y += line.height;
      }
    }
    for (const wheel of [0, 1]) {
      const c = at(...CENTRES[wheel]), seen = text(SEEN[wheel], LABEL, look.subtle);
      putIfFree(seen, fit(c[0] - seen.width / 2, seen.width), Math.max(0, c[1] - ring - seen.height - 1));
    }
    const read = state.lean, top = axle[1] - (LEAN_RADIUS + 9) * s, between = (CENTRES[1][0] - CENTRES[0][0]) * s - 2 * ring - 16;
    const leanText = live && read != null ? `lean ${Math.round(read * 10) === 0 ? '' : read < 0 ? '−' : '+'}${Math.abs(read).toFixed(1)}°` : '';
    const note = Math.abs(read ?? 0) * LEAN_GAIN > MOST_LEAN ? 'more than is drawn' : `drawn ${LEAN_GAIN}× larger`;
    const said = text(leanText ? `${leanText} · ${note}` : `lean ${note}`, LABEL, look.subtle);
    if (said.width <= between && free(said, (width - said.width) / 2, top - said.height - 2)) put(said, (width - said.width) / 2, top - said.height - 2);
    else {
      const first = text(leanText || 'lean', LABEL, look.subtle), second = text(note, LABEL, look.subtle);
      putIfFree(first, (width - first.width) / 2, top - first.height - second.height - 2);
      putIfFree(second, (width - second.width) / 2, top - second.height - 2);
    }
    const below = H * s + 2, value = text(live ? state.texts[2] : '—', VALUE, look.ink, true), name = text(names[2], LABEL, look.subtle), peak = text(state.peakTexts[2] || '', LABEL, look.subtle);
    const gap = 8, wide = name.width + gap + value.width + (peak.width > 0 ? gap + peak.width : 0), x = (width - wide) / 2, drop = value.baseline - name.baseline;
    put(name, x, below + drop);
    put(value, x + name.width + gap, below);
    if (peak.width > 0) put(peak, x + name.width + gap + value.width + gap, below + drop);
    const scaleY = (FLOOR_Y + 23) * s, back = text('back', LABEL, look.subtle), forward = text('forward', LABEL, look.subtle);
    putIfFree(forward, (MIDDLE - FLOOR_SCALE - 8) * s - forward.width, scaleY - forward.height / 2);
    putIfFree(back, (MIDDLE + FLOOR_SCALE + 8) * s, scaleY - back.height / 2);
    let view = text(`From its left${live && state.rateText ? `, ${state.rateText}` : ''}`, LABEL, look.subtle);
    if (view.width + 14 > x) view = text('From its left', LABEL, look.subtle);
    if (view.width + 14 <= x) putIfFree(view, 3, below + drop);
    let key = text(state.commanded ? 'Arrow at a motor: its command' : 'Arrow at a motor: its push, worked out', LABEL, look.subtle);
    if (width - key.width - 14 < x + wide) key = text(state.commanded ? 'Arrow: command' : 'Arrow: push', LABEL, look.subtle);
    if (width - key.width - 14 >= x + wide) putIfFree(key, width - key.width - 3, below + drop);
  }
}
