// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// What the Balance Control app does with a robot, around the simulated one: a run with its stops, the turn buttons, "Come home", a flight pattern, the flight
// that runs itself, and a pair of simulated hands. The robot is ../robot.js: the open firmware in WebAssembly on the fitted model. Nothing here is a control law
// and nothing moves the body but the firmware's own motor commands, the room's walls and a push that is asked for.
// The app's rules are taken from its sources (app/src/BalanceControl.Core/Safety): SafetyController.Pattern.cs, .Flight.cs, .Home.cs, .Distance.cs, .Gap.cs, TestPattern.cs; the room and
// the order of a step from the firmware's own rehearsal of flight 3 (firmware/scripts/room.py, firmware/tests/model/scenario.py). No window is needed: node plays it too.
import { AGREES, GyroCalibration, WORDS, percent, scaleText } from './gyro.js';
import { COUNTS, DIRECTIONS, FLAGS, REASONS, ROLLS, STEP, UNIT } from '../robot.js';

const DEG = Math.PI / 180;
const METRE = ROLLS / COUNTS.drive;      // metres for one count of the drive wheel
const HANDS = 6;                         // seconds the hands hold it while its firmware settles, before the first picture
const IN_HANDS = 0.5;                    // the hands open this long after the motors came on (the app says "let go" once a wheel turns)
const REFUSED_AFTER = 11;                // the app calls a start refused only after this (2.4.0 waits up to 10 s for its moment)
export const LIMITS = { lean: 8, wheel: 100, warn: 60, runs: [3, 10, 30, 60, 120, 420], lying: 45, firmware: [90, 100, 110], drive: 25, turnHeld: 0.6, turnGained: 30, turnReady: 80 };
export const SCALES = { wheel: 120, drive: 50, commandWheel: 3500, commandDrive: 6000 };   // IDeviceProfile.cs, WheelMotion.cs
/** The owner's room, rebuilt (room.py): 3 m of hard floor the way the robot faces, 2.4 m wide, hard walls, and on its left a carpet 1 m wide with a ridge at its edge. */
export const ROOM = { long: 3.0, floor: 2.4, carpet: 1.0, body: 0.1, hard: 12.0, resist: 1.5, ridge: 14.0, edge: 0.03, holds: 150, leans: 4.0, stiff: 2000, damps: 60 };
const WIDE = ROOM.floor + ROOM.carpet;
export const HALF = [ROOM.long / 2, WIDE / 2];                    // the walls, from the room's middle: ahead and to the left
const REACH = [HALF[0] - ROOM.body, HALF[1] - ROOM.body];         // where the wheel stands when the body touches
export const CARPET_FROM = WIDE / 2 - ROOM.carpet;                // the carpet's edge, to the left of the room's middle
export const TAPE = [0, -ROOM.carpet / 2];                        // where every run begins: the middle of the hard floor
export const TURN_LAWS = ['soft', 'brisk', 'brisk', 'brisk'], DRIVE_LAWS = ['walk', 'dash', 'run on its line', 'run at its speed'];
export const lawText = laws => `turns ${TURN_LAWS[laws >> 4]}, drives ${DRIVE_LAWS[laws & 15]}`;
const NOTES = { 1: 'The laws are chosen', 2: 'It felt a wall and let go', 3: 'It rolled back and stands', 4: 'The run that keeps its speed lets its heading go', 5: 'A drive ended by itself: its reaction wheels are used up' };
/** The later notes in the app's words (TelemetryPacket.cs): a drive by distance is over, touched from the side, what is upright was learnt, the link is back. */
const ENDED = [[1, 'a turn'], [2, 'a drive by distance'], [4, 'its way home'], [8, 'a direction that was held']];
const told = (what, a, b) => (what === 9 ? `Drove ${(Math.abs(a) / 10).toFixed(1)} cm ${a < 0 ? 'back' : 'forward'}, stands ${(Math.abs(b) / 10).toFixed(1)} cm beside its line.`
  : what === 10 ? (a === 0 ? `Touched from the side in a drive, ${(Math.abs(b) / 10).toFixed(1)}° off its heading.` : `Touched from the side in a turn: ${(Math.abs(a) / 10).toFixed(0)}° turned, ${(Math.abs(b) / 10).toFixed(0)}° to go.`)
    : what === 11 ? `Its sensor's misfit, learnt from its own turns: ${(a / 100).toFixed(2)} % of a turn front to back, ${(b / 100).toFixed(2)} % sideways.`
      : what === 12 ? `It was without a link for ${(a / 10).toFixed(1)} s and held its place; ${ENDED.filter(([bit]) => b & bit).map(([, words]) => words).join(' and ').replace(/^(?=.)/, 'it ended ') || 'nothing was under way'}.` : null);
export const has = (version, least) => version.localeCompare(least, undefined, { numeric: true }) >= 0;
/** What a firmware adds to the app's reaction wheel limits: 20 from 2.9.2 on, whose own stops are 110, 120 and 130 (UnicycleFirmware.MoreRoom; the owner's decision of 2026-12-27). */
export const roomOf = version => (has(version, '2.9.2') ? 20 : 0);

/** What the simulated gyro makes of a turn: it reads so much too little, and creeps so many degrees a second (as the Windows app's simulator has them). */
export const GYRO = { misses: 0.014, creeps: 0.004, shakes: 0.01 };
const FAST = 8;                          // steps between two readings of a calibration: 25 a second, as over Bluetooth

// ---- the patterns of flight 6, step for step as TestPattern.cs has them: protocol/flight-patterns.json holds both to the same steps (web/check.mjs) ------------
export const QUARTER = ROLLS / 4;        // metres in a quarter turn of the drive wheel: what "drive by distance" counts in
const stand = s => ({ stand: s }), laws = (t, d) => ({ law: (t << 4) | d }), turn = deg => ({ turn: deg }), dist = quarters => ({ dist: quarters });
/** In this step the app closes its own Bluetooth link once, for so many seconds, and sends nothing meanwhile. */
const away = (step, seconds) => ({ ...step, away: seconds });
const HOME = { home: 1 }, LEG = 16;
const lap = way => [dist(LEG), stand(2), turn(180 * way), dist(LEG), stand(2), turn(-180 * way)];
const sixteen = deg => [stand(6), laws(1, 1), ...Array(8).fill(turn(deg)), ...Array(8).fill(turn(-deg)), HOME, stand(5)];
export const FLIGHT_DAY = [
  { name: 'Flight 6: turns the same way', steps: sixteen(90) },
  { name: 'Flight 6: out and back', steps: [stand(6), laws(1, 1), ...[1, -1, 1, -1, 1, -1].flatMap(lap), HOME, stand(5)] },
  { name: 'Flight 6: eighth turns', steps: sixteen(45) },
  { name: 'Flight 6: half and full turns', steps: [stand(6), laws(1, 1), ...[180, -180, 360, -360, 180, -180, 360, -360].map(turn), HOME, stand(5)] },
];
/** What the day is approved with, typed once; it holds for that day (TestPattern.ApprovalFor). */
export const APPROVAL = 'I approve the flight day for';
export const sentenceFor = day => `${APPROVAL} ${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, '0')}-${String(day.getDate()).padStart(2, '0')}`;

// ---- shows, for fun: only orders the firmware takes, one after the other. What is seen is what it makes of them; nothing is drawn ahead of it. -----------------
export const SHOWS = [
  { id: 'square', show: true, name: 'A square', text: 'Four sides of 73 cm and four quarter turns to the left, then home.',
    steps: [stand(3), laws(1, 1), ...Array(4).fill([dist(14), stand(1), turn(90)]).flat(), HOME, stand(4)] },
  { id: 'dance', show: true, name: 'A dance', text: 'It looks left and right, steps to and fro, turns about twice, and bows.',
    steps: [stand(3), laws(1, 1), turn(45), turn(-90), turn(45), dist(5), dist(-5), turn(15), turn(-15), turn(-15), turn(15), turn(180), dist(6), turn(180), dist(6), turn(90), turn(-90), dist(3), dist(-3), HOME, stand(4)] },
  { id: 'eight', show: true, name: 'A figure of eight', text: 'Two loops with corners, one to the right and one to the left, that cross where it began.',
    steps: [stand(3), laws(1, 1), turn(45), ...Array(3).fill([dist(9), stand(1), turn(-90)]).flat(), dist(18), stand(1), turn(90), dist(9), stand(1), turn(90), dist(9), stand(1), turn(90), dist(9), stand(1), turn(-45), HOME, stand(4)] },
];
const moves = step => ('stand' in step ? `stand ${step.stand} s` : 'law' in step ? `laws: ${lawText(step.law)}` : 'turn' in step ? `${Math.abs(step.turn)}° ${step.turn > 0 ? 'left' : 'right'}`
  : 'dist' in step ? `${step.dist > 0 ? 'forward' : 'back'} ${(Math.abs(step.dist) * QUARTER * 100).toFixed(0)} cm` : 'come home');
export const stepText = step => (step.away ? `${moves(step)} (the app drops its link for ${step.away} s)` : moves(step));
const TURN_MOST = 75, HOME_ANSWER = 2.5, HOME_MOST = 110, HOME_SENDS = 4, HOME_NEAR = 0.10;
const BETWEEN = 0.2, DRIVE_ANSWER = 1, DRIVE_MOST = 75, DRIVE_SENDS = 5;                                        // SafetyController.Distance.cs
export const HOLDS = 63;
const WARNS = 60, REST_KNOWN = 12, TURN_LEFT_LEAST = 5, TURN_TRIES = 3, BACK_AT_ONCE = 1.5;          // SafetyController.Gap.cs; the last: how long connecting again takes
const DROP_IN_DRIVE = 0.4, DROP_IN_DRIVE_AFTER = 3, DROP_ON_WAY_HOME = 1.5;
export const BATTERY = { full: 24.0, arms: 23.1, stops: 22.2 };   // UnicycleProfile.cs: armed from here on; the robot's own stop, after 5 s
const KEPT = 60 / STEP;                  // every step of the last minute, for the charts

/** Random numbers from a seed: the same in the browser and in the check that flies the day again without one (web/look.mjs). */
export function seeded(seed) {
  let s = seed | 0;
  return () => { s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

/** A ring of numbers: the last so many, oldest first when read. */
class Ring {
  constructor(size) { this.data = new Float32Array(size); this.size = size; this.count = 0; this.at = 0; }
  push(v) { this.data[this.at] = v; this.at = (this.at + 1) % this.size; if (this.count < this.size) this.count++; }
  clear() { this.count = 0; this.at = 0; }
  /** The i-th of the kept, 0 the oldest. */
  get(i) { return this.data[(this.at - this.count + i + 2 * this.size) % this.size]; }
  get last() { return this.count ? this.get(this.count - 1) : 0; }
}

export class Session {
  /** robot: ../robot.js's Robot with today's firmware. random: 0 to 1, for the hands. */
  constructor(robot, random = Math.random, version = '3.1.1') {
    this.robot = robot;
    this.version = version;              // the firmware that runs in it: what the app may ask of it
    this.volts = BATTERY.full;
    this.approved = null;                // the day's sentence, as it was typed
    this.supervised = true;
    this.confirmed = false;              // the arming checklist was gone through in the dialog, for the next run
    this.next = null;                    // the show that begins once it stands
    this.runs = [];                      // the runs of this visit, the last first
    this.gap = null;                     // the link is lost: since when, until when, whether a stop is kept
    this.blind = null;                   // no readings arrive until then: the app waits them out
    this.random = random;
    this.clock = 0;                      // seconds of the simulation since the page came up: it stands still while the page does
    this.journal = [];                   // what the app's event log would hold
    this.said = [];                      // what the app says aloud in a flight
    this.onSay = null;
    this.limit = 420;                    // the run stops by itself after so many seconds
    this.keys = new Set();               // the directions held: forward, back, left, right
    this.frames = 0;
    this.lastFrame = null;
    this.flight = null;
    this.flightNote = null;
    this.patternNote = null;
    this.hands = { note: '', at: 0, next: null };
    this.series = Object.fromEntries(['t', 'roll', 'pitch', 'yaw', 'a', 'b', 'drive'].map(k => [k, new Ring(KEPT)]));
    this.seed = Math.floor(random() * 1e6) + 1;
    this.outcome = null;                 // the last run's end, kept until the next start
    this.attach(robot);
    this.standUp();
  }

  /** Another robot, or the same with another firmware (the Firmware page): the session goes on with it. */
  attach(robot, version = this.version) {
    this.robot = robot;
    this.version = version;
    robot.misses(GYRO.misses);
    robot.sent = (name, bytes) => this.framed(name, bytes);
  }

  // ---- words ----------------------------------------------------------------------------------------------------------------------------------------------
  log(severity, title, detail = '') {
    this.journal.push({ t: this.clock, severity, title, detail });
    if (this.journal.length > 2000) this.journal.splice(0, 500);
  }

  say(text) {
    this.said.push({ t: this.clock, text });
    if (this.said.length > 50) this.said.shift();
    this.log('say', 'Said aloud', text);
    this.onSay?.(text);
  }

  framed(name, bytes) {
    if (!this.pre) {
      this.frames++;
      const joystick = name === 'joystick' ? { 510: 'released', 270: 'forward', 90: 'back', 180: 'spin left', 0: 'spin right' }[this.robot.direction] : null;
      this.lastFrame = { name: joystick ?? name, hex: bytes.map(b => b.toString(16).toUpperCase().padStart(2, '0')).join(' '), t: this.clock };
      if (name !== 'joystick' || joystick !== this.lastJoystick) this.log('tx', `Sent: ${this.lastFrame.name}`, this.lastFrame.hex);
      if (name === 'joystick') this.lastJoystick = joystick;
    }
  }

  // ---- the hands --------------------------------------------------------------------------------------------------------------------------------------------
  /** Switched on and held upright on the tape by hands: a new run can begin. tilt: so far off its balance point, degrees sideways and front to back. */
  standUp(tilt) {
    const { robot, random } = this;
    tilt ??= [(random() < 0.5 ? -1 : 1) * (0.8 + 1.2 * random()), (random() < 0.5 ? -1 : 1) * (0.5 + 1.0 * random())];
    this.pre = true;
    this.gap = null;
    this.blind = null;
    robot.powerOn(++this.seed, tilt);
    robot.charge(this.volts);
    this.tilt = tilt;
    this.turnedByHand = 0;               // degrees the hands turned it about its axle's upright, for the calibration: the simulation's truth
    this.spun = null;
    for (let i = 0; i < HANDS / STEP; i++) robot.step();
    this.pre = false;
    this.tellScale();
    robot.turns = [0, 0, 0];
    this.began = robot.steps;
    this.phase = 'held';                 // held, asked (the start is sent, the hands still hold), running, down
    this.armed = true;
    this.asked = null;
    this.ranSince = null;
    this.stopSent = null;
    this.before = [0, 0, 0];
    this.pushed = -Infinity;
    this.peaks = [0, 0, 0];
    // the room: where the wheel stands from the room's middle, m ahead and m to the left, and which way it faces; a little off the tape, as hands put it
    this.at = [TAPE[0] + 0.06 * (random() - 0.5), TAPE[1] + 0.06 * (random() - 0.5)];
    this.heading0 = 6 * (random() - 0.5);
    this.yaw0 = robot.view[2];
    this.rolled = 0;
    this.atWall = 0;
    this.wallHits = 0;
    this.pitchBefore = robot.view[15];
    this.homeAt = [...this.at, this.heading0];   // where the hands let go: the truth; the robot keeps its own
    this.path = [[this.at[0], this.at[1]]];
    this.home = null;                    // what the robot tells of its home (its notes 6, 7 and 8): its own count
    this.homing = null;
    this.homeNote = null;
    this.driving = null;                 // a drive by distance under way: what was asked, and from where
    this.drivesTold = 0;
    this.turned = null;                  // the turn asked for last: by how much, from which heading
    this.rest = null;                    // what a lost link left of an order
    this.turnNote = null;
    this.spin = null;
    this.pattern = null;
    this.lawsInUse = 0;
    this.notes = 0;
    for (const ring of Object.values(this.series)) ring.clear();
    this.log('info', 'Stood up on the tape, held by hands', `${Math.abs(tilt[0]).toFixed(1)}° sideways and ${Math.abs(tilt[1]).toFixed(1)}° front to back off its balance point`);
  }

  call(what, ...how) { return this.robot[what](...how); }

  get seconds() { return (this.robot.steps - this.began) * STEP; }
  get running() { return this.phase === 'running'; }
  get ran() { return this.ranSince === null ? 0 : (this.endedAt ?? this.seconds) - this.ranSince; }
  /** The firmware's own reading of its lean, from the zeros in use: degrees sideways and front to back. */
  get lean() { return [this.robot.view[12], this.robot.view[13]]; }
  /** No reading arrives: the link is lost, or a fault holds the readings back. */
  get deaf() { return this.gap !== null || this.blind !== null || !this.robot.powered; }
  /** The lean the app heard last. */
  get heard() { return this.series.t.count ? [this.series.roll.last, this.series.pitch.last] : this.lean; }
  get wheels() { const { a, b, drive } = this.series; return [mean(a), mean(b), mean(drive)]; }
  /** Where the wheel truly stands and faces in the room: m ahead and m to the left of the room's middle, degrees to the left. */
  get place() { return { x: this.at[0], y: this.at[1], faces: this.robot.view[2] - this.yaw0 + this.heading0 + this.turnedByHand }; }

  /** The visitor's button "Let go": the start is asked for; the hands open once the motors are on. */
  letGo(hands = false) {
    if (this.phase !== 'held' || this.gyro || (this.flight && !hands)) return false;   // in a flight the simulated owner's hands do it
    const why = this.blocked;
    if (why) { this.outcome = null; this.patternNote = why; this.log('warn', 'Not started', why); return false; }
    this.armed = true;
    this.phase = 'asked';
    this.asked = this.seconds;
    this.outcome = null;
    this.patternNote = null;
    this.call('start');
    this.log('warn', 'Start asked', 'key 1; the hands hold it until a wheel turns');
    return true;
  }

  /** Why the app would not arm: null when it would. */
  get blocked() {
    return !this.supervised ? 'Supervised verification is off (Settings).' : !this.robot.powered ? 'The robot is switched off.'
      : this.volts < BATTERY.arms ? `The battery reads ${this.volts.toFixed(1)} V, below ${BATTERY.arms}. Charge it.` : null;
  }

  /** The arming dialog's list, checked now (SafetyController.Checks.cs). */
  get readiness() {
    const { robot } = this, on = robot.powered && !this.gap;
    return [
      { title: 'Connected', ok: on, detail: on ? 'The simulated unicycle, in this page.' : 'No link to the robot.' },
      { title: 'Telemetry live', ok: on && !this.blind, detail: on && !this.blind ? '200 readings a second, straight from the simulation.' : 'No readings.' },
      { title: 'Firmware read', ok: on, detail: `Open firmware ${this.version}.` },
      { title: 'Battery', ok: this.volts >= BATTERY.arms, detail: `${this.volts.toFixed(1)} V (6 cells)${this.volts >= BATTERY.arms ? '.' : `, below ${BATTERY.arms}. Charge the battery.`}` },
      { title: 'Supervised verification', ok: this.supervised, detail: this.supervised ? 'On.' : 'Off: switch it on under Settings.' },
      { title: 'Not running', ok: !this.running && this.phase !== 'asked', detail: this.running ? 'A run is on.' : 'Its motors are off.' },
      { title: 'Last stop confirmed', ok: !robot.running, detail: robot.running ? 'Its motors are still on.' : 'The unicycle acknowledged the last stop.' },
    ];
  }

  // ---- the Simulator page: hands, the switch, faults -------------------------------------------------------------------------------------------------------
  /** Hands lay it down: they let it go without a start, and it lies on its mat a moment later. */
  layDown() {
    if (this.running || this.phase === 'asked') return 'It is running: stop it first.';
    if (this.phase === 'held') { this.phase = 'down'; this.endedAt = this.seconds; this.armed = false; this.robot.letGo(); this.log('info', 'Laid down by simulated hands', 'its motors are off'); }
    return null;
  }

  /** The power switch on the robot. In a run it is the one stop that needs no link. */
  power(on) {
    const { robot } = this;
    if (robot.powered === on) return;
    this.log('warn', on ? 'Switched on' : 'Switched off', on ? 'its firmware begins anew' : 'the power switch: no motor, no firmware');
    if (!on) {
      if (this.flight) this.endFlight('the robot was switched off');
      if (this.running || this.phase === 'asked') { robot.letGo(); this.end('owner', 'The power switch.', 'the power switch'); }
      this.gap = null;
      robot.link(true);
      this.armed = false;
    }
    robot.power(on);
  }

  charge(volts) {
    this.volts = volts;
    this.robot.charge(volts);
    this.log('info', `The simulated battery reads ${volts.toFixed(1)} V`, `armed from ${BATTERY.arms} V; the robot's own stop at ${BATTERY.stops} V for 5 s`);
  }

  /** Its own start button: no arming, no app. The firmware's own start rule decides. */
  ownButton() {
    if (this.running || this.phase === 'asked') return 'It is running.';
    if (!this.robot.powered) return 'It is switched off.';
    this.robot.button();
    this.outcome = null;
    if (this.phase === 'held') { this.phase = 'asked'; this.asked = this.seconds; }
    else this.pressed = this.clock;
    this.log('warn', 'Its own start button was pressed', 'at the robot, not by the app');
    return null;
  }

  tipOver() {
    if (this.robot.held) return 'It is held.';
    const way = this.random() < 0.5 ? -1 : 1;
    this.call('push', way * 1600, 0, 0, 0.12);          // measured: 700 it catches, 1,100 and more it does not
    this.log('info', 'Tipped over by a simulated hand', 'harder than its wheels can catch');
    return null;
  }

  spoil(what) {
    if (what === 'blind') { this.blind = this.clock + 2; this.log('warn', 'No readings for 2 s', 'a fault from the Simulator page; the app waits them out, and its stops wait with them'); return; }
    this.robot.spoil[what] = 3;
    this.log('warn', what === 'drop' ? 'The next 3 frames are lost' : 'The next 3 frames arrive with a wrong bit', 'a fault from the Simulator page');
  }

  /** A shove from outside: a random one, mostly sideways. */
  push() {
    if (this.robot.held) return false;
    const roll = (this.random() < 0.5 ? -1 : 1) * (50 + 30 * this.random()), pitch = 60 * (this.random() - 0.5);
    this.call('push', roll, pitch, 0, 0.1);
    this.pushed = this.seconds;
    this.log('info', 'Pushed by a simulated hand', `${roll.toFixed(0)} °/s² sideways and ${pitch.toFixed(0)} front to back for 0.1 s`);
    return true;
  }

  // ---- stops --------------------------------------------------------------------------------------------------------------------------------------------------
  /** by: owner, app or firmware. source: Space, Esc, STOP, or the app's reason. */
  stop(by, source, why) {
    const was = this.phase;
    this.keys.clear();
    if (this.gap && was === 'running') { this.keepStop(source); return; }
    this.call('stop');
    if (was === 'running' || was === 'asked') {
      if (was === 'asked') this.robot.letGo();   // the hands step back from a robot that is told to stop
      this.end(by, why, source);
    } else this.log('warn', 'Stop sent', `${source}; nothing was running`);
    if (by === 'owner') { this.armed = false; this.confirmed = false; }
  }

  /** The visitor's stop: Space, Esc or STOP. */
  stopByOwner(source) {
    if (this.gyro && !this.flight) { this.endCalibration(source); return; }
    const flight = this.flight, inRun = this.phase === 'running' || this.phase === 'asked';
    this.stop('owner', source, `${source}.`);
    if (!flight) return;
    // The owner's decision, F9: armed or running, Space ends the flight; between two runs it is only a stop sent once more. Esc and STOP end it at any time.
    if (inRun || source !== 'Space') this.endFlight(`stopped (${source})`);
  }

  // ---- the lost link (SafetyController.Gap.cs; firmware 2.9.1 holds its place without one) --------------------------------------------------------------------
  get holds() { return has(this.version, '2.9.1'); }
  /** The reaction wheels' room with this firmware: added to the app's stop (100) and to the speed below which a turn is asked for (80). */
  get wheelRoom() { return roomOf(this.version); }

  /** The Bluetooth link is lost: nothing arrives at the robot any more, not even the released stick. seconds: back by itself after so long; null: until it is given back. */
  loseLink(seconds = null, why = 'the visitor took it away') {
    if (!this.running) return 'Only in a run.';
    if (this.gap) return 'The link is lost already.';
    this.keepOrder();
    this.keys.clear();
    this.gap = { since: this.clock, until: seconds === null ? null : this.clock + seconds, warned: false, stopKept: false };
    this.robot.link(false);
    this.log('warn', 'Link lost: the run goes on without it', `${why}; ${this.holds ? `the robot ends its order after 1 s, holds its place and balances on; its motors go off ${HOLDS} s after the last frame`
      : `open firmware ${this.version} does not hold its place without a link: it switches its motors off`}`);
    this.say(this.holds ? 'Link lost. It holds its place.' : 'Link lost.');
    return null;
  }

  /** The order that is under way, with where it began: what is left of it is asked for when the link is back. */
  keepOrder() {
    const { robot } = this, turning = (robot.flags & FLAGS.turning) !== 0;
    if (this.rest) Object.assign(this.rest, { piece: null, asked: false, seen: null, before: null, misses: 0 });      // lost again: still measured from where the order began
    else if (this.turned && (turning || this.seconds - this.turned.at < 0.6)) this.rest = { what: 'turn', whole: this.turned.by, from: this.turned.from, piece: null, asked: false, seen: null, before: null, misses: 0 };
    else if (this.driving) this.rest = { what: 'dist', whole: this.driving.quarters, from: this.driving.from, piece: null, asked: false, seen: null, before: null, misses: 0 };
    this.homeAgain = this.homeAgain || this.homing !== null;
    this.driving = null;
    this.homing = null;
    this.turned = null;
  }

  keepStop(source) {
    const { gap } = this;
    if (gap.stopKept) return;
    gap.stopKept = source;
    if (gap.until !== null) gap.until = Math.min(gap.until, this.clock + BACK_AT_ONCE);     // away on purpose: it connects again at once
    this.log('warn', 'The stop is kept', `${source}; there is no link: it is the first frame of the next connection. To stop it now, use the power switch`);
    this.say('Stop is kept.');
  }

  /** Before a step of a run without a link: the app hears nothing, so none of its own stops can act. What the page shows is the simulation itself. */
  tendGap() {
    const { gap, robot } = this, alone = this.clock - gap.since;
    if (!robot.running) {
      const long = robot.reason === 7 && this.holds;
      this.end('firmware', long ? `No link for ${HOLDS} seconds: its motors went off by themselves.` : `${capital(REASONS[robot.reason] ?? 'it switched its motors off')}. It had no link.`, 'link lost');
      return;
    }
    if (this.holds && alone >= WARNS && !gap.warned) { gap.warned = true; this.say('No link for a minute: the motors go off in three seconds.'); }
    if (gap.until !== null && this.clock >= gap.until) this.giveLink();
  }

  /** The link is there again: a kept stop goes out first; else the run goes on from its step. */
  giveLink() {
    const { gap, robot } = this;
    if (!gap) return;
    this.gap = null;
    robot.link(true);
    const gone = this.clock - gap.since;
    if (gap.stopKept) {
      this.log('warn', 'The link is back: the kept stop goes out first', `${gone.toFixed(1)} s without it`);
      this.stop('owner', gap.stopKept, `${gap.stopKept}, kept until the link was back.`);
      return;
    }
    if (this.phase !== 'running') { this.log('info', 'The link is back', 'no run was on'); return; }
    this.log('warn', 'The link is back: the run goes on', `${gone.toFixed(1)} s without it; ${robot.flags & FLAGS.linkHeld ? 'it says that it held its place without a link' : 'it was too short for the robot to notice'}`);
    this.say('Link is back.');
    const p = this.pattern;
    if (p) {
      p.since += gone;                   // a stand goes on with the gap added to its time
      if ('law' in p.steps[p.at]) p.begun = false;
    }
    if (this.rest) this.rest.since = this.seconds;
    if (this.homeAgain) { this.homeAgain = false; this.beginHome(); }
  }

  /** What is left of the turn or the drive in which the link was lost: worked out from where the robot stands, asked for in pieces the app has. True while it is at it. */
  tendRest(t) {
    const { rest, robot } = this;
    if (!rest) return false;
    if (this.keys.size) { this.rest = null; return false; }                    // the visitor drives: it is theirs
    const busy = (robot.flags & (FLAGS.turning | FLAGS.homing)) !== 0, turning = rest.what === 'turn';
    if (this.driving) return true;
    if (rest.asked) {
      if (busy || t - rest.at < 0.6) return true;
      if (!turning) return this.restOver('the rest of the drive is driven');
      Object.assign(rest, { asked: false, piece: null, seen: null, since: t });
    }
    if (rest.piece === null) {
      const now = turning ? robot.view[2] : this.home && this.home.ahead !== null ? this.home.ahead + 1000 * this.home.left : null;
      if (now === null || busy || rest.seen === null || Math.abs(now - rest.seen) > (turning ? 1.0 : 0.001)) { rest.seen = busy ? null : now; rest.seenAt = t; }
      if (rest.seen === null || t - rest.seenAt < (turning ? 0.6 : 1.2)) return t - rest.since > REST_KNOWN ? this.restOver('how far the robot had come is not known: the step is over') : true;
      if (turning) {
        const made = now - rest.from, way = Math.sign(rest.whole), left = (rest.whole - made) * way, units = left < TURN_LEFT_LEAST ? 0 : Math.round(Math.min(left, Math.abs(rest.whole)) / 15);
        rest.misses = rest.before !== null && rest.before - Math.abs(left) < TURN_LEFT_LEAST ? rest.misses + 1 : 0;
        rest.before = Math.abs(left);
        rest.piece = way * (units >= 6 ? 90 : units >= 3 ? 45 : units >= 1 ? 15 : 0);
        this.log('info', 'The turn the link was lost in', `${made.toFixed(1)}° of ${rest.whole}° are turned; ${rest.piece ? `asked for next: ${rest.piece}°` : 'nothing more is asked for'}`);
      } else {
        const along = rest.from.course * DEG, way = (this.home.ahead - rest.from.ahead) * Math.cos(along) + (this.home.left - rest.from.left) * Math.sin(along), sign = Math.sign(rest.whole);
        rest.piece = sign * clamp(Math.floor(Math.abs(rest.whole) - way * sign / QUARTER + 0.05), 0, Math.abs(rest.whole));
        this.log('info', 'The drive the link was lost in', `${(way * 100).toFixed(0)} cm of ${(rest.whole * QUARTER * 100).toFixed(0)} cm were driven; asked again: ${rest.piece} quarter turns of its wheel`);
      }
    }
    if (rest.piece === 0) return this.restOver('nothing worth asking for is left of it');
    if (rest.misses >= TURN_TRIES) return this.restOver('the robot did not make the rest of the turn');
    if (!turning) { this.beginDrive(rest.piece); Object.assign(rest, { asked: true, at: t }); } else if (this.fastest < LIMITS.turnReady + this.wheelRoom) {
      this.askTurn(rest.piece, 'what the lost link left of a turn');
      Object.assign(rest, { asked: true, at: t });
    } else if (t - rest.since > TURN_MOST) return this.restOver('the rest of the turn found no moment');
    return true;
  }

  restOver(why) {
    this.rest = null;
    if (this.pattern) this.pattern.restOver = true;
    this.log('info', 'The order the link was lost in is over', why);
    return false;
  }

  /** Flight 5's run "The link": in a step with `away` the app closes its own link once: standing at once, in a drive in its middle, in a turn as it is asked, on the way home. */
  dropsLink(p, step, t) {
    if (!step.away || p.dropped) return false;
    const under = (this.robot.flags & FLAGS.homing) !== 0;
    p.under = under ? p.under ?? t : null;
    const on = p.under === null ? 0 : t - p.under, from = this.driving?.from;
    const due = 'stand' in step ? true : 'turn' in step ? p.begun
      : 'dist' in step ? on >= DROP_IN_DRIVE_AFTER || (under && from && this.home && Math.hypot(this.home.ahead - from.ahead, this.home.left - from.left) >= DROP_IN_DRIVE * Math.abs(step.dist) * QUARTER)
        : on >= DROP_ON_WAY_HOME;
    if (!due) return false;
    p.dropped = true;
    this.log('warn', 'The app drops its own link', `on purpose, for ${step.away} s, in the step "${stepText(step)}" of ${p.name}`);
    this.loseLink(step.away, 'dropped on purpose by the run');
    return true;
  }

  end(by, why, source) {
    if (this.phase === 'down') return;
    const ran = this.ran;
    this.endedAt = this.seconds;
    this.phase = 'down';
    this.armed = false;
    this.confirmed = false;
    this.next = null;
    const never = this.ranSince === null;
    const title = never ? (by === 'firmware' ? 'Not started: its firmware refused' : 'Not started') : by === 'owner' ? `You stopped it after ${ran.toFixed(1)} s`
      : by === 'app' ? `The app stopped it after ${ran.toFixed(1)} s` : `Its firmware stopped it, within ${ran.toFixed(1)} s`;
    this.outcome = { by, title, why, lean: [...this.lean], at: this.clock, pattern: this.pattern ? this.pattern.name : null };
    this.log(by === 'owner' ? 'info' : 'warn', title, why);
    const pattern = this.pattern;
    if (pattern && !pattern.done) this.patternNote = `The run ended in step ${pattern.at + 1} of ${pattern.steps.length} (${stepText(pattern.steps[pattern.at])}). It does not count.`;
    this.runs.unshift({ at: new Date(), name: pattern?.name ?? 'Driven by hand', title, why, seconds: never ? 0 : ran, whole: !!pattern?.done, firmware: this.version });
    if (this.runs.length > 50) this.runs.pop();
    this.pattern = null;
    this.homing = null;
    this.driving = null;
    this.rest = null;
    this.homeAgain = false;
    this.spin = null;
    this.gap = null;
    this.robot.link(true);
    this.flightRunEnded(source ?? by, never, pattern);
  }

  // ---- what the visitor asks in a run -----------------------------------------------------------------------------------------------------------------------
  /** The turn buttons: by so many degrees, plus to the left. Null, or why not. */
  turnBy(degrees) {
    const why = !this.running ? 'Only in a run.' : this.gap ? 'There is no link: nothing can be asked for.' : this.pattern ? 'A pattern is playing. A direction key takes over first.' : this.homing ? 'It is coming home. A direction key ends that first.'
      : this.robot.flags & FLAGS.turning ? 'A turn is under way.' : this.keys.size ? 'Release the direction first.'
        : this.fastest >= LIMITS.turnReady + this.wheelRoom ? `The reaction wheels are at ${this.fastest.toFixed(0)}: a turn is asked for below ${LIMITS.turnReady + this.wheelRoom}.` : null;
    this.turnNote = why;
    if (why) return why;
    this.askTurn(degrees);
    return null;
  }

  askTurn(degrees, why = '') {
    this.turned = { by: degrees, from: this.robot.view[2], at: this.seconds };
    this.call('turn', degrees);
    this.log('warn', 'Turn by angle asked for', `${degrees}°${why ? ` (${why})` : ''}`);
  }

  /** The button "Come home". Null, or why not (SafetyController.Home.cs). */
  comeHome() {
    const why = !this.running ? 'Only in a run: it comes home from where it stands.' : !has(this.version, '2.5.0') ? `Open firmware ${this.version} cannot come home: 2.5.0 was the first.` : this.gap ? 'There is no link: nothing can be asked for.' : this.homing ? 'It is coming home already.'
      : this.pattern ? 'A pattern is playing: it comes home as its last step. A direction key takes over first.'
        : this.robot.flags & FLAGS.turning ? 'A turn is under way.' : this.keys.size ? 'Release the direction first.' : null;
    if (why) { this.homeNote = why; return why; }
    this.beginHome();
    this.log('warn', 'Come home asked for', 'the button');
    return null;
  }

  beginHome() {
    this.homing = { sends: 0, at: this.seconds, since: this.seconds, seen: false, arrivals: this.home?.arrivals ?? 0 };
    this.homeNote = null;
  }

  get fastest() { return Math.max(Math.abs(this.robot.view[3]), Math.abs(this.robot.view[4])) / UNIT; }

  placeText() {
    const h = this.home;
    if (!h || h.ahead === null) return 'It has not told its place.';
    const away = Math.hypot(h.ahead, h.left);
    return `By its own count it stands ${away.toFixed(2)} m from home${h.faces === null ? '' : ` and faces ${Math.abs(h.faces).toFixed(0)}° ${h.faces >= 0 ? 'left' : 'right'} of its first direction`}.`;
  }

  get homeText() {
    return this.homing ? `Coming home. ${this.placeText()} A direction key or Space ends it.` : this.homeNote ?? (this.home && this.home.ahead !== null ? this.placeText() : null);
  }

  homeOver(note, severity = 'info') {
    this.homing = null;
    this.homeNote = note;
    this.log(severity, 'Come home', note);
  }

  /** In a run, in place of a "released": the frame, and the wait for the robot's word. */
  tendHome(t, intent) {
    const home = this.homing, { robot } = this;
    if (!home) return;
    if (intent !== DIRECTIONS.none) { this.homeOver('A direction was pressed: it no longer comes home. You drive.'); return; }
    const flags = robot.flags, homing = (flags & FLAGS.homing) !== 0;
    if (home.sends > 0) {
      if ((this.home?.arrivals ?? 0) > home.arrivals) {
        const { arrivedOff: off, arrivedFaces: faces } = this.home;
        this.homeOver(`${off <= HOME_NEAR ? 'Home' : 'It gave up on the way home'}: ${(off * 100).toFixed(0)} cm from its place and ${Math.abs(faces).toFixed(1)}° off its first direction, by the robot's own count.`, off <= HOME_NEAR ? 'info' : 'warn');
        return;
      }
      if (homing && !home.seen) home.seen = true;
      else if (home.seen && !homing) { this.homeOver(`It no longer comes home; the robot's last word did not arrive. ${this.placeText()}`, 'warn'); return; }
      if (t - home.since > HOME_MOST) { this.homeOver(`Coming home took longer than ${HOME_MOST} s: the app waits no longer. ${this.placeText()}`, 'warn'); return; }
      if (home.seen || t - home.at < HOME_ANSWER) return;
      if (home.sends >= HOME_SENDS) { this.homeOver(`The robot did not take "come home" (${home.sends} times asked): it was not standing between two moves. ${this.placeText()}`, 'warn'); return; }
    } else if (t - home.since < 0.2 || flags & (FLAGS.turning | FLAGS.bumped)) return;   // it is taken only while the robot stands between two moves
    this.call('home');
    home.sends++;
    home.at = t;
  }

  /** Drive by distance (SafetyController.Distance.cs): the frame, and the wait for the end of the drive. */
  beginDrive(quarters) {
    const h = this.home;
    this.driving = { quarters, sends: 0, at: this.seconds, since: this.seconds, seen: false, told: this.drivesTold, from: { ahead: h?.ahead ?? 0, left: h?.left ?? 0, course: h?.course ?? 0 } };
  }

  tendDrive(t, intent) {
    const drive = this.driving, { robot } = this;
    if (!drive) return;
    if (intent !== DIRECTIONS.none) { this.driving = null; return; }           // a direction takes over: the firmware gives the robot to the stick at once
    const under = (robot.flags & FLAGS.homing) !== 0, over = this.drivesTold > drive.told;
    if (drive.sends > 0) {
      if (under) drive.seen = true;
      if ((!under && (drive.seen || over)) || t - drive.since > DRIVE_MOST) { this.driving = null; return; }
      if (drive.seen || over || t - drive.at < DRIVE_ANSWER) return;
      if (drive.sends >= DRIVE_SENDS) { this.driving = null; this.log('warn', 'Drive by distance', `The robot did not take the drive (${drive.sends} times asked): the pattern goes on.`); return; }
    } else if (t - drive.since < BETWEEN || robot.flags & FLAGS.turning) return;
    this.call('go', drive.quarters);
    drive.sends++;
    drive.at = t;
  }

  /** A show: it stands up if it lies, is let go, and dances; a robot that balances already begins at once. Null, or why not. */
  beginShow(id) {
    const show = SHOWS.find(s => s.id === id), why = !show ? 'There is no such show.' : !has(this.version, '2.7.0') ? `Open firmware ${this.version} cannot drive by distance: 2.7.0 was the first.`
      : this.flight ? 'A flight is on. End it first.' : this.pattern ? 'A pattern is playing.' : this.homing ? 'It is coming home.' : this.gap ? 'There is no link: nothing can be asked for.' : this.phase === 'asked' ? 'It is being let go.' : null;
    if (why) { this.patternNote = why; return why; }
    if (this.running) { this.beginPattern(show); return null; }
    if (this.phase !== 'held' || this.robot.powered === false) { if (!this.robot.powered) this.power(true); this.standUp(); }
    if (!this.letGo()) return this.patternNote;
    this.next = show;
    return null;
  }

  // ---- a pattern, played with no key held (SafetyController.Pattern.cs; scenario.py's "pattern") ------------------------------------------------------------
  beginPattern(pattern) {
    this.pattern = { name: pattern.name, steps: pattern.steps, show: !!pattern.show, at: 0, since: this.seconds, begun: false, asked: 0, dropped: false, under: null, restOver: false, done: false };
    this.patternNote = null;
    this.log('warn', `${pattern.show ? 'Show' : 'Test pattern'} ON: ${pattern.name}`, `${pattern.steps.length} steps: ${pattern.steps.map(stepText).join(', ')}`);
  }

  get patternText() {
    const p = this.pattern;
    return p ? `Step ${p.at + 1} of ${p.steps.length}: ${stepText(p.steps[p.at])}${this.gap ? ' (no link)' : this.rest ? ' (what the lost link left of it)' : ''}. ${this.gap ? 'The power switch is the stop.' : 'Space stops.'}` : this.patternNote;
  }

  /** What the pattern asks for in this step, in place of the released keys: a direction of the joystick. It may end the run. */
  tendPattern(t) {
    const p = this.pattern, { robot } = this;
    if (!p) return DIRECTIONS.none;
    if (this.keys.size) {
      this.patternNote = 'A direction was pressed: you drive now. Space stops.';
      this.log('info', 'Test pattern', this.patternNote);
      this.pattern = null;
      this.homing = null;
      if (this.flight) this.endFlight('a direction was pressed');
      return DIRECTIONS.none;
    }
    const step = p.steps[p.at], turning = (robot.flags & FLAGS.turning) !== 0, waited = t - p.since;
    let over = p.restOver;
    if (this.dropsLink(p, step, t) || this.rest) return DIRECTIONS.none;
    const stuck = () => {
      this.patternNote = `Step ${p.at + 1} (${stepText(step)}) did not come to an end.`;
      this.stop('app', 'test pattern stuck', 'A turn of the test pattern did not come to an end.');
    };
    if (over) { /* what the lost link left of this step has been made */ } else if ('stand' in step) over = waited >= step.stand;
    else if ('law' in step) {
      if (!p.begun) { this.call('laws', step.law >> 4, step.law & 15); p.begun = true; this.lawsInUse = step.law; this.log('info', 'Laws chosen', lawText(step.law)); }
      over = waited >= 0.4;
    } else if ('turn' in step) {
      if (!p.begun) {
        if (waited >= BETWEEN && this.fastest < LIMITS.turnReady + this.wheelRoom) { this.askTurn(step.turn, p.show ? 'the show' : 'test pattern'); p.begun = true; p.asked = t; }
      } else over = t - p.asked > 0.6 && !turning;
      if (waited > TURN_MOST) { stuck(); return DIRECTIONS.none; }
    } else if ('home' in step) {
      if (!p.begun) { this.beginHome(); p.begun = true; } else over = this.homing === null;
    } else if ('dist' in step) {
      if (!p.begun) { this.beginDrive(step.dist); p.begun = true; } else over = this.driving === null;
    }
    if (over) {
      if (p.at + 1 < p.steps.length) {
        Object.assign(p, { at: p.at + 1, since: t, begun: false, dropped: false, under: null, restOver: false });
        this.log('info', `Test pattern: step ${p.at + 1} of ${p.steps.length}`, stepText(p.steps[p.at]));
      } else {
        p.done = true;
        if (p.show) {                    // a show ends standing at home: it is not stopped, it balances on
          this.pattern = null;
          this.patternNote = `${p.name}: that was all of it. ${this.placeText()} It balances on.`;
          this.log('info', 'The show is over', this.patternNote);
          return DIRECTIONS.none;
        }
        this.patternNote = 'The whole pattern was played.';
        this.stop('app', 'test pattern done', 'The pattern was played to its end.');
      }
    }
    return DIRECTIONS.none;
  }

  // ---- the flight that runs itself (SafetyController.Flight.cs), with a simulated owner at the robot ---------------------------------------------------------
  /** The day's sentence, typed: true when it is today's. It holds for the day. */
  approve(text, today = new Date()) {
    if (text.trim() !== sentenceFor(today)) return false;
    this.approved = sentenceFor(today);
    this.log('warn', 'The flight day is approved (simulated)', `"${this.approved}", typed in this page. No robot flies for it.`);
    return true;
  }

  /** The one click. Says why when it cannot start. confirmed: the visitor went through the arming checklist; else the simulated owner does. */
  beginFlight({ confirmed = false, today = new Date() } = {}) {
    const gate = this.flight ? 'a flight is on already.' : this.approved !== sentenceFor(today) ? 'the day\'s sentence has not been typed today.'
      : !this.takesScale ? 'the day begins with the calibration of the gyro: it needs open firmware 2.9.3 or later.' : this.gyro ? 'a calibration of the gyro is on.' : this.blocked ? `${this.blocked[0].toLowerCase()}${this.blocked.slice(1)}` : this.phase === 'running' || this.phase === 'asked' ? 'a run is on. End it with the Space key, lay the robot down, then click again.' : null;
    if (gate) {
      const message = `The flight cannot start: ${gate}`;
      this.flightNote = message;
      this.log('warn', 'Flight not started', message);
      this.say(message);
      return message;
    }
    const list = FLIGHT_DAY;
    this.flight = { list, at: 0, refusals: 0, whole: 0, broke: 0, armed: false, waits: false, why: null, since: this.clock, calibrates: 'first', first: null };
    this.flightNote = null;
    this.armed = false;                  // the flight arms by itself from here on
    this.log('warn', 'Flight ON: it runs itself', `${list.length} runs: ${list.map(p => p.name).join('; ')}. A run that breaks off is not flown again. Space ends it.`);
    const armed = () => {
      const f = this.flight;
      if (!f) return;
      f.armed = true;
      this.armed = true;
      this.log('warn', 'Armed: supervised verification', `the checklist was confirmed by ${confirmed ? 'the visitor' : 'the simulated owner'}; it stands for every run of the flight`);
      this.armed = false;                // the calibration needs the motors off and the robot not armed; the app arms again for the first run
      this.beginCalibration('before the flight\'s first run');
    };
    if (confirmed) armed(); else this.hand('confirms the arming checklist, once', 1.5, armed);
    return null;
  }

  endFlight(why) {
    const f = this.flight;
    if (!f) return;
    this.flightNote = `The flight ended (${why}): ${f.whole} of ${f.list.length} runs whole${f.broke ? `, ${f.broke} broke off` : ''}.`;
    this.flight = null;
    this.gyro = null;
    this.hands.next = null;
    this.hands.note = '';
    this.log('warn', 'Flight off', this.flightNote);
  }

  flightRunEnded(reason, never, pattern) {
    const f = this.flight;
    if (!f || !f.armed) return;
    if (reason === 'Space' || reason === 'Esc' || reason === 'STOP') return;   // the owner's stop: stopByOwner ends the flight
    if (pattern?.done) { f.whole++; Object.assign(f, { at: f.at + 1, refusals: 0 }); reason = 'done'; } else if (never) {
      if (++f.refusals >= 5) { this.endFlight('the robot refused the start five times'); this.say('The robot refuses the start. The flight is off.'); return; }
      reason = 'refused';
    } else { f.broke++; Object.assign(f, { at: f.at + 1, refusals: 0 }); }        // the owner's decision for flight 4: a run that breaks off is not flown again
    if (f.at >= f.list.length) { f.calibrates = 'last'; f.waits = true; this.say(reason === 'done' ? 'Whole. Now the calibration once more.' : 'That run broke off. Now the calibration once more.'); return; }
    f.waits = true;
    this.say(reason === 'done' ? `Whole. Next: ${f.list[f.at].name}.` : reason === 'refused' ? 'Not started. Again.' : `That run broke off. Next: ${f.list[f.at].name}.`);
  }

  /** Disarmed in a flight: armed again as soon as the robot lies still. The checklist confirmed at the flight's first arming stands. */
  tendFlight() {
    const f = this.flight;
    if (!f || !f.waits || this.armed) return;
    const [roll, pitch] = this.lean, lies = Math.max(Math.abs(roll), Math.abs(pitch)) >= LIMITS.lying, still = this.fastest < 2 && Math.abs(this.robot.view[5]) < 2;
    f.why = this.robot.running ? 'the stop to be confirmed' : !lies ? 'the robot to lie down' : !still ? 'its wheels to stand still' : null;
    if (f.why) return;
    f.waits = false;
    if (f.calibrates === 'last') { this.beginCalibration('after the flight\'s last run'); return; }
    this.armed = true;
    this.log('warn', 'Armed again (the flight)', `run ${f.at + 1} of ${f.list.length}: ${f.list[f.at].name}; the checklist confirmed at the flight's first arming stands`);
    this.say('Stand it up.');
    this.ownerStandsItUp();
  }

  get flightText() {
    const f = this.flight;
    if (!f) return this.flightNote;
    if (!f.armed) return `The flight is on: ${f.list.length} runs. Arm once, with the checklist; then it runs itself. Space stops a run and ends the flight.`;
    if (f.calibrates) return `Flight: the calibration of the gyro, ${f.calibrates === 'first' ? 'before the first run' : 'after the last run'}. Esc or "End the flight" ends it.`;
    return `Flight: run ${f.at + 1} of ${f.list.length}, ${f.list[f.at].name}.${f.waits && f.why ? ` Waiting for: ${f.why}.` : ''} ${this.armed ? 'Space stops the run and ends the flight.' : 'Esc or "End the flight" ends it; Space only does once the robot is armed.'}`;
  }

  // ---- the calibration of the gyro at a wall (SafetyController.Gyro.cs, GyroCalibration.cs) -------------------------------------------------------------------
  get takesScale() { return has(this.version, '2.9.3'); }

  /** The scale the last calibration found, told once after each switch-on: motors off, not armed. */
  tellScale() {
    this.told = null;
    if (!this.scale || !this.takesScale) return;
    this.robot.scale(...this.scale);
    this.told = this.scale;
    for (let i = 0; i < 4; i++) this.robot.step();
  }

  /** Why a calibration would not begin now; null when it would. */
  get whyNoCalibration() {
    return !this.takesScale ? `Open firmware ${this.version} does not take the gyro's scale: 2.9.3 was the first.` : this.flight ? 'The flight calibrates by itself.' : this.gyro ? 'A calibration of the gyro is on.'
      : this.running || this.phase === 'asked' ? 'Stop it first: a calibration needs the motors off.' : null;
  }

  calibrate() {
    const why = this.whyNoCalibration;
    if (why) return why;
    this.beginCalibration('the visitor');
    return null;
  }

  beginCalibration(source) {
    if (!this.robot.powered) this.power(true);
    this.standUp([0, 0]);                // the hands hold it upright, one side at the wall
    this.armed = false;
    this.gyro = { calibration: new GyroCalibration(this.told ?? [0, 0]), since: this.robot.steps };
    this.gyroNote = null;
    this.log('warn', 'Calibration of the gyro begun', `${source}; motors off, not armed; measured with ${this.told ? scaleText(this.told) : 'no scale told'}`);
    this.say(`The gyro's calibration. ${WORDS.wall}`);
  }

  /** Hands turn it: by so many degrees, over so many seconds, plus to the left. */
  turnByHand(degrees, seconds) { if (this.gyro) this.spun = { from: this.turnedByHand, by: degrees, since: this.clock, seconds }; }

  /** The visitor's hand, by the mouse: a little further. */
  drag(degrees) { if (this.gyro && !this.flight) { this.spun = null; this.turnedByHand += degrees; } }

  /** The visitor lets the robot go: near the wall its flat side squares itself. */
  setFlat() {
    const near = Math.round(this.turnedByHand / 360) * 360;
    if (this.gyro && !this.flight && !this.spun && Math.abs(this.turnedByHand - near) < 25) this.turnedByHand = near;
  }

  endCalibration(source) { if (this.gyro) this.calibrated(this.gyro.calibration.giveUp(`Ended (${source}).`)); }

  tendCalibration() {
    const { gyro, robot } = this;
    if (!gyro) return;
    if (this.spun) {
      const { from, by, since, seconds } = this.spun, part = Math.min(1, (this.clock - since) / seconds);
      this.turnedByHand = from + by * (part * part * (3 - 2 * part));      // hands begin and end gently
      if (part >= 1) this.spun = null;
    }
    const steps = robot.steps - gyro.since;
    if (steps % FAST) return;
    const at = steps * STEP, [left, right] = this.told ?? [0, 0], reads = this.turnedByHand / (1 + GYRO.misses);
    gyro.reads = (gyro.reads ?? 0) + (reads - (gyro.before ?? 0)) * (1 + (reads >= (gyro.before ?? 0) ? left : right) / 4000);
    gyro.before = reads;
    const said = gyro.calibration.take(at, gyro.reads + GYRO.creeps * at + GYRO.shakes * (this.random() - 0.5), Math.max(...this.lean.map(Math.abs)) <= 10);
    if (!said) return;
    if (gyro.calibration.over) { this.calibrated(said); return; }
    this.log('info', 'Calibration of the gyro', said);
    this.say(said);
    if (!this.flight) return;
    if (said === WORDS.left) this.hand('turns it three full turns to the left, by hand', 1.0, () => this.turnByHand(1080, 14));
    if (said === WORDS.right) this.hand('turns it three full turns to the right, by hand', 1.0, () => this.turnByHand(-1080, 14));
  }

  calibrated(said) {
    const { result } = this.gyro.calibration, f = this.flight;
    this.gyro = null;
    this.hands.note = '';
    if (result) {
      this.scale = result.scale;
      this.robot.scale(...result.scale);   // told once, at the calibration's end; and again after each switch-on (tellScale)
      this.told = result.scale;
      this.log('warn', 'The gyro is calibrated', `${scaleText(result.scale)}; left ${result.left.toFixed(2)} degrees, right ${result.right.toFixed(2)} degrees, creep ${result.creep.toFixed(4)} degrees a second`);
    } else this.log('warn', 'The gyro is not calibrated', said);
    if (!f) { this.gyroNote = said; this.say(said); return; }
    if (f.calibrates === 'first') {
      Object.assign(f, { calibrates: null, first: result, waits: true });
      this.gyroNote = said;
      this.say(result ? `${said} Lay it down.` : `${said} The runs go on without it. Lay it down.`);
      this.layDown();
      return;
    }
    let beside = 'There is only one calibration of this day.';
    if (f.first && result) {
      const apart = percent(Math.max(...[0, 1].map(i => Math.abs(result.scale[i] - f.first.scale[i])))), agree = apart <= AGREES;
      beside = `Before the runs it was ${percent(f.first.scale[0]).toFixed(1)} and ${percent(f.first.scale[1]).toFixed(1)} per cent. ${agree ? 'They agree.' : `They are ${apart.toFixed(1)} per cent apart. That is too much.`}`;
      this.log(agree ? 'info' : 'warn', `The day's two calibrations ${agree ? 'agree' : 'do not agree'}`, `before the runs ${scaleText(f.first.scale)}, after them ${scaleText(result.scale)}: ${apart.toFixed(2)} per cent apart, ${AGREES} allowed`);
    }
    this.endFlight('its list is flown');
    this.gyroNote = `${said} ${beside}`;
    this.say(`${said} ${beside} The flight is flown.`);
    this.layDown();
  }

  get gyroText() {
    if (!this.takesScale) return this.whyNoCalibration;
    return this.gyro?.calibration.text ?? this.gyroNote ?? (this.told ? `The robot was told its gyro's scale: ${scaleText(this.told)} (left, right).` : `Its simulated gyro reads ${(100 * GYRO.misses).toFixed(1)} % too little, and nobody told it.`);
  }

  /** Something the simulated owner does, a moment from now: said on the page, so that nobody takes it for the app. */
  hand(note, after, then) {
    this.hands = { note: `The simulated owner ${note}.`, at: this.clock + after, next: then };
  }

  ownerStandsItUp() {
    this.hand('picks it up and stands it on the tape', 2.0, () => {
      this.standUp();
      this.hand('holds it there', 1.2, () => { this.hands.note = 'The simulated owner lets go once a wheel turns.'; this.letGo(true); });
    });
  }

  // ---- one step of 5 ms ---------------------------------------------------------------------------------------------------------------------------------------
  /** Plays so many seconds; says how many steps that were. */
  advance(seconds) {
    const { robot } = this;
    this.before = [...robot.turns];
    this.owed = (this.owed ?? 0) + seconds;
    let steps = 0;
    while (this.owed >= STEP) {
      this.owed -= STEP;
      this.step();
      steps++;
    }
    return steps;
  }

  step() {
    const { robot } = this;
    this.clock += STEP;
    if (this.hands.next && this.clock >= this.hands.at) { const next = this.hands.next; this.hands.next = null; next(); }
    const t = this.seconds;
    if (this.phase === 'asked') {
      if (robot.running && t - this.asked >= IN_HANDS) {
        this.call('letGo');
        this.phase = 'running';
        this.ranSince = t;
        this.endedAt = null;
        this.homeAt = [...this.at, this.place.faces];
        this.log('warn', 'Let go: a wheel turns', 'the hands open; the place and the direction it has now are its home');
        const f = this.flight;
        if (f?.armed) this.beginPattern(f.list[f.at]); else if (this.next) this.beginPattern(this.next);
        this.next = null;
        this.hands.note = '';
      } else if (!robot.running && t - this.asked >= REFUSED_AFTER) {
        this.call('letGo');
        this.next = null;
        this.end('firmware', `${REASONS[robot.reason] ?? 'it refused'}. No motor ran.`);
      }
    }
    if (this.blind !== null && this.clock >= this.blind) this.blind = null;
    if (this.pressed && this.clock - this.pressed > 0.5) { this.pressed = null; this.log('warn', 'Its firmware refused the start', `${REASONS[robot.reason] ?? 'it refused'}. No motor ran.`); }
    if (this.phase === 'running') { if (this.gap) this.tendGap(); else this.tend(t); }
    this.tendFlight();
    this.tendCalibration();
    this.room();
    robot.step();
    this.read(t + STEP);
  }

  /** Before a step of a run: the app's own stops, then the one thing it sends. */
  tend(t) {
    const { robot } = this, [roll, pitch] = this.lean, lean = Math.max(Math.abs(roll), Math.abs(pitch));
    if (robot.ran && !robot.running) { this.end('firmware', `${capital(REASONS[robot.reason] ?? 'it switched its motors off')}.`); return; }
    if (this.blind !== null) {}               // no reading arrives: the app's own stops have nothing to act on; the robot's own do
    else if (lean > LIMITS.lean) { this.stop('app', 'lean', `It is ${lean.toFixed(1)}° away from its zeros; the limit is ${LIMITS.lean}°.`); return; }
    if (this.blind === null && this.fastest > LIMITS.wheel + this.wheelRoom) { this.stop('app', 'wheel', `A reaction wheel reads ${this.fastest.toFixed(0)}; the app stops above ${LIMITS.wheel + this.wheelRoom}.`); return; }
    if (this.ran >= this.limit) { this.stop('app', 'run limit', `The run's time of ${this.limit} s was over.`); return; }
    this.tendRest(t);
    let wants = this.intent(t);
    const asked = this.tendPattern(t);
    if (this.phase !== 'running' || this.gap) return;
    if (this.pattern) wants = asked;
    this.tendHome(t, wants);
    this.tendDrive(t, wants);
    if (wants !== robot.direction) this.call('drive', wants);
  }

  /** The direction the held keys ask for. A spin is held for 0.6 s at most, or until the reaction wheels gained 30: then the key has to be pressed again. */
  intent(t) {
    const last = [...this.keys].at(-1);
    if (!last) { this.spin = null; return DIRECTIONS.none; }
    if (last === 'forward' || last === 'back') { this.spin = null; return DIRECTIONS[last]; }
    if (this.spin?.key !== last) this.spin = { key: last, since: t, wheels: this.fastest, over: false };
    if (t - this.spin.since > LIMITS.turnHeld || this.fastest - this.spin.wheels > LIMITS.turnGained) this.spin.over = true;
    return this.spin.over ? DIRECTIONS.none : DIRECTIONS[last];
  }

  /** Where the wheel stands in the room and how far its walls are along the way it faces; the carpet; the hard wall (scenario.py, in its order). */
  room() {
    const { robot } = this, counts = robot.view[5];
    this.rolled += counts;
    const faces = this.place.faces * DEG, way = [Math.cos(faces), Math.sin(faces)];
    for (const i of [0, 1]) this.at[i] += counts * METRE * way[i];
    const reach = [1, -1].map(sign => Math.min(...[0, 1].map(i => (Math.abs(way[i]) > 1e-6 ? (Math.sign(sign * way[i]) * REACH[i] - this.at[i]) / (sign * way[i]) : 1e9))));
    const walls = [this.rolled + Math.max(0, reach[0]) / METRE, this.rolled - Math.max(0, reach[1]) / METRE];
    const over = this.at[1] - CARPET_FROM;
    const ground = [over > 0 ? ROOM.resist : 0, Math.abs(over) < ROOM.edge / 2 ? ROOM.ridge * way[1] : 0];
    if (ground[0] !== this.ground?.[0] || ground[1] !== this.ground?.[1]) { this.ground = ground; this.call('ground', ...ground); }
    const side = this.call('walls', Math.max(0, walls[0] - this.rolled), Math.max(0, this.rolled - walls[1]), ROOM.hard);
    const pitch = robot.view[15];
    for (const [near, there] of [[walls[0], 1], [walls[1], -1]]) {   // the wall holds the body too: it meets the frame above the axle
      if (Math.abs(near - this.rolled) < ROOM.holds) {
        const leans = there * pitch - ROOM.leans;
        if (leans > 0) this.call('push', 0, -there * (ROOM.stiff * leans + ROOM.damps * Math.max(0, there * (pitch - this.pitchBefore) / STEP)), 0, STEP);
      }
    }
    this.pitchBefore = pitch;
    if (side && this.atWall !== side) { this.wallHits++; this.touched = this.seconds; this.log('info', 'The tyre is at a wall', `${side > 0 ? 'ahead' : 'behind'}; the simulation's truth, not the robot's word`); }
    this.atWall = side;
    if (robot.steps % 20 === 0) {
      const last = this.path.at(-1);
      if (Math.hypot(last[0] - this.at[0], last[1] - this.at[1]) > 0.01) this.path.push([this.at[0], this.at[1]]);
      if (this.path.length > 4000) this.path.splice(0, 1000);
    }
  }

  /** One reading of the robot, as the app gets it. */
  hear(t) {
    const { series } = this, v = this.robot.view;
    series.t.push(t);
    series.roll.push(v[12]);              // the firmware's own reading of its lean, from the zeros in use: what the app is told
    series.pitch.push(v[13]);
    series.yaw.push(v[2] - this.yaw0);
    series.a.push(v[3] / UNIT);
    series.b.push(v[4] / UNIT);
    series.drive.push(v[5]);
  }

  /** After a step: the readings, the robot's notes. */
  read(t) {
    const { robot, series } = this, v = robot.view;
    if (!this.deaf) this.hear(t);
    if (this.phase === 'running') {
      const now = this.wheels;
      for (const i of [0, 1, 2]) if (Math.abs(now[i]) > Math.abs(this.peaks[i])) this.peaks[i] = now[i];
    }
    const what = this.deaf ? 0 : robot.box[3], a = robot.box[4], b = robot.box[5];
    if (!what) return;
    this.home ??= { ahead: null, left: null, faces: null, course: null, arrivals: 0, arrivedOff: 0, arrivedFaces: 0 };
    if (what === 6) Object.assign(this.home, { ahead: a / 100, left: b / 100 });
    else if (what === 7) Object.assign(this.home, { faces: a / 10, course: b / 10 });
    else if (what === 8) Object.assign(this.home, { arrivals: this.home.arrivals + 1, arrivedOff: a / 1000, arrivedFaces: b / 10 });
    else {
      if (what === 9) this.drivesTold++;
      const words = told(what, a, b);
      this.notes++;
      this.note = { what, a, b, at: t, words };
      this.log('info', `The robot says: ${words ?? NOTES[what] ?? `note ${what}`}`, words ? `note ${what}` : `${a}, ${b}`);
    }
  }

  /** How far from where the hands let go the wheel truly stands, m, and how far off that direction it truly faces, degrees: the simulation's truth. */
  get truth() {
    const p = this.place, [x, y, faces] = this.homeAt;
    return { away: Math.hypot(p.x - x, p.y - y), off: ((p.faces - faces + 540) % 360) - 180 };
  }
}

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const capital = text => text[0].toUpperCase() + text.slice(1);
/** The mean of the last 8 steps: what the robot's fast data tells 25 times a second. */
const mean = ring => { const n = Math.min(8, ring.count); let sum = 0; for (let i = 0; i < n; i++) sum += ring.get(ring.count - 1 - i); return n ? sum / n : 0; };
