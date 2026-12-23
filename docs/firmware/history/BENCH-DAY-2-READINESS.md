# Bench day 2: ready for the day?

> **Over.** For the next day the list is in [BENCH-DAY-3](BENCH-DAY-3.md), "The evening before" (2026-12-20).

2026-12-19, review F1. What must be true **before the day is set**, so that the day itself is spent on the robot and not on finding out what is missing. The day's own steps are in the
[plan](BENCH-DAY-2.md); its GO / NO GO list for the first start is in the [review](BENCH-DAY-2-REVIEW-F1.md#go--no-go-for-the-first-start-of-200).

**Every line needs a yes. One line open: the day is not set.** A line is ticked by whoever is named, with the date, in the ledger.

## 1. The owner has decided

- [x] **Q46**: who runs the build commands on the day: Claude Code, in the bench session that leads the day (CoS decision, changed in S18, 2026-12-19). They read and write only in `build/bench-day-2/`; nothing under `firmware/` changes.
- [ ] **A new flash approval** for the day, *(S20)* the user's own, typed in the bench session on the day (nothing written earlier counts): which programs may be written (the bench program, open firmware 2.0.0, and the way back), on which day. The standing rule is "never flash"; the
      approval of 2026-12-14 is over.
- [x] The day's limits (CoS decision, S20, 2026-12-19): standing only, no driving and no turning; runs of 3 s, then 10 s, then 30 s; wheels 60 at any time and 40 after 2 s; a lean of 5°.
- [x] Whether 2.0.0 may stay on the robot: **no** (CoS decision, S20). Firmware 1.0.0 goes back at the end of the day in any case (H2 to H5); 2.0.0 is kept only after its recordings are reviewed.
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

## 4. The app is ready ([WORKPLAN](../../design/WORKPLAN.md), group A)

- [x] *(S19)* A1: "on trial" and "confirmed" are shown plainly; a refused start says the firmware's reason.
- [x] *(S19)* A4: after a stop, the reason is on the run card.
- [x] *(S19)* A2 and A3 (level seen; sound check) are in, tried in the simulator only, **or** the day uses the count of bench day 1 by voice, as the plan says for the first start. The app's countdown start is not used for the first start in either case.
- [x] *(S20)* The app's "Bench day" setting is built: it ends a run at a wheel above 40 later than 2 s after GO, at any wheel at 60, at a lean over 5°, shows it and says it. Tried in the simulator only, a recording of each stop ([log](../../development/history/S20-LOG.md)).
- [ ] *(S20)* **"Bench day" is on** (Settings, Experimental), seen as "Bench day is on" beside Start **before every start**, and its three stops and the run length (3 s first) are said aloud at the first one.
- [ ] *(S20)* The evening before, against the simulator with the loudspeaker on: one run ended by the setting, its sentence heard where the owner will stand; and one ended by the spoken "stop" without a countdown. Heard by nobody yet: the proof in S20 had no sound.
- [ ] Recording on; `uni record` works on the USB port with the robot lying down (listen only).
- [ ] The app and the toolkit were tried against the simulator with firmware 2.0.0 the evening before: connect, read the version, arm, start *(S20: with "Bench day" on)*, stop, the recording written. *(S19: the app did all of it against the simulator, but the evening before counts)*

## 5. On the table

For one person alone. Everything lies within reach of the mat **before** the battery goes on: nobody can hand anything over later. Ticked by the owner.

- [ ] **Measuring**: a tape of two metres or more (five turns of the drive wheel, B7; floor to the sensor's chip, B10) and a caliper or a steel ruler (across the drive wheel, twice, B9).
- [ ] A multimeter, only if the plan's level checks are to be done this time.
- [ ] **Marks**: tape on the robot, FORWARD and LEFT as on bench day 1, a line on the tyre and one on the floor (B4, B6); a pen that writes on tape.
- [ ] **Paper, written on already**: the checksums of the bench program, of firmware 1.0.0 and of the stock backup; empty lines for the five values, the checksum of 2.0.0, both delays, today's balance point, each GO line. The
      owner writes; what is on the screen does not count as written.
- [ ] **Floor**: hard and smooth, the mat on it, two metres clear all round, chairs and cables out of the way. Two thick soft cushions for part C.
- [ ] **Safety glasses**, on from E8. No loose sleeves or cords.
- [ ] **USB cable**: long, sits firmly, taped to the floor near the robot so that a foot cannot pull the plug. Nobody touches it from E4a to E6a: a loose plug is a reset, and three resets end the trial.
- [ ] **Both battery packs charged**: at least 24 V on the status line. Charged the evening before, not left alone while charging.
- [ ] **The PC**: on the mains, sleep and updates off for the day, its own loudspeaker (Bluetooth loudspeakers speak late), microphone on, the screen turned to the mat and readable from it. The app's window in front, the Drive page open.
- [ ] **The sound check** done where the owner will stand, once quiet and once with the reaction wheels of today's firmware running; its milliseconds written down.
- [ ] **A stop in the hand**: the game controller, paired, its B button tried against the simulator (B stops, A starts nothing in a countdown). It lies beside the mat, for the moment the hands are free.
- [ ] A phone within reach, for help. Water. The door closed.

## 6. The people

**One person: the owner, at the robot. Nobody else in the room.** "PC" in the plan is then the bench session (Claude Code); the app's Test Conductor is its voice. Who does what:

| Task in the plan | Who does it when the owner is alone |
|---|---|
| Reads each step aloud, waits for the answer | the session writes it; the Test Conductor speaks the steps it has a script for; for the rest the owner reads the screen. Never two steps at once |
| Types the commands of parts A to E, reads and compares files | the session |
| Writes to the chip | the session, with the private tool, only after the owner's own written yes for that one image |
| The arming checklist (F2) | read one point at a time; the owner, at the robot, confirms each one; only then may the session arm. No blanket yes |
| Spoken levelling and the count (F4 to F6) | the session, as in the counted runs of 2026-12-16. The app's bars show the same. The app's own countdown is **not** used for the first start |
| The hand over Space (F8) | **the app, with "Bench day" on** *(S20)*; the owner says "stop" for everything it cannot see |
| Writes down what was seen (F10) | the owner says it, the session writes it with the time |

- [x] **The empty chair at Space is decided** (CoS decision, S20, 2026-12-19): the app takes it. With "Bench day" on it ends a run at a wheel above 40 later than 2 s after GO, at any wheel at 60, and at a lean over 5°. It can only
      stop sooner than without it. **What it cannot do**: it sees five status lines a second, so it acts up to about a quarter of a second late; it needs the link; it hears no noise and sees no loose part. For those there are the word
      "stop" (listened for while armed), the controller's B button once the hands are free, the firmware's own rules, and the power switch, which stays the only sure stop.
- [ ] The owner is rested and has the time: the day takes several hours, and no step is hurried. A pause after part C and before part F.
- [ ] Somebody outside knows that the day is on, and calls at an agreed time.
- [ ] The owner has read the plan once in full, and knows by heart: **open the hands on "GO", step back, never grab it, stand clear of the reaction wheels, the power switch once it is down.**
- [ ] The owner has practised alone, robot switched **off**: lift it, level it, open the hands, step back, reach the switch once it lies. Ten times.
- [ ] The session that leads the day is a bench session, reads both ledgers first, and reads each checklist point to the owner one by one. No blanket yes.

**Alone means: if a step needs a third hand, the step is wrong, not the owner too slow.** Put the robot down, switch off, ask the session for another way.

## The session order

The whole day in one list; the steps are in the [plan](BENCH-DAY-2.md).

1. Evening before: charge, lay out the table, checksums on paper, the app against the simulator, the ten dry lifts.
2. Both ledgers read; every line above ticked; the owner gives the day's written approval.
3. **A**: build the bench program, read the chip, compare. *Yes no. 1*: write the bench program.
4. **B**, battery off: marks, drive direction, five turns twice, measure the wheel and the sensor's height.
5. **C**, on the cushions: sixteen pushes, look after the first four; the whole once more. Battery off. Pause.
6. **D**: fill in the values, build (a little over two minutes), compare with the paper. GO or part H.
7. **E**: *Yes no. 2*: write 2.0.0. "Bench day" on in the app. Connect at once, one minute hands off, "Firmware confirmed". Only then read out.
8. **E8 to E14**, lying and held: nothing moves by itself; today's balance point. Pause.
9. **F**: the first start, 3 s, "Bench day is on" seen before Arm.
10. **G**: 10 s, then 30 s three times, then S5 to S7, each with its own yes; "Bench day is on" seen before each. The first fall or stop by a rule ends the runs.
11. **H**: copy the recordings, log, ledger.
12. **The last step, always**: *Yes no. 3*: firmware 1.0.0 back, read back the same, seen running. Switch off, USB out.

## 7. What ends the preparation with "not yet"

- Any line above open.
- A test that became red after the commit to build was named.
- The simulated day with the write tool not repeated after any change to the tool.
- The owner in doubt. That is a reason, and needs no other.

## After the day

- The five values and the day's recordings go where the plan says; the public data pack gets a sanitised copy.
- The measured sizes go into [`model/dimensions.json`](../../../model/dimensions.json) (work plan C6).
- The directions seen in C7a settle which way the app's picture leans and turns (work plan B4a).
- Plan F1, part 3, starts from the first recording of 2.0.0 standing.
