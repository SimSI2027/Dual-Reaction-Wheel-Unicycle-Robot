# Bench day 2

Four measurements, then a GO or NO GO, and only with a GO the first start of the open firmware 2.0.0. Read one step aloud, wait for the answer, go on.

**Nothing here is approved by being written here.** Three things each need the owner's yes, in words, on the day: writing the bench program (A6), writing 2.0.0 (E2), writing the
old firmware back (H2). Each start needs the normal arming flow. The rules of [BENCH-GUIDE](BENCH-GUIDE.md) hold all day; the first three are: the owner stands at the power switch; battery
off whenever the chip is read or written; something moves that should not: switch off, stop for the day.

Owner = at the robot. PC = whoever sits at the computer. `<USB>` = the robot's USB port, `<BT>` = its outgoing Bluetooth port.

## A. Prepare

| # | Who | Do | Good when |
|---|---|---|---|
| A1 | Owner | Charge both batteries. Have ready: tape, pen, tape measure, two thick soft cushions, mat, long USB cable, safety glasses | at least 24 V |
| A2 | PC | `python firmware/scripts/build_target.py --bench` | `bench_push.bin` has the sum in [BENCH-GUIDE](BENCH-GUIDE.md), part A |
| A3 | PC | `python firmware/scripts/host_tests.py`; look at CI | ALL PASSED; green |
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
| C8 | PC | Wait until it lies still. The next push, the same way | `a 0`, `b 1`, `b 0`, then all four again | eight pushes |
| C9 | PC | End the window of C4; `python firmware/scripts/sensor_delay.py <its .bin file>` | | **GOOD**, with its ms |
| C10 | Both | C4 to C9 once more, `--label delay-2` | | GOOD, within 2 ms of the first |
| C11 | Owner | Battery **off** | | |

"NO RESULT": it bounced or the cable pulled. Other cushions, repeat. "TOO LATE": **NO GO**, go to part H.

## D. GO or NO GO

| # | Who | Do | Good when |
|---|---|---|---|
| D1 | PC | All ten numbers and both recordings, as they were read (numbers here are examples): `python firmware/scripts/fill_and_build.py --sign -1 -1 --counts 2356 2349 --five-turns-mm 2360 2355 --diameter-mm 151 150 --height-mm 148 150 --delay-from <first .bin> <second .bin>` | "GO as far as the PC can tell", and a SHA-256 |
| D2 | PC | Read the five values and the sum aloud | the owner has them written down |

**GO** needs all of these. One missing = NO GO, part H:

- [ ] D1 says GO. It is never helped along by changing a limit or a number.
- [ ] B: the sign was -1 both times. C: GOOD both times.
- [ ] Nothing moved today that should not have, and no "watchdog" message came.
- [ ] Battery at least 24 V. Owner rested, time left, nobody else in the room.
- [ ] The owner says "go".

## E. 2.0.0 onto the chip, lying down

| # | Who | Do | Good when |
|---|---|---|---|
| E1 | Owner | Battery off, USB in, robot lying on the mat | |
| E2 | Owner | **Say yes to writing 2.0.0**, after hearing its SHA-256 | yes |
| E3 | PC | App ready on the PC: 0.6.2, Settings, Experimental, "Open firmware 2.x" on. Not connected yet | |
| E4 | PC | Write `firmware/build/robot/open-firmware-2.0.0-whole-chip.bin` to 0x08000000, erase first, no option bytes, no protection | the tool reads back the same |
| E5 | PC | Leave the ROM loader by a reset and **connect the app at once** | version 2.0.0, four pages of settings |
| E6 | Owner | Hands off, leave it lying for one minute | after 30 s it restarts itself once: now it is confirmed |
| E7 | PC | Disconnect. Read out; `same_image.py <that file> <read-out> --started` | the same |

**Never switch it on three times before E6 is done**: 2.0.0 then takes itself for broken and the bootloader does not start it again (its light blinks twice a second, nothing moves). It must then be written again.

Still lying down, USB recording on from here to the end of the day: `stm32bc uni record <USB>` (listens only).

| # | Who | Do | Good when |
|---|---|---|---|
| E8 | Owner | Battery **on**. Watch all three wheels | nothing moves |
| E9 | PC | Connect. Read the angles aloud | front to back -93 to -99 |
| E10 | Owner | Switch off, wait, switch on, five times | nothing ever moves |
| E11 | Owner | Press the robot's own button once, still lying | nothing moves; the app shows reason 20 |
| E12 | Owner | Hold it upright where it feels weightless, ten seconds. PC reads the angles. Three times | sideways 2.5 to 3.6, front to back 0.3 to 1.3 |
| E13 | Owner | Lean it towards FORWARD | front to back grows |
| E14 | PC | Write down the middle of the three points of E12 | today's balance point |

Anything else: battery off, part H.

## F. The first start

Mat on a hard, smooth floor, two metres clear, glasses on. **Stop = Space, or say "stop". Never grab it.** If it falls: let it fall, then the power switch.

| # | Who | Do | Good when |
|---|---|---|---|
| F1 | PC | App: the recording is on; `uni record` runs; supervised verification on; *Start by itself* **off**; run length **3 s** | all five said aloud |
| F2 | PC | Press Arm, read the checklist, one point at a time | the owner says yes to each one |
| F3 | Owner | Lift it, **wheel on the floor**, both hands on the plate, away from the reaction wheels | |
| F4 | PC | **Spoken levelling**: say only the way and the angle, about once a second: "left one … left a half … good … forward a half … good" | both angles within half a degree of E14 |
| F5 | PC | "Hold." Wait two seconds | within half a degree all the time, else F4 |
| F6 | PC | **"Three … two … one … GO."** Press Enter on "GO" | |
| F7 | Owner | On "GO" open both hands and step back. Do not push, do not follow it | |
| F8 | PC | Hand over Space. Press it at once if a reaction wheel passes 40 or it leans more than 5 degrees | it stands until the run ends by itself |
| F9 | Owner | Let it come down, lay it on its front | wheels run out. Else power switch |
| F10 | Both | Say what you saw. PC writes it down with the time | |

Refused? Nothing moved. 21 = not still enough, 20 = not upright, 22 = a wheel still turns: begin again at F3. Any other reason: stop and look it up in [04-safety](../firmware-spec/04-safety.md).

**"Held too long" (reason 11)?** The hands opened too late; 2.0.0 gives up after 2 s at most. Once more is fine. Twice: stop.

## G. Looking, then longer

| # | Who | Do | Good when |
|---|---|---|---|
| G1 | PC | Look at the run in the app: reaction wheels, lean, reason for the end | at most 40, at most 5 degrees, "time limit" |
| G2 | Both | F2 to F10 with **10 s** | as G1 |
| G3 | Both | F2 to F10 with **30 s**, three times (test U1) | as G1, all three |
| G4 | PC | Export the session; `python docs/research/data-pack/prep/import_session.py <folder> --check` | nothing wrong found |

Expect a small rocking front to back. One fall or one stop by a safety rule: no longer run today, look at the recording first. **No driving and no turning today**, whatever the mood: that is U3 and later, with its own plan.

## H. The end of the day, always

| # | Who | Do | Good when |
|---|---|---|---|
| H1 | Owner | Battery off, USB in, robot lying down. PC ends `uni record` | |
| H2 | Owner | **Say yes to writing firmware 1.0.0 back.** After a good part G the owner may decide to leave 2.0.0 on | yes, or "leave it" |
| H3 | PC | Write it, read out, `same_image.py --whole <image of 1.0.0> <read-out>` | the same |
| H4 | PC | Reset, `stm32bc uni monitor <BT>` | version 1.0.0, four pages of settings |
| H5 | Owner | Switch off, USB out | |
| H6 | PC | Copy both delay recordings and the app's export somewhere safe. Log, ledger, values into [09-open-points](../firmware-spec/09-open-points.md) | committed |
