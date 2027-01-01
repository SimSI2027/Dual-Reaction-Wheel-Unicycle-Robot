# Unicycle test-data pack

Recordings of a flywheel unicycle robot balancing, driving and turning, a plant model fitted to them, and scripts that make every
table and figure here from the data alone. It is the shared evidence for the [open firmware specification](../../firmware-spec/README.md):
its acceptance tests compare a new firmware with these runs.

Everything here is this project's own work: our recordings, our model, our scripts. It contains no vendor code, no firmware bytes and no
text from the robot's program. Licence: the repository's (MIT).

## The robot, briefly

One drive wheel underneath, balanced front to back by its brushed motor. Two flywheels, mounted about 30 degrees from vertical: the
difference of their accelerations pushes the body sideways, their sum turns it. An angle sensor gives roll, pitch, heading and three gyro
rates 200 times a second, and every 5 ms the firmware reads it and the three wheel encoders, computes three motor commands and sends one
telemetry frame over USB. These recordings are those frames, captured with a listen-only recorder. Hardware details:
[`docs/devices/unicycle/hardware.md`](../../devices/unicycle/hardware.md).

Two programs ran on it:

- **stock**: the program the robot came with, with gains changed in RAM between runs (column `settings`);
- **rework 1.0.0**: a reworked firmware written in this project (private). Same control law for balance, plus stop rules, a start check, a
  slow trim of the sideways zero and changes to the heading hold ("extras", column `features`: 7 = on, 0 = off).

## Contents

| Path | What |
|---|---|
| `runs/index.csv` | one line per run (the first 30: 2026-12-13 and 2026-12-14) |
| `incoming/` | sessions as they came. 2026-12-16-a was taken into `runs/` and `states/` in S13; its whole recording stays here. **2026-12-19-a stays here only**: in its four runs the USB cable probably pulled the robot sideways, so no zero, balance point or fit may use them ([README](incoming/2026-12-19-a/README.txt)); `scripts/check_incoming.py` holds the plant model against them front to back ([S21](../../firmware/history/S21-LOG.md), step 4). **2026-12-20-a, -b and -c stay here too**: three 30 s runs without a cable, but over Bluetooth, about 6 readings a second, too few for a fit; they are the 1.0.0 side of `scripts/compare_firmware.py`. **2026-12-21-a, -b and -c**: firmware 2.0.2 plays bench day 6's test pattern three times, and one link-loss stop; `scripts/pattern_steps.py` sets them beside simulated robots. The cable may have pulled in all of them: take no balance point and no yaw friction from them without looking. **2026-12-21-d and -e**: firmware 2.0.3 plays the same pattern three times (bench day 7). -d has **no cable**, over Bluetooth, without a heading; -e has the cable, which twisted the robot: never fit the robot's own twist from it alone **2026-12-23-a** (bench day 8, open firmware 2.1.1, fast data at 50 rows a second, no cable, no rates of turn) stays here too, with `law/`: what its control law learned and wanted, once in two seconds. **2026-12-24-a to -g** (flight 1, open firmware 2.3.0, 13 runs, 25 or 50 rows a second, no cable) stay here too; the black boxes, 200 a second, are the `bb` lines of `recording.jsonl.gz` ([log](../../firmware/history/FLIGHT-1-LOG.md)). |
| `incoming/2026-12-27-f`, `-g` | **flight 6, "tension wheel"**: a temporary tension wheel on the drive belt in all 13 starts, 2.9.2 (f) and 2.9.4 (g). [Part, firmware, belt value and battery of every run](incoming/2026-12-27-f/tension-wheel.csv). The first runs with a tight belt: another drive than in every session before ([log](../../firmware/history/FLIGHT-6-LOG.md)) |
| `incoming/2026-12-28-a`, `-b` | **flight 7**: 3.0.0 with the tension wheel, told nothing: ten spins left (a), then ten whole runs, eight of them shows (b) ([log](../../firmware/history/FLIGHT-7-LOG.md)) |
| `incoming/2026-12-28-c` | **flight 8**: 3.1.1 with the tension wheel, told nothing: the lab with its seven sets, the sprint, curves, circles, fast turns, the slalom, the eight, the spins, the lab's pushes and random orders; three falls ([log](../../firmware/history/FLIGHT-8-LOG.md)) |
| `incoming/2026-12-29-a` | **flight 9**: 3.3.0, both algorithms for the first time: the lab in pairs, the same orders with set 2 and with set 4, to and fro at 0.5 m/s, hard stops, the slalom, curves, the eight; one run stopped by the app at 8° ([log](../../firmware/history/FLIGHT-9-LOG.md)) |
| `incoming/2026-12-30-a` | **flight 10**: 3.5.0, sets 5 and 6 for the first time, 27 minutes in three long runs of blocks: hard stops, to and fro, the slalom, tight curves, the eight, circles; set 5 against set 6 in run B; four falls, none in the eight ([log](../../firmware/history/FLIGHT-10-LOG.md)) |
| `incoming/2026-12-30-b` | **flight 11**: 3.6.0, set 7 for the first time, 43 minutes in five long runs of blocks (arcs and room; the slalom under sets 7, 5, 5, 7; the free ride three times); no fall, two stops for "a wall"; the yardstick for "forward" at every start ([log](../../firmware/history/FLIGHT-11-LOG.md)) |
| `incoming/2026-12-31-a`, `-b` | **flight 12**: 3.7.0, set 8 for the first time (a): the best of it, then the limit run with its six ladders, 13 rungs whole and 7 broken, then the free ride, which went off its course and down a flight of stairs; (b) one minute afterwards to see whether anything was broken ([log](../../firmware/history/FLIGHT-12-LOG.md)) |
| `incoming/2027-01-01-a`, `-b` | **flight 13**: 3.8.0, set 9 and the fence for the first time (a): standing at 20 and 10 kHz, ten rungs of the largest lean, circles that the fence ended before they began, catches, spins, dials in pairs; (b) the circles again, one to a start, and the free ride (measure it: `scripts/rungs13.py`, `scripts/shoves.py`; [log](../../firmware/history/FLIGHT-13-LOG.md)) |
| `delay/` | the sensor delay sets of bench days 1 and 3, as text ([what they are](delay/README.txt)): none gives a result |
| `rest/` | the robot lying still, motors off, 200 Hz: 2.0.0 on bench day 4 and 1.0.0 on bench day 2, for the sensor-filter check ([what they are](rest/README.txt)): both NOT CONFIRMED |
| `runs/<run>.csv.gz` | 200 Hz telemetry of one run, from 2 s before the motors came on to 2 s after they went off |
| `states/<session>.csv` | the reworked firmware's state frame, once a second while its motors are off (sessions s3, s4, s5) |
| `model/` | the plant model: equations (`dyn.py`, `body.py`), parameters, a steppable plant, [MODEL.md](model/MODEL.md) |
| `scripts/pack.py` | loader used by every other script |
| `scripts/tables.py` | all tables -> `results/*.md` |
| `scripts/model_check.py` | the model against the recordings -> `results/model_check.md` |
| `scripts/figures.py` | figures 1 to 6 -> `figures/*.png` |
| `scripts/belt.py` | the slack of the drive belt and the drive's delays -> `results/belt.md`, figure 7; with `--fit` also `model/belt.json` (needs scipy) |
| `scripts/slack.py` | the belt's slack and the drive's friction from the black boxes of flown runs, by `belt.py`'s reversals; `--check` holds it against the recordings at 200 a second |
| `scripts/side_by_side.py` | flown runs side by side, a column a run: shake, swing, catch, rocking, turns, waits, slack, friction (flight 6: before and with the tension wheel) |
| `scripts/jagged.py` | how jagged a flown robot balances front to back while it stands, and how far its drive wheel goes in each turn: flight 6 beside flight 7 |
| `scripts/coupling.py` | do leaning, pitching and turning influence each other? -> `results/coupling.md` |
| `scripts/compare_firmware.py` | **1.0.0 against 2.0.0** on 30 s standing runs: wheel peak, rocking, settling, drift, starts, and the difference in %; runs with a hanging cable are marked and left out ([bench day 3](../../firmware/history/BENCH-DAY-3.md#100-against-200)) |
| `scripts/refit.py` | fits the model again to the runs in the pack, and says whether that made it better (needs scipy) |
| `scripts/motors.py` | the reaction wheels' motors and drivers from every 200 Hz run: the drivers' rise, the delay, the ringing frame, what the motors can do, the battery -> `results/motors.md` (needs scipy) |
| `scripts/tyre.py` | how the tyre resists rolling and holds the heading, from the 200 Hz standing runs -> `results/tyre.md` (needs scipy) |
| `prep/import_session.py` | takes an exported session of the app or the toolkit into the pack |
| `prep/extract.py`, `prep/sources.json` | how the CSV files were made from the raw recordings, and what was known about each run |
| `results/`, `figures/` | the outputs, as committed |

## Reproduce

Python 3.10 or newer, numpy, matplotlib.

```
cd docs/research/data-pack/scripts
python tables.py         # results/standing.md, starts.md, limits.md, turns.md, timing.md
python model_check.py    # results/model_check.md and .json
python figures.py        # figures/fig1 ... fig6 (after model_check.py)
python belt.py           # results/belt.md, figures/fig7
python coupling.py       # results/coupling.md
```

The raw recordings are not published; they hold nothing more than the CSV files. `prep/extract.py <raw folder>` makes the CSV files
again from them, byte for byte.

## New recordings

An exported session ([recording format](../../../protocol/recording-format.md), version 1) becomes part of the pack with one command. It imports, replays the
safety rules, fits the plant model again and runs the firmware's acceptance tests on the new model:

```
python firmware/scripts/new_recording.py <session folder>            # report: firmware/build/refit/report.md
python firmware/scripts/new_recording.py <session folder> --adopt    # also puts the new model into model/, if it is better and everything passed
```

- **The import** (`prep/import_session.py`) checks everything first and writes nothing if anything is wrong: the columns, the steps of 5 ms, the values against the
  recording they were made from, and once more that no address, device, port, path, clock time or e-mail address is in it. Simulated robots and local recordings are refused.
- **A run from Bluetooth** (about 5 rows a second, no rates, no motor commands) is kept and listed, but `pack.index()` leaves it out, so that no table and no fit takes it.
- **Every fourth long run of a new session is held out** (`pack.held_out`): no fit may use it, so that it can judge the fit.
- After a change of the robot (belt tightened, other tyre, other motor), add `--since <first session after it>`: old runs would pull the fit the wrong way.
- What the fit cannot tell from standing runs, and leaves alone, is listed in [MODEL.md](model/MODEL.md#fitted-again-from-new-recordings-added-2026-12-16).

## Format

### `runs/<run>.csv.gz`

| Column | Unit | Meaning |
|---|---|---|
| `t` | s | time since the first motor command of the run (negative before), one row per 5 ms tick |
| `roll`, `pitch` | deg | sideways and front-to-back lean as the angle sensor reports it. Not zero when upright: the robot balances near roll 3, pitch 1. Positive pitch leans forward (forward = where the joystick's forward command drives it). Roll stays within ±90, pitch covers ±180: lying down, as it usually lies, pitch reads about -93 to -99 |
| `yaw` | deg | heading, estimated by the angle sensor's own processor (no magnetometer: it drifts). Positive = turned left. Integrating `gyro_yaw` does not reproduce it exactly: over a 1.5 s turn the two differ by up to 30 %, over a whole run by up to 8°, and in run u10-9 the heading jumped 12° in one tick |
| `gyro_roll`, `gyro_pitch`, `gyro_yaw` | counts | rates, 16.4 counts per deg/s |
| `fly_a`, `fly_b` | units | flywheel speeds: encoder counts per 5 ms divided by 20, cut towards 0 (about 1 revolution per second per unit). A left turn drives both negative |
| `drive` | counts | drive wheel encoder counts per 5 ms; positive = rolling forward (seen when it caught a forward lean) |
| `pwm_a`, `pwm_b` | PWM | flywheel motor commands, limit ±3500 (of 3599) |
| `pwm_c` | PWM | drive motor command, limit ±6000 (of 7199). All three are 0 while the motors are off |

### `runs/index.csv`

`run` (session and stretch number), `session`, `firmware`, `settings` (the three pages of gains: roll P I D, turn-rate P I | turn-rate D,
flywheel speed P I, pitch P I | pitch D, drive speed P I, heading P I), `features` (1.0.0 only), `start_rec_s` (seconds since the
recording began), `seconds_on`, `roll_at_start`, `pitch_at_start`, `peak_fly`, `peak_drive`, `firmware_reason_after` (1.0.0: the reason
code its next state frame showed; 0 = none, 3 = flywheel too fast, 7 = no command for 3 s), `started_by`, `ended_by`, `keys`, `note`, `source` (`usb`: 200 rows a second; `bluetooth`: the status line, about 5; `fast`: the open firmware's fast data over Bluetooth, 50 or 25 rows a second, everything but the gyro, the speeds as means over a row: `prep/fast_frames.py` reads the frames), `rate_hz`.

The stock program changes one gain by itself: the turn-rate I in use climbs to 90 during a spin and settles at 20, whatever the settings say.
The zeros stored in the robot were roll 3.0 and pitch 1.0 in every run.

### `states/<session>.csv`

`rec_s`, `frame` (index of the next telemetry frame), `version` (100 = 1.0.0), `mode` (0 off, 1 running, 2 fault hold), `reason`, `flags`
(1 saved settings in use, 2 none saved, 4 zeros changed in RAM, 8 watchdog reset, 16 last calibration refused), `zero_roll`, `zero_pitch`,
`features`, `deadzone`, `tick_us_max` (longest control step since power-on, as measured by the firmware; see below), `battery_v`, `ticks`
(control steps since power-on), `imu_missing`. Reasons are listed in [the protocol notes](../../devices/unicycle/protocol.md#reworked-firmware-private).

### Sessions

| Session | What |
|---|---|
| `2026-12-13-u8`, `u9a`, `u9b` | stock program, factory gains, then pitch D 40; the 14 Hz shake and a bad start |
| `2026-12-13-u10-*` | stock program, one gain changed per run towards the calm settings; spins, a runaway during a held spin |
| `2026-12-14-s3` | 1.0.0 lying down: refused starts, damaged frames (state frames only, no motor ran) |
| `2026-12-14-s4` | 1.0.0 standing: 13 runs. Extras off (runs 00 to 03), then on after a power cycle; stop key, damaged stop, held turns, link cut |
| `2026-12-14-s5` | 1.0.0 standing: two 30 s runs; a zero calibration refused, six short turn bursts |

All runs on a hard floor (s4 and s5 on a mat), robot started upright by hand, 30 s limit set by the controlling app.

## What the data show

| Result | Where |
|---|---|
| The balance point moves by about 0.5 deg between runs and sessions (2.5 to 3.6 against a stored 3.0) | `starts.md`, figure 1 |
| 1.0.0 with extras on sways sideways no more than the stock program (sd median 0.09 against 0.12 deg); over a whole run its flywheels held about 6 against each other, with extras off 30 | `standing.md`, figure 2 |
| Front-to-back shake (7-25 Hz) was higher in the 1.0.0 runs after a power cycle, all with extras on: median 4.6 deg/s (3.4 to 6.6) against 3.3 (2.3 to 4.2) for stock and 2.8 with extras off before it; the cause is not separated | `standing.md`, figure 2 |
| A short turn of 1.0.0 is cut after 0.1 to 0.5 s and the body turns back at 22 to 28 deg/s; stock spins keep most of their turn | `turns.md`, figure 3 |
| A start while the robot is still held runs the flywheels to about 95 within 0.3 to 0.6 s; 1.0.0's speed stop ended all three | `starts.md`, `limits.md`, figure 4 |
| No good run came near 1.0.0's stop limits (fastest flywheel 49 in its full runs, 69 in the stock runs) | `limits.md` |
| The loop time 1.0.0 reports jumps by about 1 ms (983 to 990 µs): a timer read race; the real longest step is about 2.45 ms of 5 | `timing.md`, figure 5 |
| The drive belt is slack: the motor turns 8 to 10 encoder counts before the wheel does, and the body is pushed about 25 ms after the motor has turned round | `belt.md`, figure 7 |
| The plant model predicts flywheel speeds 0.5 s ahead with r² 0.96 to 1.00, held-out runs included | `model_check.md`, figure 6 |

Not in the pack, because the events were logged by the controlling app, not by the robot: the stop key took the motors off 0.03 s after its
frame, and a cut link stopped 1.0.0 3.03 s after the last frame. Both are reported in the
[unicycle findings](../../devices/unicycle/findings.md).

## Sanitised

No Bluetooth or MAC addresses, device names, serial ports, user or machine names, or file paths. No wall-clock times: only seconds since a
recording began, and dates. Gzip headers carry no file name or time.
