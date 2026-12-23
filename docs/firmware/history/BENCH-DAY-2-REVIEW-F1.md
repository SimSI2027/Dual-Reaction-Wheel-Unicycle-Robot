# F1: safety review of bench day 2, and GO / NO GO for the first start of 2.0.0

2026-12-19. No robot. Reviewed: [BENCH-DAY-2](BENCH-DAY-2.md), `fill_and_build.py`, `sensor_delay.py`, the [countdown start](../../guides/countdown-start.md), the unsigned write over USB (Q36), the owner's write
tool, the trial and its confirmation, the two open points of the day ("stop" over the motors, "Go!" early enough), and where a full turn belongs. Simulations: [review-f1/](review-f1/README.md).

The plan itself is changed where this review found something; every change there is marked *(F1)*. **Nothing was loosened.** Two changes need the owner's word before the day (points 1 and 2).

## Verdict

**The plan is sound in its order and its gates: measure, judge on the PC, write only with a yes, lie down first, 3 s before 10 before 30.** As written it would still have failed on the day in four places, none of them
dangerous and each of them a lost day: the build step cannot be run by the session that leads the day (1), the write tool does not cover 2.0.0 (2), the trial can count itself out on a loose plug (3), and a normal start
would have been ended by hand at "40" (6). One point is about safety proper: nobody was told to look at the reaction wheels' direction again before they are trusted with the first start (4).

## Findings

| # | Class | Finding | What was done, what is left |
|---|---|---|---|
| 1 | **must, owner** | **The session that leads the day may not run the build.** The day runs in bench mode (it needs the write tool). A bench session may change nothing under `firmware/`. But D1 (`fill_and_build.py`) writes the five values into `firmware/board/board_config.h` and builds under `firmware/build/`; A2 and A3 build there too | Plan: the owner runs A2, A3 and D1 in a plain PowerShell window of his own; the session reads the result. **The owner confirms this, or says how else** (Q46). *(S18: solved another way: the build writes nothing under `firmware/` any more, so the session that leads the day runs it)* |
| 2 | **must, before the day** | **The write tool was made for smaller images.** 2.0.0 for the whole chip is about 76 KB: flash pages 0 to 37. The tool must erase, write and verify all of them, **and the way back must clear them too**, or the old firmware's read-back will not be "the same" at the end of a long day. It also needs the day's two checksums: `bench_push.bin` (new since S13) and 2.0.0, which exists only after D1 | For the bench-mode session that prepares the day: list below. The checksum of 2.0.0 is the one the owner wrote down at D2, typed in, never taken from the file |
| 3 | **must** | **Before it has confirmed itself, 2.0.0 survives three resets, and a loose USB plug is a reset.** With the battery off the board lives on the cable. Bench day 1 lost USB three times while the robot was handled. Then nothing starts and the chip must be written again ([REVIEW-F1](REVIEW-F1.md), finding 1) | Plan, part E: cable laid free, robot not touched, no port opened, and a new step E6a: "on trial" gone in the app before anything else. Firmware: PLAN-F1 |
| 4 | **must** | **The reaction wheels' directions are trusted from one evening.** If a motor's direction were noted the wrong way round, the first start runs both wheels to **94 (up to 103) within 0.3 s** and the robot falls; with only an encoder the wrong way: 92 after 0.9 s; with the drive the wrong way: a fall forward or back in half a second, wheels calm (simulation, 100 robots each, `wrong_way.py`). The safety rules end each of them. None is prevented | Plan: C7a reads the direction from the first push of the day, and it is on the GO list; "stand clear of the reaction wheels at GO" is written into part F. Firmware: a start that answers the wrong way should end before a wheel passes 30 (PLAN-F1) |
| 5 | **must** | **The delay test asks for exactly as many pushes as it needs.** The script wants 8 good pushes, 3 with each wheel, and more than half of all. The plan gave 8. On bench day 1, 3 of 21 counted. One push that does not count, and the set is lost; that is found out only at the end | Plan: 16 pushes a set, and the script is run on the first four at once (C8a). A result under 2 ms is not accepted ([REVIEW-F1](REVIEW-F1.md), finding 5). Script: PLAN-F1 |
| 6 | **must** | **"Press Space above 40" would end good starts.** Held half a degree off sideways and let go 0.3 s late, 19 of 20 starts stay under 49 and the middle one reaches 39; at one degree, 59 and 45 | Plan: 60 at any time, 40 from 2 s on (F8, G1) |
| 7 | should | **Space at the PC is not a reflex when the PC is a session.** What really stops the first start, in order: the firmware's own rules (lean 15°, wheel speed, held start, link); the app by itself (lean 8°, a wheel at 60, the run's length of 3 s); Space; the power switch once it is down. The spoken "stop" is unproven: on bench day 1 short words were often not taken, and the owner switched recognition off | Plan: G2a tries "stop" once in the 10 s run, with Space behind it. Until it was taken three times of three it does not count as a stop. The app's three limits are read aloud at F1 (they already are) |
| 8 | should | **"Go!" need not be earlier.** The start command goes out with the word, so the hands open 0.3 to 0.6 s after the motors come on. Simulation: held up to 0.7 s at the balance point costs wheel speed (31 in the middle, 44 at most), never the stand; half a degree off sideways costs more than half a second late. What decides is the levelling, not the loudspeaker | No measurement of the loudspeaker is needed for a GO. Instead G1a reads from the recording how long the soft start lasted: that is the time the hands took |
| 9 | should | **Two untried things in one start.** The app's countdown start has run in the simulator only. The count of bench day 1 (spoken levelling, "three, two, one, GO", Enter on GO) stood twice on the robot | First start, and the 10 s and 30 s runs, with the count as in part F. The app's countdown start on a later day, first lying down, where it must refuse |
| 10 | should | **The longest control step has never been measured for 2.0.0** ([REVIEW-F1](REVIEW-F1.md), finding 7) | Plan: E9a, lying down, before any start: over 2.0 ms is NO GO |
| 11 | later | **Unsigned over USB, nothing over Bluetooth.** Once 2.0.0 has confirmed itself, nothing sent over Bluetooth can change or erase it: the confirmed slot is refused, and no image is accepted without a signature. Before that, and only in update mode (button held at switch-on, or a failed trial), a `begin` would erase it ([REVIEW-F1](REVIEW-F1.md), finding 6) | Plan: the robot's button is not touched until E6a. Firmware: PLAN-F1. The app never sends the update command |
| 12 | later | **Where the full turn belongs.** Not on this day: the plan says no driving and no turning, and that stays. On the turning day: six single bursts first (U6: they show what the floor is), then 45°, then 90°, **the full turn last**, and only if no burst took a wheel past 50. It needs a run of up to two minutes, which is the owner's to allow, and a clear floor of two metres all round | Criteria below |
| 13 | note | **Runs with today's firmware should not be made longer than 30 s.** Its front-to-back rocking nearly tripled within the recorded 30 s ([PROPOSALS-F1](../../firmware-spec/PROPOSALS-F1.md)) | For the "besides" list of the ledger |

Read and found good: every write has its own yes, with the checksum read first; the way back is proven before anything is written (A5); the sign of the drive is measured twice and never turned by hand; D1 judges
the numbers itself, builds, and runs that very file on an emulated chip (it confirms itself lying down, starts with the hands opening half a second late, takes a push, drives, stops) before it prints a checksum; "one fall or one stop
by a safety rule: no longer run today".

## GO / NO GO for the first start of 2.0.0

**GO needs every line. One missing is NO GO, and NO GO means part H.** Nobody helps a line along.

Measured today:
- [ ] Drive sign -1, twice (B6, B8). Counts and way within 1 %, diameter within 2 mm, sensor height within 5 mm.
- [ ] Both reaction wheels count up at direction 1 and down at 0 (C7a).
- [ ] Sensor delay GOOD twice, both **between 2 and 10 ms**, within 2 ms of each other (C9, C10).
- [ ] `fill_and_build.py` says "GO as far as the PC can tell". The owner has the five values and the checksum on paper (D2).

On the chip, lying down:
- [ ] Written with a yes; read back the same (E4).
- [ ] **Confirmed: "on trial" gone** (E6a), with no reset in between but the tool's own.
- [ ] Battery on, off and on five times, the button once: nothing ever moved (E8 to E11).
- [ ] Longest control step **at most 2.0 ms** (E9a).
- [ ] Held upright three times: sideways 2.5 to 3.6, front to back 0.3 to 1.3; leaning forward makes front to back grow (E12, E13).

The day:
- [ ] Nothing moved today that should not have. No watchdog message.
- [ ] Battery at least 24 V. Mat on a hard floor, two metres clear, glasses on, nobody else in the room. The owner rested, time left.
- [ ] The app: recording on, `uni record` on, supervised verification on, run length **3 s**, *(S20)* **"Bench day is on" beside Start**, its stops said aloud (a wheel at 60, above 40 later than 2 s after GO, a lean over 5°).
- [ ] The owner knows: open the hands on "GO", step back, never grab it, stand clear of the reaction wheels.
- [ ] The owner says "go".

**At the start:** levelled within **half a degree sideways** and one degree front to back of today's balance point (E14), held for two seconds, then the count.

**Stop at once** (*S20: the app does the first three by itself with its "Bench day" setting on; for the last one say "stop"*; the owner lets it fall): a reaction wheel at 60; a wheel above 40 later than 2 s after GO; a lean of more than 5°; any sound or movement that is not balancing.

**The run was good** when: it stood to its time limit; wheels at most 60 in the first 2 s and 40 after; lean at most 5°; the soft start ended within 1 s; the longest step at most 2.0 ms; the firmware's balance point within half a
degree of E14; reason for the end "time limit".

**No further run today** after: one fall; one stop by a safety rule (a held start, reason 11, may be repeated once); a wheel at 60; anything that needed Space.

**2.0.0 does not stay on the robot** *(CoS decision, S20; was: after three good runs of 30 s, if the owner says so)*: firmware 1.0.0 goes back at the end of the day (H2 to H5). 2.0.0 is kept only on a later day, after its recordings are reviewed.

## For the day with turning (not this one)

In this order, each only after the one before was good three times: six single bursts of 15°; 45°; 90°; 360° last.

- [ ] The owner has allowed a run of up to 120 s for the full turn.
- [ ] Standing 30 s was good three times on this floor on the same day.
- [ ] Single bursts: each turned 10° or more and left no wheel above 50 (the grippiest floor simulated kept 11.6° and reached 43). Less than 10°: the floor grips more than any that was simulated; no full turn on it.
- [ ] Stop at once: a wheel at 60, a lean of more than 5°, the robot more than half a metre from where it stood.
- [ ] A full turn that reaches its own time limit ends where it is. That is not a fault; do not repeat it on the same floor.

## Fixes

**Clean-room (Opus, in [PLAN-F1](PLAN-F1.md)):**
1. `sensor_delay.py`: a result under 2 ms is NO RESULT; print for each wheel which way it counted and which way the body was kicked; say after how many pushes a result is already safe.
2. `fill_and_build.py`: take the reaction wheels' directions as read in C7a and refuse if they differ from `board_config.h`; print the three lines about the trial (first reset counted, no port, wait for "confirmed").
3. Bootloader: a trial with no confirmed slot behind it is not ended by the count of its starts (Q42); `begin` is refused while no key is built in.
4. Control: a start whose wheels or body answer the wrong way ends before a wheel passes 30, with a reason of its own. Test: `wrong_way.py`'s three cases, and no more false stops than today.
5. Acceptance: M3 with the body held off balance and let go late (Q40).

**Bench mode (the session that prepares the day; private tool, app):**
1. Write tool: cover every page of the day's largest image for erase, write and read-back, for every target including the way back; take the day's checksums as typed by the owner; run the whole day on the simulated chip
   (old firmware, bench program, 2.0.0, 2.0.0 after it has run and written its notes, old firmware again, stock backup) before the day.
2. App (0.7.0, [WORKPLAN](../../design/WORKPLAN.md)): show the longest control step and the length of the last soft start; show "confirmed" as plainly as "on trial"; a sound check that measures the time from a spoken word to the
   microphone hearing it.

## Question for the owner

| # | Question | Proposed |
|---|---|---|
| Q46 | On bench day 2 the build steps (A2, A3, D1) write under `firmware/`, which a bench session may not do. Who runs them? | The owner, in a plain PowerShell window, pasting three commands. The five values are then committed by the next clean-room session |
