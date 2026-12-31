# Flight 1: open firmware 2.3.0, everything in one flight

One page, 45 to 60 minutes of the owner. Made in session F7 ([log](F7-LOG.md)); what the firmware does is in [CONTROL.md](../CONTROL.md#230-what-it-does-differently-f7).
A bench session leads it (start prompt in the [ledger](../../development/LEDGER.md)). **One sentence approves the day**: the write of 2.3.0 and every run below.
The owner types it to the session, and in the app (Run panel), on the day:

> I approve the flight day for <date>

**The file**: `build/bench-day-6/open-firmware-2.3.0-whole-chip.bin`, made by `python firmware/scripts/fill_and_build.py`: 101,048 bytes, SHA-256
`89a607164687ebc41ab2cde475f906e16de280b8a31ba37e677a741a896404ad`.
The way back is 2.1.1 (the ledger has its sum). Before the day: `python firmware/scripts/quick_suite.py` passes (at most 15 minutes).

**The floor**: the long hard floor, 3 m free ahead of the robot and 1.5 m to each side; it starts 0.5 m from the near end, facing along it.
**The stop** is Space on the wireless keyboard, at any time. A fall, a stop by a rule or a run that ends early is data: **Enter, and again**.

| # | Minutes | What | What to watch |
|---|---|---|---|
| 1 | 8 | Lying, switched off, USB in. Write 2.3.0 as on bench day 9 ([its step 1](BENCH-DAY-9.md)); switch on, hands off 20 s; switch off, **USB out** | the app's Firmware page says 2.3.0 and no longer "on trial" |
| 2 | 5 | **Link and Space**, lying at the day's spot: switch on, hands off. Space three times, a few seconds apart. Then the PC switches its Bluetooth off for 10 s and on again | each Space: "stop sent", acknowledged; the link comes back by itself |
| 3 | 5 | **Three careless starts**: held roughly upright, not carefully (within 3.5° and 4.5°); let go when a wheel turns; 20 s standing; Space | it starts in the hands and catches itself each time |
| 4 | 4 | `Flight: turns` (144 s): each turning law makes 90° left and right, 45° left and right, 90° left and right | which law looks like one movement |
| 5 | 6 | `Flight: drives` (241 s): each driving law 8 s forward and 8 s back; then a leg, round to the left in two quarter turns, a leg back | how far, how straight, how the stops look |
| 6 | 4 | `Flight: curves` (106 s): each new driving law a curve left and right; the stride back left, back right, and one long curve | left against right |
| 7 | 8 | `Flight: roam` (348 s), **a cushion against the wall**, the robot 1 m in front of it, facing it: kept turns, the stride | the cushion: lets go, rolls back, turns left, goes on |
| 8 | 8 | `Flight: roam, fast` (348 s), the same place, then without the cushion if step 7 was gentle: kept turns, the run that keeps its speed | the boldest, and the last |
| 9 | 3 | Switch off. `python firmware/scripts/flight_report.py <recordings folder>` | one page: flown against predicted, which law won, what to change |

Steps 4 to 8 play themselves after one hand release (the app: "Play a flight pattern by itself"); each run is recorded with the fast data at 50 a second,
and after it, once the robot lies still, the app fetches the black box: **wait for "Black box stored"** (about a minute) before the next start.
Each pattern has three runs; one whole run of each is enough, the others are for a fall.

## What is predicted

From 96 simulated robots fitted to the flight of 2026-12-23 ([how well](../../research/data-pack/results/flight-1223.md)), playing these patterns as the app sends
them (`python firmware/scripts/motion.py --flight --runs 96`, [the figures](../figures/flight-1-predictions.json)). The report prints the same figures of the
flight beside them. The robot with 2.1.1 on 2026-12-23, by the same measures: a quarter turn in 4.9 s, 8° the wrong way first, 10° beyond; 0.09 m/s.

| Law | Meant to | Predicted (the middle of the simulated robots) |
|---|---|---|
| Turn **0 wound up** (2.2.0's) | be the measure: winds first, then sweeps | 4.6 s; 6° the wrong way first; 12° beyond and back; two sweeps |
| Turn **1 at once** | start at once, nothing the wrong way | 3.4 s; 0.2° the wrong way; **14° beyond** and back |
| Turn **2 rolling** | make the sweep cheaper by rolling a little, and back | 4.3 s; 0.3°; 13° beyond and back; no better than 1 |
| Turn **3 kept** | land where it is to stand and stay; keep the wheels' speed for the next move | **0.9 s; 0.2°; 2° beyond; one movement** in 3 of 4, two sweeps else; 94 in 100 arrive. The wheels hum on at about 55 each. **My bet for the best** |
| Drive **0 walk** (2.2.0's) | be the measure | 0.8 m in 8 s, 0.12 m/s, the heading within 7° |
| Drive **1 stride** | twice the walk, straight, and stop on its line when the wheels are used up | 1.4 m in 8 s, 0.22 m/s, within 6°; 4 legs in 10 end early, by themselves, smoothly |
| Drive **2 run that holds its line** | 0.3 m/s, straight as long as the wheels last | 1.8 m, 0.29 m/s, within 12°; 3 legs in 4 end by themselves after about 6 s |
| Drive **3 run that keeps its speed** | 0.3 m/s for the whole 8 s, in the arc the tyre wants | **2.1 m, 0.30 m/s, and the heading goes 80°**: a quarter circle of 1.5 m. The longest; not straight |
| Curves | forward and left: with the twist; forward and right: against it | left 0.8 to 1.1 m and 60 to 110° in 5 s; right: stride and run stop after 0.2 m, the run that keeps its speed goes 1.1 m and turns 20° the wrong way |
| Wall | feel it, let go, roll back 15 cm, stand | felt after 4 cm into the cushion, half a second after touching it. With the stride: gentle. **With the run, at 0.3 m/s, the cushion throws it back, and its arc brings it to the side walls: 13 runs of 96 end at a wall**, the drive wheel too fast (SF-5), and it falls onto the cushion. A wall is felt where there is none in 1 leg of 25 |
| Roam | go on until stopped | with the stride **96 of 96 runs whole, 25 m** rolled in 35 legs; with the run that keeps its speed 81 of 96, 38 m in 29 legs; legs of 1 to 2 m, always turning left |

**Whole runs predicted**: turns 96 of 96, drives 92, curves 94, roam 96, **roam fast 81**. Of the 21 that end early, 13 are the fast roam at a wall; the others:
the drive wheel too fast 3 times (SF-5), 4 falls (a reaction wheel that sticks at standstill, in a sweep), a reaction wheel too fast once (SF-3).

**Where I expect to be wrong**: the floor was learned from one flight at 0.09 m/s; whether rolling costs the reaction wheels as much at 0.3 m/s, and the same
way (Q74), decides how long straight lasts, how tight the fast run's arc is, and whether "turn left, drive on" is the cheap gait or the dear one. If the floor
holds more than the fit says, laws 1 and 2 go less far beyond and law 3 trims longer. The cushion is a spring I made up (it pushes the body back by how deep
it is in); a real one, and the wall behind it, will differ: the wall's numbers are the least sure of this page. The simulation knows no tyre that steers when
the robot leans.

## Later, not now

Driving up and across a sloping board; outdoors with a laptop; firmware updates over Bluetooth, so that USB is never needed; the OLED screen.
