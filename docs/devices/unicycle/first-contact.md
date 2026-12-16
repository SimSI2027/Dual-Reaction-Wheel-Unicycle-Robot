# Unicycle: first contact and first start

> **Part 1 was run on 2026-12-12.** The module accepted the frames, but step A of part 2 (key 3) failed: no 3
> on the screen. U3 found why: **step A cannot work on this robot**, where key 3 switches the heading mode.
> `stm32bc uni check` (key 8, read in the status line) replaces it and **passed**. Part 2 is replaced by
> [first-start-plan.md](first-start-plan.md) (2026-12-13).
> Kept as a record; the steps are no longer needed.

Part 1 needs the owner at the robot. Part 2 is a **draft: nothing in it is
approved**, and the tool cannot do it.

## Part 1: first contact (about 5 minutes)

Robot lying down, as in the first listen, nothing near the two reaction wheels, owner's hand on the power
switch, USB unplugged. Balancing stays off; no start and no motion.

| # | Owner | PC | Pass |
|---|---|---|---|
| 1 | Switch on, hands away, leave it still for 15 s | - | screen on; row 6 ends in **0** (not balancing); red LED flashes slowly |
| 2 | Watch the wheels | `stm32bc uni monitor <address> --seconds 10` | 40 or more lines, wheels 0, gains 700 3 33 5 25, "off", at least 23 V |
| 3 | Watch the wheels and the lights | `stm32bc uni send <address> stop` | exit 0: write accepted, no watchdog trip |
| 4 | Say what moved or blinked | - | nothing moved; row 6 still ends in 0 |
| 5 | Watch again | `stm32bc uni send <address> neutral` | as step 3 |
| 6 | Say what moved or blinked | `stm32bc uni monitor <address> --seconds 10` | as step 2 |
| 7 | Is the drive wheel's axle along the floor or pointing up? | - | answer noted ([why](findings.md)) |
| 8 | Switch off | - | - |

Rules:

- **Anything moves, at any time: switch off at once.** Do not hold or catch it. Nothing more is sent.
- Watchdog trip (exit 3): switch off, read the log, stop for the day.
- Refused (exit 2): nothing was sent. Fix the stated reason; one more try is fine.
- Step 2 fails: do not continue to step 3. Different gains or a missing line mean a different
  state from the one studied.
- Each frame is sent once. No repeats "to be sure".

**What a pass proves.** The PC can write to the robot's command channel, and the robot carries on
normally. It does **not** prove that the firmware understood the frames: by the source, both change
nothing while balancing is off, and no LED reacts. So report it as "ACCESS GAINED (Bluetooth link)"
and say that the stop key itself is still unproven.

## Part 2 (draft): first supervised start

### Step A: prove the stop key, motors off

By the source, key 3 does nothing except leave a **3** on row 6 of the screen, after the volts. Key 2
then turns it back to **0**. Seeing 3, then 0, proves that the firmware reads our frames and the stop
key, with no motor involved. Needs the owner's approval for one new frame: `79 62 03 0A 0D`.

If the 3 does not appear, there is no working Bluetooth stop: no start.

### Step B: which angle is the sideways lean

Balancing off, `uni monitor` running. The answer from part 1 step 7 says what to expect. Confirm by
tilting the standing robot slowly about 10° left, then right, then forward, then back. One angle must
follow each direction. If A is not the sideways lean, stop: the analysis in
[findings.md](findings.md) does not fit this robot.

### Step C: measure the true balance point

Balancing off (row 6 ends in 0), fingers away from the user button. The vendor's method, done from
both sides so that friction cancels out:

1. Wait 15 s after switching on, until the angles stand still.
2. Hold the frame lightly near upright. Let it lean a little right, push it slowly left, and note the
   sideways angle at which it starts to fall left by itself. Repeat from left to right.
3. The middle of the two is one measurement. Take three. Do the same front to back.
4. Compare with the zeros on row 5 of the screen (3.0 and 1.0 on 2026-12-12).

| Measured minus row 5, sideways | Decision |
|---|---|
| up to 1° | go on |
| 1° to 2° | a start may work, with the reaction wheels turning steadily; owner decides |
| over 2°, or three measurements more than 1° apart | **no start**. At about 3-5° the reaction wheels run to full speed, and only a firmware change could fix that |

### Step D: stop chain, in this order

1. **Power switch.** Before the start, check that it can be reached without a hand passing a
   reaction wheel. If not, number 2 comes first.
2. **Let it fall.** Beyond 15° the firmware cuts the motors. Keep a long stick (a broom handle) ready to
   push it over from a distance. Never catch it.
3. **PC stop**, key 2: automatic, see step E. A backup only: the status line comes 5 times a second, and
   the reaction wheels may need less than a second to reach full speed.

After any of these, wait until both reaction wheels stand still, then switch off before touching the robot.
**Always power-cycle before the next start**: after a fast run the robot may have stored a wrong zero.

### Step E: the start itself

- Place: soft mat, 2 m clear all round, nobody else in the room, no loose clothing or hair, safety
  glasses. Battery at least 24 V.
- **By key 1 from the PC, not by the button.** The button checks nothing and puts a finger near the
  reaction wheels. The PC can check first: angles within 1° of row 5 for 1 s, wheels still, telemetry live,
  battery. Then it beeps, sends key 1, and the owner **lets go at once** and steps back. Holding on is
  what makes the reaction wheels run away.
- First run 3 s, then key 2 by itself; the robot falls onto the mat. Next runs 10 s and 30 s.
- The PC sends key 2 early if a reaction wheel reads above 60, if the lean passes 8°, or if the telemetry is
  older than 0.6 s. (Above 100 the robot starts to rewrite its own zero.)
- Good: A near the zero, both reaction wheels slow and changing direction. Bad: both climbing steadily in opposite
  directions (wrong zero or held), or in the same direction (heading integral).

### What must be whitelisted, one at a time

| Frame | For | When |
|---|---|---|
| key 3 `79 62 03 0A 0D` | step A | next, with approval |
| key 1 `79 62 01 0A 0D` | step E, only inside a new timed start command that owns the stop | after steps A to D pass, with its own approval |
| joystick directions | driving | not before it balances for 30 s several times |

Never: keys 4 to 7 and 9, `AA AF`, the slider, angles 360 to 509.
