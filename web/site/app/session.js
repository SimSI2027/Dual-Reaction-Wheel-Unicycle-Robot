// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// What the Balance Control app does with a robot, around the simulated one: a run with its stops, the turn buttons, "Come home", a flight pattern, the flight
// that runs itself, and a pair of simulated hands. The robot is ../robot.js: the open firmware in WebAssembly on the fitted model. Nothing here is a control law
// and nothing moves the body but the firmware's own motor commands, the room's walls and a push that is asked for.
// The app's rules are taken from its sources (app/src/BalanceControl.Core/Safety): SafetyController.Pattern.cs, .Flight.cs, .Home.cs, TestPattern.cs; the room and
// the order of a step from the firmware's own rehearsal of flight 3 (firmware/scripts/room.py, firmware/tests/model/scenario.py). No window is needed: node plays it too.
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

// ---- the patterns of flight 3, step for step as TestPattern.cs has them -------------------------------------------------------------------------------------
const stand = s => ({ stand: s }), laws = (t, d) => ({ law: (t << 4) | d }), turn = deg => ({ turn: deg }), go = (s, way) => ({ go: s, way });
const thereAndBack = (s, rest = 3) => [go(s, 1), stand(rest), go(s, -1), stand(rest)];
const HOME = { home: 1 };
export const FLIGHT_DAY = [
  { name: 'Flight 3: turns', steps: [stand(6), ...[0, 1, 0, 1].flatMap(law => [laws(law, 1), ...[90, -90, 45, -45, 90, -90].map(turn), stand(3)]), HOME, stand(4)] },
  { name: 'Flight 3: there and back', steps: [stand(6), laws(0, 1), ...thereAndBack(4), turn(90), ...thereAndBack(4), turn(-90), laws(0, 2), go(4, 1), stand(1), turn(90), turn(90), go(4, 1), stand(2), HOME, stand(4)] },
  { name: 'Flight 3: the square', steps: [stand(6), laws(0, 1), ...[0, 1, 2, 3].flatMap(() => [go(4, 1), stand(1), turn(90), stand(1)]), turn(45), stand(1), go(4, 1), stand(2), HOME, stand(4)] },
  { name: 'Flight 3: roam and the wall', steps: [stand(6), laws(0, 2), go(14, 1), stand(3), turn(90), turn(90), { roam: 45 }, stand(3), HOME, stand(4)] },
];
export const stepText = step => ('stand' in step ? `stand ${step.stand} s` : 'law' in step ? `laws: ${lawText(step.law)}` : 'turn' in step ? `${Math.abs(step.turn)}° ${step.turn > 0 ? 'left' : 'right'}`
  : 'go' in step ? `${step.way > 0 ? 'forward' : 'back'} ${step.go} s` : 'roam' in step ? `roam ${step.roam} s` : 'come home');
const ROAM_LEGS = [5.0, 2.5];            // the app's, from flight 2 on
const DRIVE_WAITS = 10, CALM = 40, TURN_MOST = 75, HOME_ANSWER = 2.5, HOME_MOST = 110, HOME_SENDS = 4, HOME_NEAR = 0.10;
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
  constructor(robot, random = Math.random) {
    this.robot = robot;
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
    robot.sent = (name, bytes) => this.framed(name, bytes);
    this.standUp();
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
    robot.powerOn(++this.seed, tilt);
    this.tilt = tilt;
    for (let i = 0; i < HANDS / STEP; i++) robot.step();
    this.pre = false;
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
  get wheels() { const { a, b, drive } = this.series; return [mean(a), mean(b), mean(drive)]; }
  /** Where the wheel truly stands and faces in the room: m ahead and m to the left of the room's middle, degrees to the left. */
  get place() { return { x: this.at[0], y: this.at[1], faces: this.robot.view[2] - this.yaw0 + this.heading0 }; }

  /** The visitor's button "Let go": the start is asked for; the hands open once the motors are on. */
  letGo(hands = false) {
    if (this.phase !== 'held' || (this.flight && !hands)) return false;   // in a flight the simulated owner's hands do it
    this.phase = 'asked';
    this.asked = this.seconds;
    this.outcome = null;
    this.patternNote = null;
    this.call('start');
    this.log('warn', 'Start asked', 'key 1; the hands hold it until a wheel turns');
    return true;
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
    this.call('stop');
    this.keys.clear();
    if (was === 'running' || was === 'asked') {
      if (was === 'asked') this.robot.letGo();   // the hands step back from a robot that is told to stop
      this.end(by, why, source);
    } else this.log('warn', 'Stop sent', `${source}; nothing was running`);
    if (by === 'owner') this.armed = false;
  }

  /** The visitor's stop: Space, Esc or STOP. */
  stopByOwner(source) {
    const flight = this.flight, inRun = this.phase === 'running' || this.phase === 'asked';
    this.stop('owner', source, `${source}.`);
    if (!flight) return;
    // The owner's decision, F9: armed or running, Space ends the flight; between two runs it is only a stop sent once more. Esc and STOP end it at any time.
    if (inRun || source !== 'Space') this.endFlight(`stopped (${source})`);
  }

  end(by, why, source) {
    if (this.phase === 'down') return;
    const ran = this.ran;
    this.endedAt = this.seconds;
    this.phase = 'down';
    this.armed = false;
    const never = this.ranSince === null;
    const title = never ? (by === 'firmware' ? 'Not started: its firmware refused' : 'Not started') : by === 'owner' ? `You stopped it after ${ran.toFixed(1)} s`
      : by === 'app' ? `The app stopped it after ${ran.toFixed(1)} s` : `Its firmware stopped it, within ${ran.toFixed(1)} s`;
    this.outcome = { by, title, why, lean: [...this.lean], at: this.clock, pattern: this.pattern ? this.pattern.name : null };
    this.log(by === 'owner' ? 'info' : 'warn', title, why);
    const pattern = this.pattern;
    if (pattern && !pattern.done) this.patternNote = `The run ended in step ${pattern.at + 1} of ${pattern.steps.length} (${stepText(pattern.steps[pattern.at])}). It does not count.`;
    this.pattern = null;
    this.homing = null;
    this.spin = null;
    this.flightRunEnded(source ?? by, never, pattern);
  }

  // ---- what the visitor asks in a run -----------------------------------------------------------------------------------------------------------------------
  /** The turn buttons: by so many degrees, plus to the left. Null, or why not. */
  turnBy(degrees) {
    const why = !this.running ? 'Only in a run.' : this.pattern ? 'A pattern is playing. A direction key takes over first.' : this.homing ? 'It is coming home. A direction key ends that first.'
      : this.robot.flags & FLAGS.turning ? 'A turn is under way.' : this.keys.size ? 'Release the direction first.'
        : this.fastest >= LIMITS.turnReady ? `The reaction wheels are at ${this.fastest.toFixed(0)}: a turn is asked for below ${LIMITS.turnReady}.` : null;
    this.turnNote = why;
    if (why) return why;
    this.call('turn', degrees);
    this.log('warn', 'Turn by angle asked for', `${degrees}°`);
    return null;
  }

  /** The button "Come home". Null, or why not (SafetyController.Home.cs). */
  comeHome() {
    const why = !this.running ? 'Only in a run: it comes home from where it stands.' : this.homing ? 'It is coming home already.'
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

  // ---- a pattern, played with no key held (SafetyController.Pattern.cs; scenario.py's "pattern") ------------------------------------------------------------
  beginPattern(pattern) {
    this.pattern = { name: pattern.name, steps: pattern.steps, at: 0, since: this.seconds, begun: false, asked: 0, go: 0, roam: null, done: false };
    this.patternNote = null;
    this.log('warn', `Test pattern ON: ${pattern.name}`, `${pattern.steps.length} steps: ${pattern.steps.map(stepText).join(', ')}`);
  }

  get patternText() {
    const p = this.pattern;
    return p ? `Step ${p.at + 1} of ${p.steps.length}: ${stepText(p.steps[p.at])}${p.roam ? ` (${{ drive: 'a leg', settle: 'it stands, then turns', turn: 'a quarter turn to the left', rest: 'it stands, then drives on' }[p.roam.state]})` : ''}. Space stops.` : this.patternNote;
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
    const step = p.steps[p.at], bumped = (robot.flags & FLAGS.bumped) !== 0, turning = (robot.flags & FLAGS.turning) !== 0;
    let waited = t - p.since, over = false, wants = DIRECTIONS.none;
    const stuck = () => {
      this.patternNote = `Step ${p.at + 1} (${stepText(step)}) did not come to an end.`;
      this.stop('app', 'test pattern stuck', 'A turn of the test pattern did not come to an end.');
    };
    if ('stand' in step) over = waited >= step.stand;
    else if ('law' in step) {
      if (!p.begun) { this.call('laws', step.law >> 4, step.law & 15); p.begun = true; this.lawsInUse = step.law; this.log('info', 'Laws chosen', lawText(step.law)); }
      over = waited >= 0.4;
    } else if ('turn' in step) {
      if (!p.begun) {
        if (waited >= 0.2 && this.fastest < LIMITS.turnReady) { this.call('turn', step.turn); p.begun = true; p.asked = t; this.log('warn', 'Turn by angle asked for', `${step.turn}° (test pattern)`); }
      } else over = t - p.asked > 0.6 && !turning;
      if (waited > TURN_MOST) { stuck(); return DIRECTIONS.none; }
    } else if ('home' in step) {
      if (!p.begun) { this.beginHome(); p.begun = true; } else over = this.homing === null;
    } else if ('go' in step) {
      const angle = step.way > 0 ? DIRECTIONS.forward : DIRECTIONS.back;
      if (!p.begun && waited < DRIVE_WAITS && this.fastest >= CALM) return DIRECTIONS.none;   // a drive of a flight pattern waits for calm reaction wheels, 10 s at most
      if (!p.begun) { p.begun = true; p.go = t; }
      waited = t - p.go;                 // its time counts from its first frame
      over = waited >= step.go || (waited > 0.4 && bumped);
      wants = over ? DIRECTIONS.none : angle;
    } else if ('roam' in step) {
      if (!p.begun) { p.begun = true; p.roam = { leg: 0, state: 'drive', until: t + ROAM_LEGS[0], since: t }; }
      const roam = p.roam;
      if (waited >= step.roam && roam.state !== 'drive' && roam.state !== 'turn') { over = true; p.roam = null; } else wants = this.tendRoam(roam, t, bumped, turning);
    }
    if (over) {
      if (p.at + 1 < p.steps.length) {
        Object.assign(p, { at: p.at + 1, since: t, begun: false });
        this.log('info', `Test pattern: step ${p.at + 1} of ${p.steps.length}`, stepText(p.steps[p.at]));
      } else {
        p.done = true;
        this.patternNote = 'The whole pattern was played.';
        this.stop('app', 'test pattern done', 'The pattern was played to its end.');
      }
      return DIRECTIONS.none;
    }
    return wants;
  }

  /** The app's roam, as known commands only: forward until the firmware ends the drive by itself or the leg's time is over, released, 90° left, and again. */
  tendRoam(roam, t, bumped, turning) {
    if (roam.state === 'drive') {
      if (bumped || t >= roam.until) { Object.assign(roam, { state: 'settle', since: t }); return DIRECTIONS.none; }
      return DIRECTIONS.forward;
    }
    if (roam.state === 'settle' && t - roam.since > 2.5 && !bumped && this.fastest < LIMITS.turnReady && Math.abs(this.robot.view[5]) < 2) {
      this.call('turn', 90);
      Object.assign(roam, { state: 'turn', since: t });
    } else if (roam.state === 'turn' && t - roam.since > 0.4 && !turning) Object.assign(roam, { state: 'rest', since: t, leg: roam.leg + 1 });
    else if (roam.state === 'rest' && t - roam.since > 1.5) { Object.assign(roam, { state: 'drive', until: t + ROAM_LEGS[roam.leg % 2] }); return DIRECTIONS.forward; }
    return DIRECTIONS.none;
  }

  // ---- the flight that runs itself (SafetyController.Flight.cs), with a simulated owner at the robot ---------------------------------------------------------
  /** The one click. Says why when it cannot start. */
  beginFlight() {
    const gate = this.flight ? 'a flight is on already.' : this.phase === 'running' || this.phase === 'asked' ? 'a run is on. End it with the Space key, lay the robot down, then click again.' : null;
    if (gate) {
      const message = `The flight cannot start: ${gate}`;
      this.flightNote = message;
      this.log('warn', 'Flight not started', message);
      this.say(message);
      return message;
    }
    const list = FLIGHT_DAY;
    this.flight = { list, at: 0, tries: 0, refusals: 0, whole: 0, skipped: 0, armed: false, waits: false, why: null, since: this.clock };
    this.flightNote = null;
    this.armed = false;                  // the flight arms by itself from here on
    this.log('warn', 'Flight ON: it runs itself', `${list.length} runs: ${list.map(p => p.name).join('; ')}. A run that breaks off is flown again once, then skipped. Space ends it.`);
    this.hand('confirms the arming checklist, once', 1.5, () => {
      const f = this.flight;
      if (!f) return;
      f.armed = true;
      this.armed = true;
      this.log('warn', 'Armed: supervised verification', 'the checklist was confirmed by the simulated owner; it stands for every run of the flight');
      this.say(`${f.list[f.at].name}. Stand it up and let go.`);
      this.ownerStandsItUp();
    });
    return null;
  }

  endFlight(why) {
    const f = this.flight;
    if (!f) return;
    this.flightNote = `The flight ended (${why}): ${f.whole} of ${f.list.length} runs whole${f.skipped ? `, ${f.skipped} skipped` : ''}.`;
    this.flight = null;
    this.hands.next = null;
    this.hands.note = '';
    this.log('warn', 'Flight off', this.flightNote);
  }

  flightRunEnded(reason, never, pattern) {
    const f = this.flight;
    if (!f || !f.armed) return;
    if (reason === 'Space' || reason === 'Esc' || reason === 'STOP') return;   // the owner's stop: stopByOwner ends the flight
    if (pattern?.done) { f.whole++; Object.assign(f, { at: f.at + 1, tries: 0, refusals: 0 }); reason = 'done'; } else if (never) {
      if (++f.refusals >= 5) { this.endFlight('the robot refused the start five times'); this.say('The robot refuses the start. The flight is off.'); return; }
      reason = 'refused';
    } else if (++f.tries >= 2) {
      f.skipped++;
      Object.assign(f, { at: f.at + 1, tries: 0, refusals: 0 });
      this.log('warn', 'Flight: a run is skipped', 'it broke off twice');
    }
    if (f.at >= f.list.length) { this.endFlight('its list is flown'); this.say('The flight is flown.'); return; }
    f.waits = true;
    this.say(reason === 'done' ? `Whole. Next: ${f.list[f.at].name}.` : reason === 'refused' ? 'Not started. Again.' : f.tries === 0 ? `Skipped. Next: ${f.list[f.at].name}.` : 'That run broke off. It is flown again.');
  }

  /** Disarmed in a flight: armed again as soon as the robot lies still. The checklist confirmed at the flight's first arming stands. */
  tendFlight() {
    const f = this.flight;
    if (!f || !f.waits || this.armed) return;
    const [roll, pitch] = this.lean, lies = Math.max(Math.abs(roll), Math.abs(pitch)) >= LIMITS.lying, still = this.fastest < 2 && Math.abs(this.robot.view[5]) < 2;
    f.why = this.robot.running ? 'the stop to be confirmed' : !lies ? 'the robot to lie down' : !still ? 'its wheels to stand still' : null;
    if (f.why) return;
    f.waits = false;
    this.armed = true;
    this.log('warn', 'Armed again (the flight)', `run ${f.at + 1} of ${f.list.length}: ${f.list[f.at].name}; the checklist confirmed at the flight's first arming stands`);
    this.say('Stand it up.');
    this.ownerStandsItUp();
  }

  get flightText() {
    const f = this.flight;
    if (!f) return this.flightNote;
    if (!f.armed) return `The flight is on: ${f.list.length} runs. Arm once, with the checklist; then it runs itself. Space stops a run and ends the flight.`;
    return `Flight: run ${f.at + 1} of ${f.list.length}, ${f.list[f.at].name}${f.tries ? ' (again)' : ''}.${f.waits && f.why ? ` Waiting for: ${f.why}.` : ''} ${this.armed ? 'Space stops the run and ends the flight.' : 'Esc or "End the flight" ends it; Space only does once the robot is armed.'}`;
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
        if (f?.armed) this.beginPattern(f.list[f.at]);
        this.hands.note = '';
      } else if (!robot.running && t - this.asked >= REFUSED_AFTER) {
        this.call('letGo');
        this.end('firmware', `${REASONS[robot.reason] ?? 'it refused'}. No motor ran.`);
      }
    }
    if (this.phase === 'running') this.tend(t);
    this.tendFlight();
    this.room();
    robot.step();
    this.read(t + STEP);
  }

  /** Before a step of a run: the app's own stops, then the one thing it sends. */
  tend(t) {
    const { robot } = this, [roll, pitch] = this.lean, lean = Math.max(Math.abs(roll), Math.abs(pitch));
    if (robot.ran && !robot.running) { this.end('firmware', `${capital(REASONS[robot.reason] ?? 'it switched its motors off')}.`); return; }
    if (lean > LIMITS.lean) { this.stop('app', 'lean', `It is ${lean.toFixed(1)}° away from its zeros; the limit is ${LIMITS.lean}°.`); return; }
    if (this.fastest > LIMITS.wheel) { this.stop('app', 'wheel', `A reaction wheel reads ${this.fastest.toFixed(0)}; the app stops above ${LIMITS.wheel}.`); return; }
    if (this.ran >= this.limit) { this.stop('app', 'run limit', `The run's time of ${this.limit} s was over.`); return; }
    let wants = this.intent(t);
    const asked = this.tendPattern(t);
    if (this.phase !== 'running') return;
    if (this.pattern) wants = asked;
    this.tendHome(t, wants);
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

  /** After a step: the readings, the robot's notes. */
  read(t) {
    const { robot, series } = this, v = robot.view;
    series.t.push(t);
    series.roll.push(v[12]);              // the firmware's own reading of its lean, from the zeros in use: what the app is told
    series.pitch.push(v[13]);
    series.yaw.push(v[2] - this.yaw0);
    series.a.push(v[3] / UNIT);
    series.b.push(v[4] / UNIT);
    series.drive.push(v[5]);
    if (this.phase === 'running') {
      const now = this.wheels;
      for (const i of [0, 1, 2]) if (Math.abs(now[i]) > Math.abs(this.peaks[i])) this.peaks[i] = now[i];
    }
    const what = robot.box[3], a = robot.box[4], b = robot.box[5];
    if (!what) return;
    this.home ??= { ahead: null, left: null, faces: null, course: null, arrivals: 0, arrivedOff: 0, arrivedFaces: 0 };
    if (what === 6) Object.assign(this.home, { ahead: a / 100, left: b / 100 });
    else if (what === 7) Object.assign(this.home, { faces: a / 10, course: b / 10 });
    else if (what === 8) Object.assign(this.home, { arrivals: this.home.arrivals + 1, arrivedOff: a / 1000, arrivedFaces: b / 10 });
    else { this.notes++; this.note = { what, at: t }; this.log('info', `The robot says: ${NOTES[what] ?? `note ${what}`}`, `${a}, ${b}`); }
  }

  /** How far from where the hands let go the wheel truly stands, m, and how far off that direction it truly faces, degrees: the simulation's truth. */
  get truth() {
    const p = this.place, [x, y, faces] = this.homeAt;
    return { away: Math.hypot(p.x - x, p.y - y), off: ((p.faces - faces + 540) % 360) - 180 };
  }
}

const capital = text => text[0].toUpperCase() + text.slice(1);
/** The mean of the last 8 steps: what the robot's fast data tells 25 times a second. */
const mean = ring => { const n = Math.min(8, ring.count); let sum = 0; for (let i = 0; i < n; i++) sum += ring.get(ring.count - 1 - i); return n ? sum / n : 0; };
