# Check it yourself

For anyone who wants to know whether [the algorithm](ALGORITHM.md) is what we say it is. You need a PC, no robot. Nothing here talks to a robot or to a chip.

**The state, first.** The law **flew for the first time on 2026-12-29** ([flight 9](firmware/history/FLIGHT-9-LOG.md)): eight runs, no fall, better than the old law in seven of eight pairs. What the proof below says about the law is still mathematics and simulation; `python algorithm/flight9.py` holds the model against that flight. Five of the proof's 49 checks do not hold and one more fails with `--full`; the proof prints them as `KNOWN FAIL` and does not hide them (with 3.7.0: about one short drive in ten falls on the model the project had before; the slalom's arcs and forward within 5° miss the owner's goals; set 8 falls once more than set 7 in 192 curves; set 8 catches 78 %, not 80 %, of what physics allows). **3.4.0's set that rides and 3.5.0's arcs under the law flew on 2026-12-30** ([flight 10](firmware/history/FLIGHT-10-LOG.md)), and not everything simulated held: quarter curves did, the slalom did not, and it fell twice with its drive at the limit. `python algorithm/flight10.py` holds the model against that flight. **3.7.0's set that leans has not flown** (built 2026-12-31; [flight 12](firmware/history/FLIGHT-12.md) is planned to show where it breaks): everything the proof says of it is simulated, and [the catch map](ALGORITHM.md#the-catch-map) is mathematics on a fitted model.

## Without installing anything

[Push the simulated robot in your browser](https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/algorithm/). It is the firmware's own C code round the fitted model, compiled for the browser.
The proof below also runs on a fresh Linux machine at every push: [the job "The algorithm's proof"](https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/actions/workflows/ci.yml).

## What to install

Windows or Linux on a 64-bit PC (not a Mac: the simulated flights need Linux's `/proc`), Python 3.12 or newer (tried with 3.12 on Windows 11, and by CI on Linux) and git. The packages bring their own C compiler (zig).

```
git clone --depth 1 https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot.git
cd Dual-Reaction-Wheel-Unicycle-Robot
python -m venv .venv
```

| Windows (PowerShell) | Linux |
|---|---|
| `.venv\Scripts\python -m pip install -r firmware/requirements-tools.txt` | `.venv/bin/python -m pip install -r firmware/requirements-tools.txt` |
| `.venv\Scripts\python scripts/verify_algorithm.py` | `.venv/bin/python scripts/verify_algorithm.py` |

On a fresh copy (Windows 11, a desktop PC): about a minute to install, then **about 3 minutes** for the whole proof on a fast desktop PC with many cores; **a slow computer needs over 10 minutes** (the simulated flights use every core), 17 s with `--quick` (no new fit, no simulated flights). `--full` adds the simulated lab and takes some minutes more. A slower machine takes longer; CI's limit is 25 minutes.
The last line should read `38 PASS, 0 FAIL, 6 KNOWN FAIL` (with 3.9.0), and the exit status is 0. (It takes two to ten minutes by the PC. `--part 1` to `--part 4` run one part of it alone, as the project's CI does side by side: the model, the law and the C code; the fence under sets 9 and 10; set 9's lean and circles and the catch map; set 10's silk, the endless eight and flight 14's runs flown whole.)

## What each part proves

Every line says `PASS`, `FAIL` or `KNOWN FAIL`, and under it the numbers it was judged by. What counts as a pass stands in [`scripts/verify_algorithm.py`](../scripts/verify_algorithm.py), next to each check.

| Heading in the output | What it does | What it proves | What it does not |
|---|---|---|---|
| THE MODEL (flown data) | fits the model again from the recordings; predicts 170 stretches of runs no fit saw | the numbers come from the data, and the model beats the one before it on all six quantities | that it is good at the two leans: there "nothing changes" is the better guess, for any model |
| THE LAW (mathematics) | computes the gains again, compares them with the firmware's file, finds the poles with delay and observer, and 2,016 robots up to 20 % off | the firmware has the computed gains; the loop is stable on the model | that the robot is the model |
| THE OBSERVER (flown data) | runs the observer over recorded flights | it follows the real robot, and finds the balance points it was not told | that the loop closed over it flies |
| THE FIRMWARE (C code on this PC) | compiles the firmware's C and runs it beside the mathematics, tick by tick | the C code computes the law | the timing on the chip: that is measured on an emulated chip ([budget](firmware/BUDGET.md)) |
| THE ROBOT (simulated) | the whole firmware flies the model | it stands, drives and hands back to the old law when it shakes | anything about the real floor, belt and tyre |
| THE SET THAT ALWAYS ANSWERS | random orders, stops, turning back, flight 9's day | 3.3.0's rules round the law do what they are for, simulated | the owner's two bounds to the letter: `KNOWN FAIL` |
| THE SET THAT RIDES | 3.4.0's set 5 beside set 4: a leg of 1.46 m, a stop from 0.5 m/s, the slalom and tight curves, on two simulated robots' worth of numbers (flights 6 to 8, and flight 9) | it brakes harder and sooner, its arcs end on their heading, an asked radius of 20 cm is driven at once; simulated (what flew of it: [flight 10](firmware/history/FLIGHT-10-LOG.md)) | the owner's goals to the letter (5 cm past its place for 9 in 10, 15 cm in a quarter circle): `KNOWN FAIL`; that any of it holds on the floor |
| (in the same part) **by physics** | a linear program on the model's own equation: the fastest leg of 1.46 m and the fastest stop from 0.5 m/s within 9° of lean and 0.56 m/s; the sensitivity peaks of the loop | no law on this model drives the leg in less than 3.27 s or stops in less than 0.68 s; ours, simulated, take 18 to 40 % and 35 to 46 % longer; a disturbance at the motor, of which the observer is not told, is made at most 1.97 times larger, for a drive of 15, 34, 80 or 125 ms, and 1.80 sideways; the owner's own calculation gives the same | that each sensor's own loop is as good: the gyro's and the encoder's peaks are 2.2 to 3.8: `KNOWN FAIL` |
| ARCS UNDER THE LAW | computes the feedback for the heading again: the one sum no motor moves, its zero column, the poles; then flies 3.5.0's set 5 and set 6 through the slalom and tight curves, with and without a push, on two simulated robots' worth of numbers | the feedback leaves the tie alone and is stable beside it; under set 6 nine arcs in ten end within 4°, also with the push; at most 3 falls in 100; simulated (what flew of it: [flight 10](firmware/history/FLIGHT-10-LOG.md)) | the eight at 85 points: `KNOWN FAIL` (the wheels cannot pay for a full circle of 15 cm); that set 6 is safer than set 5: in one fast figure it fell more often, so it is a choice, not the set after switch-on |

## Try to break it

Change something and see whether the proof notices. We tried each of these on a fresh copy with `--quick`; `git checkout .` puts everything back.

| Change | What the proof says |
|---|---|
| `algorithm/params.json`: the value of `w2` (gravity) 5 % larger | 4 FAIL: the gains file, each number, robots 20 % off, the C code against the mathematics |
| `firmware/core/control_alg_gains.h`: `-449325646` to `-448700000` (one gain, 0.14 %) | 3 FAIL: the gains file, each number, the C code |
| `firmware/core/control_alg.c`: take out ` + (int64_t)ALG_R_B[1][i] * curve` (the push of a curve) | 1 FAIL: the C code, 1,171 units/s² apart |
| `algorithm/law.py`: `"drive": 300.0` to `60.0`, then `python algorithm/generate.py` (a softer drive) | 1 FAIL: of 2,016 robots 20 % off, 8 fall over while driving |
| `algorithm/law.py`: `ROLL_DELAY = 4` to `1`, then `python algorithm/generate.py` (the sideways law told of too little delay) | **nothing: all PASS, also in the whole proof** |

The last one is a real gap. The proof shows that the law is stable on the model, that the chip's code computes it and that it stands in simulation. It does **not** show that ours is the best law, nor that every choice in the design is needed.

**Your own shoves**, harder than ours, on robots each up to 20 % off:

```
python algorithm/live/build.py
python algorithm/live/shoves.py 100 --worlds play --sets 1,7,8
```

(`python` is the one in `.venv`.) Each cell is "of 100 shoves: fell / the old law took over". Set 1 is the old law, 2 the algorithm of 3.2.0, 4 that of 3.3.0, which always answers. It takes seconds.

**Where we would look first**, because we know it is weak:

- **A light push within four seconds of being let go.** Let go 0.3° off balance and pushed to the right at 40° a second, up to half of the simulated robots fall, with the old law as well as with the algorithm; from five seconds on none does. Found while this page was made; not mended.
- **Shoves.** Sideways at 80° a second 1 of 100 falls with the old law, 8 with set 2, 4 with set 4; at 100° a second 17, 44 and 20. And set 2 hardly answers a shove itself: from 30° a second sideways its guard gives the robot to the old law for a second, in 100 of 100.
- **The model of the drive**: one number (its time constant) comes out as 80 ms from one kind of recording and 15 ms from another. We explain it by play in the belt. A better explanation would change the law.
- **The price of a rolling turn** rests on ten flown seconds.
- **The model before this one** disagrees: on it the algorithm is no better than the old law, and more robots fall. [Chapter 10](ALGORITHM.md#10-simulated-new-beside-312) has the numbers.

## Report a fault

[Open an issue](https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/issues/new?template=bug_report.yml), part "The algorithm, its model or its proof", with:

1. the claim, as a sentence from [ALGORITHM.md](ALGORITHM.md) or a line of the proof;
2. what you ran, the commit (`git rev-parse --short HEAD`), your system and Python version;
3. what came out, with the numbers.

A claim that is unclear, or a word that promises more than the data gives, is a fault too. Take your user name out of what you paste. Anything that could make a real robot move when it should not: [privately, please](../.github/SECURITY.md).
