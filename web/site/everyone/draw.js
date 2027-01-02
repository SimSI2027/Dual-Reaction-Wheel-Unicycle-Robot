// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// The flat pictures of this page: plain SVG, the robot drawn from its own sizes (model/dimensions.json, in mm). Colours come from the style sheet.

export const DEG = Math.PI / 180;
export const number = (value, digits = 0) => value.toLocaleString('en', { minimumFractionDigits: digits, maximumFractionDigits: digits }).replace('-', '−');
export const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

export const add = (parent, name, attributes = {}, text) => {
  const one = document.createElementNS('http://www.w3.org/2000/svg', name);
  for (const [key, value] of Object.entries(attributes)) one.setAttribute(key, value);
  if (text !== undefined) one.textContent = text;
  parent.append(one);
  return one;
};
export const set = (one, attributes) => { for (const [key, value] of Object.entries(attributes)) one.setAttribute(key, value); };
const shape = points => points.map(([x, y]) => `${x},${-y}`).join(' ');

/** An arrow that can be moved: to(x1, y1, x2, y2). Shorter than its head it is not drawn. */
export const arrow = (parent, look, width = 4) => {
  const all = add(parent, 'g', { class: `arrow ${look}` }), line = add(all, 'line', { 'stroke-width': width, 'stroke-linecap': 'round' }), head = add(all, 'polygon');
  return {
    node: all,
    to(x1, y1, x2, y2) {
      const long = Math.hypot(x2 - x1, y2 - y1), size = Math.min(width * 3.2, long * 0.7), [ux, uy] = long ? [(x2 - x1) / long, (y2 - y1) / long] : [0, 0], bx = x2 - ux * size, by = y2 - uy * size;
      all.toggleAttribute('hidden', long < 3);
      all.style.display = long < 3 ? 'none' : '';
      set(line, { x1, y1, x2: bx, y2: by });
      head.setAttribute('points', `${x2},${y2} ${bx - uy * size * 0.55},${by + ux * size * 0.55} ${bx + uy * size * 0.55},${by - ux * size * 0.55}`);
    },
  };
};

const wheel = (parent, r) => {
  add(parent, 'circle', { class: 'tyre', cx: 0, cy: -r, r });
  add(parent, 'circle', { class: 'rim', cx: 0, cy: -r, r: 0.7 * r });
  const marks = add(parent, 'g');
  for (let i = 0; i < 3; i++) add(marks, 'line', { class: 'spoke', x1: 0, y1: 0, x2: 0.66 * r * Math.sin(i * 120 * DEG), y2: -0.66 * r * Math.cos(i * 120 * DEG) });
  return turns => marks.setAttribute('transform', `translate(0 ${-r}) rotate(${(turns % 1) * 360})`);
};

/** From its right side: forward is to the right. pose({ x, lean, turns }): where its wheel stands, degrees, turns of the drive wheel. */
export const fromSide = (parent, floor, scale) => {
  const all = add(parent, 'g', { class: 'robot' }), body = add(all, 'g', { class: 'body' }), under = add(all, 'g', { class: 'wheel' });
  const turn = wheel(under, 33);
  add(body, 'polygon', { class: 'plate', points: shape([[-41, 23], [41, 23], [77, 49], [77, 145], [43, 179], [-17, 179], [-17, 137], [-77, 137], [-77, 49]]) });
  for (const way of [1, -1]) {                                          // the two reaction wheels, seen on their edge: their tops lean together like a roof
    const t = 30 * DEG, [ax, az, cx, cz] = [-way * Math.sin(t) * 47.5, Math.cos(t) * 47.5, Math.cos(t) * 3.4, way * Math.sin(t) * 3.4], x = way * 31;
    add(body, 'polygon', { class: 'disc', points: shape([[x + ax + cx, 89 + az + cz], [x + ax - cx, 89 + az - cz], [x - ax - cx, 89 - az - cz], [x - ax + cx, 89 - az + cz]]) });
  }
  all.insertBefore(under, body);
  return { node: all, pose({ x, lean = 0, turns = 0 }) { set(under, { transform: `translate(${x} ${floor}) scale(${scale})` }); set(body, { transform: `translate(${x} ${floor}) rotate(${lean}) scale(${scale})` }); turn(turns); } };
};

/** From behind: its left is on the left. lean: degrees to the left. */
export const fromBehind = (parent, floor, scale) => {
  const all = add(parent, 'g', { class: 'robot' });
  add(all, 'polygon', { class: 'tyre', points: shape([[-8.5, 5], [-4.5, 0], [4.5, 0], [8.5, 5], [8.5, 61], [4.5, 66], [-4.5, 66], [-8.5, 61]]) });
  add(all, 'ellipse', { class: 'disc', cx: 0, cy: -89, rx: 47.5, ry: 41.1 });
  for (const side of [-1, 1]) add(all, 'rect', { class: 'plate', x: side * 14 - 1.5, y: -179, width: 3, height: 156 });
  add(all, 'rect', { class: 'plate', x: -28, y: -156, width: 56, height: 6 });
  return { node: all, pose({ x, lean = 0 }) { set(all, { transform: `translate(${x} ${floor}) rotate(${-lean}) scale(${scale})` }); } };
};

/** A motorcycle and its rider from behind, as tall as the robot is. */
export const motorcycle = (parent, floor, scale) => {
  const all = add(parent, 'g', { class: 'robot' });
  add(all, 'rect', { class: 'tyre', x: -9, y: -62, width: 18, height: 62, rx: 8 });
  add(all, 'path', { class: 'plate', d: 'M-22 -58 L22 -58 L27 -84 L16 -98 L-16 -98 L-27 -84 Z' });
  add(all, 'path', { class: 'spoke bar', d: 'M-46 -112 L-30 -116 M46 -112 L30 -116', fill: 'none' });
  add(all, 'path', { class: 'rider', d: 'M-15 -94 C-26 -120 -27 -138 -17 -148 L17 -148 C27 -138 26 -120 15 -94 Z M-18 -144 C-36 -138 -42 -124 -44 -112 L-36 -110 C-33 -122 -28 -130 -18 -132 Z M18 -144 C36 -138 42 -124 44 -112 L36 -110 C33 -122 28 -130 18 -132 Z' });
  add(all, 'circle', { class: 'rider', cx: 0, cy: -165, r: 15 });
  return { node: all, pose({ x, lean = 0 }) { set(all, { transform: `translate(${x} ${floor}) rotate(${-lean}) scale(${scale})` }); } };
};

export const ground = (parent, floor, from, to) => add(parent, 'line', { class: 'floor', x1: from, x2: to, y1: floor, y2: floor });
