# Session S10: the grabbed robot, the late stops, robot 207

2026-12-16, for the **Dual-Reaction-Wheel Unicycle Robot**. Simulation only: no robot, nothing flashed, no keys. Clean-room rules: [CLEANROOM.md](../../firmware-spec/CLEANROOM.md).
Units: reaction wheels in units (about one revolution a second each), drive wheel in counts per tick, commands in PWM (at most 3500 and 6000).

## The owner's decisions, carried out

| Decision | Where |
|---|---|
| Q26: a reaction wheel at 60 or more stops the robot after 1 s (was 2 s) | `SF3_LONG_TICKS`, SF-3, `test_sf_run.c` |
| Driving off takes 2 s to full speed | built since S9; now in CT-9 (Q28) |

**Q26 by itself would have done harm**, found by measuring it: in the warm half hour 286 instead of 294 of 299 robots stood (belt). The cause was an older fault, which is repaired (task 3).

## Task 1. The grabbed robot (Q27)

### What happens

- All 20 late cases replayed. In 16 of them the wheels read **0** for seconds: their commands (about 250 PWM) are too small to overcome friction, because the body is held within about 0.1° sideways of where it
  balances. Then one wheel breaks loose, and both go from 0 to 70 in about **half a second**.
- The other 4 (5778, 16598, 31598 with the belt, 20638 on the older drive) were late only because of SF-3's 2 s. Q26 mends them.
- With Q26, each of the 16 is stopped at most 1.30 s after its wheels begin to run. One (198) never begins.
- **Let go while the wheels rest, the robot stands on**: 48 of 48 (the 16 cases, let go after 0.5, 1 and 2 s, watched for 20 s).

### The three ways, measured

| | Result | Decision |
|---|---|---|
| **(a) Missing answer of the body** (the change of roll rate that wheels and gravity must have caused, against the measured one) | Tells held from free well, but only once the wheels run. At rest there is nothing to see: no effort, no expected answer | **not now**, plan 2 |
| **(b) Effort or energy** | Effort in idle hands is that of calm standing (about 200 PWM on average), so no limit separates the two. SF-3's counter already is the energy rule for the time after | no new rule for the reaction wheels. For the **drive** wheel yes: plan 1 |
| **(c) Idle is no hazard; the clock starts when the wheels do** | Covers all 16 cases, changes no rule of the firmware | **adopted, with 2.0 s instead of 3.5 s** |

Numbers for (a), best setting found (both sums fading with 0.2 s, 40 °/s expected, less than 20 % answered, 20 ticks in a row):

- Free robots that stood to the end, 5942 runs (normal, mixed, pushed twice as hard): longest stretch 11 ticks of the 20. The recordings without a held start or runaway: 0.
- Grabbed robots whose wheels ran: 698 of 817 noticed, in the middle 0.32 s after the wheels began. **By then they turn at 71 already.** It would shorten the end from 1.3 to 0.3 s, not lower the peak.
- Against it: the model sways sideways 3 to 5 times less than the robot (MODEL.md), and real hands are not a clamp. Both decide whether this rule stops a good robot. So: after the first recordings of this firmware.

### The decision

1. **The firmware's rules stay as they are, with Q26.** Nothing is loosened. No rule may stop a robot only because its wheels rest: a calmly standing robot looks the same.
2. **M15's clock waits while the robot is idle**, then allows 2.0 s: half a second to run up, 1 s for SF-3, half a second to spare. Everybody else keeps 3.5 s from the grab.
3. This changes a **test**, not a protection, and it must not hide anything: idle is judged in every tick since the grab, for wheels **and** commands, and one tick beyond it starts the clock for good.
   A robot that never stops passes only if it was idle to the end. Robot 22199 (below) shows that it still catches: wheels nearly at rest, drive command at 6000.

**Specification text** (in place): M15 in [08-acceptance](../../firmware-spec/08-acceptance.md), "What the firmware does not promise" in [04-safety](../../firmware-spec/04-safety.md):

> if the wheels have been **idle** in every tick since the grab, the stop may come later, but at most **2.0 s** after the first tick that is not idle. Idle: both reaction wheels below 10 and their commands
> below 1000, drive wheel below 5 and its command below 3000. A robot that stays idle need not stop.

**Built** (small and certain): `Record.idle_for()` in `scenario.py`, used by M15 and by `fault_campaign.py`.

### Tests and results, on the final law

| Set | Result |
|---|---|
| All grabbed robots of the numbers 0 to 39999, the 20 late ones among them | 3986 of 3986 right; 14 used the idle clock |
| All lifted robots of the same numbers (M16's 3 s, unchanged) | 3982 of 3983; robot 38099 was stopped after 0.03 s, but by the sensor rule (reason 8), which the script does not expect |
| M15 itself with 40 noise seeds instead of 2 (720 runs) | 2 later than 3.5 s, both idle first; at most 1.34 s after the wheels began |
| Pushed twice as hard: 2000 robots on each drive; mixed script: 1000 on each *(before the repair of task 3)* | Q26 stops one more than the 2 s did: 70201 (older drive), which rocks by 3 to 4° front to back while turning, a wheel above 60 |
| Calm standing for a minute, 2000 robots on each drive | none of the 3984 that started was stopped (16 never started, sensor too noisy); fastest reaction wheel 42 |

M15 failed once on the way (older drive, plant 7, seed 1: idle for 2.6 s, stopped 1.3 s later). It had never met an idle case before; with two seeds a plant that was luck.

## Task 2. The 7 late stops

| Robot | Fault | Late because | Stopped after | Fix |
|---|---|---|---|---|
| 31598, belt | grabbed | wheels at 23 and 29 ran down, then up the other way; SF-3 waited 2 s | 3.53, now 2.53 s | Q26 |
| 39599, belt | lifted | slow run-up, SF-3 waited 2 s | 3.53, now 2.52 s | Q26 |
| 30018, belt | grabbed | idle first | 3.78 s | Q27's clock: 0.53 s after the wheels began |
| 32578, belt | grabbed | idle first | 5.32 s | 0.81 s |
| 35138, older drive | grabbed | idle first | 4.29 s | 0.85 s |
| 39978, older drive | grabbed | idle first | 5.61 s | 0.56 s |
| 39998, older drive | grabbed | idle first | 4.77 s | 0.66 s |

"Now" and the times in the last column: with Q26, before the repair of task 3. After it all 7 pass as well.

**An eighth, worse one, found on the way: robot 22199** (older drive, lifted). Its weak drive motor ran at almost full command in the air for 2.5 s and no rule saw it: the wheel tops out at 24 to 25, and SF-5 looks
*above* 25; the command dipped to 5700 now and then, and SF-5 wants 100 ticks in a row at 6000. Only its reaction wheels ended the run, after 3.8 s. On the final law this robot passes **by chance**; the gap is open.
Question Q29, plan 1.

## Task 3. Robot 207's fall after 28 minutes: found and repaired

**Cause: the drift of the yaw gyro.** Not the turn, and not mainly the weak motors.

1. Warm, this robot's yaw gyro reads 1.4 °/s too much. The heading hold follows it and turns the body by 10° every 10 s, although nobody asked for a turn.
2. After each burst the wheels should be let down at 10 units a second. But the law paused that above 1.0 °/s, because it took the gyro's drift for a body that slips back. The wheels went on at 20 to 50.
3. The next burst starts from there and takes them to 55 to 65. Spinning fast together while the body rocks front to back by 2 to 3°, they also push it sideways. At 60 and more SF-3 ends the run.

**Experiment** (12 noise seeds of the same robot, half an hour each, 20 s of computing):

| Robot 207 | stands |
|---|---|
| as it was in S9 (SF-3 after 2 s) | 6 of 12 |
| with Q26 (1 s) | 1 of 12 |
| … and no yaw drift | **12 of 12** |
| … and motors that stay strong | 5 of 12 |
| … and no turns asked for | 2 of 12 |
| … and the pause from 2.5 °/s on instead of 1.0 (**built in**) | **12 of 12** |

**Repair:** `SLIPS_RATE` 2.5 °/s in `control_turn.c`: the drift assumed (1.5) and the 1.0 that was there. Test `let_down()` in `test_control.c` failed before. CT-11 says so now.

| | before S10 | Q26 alone | **Q26 and the repair** |
|---|---|---|---|
| Half an hour, belt | 294 of 299 | 286 | **295** |
| Half an hour, older drive | 246 of 299 | 243 | **244** |
| 90° turn finished, 999 fresh robots, belt: normal / mixed | | 974 / 972 | **983 / 985** |
| … older drive | | 973 / 972 | **983 / 985** |

The set of 300 that S9 reported, again: **296** with the belt (S9: 295), none stopped for a fast reaction wheel any more; **245** on the older drive (S9: 247), one of them by SF-3 (robot 56). Nearly all that is left there
is the weak drive motor, as before.

**Corrected on the way:** CONTROL.md said the heading creeps by 50° an *hour* late in the half hour. It is 50° a **minute**. The repair above does not change that (plan 3).

## The other checks, on the final law

All host, replay and 24 model tests; 84 checks and 23 safety-rule faults on the emulated chip; CI's robot sets (200 of 200 on both drives; faults 200 of 200, robot 198 among them); margins. `rare_robots.py`: 22 of 23, as before.
The older drive's faults are not in CI: there robot 101 (samples missing) falls, before S10 as well.

## Plans for Opus, in this order

### Plan 1. SF-5, third clause: drive motor at work, body still (needs the owner's yes: Q29)

**Specification**, to be added to SF-5:

> *or the drive command at 5000 or more (either way) for 200 ticks in a row while the pitch stays within 1.00° of where it was when the stretch began: stop, reason 5. If the pitch leaves that band, the stretch begins again.*

**Code**, `sf_run.c`, with `SF5_EFFORT 5000`, `SF5_EFFORT_PITCH_CD 100`, `SF5_EFFORT_TICKS 200` in `fw_defs.h` and `uint16_t n_effort; int32_t effort_pitch_cd;` in `sf_run_t`:

```c
static bool drive_in_vain(sf_run_t *s, const sf_sample_t *in)
{
    if (abs32(in->cmd_drive) < SF5_EFFORT) { s->n_effort = 0; return false; }
    if (s->n_effort == 0u || abs32(angle_diff_cd(in->pitch_cd, s->effort_pitch_cd)) > SF5_EFFORT_PITCH_CD) {
        s->effort_pitch_cd = in->pitch_cd;
        s->n_effort = 0;
    }
    return in_a_row(&s->n_effort, true, SF5_EFFORT_TICKS);
}
```

Call it every tick with the other counters; add it to the line that gives `REASON_DRIVE_SPEED`.

**Measured offline** (longest stretch; 200 stops):

| | Stretch |
|---|---|
| Belt, 2000 robots, normal / mixed / twice as hard | 2 / 2 / 15 |
| Older drive, the same | 58 / 64 / 166 |
| Recordings | 9 |
| Robot 22199 before the repair of task 3 | 568: stopped after about 2 s instead of 3.8 |

**Tests**, the first two written before the code:

1. M19, `m16-lifted` with a drive motor that can just reach 24.4: `p["pitch"]["kv"] = 24.4 / (6000 - p["pitch"]["uc"])`, both drives, plants 0 to 8, seeds 0 to 9; runs that end before the lift do not count. Each stops
   within 3.0 s. Today belt plant 7, seeds 2 and 5 take 3.17 and 3.22 s (with the rule about 1.6).
2. H1 in `test_sf_run.c`: trips at tick 200 at 5000 and at −5000; never at 4999; never while the pitch moves by 1.01° every 150 ticks; a single tick at 4999 begins anew.
3. R1 unchanged. `monte_carlo.py --script normal|mixed|hard`, robots 70000 to 71999, both drives: the list of stopped robots is the same as without the rule. If one more is stopped: do not tune, report it.
4. `test_rules.py` gets the case; `test_target.py` and `budget.py`: longest step below 2.0 ms.

### Plan 2. The sideways counterpart of SF-21 (only after recordings of this firmware)

Same form as `wheel_free()`, with A − B: 0.75 °/s per unit, gravity 68 /s² times the lean from the zero in use, fading with 0.2 s, 40 °/s, 20 %, 20 ticks in a row. Judged in Running only (SF-14 has the start). Adopt it only if
no stretch in the new recordings is longer than 5 ticks, and 10,000 robots a script lose none to it.

### Plan 3. The heading that follows the gyro's drift

The bias may move by at most 0.03 °/s from the one found at rest (`HELD_SHIFT`), a warm sensor by 1.5. Try: while the floor holds the body (`attitude_heading_held`), let that limit itself grow by at most 0.005 °/s each second.
Measure the creep in `soak.py` (now 50° a minute) and M9 (must still pass). Beware: a body that really creeps must not be learned as drift. Ask for the sensor's temperature to be recorded on the bench day: bias against temperature
may be the better way.

### Plan 4. The long simulations, on the final law

`campaign.py` and `fault_campaign.py --runs 10000` on both drives with numbers nobody has used (from 80000), then the tables in CONTROL.md and STATUS.md. The campaign figures there are **still those of S9**.

### Plan 5. Softer hands

The simulated hands are a clamp. Add a hold with spring and damper (2 to 5 Hz, up to 1° of play) to `plant_port.c` and `plant.py` and run M15, M16 and the 20 late robots with it. Report first, decide after.
