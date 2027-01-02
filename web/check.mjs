// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// Run by check.py, which writes the reference first, once for each version: node check.mjs robot-2.0.4.wasm. With --alone: only the second part, which needs no reference.
import { readFileSync, writeFileSync } from 'node:fs';
import { Meter } from './site/measures.js';
import { load, DIRECTIONS, FLAGS, ROLLS, STEP, UNIT } from './site/robot.js';
import { APPROVAL, FLIGHT_DAY, SHOWS, Session, seeded } from './site/app/session.js';
import { SETS, load as loadBench } from './site/algorithm/bench.js';
import { ROOM, SENDS, cushions, roams, roll, wander } from './site/room.js';

const at = name => new URL(name, import.meta.url);
const plant = JSON.parse(readFileSync(at('dist/plant.json')));
const [, , what] = process.argv, alone = what === '--alone';
const wasm = readFileSync(at(`dist/${alone || !what ? 'robot.wasm' : what}`));
let failed = 0;
const check = (ok, text) => { console.log(`${ok ? 'ok  ' : 'FAIL'} ${text}`); if (!ok) failed++; };
const wrap = degrees => ((degrees + 180) % 360 + 360) % 360 - 180;

// 1. The same run as the firmware's own test harness, step by step.
if (!alone) {
  const reference = JSON.parse(readFileSync(at('build/reference.json')));
  const noise = new Float64Array(readFileSync(at('build/noise.bin')).buffer.slice(0));
  const robot = await load(wasm, plant);
  const into = new Float64Array(robot.wasm.memory.buffer, robot.wasm.noise_at(), 12);
  into.set(noise.subarray(0, 12));
  robot.wasm.power_on(plant.roll, plant.pitch, 1, 1);
  const actions = [...reference.actions];
  let worst = 0, commands = 0, motors = 0;
  const meter = new Meter(), moves = {}, asked = { 12: () => meter.begin('drive'), 13: () => meter.release(), 26: () => meter.begin('turn', 90) };
  for (let k = 0; k < reference.rx.length; k++) {
    while (actions.length && actions[0][0] <= k) {
      const [, a] = actions.shift();
      if (a.do === 'hold') robot.wasm.hold(a.value ? 1 : 0);
      else robot.wasm.push(a.roll ?? 0, a.pitch ?? 0, a.yaw ?? 0, Math.round(a.seconds / STEP));
    }
    asked[k * STEP]?.();
    worst = Math.max(worst, Math.abs(robot.view[2] - reference.truth[k][2]));
    const bytes = Buffer.from(reference.rx[k], 'hex');
    robot.rx.set(bytes);
    into.set(noise.subarray(12 * (k + 1), 12 * (k + 2)));
    robot.wasm.step(bytes.length, 1);
    commands = Math.max(commands, ...[0, 1, 2].map(i => Math.abs(robot.view[6 + i] - reference.cmd[k][i])));
    motors += robot.view[9] !== reference.enable[k];
    if (robot.running && k * STEP < 50) {
      meter.step(robot);
      if (meter.last) moves[meter.last.kind] ??= [meter.last.from, meter.last.over, meter.last.end];
    }
  }
  // 2.0.0 and 2.0.1 take longer for the turn than this run has.
  check(moves.drive && (what !== 'robot.wasm' || (moves.turn && meter.stood)), `measured: ${[...Object.keys(moves), ...(meter.stood ? ['stand'] : [])].join(', ')}`);
  if (meter.stood) moves.stand = [meter.stood.from, 0, meter.stood.end];
  writeFileSync(at('build/measures.json'), JSON.stringify({ steps: meter.steps, moves, turn: meter.turn, drive: meter.drive, stand: meter.stand }));
  const on = reference.enable.reduce((sum, e) => sum + (e ? 1 : 0), 0);
  check(on * STEP > (what === 'robot.wasm' ? 53 : 5), `the run is a run: the motors are on for ${(on * STEP).toFixed(1)} s`);
  check(motors === 0, `the motors are on and off in the same steps as in the firmware's own harness (${reference.rx.length} steps)`);
  check(worst < 0.2, `the heading is the same within ${worst.toFixed(4)} degrees`);
  check(commands < 200, `the motor commands are the same within ${commands} of 7200`);
}

// The app in the browser flies the Windows app's flight day: both are held to protocol/flight-patterns.json (there by FlightPatternsFileTests), so that neither changes alone.
if (alone || what === 'robot.wasm') {
  const file = JSON.parse(readFileSync(at('../protocol/flight-patterns.json')));
  check(JSON.stringify(FLIGHT_DAY.map(({ name, steps }) => ({ name, steps }))) === JSON.stringify(file.day) && APPROVAL === file.approval, `the page's flight day is the app's: ${file.day.map(p => `${p.name} (${p.steps.length} steps)`).join(', ')}`);
}

// 2. As the page plays it, with ten different robots' luck.
if (alone) {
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
// The easy start (2.2.0, F6): held 3 degrees to the side and 2 front to back, started in the hands, let go half a second later. The page's button does this.
const held = async (bytes, seed) => {
  const robot = await load(bytes, plant);
  robot.powerOn(seed, [seed % 2 ? 3 : -3, seed % 4 < 2 ? 2 : -2]);
  for (let i = 0; i < 6 / STEP; i++) robot.step();
  robot.start();
  for (let i = 0; i < 0.5 / STEP; i++) robot.step();
  const taken = robot.running, refused = robot.reason;
  if (taken) robot.letGo();
  let wheel = 0;
  for (let i = 0; i < 8 / STEP; i++) { robot.step(); wheel = Math.max(wheel, Math.abs(robot.view[3]), Math.abs(robot.view[4])); }
  return { taken, refused, running: robot.running, reason: robot.reason, wheel: Math.round(wheel / UNIT) };
};
const caught = [];
for (let seed = 1; seed <= 10; seed++) caught.push(await held(wasm, seed));
check(caught.every(c => c.taken && c.running), `let go at an angle, 3 degrees to the side and 2 front to back: ${caught.filter(c => c.running).length} of ${caught.length} are caught and stand ${caught.filter(c => !c.running).map(c => c.taken ? c.reason : `refused ${c.refused}`)}; fastest reaction wheel ${caught.map(c => c.wheel).join(' ')}`);
for (const { id, file } of JSON.parse(readFileSync(at('dist/versions.json')))) { // the older ones: some of them fall when they drive, and that is theirs
  const robot = await load(readFileSync(at(`dist/${file}`)), plant);
  for (let i = 0; i < 6 / STEP; i++) robot.step();
  robot.start();
  robot.letGo();
  for (let i = 0; i < 10 / STEP; i++) robot.step();
  check(robot.running, `version ${id} stands for 10 s`);
  if (id.localeCompare('2.2.0', undefined, { numeric: true }) < 0) {
    const there = await held(readFileSync(at(`dist/${file}`)), 1);
    check(!there.taken && there.refused === 20, `version ${id} refuses to start 3 and 2 degrees off: reason ${there.refused}`);
  }
}
// 2.3.0 (F7): laws to choose from, a wall, the roam. As the page plays them (site/main.js, tend), with ten robots' luck.
if (JSON.parse(readFileSync(at('dist/versions.json')))[0].id.localeCompare('2.3.0', undefined, { numeric: true }) >= 0) {
  // 2.4.0 (F8): every turning law keeps its wheels (0 as flown, 3 soft and on a rolling tyre), and driving law 1 is the dash.
  const kept240 = JSON.parse(readFileSync(at('dist/versions.json')))[0].id.localeCompare('2.4.0', undefined, { numeric: true }) >= 0;
  // 2.5.0 (F9): the soft turn is the standard (it winds up first: slower, and one movement), a drive walks beyond a metre from home, and it comes home.
  const soft250 = JSON.parse(readFileSync(at('dist/versions.json')))[0].id.localeCompare('2.5.0', undefined, { numeric: true }) >= 0;
  // 3.1.0 (F20): driving law 3 is the sprint, 0.5 m/s; what drives at 0.3 m/s is law 2. Into this cushion the sprint ends in 9 of 10 (reason 5, the drive wheel too fast): F21-LOG.
  const fast310 = JSON.parse(readFileSync(at('dist/versions.json')))[0].id.localeCompare('3.1.0', undefined, { numeric: true }) >= 0;
  const stood = async (seed, turn, drive) => {
    const robot = await load(wasm, plant), place = [0, 0];
    robot.powerOn(seed);
    let room = false, roam = null, touched = 0;
    const run = (seconds, each) => {
      for (let i = 0; i < seconds / STEP; i++) {
        const next = roam && robot.running ? wander(roam, robot, robot.seconds) : null;
        if (next) SENDS[next](robot);
        const push = room ? cushions(robot, place) : 0;
        if (push) { robot.push(0, push, 0, STEP); touched++; }
        const before = robot.turns[2];
        robot.step();
        roll(place, robot.turns[2] - before, robot.heading);
        each?.();
      }
    };
    run(6); robot.start(); robot.letGo(); run(5);
    robot.laws(turn, drive); run(1);
    return { robot, place, run, set room(on) { room = on; }, set roam(on) { roam = on ? roams(robot.seconds) : null; }, get touched() { return touched; } };
  };
  const drives = [], turns = [], walls = [], roamed = [];
  for (let seed = 1; seed <= 10; seed++) {
    for (const law of [0, 3]) {          // the walk against the run that keeps its speed: 8 s forward
      const { robot, run } = await stood(seed, 0, law), from = robot.turns[2];
      robot.drive(DIRECTIONS.forward); run(8);
      const metres = (robot.turns[2] - from) * ROLLS;
      robot.drive(DIRECTIONS.none); run(6);
      drives.push({ law, metres, running: robot.running });
    }
    for (const law of [0, 3]) {          // wound up first against the turn that keeps its wheels: a quarter turn to the left
      const { robot, run } = await stood(seed, law, 0), from = robot.heading, began = robot.seconds;
      let wrong = 0, took = null;
      robot.turn(90);
      run(12, () => {
        wrong = Math.min(wrong, robot.heading - from);
        if (took === null && robot.seconds - began > 0.3 && !(robot.flags & FLAGS.turning)) took = robot.seconds - began;
      });
      turns.push({ law, took: took ?? 12, wrong: -wrong, off: Math.abs(wrap(robot.heading - from - 90)), running: robot.running });
    }
    {                                   // the run at 0.3 m/s, into the cushion 1.1 m ahead
      const one = await stood(seed, 0, fast310 ? 2 : 3), { robot, run, place } = one;
      let felt = null, deepest = 0;
      one.room = true;
      robot.drive(DIRECTIONS.forward);
      run(8, () => { deepest = Math.max(deepest, place[0]); if (felt === null && robot.flags & FLAGS.bumped) felt = robot.seconds; });
      robot.drive(DIRECTIONS.none); run(5);
      walls.push({ felt: felt !== null, deepest, touched: one.touched > 0, running: robot.running, reason: robot.reason });
    }
    {                                   // the roam, a minute of it, as the app's: turns that keep their wheels, the stride
      const one = await stood(seed, 3, 1), { robot, run, place } = one, from = robot.turns[2];
      let most = 0, way = 0, last = robot.turns[2];
      one.room = true;
      one.roam = true;
      run(60, () => { way += Math.abs(robot.turns[2] - last) * ROLLS; last = robot.turns[2]; most = Math.max(most, Math.abs(place[0] - ROOM.middle) - ROOM.long / 2, Math.abs(place[1]) - ROOM.wide / 2); });
      roamed.push({ way, most, running: robot.running, reason: robot.reason });
    }
  }
  const of = (rows, law) => rows.filter(r => r.law === law), mean = values => values.reduce((a, b) => a + b, 0) / values.length;
  const walk = mean(of(drives, 0).map(d => d.metres)), fast = mean(of(drives, 3).map(d => d.metres));
  check(drives.every(d => d.running) && fast > (soft250 ? 1.1 : 1.5) && fast > (soft250 ? 1.5 : 2) * walk, `8 s forward: the walk ${walk.toFixed(2)} m, the run that keeps its speed ${fast.toFixed(2)} m, and all ${drives.length} stand afterwards`);
  const wound = of(turns, 0), kept = of(turns, 3);
  if (soft250) {
    // 2.5.0: soft (law 0) winds its wheels up first, and this model's tyre creeps the wrong way meanwhile (the real one did 0.1 degrees on flight 2); brisk (law 3 is law 1).
    check(turns.every(t => t.running && t.off < 8) && mean(wound.map(t => t.took)) < 4 && mean(kept.map(t => t.took)) < 4 && Math.max(...turns.map(t => t.wrong)) < 12,
      `a quarter turn: soft ${mean(wound.map(t => t.took)).toFixed(1)} s and ${mean(wound.map(t => t.wrong)).toFixed(1)} degrees the wrong way first; brisk ${mean(kept.map(t => t.took)).toFixed(1)} s and ${mean(kept.map(t => t.wrong)).toFixed(1)}; off by ${Math.max(...turns.map(t => t.off)).toFixed(1)} degrees at most`);
  } else if (kept240) {
    // The soft turn on a rolling tyre is over only when the tyre is back where it stood: its body arrives as soon, its flag clears seconds later.
    check(turns.every(t => t.running && t.off < 8) && mean(wound.map(t => t.took)) < 2 && Math.max(...turns.map(t => t.wrong)) < 3,
      `a quarter turn, keeping its wheels: ${mean(wound.map(t => t.took)).toFixed(1)} s and ${mean(wound.map(t => t.wrong)).toFixed(1)} degrees the wrong way first; soft and on a rolling tyre, until the tyre is back, ${mean(kept.map(t => t.took)).toFixed(1)} s and ${mean(kept.map(t => t.wrong)).toFixed(1)}`);
  } else
  check(turns.every(t => t.running && t.off < 8) && mean(kept.map(t => t.took)) < 2 && Math.max(...kept.map(t => t.wrong)) < 2,
    `a quarter turn: wound up first ${mean(wound.map(t => t.took)).toFixed(1)} s and ${mean(wound.map(t => t.wrong)).toFixed(0)} degrees the wrong way first; keeping its wheels ${mean(kept.map(t => t.took)).toFixed(1)} s and ${mean(kept.map(t => t.wrong)).toFixed(1)}`);
  check(walls.every(w => w.touched && w.deepest < ROOM.middle + ROOM.long / 2 + 0.05) && walls.filter(w => w.felt && w.running).length >= 7,
    `at 0.3 m/s into the cushion: ${walls.filter(w => w.felt).length} of ${walls.length} feel the wall, ${walls.filter(w => w.running).length} stand afterwards (${walls.filter(w => !w.running).map(w => w.reason)}), the wheel ${Math.max(...walls.map(w => w.deepest - (ROOM.middle + ROOM.long / 2 - ROOM.body))).toFixed(2)} m into it at most`);
  check(roamed.filter(r => r.running).length >= 9 && mean(roamed.map(r => r.way)) > 3 && Math.max(...roamed.map(r => r.most)) < 0.05,
    `a minute of roaming in the room: ${roamed.filter(r => r.running).length} of ${roamed.length} still stand (${roamed.filter(r => !r.running).map(r => r.reason)}), ${mean(roamed.map(r => r.way)).toFixed(1)} m rolled, none left the room`);
  if (soft250) {                        // out, a quarter turn, out again, and "come home": back where it was let go, facing as it did
    const homes = [];
    for (let seed = 1; seed <= 10; seed++) {
      const { robot, run, place } = await stood(seed, 0, 1), faced = robot.heading, [x0, y0] = place;
      robot.drive(DIRECTIONS.forward); run(3); robot.drive(DIRECTIONS.none); run(3);
      robot.turn(90); run(8);
      robot.drive(DIRECTIONS.forward); run(3); robot.drive(DIRECTIONS.none); run(3);
      const out = Math.hypot(place[0] - x0, place[1] - y0);
      robot.home(); run(45);
      homes.push({ out, away: Math.hypot(place[0] - x0, place[1] - y0), off: Math.abs(wrap(robot.heading - faced)), running: robot.running });
    }
    check(homes.every(h => h.running) && homes.filter(h => h.away < 0.15 && h.off < 10).length >= 9 && mean(homes.map(h => h.out)) > 0.5,
      `come home from ${mean(homes.map(h => h.out)).toFixed(2)} m out: ${homes.filter(h => h.away < 0.15 && h.off < 10).length} of ${homes.length} within 0.15 m and 10 degrees; ${(100 * mean(homes.map(h => h.away))).toFixed(0)} cm and ${mean(homes.map(h => h.off)).toFixed(1)} degrees off on average, ${(100 * Math.max(...homes.map(h => h.away))).toFixed(0)} cm and ${Math.max(...homes.map(h => h.off)).toFixed(1)} at most`);
  }
}
}
// 3. The shows and the lost link, as the app in the browser plays them (site/app/session.js), without a browser.
if (alone) {
  const standing = async seed => { const session = new Session(await load(wasm, plant), seeded(seed)); return session; };
  for (const show of SHOWS) {
    const ends = [];
    for (let seed = 1; seed <= 3; seed++) {
      const session = await standing(seed);
      session.beginShow(show.id);
      session.advance(12);
      for (let i = 0; i < 300 && session.pattern; i++) session.advance(1);
      session.advance(3);
      ends.push({ on: session.running && !session.pattern, away: session.truth.away, off: Math.abs(session.truth.off), walls: session.wallHits });
    }
    check(ends.every(e => e.on && e.away < 0.15 && e.off < 6 && e.walls === 0), `the show "${show.name}" ends standing at home: ${ends.map(e => `${(100 * e.away).toFixed(0)} cm and ${e.off.toFixed(1)} degrees off`).join(', ')}`);
  }
  const left = await standing(4);
  left.letGo();
  left.advance(6);
  left.loseLink();
  left.advance(60);
  const stood = left.robot.running;
  left.advance(6);
  check(stood && !left.robot.running && left.robot.reason === 7, 'without a link it stands for 60 s and more, and switches its motors off after 63 s (reason 7)');
}
// 4. The algorithm's page (site/algorithm): its robot is algorithm/live's. Each law stands, bears a push it can bear, falls to one that is too hard, and its observer finds a weight.
if (alone) {
  const bench = await loadBench(readFileSync(at('dist/algorithm/robot.wasm')), JSON.parse(readFileSync(at('dist/algorithm/robot.json'))));
  // F31: it stands as calmly as the real one. Front to back flight 13 had 2.2 to 2.3 deg/s at 10 kHz; the middle of 60 seconds, each the root mean square of means of four ticks.
  const calm = [];
  for (let seed = 1; seed <= 3; seed++) {
    bench.stand(SETS.leans, seed);
    for (let second = 0; second < 20; second++) {
      let squares = 0;
      for (let i = 0; i < 50; i++) { let sum = 0; for (let k = 0; k < 4; k++) { bench.step(); sum += bench.value('pitch_rate') / 4; } squares += sum * sum; }
      calm.push(Math.sqrt(squares / 50));
    }
  }
  const middle = calm.sort((a, b) => a - b)[30];
  check(middle > 1.5 && middle < 2.7, `the algorithm's page: its robot tips at ${middle.toFixed(2)} deg/s as it stands, flight 13 had 2.2 to 2.3`);
  for (const [name, set] of Object.entries(SETS)) {
    let stood = 0, far = 0, fell = 0, found = 0, kept = 0, told = 0;
    for (let seed = 1; seed <= 10; seed++) {
      bench.stand(set, seed);
      bench.push(seed % 2 ? 50 : 0, seed % 2 ? 0 : 50);
      let gone = 0, note = 0;
      for (let i = 1; i <= 1000 && bench.step(); i++) {
        far = Math.max(far, Math.abs(bench.value('roll')), Math.abs(bench.value('pitch')));
        if (!bench.law) gone ||= i;
        if (bench.value('note') === 25) note ||= i;
      }
      kept += !gone;
      told += set === 1 || gone === note;                       // the page's own sign of who has the robot, and the firmware's (NOTE_ALG)
      stood += bench.on && !bench.over;
      const before = bench.look().balanceSeen;
      bench.weight(-1);
      bench.run(2000);
      found += bench.look().balanceSeen - before;
      bench.stand(set, seed);
      bench.push(130, 0);
      bench.run(1000);
      fell += bench.over;
    }
    check(kept === (set === 1 ? 0 : 10) && told === 10, `who has the robot after a push, as the firmware notes it: the algorithm keeps it in ${kept} of 10`);
    check(stood === 10 && far < 8 && fell === 10 && Math.abs(found / 10 + 1) < 0.25, `the algorithm's page, set ${set} (${name}): ${stood} of 10 bear a push of 50 deg/s and lean ${far.toFixed(1)} deg at most, ${fell} of 10 fall at 130, and the observer finds ${(-found / 10).toFixed(2)} of a weight's 1.00 deg in 10 s`);
  }
}
process.exitCode = failed ? 1 : 0; // not exit(): on Linux it hung with WebAssembly still being compiled
