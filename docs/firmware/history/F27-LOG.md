# F27: open firmware 3.6.0: room to catch itself, which way is forward, the law in every arc, flight 11

2026-12-30, clean-room mode, one session of six hours, no robot, the owner away ("Don't ask: decide and write it down"). **Everything here is SIMULATED unless it says
FLOWN; nothing of 3.6.0 is flown.** The judges are the model with play between motor and wheel, with flight 10's numbers (`play10`: the drive at 146 ms,
`algorithm/params-flight10.json`) and with those of flights 6 to 8 (`play`). The plan that follows: [FLIGHT-11.md](FLIGHT-11.md). What the firmware does:
[CT-53, CT-54, CT-55](../../firmware-spec/03-control.md), [CONTROL.md](../CONTROL.md#360-room-to-catch-itself-f27), [the algorithm, chapter 9](../../ALGORITHM.md).

**The owner's approval, word for word**: "the drive's command may go up to 7,000 of 7,200, ONLY to catch a fall, never for a planned speed. All stops keep their meaning
and their times; the stop for a drive at its limit follows the new limit. New behaviour is a new set 7; sets 1, 4, 5 and 6 stay tick for tick. Sets 0, 2 and 3 may go
for room."

**Set 7 is the set after switch-on**: by the numbers below it beats set 5 in falls, in arcs and in direction. Sets 0 to 6 are 3.5.0's tick for tick once they are told
(`python algorithm/live/same.py`: 84 runs, 509,222 ticks, 28 values each, every one the same; none was removed). `67 01 05` is flight 10's robot without a write.

## 1. Which way is forward

**The yardstick, checked** (`python algorithm/forward.py flown`, FLOWN): the owner stands the robot up facing the same way at every start, and the heading runs on
between runs. Flight 10: −19.3°, −4.5°, +40.7°, +6.2° from start to start (the owner's numbers: −18, −4, +41, +6). File 03 to 04: +2.0° in the run, +39.0° in the
hands after the motors went off. Flights 6 to 10: 31 gentle starts are 5° off in the middle; 11 starts after the robot lay on a side or hit something, 76°.
**Why it lost forward is not proven on the flown data**: the recording cannot tell the run from the hands from the placing. In simulation three causes are each proven
alone:

| Suspect | Simulated | In set 7 |
|---|---|---|
| (a) the line that moves the bias about the vertical while it balances | with a gyro that warms by 4° in a run it is worse than no line at all: 104° off after twelve minutes for 62° | nothing is learnt while it balances; the bias comes from the rests and goes with the sensor's temperature along a line fitted through them |
| (b) two scales for one sensor (+15 left, 0 right, as told on flight 10) | 11° in file 03 by arithmetic; 19° for 5° after flight 10's run A | one scale both ways (the mean, or the one that was measured); its error cancels in a run that turns as far left as right |
| (c) knocks | alone: nothing (2.3° for 2.9° with a gyro that does not warm) | |
| the hands: the heading's sum with the motors off leaves out the turn about the axle | rolled onto its side, turned by 50° and stood up: 3.5.0 says +1.5° | a direction of the room is turned with the body: +50.2° |

**Degrees off after a long run** (32 robots, the second run of the day, a gyro that warms by 4°, six knocks, flight 10's two scales; believed against true at the end):
flight 10's run A, nine and a half minutes: **before 69°** (nine in ten within 116), **after 6.1°** (11; worst 16.5). Flight 11's run A, seven and a half minutes,
as far left as right: 35° and **3.5°** (8.4; worst 18; 22 of 32 within 5°). **The goal of 5° after 12 minutes is met for the middle robot in flight 11's run, not for
nine in ten, and not in the first run after switch-on (43°)**: one rest gives no line. The warming of 4° is an assumption.

**The app** says the yardstick a second and a half after every start but the first ("Forward is 4 degrees to the right of the first start") and writes it down at
every start with every firmware. It learns nothing from it yet. **After a hit** (the robot's note "a wall", in a pattern made for 3.6.0) the app says "It hit
something, so the figure is off", sends its stop, and the run goes on at the next block after the owner has stood the robot up at the start: it does not come home
from a place it no longer knows. A stop, not a stand, because a robot that stands where it hit can only be moved by hand.

## 2. Room to catch itself

**Both falls made again** (`python algorithm/live/turns.py 48 --world play10`): with flight 10's numbers set 5 falls in the slalom 2 times in 48 and 7 in 48 with a
push; with the numbers before flight 10 it hardly does. The trace of two of them is flight 10's: at the arc's end the plan's goal jumps from 31 to 42 counts a tick,
the plan gains 30 a second, the body tips to 5.4° forward at 0.4 m/s, the command stands at 6,000, the wheel runs to 0.63 to 0.71 m/s; a third of a second later the
goal is 0 and **the hard brake (73 a second) asks the wheel still further ahead**: the body swings back to −14° and falls. So yes: set 5's brake starts at the wrong
moment, and the arc's end tips it because the plan speeds up there with no room left.

**The law** (`python algorithm/room.py`; derived in [ALGORITHM.md](../../ALGORITHM.md), chapter 9): `dv = (w q + r)(1 + w τ) / c`. The model's own equations, integrated,
give the same within 0.3 %. With flight 10's numbers 4° and 15 °/s take 15.7 counts a tick, **0.21 m/s** (the owner's sum with the older c: 0.22). A robot whose
wheel reaches 0.64 m/s at 6,000: 3.5.0 planned 0.51 m/s, 0.13 of room. **Set 7 plans top(7,000) − dv: 0.55 m/s** (a stronger drive 0.56, SF-5's bound; a weaker one
or a lower battery less, by itself), gains speed by at most 3.4 a second for each count a tick of room, begins a brake only as hard as the wheel can run ahead for
below 6,000, and lets the command beyond 6,000 only while the body falls. **The observer** is told the command that was sent, not the one that was asked.

**Both falls again**: 24 robots, 120 slaloms and curves a set with flight 10's numbers: **set 5 falls 5 times, set 7 not once** (48 robots: the two traced robots
fly the slalom whole).

**A wall that is not there** (CT-56; found in flight 11's long runs and mended at the end of the session). 192 simulated long runs had 3 falls under set 7, all with
flight 10's numbers, none with the drive at its limit. Traced, the three are one: a brisk start (twice) or a catch (once; the command went to 6,250 and the catch
held) throws the body 5 to 7° into the drive, it swings back, **the wheel stands at the swing's turn while the body tips at about 30 °/s, and the firmware took that
for a wall** (note 2, on an open floor: a wheel behind its plan and a jolt, for 0.15 s). The answer to a wall is gentle, about 2,000 PWM back, and nothing caught
the body: down within a second. In all three the motor pulled against the drive at that moment; at a wall it pushes into it. So under set 7 the jolt counts only
while the motor works towards what holds the wheel: one line, 32 bytes. **After it the three robots fly their runs whole, and in 192 long runs set 7 falls in none
and "a wall" is said not once** (the one fall and the one stop left are set 5's, in run B's slalom). **Real walls** (`python algorithm/live/walls.py`: 192 runs
under set 7 into a soft wall and into a hard edge 0.3, 0.6 and 1.0 m ahead, driving laws 3 and 1): hit, felt, fallen and stopped the same before and after, row
for row. What those rows say is in "What is not done".

## 3. The law in every arc

An arc asked while the drive still speeds up waits for the law's 0.2 m/s (at most 1.5 s); an arc cut by the next order is made up in that order; a turn of 180° or
more stays with the rules (under the law a circle's wheels paid for 147° of 360°). **Circles do not start wound to the far side: not built.** Arcs that end within 4°
in 100, 24 robots a judge (`python scripts/verify_algorithm.py`):

| | set 5, play10 | set 7, play10 | set 5, play | set 7, play |
|---|---|---|---|---|
| The slalom | 92 | **96** | 94 | **99** |
| The slalom with a push in every lap | 70 | **94** | 72 | **98** |
| Quarter curves, 20 cm | 93 | 94 | 94 | 100 |
| Quarter curves, 15 cm | 89 | 96 | 93 | 97 |
| Quarter curves with a push | 90 | 96 | 97 | 97 |
| The slalom asked early, every arc cut: the four arcs' sum off by | 57° | **1.3°** (55 in 100 within 4°) | 55° | 1.2° |
| The eight and the circles (48 robots) | 43 and 45 | 41 and 36 | 10 and 8 | 10 and 9 |

**The goal of nine arcs in ten within 4° is met in the slalom and the curves, with the slow drive and with pushes; not when every arc is cut by the next order, and
not in circles.**

## 4. Smooth again

Flight 10's run A with flight 10's numbers, 16 robots: jagged seconds while it stands and how often the old law took the robot back in a run: **set 4 1 % and 0.9;
set 5 3 % and 4.6; set 7 2 % and 4.9.** So what in set 5 does it is its ride: the hard brake plans 9° of lean and the start is brisk, and the guard takes that tipping
for a swing and gives the robot to the old law for a second. **Not mended**; set 7 has the same guard. The simulation is too calm (3 % where flight 10 had 9).

## 5. Flight 11

Three long runs, one start each, set 7 throughout; run B flies the slalom under sets 7, 5, 5 and 7. Every run turns as far left as right; the start is in the middle
of the landing's width, so there is as much room on either side (the two judges disagree on the side it drifts to). The numbers, the floor and the gambles:
[FLIGHT-11.md](FLIGHT-11.md). In the app: `TestPattern.Flight11Day`, the same steps as `algorithm/live/day.py --flight11`.

## 6. The build and the proof

- **3.6.0: the sum and the size are in the [ledger](../../development/LEDGER.md).** The slot holds 112,128 bytes and the firmware has 112,076: the table of sets lost
  the fields that were the same in every row, and the attitude filter is built small. **52 bytes are free.** The longest tick is 2.59 ms of the 2.6 allowed
  ([BUDGET.md](../BUDGET.md)); it was 2.56.
- Host tests pass; the app's 1,473 tests and the toolkit's 623 pass; `python scripts/verify_algorithm.py` has a chapter for 3.6.0 with eight checks, two of them
  known fails that say so; the quick suite passed (10.3 minutes; it ran a second time after CT-56). The delay proof was made again for the new sources.
- **The proof in CI runs in three parts side by side** (`--part 1`, `2`, `3`: the chapters up to set 4, sets 5 and 6, set 7): on CI's machine the whole of it took
  over 40 minutes with 3.6.0's chapter, 15 before.

## What is not done

0. **A real wall is not always said** (`python algorithm/live/walls.py`, simulated under set 7 with flight 10's numbers; the same before and after CT-56, and not
   measured under set 5): of 156 touches "a wall" was said after 65 and 61 ended in a fall; at full speed into a soft wall 1 m ahead the stop for the drive wheel's
   speed ended 14 of 16 runs and "a wall" was said in one; a hard edge that stops the wheel alone, met under driving law 1 at 0.3 and 0.6 m, was felt in none of 32
   and the robot fell over it. The exact next step: fly `walls.py` with `{"hold": 5}` in its two patterns to see whether this is set 7's or older, then look at what
   the wall's rule sees in the 0.2 s after a touch at speed (`BUMP_FROM`, `ANS_WALL_STANDS` in `firmware/core/control.c`).
1. **Forward in the first run after switch-on** (43° simulated). The exact next step: take a point of the line bias against temperature every 30 s of lying still,
   not one a rest, so that the warming after switch-on teaches the slope before the first start; it needs about 40 bytes and a scenario with a lying warm-up in
   `algorithm/forward.py`.
2. **The app learns nothing from the yardstick**; it reports it. The scale to the right is still not measured.
3. **Circles wound to the far side**; the eight; the slalom with every arc cut (55 in 100).
4. **Jagged standing and the guard's take-backs** (part 4).
5. **The law's sensitivity with the drive at 146 ms** (1.85 at the motor, 4.3 at the encoder) and the 2,016 robots: not looked at. The ledger's advice stands: do
   not compute the law again from the slower drive.
6. The two pages still show an older version by default.
