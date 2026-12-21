// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// Run by check.py, which writes the reference first. With --alone: only the second part, which needs no reference.
import { readFileSync } from 'node:fs';
import { load, DIRECTIONS, STEP } from './site/robot.js';

const at = name => new URL(name, import.meta.url);
const plant = JSON.parse(readFileSync(at('dist/plant.json')));
const wasm = readFileSync(at('dist/robot.wasm'));
let failed = 0;
const check = (ok, text) => { console.log(`${ok ? 'ok  ' : 'FAIL'} ${text}`); if (!ok) failed++; };
const wrap = degrees => ((degrees + 180) % 360 + 360) % 360 - 180;

// 1. The same run as the firmware's own test harness, step by step.
if (!process.argv.includes('--alone')) {
  const reference = JSON.parse(readFileSync(at('build/reference.json')));
  const noise = new Float64Array(readFileSync(at('build/noise.bin')).buffer.slice(0));
  const robot = await load(wasm, plant);
  const into = new Float64Array(robot.wasm.memory.buffer, robot.wasm.noise_at(), 12);
  into.set(noise.subarray(0, 12));
  robot.wasm.power_on(plant.roll, plant.pitch, 1, 1);
  const actions = [...reference.actions];
  let worst = 0, commands = 0, motors = 0;
  for (let k = 0; k < reference.rx.length; k++) {
    while (actions.length && actions[0][0] <= k) {
      const [, a] = actions.shift();
      if (a.do === 'hold') robot.wasm.hold(a.value ? 1 : 0);
      else robot.wasm.push(a.roll ?? 0, a.pitch ?? 0, a.yaw ?? 0, Math.round(a.seconds / STEP));
    }
    worst = Math.max(worst, Math.abs(robot.view[2] - reference.truth[k][2]));
    const bytes = Buffer.from(reference.rx[k], 'hex');
    robot.rx.set(bytes);
    into.set(noise.subarray(12 * (k + 1), 12 * (k + 2)));
    robot.wasm.step(bytes.length, 1);
    commands = Math.max(commands, ...[0, 1, 2].map(i => Math.abs(robot.view[6 + i] - reference.cmd[k][i])));
    motors += robot.view[9] !== reference.enable[k];
  }
  const on = reference.enable.reduce((sum, e) => sum + (e ? 1 : 0), 0);
  check(on * STEP > 53, `the run is a run: the motors are on for ${(on * STEP).toFixed(1)} s`);
  check(motors === 0, `the motors are on and off in the same steps as in the firmware's own harness (${reference.rx.length} steps)`);
  check(worst < 0.2, `the heading is the same within ${worst.toFixed(4)} degrees`);
  check(commands < 200, `the motor commands are the same within ${commands} of 7200`);
}

// 2. As the page plays it, with ten different robots' luck.
const stands = [];
for (let seed = 1; seed <= 10; seed++) {
  const robot = await load(wasm, plant);
  robot.powerOn(seed);
  const run = (seconds, each) => { for (let i = 0; i < seconds / STEP; i++) { robot.step(); each?.(); } };
  run(6);
  robot.start();
  robot.letGo();
  run(6);
  let rolled = robot.turns[2];
  robot.drive(DIRECTIONS.forward); run(3);
  const forward = robot.turns[2] - rolled;
  robot.drive(DIRECTIONS.none);
  run(4);
  rolled = robot.turns[2];
  robot.drive(DIRECTIONS.back); run(3);
  const back = robot.turns[2] - rolled;
  robot.drive(DIRECTIONS.none);
  run(5);
  const heading = robot.heading;
  robot.turn(90);
  run(30);
  const turned = robot.heading - heading;
  robot.push(60, 40, 0, 0.1);
  run(10);
  stands.push({ running: robot.running, reason: robot.reason, forward, back, turned });
}
check(stands.every(s => s.running), `it still stands after driving, a turn and a push: ${stands.filter(s => s.running).length} of ${stands.length} ${stands.filter(s => !s.running).map(s => s.reason)}`);
check(stands.every(s => s.forward > 0.5 && s.back < -0.5), `forward rolls forward and back rolls back: turns of the wheel in 3 s: ${stands.map(s => `${s.forward.toFixed(1)}/${s.back.toFixed(1)}`).join(' ')}`);
check(stands.every(s => Math.abs(wrap(s.turned - 90)) < 8), `90 degrees left is 90 degrees left: ${stands.map(s => s.turned.toFixed(0)).join(' ')}`);
process.exitCode = failed ? 1 : 0; // not exit(): on Linux it hung with WebAssembly still being compiled
