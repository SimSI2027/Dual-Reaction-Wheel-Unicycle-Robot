# Flight 9: open firmware 3.3.0: both algorithms on one short day, then fast

**Flown on 2026-12-29: [the log](FLIGHT-9-LOG.md).** The owner's order F24 (2026-12-29), made in [F24](F24-LOG.md); the algorithm itself: [ALGORITHM.md](../../ALGORITHM.md). One page, the new version only; the evening is: write and fly. No Space test, no
ritual, no video, no tape, nothing told by hand. The tension wheel stays. One sentence approves the day, the write of 3.3.0 and every run below; typed once to the session and once in the app:

> I approve the flight day for <date>

**3.3.0**: the sum that counts is in the [ledger](../../development/LEDGER.md). The way back is 3.1.1, which is on the robot. **After switch-on 3.3.0 is the old law** (set 1, as 3.1.2). Set 2 is the algorithm of 3.2.0,
set 4 is new: the same algorithm, but it always answers. Each run chooses its set by itself.

## The runs

"Fly the day" flies them one after the other, about 15 minutes in the air. Before each the app says its name and **where to start**, aloud and on the screen, and waits until he stands the robot up. Carry it lying or well tipped:
held upright it starts. **Middle** = the middle of the landing's width, **back right** = near the right-hand wall; both at one end, facing along the landing, **half a metre in front of the wall behind, one metre for the hard stops**: they roll back past their start.

SIMULATED, set 4 (run 2: set 2): 24 robots 20 % off, on the model with play. Score: orders done right out of 100. Fast: seconds above 0.3 m/s of the run's length. Floor: cm ahead, behind, left, right, 9 runs in 10.

| # | Run | Start | What it answers | Score | Fast | Lean, side / front | Floor |
|---|---|---|---|---|---|---|---|
| 1 | **The lab, the pairs** (4 to 5 min) | middle | which law stands, turns and drives better: the old one, 3.2.0's algorithm or the new set: new, old, old, new, eight pairs. The robot keeps the winner and says how sure it is | – | – | – | 3, 0, 25, 7 |
| 2 | **Orders, the first algorithm** (set 2) | back right, a hand from the wall | the same fourteen orders for both, some in the middle of another: how many are done right? | 73 | 2 of 80 | 2.6 / 4.1 | 165, 10, 54, 5 |
| 3 | **Orders, the one that answers** (set 4) | the same | the difference to run 2 is this day's first result | 95 | 2 of 80 | 2.3 / 6.0 | 181, 12, 65, 5 |
| 4 | **To and fro**: six times 1.46 m each way, two pushes a leg | middle | the drive at 0.5 m/s, forward and back, and what a known push does to it there | 99 | 28 of 102 | 0.7 / 5.4 | 150, 9, 8, 38 |
| 5 | **Hard stops**: full speed, longer each time, then back at once | middle, one metre in | how fast can it turn round? A push on the way back | 67 | 18 of 133 | 0.5 / 6.0 | 142, 78, 3, 3 |
| 6 | **The slalom at speed**, three times, back in one go | back right, a foot from the wall | left, right, left, right at 0.5 m/s, pushes in it | 70 | 31 of 104 | 3.7 / 5.9 | 262, 15, 39, 21 |
| 7 | **Curves at speed**: 20, 20, 15, 15 cm | back right, a hand from the wall | the lean in a tight curve, a push in each | 93 | 8 of 115 | 3.1 / 5.5 | 68, 8, 96, 6 |
| 8 | **The eight at speed**, three times | back right, a foot from the wall | the most lean of the day: 7° sideways at 0.4 m/s | 79 | 13 of 124 | 6.9 / 5.3 | 96, 37, 89, 19 |

After the eight the fast ones go round (4, 6, 8, 5, 7) until the battery no longer arms (23.1 V): that is where most of the day's seconds come from. A run that breaks off is not flown again and does not end the day.

**Where the time goes, plainly**: in runs 4 to 8 the robot is above 0.3 m/s in 98 of 578 simulated seconds, 17 in 100; in to and fro and the slalom in 3 of 10. More does not fit: at 0.5 m/s the landing is over after 6 s, and between two moves the
robot stops, turns or drives back. The rest of the time is starting, stopping, curves and the way home.
**Falls are allowed here** (new tricks: up to 10 in 100). SIMULATED: on the three faces of the fitted model 4 falls in 864 runs of the day; on the model before F23, the pessimist's, 53 in 576 (set 2 in the same runs: 50).

**How a run ends**: at home it stands for 6 s. The PC beeps at 5, 4, 3, 2 and 1 s, each beep longer than the last, then the long high tone: the motors go off and it falls. A low double buzz instead means that something stopped the
run early. "Play end beeps" in Settings plays all of it: listen from where you will stand. (Until now a run's last stand was 1 to 3 s, so most beeps never came. The seconds in the table are without the longer stand, 3 to 6 s a run.)

## The owner's additions (2026-12-29, before the sentence, which covers them)

- **After run 3 one question, once**: "Which was better, run 2 or run 3?" If set 4 falls or is handed back to the old law in two runs, or he prefers set 2, the fast runs are flown with set 2, **if the app can do that without new code**. It cannot: runs 4 to 8 name
  set 4 themselves (`Begin9`, `TestPattern.cs`), and there is no setting for it. So it is only written down, and the fast runs stay with set 4.
- **A run that ends early or falls is only data**: the next one follows. The same run failing twice is left out of the later rounds (built in since flight 8).
- **The fast runs go round until the app no longer arms** (23.1 V) or he says stop.
- **The 15° stop stays as it is**: his decision. Fast data is on, and nothing heavy runs on the PC while it flies.
- **After the flying one question**: "What was exciting, what was boring, what looked bad?"

## The score

After each run but the lab the app says "Score 95 of 100" and the screen says what was wrong. An order is done right if the robot moves the way it was told within 1.0 s (0.08 m/s, or 3° of turn), ends within 6 cm or 6° of what was
asked, and does not fall. An order that the next one cut off is judged by its start. **What is expected to be wrong**: in hard stops the way back begins after 1.0 to 1.2 s in half the cases, because the robot first has to stop (that is
physics: ALGORITHM.md, chapter 6); in the slalom and the eight single arcs end 6 to 13° over or short.

## What is recorded for the next fit

- **The black box, every tick**: angles, **the three gyro rates, the accelerations asked of both reaction wheels**, all wheel speeds and commands; 24 bytes a tick. Its slots go first to **drives that pass 0.3 m/s, arcs, hard stops and pushes**
  (1.15 s each); the end of the run has 1.6 s. The app fetches it after each run, about a minute.
- **The pushes are known**: 700 PWM on the drive or 500 and 400 units/s² on the reaction wheels, 60 to 100 ms, six kinds in turn over the day; the app's log has which one and when.
- **What the day should settle**: is the robot the model with play, or the one before? How fast does the drive answer at 0.5 m/s? How much lean does a curve at 0.4 m/s really need? What does a degree of turn cost at speed?

## What is a gamble

- **Neither algorithm has flown.** Set 4 is the bolder one: it starts hard from the first order (6° of lean front to back) and nothing waits for calm wheels. It goes rougher while it drives (the body tips at 12 °/s for the first algorithm's 5), by design.
- **The guard is wider in set 4**: a shove no longer hands the robot to the old law, only swinging to and fro does. If the robot shakes, the screen says "the old law took it back"; three times and it keeps it for the run.
- **The app's lean limits stay**: 8° in runs 2 to 5, 14° where there are arcs. If hard stops end a run at 8° again and again, that is a result, not a fault.
- **Grabbed or lifted, the motors go off later than under the old law** (simulated: up to 3.8 s for 2.5 s). Lay it down or switch it off; do not hold it.
- **Left out of this day**: the weight, the tuning of the winner's numbers, and flight 9's earlier runs. They are still in the app's list, below the day.

## The start prompt (Opus, bench mode, a new conversation)

> Flight 9, bench mode. At most 20 minutes of preparation, then the owner. Read .claude/CLAUDE.md, docs/development/LEDGER.md and docs/firmware/history/FLIGHT-9.md. Build the app (`.\scripts\build.ps1 -Test`) and rehearse the day once on
> the screen, nobody at the keys: `BalanceControl.exe --screenshots <folder> --shot flight-light`; read its `...-words.txt`: eight runs, each with its starting place, the lab first, a score after each other run. `python firmware/scripts/fill_and_build.py`
> gives 3.3.0 with the sum in the ledger; set the write tool to that sum and try it on the simulated chip. No quick suite (F24 ran it), no Space test, no video, no tape. Then he types "I approve the flight day for <date>" to you and in the app.
> Write, read back, wait for "confirmed", plug out. In the app: the open firmware's setting, supervised verification, the start by itself, the flight patterns and the fast data on; one click on "Fly the day". Tell him once: the app says where each
> run starts, half a metre in front of the wall behind, one metre for the hard stops; the first run is the lab and takes four minutes; from the fourth run on it is fast. Ask nothing between runs. To end the day early: "End the flight", which also disarms; in doubt the emergency stop
> first. Afterwards: the black boxes, the export, `flight_report.py`, the score of each run beside the table above, set 2 beside set 4 (runs 2 and 3), the lab's pairs (notes 26, 27, 19), every "took back" (note 25); then
> `python scripts/verify_algorithm.py` and `python algorithm/fit.py` with the new recordings in the data pack: does the model predict this flight at speed? The log `docs/firmware/history/FLIGHT-9-LOG.md`, the ledger, commit, push.
