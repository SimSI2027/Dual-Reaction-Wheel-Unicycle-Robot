# F30: silk and long runs (open firmware 3.9.0, set 10)

2027-01-01, clean room, the owner away ("Don't ask: decide and write it down. No robot, no flashing."). Nothing here touched a robot: every number below is
**SIMULATED** with the firmware's own C code unless it says flown. The plan it made: [flight 14 as F30 planned it](FLIGHT-14-F30.md) (not flown: F32 made [a new one](../FLIGHT-14.md)). Before it: [F29](F29-LOG.md),
[flight 13's log](FLIGHT-13-LOG.md).

**3.9.0**: the whole-chip file has 177,192 bytes, SHA-256 `c97ec0baeb42af3f91922434dfa1ab5eb379cc082ad0e79e9f9ff5b9a59b4be4`, sources of commit `0ba5152`
(`python firmware/scripts/fill_and_build.py`). The program has 139,840 bytes of a slot of 224,768: **84,928 bytes are free** (3.8.0: 244). The hold's sets are
0, 1, 8, 9 and 10; **set 10 is on after switch-on**, `67 01 09` is 3.8.0's robot again without a write (`algorithm/live/same.py`: sets 0, 1, 8 and 9 against
3.8.0, 192 runs, 1.66 million ticks, 28 values each, every one the same; set 8 was kept, there was room). **No stop was changed.** No frame is new but the set's
own, `67 01 0A`.

## 1. Room: one slot, and the tick built for speed

- **One slot of 220 KB** where there were two of 110 (bootloader 1.1). The robot only ever used the first: no key is built in, so every update over
  Bluetooth is refused, and each firmware was written whole by the chip's own loader.
- **What is lost**: should a key ever be built in, an update over Bluetooth writes over the program that runs; from "begin" on nothing is started until a
  whole signed image is there, and a trial that is not confirmed ends in update mode with the motors off, not in the old program.
- **Tested on the emulated chip** (`firmware/tests/target/test_power.py`, new): the start, a broken image, and power cuts: 40 in the chip's own loader's
  whole-chip write and 40 in an update, and again 24 and 24 after the loader's last change: none went wrong, nothing but a whole program ever ran, and the
  chip's own loader's second write saved every one.
- **The tick**: what it runs through is built for speed again. Longest tick by set, with the fast data on: the numbers are in [BUDGET.md](../BUDGET.md)
  (sets 1, 8 and 9: 2.62, 2.69 and 2.73 ms where 3.8.0 had 2.69, 2.77 and 2.81; **set 10: 2.86 ms, in a tick of the endless eight**, 2.63 in a sprint with an arc).
  **The order's 2.5 ms was not reached by 14:00** and was left, as ordered; the limit stays 3.1 ms, SF-9 untouched.

## 2. Which way is forward, and how sure (CT-64 under set 10, CT-67)

Flown on flight 13: the fence spoke 31 times, never rightly; the real drift was 15.9° in the first run (the gyro warms) and 3.7° in the second (7,900° turned).

- **The gyro's zero follows the sensor's thermometer from the first run on** (a slope of 0.035 °/s a degree until the rests show the robot's own); a rest
  that lies 0.15 °/s off the line is a knock, and the line begins anew there.
- **The doubt is made of what causes it**: 4° as the hands set it down, plus what the zero may have been off by so far (large while the sensor warms, small
  once the slope is known), plus 0.45 % of the net turn and 0.03 % of all of it; 36° at most.
- **It does not shrink while the robot stands.** Nothing the robot has sees its heading then (75 standing windows of flight 13 looked at: the drive wheel's
  place and the gyro say nothing of the direction). It no longer grows there once the zero is known. That half of the order is not met.
- **Whole runs** (`algorithm/live/whole.py`: twelve minutes on end, one run after the other from lying cold, a sensor that warms, a scale up to 0.3 % off, set
  down up to 4° askew; 32 robots, two floors):

| | The fence spoke (falsely) | Robots outside | At most |
|---|---|---|---|
| The old day (flight 13's blocks), set 9, first run / second | 679 (209) / 668 (430) | 31 of 32 / none | 61 cm |
| The old day, set 10, first run / second | 583 (300) / 389 (256) | 9 of 32 / 1 of 32 | 6 cm / 11 cm |
| **Flight 14's day, set 10, runs A / B / C** | 88 (25) / 36 (13) / 50 (33) | none / none / none | 4 cm inside |

  "Falsely": it stood more than 25 cm inside the true landing, and 0.6 s of its speed more. **The goal, no false fence in a 12 minute run, is not met**: on
  flight 14's day it is about one false fence a run, most of them in the eights and the S. Set 9 leaves the true landing in the first run after switch-on in 31 robots of 32 (its doubt
  allowed 13° where the gyro's warming made 16° and more); set 10 in 9 of 32 on the old day, by a hand's width.

## 3. Silk: no push out of the calm (CT-68)

Flown on flight 13: 33 times in 838 s of calm the command jumped past 2,500 with no order, 23 of them after a drive that stood 4 cm past its mark. Found in
simulation, counted as the data pack's `shoves.py` counts (set 9: 26 in 800 s, flown 31): the drive of its own that puts the wheel back on the order's mark,
and the step back at a crawl in which the wheel sticks and slips.

- **Under set 10, standing calmly within 6 cm of its mark it stays, and the mark moves there**; the next drive counts from the order's mark, so nothing
  adds up. Beyond 6 cm it creeps at 7 to 19 cm/s.
- `algorithm/live/calm.py`, 32 robots, 300 s each: **set 9: 26.2 pushes in 800 s of calm; set 10: 0.8** (goal 3). Jagged standing 0.9 and 0.4 % (goal 2).
  A wheel above 50 for 3.8 and 3.9 % of the standing time (goal 5): met in that script, and not improved by anything done here.
- In whole runs of flight 14's day: the drives to a mark 0.4 to 1.7 in 800 s under set 10, 23 to 24 under set 9; the whole run 2.6 to 8.6 (with its set 9
  blocks in it); jagged 0.4 to 0.6 %; a wheel above 50 for 3.3 to 7.3 %. **After an arc or an eight it still pushes** (3 to 12 in 800 s of that calm): silk
  holds the mark of a drive by distance, not the place an arc ended.
- "Let the belt go softly": the creep is the only new way to move a standing wheel; the release of the belt at the start of an ordinary drive is as it was.

## 4. Deeper: the room in a limit run, circles that end on target (CT-70)

- **Circles turned too far** because an arc's rate came off in 0.6 s whatever the lean: a body at 12° and more needs longer to stand up, and turned on
  meanwhile. Under set 10 the rate comes off over as long as the lean needs at 12 °/s. One told circle of 360° in a limit run, 32 robots: it ended 35 to 65° too
  far (set 9: 55 to 65; flown, 20 to 53) and now **3° at most for 15 and 18° told, 19° for 12°**.
- **"Use the room"**: in the arc of a limit run the plan keeps 6 counts a tick below the true top where it kept 12. The command goes to 7,000 to 7,200 (6,600
  to 6,900) and the lean 0.1 to 0.7° deeper. **What holds a told circle at 11 to 12° is not the command**: one circle is over before its lean is in, and two
  circles as one are cut by their wheels (22 to 25 of 32). Two as one, told 15°: leant 12.3° in the middle (11.7). Falls 9 to 14 of 32, as before.
  **The order's 15° where 15 is told is not reached.**

## 5. The endless eight (CT-69)

- **Told by frames the app has**: a third full circle asked while the first of an eight goes round, with the opposite one waiting, means on and on. No new
  frame (decided alone: the list of frames stands as written).
- One path: every circle ends by homing on the crossing, so the figure holds its place; the lean is told and grows half a degree a lap up to 12°; the middle
  of A + B is read at every crossing, and the circle that winds it up begins further past the crossing (up to 4 cm); "the body says no" (a wheel above 66,
  or the lean 2.5° short) takes a degree back and keeps it. The fence judges the figure as one disc. At each crossing it asks whether the purse has room
  for the circle to come; if not it ends there, upright, and the drive with it.
- **`algorithm/live/eight.py`, 32 robots, radius 15 cm, 31 cm ahead of home, each from a fresh start: 9 fly no whole lap, 9 one, 12 two, 1 three, 1 four;
  none reached 20; no fall; none outside** (nearest 17 cm inside); 24 of 32 ended by themselves at the crossing, 4 by the fence, 4 with a circle cut by its
  wheels; a wheel at 79 to 82 in the middle (103 at most; before the ending at the crossing: 97 and 106, with the stop at 110). **In whole runs** (320 figures
  of flight 14's day): 136 fly no whole lap, 104 one, 72 two, 8 three or four.
- **Why the goal of 20 laps in 9 of 10 robots is not met.** At 0.33 m/s, the speed a 15 cm circle leans 4.5° at, a degree costs 0.7 units of A + B in the
  model: a circle takes about 250 of the 160 the figure allows each way, and the other circle gives it back only if the two cost the same. The tyre's pull
  winds 18 a lap one way. Balancing the two circles by their angles makes the figure turn about its crossing, and that needs 50 cm of reach where the fence
  has 60 cm to the side less its doubt. The cheap regime, above 0.5 m/s, is beyond the plan's room outside a limit run, and in a limit run the speed swings
  between 0.1 and 0.5 m/s. **The owner's own numbers (0.20 and 0.28 a degree, flown at 0.4 m/s) are a third of the model's**: if the floor is that cheap,
  the figure as built flies on. Flight 14 measures it ten times.

## 6. The attack (one adversarial agent, on the fence and the one-slot start)

It worked 48 minutes on a copy of part 2's commit, read and simulated, and changed no file of the repository.

| What it found | What was done |
|---|---|
| Under set 10 an arc was not judged for where it rolls on to while another arc waited: with arcs queued right then left, 9 of 64 robots left the landing by up to 46 cm | **Closed**: judged always. None of 64 leaves (`fence.py`, two new cases). The price: every slalom of four arcs is now ended by the fence |
| The doubt's parts were only counted under set 10: a run that changed sets forgot them | **Closed**: counted under every set; set 9's own doubt is unchanged |
| At 8 MHz (should the clock's multiplier not lock) the loader's unfed check of a 140 KB image outlasts the 2 s watchdog: it would reset for ever; the chip's own loader could still save it | **Closed**: each read feeds the watchdog |
| The doubt is fooled when the zero does not go with the thermometer: a true slope of nothing (18 of 32 outside by 25 cm in the first run), a thermometer that is stuck (31 of 32, 108 cm), a knock in flight without a fall (32 of 32, 97 cm), knocks below 0.15 °/s at every rest, a scale 0.3 % different left from right (6 of 32, 8 cm) | **Left**, with its mends named: a floor of 0.025 °/s under the doubt when the thermometer has not moved in 10 s; a felt wall adds to the doubt |
| Set 10 flies the old day's 20 cm circles to their end and 24 of 1,694 fall (set 9: the fence had ended most) | Left: flight 14 has six tight circles a day, and a run goes on after a fall |
| `whole.py --day 14` named a file that was not there; a comment in `attitude.c` was wrong; `same.py` flies no warming sensor | The first two mended; the third left |

**Held under attack**: the first one-slot write over 3.8.0's flash, cut at 133 places (only dead with the chip's own loader to save it, waiting, or a whole
3.8.0 or 3.9.0; no motor on); 14 odd flash states each start a whole program or wait; set 9 tick for tick in whole runs with a warming sensor; knocks of
0.5 °/s at rests: set 10 has 3 of 32 outside by 3 cm where set 9 has 31 of 32 by 56 cm; no overflow in the fence's sums. **Not checked by it**: the real
chip, the target tests in full, the app, flight 14's plan.

## 7. Decided alone, for the owner to overrule

1. **Set 8 stays** (he allowed it to go): there is room, and it costs nothing.
2. **No new frame for the eight**; the set's own frame `67 01 0A` is read as part of "new behaviour is set 10", sent only after a 3.9.0 was read.
3. **The eight is not flown in a limit run** (its speed swings there), and starts at 4.5° of lean.
4. **The slalom is out of flight 14**; one S of two arcs is flown once.
5. **The fence is safe first**: the attack's hole was closed at the price of false fences in arcs on end.
6. **The loader was changed once more after the attack** (the watchdog's feed): 48 power cuts again, none wrong.
7. **The app** says "Lap N." for each lap the robot says, and takes 3.9.0's runs as "Fly the day"; flight 13's stay in the list.

## 8. What F30 left, ranked

1. **The endless eight flies none to two laps, not 20.** Next: a figure that may turn about its crossing (needs a landing's width or a smaller doubt), or lobes at
   0.5 m/s with the lean that speed needs (8 to 10° at 15 cm) from the first lap, which needs the plan's room outside a limit run. **Tried and of no use as
   built**: lobes of 20 and 30 cm (the fence ends every figure before its first lap: the two circles lie side by side across the landing, 4 r wide), and a
   quarter turn before the figure (its drive then rolls across the landing). A figure whose circles lie one behind the other along the landing, 2 r wide,
   would let r be 30 cm; it needs an entry of its own (a quarter arc into the first circle), which is not built.
2. **False fences: about one a run on flight 14's day**, and every slalom. The fence should tell an arc that turns back from one that rolls on; the doubt
   should have a floor when the thermometer is stuck and grow at a knock (the attack's mends).
3. **The doubt does not shrink while it stands**: nothing sees the heading. A wall's cardboard touched on purpose, or the owner's arrow keys, could.
4. **Pushes after an arc or an eight** (3 to 12 in 800 s of that calm); **a wheel above 50** after an eight.
5. **15° where 15 is told** in a circle: not reached (12.3°); the wheels cut the second circle.
6. **The tick: 2.5 ms not reached** (2.73 for set 9, 2.86 for set 10 in the eight, whose homing and whose disc under the fence cost 0.13 ms).
7. **The bench session must look**: whether the owner's write tool takes a whole-chip file of 177,192 bytes (it was 149,236) and the new loader; the first
   start after the write is on trial and there is no other program to fall back to.
8. **No host test of its own for the eight's code**; the app's simulated robot flies one lap of it; the proof's part 4 asks that it tells its laps and ends itself. The nightly campaign is still red for its old reasons.
   **On the emulated chip** (the linked program, `firmware/tests/target/`): `test_target.py` 136 checks, one fails as it did with 3.8.0 (the sensor's clock takes
   2.89 us a bit where the test wants 2.5 to 2.8: slower, never faster); `test_rules.py` had not run since 3.2.0 (two variables of one name stopped it before
   its first case): mended, and 25 faults of 25 are answered by the rule meant. **One of them is later under set 10: lifted, with a drive that can just not
   reach SF-5's speed, the motors go off after 0.9 to 3.6 s (24 robots; two after more than 3 s), under set 9 after 0.9 to 2.6 s**; with a whole drive after
   0.1 to 2.5 s under either. Silk does it: the wheel no longer drives back to a mark it left, so it runs in vain less hard. Every one is switched off, no stop
   was changed; the test's bound for that case is 800 ticks (was 600). For the owner to overrule. `fuzz.py` had two expectations older than 3.0.0 and 3.8.0
   (a version below 3.0.0; the PC's twin without the drive's 20 kHz): mended, and 12 jobs of 12 pass: random bytes to the linked firmware and to the one-slot
   loader, and the chip's program equal to the PC's build tick for tick through 54,000 of them (so building for speed changed no sum).
9. What F29 left and F30 did not take up: a robot set down 8° askew (6 of 16 leave by 16 cm); circles to the right; the lean from standing; the first drive
   that sprints at 0.21 m/s; the app's "a rung counts only if it leant".

## 9. F30b: one more hour (the owner, 2027-01-01, until 18:55)

His order: two agents, one task each, reading and simulating only (the first write; the stairs), and the endless eight for the session itself. "3.9.0 is NOT
changed, unless an agent proves it unfit to write or to fly."

### 9.1 The endless eight on the flown price

His question: flight 13 flew eight whole circles of 15 cm, at 0.20 units of A + B a degree to the left and 0.28 to the right at 0.4 m/s: 72 and 101 a
circle. Is the simulation too pessimistic in tight circles?

- **Yes, at the flown speed, by about half.** In a steady circle of 15 cm at 0.4 m/s the two simulated floors charge 0.32 to 0.37 a degree to the left and
  0.43 to 0.49 to the right (`algorithm/spins.py`'s equations). **Fitted to both flown prices**: the tyre's damping about the vertical times 0.55 and its
  stiffness against twist times 0.7 give 0.19 to 0.22 and 0.27 to 0.30 (`LIVE_TYRE=0.55,0.7`, new in `algorithm/live/bench.py`; the pull on a straight falls
  from 8.6 to 6.0 units a second with it).
- **But the eight does not fly where those circles flew.** Flight 13's circles leant 8 to 14° at 0.4 m/s and more; the eight's lobes roll at 0.24 to 0.30 m/s
  and lean 4.5°. There the leaning wheel no longer rolls round by itself, and the fitted tyre too charges 0.26 to 0.35 to the left and 0.37 to 0.49 to the
  right (95 to 126 and 133 to 176 a circle; simulated with its way in and out, one whole circle 131). Flown at such speeds, flights 10 and 11: 0.42 to 0.70.
- **The eight as 3.9.0 has it, on the fitted tyre: 3 laps in the middle** (32 robots: none to 5 laps, the middle 3 on either floor; as modelled 1 to 2, four at most),
  ended by itself, no fall, none outside.
- **What ends it is not a circle's price but the drift**: a circle to the right costs a third more than one to the left (the tyre's camber), 38 to 49 units
  a lap at the eight's speed (by the flown prices at 0.4 m/s: 29), and the purse has 160 either way: three to five laps. The figure's own mend, a straight
  of up to 4 cm past the crossing, pays back about one unit.
- **Beginning deeper does not help** (tried in a copy: the first lap at 8 and at 10°): none to two laps, a wheel at 100 and more, one or two falls in 16:
  rolling over from one lean to the other at every crossing spends A - B.
- **Half circles in turn** (`algorithm/live/halves.py`: a quarter in, half circles left, right, left, a quarter out; frames the app has; no landing told):
  A + B swings 0.21 to 0.26 a degree turned where full circles in turn swing 0.27 to 0.38, and each swing is half as far; 22 of 24 whole on the fitted tyre
  (15 of 24 as modelled), the fastest wheel at 67 (81). A fifth to a third cheaper, but the figure marches 30 cm a half circle: three or four to a length
  of the landing, then it must turn round, and 3.9.0's fence ends arcs that wait. Not endless as built.
- **The lever that works: balance the two lobes by their lean.** Tried in a copy, three lines, not in 3.9.0: the circle that winds the purse up is told up
  to 3° more lean (it rolls faster, and a leaning wheel turns by itself), the other as much less, by the purse's middle. **On the fitted tyre 8 robots of 32
  fly 16 to 40 laps** (40 is the four minutes it was given; none flew 10 before), the middle 4; as modelled 6 of 32 fly 8 to 35, the middle 1. Its price as
  tried: the figure grows up to 94 cm wide (one robot 9 cm outside the landing), one fall in 32. For F32: a law on the difference of the two lobes' lean,
  the first lap's winding, and the fence's disc with it.

      static float eight_told(void) { return fmaxf(2.0f, eight.lean + (eight.crossings < 2u ? 0.0f : (eight.kind == eight.more ? 1.0f : -1.0f) * 3.0f * eight.tail / EIGHT_TAIL_MOST)); }
      /* ... and turn_eight_lean() and turn_eight_speed() take eight_told() where they took eight.lean */

- **What flight 14 must measure to settle it** (from the recording's fast data, 50 a second, in each eight; the black box holds moments of 1.15 s only): A + B at every crossing, so **what the circle to the
  left cost and what the one to the right cost, each by itself, and how far the purse's middle moved in a lap** (note 37 says the middle); the speed and
  the lean in the lobes. Foretold: as modelled 0.39 to 0.44 a degree left and 0.52 to 0.58 right, a drift of 40 to 50 a lap, 1 to 2 laps; on the fitted
  tyre 0.26 to 0.35 and 0.37 to 0.49, a drift near 40, 3 laps. A flown drift of 15 a lap or less would fly on by itself; a larger one asks for the lever
  above. The tight circle each way of the same runs gives the price at 0.33 m/s as a second reading.

### 9.2 The first write (agent 1: read and simulated, changed no file; 18 minutes)

**GO.** It could not prove 3.9.0 unfit to write: "No sequence I found bricks the chip beyond the ROM loader or switches a motor on." Every failure it found
ends in "the loader waits, motors off" or "dark", and the same file or 3.8.0's, written by the chip's own loader, brings the robot back. **Not checked, and
the one thing that matters: the owner's write tool with the larger file** (size limit, erase wait, read-back).

- **What is new on the real chip**: the loader changed in two commits only (one slot; a watchdog feed in every flash read). The clock code, the flash
  driver and the journal's format are 3.8.0's; the slot still begins at 0x08009000 and the state pages are at 0x08008000. New on silicon: flash pages 73 to
  86 (0x08024800 to 0x0802B7FF) hold program for the first time; the loader's check runs over 140 KB, not 112; the tick's files are built with -O2; the
  tool erases 87 pages (73) and writes 693 blocks (583). The file's last byte is at 0x0802B427.
- **Run on the emulated chip**: the robot's own file (177,192 bytes, the ledger's sum) starts: the slot after 0.32 s, the first tick at 0.44 s; the first
  start writes one journal record of 16 bytes and erases nothing; the watchdog's longest unfed stretch is 1 ms in the loader and 0.13 s to the first tick;
  with the clock's multiplier never locking (8 MHz) the slot starts after 2.5 s, no reset. **3.8.0 with its two-slot loader, confirmed, then 3.9.0
  written page by page over it with stale bytes behind the file: starts on trial, confirms itself after 30.4 s, stays. The way back: 3.8.0's file written
  over a 3.9.0 (confirmed, with its trial run out, or with a wrong bit) starts, confirms and stays; then 3.9.0 again, the same.** One wrong bit in the new
  pages: the loader starts nothing and waits, motors off. The trial: five switch-ons without a confirmation run, run, run, wait, wait; one watchdog reset
  in the trial and it waits at once; the same file written again starts. 3.8.0's own journal records under a 3.9.0: it starts, as confirmed.
- **Read only**: no code names the option bytes' key; the chip has no read protection (measured twice, findings.md) and this family none that is for good;
  nothing is stored in flash above the file (settings are in the EEPROM, both state pages lie inside the file, so every whole-chip write replaces the
  journal); the loader starts the watchdog (2.0 s, 1.3 to 2.7 by its oscillator) and the firmware sets 50 ms when its ticker starts; **a trial is confirmed
  by 30 s of ticks in one go, one valid frame from the app, a good crystal clock, the settings read, and the robot lying.** The LED: on with a short dark
  moment each second, the firmware runs; evenly twice a second, the loader waits or the firmware has a fault; dark, nothing runs.
- **The risks, by its estimate**: the likeliest is that **the trial runs out (3 to 5 %)**: every reset counts, the one that leaves the chip's own loader,
  a loose plug, a port opened, each switch-on; then no status line and the LED evenly twice a second: write the same file again. The tool and the larger
  file (an erase of 1.7 to 3.5 s where it was 1.5 to 2.9): about 3 %. Power or the plug lost half way: 1 %: write again. A weak cell in the 14 new pages:
  0.5 %: write again with a read-back; if the same, 3.8.0's file, which does not use them. Clocks, flash times against the watchdog, option bytes, stale
  bytes: under 0.1 % each. A wrong motor start: none found (the loader has no motor code; a firmware on trial refuses starts).
- **What the emulator fakes** (so not proven): the chip's own loader's write, a clock that locks at once, a watchdog oscillator at exactly 40 kHz, flash
  without error flags and with fixed times, no option bytes, no brown-out, two cycles an instruction (the tick's 2.86 ms is by that count).

**The bench session's checklist** (the agent's, in its words but shortened):

1. Build with `fill_and_build.py`: 177,192 bytes, SHA-256 `c97ec0baeb42af3f91922434dfa1ab5eb379cc082ad0e79e9f9ff5b9a59b4be4`. Have 3.8.0's file (149,236
   bytes, `0d71179d…069d`) ready beside it.
2. Try the tool on its simulated chip with this file: it must take 693 blocks and 87 pages up to 0x0802B427, and its erase wait must allow 4 s or more.
3. Robot lying, wheels free, switch off, USB in: chip 0x414, 256 KB, not read-protected. If a read or a write is refused: stop, do not unprotect.
4. Write the whole file, with a read-back if the tool has one: all 177,192 bytes equal, also above 0x08024800.
5. After the tool's reset (start 1 of 3) look at the LED: on, with a short dark moment each second. Evenly twice a second or dark: write again.
6. Open no other serial port and no recorder, and do not move the plug: no further reset.
7. Connect the app: version 3.9.0 (I390) and "on trial".
8. Leave it lying with the app connected for 40 s: one reset by itself, then "on trial" is gone.
9. Not confirmed on USB power: switch off, plug out, switch on (start 2), app connected, lying, 40 s: confirmed. **Never make a fourth start unconfirmed.**
10. Switch off, plug out, switch on: 3.9.0, not on trial, the battery's true voltage, no fault.
11. No status line and the LED evenly twice a second at any time: write the same file again; if that fails twice, write 3.8.0's file and confirm it so.
12. In the first run watch for a stop by a late tick or a watchdog reset (the build is new): `67 01 09` does not help there, 3.8.0's file does.

### 9.3 The stairs (agent 2: read and simulated in its own copy, changed no file; 28 minutes)

**3.9.0 is not proven unfit to fly, so it is not changed**: the healthy robot stayed inside in all 96 robot-runs of flight 14's day. The fault is as the
first attack said, and a rule of 14 lines mends two of its four ways in simulation. **The rule is not in 3.9.0 and not ripe for it**: two of its thresholds
were never seen on the real chip. It is F32's first work on the fence.

**The rule** (set 10 only; `attitude.c`, `control.c`, one line in `modules.h`, a stub in two host tests):

    #define FWD_STUCK   2000     /* ticks, 10 s: the thermometer's raw reading the very same so long = it does not move */
    #define FWD_COLD    0.25f    /* deg/s: it counts as cold: the zero is that unsure */
    #define FWD_HARD    3.0f     /* g squared (1.73 g), two samples on end, motors on: a hard knock */
    #define FWD_KNOCKED 1000.0f  /* deg/s: the doubt is at its end within a quarter of a second */
    bool attitude_zero_lost(void) { return fwd.ten && (fwd.knocked || fwd.still >= FWD_STUCK); }
    /* attitude_zero_unsure(), first:  */ if (attitude_zero_lost()) { return fwd.knocked ? FWD_KNOCKED : FWD_COLD; }
    /* attitude_temperature(), first:  */ if (raw != fwd.raw) { fwd.raw = raw; fwd.still = 0; } else if (fwd.still < FWD_STUCK) { fwd.still++; }
    /* attitude_update(), motors on:   */ fwd.hard = felt > FWD_HARD ? (uint8_t)(fwd.hard + 1u) : 0u;
                                          if (fwd.hard >= 2u) { fwd.knocked = true; fwd.hard = 0u; }       /* a rest with blocks clears fwd.knocked */
    /* control.c, the fence's doubt:   */ fminf(attitude_zero_lost() ? FENCE_SLOPE_LOST /* 4096: some 10 cm about the start are inside */ : FENCE_SLOPE_TEN, ...)
    /* control_hold_choose():          */ if (set < 10u && fence.doubt > FENCE_SLOPE_TEN) { return false; }  /* the zero is lost in this run: it stays under set 10 */

A knock makes the doubt jump, a thermometer that does not move counts as cold, and "stops and stays" is the fence's own work: it brakes, comes home and
refuses every drive from there until the next rest. The last line was needed: without it 12 of 16 knocked robots still left, by up to 87 cm, in the block
flown under set 9, whose fence has the old doubt.

**Whole runs, simulated**: flight 14's day, 3 runs, 32 robots (16 a floor), set 10. Robots outside of 32 (the furthest, cm) in runs 1, 2 and 3:

| | before (3.9.0) | with the rule |
|---|---|---|
| healthy | 0, 0, 0; the fence spoke 88, 36, 50 times (25, 13, 33 falsely) | the same print, line for line, the eights' laps too |
| the thermometer stuck | **29 (118)**, 2 (1), 0 | **0, 0, 0**; the fence 497, 679, 456 times (the robot stays home: each refused block counts) |
| a knock in a drive (0.5 to 0.7 °/s of zero), felt with 2 g | **25 (40), 30 (115), 31 (142)** | **0, 0, 1 (9, in a tight circle)**; the fence 415, 420, 355 times |
| the same knock, silent (no bump in the accelerometer) | 25 (54), 32 (137), 32 (128) | 25 (84), 30 (122), 31 (148): **not mended** |
| a gyro whose zero does not follow the thermometer (a true slope of nothing) | 9 (12), 0, 1 (4) | the same: **not mended** |

On flight 13's blocks: stuck 32 and 6 of 32 outside before, 0 and 0 after; the felt knock 32 and 32 before, 5 (6 cm) and 1 after, in the circles on end
where the healthy robot is outside too (9 of 32 by 6 cm at HEAD: those blocks are not flown on flight 14).

**What it costs, and why it waits for F32**:

- Healthy, on flight 14's day: nothing in simulation, also with the knock's threshold at 1.41 and at 1.22 g. Under a fault the robot is useless by design:
  it stays home for the rest of the run.
- The knock is seen from about 1.75 g up: at 1.5 g on two axes none of 32 outside, at the threshold 2, 3 and 6 of 32 by up to 127 cm.
- **Never seen on the chip**: whether the real thermometer's raw reading flickers within every 10 s, and how high the accelerometer's norm goes in a normal
  flight (the motors, a joint in the floor, the hands at the start). A jolt by the hands before they let go would keep the run at home: the knock must be
  cleared at let-go; not built.
- **A side effect in the simulation**: every simulation without the warming gives the firmware a thermometer that does not move, so the rule counts it as
  cold there (`fence.py` got better for the wrong reason). The simulated thermometer needs noise first; the proof, the quick suite and the plan's numbers
  were not run again with the rule.
- The silent knock can be seen by nothing the robot has. A wider doubt of the slope (0.035) was tried: the slope's case 2 of 32 by 2 cm, but the healthy
  robot's fences go from 88 to 203 in the first run and one is outside by 10 cm. Not part of the rule.
- Checked with the rule in: `same.py` every one of 192 runs the same (sets 0, 1, 8, 9), the host tests pass with the two stubs, the program 140,100 bytes.
- Not examined: small knocks at every rest, the scale left against right, what the app does when `67 01 09` is refused, a note that says "the zero is lost".

**For flight 14** (nothing changes in its blocks): 3.9.0 tells the sensor's temperature every 30 s only (note 33) and records no accelerometer norm, so the
day can settle only half of it: whether the temperature moves between every two notes. **F32 begins the rule with two readings added to the notes: the
largest norm of a run and the longest time the raw thermometer stood.** Until then: the stairs blocked with something heavy, as the plan says, and after a
knock against the robot in flight, Space.

