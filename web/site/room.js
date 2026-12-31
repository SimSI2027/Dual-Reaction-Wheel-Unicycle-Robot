// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// A room round the simulated robot, and the app's roam. Nothing here is a control law: the cushions push the body, and the roam sends the commands the app sends.
import { COUNTS, DIRECTIONS, FLAGS, ROLLS, STEP, UNIT } from './robot.js';

const DEG = Math.PI / 180;
/**
 * A floor like the one of the flights: 4 m long, 2 m wide, cushions on its walls. middle: m ahead of where the robot begins, so the wall ahead is 1.1 m away.
 * body: from where the wheel stands to where the robot touches a cushion.
 */
export const ROOM = { long: 4, wide: 2, middle: -0.9, body: 0.1 };
const REACH = [ROOM.long / 2 - ROOM.body, ROOM.wide / 2 - ROOM.body];
const CUSHION = 3000;            // a cushion pushes the body back with so many deg/s2 for each metre it is pressed in, and an eighth of that for each m/s (scenario.py, "room")
export const LEGS = [8, 2.5];    // the roam's legs, seconds: along the floor and across it, as the app's
const WAITS = { settle: 2.5, turn: 0.4, rest: 1.5, wheels: 60 };  // and its waits, seconds; a turn is asked for with the reaction wheels below 60

/** Where the wheel is after a step: place is m ahead and m to the right of where it began; turned: turns of the drive wheel in that step. */
export function roll(place, turned, heading) {
  place[0] += turned * ROLLS * Math.cos(heading * DEG);
  place[1] -= turned * ROLLS * Math.sin(heading * DEG);
}

/** What the cushions do to the body in the next step: deg/s2 front to back, 0 if it touches none. Each pushes it back into the room, whichever way it faces. */
export function cushions(robot, place) {
  const at = [place[0] - ROOM.middle, -place[1]], faces = robot.heading * DEG, way = [Math.cos(faces), Math.sin(faces)];
  const speed = robot.view[5] / COUNTS.drive * ROLLS / STEP;
  let push = 0;
  for (const i of [0, 1]) {
    const deep = Math.abs(at[i]) - REACH[i];
    if (deep > 0) {
      const out = way[i] * Math.sign(at[i]);   // how much of "ahead" points out of the room
      push -= (CUSHION * deep + CUSHION / 8 * Math.max(0, speed * out)) * out;
    }
  }
  return push;
}

/** A roam that begins at second t: it drives off at once. */
export const roams = t => ({ state: 'rest', since: t - WAITS.rest, leg: 0, until: 0 });

/**
 * The app's roam, one step: forward until the firmware says the drive ended by itself (a wall, or its reaction wheels are used up) or the leg's time is over,
 * then a quarter turn to the left, and again. Says what to send now: 'release', 'turn', 'forward', or nothing.
 */
export function wander(roam, robot, t) {
  const ended = (robot.flags & FLAGS.bumped) !== 0, turning = (robot.flags & FLAGS.turning) !== 0;
  const wheels = Math.max(Math.abs(robot.view[3]), Math.abs(robot.view[4])) / UNIT;
  if (roam.state === 'drive' && (ended || t >= roam.until)) {
    Object.assign(roam, { state: 'settle', since: t });
    return 'release';
  }
  if (roam.state === 'settle' && t - roam.since > WAITS.settle && !ended && wheels < WAITS.wheels && Math.abs(robot.view[5]) < 2) {
    Object.assign(roam, { state: 'turn', since: t });
    return 'turn';
  }
  if (roam.state === 'turn' && t - roam.since > WAITS.turn && !turning) Object.assign(roam, { state: 'rest', since: t, leg: roam.leg + 1 });
  else if (roam.state === 'rest' && t - roam.since > WAITS.rest) {
    Object.assign(roam, { state: 'drive', until: t + LEGS[roam.leg % 2] });
    return 'forward';
  }
  return null;
}

/**
 * Flight 4's first run (docs/firmware/history/FLIGHT-4.md, "out and back"): stand, six laps of 83 cm out and back with a half turn at each end, the two of
 * a lap opposite ways and the laps taking turns, then "come home" and five seconds of standing. As the app's pattern plays it (firmware/scripts/motion.py).
 */
export const LAPS = { laps: 6, quarters: 16, metres: 16 * ROLLS / 4, stand: 6, rest: 2, end: 5 };
export const flies = t => ({
  steps: [['stand', LAPS.stand], ...Array.from({ length: LAPS.laps }, (_, i) => (i % 2 ? -1 : 1)).flatMap(way => [['go'], ['stand', LAPS.rest], ['turn', 180 * way], ['go'], ['stand', LAPS.rest], ['turn', -180 * way]]), ['home'], ['stand', LAPS.end]],
  at: 0, since: t, sent: false, seen: false, released: null, from: null, over: null,
});

/**
 * One step of that run. byDistance: the firmware has the drive by distance (2.7.0 on); an older one gets the stick held forward until the wheel has
 * rolled the way less what it rolls in 0.8 s at its speed (what 2.7.0 itself counts with), the nearest it can be asked for.
 * Says what to send now: ['go', quarters], ['forward'], ['release'], ['turn', degrees], ['home'], or nothing. flight.over: the second it ended.
 */
export function lap(flight, robot, t, place, byDistance) {
  const step = flight.steps[flight.at];
  if (!step) return null;
  const next = () => { Object.assign(flight, { at: flight.at + 1, since: t, sent: false, seen: false, released: null }); if (flight.at >= flight.steps.length) flight.over = t; };
  const turning = (robot.flags & FLAGS.turning) !== 0, homing = (robot.flags & FLAGS.homing) !== 0;   // homing: the flag of "come home" and of a drive by distance
  const [what, how] = step;
  if (what === 'stand') { if (t - flight.since >= how) next(); return null; }
  if (!flight.sent) {
    flight.sent = true;
    if (what === 'go') { flight.from = [...place]; return byDistance ? ['go', LAPS.quarters] : ['forward']; }
    return what === 'turn' ? ['turn', how] : ['home'];
  }
  if (what === 'go') {
    const gone = Math.hypot(place[0] - flight.from[0], place[1] - flight.from[1]);
    if (!byDistance && robot.direction === DIRECTIONS.forward) {
      const speed = Math.abs(robot.view[5]) / COUNTS.drive * ROLLS / STEP;
      if (gone + 0.8 * speed >= LAPS.metres || (robot.flags & FLAGS.bumped) !== 0 || t - flight.since > 12) { flight.released = t; return ['release']; }
    } else if (!byDistance) {
      if (t - (flight.released ?? flight.since) > 1) next();                 // the stick is released: a second to come to a stand
    } else {                                                               // as the app's pattern: over when the flag was seen and is off again
      flight.seen ||= homing;
      if (flight.seen ? !homing : t - flight.since > 12) next();
    }
  } else if (what === 'turn') {
    if (t - flight.since > 0.4 && !turning) next();
  } else if (t - flight.since > 0.5 && !homing) next();
  return null;
}

/** What the roam sends, as the robot's own commands. */
export const SENDS = { release: robot => robot.drive(DIRECTIONS.none), turn: robot => robot.turn(90), forward: robot => robot.drive(DIRECTIONS.forward) };
