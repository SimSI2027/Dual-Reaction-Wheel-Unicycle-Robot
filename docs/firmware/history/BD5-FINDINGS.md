# Bench day 5: findings for the tuning session

2026-12-20, open firmware 2.0.0 on the robot, the owner alone at it. Log: [BD5-LOG](BD5-LOG.md). Data: data pack `incoming/2026-12-20-d` to `-i`
(200 Hz over USB, and the app's own recordings); 1.0.0 for comparison: `incoming/2026-12-20-a` to `-c` (bench day 3, Bluetooth only).
The comparison table: `build/bench-day-5/comparison.md` (made by `compare_firmware.py`), summed up below.

## What 2.0.0 did

- **It stands**: 3, 10, 30, 60 and 120 s to their time limits, with the motors off within 16 ms of every stop, the longest control step 1.32 ms of 2.0, no watchdog, no late sensor.
- **It gives up easily at the start**: of 18 starts (each counted once, 200 Hz), 7 reached their time limit or stood over 5 s (one of them, run 8, then fell at 7 s);
  the other 11 ended within 5 s: by the app's "Bench day" limits (5), the firmware's held-start rule (3), its lean stop as it fell (2), or the app's wheel stop as it fell (1).
- **No turn was made**: the app sends a turn only while both reaction wheels are below 40; in runs 9 to 11 they never were before the run ended.
- **Battery**: every run that started at 24.33 V or more stood until a limit ended it, but one held start; every run from 24.17 V down (six, all late in the day) failed within 7 s.
  About 1 % of voltage, after an hour of runs: a correlation, perhaps warm motors as much as volts. To be retested after charging (see the log).

## 1.0.0 against 2.0.0, standing (compare_firmware.py, read at 5 readings a second)

| | 1.0.0 (3 runs of 30 s) | 2.0.0 (30, 60 and 120 s) | Difference |
|---|---|---|---|
| Wheel peak | 29 (28 to 30) | 40 (33 to 61) | +38 % |
| Rocking sideways, RMS | 0.15° | 0.27° | +80 % |
| Rocking front to back, RMS | 0.27° | 0.56° | +104 % |
| Starts that worked | 3 of 3 | 7 of 17 | −59 points |

Not like for like: 1.0.0 ran without a cable, 2.0.0 with one on the mat; 2.0.0's long runs give its rocking more time to wander; five of its failed starts were the app's
"Bench day" limits, which 1.0.0's runs never met. The direction is clear all the same: 2.0.0 stands, but looser, and it starts worse.

## What makes the reaction wheels build up

Four ways, each seen in the 200 Hz recordings. "A−B" is the share that holds the body sideways, "A+B" the share that turns it.

1. **A sideways lean off the firmware's zero.** Run 9 (i-01): the body sat at 2.0 to 2.5° sideways, 0.5 to 1° below the 3.00° the firmware balances about. Holding a lean
   takes a steady torque, so the wheels ran apart at about 25 a second and reached 70 at 3.0 s. The slow trim is far too slow for the first seconds.
2. **A sideways sway that grows.** Run 9b (i-02): roll 1.9 → 5.4 → 2.1 → 3.8° about every 2.4 s, the wheels swinging +40 → −63 → +70. The runs that stood had the
   same sway small: roll's standard deviation from 0.6 to 4 s after GO was 0.14 to 0.62° in the stands and 0.69 to 2.54° in the falls (mean roll alike, 2.5 to 3.2°).
3. **The heading hold's kicks.** Runs 4 and 5 (f-00 to g-00): the heading drifts 5 to 9° and the hold pulls it back in one kick on the wheel sum (A+B −34 at 5 s and −53 at 10 s in run 5),
   which lands on one wheel on top of its sideways share. Run 5 stood 10.4 s until wheel B passed 60 with A at 3.
4. **The start.** Runs 4 try 4, 10b and 11: GO right on the balance point, then roll swings 1° in the first second, one wheel runs ahead of the other while the heading drifts up to 10°,
   and a wheel reaches 60 within 2 s: 2.0.0 takes that for hands still on it (SF-14) and stops.

**At 70 the firmware stops asking for speed** (its control law, S7), and then the body has nothing left to push with. The motors were not the limit: at the falls the motor command
was at most about 1840 of 3500, and at wheel speeds of 65 and above at most about 1500.

## Heading drift

- Always the same way today: −21° in 52 s (run 6), −35° in 100 s (run 7), about −0.35° a second, slower later in a run. Steady and one way: a turning push from the floor
  or the drive wheel, or a gyro bias left in the heading.
- The hold answers late and hard: it lets the heading go 5 to 10°, then kicks. Each kick adds momentum to the wheel pair that has nowhere to go; holding a heading against a steady push
  makes the wheel sum grow without end.
- The drive (run 8): during 0.8 s forward the heading swung 17° in 0.6 s, and the robot fell sideways. The drive wheel itself hardly moved (speed at most 7).

## Turns

None today: the app waits for both wheels below 40 and the runs that reached their turn time never got there. From bench day 4 (1.0.0's runs and simulation): a 15° turn
takes about 2.4 s, a 90° turn needs wheels of 54 in the middle and 63 at worst. With 2.0.0's present start, a turn needs a calm robot first; the turn data is still owed.

## The top five tuning changes, with their evidence

1. **Let the heading go, softly.** A heading hold with a dead band and a slow, rate-limited return, and a term that bleeds the wheel sum (A+B) back to zero, accepting a slow turn.
   Evidence: the kicks of runs 4 and 5 and the drift of runs 6 and 7; a steady push cannot be held by the wheels alone.
2. **The balance share first when a wheel nears its ceiling.** When one wheel approaches the limit, take the heading share off it before the sideways share; and with the motors at
   about half their command at 70, look again at the ceiling of 70 and SF-3's 60 for 1 s. Evidence: runs 5, 8 to 10 ended with one wheel at 60 to 77 and the motor command under 1840 of 3500.
3. **Start from the day's balance point, and trim faster in the first seconds.** 0.5 to 1° sideways costs about 25 a second of wheel speed (run 9). The holds of the day said 2.8 / 0.5,
   the firmware balanced about 3.00 / 1.00. Its commands `22` and `24` (zero by value, estimate to zero) exist for this; the app may not send them yet (needs the owner's approval).
4. **More damping sideways.** The 2.4 s sway that grows (run 9b) wants more wheel-speed or roll-rate feedback in the sideways loop, so that a release disturbance dies instead of
   building. Evidence: early sway 0.69 to 2.54° in every fall, 0.14 to 0.62° in every stand.
5. **A held-start rule that tells hands from a hard start.** 60 within the first 2 s stopped three free starts (hands off, GO on the point). Look at the body's answer (roll moving)
   rather than wheel speed alone, or raise the speed. Evidence: f-01, i-04, i-05; the rule's own records (SF-14) were from 1.0.0's held starts at 92 to 101.

Also for the app: a turn could be allowed above 40 when the wheels are falling, or the robot's own calm be waited for longer; and "Bench day" 50 after 3 s still stopped good starts.
