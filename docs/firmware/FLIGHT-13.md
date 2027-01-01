# Flight 13: lean and spin (open firmware 3.8.0, set 9)

**Flown on 2027-01-01: [the log](history/FLIGHT-13-LOG.md).** The plan of the flight day that writes 3.8.0 and flies it. Built in F29 ([log](F29-LOG.md)); what was flown before: [flight 12](history/FLIGHT-12-LOG.md).
One typed sentence approves the day: the write and every run here. **Space stops it at any time.** Every run begins at the rear centre (65 cm from either
side wall, half a metre in front of the wall behind); the app says so before each run. Nothing is asked of the owner before the flight but to stand the robot up.

**The owner's order** (F29): "FLIGHT 13, one test for each question, few starts: the largest lean from 0, 0.15, 0.25, 0.35 and 0.5 m/s; circles at growing
speed, left and right; as many circles on end as it can; spins on the spot at growing rate; the catch with the higher wheel stop; dials moved in pairs in
mid-run; the blocks run A never flew; 20, 10, 10, 20 kHz standing and driving. A rung counts only if it really leant or came round. Then a free ride with
everything. Predictions first."

## 1. Predictions first

Everything in this section is **SIMULATED** (the firmware's own C code on 32 simulated robots a block, two floors, each block from a fresh start with the
landing told: `LIVE_BATTERY=1 python algorithm/live/day13.py 16`). "Counts" is the owner's rule: the robot was whole at the block's end **and** leant at least
four fifths of what was told, or turned nine tenths of what was asked. No robot was outside the true landing in any of 1,000 flights. The two blocks "two circles as one" were added last and flown 64 times.

| Question | Block | Reached (middle) | Whole | Counts |
|---|---|---|---|---|
| Lean from standing | told 8° / 12° | 7.1° / 8.1° | 32 / 32 of 32 | 18 / 15 |
| Lean from 0.15 m/s | told 12° / 16° | 11.7° / 13.9° | 32 / 28 | 29 / 20 |
| Lean from 0.25 m/s | told 14° / 18° | 13.5° / 15.5° | 26 / 22 | 25 / 15 |
| Lean from 0.35 m/s | told 16° / 20° | 15.1° / 16.5° | 24 / 20 | 23 / 12 |
| Lean from 0.5 m/s | told 16° / 20° | 15.5° / 17.0° | 24 / 20 | 23 / 15 |
| Circle to the left | told 8° / 10° / 12° / 14° | 8.4° / 10.3° / 12.3° / 14.1° | 31 / 31 / 31 / 28 | 27 / 26 / 26 / 21 |
| Circle to the right | told 8° / 10° / 12° / 14° | 8.2° / 10.1° / 12.0° / 14.0° | 31 / 30 / 24 / 15 | 30 / 26 / 19 / 10 |
| Two circles as one | 720° ordered, to the left / to the right | 246° / 294° | 32 / 32 | 1 / 1: **the fence ends them** (32 and 31 of 32) |
| Circles on end | ten ordered | 565 to 600° (1.6 rounds) | 32 | 0: **the fence ends every one** |
| The catch (wheel stop 150 / 135) | tips of 6° / 8° / 10° | wheels to 106 / 118 / 125 | 30 / 22 / 11 | 28 / 17 / 7 |
| Spins on the spot | a full turn each way, laws 1, 2, 3 | both turns, wheels to 100 | 32 each | 32 each (30, 30 and 25 s) |
| Dials: the lean | to and fro and a hard stop, as built / leaning 14° | 12.4° / 14.0° | 31 / 23 | 31 / 23 |
| The slalom as one path | four arcs, radius 20 cm | 295° of 270° | 32 | 17; the fence ended 19 |

What this says before the flight:

- **The goal "15° from 0.25 m/s" is reached in the middle robot (15.5°) and held by 15 of 32; 13.5° is held by 25 of 32.** Above 16° the motor ends it, as on
  flight 12: from 0.35 and 0.5 m/s a told 20° gives 16.5 to 17°.
- **From standing the lean told is not reached** (7 to 8° whatever is told): the wheel has nothing to brake.
- **Sideways 12° is held through a whole circle to the left by 26 of 32 and to the right by 19 of 32**; 14° by 21 and 10. The right is the weaker side, as it was.
- **Ten circles on end do not fit this landing.** Set 9 flies rounds as half rounds at speed with a straight at a crawl after each (the tyre's pull pays the
  reaction wheels back there): a track 1.4 m long and 0.3 m wide. After one and a half rounds the fence, which counts 0.45 % of all that was turned as doubt
  of the heading, no longer has the track inside: it ends the figure, and the robot comes home. Without a fence 12 to 14 of 16 flew three rounds and
  [24 of 48 ten](F29-LOG.md#5-ten-spins-set-9-ct-66). So flight 13 answers "how many on end" with the fence's number, and the log says which stop ended it. Two circles as one arc are flown as rounds too, and the fence ends them after 250 to 290°.
- **The fence will speak** ("The fence.") at the end of some circles (4 to 12 of 32: a circle ends at speed towards home) and in about half of the slaloms.
  That is the fence doing its work, not a fault; a figure it ends is not flown again.
- **A first drive that has not yet read its own lean sprints at 0.21 m/s** (1 robot in about 12): run A's first legs are there for that.
- **Standing**: flown on flight 12, a wheel was above 50 for 9.7 % of the standing time and A − B swayed for 12.7 %. Nothing in 3.8.0 mends that
  ([log, section 6](F29-LOG.md#6-quiet-while-it-stands-and-20-khz-hw-5)): expect the same. **20 kHz**: a small command now counts half as much again, so the
  belt should let go where it does at 10 kHz (500 to 670 instead of 900 to 1,000) and standing be as calm; the four blocks of run A measure exactly that.

## 2. The landing and the fence

The landing is 3.65 by 1.3 m with cardboard along both sides ("count 5 cm less on each"). From the rear centre the app tells the firmware, in every block:
**3.15 m ahead, 0.45 m behind, 0.60 m to either side** (`6C 0C 3F`, `6C 0D 09`, `6C 0E 0C`, `6C 0F 0C`), then "every rule as built" (`6C FF FF`).
There is a fence once all four sides were told. The firmware keeps the robot inside by itself, also with the link lost and in a limit run: before the edge it
brakes, stands and comes home; outside it moves only inwards. It is tighter after a hit (8 cm) and after a fall (5 cm), for the rest of the switch-on.

Proof (SIMULATED, `python algorithm/live/fence.py 32 --sets 9,8`): 18 ways to leave, 32 robots each on two floors, under sets 8 and 9: **none outside**,
but a robot set down askew: by 4°, 1 or 2 of 32 were out by 2.4 cm at most; by 8°, 12 to 18 of 32 by up to 17 cm. **So set it down straight**: the fence
counts on 4°.

## 3. The runs

Four starts. Each run is made of blocks; a block says its name, tells its laws, set 9, the landing and "every rule as built", does its moves and comes
home. After a fall or a stop the run goes on at its next block once the robot is stood up at the start. A run may last 12 minutes.

**Run A, the drive and the lean** (about 7 minutes; falls are expected in the upper rungs).

1. Standing 20 s and a leg of 83 cm there and back, at **20, 10, 10 and 20 kHz**.
2. Ten rungs of "the largest lean": from standing 8° and 12°; from 0.15 m/s 12° and 16°; from 0.25 m/s 14° and 18°; from 0.35 m/s 16° and 20°; from
   0.5 m/s 16° and 20°. A rung sets the sprint's speed by its dial, tells the lean (a limit run), rolls forward for 2 s and orders the way back: the lean is
   what turns it round.

**Run B, circles** (about 10 minutes).

1. Eight rungs: a circle of 15 cm at a told lean of 8, 10, 12 and 14°, to the left and then to the right (what flight 12's run A never flew). Each: a step
   of 16 cm to the side, 125 cm ahead, a half turn on the spot the other way (it winds the reaction wheels), then the circle, towards home.
2. Two circles as one arc, to the left and to the right (flight 12's spiral, never flown).
3. Circles on end: ten full turns ordered at once, 2.6 s into a drive.

**Run C, the catch, spins and dials** (about 8 minutes).

1. The catch with the higher wheel stop: tips of 6, 7, 8 and 10° on the spot, twice each.
2. Spins on the spot at growing rate: a full turn each way under turning law 1, 2 and 3 (twice under 3).
3. Dials in pairs, each as built, moved, moved, as built: **the planned lean at 14° with the room kept at 3** on to and fro with a hard stop; **an arc that
   gets fast quicker (24) up to 56 counts a tick** on the slalom as one path (flight 12's run A never flew a slalom).

**Run D, the free ride** (about 5 minutes; flown again until the battery no longer arms): to and fro, the slalom, a circle, a hard stop and the long lean,
leaning 14° front to back and 10° into an arc; turns on the spot under the fast law; the same ride mirrored.

### The owner's additions, written before the day's sentence (2027-01-01)

- **No run starts unless the robot has confirmed the fence.** The landing is told standing, at the start of every block; the app waits before the first move
  until the robot has answered each of the four sides (note 35), asks a side up to five times, and otherwise ends the run and the day.
- **If it ever leaves the landing by its own count, or the owner says it did, the day stops there** until the session knows why. The app holds the robot's own
  place, told once a second, against the confirmed sides: one centimetre outside ends the run and the day.
- Before every start the app says: **"Set it down straight."**
- **Falls are data.** A block that falls twice is left out. If the battery runs low, the day skips to what is missing: lean rungs first, then circles, spins,
  the free ride.
- **20 or 10 kHz**: if 20 kHz is as calm as 10 in run A's four blocks, the rest is flown at 20; if not, at 10 ("The rest at 10 kHz"). As calm: the body's rate
  front to back and the drive's command while it stands are at most a tenth above those at 10 kHz, over both blocks of each.
- No Space test, no ritual, no warming up, no video, no tape, no camera. The fast data is on. The tick's budget of 3.1 ms is accepted.
- At the end one question: what was exciting, what was boring, what looked bad, and which sound was better?

## 4. What counts, and who decides

A rung counts only if the robot was whole at its end and really leant (four fifths of the lean told, by the recorded pitch or roll against where it
stood) or really came round (nine tenths of the turn, by the recorded heading). **The flight's log decides that from the recorded data**, with the rule
`algorithm/live/day13.py` holds; the app still says "held" for every rung that did not break off, and its numbers are not the flight's result.

## 5. The stops on this day

As on flight 12, and: **in a limit run under set 9** the drive's command may be 7,200, the stop for a drive at its limit comes after 200 ticks, and the
reaction wheels' stop is at 150 at once and 135 for half a second (the app ends a run above 155 there); everywhere the command may be 7,000 while the plan
leans. The robot's lean stop is 30° front to back and 25° sideways in a limit run (the app's 34° and 27°), 15° and 20° while it brakes otherwise (the app's
14° and 21°). Space, the lost link (it holds its place, 63 s, then motors off), a fallen robot's motors off, the wheel-speed stops and the battery stop are
as they were.

**The way back**: `67 01 08` is flight 12's robot without a write (set 8, tick for tick); with a write, 3.7.0 (the ledger has its sum).
