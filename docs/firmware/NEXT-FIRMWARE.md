# The next firmware (F32): a plan to build from

> **What F32 built of it (3.9.1, set 11; [its log](history/F32-LOG.md)).** Items 1 and 2 are built: the two readings (note 38) and the rule for a knock and
> a thermometer that stands ([CT-71](../firmware-spec/03-control.md)), with the attacker's faults of section 6 mended and the owner's change: a felt knock
> makes the robot come home and ask, it does not end the day. **Item 3, the balanced eight, is not built**: the owner's order F32 asked for the ring instead
> ([CT-73](../firmware-spec/03-control.md)), and [`next-firmware/eight-balanced.patch`](next-firmware/eight-balanced.patch) still applies only to 3.9.0's
> sources. **Item 4, the lean of 12.3° where 15 is told, was not taken up.** The rest of this page stands as F30 wrote it.

Written at the end of F30 (2027-01-01) by the session that built 3.9.0, for the session that builds the next one (**F32**, clean room; F31 is the
session for the web pages and the app and does not touch the firmware). Everything here is **simulated or read, nothing flown**; the numbers are from
[F30's log, section 9](history/F30-LOG.md#9-f30b-one-more-hour-the-owner-2027-01-01-until-1855). Flight 14's data go first where they say otherwise.

**The frame for all four items**: new behaviour is a **new set 11**, on after switch-on only if it beats set 10 in whole simulated days; set 10 stays tick
for tick as the way back (`67 01 0A`), set 9 may go for room. No stop changes, no new frame (the owner approves frames; none is needed here). The two
patches below were tried under set 10 in scratch copies and **as they are they change set 10**: see section 5 for what a set 11 needs before they go in. Both apply to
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

**The rule** (14 lines; the patch is the exact change **as it was tried: section 6 lists four faults in it that must be mended first**): a knock makes the doubt jump, a thermometer that does not move counts as cold, and after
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
   `bias += K1 * middle + K2 * (middle - middle_before)`, clamped at ±3°, where `middle` is what `eight_next()` already computes (`control_turn.c`, about line 1038: the purse's
   middle, note 37; the tail's own law there, with `EIGHT_MIDDLE` and `EIGHT_DRIFT`, is the model for K1 and K2, whose numbers are **not chosen**). Begin it from `alg_pull()` as the tail begins (`EIGHT_PULLS`).
2. **The first lap winds the purse before anything is known**: half of the robots end at 0 to 2 laps in every variant. Begin the figure with the
   circle that the pull of the drives before says is the cheap one, or let the first crossing already use half the bias.
3. **The fence's disc**: the faster lobe is wider (`turn_eight_speed()` rises with the lean and the radius is kept); tell the fence the figure's true
   reach in `turn_eight_disc()` (`control_turn.c`, about line 992; it has `2.1 * radius + EIGHT_TAIL + |tail| + 450`), or keep the radius of the faster lobe smaller by the same factor.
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

## 5. What a builder's reading found (the last minutes of F30; read against the code, nothing run)

One agent read this plan as its builder will. What it proved wrong in names is mended above; the rest is here, with file and line as it gave them
(**not checked again by the plan's writer**).

**A set 11 needs more than the patches** (so that set 10 stays tick for tick):

- `set_ten()` is `hold_is() >= 10u` (`control_parts.h:140`): true under 10 and 11. The fence's rule hangs on `fwd.ten`, set by
  `attitude_forward_ten(set_ten())` (`control.c:3251`): give it a flag of its own (`attitude_forward_eleven(bool)`, with stubs in `test_control.c` and
  `test_windup.c`, which stub every attitude function). `eight_told()` has no test of the set at all: gate it with a new `set_eleven()`.
- `HOLD_SETS 11` becomes 12 and `HOLD_ARE 0x703u` gets bit 11 (`modules.h:116, 119`; set 9 can only lose its bit, 10 and 11 build on `set_nine()`);
  `HOLD_FIRST 10u` (`control.c:2673`) becomes 11 only if it wins; `commands.c:164` follows `HOLD_SETS`; the spec's row for `67 01 SS` and a row in
  APP-CHANGES for `67 01 0B`; `--set` of `eight.py` (10), `--sets` of `whole.py` ("9,10") and of `circles.py` ("7,8") are defaults to give.
- **The version**: `FW_VERSION 390u` (`fw_defs.h:14`) is one digit a part and the app takes 200 to 399: **3.9.1 (391) is the only number that needs no
  change of the app**; 3.10.0 cannot be written so, 4.0.0 is refused.
- The rule's third line must read `set < 11u` then, and it **also refuses `67 01 0A`, the way back**, after a knock.

**Item 1, the note**: note 33 is sent at `control.c:3470` to `3473`, one branch of a chain that sends one note a tick, only with the motors on
(`zero_waits`, `ZERO_TELLS_EVERY 6000u`; the getter is `attitude_zero_told()`). So note 38 needs a counter of its own (or it delays note 33), a getter
of its own with its two stubs, and "once more when the motors go off" needs a flag as `scale_owed` has (`control.c:3466`). Notes 33 to 37 are taken in
`modules.h:286` to `291`, 38 is free; the spec's table has row 33 but rows 34 to 37 were not found in `02-protocol.md`: add them with 38.
`still` must count to 6,000 (the patch stops it at `FWD_STUCK`) and the rule test `>= FWD_STUCK`. `felt` is the raw norm squared in g² (`attitude.c:451`),
only on a new sample; the drive's own push is 0.8 g for a tick a count (`attitude.c:464`).

**Item 2**: `attitude_temperature()` returns at once for a raw reading outside its bounds (`attitude.c:257`): put the counting line **before** that
return, or a dead thermometer is never "stuck". `test_attitude.c:275` feeds a constant reading for 1,000 ticks: at 2,000 the rule fires in the host
test; say what the test expects. "Clear the knock when `fwd.hands` ends" means the tick at `attitude.c:568` where it goes from true to false. The
faults of the numbers' runs are options the patch adds to `whole.py` and `live.c` (`FAULT=stuck|knock|knockbump|flat`, `BUMP`).

**Item 4, the cut is not one number**: the rule at `control_turn.c:2314` cuts when `fastest > ARC_WHEEL - ARC_SPENT` (96 - 12 = 84, **one wheel**) **or
`leans_on`** (line 2313: the lean itself against the purse, `2 * ANS_ARC_FULL - |A + B| < LEAN_ARC_STANDS9 * |lean|`, at any wheel speed), and the plan
sets `t.arc_cut` too (lines 2156, 2202, `PLAN_ROOM 160`). **Raising 84 to 110 does nothing against the second and the third**: the first test must
print which of the three cut. "7 units a degree" was A against B; a wheel carries half of A - B (line 2145), so a wheel gets 3.5 a degree from the lean
alone and **84 / 7 = 12° is not proven arithmetic**: the wheel also carries half of A + B, which the circle winds. `ARC_WHEEL` has an `#ifndef`
(`-DARC_WHEEL=122` for a scratch build) but also moves lines 2147, 2202, 2294 and 2367; "in a limit run only" needs a function in its place.

**Open, for the builder to decide**: the measure and the margin of "beats set 10" (falls, outside, false fences, laps); K1, K2 and the sign of the
eight's law; how the three target tests are run and with how many robots `same.py` makes its 192 runs; the host test's file for note 38 (the note is
made in `control.c`, whose tests stub attitude); the row numbers in APP-CHANGES.

## 6. What an attacker's reading found in the two patches (the last minutes of F30; read against the code, nothing run)

With file and line as the agent gave them; **not checked again by the plan's writer**. "Proven" is its word for what the code shows.

**The fence's rule: do not build the patch as it is.**

1. **The knock is not cleared where the patch says, and can outlive the run** (proven). `fwd.knocked` is cleared only at `if (a.blocks > 0)` on the
   first sample with the motors on (`attitude.c:488`); any block that is not still puts `a.blocks` to 0 (lines 414 to 416), and the robot is raised out
   of lying just before the start: the knock then survives into the next run and every later run comes home and stays. **Mend**: clear it where a still
   block is accepted with the motors off (`attitude.c:419` to `421`).
2. **A false knock at the start** (the path proven, how often not): `felt` is the raw sample, gravity in it, all three axes, and the branch runs in the
   hands too, under every set: the set-down, the grip or the let-go above 1.73 g for 10 ms costs the whole run. A hard stop with the motors' shake or
   a joint in the floor likewise (suspected). **Mend**: count only after `h.let_go` and not in the first second, ask three samples of four, and set
   `FWD_HARD` from item 1's flown peak.
3. `fwd.hard` is not put to 0 when the motors go off (proven, small): one hard sample at a run's end and one at the next start make a knock.
4. **A hole towards the edge** (proven): `control_hold_choose()` refuses a lower set only by `fence.doubt > FENCE_SLOPE_TEN`, and the doubt is put back
   to 72 whenever the robot does not run (`control.c:1646`). So with the motors off before a run `67 01 09` is taken although the knock survived; with a
   stuck thermometer the doubt needs about 150 s from 72 to 744, and set 9 can be chosen all that time; after a knock there are 8 ticks. Under set 9
   the zero counts as 0.025 °/s sure while it may be 0.5 to 2.9 °/s off. **Mend**: a second question without `fwd.ten`
   (`fwd.knocked || fwd.still >= FWD_STUCK`) and refuse the set by that; and decide what the sets below do with a knock that happens under them.
5. **A stuck thermometer bites slowly** (proven): `FWD_COLD` 0.25 °/s raises the doubt by 4.5 units a second: past 744 only 150 s after the 10 s, at
   4096 after 15 minutes. "Comes home and stays" is true for a knock (0.23 s), not for the thermometer: raise `FWD_COLD` or say so.
6. A refused set leaves set 10 on (safe), but the app's block "under set 9" is then flown or held under set 10 and said as set 9: the data is
   mislabelled unless a note tells the app.
7. The thermometer is read fresh every sample (`hal/stm32f1/imu.c:60` to `68`): a healthy one should flicker, unproven for this sensor; the simulated
   one has no noise and reads 0 without warming, so it trips the rule though healthy.
8. Suspected, not new in kind: with the doubt at its end only "nearer than before" judges the way home (`control.c:1689`), which counts 4 cm ahead for
   1 cm sideways; with the heading drifting 0.5 to 2.9 °/s more on a way home of 10 s from 3 m that is 13 to 75 cm sideways. Read the knock worlds'
   column "outside" for it.
9. Fine (proven): no overflow, no NaN, no disc of negative size; `int16_t still` and `uint8_t hard` hold; start-up and the toggling of
   `attitude_forward_ten()` do not trip the stuck test.

**The balanced eight**:

10. **The sign is not proven by the code** (which lobe gets what is: `eight.more` is the circle to the right, a positive tail gives it more lean and
    speed). If the model's purse is off, it is the wrong way round on the robot. **Mend**: if the purse's middle grew two laps on end with the bias on,
    the bias is nothing for that eight.
11. **Two levers on one integrator** (proven): `eight.tail` moves the tail's length and the lean, and it starts at `EIGHT_PULLS * alg_pull()`, possibly
    at its bound: the full bias comes as one step at the second crossing. Ramp it over a lap; test with the pull at its bound.
12. **"The body says no" is shifted** (proven): line 1041 compares the lap's mean lean with `eight.lean - EIGHT_SHORT`; `fminf(most, ...)` clips only
    the raised lobe, so near 10 to 12° the mean told is up to 1° below and a false "no" ends the ladder there; at 12° the balance has no strength left.
    Sum the told lean and compare with that.
13. The radius is never wider than asked, so the disc's 2.1 radii hold; but the raised lobe is up to 1.2 times faster and stops in 1.44 times the
    way, and the speed changes by up to 40 % within the few centimetres of tail: the crossing may creep along the landing (suspected). The test: whole
    runs with the pull at either bound, no more outside than without the patch.
14. Fine (proven): the run's bound on the lean holds, `fmaxf(2.0f)` never bites, nothing survives from one eight to the next.

**The builder decides**: where the knock is cleared (1); the threshold from a flown peak, and whether the time in the hands counts (2); what the sets
below the new one do with a lost zero, and how the app hears of a refused set (4, 6); the size of `FWD_COLD` (5); the sign's guard and the ramp of the
eight's bias (10, 11).

