# F6: a stop that always arrives, and a start that is easy: log

2026-12-23, evening. Clean-room mode, unattended, no robot, nothing written to a chip. The order: part A the stop, part B the easy start, part C small things,
part D the hand-over as open firmware 2.2.0. Read first: the ledger, [BD8-LOG](history/BD8-LOG.md), SF-12 to SF-14 in [04-safety](../firmware-spec/04-safety.md), `firmware/scripts/hand_starts.py`.

## Part A: the stop

**The outcome.** The fault of bench day 8 is reproduced in simulation, with the old app to the tenth of a second. One lost answer can no longer hold a stop back:
the firmware stops by itself after 1.0 s without a frame (was 3.0 s), and the app closes a link whose write stays unanswered for a second and makes a new one,
where the stop goes out first. Fast data is 25 a second unless 50 is switched on. No new frame, no new characteristic, no new kind of write.

### A1. What the recordings say (`firmware/scripts/link_gaps.py`)

All 14 recordings of the data pack (2026-12-21-c is the same file as -a and is counted once): 9,331 frames answered, 35.0 minutes of runs.

| | Frames answered | An answer takes: middle, 99 of 100, slowest | Gap between two frames in a run: middle, largest | Not answered |
|---|---|---|---|---|
| Without fast data, 13 recordings | 7,192 | 35 ms, 64 ms, 115 ms | 0.24 s, 0.42 s | none |
| With fast data at 50 a second, 2026-12-23-a | 2,139 | 37 ms, 81 ms, **153 ms** | 0.24 s, **0.44 s** | **22, all after the first** |

- After the first unanswered frame (a released stick, sent at 1451.9 s) no frame was answered, and **the link dropped 29.9 s later**. That is Bluetooth's rule: one write
  with response at a time, 30 s for its answer. The robot's data arrived all the while. So the cause named in BD8-LOG holds; what lost the answer is not known.
- The five slowest answers of all recordings (107 to 153 ms) are from the one recording with the link 95 % full. One lost answer in 2,139 frames against none in
  7,192 could still be chance (about 1 in 4), so the full link is a suspect, not the proven cause.

### A2. The fault in simulation, before the mend (`LostAnswerTests`, `SimulatedLinkFaults`)

The simulated link now follows Bluetooth's rule: one write under way at a time; an answer that never comes holds every later write back and drops the link after 30 s.
It can also answer slowly, and share a module that carries too little (a full link). With the app as it was and the simulated firmware 2.1.1:

| | Bench day 8, run 3 | Simulated, old app |
|---|---|---|
| The app says "Bluetooth error", disarms | 0.5 s after the frame | 0.5 s |
| Stops sent, none answered | 22 | every one, one a second; 6 held back on the link |
| "STOP NOT CONFIRMED" | yes | yes |
| Space | changes nothing | changes nothing |
| Motors off | 3.0 s after the last frame that arrived, firmware reason 7 | 3.0 s after it (2.9 s after the fault), reason 7 |
| The link drops | 30.0 s after the first unanswered frame | 30.1 s |

### A3. The mend

1. **The firmware stops sooner** (SF-6): 1.0 s without a valid frame, was 3.0 s. The app's frames come 0.24 s apart in a run and never more than 0.44 s in 35 minutes, so 1.0 s is
   2.3 times the largest gap. It is also 0.28 s more than the longest gap the app itself still calls healthy (0.42 s rhythm and 0.3 s for an answer). `link_gaps.py --check`
   holds both in CI: the time must be twice the largest recorded gap and 0.2 s more than rhythm and write timeout. Shorter than 0.9 s would break the first rule.
   A run started by the robot's button with a frame up to 1.0 s old (SF-13 allows that) gets its second from the start.
2. **The app gives a write up after 0.3 s** (was 0.5 s; twice the slowest answer on record). The run is ended and the stop sent, as before.
3. **The app watches the write it gave up.** Bluetooth still holds it. If it has no answer after 1.0 s, the app sends nothing more on that link, closes it and connects again
   (after 0.5 s; 1, 2, 4 s if it must do so again within 20 s), whatever "reconnect by itself" is set to. The stop goes out first on the new link, as after every loss.
   An answer that comes late (within the second) frees the line and nothing is closed. The alert says what happened: "No answer from the robot".
4. **Nothing else feeds the robot.** After a stop request the app sends only stops; pages only to a robot lying still. So the firmware's rule always gets its second.
   Tested with a robot that no longer listens while its link answers: two frames go out, the motors are off within 1.0 s.
5. **Fast data at 25 a second** unless "Fast data at 50 a second" is switched on (new switch, off). The firmware 2.2.0 steps off, 25, 50, off (was off, 50, 25, off), so the
   link is never 95 % full unless asked for; with 2.1.1 the app passes 50 for 1.5 s on its way to 25. The fast data's own end stays at 3.0 s without a frame, so it still tells the fall.

Simulated with the mended app (a lost answer in a run, nobody presses anything; making the link again takes 0.5, 1.5 or 3 s):

| | Firmware 2.1.1 | Firmware 2.2.0 |
|---|---|---|
| Run ended, stop sent | 0.4 s | 0.4 s |
| Link closed by the app | 1.1 s | 1.1 s |
| Stop answered on the new link | 2.3, 3.3, 4.8 s | 2.3, 3.3, 4.8 s |
| **Motors off, after the last frame that arrived** | 2.2 s, 3.0 s, 3.0 s | **1.0 s** |

A slow link (every answer 200 ms): the run goes on. Answers slower than 0.3 s: the run is ended and the stop arrives in its turn, on the same link. A link that carries
800 bytes a second (between what 25 and 50 frames need): at 50 the module drops data and answers, the run is ended and the stop arrives; at 25 nothing is lost.

### A4. From Space to motors off

| | Before F6 (2.1.1) | Now (2.2.0, this app) |
|---|---|---|
| Healthy link, usual | 0.05 to 0.3 s | the same |
| Healthy link, longest with the slowest answers on record | 0.53 s | 0.53 s |
| Healthy link, longest the app allows before it calls the link faulty | 1.23 s | 0.83 s |
| **This fault** (an answer lost, nothing arrives after it) | **3.0 s** after the last frame; seen on the robot | **1.0 s**; 1.2 s if a frame sent just before Space was still on its way |

- Healthy: Space waits for the answer of a frame under way (153 ms at most on record; the app gives up at 0.3 s), then 200 ms since that frame, at most 20 ms for the app's
  own step, then the stop's own way (the same again) and one step of the firmware (5 ms).
- The 200 ms between frames is an approved limit and was left alone. **A stop that need not wait for it would save up to 0.2 s: the owner's decision.**
- **Not done, and why**: a stop written "without response" would pass a held line. It is a kind of write the app has never made, it cannot be proven in simulation
  and the fault cannot be provoked on the bench, so it would be a new, untested way to send. It stays an idea for the owner.
- **What the bench must show** (the plan's link check): that Windows really lets go of the connection when the app closes it, and how long making it again takes. The
  journal now says so in seconds. In simulation the mend holds for any time; with 2.2.0 the motors do not wait for it.

### A5. Changed

- Firmware: `SF6_LINK_TICKS` 200, `FAST_LINK_TICKS` 600 (new), the order of the fast data's rates, `FW_VERSION` 220; host tests H2 and the tick's; M7; the target's rule test.
  Spec: SF-6, PR-19, the reason table, M7, U5; `docs/devices/unicycle/protocol.md`.
- App: `SafetyLimits.WriteTimeout` 0.3 s, `LineDeadAfter` 1.0 s; `SafetyController` (the unanswered write, the dead line), `ConnectionManager.Remake`; `UnicycleFirmware.DeadManOf`;
  fast data's rate (`SetFastDataMost`, the switch in Settings); the simulator's link faults and its firmware by version. 16 new tests in `LostAnswerTests`, 3 in `FastDataTests`.
- `firmware/scripts/link_gaps.py` (new, in CI with `--check`), `docs/firmware/figures/link-gaps.json`.
- Tests: 1,219 C# pass; the firmware's host, model and replay tests pass.

## Part B: the easy start

The owner's order: the start window gets wider, in the app and in the firmware. He bends down, holds the robot on the floor and had to hit 1° for 1.5 s.
Goal: from upright to started within 3 s, 9 times of 10, with hands like his. **The goal is not reached: 73 of 100, where 2.1.1 as he started it has 10.**
Everything here is simulation; no robot was touched.

### B1. His hands (`firmware/scripts/his_hands.py`, `docs/firmware/figures/his-hands.json`)

- The four holds of 2026-12-23-a before a start: 26, 124, 22 and 63 s upright in his hands. Inside 1° by 1°: 57, 18, 55 and 43 % of the time.
  Inside 3° by 4°: 85, 60, 75 and 90 %. Inside 4° by 5°: 86, 73, 76 and 91 %.
- What they do: 1.2° sideways and 1.0° front to back away from the middle (standard deviation), 0.45° of motion in half a second (2.4° in 1 of 20),
  and now and then a new place 3° off. `hand_starts.py`'s hands were quieter; the hands fitted here are within a factor 1.16 of the recorded ones in
  every measure, and `his_hands.py --check` keeps them there.

### B2. What physics allows

- Sideways the body falls e-fold in 0.12 s (8.25 a second). A catch costs 15 to 30 units of wheel speed (A − B) for each degree of lean plus
  speed over 8.25, and the wheels' stops are at 90 for 1 s, 100 for 0.5 s and 110 at once. That is about **5° sideways and 4 to 5° front to
  back** for a robot let go at rest, if the whole law has it from the first tick.
- Measured with 2.2.0 in a vice (200 robots, let go 0.5 s after the start; counted from each robot's true balance point):

  | let go at | taken by SF-13 | stand | fastest wheel, middle / most |
  |---|---|---|---|
  | 0° | 198 | 198 | 14 / 72 |
  | 1° sideways and 1° front to back | 198 | 198 | 48 / 76 |
  | 2° sideways | 198 | 198 | 57 / 92 |
  | 3° sideways | 198 | 193 | 68 / 105 |
  | 4° sideways | 97 | 79 | 79 / 107 |
  | 3° front to back | 198 | 198 | 37 / 87 |
  | 4° front to back | 198 | 196 | 39 / 97 |
  | 5° front to back | 108 | 101 | 46 / 85 |
  | 4° sideways and 5° front to back | 49 | 37 | 82 / 109 |

  The window is measured from the firmware's zeros and the vice from the balance point, which is up to 0.6° off: at the window's edge half are refused.
  **The aim of 4° and 5° is met at the edge of what the wheels can do, not inside it**: up to 2° sideways and 3° front to back every robot is caught,
  3° sideways and 4° front to back 39 times of 40, 4° and 5° together 7 times of 10. A wider window than 4° by 5° would start robots that cannot be caught.
- Not perfectly still: SF-13's motion limits are doubled (3° in 0.5 s, 1.5° in 0.1 s). No hold: the app asks for two status lines inside the window, 0.2 s.
- What hands cost: a body in compliant, restless hands cannot be told from a free one by its own motion within 0.1 s. A fall shows when the body moves
  away from the zero at 9 °/s and still faster; by then it is 2.2 to 2.9° further in lean plus speed, whatever angle it was let go at. That is why
  a catch out of his hands takes wheels to 50 in the middle and 90 to 100 in 1 of 20, and why some fall.

### B3. Two ways compared (`firmware/scripts/easy_start.py`, 400 holds with his hands each)

| | started | within 3 s | time to start, middle / 9 of 10 | stand | within 3 s and stand | ended in his hands | fell |
|---|---|---|---|---|---|---|---|
| 2.1.1, as he started it (1°, 1.5 s) | 183 | 82 | 3.5 s / 10.4 s | 77 | **40 (10 %)** | 93 (reason 11) | 2 |
| 2.1.1, the app's start by itself (2°, 1 s) | 279 | 238 | 0.2 s / 3.9 s | 98 | 85 (21 %) | 161 | 3 |
| way 1: the wide window, then 2.1.1's law at once (no held start) | 366 | 347 | 0.2 s / 0.7 s | 116 | 113 (28 %) | 173 (SF-3) | 33 |
| **way 2, built as 2.2.0**: started in his hands, gentle there, caught when let go | 366 | 347 | 0.2 s / 0.7 s | 307 | **293 (73 %)** | 22 | 24 |

- A start the firmware refuses counts as failed: the app disarms. The hands open 0.3 to 0.7 s after the start frame ("on the tone": 114 of 122
  started stand), 0.7 to 1.5 s (106 of 122) or 1.5 to 3 s (87 of 122), a third each.
- **Way 1 is not enough.** The window lets it start, but the full law fights hands that are still on it: 173 of 366 run the wheels to SF-3's
  limits in his hands. Only who lets go at once is served.
- **Way 2 is the easier one for a person**: he may let go whenever he likes within 10 s. It is what 2.2.0 does.

### B4. The start of 2.2.0

1. SF-13: 4° sideways, 5° front to back, the motion limits doubled.
2. The motors come on in his hands. The law aims at the zeros but keeps the reaction wheels within 12 each and the drive wheel within 8. Once a
   wheel has gone half of that, the law's target gives way to where he holds it. A wheel at a steady 12 pushes nobody.
3. It falls (9 °/s away from the zero and faster, three ticks): the catch, with the whole law. Hands felt in the catch (the wheels change by 30 in
   0.1 s, the body stays and its speed does not answer): gentle again, nothing ends.
4. It is quiet near its zero: the firmware tries the whole law for 0.3 s. Hands show, or the body answers and it is Running: 0.85 s after a start
   exactly at the balance point, 0.6 s after a catch.
5. Reason 11 only when the law has lost a wheel in the hand (A − B at 70, drive above 15) or after 10 s without Running; a second before that it is
   tried once more. Once Running, hands are SF-3's
   business, as before.

After the catch it stays where it stands. The reaction wheels are under 20 again 3 s after the hands opened in the middle; for 1 start of 20 they are
not within the 8 s that were watched.

### B5. Why not 9 of 10, and what is worse than 2.1.1

Of 400 holds, 107 do not end standing within 3 s: 34 are not started (SF-13 refuses 20 as moving and 8 as unsettled, 6 never come inside the
window), 24 fall, 22 end in his hands (SF-3: he held on after it ran), 13 end later, and 14 stand but were started later than 3 s. What would help
most is hands that let go on the tone: 114 of the 122 that were started then stand.

- **Q66**: held rigidly, exactly where it balances, it looks like standing and runs in the hands after 0.85 s; SF-3 ends it. Let go after 1 s the
  wheels reach 88 at most (2.1.1: under 40). M3 says so.
- **Q67**: after a gentle start it wanders up to 5 cm (2.1.1: 1 cm). `C1` then finds the balance point of that place. M10 is judged against that
  place now, as M11; against the start's place it is bounded at 0.25° (0.16 to 0.18°). The cause of the wander was not found.
- **Q68**: with the motors at 70 %, 2 of 36 starts fail (2.1.1: none). M18 allows 3.
- R1: the four recorded held starts that ended with reason 11 run through 2.2.0's rules. Their wheels reached 60 to 65.
- A start with the drive wheel in the air no longer ends (M14): the wheel stays within 8.

### B6. The app's start conditions, each with its reason

| Condition | Reason | 2.2.0 |
|---|---|---|
| Supervised verification is on | the owner's rule: starts only with him next to the robot | kept |
| Armed with the checklist | his five points, at the robot | kept; **Run again with Enter** (new, off by default) arms again within 3 minutes of a run's end |
| No lockout (battery 23 V, firmware on trial) | a weak battery cannot catch; a trial firmware is unproven | kept |
| The Drive page is in front and takes input | Space must work | kept |
| All direction keys released | a start must not drive off | kept |
| The balance point is measured | stored for good; it costs nothing | kept |
| All three wheels still | the catch needs the wheels' whole range; the firmware refuses anyway (22) | kept: seconds after a fall |
| Seen lying since arming (start by itself) | nothing starts in the moment of arming | kept: after a fall it lies |
| Not later than 2 minutes after arming (start by itself) | an armed robot must not start in someone's hands much later | kept: Enter arms again |
| The app has read the robot's state after the last run (5 s lying) | it shows why the firmware ended it | kept |
| Within 1° (key) or 2° (by itself) of the zeros | the old firmware began its law where it was held | **3.5° sideways, 4.5° front to back** |
| Held there for 1.5 s or 1 s | the same | **two status lines, 0.2 s** |
| Not moved by 0.6° between two lines | a start while tipping fell with the stock program | **dropped**: the firmware judges it, with newer angles (SF-13, 21) |
| "It ran fast before: switch it off for 5 seconds" | the stock program may rewrite its zero when a wheel ran at 100 | **dropped**: the open firmware never does, and it sent him to the switch after every fall |

- **"Let go"** is now said when the robot is seen to have the start (a wheel turns: one or two status lines), not when the frame goes out. A refused
  start no longer tells him to let go of a robot with its motors off.
- **Clicks**: the first run as before (the checklist is the rule). Every further run within 3 minutes: wait about 5 s with the robot lying, Enter on the
  wireless keyboard, three rising notes say "armed", stand it up, let go on the tone. No walk to the PC. Later, or in a new connection: the checklist.
- **A space typed into the approval box** is a space while disarmed and nothing balances (part C's item, done here): Esc, and Space anywhere else, stop as ever.

### B7. Sound (follows the sound setting)

- **The tone**: armed for a start by itself and upright in his hands, one short beep; the nearer to the window, the higher (G4 to G5, eight steps)
  and the sooner again (every 0.6 s far off, 0.25 s inside). Further than four windows off (14° sideways, 18° front to back) it is silent.
- **"Let go"**: the two rising notes of "release now", the second held, at the level of the end sounds.
- **Armed again**: three quick notes, the last a fifth up. A refusal: the falling warning.

### B8. Found by the gates, and mended

The first run of the gates on this start failed two of them, three times. Twice for one reason: **the rule that feels hands in a catch was wrong.**
It said "hands" when the wheels changed fast and the body did not move, and then the law went gentle and braked the wheels of a free robot.

- **At the turn of a catch** the body is where it was 0.1 s before, though it went half a degree and back. `delay_proof.py`: 1 to 2 robots of 100
  fell, let go cleanly within 0.7° of their balance point, with the sensor 0 to 6 ms late. Mended: the rule asks how far the body travelled in the 0.1 s
  (largest less smallest), not where it ended. A host test holds it, and fails on the old rule.
- **Leaning to unwind its wheels** a free body stays still at 1 to 2° while the wheels change against gravity. `hand_starts.py`: one robot fell out of
  careful hands. Mended: what gravity asks of the wheels, 9 for each degree in 0.1 s (`HELD_WEIGHT_X2`, from the fitted `FALL / REACTION`), is not a push.
- **A free robot that never left the start**: one of 495 in `delay_proof.py` stood by itself under the gentle law for 10 s and was then switched off
  with reason 11. Its pitch rocked 0.6° about a point 0.8° from the zero, on a drive wheel that sticks, and so was never "quiet" for 1.5 s. Mended: the
  second try allows 2° front to back (`HELD_TRY_PITCH_CD`); the first, 0.3 s after the start, keeps 1°.
- After all three: the delay proof has no fall and no stop; `hand_starts.py` has no fall out of hands from pinched to restless (794 of 800 taken; 2.1.1 took 649), and
  4 of 1,264 out of rough hands and hands reaching for a button, which 2.1.1 refused. Its rule is now: none out of honest hands, at most 1 in 100 of all.

**After the first push of this start all gates were run (part D), and they found more.** Each time the cause was looked for before anything was changed.

- **Three nightly tests asked for fast data in the old order** (50 a second first): `test_fast_data.py`, `test_target.py` and `test_export_chain.py` failed, and
  `budget.py` measured 25 a second where it meant 50. They ask as part A made it: two commands for 25, a third for 50. No firmware was changed for this.
- **Clean starts that failed.** `turn_floors.py` had 6 stops where 4 are allowed; over 28,000 robots 57 against 2.1.1's 32. Sorted by time, the stops in turns
  were alike. The excess was 7 starts of 14,000 that failed after a clean release (2.1.1: none), for two reasons, both in the rule that feels hands:
  - *The slow turn of a catch.* Half a degree from its zero a catch turns the body round slowly: it had gone less than 0.3° in 0.1 s although its speed had
    changed by 8 °/s. "Hands", the law went gentle, the wheels of a free robot were braked, it fell. Now hands are felt only where **the body's speed did not
    answer the push** (it changed by less than 5 °/s in that time). A host test with such a body fails on the rule as it was.
  - *Never quiet.* A free robot can swing slowly under the gentle law, its wheels from bound to bound, and is then never quiet for 1.5 s: switched off after
    10 s. Now **one last try** is made a second before that, unless the wheels are far out of their bounds. In hands it ends as it would have.
- **A wheel starved by the rule for a stuck wheel** (Q69), found and **not mended**. `soak.py` over 2,400 robots has one start that falls 1.8 s after a clean
  release (2.1.1: none). The trace: a reaction wheel creeping through standstill, a count every third tick; each count begins the stuck wheel's ramp again at
  the dead band's 167 while the law asks up to 967, so the gentle law cannot hold a body that is half a degree off. Three ways to feed that wheel were built
  and measured. In every run: the fall is gone, but one lifted robot of 90 was no longer stopped (M19). In the start only: one of M5's falls is stopped by
  another rule and M6 has 12 short drives where 10 are allowed. In the catch only: no cure. So the rule is 2.1.1's, and the question is tonight's.
- **As built in the end** (the figures above this heading are those): `easy_start.py` 293 of 400 (298 before the last two mends: hands are felt less often now,
  so 22 starts end in his hands where 16 did, and 24 fall where 27 did); `hand_starts.py` 1 fall in 1,264 starts that are taken, none of 794 out of hands
  from pinched to restless; the delay proof made again, no fall.
- **What is left** is written as questions: clean releases that still fail, about 1 in 10,000 to 20,000 (Q69, Q70), and whether 2.2.0 is stopped more often
  once it runs (Q71: in turns on slippery floors 93 stops in 56,000 robots against 2.1.1's 76, in the soak 3 late stops in 2,400 against 1; each within chance,
  none shown to be equal).
- The clean-room guard refused two of my commands for their words alone: a text that named the bench script, and a text with the word that also starts a
  recursive search. Both were written again without those words. Nothing was worked round.

### B9. Changed

- Firmware: `sf_run.c/.h` (the stages, SF-14), `control.c` (gentle in the hand, the target that gives way, the catch), `fw_defs.h` (SF-13's window, the
  constants of the held start), `supervisor`, `fw_tick.c`, the replay tool. Host tests `test_sf_run` (20,533 checks), `test_supervisor`, `test_control`,
  `test_commands`, `test_tick`; model tests M3, M10, M14, M18; R1's list.
- Spec: SF-13, SF-14, CT-13, M3, M10, M14, M18; questions Q66 to Q68.
- App: `BalanceRules` (the wide start), `FirmwareInfo.WideStart`, `SafetyController` (the window, "let go", `ArmAgain`, the tone's step), `StartTone`,
  `CueSound`, the Enter key, the setting, the typed space; the simulator's window. 28 new tests in `EasyStartTests`, 4 in the app's tests.
- `firmware/scripts/his_hands.py`, `easy_start.py` (new), `docs/firmware/figures/his-hands.json`, `easy-start.json`.
- Tests: 1,250 C# pass; the firmware's host, model (31) and replay tests pass.

## Part C: small

- **`.claude/CLAUDE.md`** (on the owner's order): the robot's firmware is the open 2.1.1, written on bench day 8, and 2.2.0 is built. The owner's stop at the robot
  is Space on a wireless keyboard; there is no game controller, and plans and checklists say Space. The easy start, "Run again with Enter", the typed space
  and the link-loss stop after 1.0 s from 2.2.0 on are there too.
- **The plans**: [bench day 8's plan](BENCH-DAY-8.md) said "B on the controller" in three places; they say Space on the wireless keyboard now, with a dated note
  at its top. No other current plan named a controller. The app's support for a game controller is as it was: it is for whoever has one.
- **`run_line.py`** counted no turn of the real day, because the app's recording names a turn by its bytes (`79 78 10` and the angle in tenths of a degree),
  not by the toolkit's word. It reads both now, and its self-test writes turns the way the app does. On the day's recording: turns 1 of 1, 10 of 10, 10 of 10
  and 8 of 9 (run 3, which the lost link ended).
- **`smoothness.py --real`** put turns of 15°, 45° and 90° into one table against limits made for 90°. Each turn carries the angle that was asked now; there is
  one table for each angle, and a turn that was broken off (less than three tenths of its angle) is left out and counted in a line of its own. 2.1.1 on the
  robot: 17 turns by 90°, 6 by 45°, 6 by 15°.
- **Replay test R8** expected only USB runs in the data pack. A run with fast data over Bluetooth is put into the test's copy of the pack, and the counts are
  those of a pack that has both.
- **A typed space**: a space typed into a text box (the approval sentence of the data day) while disarmed, with nothing balancing, is a space and no stop.
  Armed, or with a robot that balances, it is the stop as before; Esc stops everywhere. `StopKeyTests` holds each case.

## Part D: the hand-over

### D1. The build

**Open firmware 2.2.0: 91,952 bytes, SHA-256 `7509a5e586f19d1ae0919c3c0d8fda87e0cbf8c6f750f63ed20ee1a303d21245`**, the firmware of commit `387732a`
(`fill_and_build.py` says GO; 2.1.1 has 91,128 bytes). Written to no chip. Against 2.1.1 it has the link-loss stop after 1.0 s and the new order of the fast
data's rates (part A) and the start (part B: SF-13, SF-14, CT-13; SF-21's rule for a start went with the old held start). Once Running, its law and rules are
2.1.1's (compared file by file).

### D2. Every gate, on the sources of that commit, on this PC (Windows)

| Gate | 2.2.0 | 2.1.1 (F5) |
|---|---|---|
| `host_tests.py`: source rules, unit tests, replay tests, model tests | passed: 31 model tests (M6 back: 9 short drives of 180, 10 allowed) | passed |
| `delay_proof.py` made again, `--check`, `--quick`; `delay_budget.py --check` | no fall, no stop; 20 seeds, 5 robots each, up to 10 ms | the same |
| `monte_carlo.py` 200, and on the older drive model | 200 of 200 stand | 200 of 200 |
| `fault_campaign.py` 200 | 0 wrong | 0 wrong |
| `hand_starts.py`, whole and `--quick` | 1 fall in 1,264 starts taken; none of 794 out of hands from pinched to restless | took 708 of 1,400 |
| `easy_start.py`, whole and `--quick`; `his_hands.py --check` | 293 of 400 holds stand within 3 s (guard: 66 %) | 40 of 400 |
| **`turn_floors.py`**: 1,400 robots on 0.5 and 0.7 of the grip | **failed: 5 stopped, 4 allowed** | 3 |
| `odd_floors.py`: 19 floors, 24 robots each | 0 of 456 stopped | 0 of 456 |
| **`soak.py`**: 48 robots for 10 minutes | **failed: 47 good; robot 44 is stopped by SF-3 after 334 s, and only SF-5 may stop** | 48 good |
| `false_stops.py` 2000 | 0 false stops in 28,000 robots (3 allowed) | 0 |
| `sensitivity.py --quick`, `bench_day_runs.py` 60, `rare_robots.py`, `heading_hold.py` 100, `smoothness.py --sim`, `test_pattern.py`, `data_day.py`, `run_line.py --self-test` | passed | passed |
| `test_fast_data.py`, `test_export_chain.py --must`, `test_compare_firmware.py --must`, `test_refit.py` | passed | passed |
| On the emulated chip: `build_target.py`, `test_target.py` (123 checks), `budget.py` (longest tick 1.94 ms of 2.0), `test_rules.py` (25 faults), `test_power.py` (20 cuts), `fuzz.py`, `test_sensor_delay.py`, `test_sensor_filter.py`, `test_push_runner.py`, `test_fill_and_build.py`, `test_bench_day.py` | passed | passed |
| `firmware_quick.py --sanitize`, `design_control.py --check`, `link_gaps.py --check` | passed | |
| The app: `dotnet test` (unchanged since part C) | 1,250 of 1,250 | 1,197 |
| The toolkit: `pytest`, `ruff` | 619 passed; clean | 619 |
| The demo page: `web/build.py`, `check.mjs`, `look.mjs`, `check.py` | 8 firmwares; let go 3° to the side and 2° front to back, 10 of 10 are caught and stand | |

### D3. Rates over many robots, against 2.1.1 on the same robots

The gates' own counts are too small to tell two versions apart, and the motion is chaotic: which robot is stopped changes with any change before it.

| | 2.2.0 | 2.1.1 |
|---|---|---|
| Holds with his hands that end standing within 3 s (`easy_start.py`) | 293 of 400 | 40 of 400 |
| Clean releases within 0.7° that fail, floors with 0.5 and 0.7 of the grip, 11 s | 1 of 42,000 | 0 of 28,000 |
| The same on the model's floor and half of it, 5 s | 1 of 28,000 (Q69) | 0 of 28,000 |
| Stops in four quarter turns on floors with 0.5 and 0.7 of the grip (`turn_floors.py`) | 93 of 56,000 | 76 of 56,000 |
| The soak, 10 minutes, warm and drifting (`soak.py`) | 2,385 good of 2,400: one start falls (Q69), 3 late stops | 2,387 good: 1 late stop |

**2.2.0 starts far more easily and is not shown to be worse once it runs; it is not shown to be equal either.** In turns on slippery floors it has a fifth more
stops (1.3 standard deviations of the difference), in the soak 3 late stops against 1. Both are what chance gives, and both lean the same way. The likely
reason is the one of Q67: for some seconds after a gentle start the robot is less settled than after 2.1.1's.

### D4. The two red gates

`turn_floors.py` (5 where 4 are allowed) and `soak.py` (one robot stopped by SF-3) are **left as they are, and red by one robot each** on this PC. Their limits were
set by what one earlier version happened to do in the same few robots, with no room for chance: 2.1.1 itself, at its rate over 56,000 robots, would fail
`turn_floors.py` in 1 night of 23. Q71 asks the CoS whether they should judge a rate against the version before, as M6, M20 and `false_stops.py` do since Q65. I did
not change a gate to let my own build through. The nightly campaign runs them on Linux, where the chaos falls otherwise: it may be green or red there.

### D5. What is handed over

- **The demo page** has "Let go at an angle" since part B: the visitor sees 2.2.0 released at an angle and caught, and every older version refuse the start.
  It is built from these sources by its workflow.
- **[Bench day 9](BENCH-DAY-9.md)**, about 30 minutes of the owner's time: write 2.2.0, the link and stop check lying, the firmware's own stop after 1 s, ten
  starts in a row, more and more careless, and one data pattern. **[Its approvals](APPROVALS-DAY-9.md)** as seven sentences; nothing is approved in advance.
- **The ledger**: 2.2.0 with its sum and size; tonight's start prompt (fit the model to 2026-12-23-a, then search all night for smoother turns, starting from
  2.2.0, with Q69 to Q71 named); bench day 9's start prompt.
- `versions.py` knows 2.2.0 by its commit, so tonight's search can play it against any candidate on the same robots (`--library`).

### D6. Not done, said plainly

- **The goal of 9 starts in 10 within 3 s is not reached: 73 of 100** with hands like his (2.1.1 as he started it: 10). On the tone 93 of 100.
- Two long gates are red by one robot each (D4).
- A wheel starved by the stuck-wheel rule makes 1 clean release in 2,400 fall (Q69): found, three mends tried, none taken.
- Nothing here was on the robot. The stop's fault cannot be provoked on a bench; bench day 9 shows what can be shown.

### D7. Red on the way: CI's coverage step

CI for the push of parts B and C was red in one step: the coverage run of the app's safety core hit its limit of ten minutes; every test passed. One test of F5
(the data day's pattern is gone the next day) moved the app's clock on by 24 hours, and with it every timer of the safety controller, tick by tick: five
minutes of the test run on this PC, 6.5 minutes of coverage in CI before F6, 7.5 after part A and more than 10 after part B, each part having added a little
to what a tick does. The test now begins five minutes before midnight, in a time zone of its own, and waits six: the same day's end, in a quarter of a second. The
core's 987 tests take 13 s where they took 5 minutes. Nothing in the app changed.

