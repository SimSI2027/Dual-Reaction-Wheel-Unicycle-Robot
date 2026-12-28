# Flight 7: open firmware 3.0.0: it learns by itself, holds its place in a turn, drives faster, and gives a show

One page, the new version only (the owner's order F19, 2026-12-28: "only forward"). Made in session [F19](F19-LOG.md); a bench session leads it (start prompt at the end).
**The morning is: write and fly.** No Space test and no other ritual, no calibration at a wall, no value told by hand, no video, no tape. The tension wheel stays on the belt.

One sentence approves the day, the write of 3.0.0 and every run below. It is typed once to the session and once in the app (it holds until midnight):

> I approve the flight day for <date>

**3.0.0**: the sum that counts is in the [ledger](../development/LEDGER.md); `fill_and_build.py` gives it. The way back is 2.9.4, which is on the robot.

## The runs

"Fly the day" flies them one after the other; the owner stands the robot up at the start of each and lets go. Each ends at home.

| # | Run | What it is | Simulated, tight belt |
|---|---|---|---|
| 1 | **Ten spins left** | ten full turns one after the other; then it stands and waits for the arrow keys (below) | 149 s; 31 of 32 whole |
| 2 | **Ten spins right** | the same to the right | 156 s; 32 of 32 |
| 3 | **Out and back, faster** | six laps of 83 cm without rests, at 0.33 m/s (2.9.4: 0.29) | 225 s; 30 of 32 |
| 4 | **Turns the same way** | eight quarter turns left, eight right: flight 6's run, to compare | 78 s; 32 of 32 |
| 5 | **Show: the pirouette** | 52 cm out, a quarter turn back and a pirouette, the same the other way, a bow, round, back, home | 76 s; 32 of 32 |
| 6 | **Show: the eight** | a figure of eight of two squares of 26 cm | 102 s; 31 of 32 |
| 7 | **Show: the dance** | a step forward and back and a quarter turn, four times round; a pirouette and a bow | 108 s; 29 of 32 |

Then, while the battery reads more than 23.8 V after the seven: **the three shows twice more**, by themselves. After that, for as long as the app still arms (23.1 V): choose a show
in the list and click "Fly the day": it flies that one alone. A run that breaks off is not flown again. About 15 minutes on its wheels for the seven (the model's drives dawdle: flown, the shows should take 60 to 90 s).

**After ten spins: the arrow keys.** The robot stands and the app says "Ten turns. Left and right arrow until it faces as at the start, then the up arrow." Each press of the left or
right arrow turns it by 5°; nothing drives. When it faces as it did when the hands let go, press the **up arrow**: from what its gyro counted in the ten turns the app has the gyro's
scale for that side, keeps it for this robot and tells the robot after the run, with the motors off. With no key for 20 s it goes on, and nothing is told. Space stops, as ever.

## What he will see differently

- **Nothing is told it.** It begins believing a tight belt and learns the slack and the drive's friction as it runs (note 14 in the recording says what it believes).
- **A push at a wheel that does not move grows at once**, tick by tick, where 2.9.4 waited for its next kick: the falls of flight 6's first two runs. Gently: flight 6's data
  shows the wheel standing for half a second and more while the body is balanced against it, and a harder push there shook (simulated).
- **It holds its place in a turn**: the hold on the place is five times as firm while it stands, beyond 2 mm of it, so the small "c" should be smaller: simulated, the wheel
  moves 0.7 cm in a quarter turn and 1.1 in a half turn as with 2.9.4, but 9 in 10 within 1.4 and 2.5 cm where 2.9.4 has 1.9 and 4.7 (flown 2 to 4).
- **Faster**: the dash and the runs plan 0.33 m/s (0.29). The drive wheel's stops are at 38 counts a tick for half a second and 55 for 50 ms (25 and 40).
  **A wall met at that speed is harder**: simulated, 4 runs in 10 end there (2.9.4 at its speed: 2). No run of the day drives at a wall; keep the 83 cm clear.
- **A full turn is still several movements** (7 to 15 s): the reaction wheels cannot pay for more than a half turn in one. In the pirouette show a quarter turn the other way
  comes first, which leaves the wheels turning the way that pays: there it is one sweep in 17 of 24. That is the next thing to make better.
- **On a loose belt it only has to stand**: if the tension wheel comes off, it shakes as before flight 6 until page 6 is told 8.5 again.

## What is foretold

Simulated on the model's tight belt (fitted to flight 6 twice in F19; the second fit stands as the robot stood: the floor holds its wheel), 32 robots no choice was made on, the
same for both versions: flight 4's four runs (128 a version) for the comparison, and the day's seven for 3.0.0 (224). **The model is not to be believed about turns yet**: it has
2.9.4's quarter turns clean 86 times in 100, and 14 of 32 flew. The two simulated columns can be compared with each other.

| | Flown, flight 6 (2.9.4, told 1.0) | 2.9.4, simulated | 3.0.0, simulated, told nothing |
|---|---|---|---|
| Quarter turns clean | 14 of 32 | 86 in 100 | 92 in 100 (the day: 80) |
| Half turns clean (flown: done in 3 s) | 21 of 32 | 56 in 100 | 62 in 100 (the day: 72) |
| The wheel's way in a quarter and in a half turn, 9 in 10 within | 2 cm, up to 4 | 1.9 and 4.7 cm | 1.4 and 2.5 cm |
| A drive waits more than a second | 14 of 24 | 24 in 100 | 27 in 100 (the day: 21) |
| Top speed, nine drives in ten | 0.28 m/s | 0.26 m/s | 0.29 m/s on 83 cm (0.33 planned) |
| Seconds that shake | 2 of 1,547 (0.1 in 100) | 0.4 in 100 | 0.8 in 100 |
| Runs that are whole | 7 of 7 under way | 105 of 128 | 116 of 128; the day: 217 of 224 |
| Falls | none of 7 (3 in 13 starts that day) | 19 of 128 | 8 of 128; the day: 6 of 224 |

**The flight has made its point** if no run falls with nothing told; if the arrow keys give a scale after both tens (two values within ±1 %); if he sees less of the "c"; **and if it is as smooth as flight 6 was**: that is his to say. Run 4 says whether the turns are cleaner than flight 6's 14 of 32.

## The start prompt (Opus, bench mode: `.\bench.ps1`, a new conversation)

> Flight 7, bench mode. At most 20 minutes of preparation, then the owner. Read .claude/CLAUDE.md, docs/development/LEDGER.md and docs/firmware/FLIGHT-7.md. Build the app
> (`.\scripts\build.ps1 -Test`) and rehearse the day once on the screen, nobody at the keys: `BalanceControl.exe --screenshots <folder> --shot flight-light`; read its `...-words.txt`.
> `python firmware/scripts/fill_and_build.py` gives 3.0.0 with the sum in the ledger; set the write tool to that sum and try it on the simulated chip. No quick suite (F19 ran it), no
> Space test, no calibration at a wall, nothing told on page 6, no video, no tape. Then, with the owner at the robot, he types "I approve the flight day for <date>" to you and in the
> app: that is the write of 3.0.0 and the runs of FLIGHT-7.md. Write, read back, wait for "confirmed", plug out. In the app: the open firmware's setting, supervised verification, the
> start by itself, the flight patterns and the fast data on; one click on "Fly the day". Tell him once about the arrow keys after the spins (left and right until it faces as at the
> start, then up; 20 s without a key and it goes on). Ask nothing between runs. Afterwards: the black boxes, the export, `python firmware/scripts/flight_report.py`, note 14 (what it
> learnt of its belt) and the two scales from the journal, the log `docs/firmware/history/FLIGHT-7-LOG.md`, the ledger, commit, push with `.\scripts\push.ps1`.
