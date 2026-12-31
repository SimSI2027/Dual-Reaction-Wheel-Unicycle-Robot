# Flight 7: open firmware 3.0.0: it learns by itself, holds its place in a turn, drives faster, and gives a show

**Flown on 2026-12-28: [the log](FLIGHT-7-LOG.md).**

One page, the new version only (the owner's order F19, 2026-12-28: "only forward"). Made in session [F19](F19-LOG.md); a bench session leads it (start prompt at the end).
**The morning is: write and fly.** No Space test and no other ritual, no calibration at a wall, no value told by hand, no video, no tape. The tension wheel stays on the belt.

One sentence approves the day, the write of 3.0.0 and every run below. It is typed once to the session and once in the app (it holds until midnight):

> I approve the flight day for <date>

**3.0.0**: the sum that counts is in the [ledger](../../development/LEDGER.md); `fill_and_build.py` gives it. The way back is 2.9.4, which is on the robot.

## The runs

"Fly the day" flies them one after the other; the owner stands the robot up at the start of each and lets go. Each ends at home.

| # | Run | What it is | Simulated, tight belt, 64 robots |
|---|---|---|---|
| 1 | **Ten spins left** | ten full turns one after the other; then it stands and waits for the arrow keys (below) | 154 s; 60 whole |
| 2 | **Ten spins right** | the same to the right | 153 s; 62 |
| 3 | **Out and back, faster** | six laps of 83 cm without rests, at 0.33 m/s (2.9.4: 0.29) | 225 s; 62 |
| 4 | **Turns the same way** | eight quarter turns left, eight right: flight 6's run, to compare | 76 s; 64 |
| 5 | **Show: the pirouette** | 52 cm out, a quarter turn back and a pirouette, the same the other way, a bow, round, back, home | 71 s; 63 |
| 6 | **Show: the eight** | a figure of eight of two squares of 26 cm | 96 s; 53 |
| 7 | **Show: the dance** | a step forward and back and a quarter turn, four times round; a pirouette and a bow | 92 s; 60 |

Then, by themselves and round after round, **the three shows again until the battery no longer arms (23.1 V) or he presses Space** (his order of the day; before it: twice more above 23.8 V).
Once "the eight" broke off, the later rounds go without it. A show chosen in the list and "Fly the day": it flies that one alone. A run that breaks off is not flown again. About 15 minutes on its wheels for the seven. **Start each run with a metre of floor clear ahead and half a metre to each side.**

**After ten spins: the arrow keys.** The robot stands and the app says "Ten turns. Left and right arrow until it faces as at the start, then the up arrow." Each press of the left or
right arrow turns it by 5°; nothing drives. When it faces as it did when the hands let go, press the **up arrow**: from what its gyro counted in the ten turns the app has the gyro's
scale for that side, keeps it for this robot and tells the robot after the run, with the motors off. With no key for 20 s it goes on, and nothing is told. Space stops, as ever.

## What he will see differently

- **Nothing is told it.** It begins believing a tight belt and learns the slack and the drive's friction as it runs (note 14 in the recording says what it believes).
- **A push at a wheel that does not move grows at once**, tick by tick, where 2.9.4 waited for its next kick: the falls of flight 6's first two runs. Gently: flight 6's data
  shows the wheel standing for half a second and more while the body is balanced against it, and a harder push there shook (simulated).
- **It holds its place in a turn**: the hold on the place is five times as firm while it stands, beyond 2 mm of it, so the small "c" should be smaller: simulated, the wheel's
  way in a half turn is 1.1 cm, 9 in 10 within 2.6, where 2.9.4 has 1.3 and 4.4 (flown 2 to 4). **Its price, simulated: quarter turns are a little less clean** (78 in 100 for
  85) and it rocks a little more as it stands. If he sees it rock where 2.9.4 stood still, that is this, and one number takes it out (the ledger, section 3).
- **It sets off sooner**: a drive waits more than a second 16 times in 100 (2.9.4: 22; flown 14 of 24), and six laps take 252 s for 260. Not yet "at once".
- **Faster**: the dash and the runs plan 0.33 m/s (0.29). The drive wheel's stops are at 38 counts a tick for half a second and 55 for 50 ms (25 and 40).
  **A wall is no kinder than before**: simulated, the wall run is whole 82 times in 128 (2.9.4: 30 in 64). No run of the day drives at a wall on purpose.
- **A wheel that sticks for a moment is no longer taken for a wall**: simulated, that was where most runs with drives fell (51 of 512; now 8). **"The eight" still falls so in 1 run
  of 6**, by the firmware's second rule for a wall; if it does on the robot, fly the pirouette and the dance and leave the eight.
- **A full turn is still several movements** (7 to 15 s): the reaction wheels cannot pay for more than a half turn in one. In the pirouette show a quarter turn the other way
  comes first, which leaves the wheels turning the way that pays: there it is one sweep in 17 of 24. That is the next thing to make better.
- **On a loose belt it only has to stand**: if the tension wheel comes off, it shakes as before flight 6 until page 6 is told 8.5 again.

## What is foretold

Simulated on the model's tight belt (fitted to flight 6 twice in F19; the second fit stands as the robot stood: the floor holds its wheel), 64 robots no choice was made on, the
same for both versions: flight 4's four runs (256 a version) for the comparison, and the day's seven for 3.0.0 (448). **The model is not to be believed about turns yet**: it has
2.9.4's quarter turns clean 85 times in 100, and 14 of 32 flew. The two simulated columns can be compared with each other.

| | Flown, flight 6 (2.9.4, told 1.0) | 2.9.4, simulated | 3.0.0, simulated, told nothing |
|---|---|---|---|
| Quarter turns clean | 14 of 32 | 85 in 100 | 78 in 100 |
| Half turns clean (flown: done in 3 s) | 21 of 32 | 59 in 100 | 72 in 100 |
| The wheel's way in a quarter and in a half turn, 9 in 10 within | 2 cm, up to 4 | 2.1 and 4.4 cm | 2.0 and 2.6 cm |
| A drive waits more than a second | 14 of 24 | 22 in 100 | 16 in 100 (the day: 12) |
| Top speed, nine drives in ten; six laps | 0.28 m/s; 224 and 229 s | 0.27 m/s; 260 s | 0.28 m/s (the faster laps: 0.31); 252 s |
| Seconds that shake | 2 of 1,547 (0.1 in 100) | 0.6 in 100 | 1.1 in 100 |
| Runs that are whole | 7 of 7 under way | 219 of 256 | 239 of 256; the day: 424 of 448 |
| Falls | none of 7 (3 in 13 starts that day) | 20 of 256 | 10 of 256; the day: 14 of 448 |

**The flight has made its point** if no run falls with nothing told; if the arrow keys give a scale after both tens (two values within ±1 %); if he sees less of the "c"; **and if it is as smooth as flight 6 was**: that is his to say. Run 4 says whether the turns are cleaner than flight 6's 14 of 32.

## The start prompt (Opus, bench mode: `.\bench.ps1`, a new conversation)

> Flight 7, bench mode. At most 20 minutes of preparation, then the owner. Read .claude/CLAUDE.md, docs/development/LEDGER.md and docs/firmware/history/FLIGHT-7.md. Build the app
> (`.\scripts\build.ps1 -Test`) and rehearse the day once on the screen, nobody at the keys: `BalanceControl.exe --screenshots <folder> --shot flight-light`; read its `...-words.txt`.
> `python firmware/scripts/fill_and_build.py` gives 3.0.0 with the sum in the ledger; set the write tool to that sum and try it on the simulated chip. No quick suite (F19 ran it), no
> Space test, no calibration at a wall, nothing told on page 6, no video, no tape. Then, with the owner at the robot, he types "I approve the flight day for <date>" to you and in the
> app: that is the write of 3.0.0 and the runs of FLIGHT-7.md. Write, read back, wait for "confirmed", plug out. In the app: the open firmware's setting, supervised verification, the
> start by itself, the flight patterns and the fast data on; one click on "Fly the day". Tell him once about the arrow keys after the spins (left and right until it faces as at the
> start, then up; 20 s without a key and it goes on). Ask nothing between runs. Afterwards: the black boxes, the export, `python firmware/scripts/flight_report.py`, note 14 (what it
> learnt of its belt) and the two scales from the journal, the log `docs/firmware/history/FLIGHT-7-LOG.md`, the ledger, commit, push with `.\scripts\push.ps1`.
