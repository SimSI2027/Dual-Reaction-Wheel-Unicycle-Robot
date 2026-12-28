# Flight 8: open firmware 3.1.0: the lab first, then speed, curves, circles and spins

One page, the new version only (the owner's order F20, 2026-12-28: "be bold; the robot decides, in flight"). Made in session [F20](F20-LOG.md); a bench session leads it (start
prompt at the end). **The evening is: write and fly.** No Space test and no other ritual, no value told by hand, no video, no tape. The tension wheel stays on the belt.

One sentence approves the day, the write of 3.1.0 and every run below. It is typed once to the session and once in the app (it holds until midnight):

> I approve the flight day for <date>

**3.1.0**: the sum that counts is in the [ledger](../development/LEDGER.md); `fill_and_build.py` gives it. The way back is 3.0.0, which is on the robot.

## The runs, easy to wild

"Fly the day" flies them one after the other and says what comes; the owner stands the robot up at the start of each and lets go. Each ends with "come home". **A run that
breaks off is not flown again and does not end the day**: the next one starts when he stands the robot up. Simulated: 32 robots on the model's tight belt, **only to see that each
thing works at all**; the model was wrong about flight 7's shake, so no number here was polished and none is a promise.

| # | Run | What it is, and what it answers | Simulated: whole of 32, fell | Floor it used (cm ahead, to the left) |
|---|---|---|---|---|
| 1 | **The lab: which hold** | 3.5 minutes on the spot: six ways of holding the standing wheel, each twice, mixed; in each it stands 4 s, makes a quarter turn and drives 21 cm (out in one, back in the next); it scores its own shake, sway and rolling, **keeps the best** and says which. *Is it smooth again, and with which hold?* | 32, 0; 182 s | 5, 25 |
| 2 | **The lab: pushes and random orders** | with the hold run 1 kept: twelve small known pushes on the three axes, then six times 5 s of random small orders (lean, speed, turn) and 5 s of calm. *Data for the next model* | 32, 0; 105 s; lean 1.3° | 5, 5 (10 behind) |
| 3 | **The sprint** | four legs of 156 cm, out and back with half turns, at up to 0.5 m/s. *How fast is it really?* | 31, 0; 0.43 m/s (9 in 10 below 0.46) | 160, 10 |
| 4 | **Curves** | a quarter curve to the left in a drive, no stop before it: circles of 60, 30 and 15 cm at the dash's 0.33 m/s | 31, 32, 32; 0; radius 52, 30, 20 cm; lean 1.3 to 2.8° | 100, 90 |
| 5 | **Fast curves** | the same at the sprint's speed | 32, 31, 31; fell 0, 1, 1; radius 50, 29, 21 cm; lean 2.7, 3.8, 5.0° | 110, 105 |
| 6 | **The slalom** | left, right, left, right in one drive, circles of 30 cm, at the dash's speed | 31, 0 | 220, 40 |
| 7 | **Circles, tighter and tighter** | a full circle of 60, 45, 30, 20, 15 and 12 cm at the sprint's speed, home after each; **the firmware takes a tighter one only after the one before held** | 25, 3; 224 s; down to 12 cm in 9 robots, 15 in 2, 20 in 2, 30 in 2, 45 in 1, 60 in 5 | 135, 95 (40 to the right) |
| 8 | **The fast eight** | a circle to the left and one to the right, 30 cm, in one drive at the sprint's speed | 29, 2; lean 4.2° | 130, 60 (50 to the right) |
| 9 | **Fast turns on the spot** | six full turns, left and right, at up to 260 °/s (flight 7: 140) | 32, 0; a turn is there after 3.8 s | 2, 2 |
| 10 | **Ten spins in a tiny circle** | a full turn to the right on the spot to wind the wheels up, then one arc of ten circles of 15 cm to the left at the sprint's speed: **as many as its wheels pay for** | 26, 4; radius 16 cm, lean 9.0°, 2.3 s a turn; **1.2 turns in the middle run, 2.8 in the best tenth** | 90, 50 |

After the ten, if the battery is above 23.8 V: the eight, the spins and the sprint once more. About 20 minutes on its wheels.

**The floor.** Start each run at the same place, facing along the longest free way, **with 2.5 m clear ahead, 1.5 m to the left, half a metre to the right and behind**. Every
curve goes to the left first. One run in ten used more in simulation (the slalom up to 3.7 m ahead, circles 2 m to the left). On the landing (3.65 by 1.3 m) that means: at one
end, near the right-hand wall; the curves and circles of 60 and 45 cm then end near the left wall, and a touch there ends that run, not the day.

## What he will see differently

- **It should stand as quietly as on flight 6.** Flight 7's shake was the firm hold on the place hopping the wheel 2 mm to and fro, 3.5 times a second; 3.1.0 has that hold only
  inside a turn, where it gave 46 clean quarter turns of 47. Run 1 tries six such holds on the robot itself and keeps the best; the runs after it are told which.
- **No stop before a turn.** In runs 4 to 8 and 10 it leans into the curve like a rider, up to 11°, and the curve catches the lean; the reaction wheels only begin and end it.
  **The app's stop for the lean is at 14° in these runs and in the lab** (8° otherwise); the robot's own at 15° stays.
- **An arc waits until the wheel is fast enough**, at most as far as the drive was ordered: then it goes round at the speed it has, or the drive just ends. A robot that is slower
  than the model makes wider, slower curves and fewer circles; it does not roll on.
- **Faster**: 0.5 m/s is planned in the sprint; the drive wheel's stops are at 52 counts a tick for half a second and 70 for 50 ms (38 and 55).
- **In the lab it pushes itself**: small jolts and small leans, to and fro, that nobody ordered. That is the run.

## What is a gamble

- **Whether the quiet stand is quiet on the robot**: the model said 1.1 seconds in 100 would shake where 5 flew. That is why the lab decides, not the simulation.
- **0.5 m/s**: at that speed about a third of the drive motor is left for the balance. If run 3 falls forward or is stopped by its wheel's speed, the curves at the dash's speed
  (runs 4 and 6) are the ones to believe.
- **Circles below 30 cm**: nobody has shown them on such a robot. The tyre gives only (v / 0.57 m/s)² of the turn by itself, the reaction wheels pay the rest, so on the robot
  ten spins may be one or two circles, then it goes straight on and comes home. Falls in simulation: 1 run in 10 in runs 7, 8 and 10 (the owner allows that there).
- **The tilt in a curve** is mended in the filter (v × the turn rate / g, by the chief of staff's advice) and proven in simulation only.

**The flight has made its point** if it stands as smoothly as on flight 6 (his to say; the lab's note 19 says which hold did it), if the sprint is seen to be faster, and if one
curve is driven without a stop. Everything beyond that is data: the black boxes of runs 1, 2 and 7 are what the next session needs most.

## The start prompt (Opus, bench mode: `.\bench.ps1`, a new conversation)

> Flight 8, bench mode. At most 20 minutes of preparation, then the owner. Read .claude/CLAUDE.md, docs/development/LEDGER.md and docs/firmware/FLIGHT-8.md. Build the app
> (`.\scripts\build.ps1 -Test`) and rehearse the day once on the screen, nobody at the keys: `BalanceControl.exe --screenshots <folder> --shot flight-light` (its lab takes a tenth
> of its time); read its `...-words.txt`: ten runs, each said aloud, each at home. `python firmware/scripts/fill_and_build.py` gives 3.1.0 with the sum in the ledger; set the write
> tool to that sum and try it on the simulated chip. No quick suite (F20 ran it), no Space test, nothing told on page 6, no calibration at a wall, no video, no tape. Then, with the
> owner at the robot, he types "I approve the flight day for <date>" to you and in the app: that is the write of 3.1.0 and the runs of FLIGHT-8.md. Write, read back, wait for
> "confirmed", plug out. In the app: the open firmware's setting, supervised verification, the start by itself, the flight patterns and the fast data on; one click on "Fly the
> day". Tell him once: the floor (2.5 m ahead, 1.5 m to the left), that it leans into curves on purpose, and that the first run is 3.5 minutes on the spot in which it jolts
> itself. Ask nothing between runs; a run that breaks off is not flown again. Afterwards: the black boxes, the export, `python firmware/scripts/flight_report.py` and
> `python docs/research/data-pack/scripts/jagged.py` (the shake beside flights 6 and 7), from the journal which hold the lab kept (note 19) and the tightest circle it took (note
> 22), the log `docs/firmware/history/FLIGHT-8-LOG.md`, the ledger, commit, push with `.\scripts\push.ps1`.
