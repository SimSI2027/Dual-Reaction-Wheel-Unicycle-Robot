# 8. Acceptance tests

Five kinds, in the order they become possible:

| Kind | Where | When |
|---|---|---|
| **H** host | the firmware's own code compiled for the PC, unit tests | S2 |
| **R** replay | the data pack's recordings fed through the firmware's code | S2 |
| **M** model | the firmware's control and safety code in a closed loop with the data pack's plant model | S2 |
| **B** bench | on the robot, lying down; motors unpowered except in B3 | S4, each step approved by the owner |
| **U** upright | on the robot, balancing, through the app's normal arming flow | S4, each run approved by the owner |

- **AT-1** The host build uses the same source files as the robot build for parser, safety rules, control, storage records and the
  bootloader's state and protocol logic; only the hardware layer differs.
- **AT-2** The model tests drive the firmware's code at the same 5 ms step, with inputs quantised as the robot's (angles in the
  telemetry's resolution, encoder counts as integers). The plant is `model/plant.py` of the data pack, or a faithful port of `dyn.py`
  that reproduces the Python plant's output to 1e-6 on a recorded command sequence.
- Every test names the requirement it checks. A test that fails stays failed until the code or, by a reviewed change, the specification
  changes.

## Host tests

| Test | Checks |
|---|---|
| H1 | every safety rule of [04-safety.md](04-safety.md) at its threshold: one tick below does nothing, at the threshold it stops with its reason; start checks with every reason; fault hold; after a watchdog reset starts stay refused (9) across pin and software resets and are allowed after a power-on reset (Q3); crystal failed: refused (27); EEPROM silent: start allowed, built-in settings, flags 2 and 256 (Q5) |
| H2 | the command path: every joystick angle 0 to 510 maps as in the table of PR-9; a direction expires after 0.6 s; dead-man at 2.995 s no stop, at 3.000 s stop, counted from the start command; button start without a link refused (26); stop key, stop command and button stop the motors in the first tick after the frame |
| H3 | late-step rule SF-9 with simulated step times |
| H4 | reset and boot sequence on a simulated register map: enables off before any clock change; watchdog reset path reports reason 9 and flag 8; hardware-fault paths |
| H5 | parser: every valid frame of [02-protocol.md](02-protocol.md); every truncation, every single-byte change, every inserted byte, each followed by a valid frame that must be understood; the two time limits of PR-4 (a 34-byte frame at 31 ms a byte is understood; a gap over 0.2 s or a frame over 1.5 s is dropped); 10^7 random bytes under the host's address and undefined-behaviour sanitizers with no fault; the CRC-8 examples of 02-protocol |
| H6 | storage records: encode and decode, bounds, CRC-16 check value 0x29B1, choice of the newer slot with wrapping sequence numbers, a power cut simulated after every byte of a save (one valid slot always remains), no write ever addressed below 96 or above 223 |
| H7 | bootloader: every row of the decision list "At every reset" (a trial gets three starts; one if the watchdog fired) *(S18: also with a single image and nothing to fall back to, Q42; and no begin without a key, the flash unchanged)*, the journal under a power cut after every half-word, the update protocol (repeats, gaps, timeouts, wrong slot, wrong address, wrong size, wrong hash, wrong signature), SHA-256 of "abc" (FIPS 180-4), Ed25519 test vectors 1 to 3 of RFC 8032, CRC-32 check value 0xCBF43926 |
| H8 | the status line: every line the code can produce matches the app's pattern (PR-13), with extremes (−180.0, −9999, 99999); page 5 reached by command `60` only, left by key 8, all flags in H, flag 128 untouched (PR-17); page 6 the same by command `61` (PR-18) |
| H9 | USB frames F1, F2, F3: layout, lengths, checksums; the data pack's `prep/extract.py` decodes the F1 frames unchanged |

## Replay tests

The data pack's runs, tick by tick, through the firmware's code (the code observes; it does not drive the recording).

| Test | Checks | Expected |
|---|---|---|
| R1 | safety rules over every run, from the first motor tick to the first tick after the motors went off | u9b-00 tilt at 0.345 s *(2.0.1; by the rule of F2: held start at 0.145 s)*; u10-4-00 flywheel speed at 15.00 s *(2.0.1's limits; before: 14.60 s; **2.9.2: no trip**, its wheels ran up to 112 and SF-3's stops are 110 for 1 s, 120 for 0.5 s and 130 at once)*; held start s4-00 at 0.21 s, s4-01 at 0.48 s, s4-07 at 0.20 s, 2026-12-16-a-00 at 0.57 s *(F2)* (±0.02 s); no trip in any other run |
| R5 | balance-point estimate (CT-14) on runs without keys | after 10 s of calm standing within 0.1° of the run's mean lean: s4-03 3.48, s4-09 3.58, s5-00 3.11, u10-7-00 3.05 |
| R6 | calibration waiting for calm (CT-15) | `C1` at 1.7 s in s5-00 taken by 8.0 s with roll 3.07 ± 0.05; in s4-03 taken with roll 3.49 ± 0.05 |
| R7 | the data pack's `scripts/tables.py` run unchanged on new recordings in the data pack's format | the standing table and the limits table come out for new runs, so U1 compares like with like |
| R9 | *(S18, Q43; F2, Q47)* the recorded starts through the whole firmware, from 2 s before the start key. All are starts out of a person's hands | u9b-00, tipping at 13 °/s when the motors came on, refused with 21; every other start taken, 19 of 20 or more. *(Before F2: 2026-12-16-a-00, started while still being levelled, refused; it is taken now and ended by SF-14, see R1)* |
| R8 | *(S12)* a session exported as `protocol/recording-format.md` says, taken into a copy of the data pack | every step comes in once, older runs are untouched, the pack's scripts and R1 take the new runs; a spoiled, simulated or not sanitised export changes nothing; a run that this firmware stopped itself is stopped by R1 for the same reason, ±0.05 s |

The recorded heading comes from the old angle sensor's own processor and does not match the integrated gyro closely (up to 30 % over a
turn; data pack README): heading behaviour is tested in M9 and U6 to U9, not by replay.

## Model tests

| Test | Checks |
|---|---|
| M1 | stand 30 s from a start within 1° of the balance point: nominal plant and spread plants 1 to 8 (CT-5), with the model's sensor noise; report 9 to 14 |
| M2 | pushes: a sideways push that leans it 1.5° and a front push of 3° are caught without a stop *(S7: to both sides, to the front and the back, plants 0 to 8)* *(S25, CD-34: front to back three seeds a plant, and 1 of 27 may be lost: 2.0.3 is stiffer, and the push that leans it 3° is near what the drive motor can catch at all)* *(F4: kept. With one seed a plant, as before S25, plant 0 is lost at 930°/s², stopped by the drive wheel's rule)* |
| M3 | *(2.2.0, F6)* the start in his hands (CT-13, SF-14), plants 0 to 8. Let go at its balance point at the start and 0.5 s later: balances, no flywheel above 40. Held on for 3 s, 2° from its zeros both ways: no stop, no flywheel above 14 while held, and let go it is caught and stands. Held in a vice exactly where it balances for 1.0 s, then let go: balances, no flywheel above SF-3's first stop (110 from 2.9.2 on; 90 before) (**worse than 2.1.1, which kept it under 40**; 38 in the middle, 88 at most). Reported: held 3 s exactly where it balances (7 of 9 plants run in the vice and SF-3 ends them: known gap, Q66), and the rows of S18 (Q40). *Until 2.1.1: held 3 s, stop with reason 11 by 2.0 s* *(2.9.1, F14: "no flywheel above 40" held only with the one set of noise that judged; over 12 sets 2.9.0 passes 40 in 43 of 216 such starts, most 64. Judged as a rate over the 12 sets, not worse than 2.9.0 by more than two standard deviations; 2.9.1 has 51)* |
| M4 | one flywheel blocked (`block_a`) after 5 s: stopped by SF-3 or SF-4 within 1 s *(S7: wheel A and wheel B, plants 0 to 8)* |
| M5 | a push past recovery: stopped by SF-1 *(S7: to both sides, plants 0 to 8; also a three times harder push to the front and the back, stopped by SF-1 or SF-5)* *(F2: the push comes 2.5 s after the start; 0.3 s after it, SF-1 or SF-14 stops it)* |
| M6 | forward 12 for 3 s, then released: CT-9. From 3 s after the release the average drive speed over every 1 s stays within ±1.5 *(owner's decision Q22, 2026-12-15)* *(S7: also backward; plants 0 to 8, of the older drive model the speed reached is asked of plant 0 only)* *(S25, CD-33: the wheel reaches 7 on 8 plants of 9; was 10. 2.0.3 drives at 8 when 12 is asked for)* *(F4: 7 on all 9 plants again; 10 stays out of reach while the firmware holds 8, Q58)* *(F5, question Q65, the reading taken: whether the wheel got to 7 is judged like M20, over 20 sets of noise for each plant, and passes if not more drives miss it than with 2.0.4, 3 of 180 forward and 4 back, plus two standard deviations of the difference. One tick's whole count on one set of noise is chance: 2.1.0 missed it in 14 of 180 drives back and passed on the one set that judged)* *(2.5.0, F9, [CT-24](03-control.md): after a drive it may step to where its plan has it, at 4 counts a tick. So from 3 s after the release the average over every 1 s stays within ±4.6, and within ±1.5 from 12 s after it; a wheel that shows 6 for 7 is allowed in 18 of 180 drives: 2.5.0 has 13 back and 2 forward)* *(2.9.1, F14: the step back to its place, no faster than 5.0 counts a tick over a second, and the rest 12 s after the release are judged as the speed is: as rates over the 20 sets of noise, not worse than 2.9.0, which steps faster in 21 of 360 drives and is not at rest in 18. One set judged until then, and it was chance)* |
| M7 | no frames after the start: it stands on, the drive wheel at 12 or less; motors off at 63 s, reason 7 (SF-6; until 2.9.0: stop at 1.0 s) |
| M8 | angle sensor frozen, samples missing, a 12° jump: each stopped by SF-8 within its count |
| M9 | turns, floor friction 1.0 and 2.0: a single burst keeps at least 12° after 2.5 s; 90° left and right within 37 s and 2°; 360° within 118 s and 2° on floor friction 1.0 and within 154 s, the command's own time limit, on 2.0 *(F3, CD-24: there each burst costs about 85 units of common speed, let down at CT-11's rate)*; no flywheel above 80 *(F3, CD-22; was 60)* (CT-12). *(S17)* Also 360° left and right, within 154 s and 2°, on floor friction 2.0 with the heading numbers of the fit in S13, where turning meets 11 to 23 % more resistance. The model's heading friction is the least certain part of it (MODEL.md): M9 shows the logic works, U6 to U9 decide. *(2.5.0, F9: the soft turn is the standard: a turn of 15° has kept 12° after **4.5 s**, and the full turn on floor friction 2.0 may take **160 s**)* *(2.9.1, F14: the full turn on the floor of S13's fit may end 2.1° off, as the other full turns since F13; it ends 2.015° off in 19 of 20)* *(F15: 2° for every turn again, and the whole judged as a rate, [below](#judged-as-rates-m9-and-m11))* |
| M10 | `C1` on the model with `roll_balance` set to 2.5 and to 3.6: taken within 0.1° of it *(S23: judged at 0.15°, below; **0.15° accepted**, CoS decision 2026-12-21, S24)*. *(2.2.0, F6)* judged against the balance point of the place where it stood while it calibrated, as M11 is; against the place of the start within 0.25° (Q67) |
| M11 | the zeros say 3.0 while the plant balances at 2.5 and at 3.6: after 20 s the estimate is within 0.1° and the mean opposed speed within ±12 (CT-7, CT-14; *S23: was 10, the speed they idle at*; *S25: judged against the balance point the plant really has at that moment, which its slow pushes move*) *(2.9.1, F14: within **0.12°**; the stand rocks otherwise under the gentle crossing of CT-29 than under the hard one, and its mean moves by hundredths of a degree: 0.10 and 0.12 in 19 of 20, 2.9.0 has 0.09)* *(F15: 0.1° again, judged as a rate, [below](#judged-as-rates-m9-and-m11))* |
| M12 | attitude filter: raw gyro and accelerometer synthesised from the plant's motion (gravity plus the drive wheel's acceleration at the sensor's height, open point O5) give angles within CT-3 |
| M13 | the drive belt (CT-18): true slack 0, 4, 8.5 and 14 counts, each with the slack setting at its built-in value, 0, 3 and 20 counts (set over page 6), and the limit at both ends of its bounds: stands, takes a push from behind, stands on |
| M14 | *(S7; 2.2.0, F6)* started while held upright with the drive wheel in the air, 2° from its zeros, plants 0 to 8, held for 3 s: nothing has to end; the drive wheel never above 10, no flywheel above 14 (CT-13, SF-14). *Until 2.1.1: stop with reason 11 within 2.0 s, drive speed never above 25* |
| M15 | *(S7)* grabbed and held on the floor while it balances: stop with reason 3 or 5 within 3.5 s of the grab (SF-3), drive speed never above 10. *(S10, Q27:)* if the wheels have been **idle** in every tick since the grab, the stop may come later, but at most **2.0 s** after the first tick that is not idle. Idle: both reaction wheels below 10 and their commands below 1000, drive wheel below 5 and its command below 3000. A robot that stays idle need not stop |
| M16 | *(S7)* lifted off the floor while it balances: stop with reason 3 or 5 within 3 s, drive speed never above 40 (SF-3, SF-21). *(S12, owner's decision Q33, 2026-12-16:)* while its wheels are idle, as in M15, the clock waits; then at most **2.0 s** after the first tick that is not idle, as there |
| M17 | *(S7)* faults in the raw sensor data, just after a push: 1 of 2, 1 of 3 and 3 of 4 samples missing, false edges in every second tick: stop with reason 8 within 0.5 s, angles less than 0.5° off until then. 1 of 10 missing, a false edge in every 20th tick, **one** false sample of 160 to 2000 °/s on any axis: stands on, angles less than 0.5° off |
| M18 | *(S9)* the reaction wheels' motors answer only to 90, 80 and 70 % of every command, as warm ones on a low battery may: plants 0 to 8, four seeds each, stand, take a push sideways and one from behind, drive, turn by 45°, stand on. *(2.2.0, F6)* at 70 % up to 3 of 36 starts may fail (2 do; a start let go off its balance point needs a catch: Q68); none at 80 and 90 % |
| M19 | *(S11, Q29)* lifted as in M16, with a drive motor whose wheel can just reach 24.4 in the air (SF-5's speed clause looks above 25; *3.0.0: above 38, 3.1.0: above 52, and the test passes as it stands*): plants 0 to 8, ten seeds each, both drives. Every run that was still standing when it was lifted stops within 3 s by SF-3 or SF-5 *(F3, CD-24: the test's own check that the case is met asks for one run that reaches the lift, not most)* |
| M20 | *(S12, Q34)* standing, jerked round 12 times the same way, every 5 s, by about 4° on a floor of half the friction and 7° on the nominal one; plants 0 to 8, both ways: stands, and is never more than 15° from where it faced (CT-11) *(F5, the CoS's decision of 2026-12-23: judged as a rate over 20 sets of noise, 360 runs a floor; it passes if not more runs fall or end more than 15° away than with 2.0.4, 2 on half the friction and 0 on the nominal floor, plus two standard deviations of the difference of two such counts, so 6 and 3. One set of 18 held such a run about once in fifteen sets, with every version; `acceptance.py --m20 2.0.4` measures the reference)* *(2.5.0, F9, the owner's first wish: the heading comes back to the run's course, CT-11. Judged now: every robot stands, and 15 s after the last jerk no more than 18 of 360 are still more than 15° off (measured 0 and 3). How many were so far off at some time is reported beside 2.0.4's: 22 and 13 against 2 and 0)* |
| M21 | *(S18, Q41; a law that is in no build but this test's)* M9's full turns, left and right, on both floors and the fit of S13, with the let-down between bursts following the floor up to 30 units a second: it runs through, no flywheel above 80, a single burst keeps at least 12°; its time and accuracy are reported only *(F3, CD-24: on the re-fitted model this law no longer meets the 75 s and 2° it was proven with; question Q49)*. And a build for the robot that asks for this law is refused |

### Judged over 20 seeds

*(Owner's decision Q23, 2026-12-15, written down before any result by it was seen.)* The simulated sensor's noise alone moves the result of M9, M10 and M11 by
about as much as their limits allow, so one run says little. Each case of these three tests (an angle on a floor, a balance point) runs with the noise seeds 0 to 19, on each
of the two plants by itself. It passes when

- the **95th percentile** of the error over the 20 runs (linear between the two largest values) meets the limit in the table above. These limits are
  the original ones. For the 15° burst, where more is better, it is the 5th percentile of the angle kept; for the time of a turn the 95th percentile of the time;
- **no** run of the 20 ends by a stop, and in **no** run a flywheel goes above 60.

If a case fails, the controller is improved, not the test.

### Judged as rates: M9 and M11

*(F15, 2026-12-26.)* The 95th percentile of 20 runs is the 19th of them, and one run moved the limits twice: 2.0 to 2.1° for a full turn (F13, F14), 0.1 to 0.12°
for the estimate (F14). M9 and M11 are now judged as M3, M6, M20 and M22 are: 60 sets of noise a case, every run held against the limits the tests began with
(2.0°, 0.1°, the times, the 12° kept), and **no more runs may miss one than with 2.9.0, plus two standard deviations of the difference of two such counts**. No
run may end by a stop and no flywheel may pass 80, as before. `python firmware/tests/model/acceptance.py --rates 2.9.0` measures the reference.

| Test | Runs | 2.9.0 misses | allowed | 2.9.1 misses |
|---|---|---|---|---|
| M9, ten cases | 600 | 5 | 12 | 6 |
| M11, two cases | 120 | 12 | 22 | 11 |

So 2.9.1 is not worse than 2.9.0 in either; the wider limits of F13 and F14 were chance. M10 keeps its 95 % of 100 runs. The older drive model, which only reports, runs 20 sets.

*(S23, 2026-12-21, CoS decision CD-28, under the owner's word of that day that the CoS may decide.)* **Here the tests' conditions were changed, and this is what and why.** S23
put three things into the plant that no earlier one had: a tyre that resists rolling, a contact patch that creeps, and slow unexplained pushes. Those pushes are set so
that 2.0.0 rocks as it did on the robot; they move the balance point itself by more than the 0.1° that M10 and M11 allow, for every firmware.

| Test | Judged | Reported only |
|---|---|---|
| M9 | without the slow pushes, on the floor that the recorded spins and turns have (`world.SPINS`) | on the patch that S23 fitted to a robot that only stood, with the pushes: the turn is made, but standing afterwards the heading wanders up to 3.8° (the hold acts beyond 2°); the full turn with the pushes (56 s, 1.4°) |
| M10 | without the slow pushes, over **100** seeds: 95 % of the runs within **0.15°**. The aim of 0.1° is **missed**: 95.0 and 93.3 % of 2000 runs each are inside it, and the test failed on GitHub *(CD-29)*. **0.15° is accepted as good enough (CoS decision, 2026-12-21, S24; answers Q57).** The model's balance point itself shifts by about 0.1° with the place; averaging over 8 to 12 s instead of 5 makes it worse. How many are within 0.1° is printed | with the pushes: 0.19 to 0.25° |
| M11 | without the slow pushes, 0.1° as before; the opposed speed within **12**, was 10: since 2.0.1 the wheels idle at 10 each on purpose, so 10 measured the idle speed | with the pushes: 0.15° |
| M18 | without the slow pushes | with them: how many of 108 are stopped (0) |
| M20 | as M9: without the slow pushes, on the floor of the recorded spins and turns, 15° as before *(CD-29)* | on the patch fitted to a standing robot: 7 % of the runs on half the friction end more than 15° away, 28° at worst (2.0.1: 10 %, 29°) |
| chip test, 90° | read 20 s after the command, was 15: a quarter turn takes 16 s in the middle on that patch; 6° as before *(CD-29)* | |
| `test_refit.py` | the belt's slack within 65 %, was 50: since the tyre the quick fit finds about half of it, every time *(CD-29)* | |
| M19 | a robot that is already falling when it is lifted, and stopped by SF-1 within 0.1 s, counts as not lifted (seen once in 90 runs) | |
| `soak.py` | 48 robots of ten minutes, at most 4 ended by SF-5 and none by another rule (was: 8 robots, none ended). 3 of 48 run over SF-5's speed when they brake from a two-second drive, warm; 2.0.1 does the same | |

M1 to M6, M9 to M12 and M14 to M20 run on two plants each: the one with the slack drive belt and the older one without *(added in
S5, 2026-12-15; until then they ran on the older one)*. *(F3, decision CD-23, 2026-12-20:)* **the belt model, with the spring the runs of 2026-12-20 showed
behind it, judges; the older model's results are printed and are no reason to fail.** The two ask for opposite drive gains, and the robot's drive under
2.0.0 chattered as the belt-and-spring model does (14.5 to 14.8 Hz against 13.2 to 14.6; the older model: 5.6 to 8.3).

## Bench tests (S4, each step approved)

Robot lying as it usually lies, wheels free, the owner at the power switch, recorded over USB (listen only).

| Test | Checks |
|---|---|
| B1 | power on, off and reset ten times with the battery on: nothing moves; the enable lines stay off (meter or scope) |
| B2 | after power-on: version 200 on page 4, flags plausible, F2 frames once a second, no hardware fault |
| B3 | **the only bench test with motors powered**: flywheel A alone at command +300 for 0.5 s, then B, then the drive wheel in steps from 400 to at most 800 (it breaks away at 450 to 520) *(S7: was 300, which moves nothing)*: each turns, and the sign of its speed in the telemetry matches the data pack (HW-4, HW-5); finds the enable and direction levels and which encoder is which (O3, O4) |
| B4 | angle conventions: lying, pitch −93 to −99; held upright where it balances, roll 2.5 to 3.6 and pitch 0.5 to 1.5; tilted the way the forward command drives, pitch grows (CT-2, O6, O9) |
| B5 | heading drift lying still for 5 min: at most 10° (CT-4) |
| B6 | battery reading against a meter within 0.1 V; USB only reads under 6 V and a start is refused with 23 |
| B7 | step time on a test pin against the F2 report, within 50 µs; no jumps of about 1 ms in 30 min (TM-6); stop on a late step with a test build that delays (SF-9) |
| B8 | starts refused lying down (20), on USB power (23), by button without a link (26) |
| B9 | every frame of the app's set cut short, then a valid frame: understood every time (SF-15) |
| B10 | save, power off and on: the values come back with flag 1 |
| B11 | update over Bluetooth: a signed image to the free slot, trial, confirmation; an image that never confirms is rolled back after its third start, or at the first watchdog reset (Q10); an unsigned or damaged image is refused; power cut during the transfer: the old firmware starts |
| B12 | the ROM loader still answers, read only (`stm32bc dump --id-only`) |

## Upright tests (S4, each run approved)

Through the app's normal arming flow, 30 s runs on the mat, recorded over USB. New recordings go into the data pack's format and are
compared by its scripts (R7).

| Test | Checks |
|---|---|
| U1 | three runs without keys: CT-6, CT-7, CT-10, CT-11 |
| U2 | held start, the owner letting go on the count as usual: balances, no flywheel above 40 |
| U3 | forward and back: CT-9 |
| U4 | stop key: motors off in the first tick after the frame (F3 event against the app's log) |
| U5 | link cut by closing the app: it stands on, and switches off after 63 s, reason 7 (2.9.1; until 2.9.0: stop at 1.0 s, 3.0 s until 2.1.1) |
| U6 | six short bursts, three each way: each keeps at least 12° by the firmware's heading, and the owner sees it turn |
| U7 | turn by 90° left, then right (command `10`) |
| U8 | `C1` taken (CT-15); the estimate kept into the next run (CT-14) |
| U9 | 360° turn. Needs a run over 30 s: the owner's separate approval |
