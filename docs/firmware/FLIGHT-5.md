# Flight 5: open firmware 2.9.1: is the shake gone, and does it stand without a link

One page, **at most 20 minutes of the owner**: one sentence, one click, four runs that go on by themselves. No video, no tape, no questions
between runs. Made in session F14 ([log](F14-LOG.md)). A bench session leads it (start prompt at the end). **The app's part is built** ([decision 63](../development/decisions.md)): the
lost link, the run "The link", and "Fly the day" with these four runs. It is rehearsed as tests against the simulator. **The bench session builds the app and rehearses the whole
day on the screen, in demo mode, before it calls the owner.**
One sentence approves the day, the write of 2.9.1 and every run below, typed once to the session and once in the app:

> I approve the flight day for <date>

**2.9.1**: 117,200 bytes, SHA-256 `9aedd79cc9a19bd500172f3942d48f946d9220b4faeaba6faa0f2f7180db393d` (the ledger has the sum that counts on the day).
The way back is 2.9.0, which is on the robot.

## Why fly: two things that simulation cannot give

1. **The shaking seconds with 2.9.1.** Flight 4 shook in 16 % of its seconds (run 2: 3 %, the same run once more: 45 %). The model shakes the
   same way, for a reason that is found and mended there (a relay through the crossing of the belt's slack); simulated, 11 % of the seconds become 2 %.
   Whether the robot's shake is that relay and nothing else, only the robot can say.
2. **A lost link on the robot.** 2.9.1 no longer switches off after a second without a frame: it ends what it was doing, holds its place and
   balances on. In simulation it stood after every one of 607 losses. On the robot it has never happened.

Nothing else is new, and nothing else is asked: the turns, the catch and "come home" are 2.9.0's, and half turns will wait as they did.

## The four runs

Each begins as on flight 4 (raised by hand, one release) and ends with "come home" and five seconds of standing.

| # | Run | On its wheels | What it tells | Flight 4 |
|---|---|---|---|---|
| 1 | **Turns the same way** (flight 4's run 2: eight quarter turns left, eight right) | 80 s | seconds that shake; quarter turns clean | 3 %; 27 of 32 in two runs |
| 2 | **The link**: it stands 10 s; the app drops its own link for 5 s; a drive of 83 cm, the link dropped for 8 s in its middle; a quarter turn, the link dropped for 5 s as it is asked; "come home", the link dropped for 5 s on the way | about 90 s | still standing after 4 of 4; where it held its place; what note 12 says; that the app went on from its step | never flown |
| 3 | **Out and back**, six laps (flight 4's run 1) | about 275 s | seconds that shake while it waits and creeps; the waits after half turns, which are expected as they were | 21 % |
| 4 | **Turns the same way**, once more | 80 s | the run that shook 45 % | 45 % |

About 9 minutes on its wheels; with the write, four starts and the black boxes, under 20 minutes.

**In run 2 the app closes its own Bluetooth link on purpose**, four times, for 5 to 8 s each, and sends nothing meanwhile: that is new, it is
in no rule yet, and the day's sentence approves it with the run (or the run is left out). **While the link is down Space does not reach the
robot**: the app keeps a stop that is pressed, stops waiting, connects at once and sends it first; **the power switch is the stop in those seconds.**
The arming checklist has a point for it, and the app refuses the run without the day's sentence or with a firmware before 2.9.1.
Every other stop is as ever (a fall, the wheel speeds, the battery). The switch-off after 63 s without a link is not flown: it would drop a
standing robot; the host tests and the model test M7 hold it.

## What he will see differently

- **It stands quieter**: where it rattled front to back for seconds at a time, it should rock gently. Near a wall it still rattles (the
  mend is off there, on purpose).
- **Quarter turns as on flight 4**, perhaps a few less clean (simulated: 3 in a hundred fewer).
- **In run 2 the app says "link lost, it holds its place" and "link is back"**, and the robot stands where it was, or stops its drive or its
  turn gently and stands there. Then the run goes on.
- **Half turns to the right wait as before.** That is the wheels' room, not this version ([log](F14-LOG.md), part 4).

## What is foretold (4,320 simulated flights on robots no choice was made on; the log's parts 5 and 7)

| | Flown, flight 4 | 2.9.0, simulated | 2.9.1, simulated |
|---|---|---|---|
| Seconds that shake | 16 % | 11 % | 2 % (a robot whose drive breaks away easily: 6 %) |
| Quarter turns clean | 27 of 32 | 85 in 100 | 82 in 100 |
| Half turns done in 3 s, left and right | 8 and 0 of 12 | 57 and 28 in 100 | 57 and 29 in 100 |
| Still standing after a lost link | none was lost | none: its motors go off after 1.0 s | 607 of 607 |

**The flight has made its point** if runs 1, 3 and 4 shake in less than 5 % of their seconds and the robot stands after the four losses of run 2.
If it shakes as before, the relay is not the robot's shake, and the black boxes of this flight say what is.

## The start prompt (Opus, bench mode: `.\bench.ps1`, a new conversation)

> Flight 5, bench mode, with the owner at the robot. Read .claude/CLAUDE.md, docs/development/LEDGER.md, docs/firmware/FLIGHT-5.md and row 18 of
> docs/firmware/APP-CHANGES.md. Before you call the owner: `python firmware/scripts/quick_suite.py` passes; `python firmware/scripts/fill_and_build.py`
> gives 2.9.1 with the sum in the ledger; the write tool is set to that sum and tried on the simulated chip; the app's part of the lost link
> and the run "The link" are built (decision 63) and are in the app that is started: build it (`.\scripts\build.ps1 -Test`), then rehearse the whole day twice on the screen
> (`.\Start-BalanceControl.ps1 -Demo`), once clean and once with a loss of the link from the Simulator page, a fall and Space in a gap. Then the owner types "I approve the flight day for <date>" to you and in the app: that is the write
> of 2.9.1 and the four runs of FLIGHT-5.md, with the app's dropping of its own link in run 2. Write, read back, wait for "confirmed", plug out. One click on
> "Fly the day". Ask the owner nothing between runs; no video, no tape. Afterwards: the black boxes, the export, `python
> docs/research/data-pack/scripts/shake.py` on every run (the seconds that shake, beside flight 4's), `python firmware/scripts/not_silk.py --write`,
> the log `docs/firmware/history/FLIGHT-5-LOG.md` with the table "flown, foretold", the ledger, commit, push with `.\scripts\push.ps1`. If a run
> ends early, it is not flown again. If the robot falls in a gap of run 2, the run is over and the flight goes on with run 3.
