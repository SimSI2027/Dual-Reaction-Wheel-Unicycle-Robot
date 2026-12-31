# Flight 5: open firmware 2.9.2: half turns either way, a quieter stand, and a robot that stands without a link

**Flown on 2026-12-27: 5 starts, 5 whole runs. [The log](FLIGHT-5-LOG.md) lays them beside the forecast below.**

One page, **at most 20 minutes of the owner**: one sentence, one click, four runs that go on by themselves. No video, no tape, no questions
between runs. Made in session F14 ([log](F14-LOG.md)) and brought to 2.9.2 in F16 ([log](F16-LOG.md)). A bench session leads it (start prompt at the
end). **The app's part is built** ([decision 63](../../development/decisions.md)): the lost link, the run "The link", "Fly the day" with these four
runs, and the wheels' limits that follow the firmware's version. It is rehearsed as tests against the simulator. **The bench session builds the app
and rehearses the whole day on the screen, in demo mode, before it calls the owner.**
One sentence approves the day, the write of 2.9.2 and every run below, typed once to the session and once in the app:

> I approve the flight day for <date>

**2.9.2**: 118,312 bytes, SHA-256 `6a15542760d876eb6e22dc84ce53bee31d2c1b7f39af9bbd8c319f53086d5362` (the ledger has the sum that counts on the day).
The way back is 2.9.0, which is on the robot. 2.9.1 was built in F14 and is not flown: 2.9.2 contains it.

## Why fly: four things that simulation cannot give

1. **The shaking seconds.** Flight 4 shook in 16 % of its seconds (run 2: 3 %, the same run once more: 45 %). The model shakes the same way, for a
   reason that is found and mended there (a relay through the crossing of the belt's slack; 2.9.1's mend, unchanged in 2.9.2). Whether the robot's
   shake is that relay and nothing else, only the robot can say.
2. **A lost link on the robot.** From 2.9.1 on it no longer switches off after a second without a frame: it ends what it was doing, holds its
   place and balances on. In simulation it stood after every loss. On the robot it has never happened.
3. **The reaction wheels above 80.** The owner's decision of 2026-12-27 puts their stops at 110 for 1 s, 120 for 0.5 s and 130 at once, and 2.9.2
   uses the room: in a turn its wheels run to about 95, sometimes 105, where they ended at 76. Above 80 the motors were recorded for 78 ticks in
   all, above 113 never. With them **a half turn goes round whichever way the wheels can pay for** and is foretold done in 3 s in 92 of a
   hundred, where flight 4 had 8 of 12 to the left and none of 12 to the right.
4. **The catch.** Out of his hands the wheel rolled 5.5 to 6 cm in 22 of 23 flown starts, because for some seconds after a raise the robot
   balances behind where it balances later. 2.9.2's trim begins there. Simulated: 5.2 cm become 3.4.

## The four runs

Each begins as on flight 4 (raised by hand, one release) and ends with "come home" and five seconds of standing. They are the four that were
planned for 2.9.1: runs 1 and 4 have 16 quarter turns each, run 3 has 12 half turns and 12 drives, and every start is a catch.

| # | Run | On its wheels | What it tells | Flight 4 |
|---|---|---|---|---|
| 1 | **Turns the same way** (flight 4's run 2: eight quarter turns left, eight right) | 80 s | seconds that shake; quarter turns clean; how fast the wheels run | 3 %; 27 of 32 in two runs |
| 2 | **The link**: it stands 10 s; the app drops its own link for 5 s; a drive of 83 cm, the link dropped for 8 s in its middle; a quarter turn, the link dropped for 5 s as it is asked; "come home", the link dropped for 5 s on the way | about 90 s | still standing after 4 of 4; where it held its place; what note 12 says; that the app went on from its step | never flown |
| 3 | **Out and back**, six laps (flight 4's run 1) | about 260 s | half turns done in 3 s, either way; the waits before a drive sets out; seconds that shake while it waits and creeps | 8 and 0 of 12; 21 % |
| 4 | **Turns the same way**, once more | 80 s | the run that shook 45 % | 45 % |

About 8.5 minutes on its wheels; with the write, four starts and the black boxes, under 20 minutes.

**After the four, if the battery reads above 23.8 V at rest: run 3 once more** (the owner, 2026-12-27: half turns with the faster wheels are what is known least). The app does it by itself; about 5 minutes more.
**50 readings a second are tried again**, after the minute's test of the link. Why they gave way on flight 4, and what the app does about it now: [decision 64](../../development/decisions.md).

**In run 2 the app closes its own Bluetooth link on purpose**, four times, for 5 to 8 s each, and sends nothing meanwhile: the owner approved
that for this run on 2026-12-27 (it is in `.claude/CLAUDE.md`). **While the link is down Space does not reach the
robot**: the app keeps a stop that is pressed, stops waiting, connects at once and sends it first; **the power switch is the stop in those seconds.**
The arming checklist has a point for it, and the app refuses the run without the day's sentence or with a firmware before 2.9.1.
Every other stop is as ever (a fall, the wheel speeds, the battery). The switch-off after 63 s without a link is not flown: it would drop a
standing robot; the host tests and the model test M7 hold it.

## What he will see differently

- **A half turn may go round the other way.** Asked to the left, it may turn to the right, and the next one comes back: it ends facing the same
  way, and it is meant. About four in ten do.
- **The reaction wheels run faster and sound higher**: up to about 95, sometimes 105, in a turn. The app's gauge has the new marks, ends a run
  above 120 and asks for a turn with the wheels up to 100; the firmware stops at 110 for 1 s, 120 for 0.5 s, 130 at once.
- **It waits less before a turn and a drive**: run 3 is foretold 231 s long where 2.9.1 would take 247 (flight 4 took 275).
- **Out of his hands it rolls less**: about 4 cm where it rolled 6 to 8.
- **It stands quieter**: where it rattled front to back for seconds at a time, it should rock gently. Near a wall it still rattles (the
  mend is off there, on purpose).
- **In run 2 the app says "link lost, it holds its place" and "link is back"**, and the robot stands where it was, or stops its drive or its
  turn gently and stands there. Then the run goes on.

## What is foretold (2,640 simulated flights of each version on robots no choice was made on; [F16's log](F16-LOG.md), parts 6 and 7)

| | Flown, flight 4 (2.9.0) | 2.9.1, simulated | 2.9.2, simulated |
|---|---|---|---|
| Seconds that shake | 16 % | 1.5 % | 1.3 % |
| Quarter turns clean | 27 of 32 | 77 in 100 | 89 in 100 |
| Half turns done in 3 s, left and right | 8 and 0 of 12 | 56 and 38 in 100 | 92 and 92 in 100 (either way round) |
| The catch: the wheel's way | 8 cm | 5.2 cm | 3.4 cm |
| Out and back, six laps | 275 s | 247 s | 231 s |
| The fastest reaction wheel in a run | 76 to 97 | 82 in the middle, 112 the most | 95 in the middle, 104 in nine of ten, 131 the most |
| Still standing after a lost link | none was lost | 562 of 562 | 562 of 565 (three fell in a drive) |

The simulated numbers are lower than F14's for the same 2.9.1 (quarter turns 82, the catch 2.3 cm): the model's start is now the flown one
(the robot balances behind for the first seconds), and that costs the turns that follow a start.

**The flight has made its point** if runs 1, 3 and 4 shake in less than 5 % of their seconds, the robot stands after the four losses of run 2,
and at least 8 of run 3's 12 half turns are done in 3 s with no reaction wheel above 110. If a wheel-speed stop ends a run (reason 3), the motors
are weaker up there than believed: the black box of that run says by how much, and that is worth the run.

## The start prompt (Opus, bench mode: `.\bench.ps1`, a new conversation)

> Flight 5, bench mode. Begin with the rehearsal on the screen, before you call the owner: build the app (`.\scripts\build.ps1 -Test`) and rehearse
> the whole day twice in demo mode (`.\Start-BalanceControl.ps1 -Demo`, the Simulator page's "Open firmware 2.9.2"), once clean and once with a loss
> of the link from the Simulator page, a fall and Space in a gap; a half turn that goes round the other way is meant. Then read .claude/CLAUDE.md,
> docs/development/LEDGER.md, docs/firmware/history/FLIGHT-5.md and row 18 of docs/firmware/APP-CHANGES.md; `python firmware/scripts/quick_suite.py`
> passes; `python firmware/scripts/fill_and_build.py` gives 2.9.2 with the sum in the ledger; the write tool is set to that sum and tried on the
> simulated chip. Then, with the owner at the robot, he types "I approve the flight day for <date>" to you and in the app: that is the write of
> 2.9.2 and the four runs of FLIGHT-5.md, with the app's dropping of its own link in run 2. Write, read back, wait for "confirmed", plug out. One
> click on "Fly the day". Ask the owner nothing between runs; no video, no tape. Afterwards: the black boxes, the export, `python
> firmware/scripts/flight_report.py` (the table "flown, foretold"), `python docs/research/data-pack/scripts/shake.py` on every run (the seconds
> that shake, beside flight 4's), `python docs/research/data-pack/scripts/catch_apart.py` with the new starts, `python firmware/scripts/not_silk.py
> --write`, the log `docs/firmware/history/FLIGHT-5-LOG.md`, the ledger, commit, push with `.\scripts\push.ps1`. If a run ends early, it is not
> flown again. If the robot falls in a gap of run 2, the run is over and the flight goes on with run 3.
