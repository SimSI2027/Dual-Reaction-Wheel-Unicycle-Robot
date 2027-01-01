# The next firmware (F32): a plan to build from

Written at the end of F30 (2027-01-01) by the session that built 3.9.0, for the session that builds the next one (**F32**, clean room; F31 is the
session for the web pages and the app and does not touch the firmware). Everything here is **simulated or read, nothing flown**; the numbers are from
[F30's log, section 9](history/F30-LOG.md#9-f30b-one-more-hour-the-owner-2027-01-01-until-1855). Flight 14's data go first where they say otherwise.

**The frame for all four items**: new behaviour is a **new set 11**, on after switch-on only if it beats set 10 in whole simulated days; set 10 stays tick
for tick as the way back (`67 01 0A`), set 9 may go for room. No stop changes, no new frame (the owner approves frames; none is needed here). The two
patches below were tried under set 10 in scratch copies: where they say `set_ten()` or "set 10", the build says set 11. Both apply to
3.9.0's sources (`git apply --check` passed at HEAD on 2027-01-01; nothing under `firmware/` has changed since commit `0ba5152`):

- [`next-firmware/fence-rule.patch`](next-firmware/fence-rule.patch): item 2, with the simulation's faults and the two host-test stubs.
- [`next-firmware/eight-balanced.patch`](next-firmware/eight-balanced.patch): item 3.

**Tests that every item must pass** (the order's usual list): `python firmware/scripts/quick_suite.py`; `LIVE_BATTERY=1 python algorithm/live/same.py`
(the old sets tick for tick against the build before); `python firmware/scripts/budget.py` (longest tick; 3.9.0 has 2.86 ms, the late-tick stop is at
4.0 ms three times); `python scripts/verify_algorithm.py` (38 PASS, 0 FAIL, 6 KNOWN FAIL now); whole days: `LIVE_BATTERY=1 python algorithm/live/whole.py
16 --world play11,play10 --sets <set> --runs 3 --day 14`; the emulated chip: `firmware/tests/target/test_target.py`, `test_rules.py`, `test_power.py`.
Scripts with worker pools are run as files, never from stdin.

## 1. Two new readings: the accelerometer's peak and the raw thermometer

**Why**: item 2's two thresholds were never seen on the real chip, and 3.9.0 tells the temperature only every 30 s (note 33) and no accelerometer norm.
Build this first; it is worth a write of its own before the rule is switched on.

- **Where**: `firmware/core/attitude.c`. `attitude_update()` already has `felt`, the accelerometer's norm squared in g², in its branch "motors on";
  `attitude_temperature(int16_t raw)` gets the raw thermometer each time it is read. Keep in the `fwd` struct: `peak` (the largest `felt` since the last
  note), `peak_start` (the largest between motors-on and the hands letting go: `fwd.hands`), `raw`, `still` (ticks the raw reading has been the very
  same) and `still_most` (the longest such time since the last note).
- **How they are told**: one new note, **38**, beside `NOTE_ZERO = 33` in `firmware/core/modules.h` and sent where note 33 is sent (2 s after a start
  and every 30 s; search `NOTE_ZERO`), and once more when the motors go off: `a` = the square root of `peak` in 0.01 g, `b` = `still_most` in ticks
  (bounded at 6,000). The first note 38 after a start carries `peak_start` in `a`. A note is two numbers; no frame is new.
- **Also**: the row for note 38 in `docs/firmware-spec/02-protocol.md` (the table that has note 33), a row in `docs/firmware/APP-CHANGES.md` (the app
  writes every note into the recording; whether it needs a line for an unknown note number is **not checked**), and the simulation: `algorithm/live/live.c`
  must give the thermometer noise (see item 2) and the accelerometer the drive's and the floor's shake, or the readings mean nothing there.
- **Tests**: a host test that a `felt` of 4.0 on one tick shows as 200 in the next note 38 and is gone in the one after; that a raw reading held for 500
  ticks shows as 500. `same.py`: the notes must not move a wheel under any set (send the note under every set only if `same.py` stays the same; else
  under the new set only).
- **Unsure**: the size of one raw step of the thermometer and how often it flickers (the whole of item 2's "stuck" test hangs on it); whether the
  hands at the start reach 1.7 g.

## 2. The fence's rule for a knock and a stuck thermometer

**The fault**: under set 10 the fence's doubt counts on a gyro zero that follows the thermometer (CT-64, CT-67). A knock in flight that moves the zero
(flown: 0.5 to 2.9 °/s) or a thermometer that stands still puts 25 to 32 of 32 simulated robots outside the landing, by up to 1.4 m.

**The rule** (14 lines; the patch is the exact change): a knock makes the doubt jump, a thermometer that does not move counts as cold, and after
either the robot comes home and stays.

```diff
--- a/firmware/core/attitude.c
+#define FWD_STUCK        2000   /* ticks: 10 s */
+#define FWD_COLD         0.25f  /* deg/s: 5 degrees at FWD_PRIOR and FWD_UNSURE */
+#define FWD_HARD         3.0f   /* g squared: 1.73 g */
+#define FWD_KNOCKED      1000.0f /* deg/s: the doubt is at its end within a quarter of a second */
-    bool  on, hands, ten;
+    bool  on, hands, ten, knocked;
+    int16_t raw, still; uint8_t hard;
+bool attitude_zero_lost(void) { return fwd.ten && (fwd.knocked || fwd.still >= FWD_STUCK); }
 float attitude_zero_unsure(void)
+    if (attitude_zero_lost()) { return fwd.knocked ? FWD_KNOCKED : FWD_COLD; }
 void attitude_temperature(int16_t raw)
+    if (raw != fwd.raw) { fwd.raw = raw; fwd.still = 0; } else if (fwd.still < FWD_STUCK) { fwd.still++; }
 void attitude_update(...)            /* the branch "motors on" */
-            if (a.blocks > 0) { forward_from_rest(); line_from_rest(a.blocks); }
+            if (a.blocks > 0) { forward_from_rest(); line_from_rest(a.blocks); fwd.knocked = false; }
+            fwd.hard = felt > FWD_HARD ? (uint8_t)(fwd.hard + 1u) : 0u;
+            if (fwd.hard >= 2u) { fwd.knocked = true; fwd.hard = 0u; }
--- a/firmware/core/control.c
+#define FENCE_SLOPE_LOST  4096.0f      /* 1/1024: only some 10 cm about the start are inside, so it comes home and stays */
 static void fence_step(view_t *v)
-        fence.doubt = fminf(FENCE_SLOPE_TEN, FENCE_SLOPE + fence.zero + FENCE_NET * fabsf(fence.net) + FENCE_ALL * fence.all);
+        fence.doubt = fminf(attitude_zero_lost() ? FENCE_SLOPE_LOST : FENCE_SLOPE_TEN, FENCE_SLOPE + fence.zero + FENCE_NET * fabsf(fence.net) + FENCE_ALL * fence.all);
 bool control_hold_choose(uint8_t set)
+    if (set < 10u && fence.doubt > FENCE_SLOPE_TEN) { return false; } /* the zero is lost in this run: it stays under the set whose fence knows of it */
--- a/firmware/core/modules.h
+bool attitude_zero_lost(void);
```

and `bool attitude_zero_lost(void) { return false; }` as a stub in `firmware/tests/host/test_control.c` and `test_windup.c`.

**Where the thresholds come from**: `FWD_HARD` 1.73 g on two samples: chosen so that the simulated healthy flight never comes near (its print is the
same at 1.41 and at 1.22 g) and a knock of 2 g is seen; at 1.5 g on two axes none of 32 is outside, at the threshold itself 2, 3 and 6 of 32. `FWD_STUCK`
10 s: a guess that a live thermometer flickers within it. `FWD_COLD` 0.25 °/s: what a cold sensor's warming moves the zero by. `FENCE_SLOPE_LOST`: so
large that the fence's disc leaves about 10 cm round the start. **Item 1's readings decide the first two.**

**Numbers** (flight 14's day, 3 runs, 32 robots, set 10; robots outside of 32, the furthest in cm, runs 1, 2, 3):

- healthy: 0, 0, 0 before and after; the fence spoke 88, 36, 50 times (25, 13, 33 falsely), the same print line for line.
- the thermometer stuck: 29 (118), 2 (1), 0 before; **0, 0, 0** after (the robot stays home; the fence is counted 456 to 679 times).
- a knock in a drive felt with 2 g: 25 (40), 30 (115), 31 (142) before; **0, 0, 1 (9, in a tight circle)** after.
- with the rule in: `same.py` the same in 192 runs, host tests pass, the program 140,100 bytes.

**The third line is needed**: without it 12 of 16 knocked robots left by up to 87 cm in the block flown under set 9.

**Still to build before it is ripe**:

1. **Noise on the simulated thermometer** (`algorithm/live/live.c`): every simulation without the warming gives a thermometer that never moves, so the
   rule counts it as cold everywhere (`fence.py` got better for the wrong reason). Until that is in, do not run the proof or the plan's numbers with it.
2. **Clear the knock at let-go**: a jolt by the hands between motors-on and letting go sets `fwd.knocked` and the run would stay home. Clear it when
   `fwd.hands` ends.
3. **A note that says it**: the app says only "The fence." Send a note when `attitude_zero_lost()` first turns true (which of the two), so that the
   owner hears why it stays.
4. What the app does when `67 01 09` is refused (the third line) is **not checked**: a flight pattern with a block under set 9 would wait for a
   confirmation; see how the app treats a set the robot does not confirm.

**Not mended, and what to try**:

- **A knock that is not felt** (the zero jumps, the accelerometer shows nothing): 25 to 32 of 32 outside, before and after. Nothing the robot has sees
  it at the moment. Try, in this order: (a) **the heading against the drive**: on a straight leg of a drive by distance the heading's rate should be
  nothing; a steady rate of 0.3 °/s or more over 1 s of straight rolling, with A + B not accelerating, is a zero that moved: then `fwd.knocked`.
  (b) **every rest is a measurement**: a rest's new zero (`forward_from_rest()`) that differs from the line by more than three times
  `attitude_zero_unsure()` says the run before it was flown on a wrong zero: widen the doubt backwards by that difference times the time since the rest
  before (the robot then comes home from where it wrongly is). (c) the drive wheel's felt bump (black-box byte 12, "a bump is felt") as a second sign
  of a knock beside the accelerometer. (a) is the one that can act before the robot is outside.
- **A gyro zero that does not follow the thermometer** (the attack's "true slope of nothing": the firmware's line has a slope, the sensor none): 9 of
  32 outside by 12 cm. A wider doubt of the slope (`FWD_UNSURE` 0.035) was tried: 2 of 32 by 2 cm, but the healthy robot's fences go from 88 to 203 in
  run 1 and one is outside by 10 cm: **not the way**. Try: let the slope's doubt depend on what the rests have shown (`line_from_rest()`): after two
  rests at temperatures 1 °C apart the slope is measured and its doubt may shrink; before that, count the whole prior slope as doubt only for the
  temperature moved since the last rest, not since the start. And (b) above catches what is left.

## 3. The endless eight, left and right balanced by their lean

**What ends the eight** is not a circle's price but the drift: a circle to the right costs the reaction wheels a third more than one to the left (the
tyre's camber), 30 to 50 units of A + B a lap, and the purse has 160 either way (`EIGHT_ROOM`). The figure's own mend, a straight of up to 4 cm past
the crossing (`eight.tail`, `EIGHT_TAIL_MOST`), pays back about one unit. On the tyre fitted to flight 13's circles (`LIVE_TYRE=0.55,0.7`) 3.9.0's eight
flies 3 laps in the middle, 5 at most.

**The lever**: the circle that winds the purse up is told more lean (it rolls faster, and a leaning wheel turns by itself), the other as much less, by
the tail the figure has already learnt. `firmware/core/control_turn.c`, the patch:

```diff
+#ifndef EIGHT_BIAS
+#define EIGHT_BIAS 2.0f
+#endif
+static float eight_told(void) { return fmaxf(2.0f, eight.lean + (eight.crossings < 2u ? 0.0f : (eight.kind == eight.more ? 1.0f : -1.0f) * EIGHT_BIAS * eight.tail / EIGHT_TAIL_MOST)); }
 float turn_eight_lean(float most)
-    return (eight.on || eight.endless) ? fminf(most, eight.lean) : 0.0f;
+    return (eight.on || eight.endless) ? fminf(most, eight_told()) : 0.0f;
 float turn_eight_speed(void)
-    const float told = 0.0174533f * fminf(eight.most, eight.lean);
+    const float told = 0.0174533f * fminf(eight.most, eight_told());
```

**Numbers** (`LIVE_BATTERY=1 [LIVE_TYRE=0.55,0.7] python algorithm/live/eight.py 16 --radius 15 --ahead 6 --seconds 240 --show`, 32 robots, laps; 40 is
the four minutes given):

- 3.9.0, fitted tyre: 0 to 5, the middle 3. As modelled: 1 to 2, four at most.
- bias 3°, every lap, fitted: the middle 3 to 4; six robots 15, 23, 37, 40, 40, 40. As modelled: the middle 1; 8, 15, 26.
- bias 3°, from the second lap (`eight.crossings < 2u`), fitted: the middle 4; 16, 20, 20, 36, 40, 40. As modelled: 13, 14, 25.
- **bias 2°, from the second lap, fitted: the middle 4; eight robots 16, 16, 24, 25, 27, 30, 40, 40.** As modelled: 8, 9, 11, 14, 15, 25, 35.
- The price as tried: the figure grows from 73 to up to 94 cm wide, **one robot of 32 was 9 cm outside the landing**, one fall in 32, a wheel up to 122.
- With the sign turned round (bias -3°): worse than none, so the sign is right.

**What is wrong with it as tried, and the build**:

1. It reuses `eight.tail` as its measure: that is a length with its own clamp. Give the lean's difference **its own state and law**: after each lap
   `bias += K1 * middle + K2 * (middle - middle_before)`, clamped at ±3°, where `middle` is what `eight_crossing()` already computes (the purse's
   middle, note 37). Begin it from `alg_pull()` as the tail begins (`EIGHT_PULLS`).
2. **The first lap winds the purse before anything is known**: half of the robots end at 0 to 2 laps in every variant. Begin the figure with the
   circle that the pull of the drives before says is the cheap one, or let the first crossing already use half the bias.
3. **The fence's disc**: the faster lobe is wider (`turn_eight_speed()` rises with the lean and the radius is kept); tell the fence the figure's true
   reach in `turn_eight_reach()` (it has `2.1 * radius + EIGHT_TAIL + |tail| + 450`), or keep the radius of the faster lobe smaller by the same factor.
   No robot may be outside: the goal is the order's, 20 laps inside the fence in 9 of 10.
4. The growing lean (`EIGHT_LEAN_STEP`, half a degree a lap up to 12°) was hardly reached in these runs ("the body said no" in most): look at
   `EIGHT_WHEEL 66` with the bias in, since the faster lobe spends more of A - B at each crossing.

**Tried and not the way**: beginning deeper (`EIGHT_LEAN_LEAST` 8 or 10°: none to two laps, falls); wider lobes of 20 or 30 cm (the fence ends them);
half circles in turn (`algorithm/live/halves.py`: a fifth to a third cheaper a degree, but the figure marches 30 cm a half circle along the landing).

**Unsure**: the whole drift is the model's camber (2.5 to 2.7° in the two floors); flight 14 measures it (what the left and the right circle each
cost in the eight, from the fast data). **A flown drift of 15 a lap or less needs none of this.** Proof's part 4 (`silk_and_the_eight`) has the eight's
known fail; the new set must turn it into a pass or keep it written down.

## 4. Why it leans 12.3° where 15 is told

**What was seen** (F30-LOG, section 4; limit run, told circle, 32 robots): one circle leans 11 to 12°, two circles as one 12.3° in the middle (set 9:
11.7), and 22 to 25 of 32 double circles are cut by their wheels. Giving the plan the command's room (7,000 to 7,200 where it had 6,600 to 6,900) made
it 0.1 to 0.7° deeper: **it is not the command.**

**Best explanation, two causes that add up; neither is proven by a run of its own**:

1. **The lean is paid by the reaction wheels, and the rule cuts the arc where they are spent.** Rolling the body into a lean winds A against B by
   about 7 units a degree (seen at the eight's crossings). The rules cut an arc at 84 (`ARC_WHEEL 96` in `control_turn.c`, less its margin): 84 / 7 =
   **12°**. That is the number seen, and it says why two circles as one are cut and why more command does not help.
2. **One circle is over before its lean is in.** The lean follows the rate the body turns at with a lag (`ARC_FOLLOWS`, `c.curve_lean` in `control.c`
   near `arc9 = true`), and the rate comes off from `left / arc_out(v)` on (`round9()` in `control_turn.c`). Under set 10 `arc_out` is the lean / 12 °/s
   (CT-70, so that circles end on target): at 15° that is 1.25 s, at 200 °/s 250° of a circle of 360°. Only the first 110° are flown at the full rate,
   and the lag eats those. CT-70 made the circles end within 3°, and made this worse.

**The first thing to try** (an hour, no new behaviour): in `algorithm/live/circles.py`'s told circle of a limit run, print per robot the lean and the
fastest of A and B at the tick the arc is cut (`t.arc_cut`) or the rate begins to come off, and A - B against the lean through the roll-in. If the wheel
is at 80 or more when the lean stops growing, cause 1 holds. Then, **in a limit run only** (the reaction wheels' stops there are 135 for 0.5 s and 150 at
once, the owner's approval of F29, so there is room that the rule does not use): let the cut of a told circle be at 110 where it is 84, and fly the
double circle again: foretold 14 to 15° and fewer cut. If the wheel is far below 80, cause 2 holds: ask a told circle as 360° plus the angle its
roll-in and roll-out take (lean / 12 °/s times the rate, each way) so that a full turn is flown at the told lean, or roll in on the straight before
the arc begins.

**After that**: the lean should come from the drive wheel and not from the reaction wheels: speed up into the lean, so that the wheel steers under
the fall and A - B stays small. That is a new law, not a threshold; it is the real way to 15° and beyond, and to circles on end.

**Unsure**: the 7 units a degree is read from eights at 4.5 to 6°, not measured at 12 to 15°; whether the cut or the wheels' own saturation acts first;
what flight 14's tight circles say of the price at 0.33 m/s.
