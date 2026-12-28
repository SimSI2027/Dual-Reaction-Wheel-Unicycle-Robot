// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// The simulated robot: robot.wasm holds the open firmware, unchanged, and the model fitted to the real robot's recordings (web/sim/sim.c).
// This file feeds it as the app feeds the real one: a joystick frame every 0.2 s while it is connected, a start, a stop.

export const STEP = 0.005;
const HEARTBEAT = 40;            // steps between two frames
const RX_PER_STEP = 32;

/** What a reading means in turns: the reaction wheels' sensors give 4096 counts a turn (from the robot's documents), the drive wheel 3117 (measured). */
export const COUNTS = { a: 4096, b: 4096, drive: 3117 };
/** The robot's own unit for a reaction wheel: counts of 5 ms divided by 20. */
export const UNIT = 20;

export const DIRECTIONS = { none: 510, forward: 270, back: 90, left: 180, right: 0 };
/** Four of the firmware's flags: it turns by an angle; a drive ended by itself, at a wall or with its reaction wheels used up (2.3.0 on); it is coming home (2.5.0) or
    drives by distance (2.7.0); it lost its link, ended its order and holds its place (2.9.1). */
export const FLAGS = { turning: 32, bumped: 4096, homing: 16384, linkHeld: 32768 };
/** Metres the robot rolls with one turn of its drive wheel: its radius, 33 mm, is measured. */
export const ROLLS = 2 * Math.PI * 0.033;

// The firmware's own rules, in words (docs/firmware-spec/04-safety.md).
export const REASONS = {
  1: 'it leaned more than 15 degrees', 2: 'the battery was low', 3: 'a reaction wheel was too fast', 4: 'a reaction wheel had full power for too long',
  5: 'the drive wheel was too fast', 6: 'the drive wheel had full power for too long', 7: 'no frame came in time', 8: 'the angle sensor did not make sense',
  9: 'the program was started again', 10: 'a control step was late', 11: 'it was held at the start',
  20: 'it is too far from upright', 21: 'it moves too much', 22: 'a wheel still turns', 24: 'its angles have not settled',
};

const crc8 = bytes => bytes.reduce((crc, byte) => {
  crc ^= byte;
  for (let i = 0; i < 8; i++) crc = crc & 0x80 ? ((crc << 1) ^ 0x07) & 0xFF : (crc << 1) & 0xFF;
  return crc;
}, 0);
const joystick = angle => [0x79, 0x64, Math.min(angle, 255), angle - Math.min(angle, 255), 0x0A, 0x0D];
const key = k => [0x79, 0x62, k, 0x0A, 0x0D];
const command = (code, value) => {
  const body = [code, (value >> 8) & 0xFF, value & 0xFF];
  return [0x79, 0x78, ...body, crc8(body), 0x0A, 0x0D];
};

/** bytes: one version's robot.wasm. */
export async function load(bytes, plant) {
  const { instance } = await WebAssembly.instantiate(bytes, {});
  const wasm = instance.exports;
  wasm._initialize?.();
  if (!wasm.fits()) throw new Error('robot.wasm and plant.json do not belong together');
  new Float64Array(wasm.memory.buffer, wasm.params_at(), plant.params.length).set(plant.params);
  wasm.knows(...(plant.known ?? [0, 0]));   // what the board's file has of the sensor's misfit: only a firmware from 2.8.0 on is built with it
  return new Robot(wasm, plant);
}

export class Robot {
  constructor(wasm, plant) {
    this.wasm = wasm;
    this.plant = plant;
    this.view = new Float64Array(wasm.memory.buffer, wasm.view_at(), 20);
    this.rx = new Uint8Array(wasm.memory.buffer, wasm.rx_at(), RX_PER_STEP);
    /** What the law told its black box in the last step (2.3.0 on; firmware/tests/model/shim.c, sim_box): [3] a note, 0 for none, [4] and [5] its two values. */
    this.box = new Int32Array(wasm.memory.buffer, wasm.box_at(), 11);
    /** Called with every frame that goes to the firmware: its name and its bytes. */
    this.sent = null;
    this.powerOn(1);
  }

  /** Switched on, held by hands: upright, or so many degrees off its balance point sideways and front to back. */
  powerOn(seed, tilt = [0, 0]) {
    this.wasm.power_on(this.plant.roll + tilt[0], this.plant.pitch + tilt[1], seed, 0);
    this.tilt = tilt;
    this.steps = 0;
    this.pending = [];
    this.direction = DIRECTIONS.none;
    this.held = true;
    this.powered = true;
    this.linked = true;          // the Bluetooth link: false, and nothing the app sends arrives, not even the released stick
    this.spoil = { drop: 0, garble: 0 };   // so many of the next frames are lost on the way, or arrive with a wrong bit
    this.ran = false;            // it has balanced since it was switched on
    this.turns = [0, 0, 0];      // how far each wheel has turned: A, B, drive
  }

  get seconds() { return this.steps * STEP; }
  get lean() { return [this.view[0], this.view[1]]; }
  get heading() { return this.view[2]; }
  get running() { return this.view[9] !== 0; }
  get reason() { return this.view[10]; }
  get flags() { return this.view[11]; }
  get fallen() { return Math.abs(this.view[0]) > 30 || Math.abs(this.view[1]) > 30; }

  /** A frame of the app's. Without a link nothing is sent at all. False when it did not get through whole. */
  frame(name, bytes) {
    if (!this.linked) return false;
    this.sent?.(name, bytes);
    if (this.spoil.drop > 0) { this.spoil.drop--; return false; }
    if (this.spoil.garble > 0) { this.spoil.garble--; this.pending.push(...bytes.map((b, i) => (i === 1 ? b ^ 0x10 : b))); return false; }
    this.pending.push(...bytes);
    return true;
  }
  /** The Bluetooth link: lost, the firmware hears nothing (2.9.1 ends its order after a second, holds its place and switches off after 63 s). */
  link(on) { this.linked = on; if (!on) this.pending = []; }
  /** The power switch: off, no firmware and no motor. */
  power(on) { this.powered = on; this.wasm.power(on ? 1 : 0); }
  /** What the firmware measures of the battery, volts. The model's motors do not grow weaker with it. */
  charge(volts) { this.wasm.charge(Math.round(volts * 1000)); }
  /** The start button on the robot. */
  button() { this.wasm.button(); }
  start() { this.frame('start', key(1)); }
  stop() { this.frame('stop', key(2)); }
  letGo() { this.held = false; this.wasm.hold(0); }
  /** A turn by an angle, plus to the left. */
  turn(degrees) { this.frame('turn', command(0x10, Math.round(degrees * 10))); }
  endTurn() { this.frame('end the turn', command(0x11, 0)); }
  /** 2.3.0 on: the law for turning and the one for driving, 0 to 3 each. The firmware takes them only while it stands between two moves, or with its motors off. */
  laws(turn, drive) { this.frame('laws', command(0x63, (turn << 4) | drive)); }
  /** 2.5.0 on: come home. The firmware keeps where it was let go and which way it faced; it turns towards that place, drives there and turns back. */
  home() { this.frame('come home', command(0x64, 0)); }
  /** 2.9.3 on: the gyro's scale, to the left and to the right, in steps of 1/4000, -127 to 127 (RAM only; taken with the motors off). */
  scale(left, right) { this.frame('the gyro\'s scale', command(0x66, ((left & 0xFF) << 8) | (right & 0xFF))); }
  /** The simulated gyro reads so much too little (0.014: 1.4 %); from the next time it is switched on. */
  misses(part) { new Float64Array(this.wasm.memory.buffer, this.wasm.params_at(), this.plant.params.length)[this.plant.gyro] = 1 + part; }
  /** 2.7.0 on: drive by distance, so many quarter turns of the drive wheel (5.2 cm each), forward or, below zero, back. The firmware drives and stops by itself. */
  go(quarters) { this.frame('drive by distance', command(0x65, quarters)); }
  push(roll, pitch, yaw, seconds) { this.wasm.push(roll, pitch, yaw, Math.round(seconds / STEP)); }
  /** A hard wall (web/sim/sim.c): counts the tyre may still roll ahead and behind, negative for none; says whether the tyre was at one since it was last asked. */
  walls(ahead, behind, kick) { return this.wasm.walls(ahead, behind, kick); }
  /** What is under the drive wheel: rolling resistance and slope, degrees. */
  ground(resist, slope) { this.wasm.ground(resist, slope); }

  /** The direction whose key is held. */
  drive(direction) {
    if (direction !== this.direction) {
      this.direction = direction;
      this.frame('joystick', joystick(direction));
    }
  }

  step() {
    if (this.linked && this.steps % HEARTBEAT === 0 && this.pending.length === 0) this.frame('joystick', joystick(this.direction));
    const bytes = this.pending.splice(0, RX_PER_STEP);
    this.rx.set(bytes);
    this.wasm.step(bytes.length, 0);
    this.steps++;
    this.ran ||= this.running;
    this.turns[0] += this.view[3] / COUNTS.a;
    this.turns[1] += this.view[4] / COUNTS.b;
    this.turns[2] += this.view[5] / COUNTS.drive;
  }
}
