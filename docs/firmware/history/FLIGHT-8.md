# Flight 8: open firmware 3.1.1: the lab first, then speed, curves, circles and spins

**Flown on 2026-12-28: [the log](FLIGHT-8-LOG.md).**

One page, the new version only (the owner's order F20, 2026-12-28: "be bold; the robot decides, in flight"). Made in the sessions [F20](F20-LOG.md) and [F21](F21-LOG.md) (the simple laws, the landing); a bench session leads it (start
prompt at the end). **The evening is: write and fly.** No Space test and no other ritual, no value told by hand, no video, no tape. The tension wheel stays on the belt.

One sentence approves the day, the write of 3.1.1 and every run below. It is typed once to the session and once in the app (it holds until midnight):

> I approve the flight day for <date>

**3.1.1**: the sum that counts is in the [ledger](../../development/LEDGER.md); `fill_and_build.py` gives it. The way back is 3.0.0, which is on the robot.

## The runs, easy to wild

"Fly the day" flies them one after the other and says what comes; the owner stands the robot up at the start of each and lets go. Each ends with "come home". **A run that
breaks off is not flown again and does not end the day**: the next one starts when he stands the robot up. Simulated: 32 robots on the model's tight belt, **only to see that each
thing works at all**; the model was wrong about flight 7's shake, so no number here was polished and none is a promise.

| # | Run | What it is, and what it answers | Simulated: whole of 32, fell | Floor, the middle run (cm ahead, to the left); runs of 32 beyond the landing |
|---|---|---|---|---|
| 1 | **The lab: which hold** | 4 minutes on the spot: seven ways of holding the standing wheel, each twice, mixed; the app says **"Set 0" to "Set 6"** as each begins; in each it stands 4 s, makes a quarter turn and drives 21 cm (out in one, back in the next); it scores its own shake, sway and rolling, **keeps the best** and says which. *Is it smooth, and with which hold?* | 32, 0; 222 s | 3, 24; 1 |
| 2 | **The sprint** | four legs of 156 cm, out and back with half turns, at up to 0.5 m/s. *How fast is it really?* | 31, 0; 0.43 m/s (9 in 10 below 0.46) | 159, 8; 4 |
| 3 | **Curves** | a quarter curve to the left in a drive, no stop before it: circles of 45, 30 and 15 cm at the dash's 0.33 m/s | 32, 0; lean 2.3° | 79, 83; 3 |
| 4 | **Fast curves** | 30 and 15 cm at the sprint's speed (45 cm needs more than 1.0 m to the left there) | 31, 1; lean 4.1° | 80, 81; 5 |
| 5 | **Circles, tighter and tighter** | a full circle of 45, 30, 20, 15 and 12 cm at the sprint's speed, home after each; **the firmware takes a tighter one only after the one before held** | 26, 3; 172 s; down to 12 cm in 6 robots, 15 in 5, 20 in 2, 30 in 1, 45 in 12 | 123, 80 (16 to the right); 5 |
| 6 | **Fast turns on the spot** | six full turns, left and right, at up to 260 °/s (flight 7: 140) | 32, 0; a turn is there after 3.6 s | 2, 1; 0 |
| 7 | **The slalom** | half a quarter left, a quarter right, a quarter left, half a quarter right in one drive, circles of 30 cm, at the dash's speed | 31, 1 | 198, 33; 3 |
| 8 | **The fast eight** | first 31 cm to the left, away from the wall; then a circle to the left and one to the right, 30 cm, in one drive at the sprint's speed | 29, 2; lean 3.9° | 132, 82 (24 to the right); 6 |
| 9 | **Ten spins in a tiny circle** | a full turn to the right on the spot to wind the wheels up, then one arc of ten circles of 15 cm to the left at the sprint's speed: **as many as its wheels pay for** | 26, 4; lean 9.0°, 2.3 s a turn; **1.2 turns in the middle run, 2.8 in the best tenth** | 90, 46; 0 |
| 10 | **The lab: pushes and random orders** | with the hold run 1 kept: twelve small known pushes on the three axes, then six times 5 s of random small orders (lean, speed, turn) and 5 s of calm. *Data for the next model* | 32, 0; 105 s; lean 1.3° | 4, 2 (11 behind); 0 |

## After the ten (the owner's additions of the day, 2026-12-28; the sentence covers them)

- **After run 1 the session asks him which set looked best**, and writes it down beside the one the lab kept. If he names another one, the other runs would be flown with his,
  **if the app could do that without new code: it cannot** (it holds only the set a lab kept). So the runs fly with the lab's, and his is written down for the next session.
- **After run 10 the lab, run 1, once more, if the battery reads more than 23.6 V at rest**: does the same set win again? The runs after it are told what this second lab kept.
- **Then the wild ones again, round after round: the circles, the fast eight, the ten spins, the sprint**, until the battery no longer arms (below 23.1 V) or he says stop.
- **A run that ends early or falls is only data**: the next one follows. **A run that broke off twice is left out** of the later rounds.

The ten are about 20 minutes on its wheels; the rest is as long as the battery lasts. The app does all of it by itself ("Fly the day", once).

**The floor.** The landing (3.65 by 1.3 m) is enough. Start each run at the same place: **at one end, near the right-hand wall, facing along the landing: 3.3 m clear ahead, 1.0 m
to the left**, a hand's width more than the robot needs behind it. Every curve goes to the left first. The middle simulated run of each fits; 27 of 320 went beyond that floor
somewhere. **A wall at the sprint's speed (runs 2, 4, 5, 8 and 9) throws it down**: 9 of 10 simulated robots ended there with the motors off (reason 5: the drive wheel too fast);
at the dash's speed (runs 3 and 7) all 10 felt the wall and stood. Either ends that run, not the day.

## The seven sets of run 1

| Set | How it holds the standing wheel |
|---|---|
| 0 | the quiet stand, firm in a turn (what it has after switch-on) |
| 1 | the same with **the hum**: ±400 PWM to and fro, 100 times a second; it may be heard |
| 2 | 2.9.4 throughout (flight 6) |
| 3 | 3.0.0 as flown (flight 7) |
| 4 | half as firm as 3.0.0 |
| 5 | **simple**: the law's push and a little more the same way, nothing that grows or kicks |
| 6 | simple with the hum |

They come as 0, 3, 5, 1, 4, 6, 2 and then backwards. **Which number looked best is the owner's to say after the run**; the robot keeps the one its own score found.

## What he will see differently

- **It should stand as quietly as on flight 6.** Flight 7's shake was the firm hold on the place hopping the wheel 2 mm to and fro, 3.5 times a second; it has that hold only
  inside a turn, where it gave 46 clean quarter turns of 47. Run 1 tries seven such holds on the robot itself and keeps the best; the runs after it are told which.
- **No stop before a turn.** In runs 3 to 5 and 7 to 9 it leans into the curve like a rider, up to 11°, and the curve catches the lean; the reaction wheels only begin and end it.
  **The app's stop for the lean is at 14° in these runs and in the lab** (8° otherwise); the robot's own at 15° stays.
- **An arc waits until the wheel is fast enough**, at most as far as the drive was ordered: then it goes round at the speed it has, or the drive just ends. A robot that is slower
  than the model makes wider, slower curves and fewer circles; it does not roll on.
- **Faster**: 0.5 m/s is planned in the sprint; the drive wheel's stops are at 52 counts a tick for half a second and 70 for 50 ms (38 and 55).
- **In the lab it pushes itself**: small jolts and small leans, to and fro, that nobody ordered. That is the run.

## What is a gamble

- **Whether the quiet stand is quiet on the robot**: the model said 1.1 seconds in 100 would shake where 5 flew. That is why the lab decides, not the simulation.
- **0.5 m/s**: at that speed about a third of the drive motor is left for the balance. If run 2 falls forward or is stopped by its wheel's speed, the curves at the dash's speed
  (runs 3 and 7) are the ones to believe.
- **Circles below 30 cm**: nobody has shown them on such a robot. The tyre gives only (v / 0.57 m/s)² of the turn by itself, the reaction wheels pay the rest, so on the robot
  ten spins may be one or two circles, then it goes straight on and comes home. Falls in simulation: 1 run in 10 in runs 5, 8 and 9 (the owner allows that there).
- **The tilt in a curve** is mended in the filter (v × the turn rate / g, by the chief of staff's advice) and proven in simulation only.

**The flight has made its point** if it stands as smoothly as on flight 6 (his to say; the lab's note 19 says which hold did it), if the sprint is seen to be faster, and if one
curve is driven without a stop. Everything beyond that is data: the black boxes of runs 1, 5 and 10 are what the next session needs most.

## The start prompt (Opus, bench mode: `.\bench.ps1`, a new conversation)

> Flight 8, bench mode. At most 20 minutes of preparation, then the owner. Read .claude/CLAUDE.md, docs/development/LEDGER.md and docs/firmware/history/FLIGHT-8.md. Build the app
> (`.\scripts\build.ps1 -Test`) and rehearse the day once on the screen, nobody at the keys: `BalanceControl.exe --screenshots <folder> --shot flight-light` (its lab takes a tenth
> of its time); read its `...-words.txt`: ten runs, each said aloud, each at home. `python firmware/scripts/fill_and_build.py` gives 3.1.1 with the sum in the ledger; set the write
> tool to that sum and try it on the simulated chip. No quick suite (F21 ran it), no Space test, nothing told on page 6, no calibration at a wall, no video, no tape. Then, with the
> owner at the robot, he types "I approve the flight day for <date>" to you and in the app: that is the write of 3.1.1 and the runs of FLIGHT-8.md. Write, read back, wait for
> "confirmed", plug out. In the app: the open firmware's setting, supervised verification, the start by itself, the flight patterns and the fast data on; one click on "Fly the
> day". Tell him once: the start (at one end of the landing, near the right-hand wall, 3.3 m ahead, 1.0 m to the left), that it leans into curves on purpose, and that the first run is
> 4 minutes on the spot in which the app says "Set 0" to "Set 6", so that he can say which looked best. After run 1 ask only that, and write it down; ask nothing else between runs; a run that breaks off is not flown again. Afterwards: the black boxes, the export, `python firmware/scripts/flight_report.py` and
> `python docs/research/data-pack/scripts/jagged.py` (the shake beside flights 6 and 7), from the journal which hold the lab kept (note 19; beside it the owner's own choice) and the tightest circle it took (note
> 22), the log `docs/firmware/history/FLIGHT-8-LOG.md`, the ledger, commit, push with `.\scripts\push.ps1`.
