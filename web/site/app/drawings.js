// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// The small drawings: the home map (the app's HomeMap.cs, line for line), the room from above (the simulation's truth), the lean gauge, and the charts.
// A chart with more readings than pixels draws, for each pixel, the whole range of its readings: nothing is averaged away.
const DEG = Math.PI / 180;
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

/** The canvas at the size the page gives it, sharp on this screen; says its width and height in CSS pixels. */
export function fit(canvas) {
  const dpr = Math.min(window.devicePixelRatio || 1, 2), width = canvas.clientWidth, height = canvas.clientHeight;
  if (canvas.width !== Math.round(width * dpr) || canvas.height !== Math.round(height * dpr)) { canvas.width = Math.round(width * dpr); canvas.height = Math.round(height * dpr); }
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, width, height);
  return { ctx, width, height };
}

/** The page's colours by name, read again after the theme changes. */
export function colours() {
  const css = getComputedStyle(document.documentElement), look = {};
  for (const name of ['text', 'text-2', 'text-3', 'card', 'safe', 'caution', 'critical', 'demo', 'chart-gyro', 'chart-wheel', 'chart-band', 'chart-grid', 'chart-axis', 'gauge-sky', 'gauge-ground', 'gauge-horizon',
    'gauge-symbol', 'gauge-tick', 'gauge-rim', 'pad', 'pad-edge', 'roll', 'pitch', 'yaw', 'ink', 'divider', 'meter']) look[name] = css.getPropertyValue(`--${name}`).trim();
  look.font = getComputedStyle(document.body).fontFamily;
  return look;
}

/** Metres from the middle to the edge: the smallest of these that holds the robot, with room for its mark (HomeMap.Reach). */
export const reachOf = away => (away < 0.8 ? 1 : away < 1.7 ? 2 : away < 3.5 ? 4 : 8);

/** home: what the robot tells (ahead, left in m; faces in degrees, left positive), or null. Only the robot's own count is drawn here. */
export function drawHome(canvas, look, home, coming) {
  const { ctx, width, height } = fit(canvas), size = Math.min(width, height);
  if (size < 40) return;
  const middle = [width / 2, height / 2], radius = size / 2 - 2, has = home && home.ahead !== null, reach = reachOf(has ? Math.hypot(home.ahead, home.left) : 0);
  Object.assign(ctx, { strokeStyle: look['chart-grid'], lineWidth: 1 });
  for (let ring = 0.5; ring <= reach; ring += reach > 2 ? 1 : 0.5) { ctx.beginPath(); ctx.arc(middle[0], middle[1], radius * ring / reach, 0, 2 * Math.PI); ctx.stroke(); }
  Object.assign(ctx, { fillStyle: look['chart-axis'], font: `11px ${look.font}`, textBaseline: 'top', textAlign: 'left' });
  ctx.fillText(`${reach} m`, middle[0] + 3, middle[1] - radius + 1);
  Object.assign(ctx, { strokeStyle: look.safe, lineWidth: 2 });      // home: a square, with the direction it began in
  ctx.strokeRect(middle[0] - 5, middle[1] - 5, 10, 10);
  ctx.beginPath(); ctx.moveTo(middle[0], middle[1] - 5); ctx.lineTo(middle[0], middle[1] - 16); ctx.stroke();
  if (!has) return;
  const at = [middle[0] + clamp(-home.left / reach, -1, 1) * radius, middle[1] + clamp(-home.ahead / reach, -1, 1) * radius];
  Object.assign(ctx, { strokeStyle: coming ? look['gauge-symbol'] : look['chart-axis'], lineWidth: coming ? 2 : 1 });
  ctx.setLineDash(coming ? [] : [2, 2]);
  ctx.beginPath(); ctx.moveTo(at[0], at[1]); ctx.lineTo(middle[0], middle[1]); ctx.stroke();
  ctx.setLineDash([]);
  ctx.fillStyle = look['gauge-symbol'];
  ctx.beginPath(); ctx.arc(at[0], at[1], 5, 0, 2 * Math.PI); ctx.fill();
  if (home.faces !== null) {
    const turned = home.faces * DEG;                                    // left is counter-clockwise, seen from above
    Object.assign(ctx, { strokeStyle: look['gauge-symbol'], lineWidth: 2 });
    ctx.beginPath(); ctx.moveTo(at[0], at[1]); ctx.lineTo(at[0] - 16 * Math.sin(turned), at[1] - 16 * Math.cos(turned)); ctx.stroke();
  }
}

/** The simulated room from above: ahead is up, the robot's left is left. room: half [ahead, left], carpetFrom, tape. state: place, path, home [x, y, faces], atWall. */
export function drawRoom(canvas, look, room, state) {
  const { ctx, width, height } = fit(canvas), scale = Math.min((width - 16) / (2 * room.half[1]), (height - 16) / (2 * room.half[0])), middle = [width / 2, height / 2];
  const at = (x, y) => [middle[0] - y * scale, middle[1] - x * scale];
  const [l, t] = at(room.half[0], room.half[1]), [r, b] = at(-room.half[0], -room.half[1]);
  ctx.fillStyle = look.pad;
  ctx.fillRect(l, t, r - l, b - t);
  const edge = at(0, room.carpetFrom)[0];                               // the carpet beside the floor
  ctx.fillStyle = look['gauge-ground'];
  ctx.fillRect(l, t, edge - l, b - t);
  Object.assign(ctx, { strokeStyle: look['chart-grid'], lineWidth: 1 });
  for (let m = Math.ceil(-room.half[0]); m <= room.half[0]; m++) { const y = at(m, 0)[1]; ctx.beginPath(); ctx.moveTo(l, y); ctx.lineTo(r, y); ctx.stroke(); }
  for (let m = Math.ceil(-room.half[1]); m <= room.half[1]; m++) { const x = at(0, m)[0]; ctx.beginPath(); ctx.moveTo(x, t); ctx.lineTo(x, b); ctx.stroke(); }
  Object.assign(ctx, { strokeStyle: look['gauge-tick'], lineWidth: 1 });
  ctx.setLineDash([3, 3]);
  ctx.beginPath(); ctx.moveTo(edge, t); ctx.lineTo(edge, b); ctx.stroke();
  ctx.setLineDash([]);
  Object.assign(ctx, { strokeStyle: state.atWall ? look.caution : look['gauge-tick'], lineWidth: state.atWall ? 3 : 2 });
  ctx.strokeRect(l, t, r - l, b - t);
  Object.assign(ctx, { fillStyle: look['text-2'], font: `11px ${look.font}`, textBaseline: 'top', textAlign: 'left' });
  if (width >= 150) ctx.fillText('carpet', l + 4, t + 3);
  if (state.path.length > 1) {
    Object.assign(ctx, { strokeStyle: look['chart-axis'], lineWidth: 1, lineJoin: 'round' });
    ctx.beginPath();
    state.path.forEach(([x, y], i) => { const p = at(x, y); if (i) ctx.lineTo(p[0], p[1]); else ctx.moveTo(p[0], p[1]); });
    const p = at(state.place.x, state.place.y);
    ctx.lineTo(p[0], p[1]);
    ctx.stroke();
  }
  if (state.home) {
    const [hx, hy] = at(state.home[0], state.home[1]), faces = state.home[2] * DEG;
    Object.assign(ctx, { strokeStyle: look.safe, lineWidth: 2 });
    ctx.strokeRect(hx - 4, hy - 4, 8, 8);
    ctx.beginPath(); ctx.moveTo(hx, hy); ctx.lineTo(hx - 13 * Math.sin(faces), hy - 13 * Math.cos(faces)); ctx.stroke();
  }
  const p = at(state.place.x, state.place.y), faces = state.place.faces * DEG;
  ctx.fillStyle = look['gauge-symbol'];
  ctx.beginPath(); ctx.arc(p[0], p[1], 5, 0, 2 * Math.PI); ctx.fill();
  Object.assign(ctx, { strokeStyle: look['gauge-symbol'], lineWidth: 2 });
  ctx.beginPath(); ctx.moveTo(p[0], p[1]); ctx.lineTo(p[0] - 16 * Math.sin(faces), p[1] - 16 * Math.cos(faces)); ctx.stroke();
}

/** The sideways lean on a disc with a horizon, seen from behind, and on a scale above it: degree for degree, nothing enlarged. safe and held: the app's and the firmware's stop, degrees. */
export function drawGauge(canvas, look, lean, safe, held) {
  const { ctx, width, height } = fit(canvas), c = [width / 2, height * 0.6], r = Math.min(width * 0.34, height * 0.36), most = 45;
  const polar = (radius, deg) => [c[0] + radius * Math.sin(deg * DEG), c[1] - radius * Math.cos(deg * DEG)];
  const arc = (radius, from, to) => { ctx.beginPath(); ctx.arc(c[0], c[1], radius, (from - 90) * DEG, (to - 90) * DEG); ctx.stroke(); };
  ctx.save();
  ctx.beginPath(); ctx.arc(c[0], c[1], r, 0, 2 * Math.PI); ctx.clip();
  ctx.fillStyle = look['gauge-sky']; ctx.fillRect(c[0] - r, c[1] - r, 2 * r, 2 * r);
  const ground = c[1] + r * 0.52;
  ctx.fillStyle = look['gauge-ground']; ctx.fillRect(c[0] - r, ground, 2 * r, r);
  Object.assign(ctx, { strokeStyle: look['gauge-horizon'], lineWidth: 1.5 });
  ctx.beginPath(); ctx.moveTo(c[0] - r, ground); ctx.lineTo(c[0] + r, ground); ctx.stroke();
  ctx.translate(c[0], ground);
  ctx.rotate(-clamp(lean, -90, 90) * DEG);                              // plus is to its left, and from behind its left is the viewer's left: the top goes left
  Object.assign(ctx, { strokeStyle: look['gauge-symbol'], fillStyle: look['gauge-symbol'], lineWidth: 4, lineCap: 'round' });
  ctx.beginPath(); ctx.arc(0, 0, 3, 0, 2 * Math.PI); ctx.fill();
  ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, -r * 0.95); ctx.moveTo(-r * 0.3, -r * 0.95); ctx.lineTo(r * 0.3, -r * 0.95); ctx.stroke();
  ctx.beginPath(); ctx.arc(0, -r * 0.5, r * 0.2, 0, 2 * Math.PI); ctx.stroke();
  ctx.restore();
  Object.assign(ctx, { strokeStyle: look['gauge-rim'], lineWidth: 1 });
  ctx.beginPath(); ctx.arc(c[0], c[1], r, 0, 2 * Math.PI); ctx.stroke();
  const scale = r + 14;
  Object.assign(ctx, { lineWidth: 6, lineCap: 'butt', strokeStyle: look.caution });
  arc(scale, -held, held);
  ctx.strokeStyle = look.safe;
  arc(scale, -safe, safe);
  Object.assign(ctx, { strokeStyle: look['gauge-tick'], lineWidth: 1, fillStyle: look['text-2'], font: `11px ${look.font}`, textAlign: 'center', textBaseline: 'alphabetic' });
  for (let deg = -most; deg <= most; deg += 15) {
    const [a, b] = [polar(scale + 6, deg), polar(scale + 12, deg)];
    ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
    if (deg % 30 === 0) { const p = polar(scale + 22, deg); ctx.fillText(`${Math.abs(deg)}°`, p[0], p[1] + 4); }
  }
  const tip = polar(scale - 4, clamp(-lean, -most, most)), [la, lb] = [polar(scale + 10, clamp(-lean, -most, most) - 4), polar(scale + 10, clamp(-lean, -most, most) + 4)];
  ctx.fillStyle = look['gauge-symbol'];
  ctx.beginPath(); ctx.moveTo(tip[0], tip[1]); ctx.lineTo(la[0], la[1]); ctx.lineTo(lb[0], lb[1]); ctx.closePath(); ctx.fill();
}

/** The index of the first reading at or after a time. times: { count, get(i) }, rising. */
function firstAt(times, from) {
  let lo = 0, hi = times.count;
  while (lo < hi) { const mid = (lo + hi) >> 1; if (times.get(mid) < from) lo = mid + 1; else hi = mid; }
  return lo;
}

/** One line through every reading from one time to another: for each pixel the first, the least, the most and the last of its readings, in that order. */
function trace(ctx, times, values, from, to, x0, x1, y) {
  const first = firstAt(times, from), per = (x1 - x0) / (to - from);
  let column = -1, lo = 0, hi = 0, last = 0, begun = false;
  ctx.beginPath();
  const flush = () => {
    if (column < 0) return;
    const x = x0 + column + 0.5;
    if (lo !== hi) { ctx.lineTo(x, y(lo)); ctx.lineTo(x, y(hi)); }
    ctx.lineTo(x, y(last));
  };
  for (let i = first; i < times.count; i++) {
    const t = times.get(i);
    if (t > to) break;
    const v = values.get(i), now = Math.floor((t - from) * per);
    if (now !== column) {
      flush();
      column = now;
      lo = hi = v;
      const x = x0 + column + 0.5;
      if (begun) ctx.lineTo(x, y(v)); else { ctx.moveTo(x, y(v)); begun = true; }
    } else { if (v < lo) lo = v; if (v > hi) hi = v; }
    last = v;
  }
  flush();
  ctx.stroke();
}

/** The least and the most of the readings between two times. */
function rangeOf(times, values, from, to) {
  let lo = Infinity, hi = -Infinity;
  for (let i = firstAt(times, from); i < times.count && times.get(i) <= to; i++) { const v = values.get(i); if (v < lo) lo = v; if (v > hi) hi = v; }
  return [lo, hi];
}

/**
 * A chart of the last so many seconds. chart: times, series [{ values, colour }], now, span, least (the range is at least ± this, or [lo, hi]), step (the range
 * grows by this), band [lo, hi] or null, lines [{ at, colour, dashed }], digits.
 */
export function drawChart(canvas, look, chart) {
  const { ctx, width, height } = fit(canvas), left = 36, bottom = 16, top = 6, x0 = left, x1 = width - 4, y0 = top, y1 = height - bottom, from = chart.now - chart.span;
  let lo = -chart.least, hi = chart.least;
  for (const s of chart.series) { const [a, b] = rangeOf(chart.times, s.values, from, chart.now); if (a < lo) lo = a; if (b > hi) hi = b; }
  const every = chart.step * Math.max(1, Math.ceil((hi - lo) / chart.step / 6));     // at most six lines, each on a round number
  lo = Math.floor(lo / every) * every; hi = Math.ceil(hi / every) * every;
  const y = v => y0 + (hi - v) / (hi - lo) * (y1 - y0);
  if (chart.band) { ctx.fillStyle = look['chart-band']; ctx.fillRect(x0, y(Math.min(hi, chart.band[1])), x1 - x0, y(Math.max(lo, chart.band[0])) - y(Math.min(hi, chart.band[1]))); }
  Object.assign(ctx, { strokeStyle: look['chart-grid'], lineWidth: 1, fillStyle: look['text-2'], font: `11px ${look.font}`, textAlign: 'right', textBaseline: 'middle' });
  for (let v = lo; v <= hi + 1e-9; v += every) {
    const py = Math.round(y(v)) + 0.5;
    ctx.beginPath(); ctx.moveTo(x0, py); ctx.lineTo(x1, py); ctx.stroke();
    ctx.fillText(String(Math.round(v * 10) / 10), x0 - 6, py);
  }
  for (const line of chart.lines ?? []) {
    if (line.at <= lo || line.at >= hi) continue;
    Object.assign(ctx, { strokeStyle: line.colour, lineWidth: 1 });
    ctx.setLineDash(line.dashed ? [4, 3] : []);
    ctx.beginPath(); ctx.moveTo(x0, Math.round(y(line.at)) + 0.5); ctx.lineTo(x1, Math.round(y(line.at)) + 0.5); ctx.stroke();
    ctx.setLineDash([]);
  }
  Object.assign(ctx, { strokeStyle: look['chart-axis'], lineWidth: 1 });
  ctx.beginPath(); ctx.moveTo(x0, Math.round(y(0)) + 0.5); ctx.lineTo(x1, Math.round(y(0)) + 0.5); ctx.stroke();
  Object.assign(ctx, { textBaseline: 'alphabetic', textAlign: 'left' });
  ctx.fillText(chart.startText ?? `${chart.span} s ago`, x0, height - 3);
  ctx.textAlign = 'right';
  ctx.fillText(chart.nowText ?? 'now', x1, height - 3);
  if (chart.mark !== undefined) {
    const px = Math.round(x0 + (chart.mark - from) / chart.span * (x1 - x0)) + 0.5;
    ctx.beginPath(); ctx.moveTo(px, y0); ctx.lineTo(px, y1); ctx.stroke();
  }
  ctx.save();
  ctx.beginPath(); ctx.rect(x0, y0 - 2, x1 - x0, y1 - y0 + 4); ctx.clip();
  Object.assign(ctx, { lineWidth: 1.5, lineJoin: 'round' });
  for (const s of chart.series) { ctx.strokeStyle = s.colour; trace(ctx, chart.times, s.values, from, chart.now, x0, x1, y); }
  ctx.restore();
}

/** A small line of the last so many seconds, on a scale of ± full. */
export function drawSpark(canvas, look, times, values, now, span, full, colour) {
  const { ctx, width, height } = fit(canvas), [a, b] = rangeOf(times, values, now - span, now), most = Math.max(full, Math.abs(a) === Infinity ? 0 : Math.abs(a), Math.abs(b) === Infinity ? 0 : Math.abs(b));
  const y = v => height / 2 - v / most * (height / 2 - 2);
  Object.assign(ctx, { strokeStyle: look['chart-grid'], lineWidth: 1 });
  ctx.beginPath(); ctx.moveTo(0, Math.round(height / 2) + 0.5); ctx.lineTo(width, Math.round(height / 2) + 0.5); ctx.stroke();
  Object.assign(ctx, { strokeStyle: colour, lineWidth: 1.5, lineJoin: 'round' });
  trace(ctx, times, values, now - span, now, 0, width, y);
  return [a, b];
}

/**
 * A whole recording in three lanes, with the moment that shows. lanes: [{ name, series [{ values, colour }], least }]; all: every reading's time; on [from, to]:
 * the motors were on; marks [[text, from, to]]. Says where its time axis is, for the pointer.
 */
export function drawTimeline(canvas, look, { times, lanes, start, end, now, on, marks }) {
  const { ctx, width, height } = fit(canvas), x0 = 4, x1 = width - 4, top = 16, bottom = 16, lane = (height - top - bottom) / lanes.length, x = t => x0 + (t - start) / (end - start) * (x1 - x0);
  ctx.fillStyle = look['chart-band'];
  ctx.fillRect(x(on[0]), top, x(Math.min(end, on[1])) - x(on[0]), height - top - bottom);
  ctx.fillStyle = look['text-3'];
  for (const [, from, to] of marks) ctx.fillRect(x(from), 6, Math.max(1.5, x(to) - x(from)), 4);
  lanes.forEach((l, i) => {
    const y0 = top + i * lane, mid = y0 + lane / 2;
    let most = l.least;
    for (const s of l.series) { const [a, b] = rangeOf(times, s.values, start, end); most = Math.max(most, Math.abs(a), Math.abs(b)); }
    Object.assign(ctx, { strokeStyle: look['chart-grid'], lineWidth: 1 });
    ctx.beginPath(); ctx.moveTo(x0, Math.round(mid) + 0.5); ctx.lineTo(x1, Math.round(mid) + 0.5); ctx.stroke();
    ctx.save();
    ctx.beginPath(); ctx.rect(x0, y0, x1 - x0, lane); ctx.clip();
    Object.assign(ctx, { lineWidth: 1.2, lineJoin: 'round' });
    for (const s of l.series) { ctx.strokeStyle = s.colour; trace(ctx, times, s.values, start, end, x0, x1, v => mid - v / most * (lane / 2 - 3)); }
    ctx.restore();
    Object.assign(ctx, { fillStyle: look['text-2'], font: `11px ${look.font}`, textAlign: 'left', textBaseline: 'top' });
    ctx.fillText(`${l.name} · ±${Math.ceil(most)}`, x0 + 2, y0 + 1);
  });
  Object.assign(ctx, { fillStyle: look['text-2'], font: `11px ${look.font}`, textBaseline: 'alphabetic', textAlign: 'left' });
  ctx.fillText(`${Math.round(start)} s`, x0, height - 3);
  ctx.textAlign = 'right';
  ctx.fillText(`${Math.round(end)} s`, x1, height - 3);
  Object.assign(ctx, { strokeStyle: look.ink, lineWidth: 2 });
  ctx.beginPath(); ctx.moveTo(x(now), 2); ctx.lineTo(x(now), height - bottom + 2); ctx.stroke();
  return { x0, x1 };
}
