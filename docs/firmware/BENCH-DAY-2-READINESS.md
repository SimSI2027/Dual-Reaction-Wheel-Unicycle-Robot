# Bench day 2: ready for the day?

2026-12-19, review F1. What must be true **before the day is set**, so that the day itself is spent on the robot and not on finding out what is missing. The day's own steps are in the
[plan](BENCH-DAY-2.md); its GO / NO GO list for the first start is in the [review](BENCH-DAY-2-REVIEW-F1.md#go--no-go-for-the-first-start-of-200).

**Every line needs a yes. One line open: the day is not set.** A line is ticked by whoever is named, with the date, in the ledger.

## 1. The owner has decided

- [x] **Q46**: who runs the build commands on the day: Claude Code, in the bench session that leads the day (CoS decision, changed in S18, 2026-12-19). They read and write only in `build/bench-day-2/`; nothing under `firmware/` changes.
- [ ] **A new flash approval** for the day, in the owner's words: which programs may be written (the bench program, open firmware 2.0.0, and the way back), on which day. The standing rule is "never flash"; the
      approval of 2026-12-14 is over.
- [ ] The day's limits, as the plan has them: standing only, no driving and no turning; first run 3 s, then 10 s, then 30 s; wheels 60 at any time and 40 after 2 s.
- [ ] Whether 2.0.0 may stay on the robot after three good runs of 30 s (H2), or goes back in any case.
- [x] Q40 and Q42 answered (CoS decision, 2026-12-19): neither limit nor rule changes; three resets still end a trial, so E6a counts.

## 2. Clean-room work is done ([PLAN-F1](PLAN-F1.md), part 1)

- [x] Task 1: `sensor_delay.py` answers NO RESULT under 2 ms and prints each wheel's direction.
- [x] Task 2: `fill_and_build.py` checks the reaction wheels' directions and prints the three lines about the trial.
- [x] Task 3: M3's new rows are in the acceptance report (reported, not judged: Q40).
- [x] Task 4: H7 has the rows for the counting of resets.
- [x] All host tests, acceptance and Monte Carlo green on the commit that will be built; the step time under 2.0 ms in the emulation. *(S18, 2026-12-19, on `f97750c`: step at most 1.45 ms)*
- [x] The commit to build is named in the ledger. *(`f97750c`)* Nothing under `firmware/` changes between that commit and the end of the day, the five values included: they go into the copy beside the image.

## 3. The write tool is ready (bench-mode session, private)

- [x] *(S18)* The build steps were tried once **in a bench session**: A2, and D1 with a made-up values file; both ran and `git status --short firmware` stayed empty. *(S19, 2026-12-19: the exact commands of the day, in
      `build/bench-day-2/`; the sum of `bench_push.bin` is the guide's; all 401 files under `firmware/`, caches included, the same before and after. The test output was renamed to `build/s19-test-build-made-up-values`, so the day's folder
      is free; the write tool refuses that image by its sum. **D1 takes a little over two minutes**: give the command ten.)*
- [x] It erases, writes and reads back **every flash page the day's largest image uses**, for every target, **including the way back**. *(S19: pages 0 to 37; 2.0.0 is 76,316 bytes with the made-up values, 1,508 bytes of room)*
- [x] It takes the day's checksums as typed by the owner from paper, for the bench program and for 2.0.0. *(S19)*
- [x] The whole day has run once **on the simulated chip**, in this order: today's firmware, the bench program, 2.0.0, 2.0.0 after it has run and written its notes, today's firmware again, the stock backup. Each
      step read back the same. *(S19: 39 tests; the notes are those 2.0.0 wrote itself on the emulated chip, once confirmed and once with its trial counted out; writes broken off at four places, each repaired)*
- [x] The tool is locked again after that run, and stays locked until the owner's yes on the day. *(S19: two locks, a file and the day's date; every write also needs the owner's written words, and the battery read below 6 V)*
- [ ] The backups are where the plan says *(S19: yes, both sums right, and the stock backup's copy on a second disk too)*, and their checksums are on paper *(the owner writes them down)*.

## 4. The app is ready ([WORKPLAN](../design/WORKPLAN.md), group A)

- [ ] A1: "on trial" and "confirmed" are shown plainly; a refused start says the firmware's reason.
- [ ] A4: after a stop, the reason is on the run card.
- [ ] A2 and A3 (level seen; sound check) are in, **or** the day uses the count of bench day 1 by voice, as the plan says for the first start. The app's countdown start is not used for the first start in either case.
- [ ] The app's own stops for the day are set and said aloud at the start: lean 8°, a wheel at 60, run length 3 s.
- [ ] Recording on; `uni record` works on the USB port with the robot lying down (listen only).
- [ ] The app and the toolkit were tried against the simulator with firmware 2.0.0 the evening before: connect, read the version, arm, start, stop, the recording written.

## 5. On the table

- [ ] A ruler or caliper (drive wheel across, twice, in two directions: B9) and a tape (floor to the sensor's chip: B10).
- [ ] A multimeter, if the plan's level checks are to be done this time.
- [ ] Paper and pen: the five values, the checksums, each GO line.
- [ ] The mat on a hard floor, two metres clear all round. Safety glasses.
- [ ] USB cable that sits firmly; the plug is not touched while 2.0.0 is on trial (a loose plug is a reset, and three resets end the trial).
- [ ] Both battery packs charged: at least 24 V on the status line.
- [ ] Speakers loud enough to hear a word over the reaction wheels from where the owner stands (tried once with the wheels of today's firmware running).

## 6. The people

- [ ] The owner is rested and has the time: the day takes several hours, and no step is hurried.
- [ ] Nobody else in the room.
- [ ] The owner has read the plan once in full, and knows by heart: **open the hands on "GO", step back, never grab it, stand clear of the reaction wheels, the power switch once it is down.**
- [ ] The session that leads the day is a bench session, reads both ledgers first, and reads each checklist point to the owner one by one. No blanket yes.

## 7. What ends the preparation with "not yet"

- Any line above open.
- A test that became red after the commit to build was named.
- The simulated day with the write tool not repeated after any change to the tool.
- The owner in doubt. That is a reason, and needs no other.

## After the day

- The five values and the day's recordings go where the plan says; the public data pack gets a sanitised copy.
- The measured sizes go into [`model/dimensions.json`](../../model/dimensions.json) (work plan C6).
- The directions seen in C7a settle which way the app's picture leans and turns (work plan B4a).
- Plan F1, part 3, starts from the first recording of 2.0.0 standing.
