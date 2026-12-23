# Bench day 2

> **Over, and replaced by [BENCH-DAY-3](BENCH-DAY-3.md)** (2026-12-20). Kept as the record of the day and for the proofs S1 to S7 in part G.

Four measurements, then a GO or NO GO, and only with a GO the first start of the open firmware 2.0.0. Read one step aloud, wait for the answer, go on.

**Nothing here is approved by being written here.** Three things each need the owner's yes, in words, on the day: writing the bench program (A6), writing 2.0.0 (E2), writing the
old firmware back (H2). The flash approval is the user's own, typed in the bench session on the day. Each start needs the normal arming flow. The rules of [BENCH-GUIDE](../BENCH-GUIDE.md) hold all day; the first three are: the owner stands at the power switch; battery
off whenever the chip is read or written; something moves that should not: switch off, stop for the day.

Owner = at the robot. PC = whoever sits at the computer; for an owner alone see [who does what](BENCH-DAY-2-READINESS.md#6-the-people). `<USB>` = the robot's USB port, `<BT>` = its outgoing Bluetooth port.

**Changed by the F1 review (2026-12-19), marked *(F1)*:** why, and the GO and NO GO list in one place, in [BENCH-DAY-2-REVIEW-F1](BENCH-DAY-2-REVIEW-F1.md). Nothing was loosened.

***(S20)* The user works alone** (CoS decisions, 2026-12-19, [log](../../development/history/S20-LOG.md)):

- **The app's "Bench day" setting is on for every start of the day**, whatever the program on the robot. It ends a run at a reaction wheel above 40 later than 2 s after GO, at any reaction wheel at 60, and at a lean over 5°, says so
  aloud and shows it. It can only stop sooner, never later. Space, B on the controller and the word "stop" still stop.
- **Run lengths: 3 s, then 10 s, then 30 s**, in this order, the next only after a good one. **Standing only**: no driving, no turning.
- **Firmware 1.0.0 goes back on at the end (H2 to H5), always.** 2.0.0 is kept on the robot only on a later day, after its recordings are reviewed.

***(S18)* Who builds: the bench session that leads the day, alone** (Q46). A2 and D1 write only into `build/bench-day-2/`, which git ignores; nothing under `firmware/` changes, and a test holds that. The values go into a file there,
the recordings are read where they are. The host tests (A3) were run in the clean-room session that named the commit to build. The owner's yes before each write is unchanged. In this plan `python` is the project's own
(`.\.venv\Scripts\python.exe`): another one may lack the compiler.

## A. Prepare

| # | Who | Do | Good when |
|---|---|---|---|
| A1 | Owner | Charge both batteries. Have ready: tape, pen, tape measure, two thick soft cushions, mat, long USB cable, safety glasses | at least 24 V |
| A2 | PC | `python firmware/scripts/build_target.py --bench --out build/bench-day-2`; copy [bench-day-2-values.toml](bench-day-2-values.toml) to `build/bench-day-2/values.toml` | `build/bench-day-2/bench_push.bin` has the sum in [BENCH-GUIDE](../BENCH-GUIDE.md), part A |
| A3 | PC | `git diff --stat <the commit to build, from the ledger> -- firmware` and `git status --short firmware`; look at CI for that commit | both empty; green |
| A4 | Owner | Battery off, USB in, robot lying down | nothing moves |
| A5 | PC | `stm32bc dump <USB> --sequence auto`, then `same_image.py <image of firmware 1.0.0> <read-out>` | the same: the way back is proven |
| A6 | Owner | **Say yes to writing `bench_push.bin`**, or the day ends here | yes |
| A7 | PC | Write it with the owner's write tool, read out, `same_image.py bench_push.bin <read-out>` | the same |

## B. Drive direction and wheel size (battery off all the time, USB in)

With the battery off no motor can move. PC types over `<BT>`, 9600 baud.

| # | Who | Do | PC types | Good when |
|---|---|---|---|---|
| B1 | Owner | Hold it upright, still | `up` | "Upright noted" |
| B2 | Owner | Lean it to the mark FORWARD, hold | `forward` | "Forward noted" |
| B3 | Owner | Upright, then lean it to the mark LEFT, hold | `left` | `ROLL_AXIS 1`, `ROLL_SIGN (-1)`, `PITCH_AXIS 0`, `PITCH_SIGN (-1)`. Anything else: the marks are wrong, stop |
| B4 | Owner | Tape a line on the tyre and one on the floor below it | | |
| B5 | Owner | Stand it upright on the floor line, hands on the frame | `zero` | |
| B6 | Owner | Roll it **towards FORWARD**, five full turns, without slipping. Tape a second line there | `roll 5` | **`DRIVE_ENCODER_SIGN (-1)`**. Write down `DRIVE_COUNTS_PER_TURN` |
| B7 | Owner | Measure from line to line | | written down, in mm |
| B8 | Both | B5 to B7 once more | | sign again -1; counts and way within 1 % |
| B9 | Owner | Measure across the drive wheel, twice, in two directions | | within 2 mm |
| B10 | Owner | Robot upright: measure from the floor to the sensor's chip, twice | | within 5 mm |

**The sign is +1?** NO GO. Bench day 1 then had the drive the wrong way round, and 2.0.0 would fall at once. Do not change it by hand: the motor's direction hangs on the same sign.

## C. Sensor delay, the body rocking freely

Day 1's test was not valid: the robot bounced. The bench program's own `delay` is not used any more: on a body that swings slowly it calls a late sensor GOOD ([S13-LOG](S13-LOG.md), step 5).

| # | Who | Do | PC types | Good when |
|---|---|---|---|---|
| C1 | Owner | Lay it on its side on the two soft cushions. Only the frame touches them; all three wheels turn freely | | |
| C2 | Owner | Push the frame with one finger and let go | | it rocks softly and **never lifts off or knocks**. Else: more cushion |
| C3 | Owner | Lay the USB cable loose, it must not pull | | |
| C4 | PC | Second window: `stm32bc log <USB> --label delay-1` (listens only) | | it runs |
| C5 | Owner | Hands off. Battery **on**. Hand on the switch | | nothing moves |
| C6 | PC | Right level first | `enable 0` | taken |
| C7 | PC | One push. Watch: the wheel turns, the frame sways | `pulse a 1 300 400`, then `go` with its number | "Push over: its time was over" |
| C7a | PC | *(F1)* `python firmware/scripts/sensor_delay.py <the .bin so far>` in a third window *(S18)*: "push 1: wheel A counted …". Write it down | | direction 1: **up** (positive); direction 0: down; the same for A and B, as on bench day 1. Else stop: a direction is not as noted, **NO GO** |
| C8 | PC | Wait until it lies still. The next push, the same way | `a 0`, `b 1`, `b 0`, then all four again, **four times in all** *(F1: was twice)* | sixteen pushes, eight with each wheel |
| C8a | PC | *(F1)* After the first four: the same command again | | each of the four says "explained" 95 % or more, and which way its wheel counted: A and B, up at direction 1, down at 0. Else: other cushions now, not after sixteen. *(S18)* Once it says "safe since push …", the set is enough |
| C9 | PC | End the window of C4; `python firmware/scripts/sensor_delay.py <its .bin file>` | | **GOOD**, with its ms, **and between 2 and 10 ms** *(F1)* |
| C10 | Both | C4 to C9 once more, `--label delay-2` | | GOOD, within 2 ms of the first |
| C11 | Owner | Battery **off** | | |

"NO RESULT": it bounced or the cable pulled. Other cushions, repeat. "TOO LATE": **NO GO**, go to part H.

*(F1)* **Under 2 ms is not GOOD**, and since S18 the script says NO RESULT then. The sensor's own filter is 2.8 ms late by its datasheet; about 3 ms is what to expect. A smaller number means the measurement is wrong: repeat. The script
needs eight good pushes, three of them with each wheel, and more than half of all; sixteen leave room for some that do not count.

## D. GO or NO GO

| # | Who | Do | Good when |
|---|---|---|---|
| D1 | PC | Fill in `build/bench-day-2/values.toml`: all ten numbers as they were read, which way each reaction wheel counted at direction 1 and at 0 (C7a, C8a), both recordings. The owner compares it with the paper. Then `python firmware/scripts/fill_and_build.py` *(S19: a little over two minutes; give it ten)* | "GO as far as the PC can tell", and a SHA-256 |
| D2 | PC | Read the five values and the sum aloud (it is also in the `.sha256` file beside the image); `git status --short firmware` | the owner has them written down; empty |

**GO** needs all of these. One missing = NO GO, part H:

- [ ] D1 says GO. It is never helped along by changing a limit or a number.
- [ ] B: the sign was -1 both times. C: GOOD both times, both between 2 and 10 ms *(F1)*.
- [ ] *(F1)* C7a: both reaction wheels counted up at direction 1 and down at 0.
- [ ] Nothing moved today that should not have, and no "watchdog" message came.
- [ ] Battery at least 24 V. Owner rested, time left, nobody else in the room.
- [ ] The owner says "go".

## E. 2.0.0 onto the chip, lying down

| # | Who | Do | Good when |
|---|---|---|---|
| E1 | Owner | Battery off, USB in, robot lying on the mat | |
| E2 | Owner | **Say yes to writing 2.0.0**, after hearing its SHA-256 | yes |
| E3 | PC | App ready on the PC: built from `main` the evening before *(S19; was 0.6.2)*, Settings, Experimental: "Open firmware 2.x" on and *(S20)* **"Bench day" on**. Not connected yet | both seen on |
| E4 | PC | Write `build/bench-day-2/open-firmware-2.0.0-whole-chip.bin` to 0x08000000, erase first, no option bytes, no protection | the tool reads back the same |
| E4a | Owner | *(F1)* Lay the cable so that nothing pulls at it. From now until E6a: do not touch the robot, its button or the cable | |
| E5 | PC | Leave the ROM loader by a reset and **connect the app at once**. Open no other port, start no recorder | version 2.0.0, four pages of settings; the app says "Firmware on trial" |
| E6 | Owner | Hands off, leave it lying for one minute. *(S19)* PC: **no read-out and no look at the chip before E6a**; one look costs two starts, and with the first that is all three | after 30 s it restarts itself once |
| E6a | PC | *(F1)* Read the flags in the app | **"on trial" is gone**: the Dashboard says "Firmware confirmed" *(S19: the app asks by itself every 45 s; disconnecting and connecting again asks at once, and Bluetooth resets nothing)*. Still there after two minutes: stop, do not switch anything, look at [the review](BENCH-DAY-2-REVIEW-F1.md), point 1 |
| E7 | PC | Disconnect. Read out; `same_image.py <that file> <read-out> --started` | the same |

***(F1)* Before E6a says "confirmed", every reset counts, and the third is the last**: leaving the ROM loader is the first; a serial port opened on this board's USB adapter can be one; **with the battery off the board lives
on the USB cable, so a loose plug is one** (bench day 1 lost USB three times while the robot was handled). After the third, or after one watchdog reset, the bootloader starts nothing any more (its light blinks twice a second,
nothing moves): 2.0.0 must then be written again, which needs the owner's yes again. Until it is confirmed 2.0.0 refuses every start (reason 28), so nothing can move either way.

Still lying down, USB recording on from here to the end of the day: `stm32bc uni record <USB>` (listens only).

| # | Who | Do | Good when |
|---|---|---|---|
| E8 | Owner | Battery **on**. Watch all three wheels | nothing moves |
| E9 | PC | Connect. Read the angles aloud | front to back -93 to -99 |
| E9a | PC | *(F1)* Read the longest control step from the state frames that `uni record` writes | about 1.0 ms with the motors off; **over 2.0 ms: NO GO** |
| E10 | Owner | Switch off, wait, switch on, five times | nothing ever moves |
| E11 | Owner | Press the robot's own button once, still lying | nothing moves; the app shows reason 20 |
| E12 | Owner | Hold it upright where it feels weightless, ten seconds. PC reads the angles. Three times | sideways 2.5 to 3.6, front to back 0.3 to 1.3 |
| E13 | Owner | Lean it towards FORWARD | front to back grows |
| E14 | PC | Write down the middle of the three points of E12 | today's balance point |

Anything else: battery off, part H.

## F. The first start

*(S20)* **Before every Arm, here and in part G: the card with Start says "Bench day is on".** Not there: no start. The setting cannot be changed while armed. It reads the status lines, five a second, so its stop comes up to about a
quarter of a second after the robot passed the limit; it needs the link. It replaces nobody's eyes for a noise, a smell or a loose part: say "stop".

*(Owner, 2026-12-19)* **The USB cable is lifted overhead, or it is out and the run is recorded over Bluetooth only.** Hanging to one side it probably pulled the robot about 0.5° sideways in that evening's runs.

Mat on a hard, smooth floor, two metres clear, glasses on. **Stop = Space, or say "stop". Never grab it.** If it falls: let it fall, then the power switch.

| # | Who | Do | Good when |
|---|---|---|---|
| F1 | PC | App: the recording is on; `uni record` runs; supervised verification on; *(S20)* **"Bench day is on" beside Start**; *Start by itself* **off**; run length **3 s** | all six said aloud |
| F2 | PC | Press Arm, read the checklist, one point at a time | the owner says yes to each one |
| F3 | Owner | Lift it, **wheel on the floor**, both hands on the plate, away from the reaction wheels | |
| F4 | PC | **Spoken levelling**: say only the way and the angle, about once a second: "left one … left a half … good … forward a half … good" | both angles within half a degree of E14 |
| F5 | PC | "Hold." Wait two seconds | within half a degree all the time, else F4 |
| F6 | PC | **"Three … two … one … GO."** Press Enter on "GO" | |
| F7 | Owner | On "GO" open both hands and step back. Do not push, do not follow it | |
| F8 | App | *(S20)* Nobody sits at Space. **The app ends the run by itself** at a reaction wheel at **60**, above 40 later than 2 s after GO, or at a lean of more than 5 degrees, and says "Bench day limit …". Owner: say "stop" for anything else that is not balancing; once the hands are free, B on the controller | it stands until the run ends by itself |
| F9 | Owner | Let it come down, lay it on its front | wheels run out. Else power switch |
| F10 | Both | Say what you saw. PC writes it down with the time | |

Refused? Nothing moved. 21 = not still enough *(S18: since now 0.4° in half a second; hold still, then GO)*, 20 = not upright *(2° sideways, 3° front to back)*, 22 = a wheel still turns: begin again at F3. Any other reason: stop and look it up in [04-safety](../../firmware-spec/04-safety.md).

**"Held too long" (reason 11)?** The hands opened too late; 2.0.0 gives up after 2 s at most. Once more is fine. Twice: stop.

*(F1)* **A wheel at 40 to 60 in the first two seconds is a normal start** when the robot was half a degree off sideways or let go a little late (simulation: 49 in 19 of 20 starts held 0.5° off and let go 0.3 s late).
What helps: level sideways first and best, and open the hands **on** "GO", not after it. Front to back matters little.

*(F1)* **Stand clear of the reaction wheels at GO, every time.** If a direction were wrong after all, they would run to about 95 within a third of a second while the robot falls (simulation). The firmware stops them; it cannot keep them from spinning up.

## G. Looking, then longer

| # | Who | Do | Good when |
|---|---|---|---|
| G1 | PC | Look at the run in the app *(S19: "The last run" on the Drive page. 2.0.0 keeps its last reason through later runs; the app then says it may be the old one)*: reaction wheels, lean, reason for the end | at most **60 in the first 2 s and 40 after** *(F1)*, at most 5 degrees, "time limit". *(S20)* "Bench day: …" as the reason is a stop by a safety rule: no longer run today |
| G1a | PC | *(F1)* Read from the recording: how long the soft start lasted; the longest control step; the balance point the firmware found | under 1 s (longer: the hands opened late, say so before the next run); at most 2.0 ms; within 0.5° of E14 |
| G2 | Both | F1 to F10 with **10 s**, "Bench day is on" | as G1 |
| G2a | Owner | *(F1)* In this run, 5 s after GO, say "stop" once, loudly. Nothing within a second: B on the controller *(S20; was: the PC presses Space)* | written down: heard or not, and after how long. Until it was heard three times of three, Space is the stop |
| G3 | Both | F1 to F10 with **30 s**, "Bench day is on", three times (test U1) | as G1, all three |
| G4 | PC | Export the session; `python docs/research/data-pack/prep/import_session.py <folder> --check` | nothing wrong found |

*(S18, PLAN-F1 task 14)* **What 2.0.0 has shown on itself.** The firmware of today has shown all of this on the robot, 2.0.0 only on an emulated chip. Before 2.0.0 stays on the robot, every line has been seen once and logged. The order is such that none
needs more than the one before; what is not reached today stays open for the next day. The events (`F3`) and the state (`F2`) are in the recording of `uni record`.

| # | When | Do | The proof |
|---|---|---|---|
| S1 | after E7, battery **off**, USB in, app connected, lying | Owner presses the robot's button | nothing moves; start refused, reason **23** (USB power alone) |
| S2 | that is E11, battery on, lying | the same | nothing moves; reason **20** |
| S3 | after E14, disconnected for two seconds, lying | the same | nothing moves; reason **26** (nobody is listening) |
| S4 | G2a, in the run of 10 s | "stop", or Space | `F3` run ended, reason 0, asked for by the key; motors off within 0.1 s of it |
| S5 | a run of 3 s after G3 | Owner keeps both hands on it, **loosely, away from the wheels**, until it gives up | motors off by itself within 2.0 s, reason **11**; `F2` says "starting" until then, never "running" |
| S6 | a start after S5 | Owner rocks it a few degrees while the PC starts | nothing moves; reason **21**. If it does start: that is S5, hold on until it gives up |
| S7 | a run of 10 s, mat all round | PC closes the app's connection without a stop, hand on "connect"; Owner at the power switch | motors off 3.0 s after the last frame, reason **7**. The robot falls: let it |
| S8 | *(S19)* **only with the motors disarmed, never in a run**; needs a tool first | one damaged stop frame, then a whole one, robot lying down | the damaged one changes nothing, the next one is taken. Allowed as one test (CoS decision, 2026-12-19), but no tool can send it yet: without one this stays proven on the emulated chip only, and the day goes on without it |

S5 to S7 each need the owner's yes of their own on the day. *(S20)* The bench day setting stays on for them too. In S5 it may end the run before the firmware gives up (a wheel at 60 while held): then S5 is not shown today, and stays open. **In S7
the app has no link, so its limits do not work**: only the firmware and the power switch stop the robot. Alone, S7 is the one to leave out when in doubt.

Expect a small rocking front to back. One fall or one stop by a safety rule, the bench day limits among them: no longer run today, look at the recording first. **No driving and no turning today**, whatever the mood: that is U3 and later, with its own plan.

## H. The end of the day, always

| # | Who | Do | Good when |
|---|---|---|---|
| H1 | Owner | Battery off, USB in, robot lying down. PC ends `uni record` | |
| H1a | PC | *(S20; was H6)* Copy both delay recordings and the app's export somewhere safe. Log, ledger, values into [09-open-points](../../firmware-spec/09-open-points.md). *(S18)* Keep `build/bench-day-2/` until the next clean-room session has put the five lines of its `board/board_config.h` into `firmware/board/board_config.h` | committed |
| H2 | Owner | **Say yes to writing firmware 1.0.0 back**, after hearing its checksum. *(S20)* Also after a good part G: 2.0.0 does not stay on today | yes |
| H3 | PC | Write it, read out, `same_image.py --whole <image of 1.0.0> <read-out>` | the same |
| H4 | PC | Reset, `stm32bc uni monitor <BT>` | version 1.0.0, four pages of settings |
| H5 | Owner | Switch off, USB out. *(S20)* **The day is over only now**, with 1.0.0 read back and seen running | a line in the ledger: 1.0.0 is on the robot |

*(S20)* **Firmware 1.0.0 goes back after every day on which something else was written**, also after a NO GO or a stop half way: then go to H1 from where you are. If H3 does not read back the same, do not switch the battery on: ask for one more yes and try H3 once more, then stop and look.
