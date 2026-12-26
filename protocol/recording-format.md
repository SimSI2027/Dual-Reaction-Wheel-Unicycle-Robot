# Recording format, version 1

How the Balance Control app and the toolkit record a session with a robot, and what the sanitised export looks like. Whoever reads or
writes recordings follows this page; [`recording-example.jsonl`](recording-example.jsonl) is a small valid recording that the C# and the
Python tests read.

Two things, kept apart:

| | Local recording | Export |
|---|---|---|
| What | everything, as it happened | the same, sanitised, in the form of the [test-data pack](../docs/research/data-pack/README.md) |
| Where | `%LOCALAPPDATA%\BalanceControl\recordings`, never leaves the PC by itself | a folder the operator chooses |
| Holds | the start time (UTC), free text of the event log | no clock time, no names, no addresses, no paths |

**A Bluetooth address, a device name or a serial port is never written, not even into the local recording.**

## Which data at which rate

| Source | Robot | Telemetry | Written by |
|---|---|---|---|
| `app` | unicycle | the status line over Bluetooth, about 5 a second: angles, battery, wheel speeds, one settings page | the app, by itself, for every connection |
| `app` | unicycle, open firmware from 2.0.4 on, with the app's "Fast data without the cable" on | besides the status line, the firmware's **fast data**: 50 (or 25) frames a second with angles, heading, wheel speeds and motor commands, and its state once a second | the app, by itself, while armed |
| `app` | bicycle | 25 a second: roll, rate, reaction wheel; settings and battery about once a second | the app, by itself |
| `usb` | unicycle | every control step, 200 a second: angles, heading, rates, wheel speeds, motor commands | `stm32bc uni record <port>`, listen only, beside the app |

The app never opens a serial port (a byte on the bicycle's USB port freezes it), so the 200 Hz stream comes from the toolkit. It is a
recording of its own; the export joins it to the app's recording of the same time. Without it the export holds the Bluetooth rows only.

Runs are made without the USB cable since bench day 7 (the cable pulls at the robot), so a run's data come over Bluetooth: the fast data
(`docs/firmware-spec/02-protocol.md`, PR-19 to PR-21) are binary frames of 13 bytes between the status lines, each with a checksum.

## The file

- Name: `<yyyyMMdd-HHmmss>-<source>.jsonl` (local time) while it is written; afterwards compressed to `.jsonl.gz`. Readers take both.
- Text, UTF-8, one JSON object per line, `\n` at the end of each. Written as it happens and flushed at least once a second: after a crash
  everything up to the last second is there. A last line that is cut short is ignored.
- Every object has `k` (what it is) and `t` (seconds since the recording began, monotonic clock, up to 4 decimals, never going back by
  more than 0.1: two threads may write).
- **Unknown kinds and unknown fields are skipped, not errors.** A reader refuses only a first line that is not a `recording` or whose
  `format` is higher than it knows. A field that is not known is left out, not written as 0.
- Numbers are in the robot's own units, as in the data pack. Angles in degrees.

## Lines

### `recording`: the first line

```json
{"k":"recording","t":0,"format":1,"source":"app","program":"0.6.2","robot":"dual-reaction-wheel-unicycle","demo":false,"start_utc":"2026-12-16T21:04:05.123Z","settings":{"bench_day":false,"countdown_start":false,"experimental_fw2":true,"test_conductor":true}}
```

| Field | Meaning |
|---|---|
| `format` | 1 |
| `source` | `app` or `usb` |
| `program` | version of the app or the toolkit |
| `robot` | `dual-reaction-wheel-unicycle`, `self-balancing-bicycle`, or the id of another profile |
| `demo` | true for a simulated robot |
| `start_utc` | wall clock at `t` = 0; local recordings only |
| `settings` | the app's settings that matter for driving, as an object; new ones may appear |

### Telemetry

| `k` | Fields | Meaning |
|---|---|---|
| `rx` | `hex` | the bytes of one notification, exactly as received. Replaying these gives the session again |
| `s` | unicycle: `roll`, `pitch`, `fly_a`, `fly_b`, `drive`, `battery`, `page` (five integers). Bicycle: `roll`, `rate`, `wheel` | one decoded status line or fast packet. It repeats what is in `rx`, so that a reader needs no parser |
| `tag` | `tag`, `raw` | bicycle: one slow packet (battery or a gain) |
| `bad` | `hex` | a line or packet that could not be read |
| `fd` | `tick`, `every`, `roll`, `pitch`, `yaw`, `fly_a`, `fly_b`, `drive`, `pwm_a`, `pwm_b`, `pwm_c`, `lost` | unicycle, fast data: one data frame. `tick`: the robot's count of control steps since switch-on (5 ms each), so two lines are `every` (4 or 8) apart unless a frame was lost; `lost`: frames missing just before this one (left out if 0). Angles in degrees, `yaw` the heading in full (the frame carries it modulo 163.84°); `fly_a`, `fly_b` in the status line's units and `drive` in counts a control step, each the **mean** over the frame's steps (quarters, not cut to whole numbers as over USB); the motor commands in steps of 56 (`pwm_a`, `pwm_b`) and 96 (`pwm_c`) |
| `fs` | `tick`, `mode`, `reason`, `battery_v`, `yaw`, `est_roll`, `est_pitch`, `late` | unicycle, fast data: the firmware's state, once a second (once in two seconds from 2.1.1, which sends `fl` in between) and whenever its mode changes: mode and reason as in `f2`, the balance point in use, how many sensor readings came late |
| `fl` | `tick`, `phase`, `asked`, `phase_s`, `sweeps`, `to_go`, `plan_common`, `plan_speed`, `grip`, `creep`, `stop_cost`, `gentle`, `strength`, `steering`, `tyre` | unicycle, fast data of open firmware 2.1.1 and later: what the control law learned and is about, once in two seconds (firmware-spec, "Law"). `tick`: the control step of the `fd` line before it (left out if there was none yet); the frame was made within the 4 or 8 steps after that |
| `bb` | `hex` | unicycle, open firmware 2.3.0 and later: one frame of the black box that the app fetched after a run (firmware-spec PR-22), its 13 bytes as they came: the head of a slot, ten bytes of its records, or its end. `prep/fast_frames.py` (`box`) puts the slots together and checks them: every control step of the run's interesting moments |
| `fn` | `tick`, `what`, `turn_law`, `drive_law`, `a`, `b` | unicycle, open firmware 2.3.0 and later: what the control law told by itself (firmware-spec PR-23): 1 laws chosen, 2 a wall felt, 3 rolled back, 4 the heading let go, 5 a drive ended with its reaction wheels used up; the laws in use, and two numbers that depend on `what` |
| `f1` | `v`: 12 numbers | USB only: one control step: roll, pitch, yaw, gyro roll, pitch, yaw, `fly_a`, `fly_b`, `drive`, `pwm_a`, `pwm_b`, `pwm_c`: the data pack's columns, in their order |
| `f2` | `layout` (1 or 2) and the fields below | USB only: the firmware's state, once a second |
| `f3` | `event`, `tick`, `args` (3 integers) | USB only: an event of firmware 2.x |

`fly_a` and `fly_b` are reaction wheels A and B (the names of the data pack's columns). `f1` lines have no clock of their own: their `t` is when
the PC read them, in blocks. Steps are 5 ms apart; count them, and use `t` only to find gaps and to join recordings.

`f2`, layout 1 (firmware 1.x): `version`, `mode`, `reason`, `flags`, `zero_roll`, `zero_pitch`, `features`, `deadzone`, `tick_us_max`, `battery_v`,
`ticks`, `imu_missing`. Layout 2 (2.x, [F2](../docs/firmware-spec/02-protocol.md)): `version`, `mode`, `reason`, `flags`, `zero_roll`, `zero_pitch`,
`est_roll`, `est_pitch`, `features`, `tick_us_max`, `tick_us_last`, `battery_v`, `ticks`, `imu_late`, `frames_ok`, `link_errors`, `watchdog_resets`.

### What was sent

| `k` | Fields | Meaning |
|---|---|---|
| `tx` | `n`, `hex`, `name`, `why` | a frame goes out. `n` counts up from 1. `name` and `why`: see below the table |
| `ack` | `n`, `ok`, `ms`, `error` | what became of frame `n`: acknowledged by the Bluetooth stack after `ms`, or not. **Not** proof that the robot acted |

Names of frames. Both robots: `stop`, `forward_left`, `forward_right`, `back_left`, `back_right`. Unicycle: `neutral`, `start`, `forward`, `back`,
`spin_left`, `spin_right`, `next_page`, `gains_1` to `gains_3`, `calibrate`, `factory_zero`; firmware 2.x: `show_flags`, `show_belt`, `set_belt_slack`,
`set_belt_change`, `turn_by`, `end_turn`; firmware 2.3.0: `fetch_box`, `law_TD` (turning law T, driving law D); firmware 2.4.0: `fetch_box_S` (slot S, 0 to 5), `box_fetched`; firmware 2.5.0: `come_home`; firmware 2.7.0: `forward_by`, `back_by` (a drive by distance; its quarter turns of the drive wheel are in `hex`, 5.2 cm each). Bicycle: `steer_left`, `steer_right`, `forward_slow`, `back_slow`. The bytes are in `hex`. `why` says in words what
led to it ("start (Enter key)"); do not parse it.

### What happened

| `k` | Fields | Meaning |
|---|---|---|
| `state` | `armed`, `running`, `supervised`, `mode`, `stop_confirmed`, `run_limit_s` | written whenever one of them changes |
| `event` | `cat`, `sev`, `msg`, `detail` | a line of the event log. `cat`: `safety`, `state`, `connection`, `telemetry`, `app` (frames are in `tx`). `sev`: `info`, `warning`, `error`. The words may change from version to version: do not parse them |
| `fw` | `version`, `name`, `reason`, `flags`, `zero_roll`, `zero_pitch` | what the robot said about its firmware; again whenever it changes. `version` 0: the program it came with |
| `page` | `page`, `values` (five integers) | a settings page as the robot shows it, when it was read or changed |
| `set` | `name`, `value` | a setting of the app that changed during the session |
| `mark` | `script`, `step`, `what`, `text` | test conductor: `what` is `begin`, `done`, `skip`, `repeat`, `back`, `confirm`, `note` or `end`. `step` is the step's id (`E3`, `B4`, ...) |
| `voice` | `dir`, `text`, `conf`, `taken` | `dir` `said` (by the app) or `heard`. `conf` is the recogniser's confidence 0 to 1. `taken`: the app acted on it |
| `sound` | `heard`, `ms` | the sound check before the first countdown: `heard` the owner's answer at the robot; `ms` from the moment the app said the word to its sound at the microphone, the middle of the measured ones, missing without a microphone. Written again at the head of each later session of the same app run |
| `input` | `drive`, `turn` | the direction the operator holds, -1, 0 or 1 each (+ = forward, + = left), when it changes |
| `end` | `why`, `lines` | the last line: `disconnected`, `lost`, `closed`. Missing after a crash |

## Runs

A **run** is a stretch with the motors on. In a `usb` recording: `f1` lines whose `pwm_a`, `pwm_b` or `pwm_c` is not 0, stretches less than 0.5 s apart
taken as one (as in the data pack's `prep/extract.py`). In an `app` recording: from the `state` with `running` true to the one with `running`
false; where it holds fast data, the same rule as over USB on its `fd` lines, by the robot's `tick`.

## Export

```text
<session>/
  recording.jsonl.gz          the app's recording, sanitised (and usb.jsonl.gz, if there was one)
  runs/<session>-<nn>.csv.gz  one per run, the data pack's columns
  runs/index.csv              one line per run, the data pack's columns, and two more at the end: source, rate_hz
  states/<session>.csv        layout 1 state frames, if there was a USB recording of firmware 1.x
  states2/<session>.csv       layout 2 state frames: rec_s, frame, then the fields of layout 2 above
  law/<session>.csv           what the control law told (`fl`), if the firmware sent it: rec_s, frame (the robot's control step), run (its
                              number in this session as in runs/, -1: in none), t (seconds in that run, on the robot's clock), then the fields of `fl`
  README.txt                  what it is, and that it was sanitised
```

- `<session>` is the date and a letter for the session of that day: `2026-12-16-a`. The date is the only trace of time.
- `runs/*.csv.gz` has the header `t,roll,pitch,yaw,gyro_roll,gyro_pitch,gyro_yaw,fly_a,fly_b,drive,pwm_a,pwm_b,pwm_c`. From USB: one row per
  5 ms, from 2 s before the motors came on to 2 s after (`t` counts from the first motor command). From Bluetooth: one row per status line, the
  columns Bluetooth does not carry **empty**, `t` from the start frame; `rate_hz` is then about 5. From fast data (`source` `fast`,
  `rate_hz` 50 or 25): one row per data frame, from 2 s before to 2 s after as over USB, `t` by the robot's own count of steps (a lost
  frame leaves a gap of whole rows), the three gyro columns empty. A run that has several sources is exported once: from USB if there
  is one, else from fast data, else from the status lines. **A reader that fits a model takes only runs whose `source` is `usb`**, or
  knows what it does with 50 rows a second whose speeds are means.
- `index.csv`: `firmware` is `stock`, `rework 1.0.0` or `open 2.0.0` by the version the robot reported (`unknown` if it was never read); `settings` the
  three pages of gains as they were at the start; `keys` the directions held with their times, and the moves of the app's test pattern (no key is held), each marked `(test pattern)`; `started_by`, `ended_by` from the app's
  recording; `note` the conductor's script and step, if one was running.
- The gzip header carries no file name and no time, so the same recording gives the same bytes.

### What sanitising does

Every line is built again from the fields on this page; anything else is dropped. Then:

- `start_utc` is removed. `t` stays: seconds since the recording began.
- In the free text (`msg`, `detail`, `why`, `error`, `text`, `name`) these are replaced by a word in square brackets: Bluetooth and MAC addresses, device
  ids and GUIDs, device names, serial ports, file paths, the Windows user and computer name, e-mail addresses, clock times, IP addresses.
- `rx` and `bad` stay only if they are what a robot of this project sends (printable status text, the bicycle's packets, or frames of fast
  data **whose checksum is right**, with the status text between them); other bytes are dropped.
- **At the end the finished files are searched for all of these once more. If anything is found, the export is deleted and reported as failed.**

## Changes of this format

A new field or kind does not change `format`. A changed meaning does.

| Format | Date | |
|---|---|---|
| 1 | 2026-12-16 | first version |
| 1 | 2026-12-21 | new kinds `fd` and `fs`, new source `fast` in an export's index: the open firmware's fast data over Bluetooth |
| 1 | 2026-12-23 | new kind `fl` and `law/<session>.csv` in an export: what open firmware 2.1.1 tells of its control law. A recording without them reads as before |
| 1 | 2026-12-23 | new kinds `bb` and `fn`: the black box and the notes of open firmware 2.3.0; new frame names `fetch_box` and `law_TD`. A recording without them reads as before |
| 1 | 2026-12-24 | new frame names `fetch_box_0` to `fetch_box_5` and `box_fetched` (open firmware 2.4.0: the black box slot by slot). The `bb` lines are as they were |
| 1 | 2026-12-24 | new frame name `come_home` (open firmware 2.5.0); its notes 6 to 8 (place, direction, home reached) are `fn` lines as the others |
| 1 | 2026-12-26 | new frame names `forward_by` and `back_by`, and `turn_by` also with ±180° and ±360° (open firmware 2.7.0); its notes 9 (a drive is over), 10 (a touch from the side) and, from 2.8.0 on, 11 (what the filter learnt of its sensor) are `fn` lines as the others |
