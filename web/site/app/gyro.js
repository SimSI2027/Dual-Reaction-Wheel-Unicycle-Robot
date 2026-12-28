// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// The gyro's calibration at a wall (the owner's order F17; open firmware 2.9.3 on), step for step as the Windows app has it:
// app/src/BalanceControl.Core/Devices/Unicycle/GyroCalibration.cs. Motors off: the robot is held upright with one side flat against a wall, turned three full
// turns to the left and set flat again, then three to the right. The wall says that is 1080 degrees each time; the robot's own direction says what its gyro
// made of it. It only listens: it is fed readings and hands back what is to be said.
export const TRUTH = 1080, STEPS_PER_ONE = 4000, MOST = 127;
const STILL_WITHIN = 0.2, STILL_FOR = 1.5, WRONG_FOR = 4, TURNS_WITHIN = 0.05, HALF_MOST = 60, SIDES_APART = 0.3, RESULT_MOST = 3, REFUSALS_MOST = 3;
export const AGREES = 0.2;
export const WORDS = {
  wall: 'Hold it upright, one side flat against the wall.',
  left: 'Start: three full turns to the left, then flat against the wall again.',
  right: 'And three to the right, then flat against the wall again.',
};
export const percent = steps => (steps * 100) / STEPS_PER_ONE;
const signed = v => `${v < -0.049 ? '-' : v > 0.049 ? '+' : ''}${Math.abs(v).toFixed(1)}`;
export const scaleText = ([left, right]) => `${signed(percent(left))} %, ${signed(percent(right))} %`;
const side = steps => (Math.abs(percent(steps)) < 0.05 ? 'right' : `${Math.abs(percent(steps)).toFixed(1)} per cent too ${steps > 0 ? 'little' : 'much'}`);
export const spoken = ([left, right]) => (Math.abs(left - right) < 2 ? `The gyro reads ${side(left)}.` : `To the left the gyro reads ${side(left)}, to the right ${side(right)}.`);
const mean = values => values.reduce((sum, v) => sum + v, 0) / values.length;

export class GyroCalibration {
  /** inForce: the scale the robot counts with while it is measured, [left, right] in steps of 1/4000. */
  constructor(inForce = [0, 0]) {
    Object.assign(this, { inForce, stage: 'wall', next: 'left', still: [], creeps: [], from: null, moved: false, tilted: false, refusals: 0, left: null, seconds: { left: 0, right: 0 }, result: null, failed: null });
  }

  get over() { return this.stage === 'over'; }
  get text() {
    return this.over ? this.failed ?? 'Calibration of the gyro: done.' : this.stage === 'wall' ? `Calibration of the gyro: ${WORDS.wall[0].toLowerCase()}${WORDS.wall.slice(1)}`
      : `Calibration of the gyro: three full turns to the ${this.stage}, then flat against the wall.`;
  }

  /** One reading: seconds, the robot's own direction in degrees (not wrapped), and whether it is held within 10 degrees of upright. Says what is to be said, or null. */
  take(at, heading, upright) {
    if (this.over) return null;
    if (this.stage === 'wall') {
      if (!upright) { this.still = []; return null; }
      if (!this.stands(at, heading)) return null;
      Object.assign(this, { stage: this.next, from: this.standing(), moved: false, tilted: false });
      return WORDS[this.stage];
    }
    if (!this.moved) {
      // until it moves off, the stand goes on: the longer it lasted, the better its creep is known
      if (Math.abs(heading - this.from.heading) <= STILL_WITHIN && upright) {
        this.still.push([at, heading]);
        this.from = this.standing();
        return at - this.from.at > HALF_MOST ? this.refused('Nothing moved.') : null;
      }
      this.moved = true;
      this.creeps.push(this.from.creep);
      this.still = [];
    }
    this.tilted ||= !upright;
    if (at - this.from.at > HALF_MOST) return this.refused('That took longer than a minute.');
    if (!this.stands(at, heading)) return null;
    const turned = heading - this.from.heading, right = this.stage === 'right';
    if (Math.abs(turned) < 90) return null;                       // it has only just begun
    if (Math.abs(turned - (right ? -TRUTH : TRUTH)) > TRUTH * TURNS_WITHIN) {
      if (this.still.at(-1)[0] - this.still[0][0] < WRONG_FOR) return null;   // a new grip, perhaps
      return this.refused(turned > 0 === right ? `That was to the ${right ? 'left' : 'right'}.` : `That was ${Number((Math.abs(turned) / 360).toFixed(1))} turns, not three.`);
    }
    if (this.tilted) return this.refused('It leaned more than ten degrees.');
    const to = this.standing();
    this.seconds[this.stage] = to.at - this.from.at;
    if (!right) {
      Object.assign(this, { left: turned, stage: 'right', from: to, moved: false, refusals: 0 });
      return WORDS.right;
    }
    this.creeps.push(to.creep);
    return this.finish(this.left, turned);
  }

  refused(why) {
    this.still = [];
    if (++this.refusals >= REFUSALS_MOST) return this.giveUp(`${why} It was asked for ${REFUSALS_MOST} times.`);
    Object.assign(this, { next: this.stage, stage: 'wall', from: null });   // the half is made again from a new stand; a left half that was good stays
    return `${why} Again. ${WORDS.wall}`;
  }

  giveUp(why) {
    this.stage = 'over';
    this.failed = `The gyro is not calibrated: ${why[0].toLowerCase()}${why.slice(1)}`;
    return this.failed;
  }

  finish(left, right) {
    const creep = mean(this.creeps), l = left - creep * this.seconds.left, r = right - creep * this.seconds.right;
    const fresh = (steps, turned) => ((1 + steps / STEPS_PER_ONE) * TRUTH) / Math.abs(turned) - 1;
    let [a, b] = [fresh(this.inForce[0], l), fresh(this.inForce[1], r)];
    const averaged = Math.abs(a - b) * 100 <= SIDES_APART;
    if (averaged) a = b = (a + b) / 2;
    if (Math.max(Math.abs(a), Math.abs(b)) * 100 > RESULT_MOST) return this.giveUp(`It would be ${signed(a * 100)} and ${signed(b * 100)} per cent, and more than ${RESULT_MOST} is not believed.`);
    this.result = { scale: [a, b].map(part => Math.round(part * STEPS_PER_ONE)), left: l, right: r, creep, averaged };
    this.stage = 'over';
    return `Done. ${spoken(this.result.scale)}`;
  }

  /** Adds a reading; true once the direction stayed within its band for so long. */
  stands(at, heading) {
    this.still.push([at, heading]);
    while (Math.max(...this.still.map(s => s[1])) - Math.min(...this.still.map(s => s[1])) > STILL_WITHIN) this.still.shift();
    return this.still.at(-1)[0] - this.still[0][0] >= STILL_FOR;
  }

  /** The stand as a line through its readings: where it was in the middle of its time, and how fast it crept. */
  standing() {
    const at = mean(this.still.map(s => s[0])), heading = mean(this.still.map(s => s[1])), spread = this.still.reduce((sum, s) => sum + (s[0] - at) ** 2, 0);
    return { at, heading, creep: spread > 0 ? this.still.reduce((sum, s) => sum + (s[0] - at) * (s[1] - heading), 0) / spread : 0 };
  }
}
