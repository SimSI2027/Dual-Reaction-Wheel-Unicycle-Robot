// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// The live bench in the browser (web/sim/algorithm.c): today's firmware round the robot fitted to the flown recordings, 200 steps a second, and what its observer believes.

export const STEP = 0.005;
export const SETS = { leans: 9, next: 10, old: 1 };     // the hold's sets of firmware 3.9.1 (docs/ALGORITHM.md, chapter 9): 3.8.0's, which flew last and which 3.9.1 still has tick for tick; 3.9.0's, which 3.9.1 has tick for tick as well (its own set 11 differs only where it drives: the fence, the knock, the ring); the law by hand
const FACTORY = [3, 1];                                       // deg: the zeros stored in the robot; the firmware counts its angles from there
const START = [0x79, 0x62, 1, 0x0A, 0x0D];

const crc8 = bytes => bytes.reduce((crc, byte) => {
  crc ^= byte;
  for (let i = 0; i < 8; i++) crc = crc & 0x80 ? ((crc << 1) ^ 0x07) & 0xFF : (crc << 1) & 0xFF;
  return crc;
}, 0);
const command = (code, value) => {
  const body = [code, (value >> 8) & 0xFF, value & 0xFF];
  return [0x79, 0x78, ...body, crc8(body), 0x0A, 0x0D];
};

export const load = async (bytes, numbers) => {
  const { instance } = await WebAssembly.instantiate(bytes, {});
  instance.exports._initialize?.();
  return new Bench(instance.exports, numbers);
};

export class Bench {
  constructor(wasm, numbers) {
    if (wasm.params_count() !== numbers.params.length || wasm.columns() !== numbers.columns.length) throw new Error('robot.wasm and robot.json do not belong together');
    Object.assign(this, { wasm, numbers });
    new Float64Array(wasm.memory.buffer, wasm.params_at(), numbers.params.length).set(numbers.params);
    new Float64Array(wasm.memory.buffer, wasm.world_at(), numbers.world.length).set(numbers.world);
    this.row = new Float64Array(wasm.memory.buffer, wasm.rows_at(), numbers.columns.length);
    this.seen = new Float64Array(wasm.memory.buffer, wasm.seen_at(), 16);
    this.at = Object.fromEntries(numbers.columns.map((name, i) => [name, i]));
  }

  send(bytes) { bytes.forEach(b => this.wasm.byte(b)); this.wasm.send(); }
  run(ticks) { for (let i = 0; i < ticks && !this.over; i++) this.step(); }

  /** Held upright, told which law, started, let go, and standing for ten seconds: what takes the robot a quarter of a minute is over in a moment here. */
  stand(set, seed = 1) {
    this.wasm.power_on(0, 0, this.numbers.late, seed, ...this.numbers.known);
    this.over = false;
    this.ticks = 0;
    this.run(5.4 / STEP);
    this.send(command(0x63, 0x11));
    this.run(20);
    this.send(command(0x67, 0x0100 | set));
    this.run(20);
    if (this.wasm.set_of_hold() !== set) throw new Error(`the firmware did not take set ${set}`);
    this.send(START);
    this.wasm.hold(0);
    this.run(10 / STEP);
    this.ticks = 0;
  }

  /** One tick of 5 ms. false once it lies on the floor. */
  step() {
    if (this.over) return false;
    this.over = this.wasm.run(1) < 1 || Math.abs(this.value('roll')) > 60 || Math.abs(this.value('pitch')) > 60;
    this.wasm.look();
    this.ticks++;
    return !this.over;
  }

  value(name) { return this.row[this.at[name]]; }
  /** Whether the algorithm commands in this tick, or the old law: chosen, or because the guard gave the robot back to it. */
  get law() { return this.wasm.has() !== 0; }
  get on() { return this.value('on') !== 0; }
  get seconds() { return this.ticks * STEP; }

  /** A shove: how fast it tips a free body, deg/s, over a tenth of a second. */
  push(roll, pitch) { const n = 20; this.wasm.push(roll / (n * STEP), pitch / (n * STEP), 0, n); }
  steer(angle) { this.wasm.steer(angle); }
  weight(roll) { this.wasm.weight(roll, 0); }

  /** The body's real lean and what the observer takes it for, both in degrees from where the robot really balances; the balance point in degrees on the robot's own scale. */
  look() {
    const s = this.seen;
    return {
      roll: this.value('roll'), pitch: this.value('pitch'), rollSeen: s[7], pitchSeen: s[0],
      balance: s[14], balanceSeen: s[11] + FACTORY[0], balancePitch: s[15], balancePitchSeen: s[5] + FACTORY[1],
      law: this.law, friction: s[4], command: s[6], lean: s[12], tipping: s[13], rest: s[6] - s[12] - s[13], a: this.value('a'), b: this.value('b'), drive: this.value('v'), heading: this.value('yaw'), way: this.value('way'),
    };
  }
}
