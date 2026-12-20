# Bench day 5: log

Running log of bench day 5, 2026-12-20, evening: [BENCH-DAY-4](BENCH-DAY-4.md) again from step 1, with the CoS decisions at its head. Bench mode, the owner alone at the robot. Newest part last. Nothing under `firmware/`
is changed. The full record, with private paths and helpers, is in the owner's private folder.

## Part 0: the decisions, before anything else

CoS decisions given with the session's order (also in [BENCH-DAY-4](BENCH-DAY-4.md) and the [ledger](../development/LEDGER.md), section 4l):

1. **`sensor_filter.py` is advisory only from today.** Firmware 1.0.0 fails the same check and balances fine, so the check is wrong, not the sensor. It is run and logged, it never blocks.
2. **No new gates today.** Safety = the firmware's own stops, "Bench day" on (lean 5°, wheel 40 after 2 s, wheel 60), Space and B. The microphone is not required.
3. **2.0.0 stays on the robot.** After a fall or a stop: look at the recording, say what happened in one line, try again, at most three tries per step. Firmware 1.0.0 goes back only if 2.0.0 cannot stand at all after three tries.

The day's order: write 2.0.0 (the owner's approval and yes), read back, confirm; the switch-on check (battery, timing, nothing moves); the balance point, three holds; standing 3 s, 10 s, 30 s three times; the data runs of
BENCH-DAY-4; then CD-19 (2.0.0's link-loss stop on the robot) and CD-20 (the lines of `.claude/CLAUDE.md`, the owner approves); `compare_firmware.py` on today's 30 s runs against bench day 3's runs of 1.0.0.

## Step 1: 2.0.0 written and confirmed

- The robot lying, switched off, USB in. Heard over USB: firmware 1.0.0, battery 3.6 V. Read out (read-only, two reads the same): exactly firmware 1.0.0, as on bench day 4.
- **The owner's flash approval, typed: "i approve"** (2.0.0 today; 1.0.0 back only if 2.0.0 cannot stand after three tries). The checksum `2f120c54...` read aloud and shown; **the owner's yes: "yes"**.
- **2.0.0 written and read back: every byte right**, 94 s.
- **Found: 2.0.0 came up in "hardware fault"** (mode 4, flag 256): the angle sensor did not answer at all, every tick late, angles and wheels 0, motors off. The app therefore did not see the robot lying and did not read its version.
  Most likely the sensor (or its bus) hung during the read-out's reset of 1.0.0 just before the write, while USB fed the board the whole time; nothing resets the sensor but a power-off. On bench day 4 the same sequence worked.
  **Fix: USB out for 5 s, then in** (switch off throughout; the second of 2.0.0's three trial starts). After it the sensor answered at once.
- The app connected: Open firmware 2.0.0 on trial; the confirming restart (0.6 s gap, a garbled line); connected again: **"Firmware confirmed"**, flag 1024 gone.
- Read out once more: **the same as the written file** (`same_image.py --started`). After that reset the sensor answered normally (mode 0, flags 2).
- **For the firmware (clean-room)**: a sensor that does not answer at power-on is held as a hardware fault until power-off, which is as specified (03-control). Whether 2.0.0 should free a hung sensor bus itself at power-on (the usual nine clock pulses) is a question for a clean-room session.

## Step 2: switched on

- Switched on, hands off for 20 s: **nothing moved** (every motor command 0), battery 25.0 V, longest control step 0.96 ms, the sensor late in 0 ticks, no watchdog reset.
- `sensor_filter.py`, **advisory only (CoS)**: NOT CONFIRMED, 0.52 / 0.49 / 0.50 (limit 0.55; noise about one count), as on bench day 4 and as 1.0.0. Logged, no gate.

## Step 3: the balance point

- Try 1: 3.1 / 0.5, 2.0 / 0.3, 1.3 / 0.9 (sideways / front to back): 1.8° apart, the app refused them. The third slid down to the left during its hold.
- Try 2: **2.7 / 0.7, 2.9 / 0.7, 2.8 / 0.1: they agree**, sideways inside 2.5 to 3.6, front to back 0.1 to 0.7 (the plan says 0.3 to 1.3; the third a little low). The day's balance point: about 2.8 / 0.5.
- Leaned towards FORWARD by hand: **front to back rose from 0.6° to 25°**, so it grows towards FORWARD.
- The owner asked for every instruction to be spoken as well; from here on the PC says each one aloud.

## Standing (each run: the checklist, one yes per point; "Bench day" on; the guide levels and counts; Enter on GO)

| Run | Length | Result | Wheels first 2 s / after | Lean max | Soft start | Longest step | Rocking front to back |
|---|---|---|---|---|---|---|---|
| 1 | 3 s | **stood**, time limit; motors off 16 ms after the stop | 27 / 26 | 0.80° | 0.55 s | 1.32 ms | 0.24° |
| 2, try 1 | 10 s | stopped at 2.7 s by "Bench day" (wheels -39 / 41, limit 40 from 2 s) | 35 / 52 at the stop | 1.13° | 0.55 s | 1.27 ms | 0.19° |
| 2, try 2 | 10 s | **stood**, time limit; motors off 15 ms after | 22 / 34 | 0.93° | 0.36 s | 1.30 ms | 0.24° |

- **The first stand of the open firmware 2.0.0 on the real robot**: run 1, 3 s.
- Run 2, try 1, in one line: it stood, but from 0.7 to 1.5 s it leaned 0.6 to 0.9° to one side after the release and the reaction wheels ran up against it (about 15 a second) to Bench day's 40 before the slow trim brought them down. No fault of the firmware's; tried again (CoS: three tries a step).
- Rocking is the standard deviation of front to back from 1.5 s to the end in these short runs.
