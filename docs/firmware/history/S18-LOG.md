# S18 log: the decisions after review F1, and the four tasks before bench day 2

Running log of session S18 (2026-12-19), newest entry last. No robot, no flashing, no signing key, no release.

## Step 1: the decisions (done, except QUESTIONS.md)

**This part ran in bench mode.** The order asked for a clean-room session, but the session had been started with `bench.ps1`, which refuses every change under `firmware/`. Nothing there was changed, built or run. So the decisions are
here and in the [ledger](../../development/LEDGER.md); **`firmware/QUESTIONS.md` and steps 2 to 4 wait for a new conversation in clean-room mode** ([CLEANROOM](../../firmware-spec/CLEANROOM.md), "Where to work").

"CoS decision" = decided by the Chief of Staff for the owner, 2026-12-19. D1 to D4 and Q46 were given; Q39 to Q45 were chosen by this session under the rule given with them: the safest option that keeps every limit and safety rule;
what needs robot data stays open.

| # | CoS decision | Why this one |
|---|---|---|
| D1 | The app keeps the name Balance Control | given |
| D2 | Ink for controls instead of the Windows accent colour | given |
| D3 | The new mark becomes the app's icon | given |
| D4 | The robot picture beside the Drive page | given |
| Q39 | **Yes**: start check 2.0° sideways, 3.0° front to back | it only refuses more |
| Q40 | **The sentence stays**: no flywheel above 40. M3's new rows (held off balance, let go late) are reported, not judged, and named a known gap where they pass 40. 60 within 1° is **not** written down as good | the proposal would have raised a limit to what the firmware does today. Even held at the balance point the worst of 300 reached 43 to 44, so that row is reported too |
| Q41 | **Open** until test U6 has shown the real floor. CT-11's 10 units a second stays what a robot build does. The law may be built and proven in simulation, switched off by default | the floor is robot data. U6 is a turning test and is *not* part of bench day 2 |
| Q42 | **No change**: three trial starts end a trial, also with no confirmed slot behind it (Q10) | the proposal relaxes a rule the owner had answered. What is at stake is a lost day, not safety, and the day's plan covers it (E6a, no port opened, cable laid free). PLAN-F1 task 7 falls away |
| Q43 | **Yes**: less than 0.4° in 0.5 s and less than 3 °/s over 0.1 s, else reason 21 | it only refuses more, and the numbers come from published recordings |
| Q44 | **Open** until 2.0.0 has been recorded standing. CT-10's limit of 2000 counts stays | what holding the place costs in rocking is robot data |
| Q45 | **The app keeps 60 at once**, the firmware keeps SF-3 as it is | the stricter of the two acts first |
| Q46 | **Claude Code runs the three build commands** (A2, A3, D1). The owner only gives the written flash approval on the day | given. They write under `firmware/`, so a **clean-room session** runs them, beside the bench session that leads the day; the bench session still changes nothing there |

Two things follow from Q46, and are in the [plan of the day](BENCH-DAY-2.md):

- D1 reads the two delay recordings, and a clean-room session cannot open the private folder. The bench session puts sanitised copies into the data pack first.
- Every write to the chip still needs the owner's yes on the day, with the checksum read first. Q46 changes who types, not who approves.

**Not decided**: Q37 (the review says keep 37.5; 37.5 is what is built).

## Second part: clean-room mode (2026-12-19)

A new conversation in clean-room mode. Nothing private was read, no robot, no flashing, no key. The order's steps, numbered on from step 1:

### Step 1, completed: Q39 to Q46 in QUESTIONS.md

The eight answers are in [`firmware/QUESTIONS.md`](../../../firmware/QUESTIONS.md) as the [ledger](../../development/LEDGER.md), section 4d, has them: Q39 and Q43 decided and to be built (they only refuse more), Q40, Q42 and Q45 decided
without a change, Q41 and Q44 open until there is robot data, Q46 decided (and changed again in step 3). D1 to D4 are about the app and stay in the ledger.

Before any change: host tests, replays and model tests ALL PASSED on this commit.

### Step 2, task 1: `sensor_delay.py` does not believe a delay under 2 ms

- **Under 2.0 ms: NO RESULT**, with the reason (the sensor's own filter is 2.8 ms late by its datasheet). `fill_and_build.py` takes 2 to 10 ms now, from the same two constants.
- **Directions.** Every push says which way its wheel counted and which way the body was kicked (the gyro axis and sign of its first motion); at the end once more for each wheel, and loudly if the same direction did not always kick the same way.
  The bench program announces each push with its direction pin on USB too; `directions()` reads both, so that task 2 can check what was typed against what was recorded.
- **Safe.** It says from which push on the answer stays the same, also with any single push left out: push 9 at best. Eight good ones stay a result, as before.
- **Tests** (`test_sensor_delay.py`): made-up recordings of 1 ms NO RESULT, 4 ms GOOD, 12 ms TOO LATE; the borders 1.99, 2.0, 10.0, 10.01; both signs of both wheels; a lost announcing line is not guessed; 1 ms on eleven supports is
  never believed. The accuracy over 66 bodies is as it was (0.38 ms at most).
- *Tried without gain*: reading the kick from the fit (its wheel term). On swinging supports the sign was not reliable; the first three ticks of motion are.

### Step 2, task 2: `fill_and_build.py` takes the reaction wheels' directions as read on the day

- `--wheel-a up down --wheel-b up down`: which way each wheel counted at direction 1 and at direction 0 (C7a, C8a). What the board file makes of it is worked out from `FLY_x_DIR_POSITIVE` and `FLY_x_ENCODER_SIGN`.
- It refuses with a sentence that names the wheel, the direction, what was seen and what the board file says, if **either** the typed words **or** one of the two recordings differ (the recordings name the direction pin of each push). It
  never turns anything round by itself.
- After the checksum it prints three lines about the trial: the first reset counts; no other port open; leave it lying and wait for "confirmed".
- **Tests** (`test_fill_and_build.py`): each wheel typed the other way round, both the same way, only the second recording the other way round, a board file with another value: refused each time, and the whole command answers NO GO.

### Step 2, task 3: M3 with the body held off balance and let go late

Reported, not judged (Q40). 60 robots a row (5000 to 5059, those of REVIEW-F1), every second one to the other side. Fastest reaction wheel of those that stood: middle / 19 of 20 / most. The belt; the older drive model gives the same within 4.

| Held off sideways | let go 0.3 s late | 0.5 s | 0.7 s | |
|---|---|---|---|---|
| 0° | 25 / 37 / 39 | 32 / 37 / 40 | 31 / 36 / 40 | 300 robots reached 43 to 44 (REVIEW-F1) |
| 0.3° | 34 / 45 / 48 | 34 / 43 / 45 | 34 / 42 / 50 | known gap |
| 0.5° | 38 / 48 / 52 | 38 / 46 / 50 | 36 / 46 / 52 | known gap |
| 1.0° | 45 / 57 / 63 | 45 / 54 / 63 | 43 / 53 / 63 | known gap |
| 1.5° | 50 / 64 / 71 | 49 / 62 / 70 | 50 / 61 / 72 | known gap |

Free start 1.25° off front to back: 17 / 51 / 66 °/s in the first half second with the belt, 16 / 26 / 30 on the older drive; the wheels stay under 20. So the jolt is the belt's slack (PLAN-F1, task 11).

None of these starts was stopped by a rule. The rows take 10 s; M3's own limits are unchanged and still judged. The acceptance report prints the rows with "known gap" where a wheel passes 40.

### Step 2, task 4: the bootloader's counting, tested as it is

New rows in H7 (`test_boot.c`, `test_single_image`), no change of the bootloader. The image of bench day 2, slot A on trial and nothing confirmed: the first reset counts, three starts, the fourth goes to update mode and stays there whatever
is tried; one watchdog reset after a start does the same; after a confirmation nothing counts any more; the button and the request are no start; an uploaded, never confirmed second slot is no way out; the count is in the journal before
the image starts. The answers are those of `review-f1/trial.c`. **Q42 keeps this rule**, and these rows fail if it changes.

### Step 3: one session on bench day (Q46 changed)

- **`fill_and_build.py` reads the measured values from a file** outside `firmware/`: `build/bench-day-2/values.toml`, a filled copy of [`bench-day-2-values.toml`](bench-day-2-values.toml). As the template stands it is refused. A value that is
  missing, of the wrong kind, named wrongly or given once is refused, then every range and every comparison as before; no limit changed.
- **It writes outside `firmware/`**: the image, its `.sha256`, the filled copy of `board_config.h` and everything it compiles go to `build/bench-day-2/`. It refuses an output folder inside `firmware/`, outside the repository, or one that git does
  not ignore. It deletes an older image and checksum before it judges, so a refused run leaves nothing that could be taken for a new one. `firmware/board/board_config.h` is no longer written: a clean-room session takes the five lines over
  after the day.
- `build_target.py --out` does the same for the bench programs (A2): the same bytes and checksums as before. A3 (host tests) moves to the clean-room session that names the commit; on the day only "nothing changed since, CI green" is looked at.
- **The proof** (`test_fill_and_build.py`, also in CI): the whole command runs in a process of its own, builds, and afterwards all 197 tracked files of `firmware/` have the same content and **no file at all** there is new, gone or
  touched, caches included.
- The image is the same to the byte whatever folder it is built in. The same test lets nobody confirm the very file: switched on, reset pin and own reset each start it, the fourth reset starts nothing (task 4 on the linked bootloader).
- **Not shown here**: that the bench mode's own guard lets these commands run. This session cannot look at how bench mode is set up. New line in [READINESS](BENCH-DAY-2-READINESS.md), part 3: try it once in a bench session before the day.
- Found on the way: the plan said `python`, and the PC's ordinary Python has no compiler package. The plan now names the project's own.

### Step 5, PLAN-F1 task 12: the let-down that follows the floor (off in every build)

- **Built as Q41 allows**: `FW_LETDOWN_MOST`, 0 by default, and then the law is not even compiled. Proof that nothing changed for the robot: `firmware_a.bin`, `firmware_b.bin` and `bootloader.bin` are the same **to the byte** as before. No setting or
  command can switch it on, and a build for the robot that asks for it stops with an error (tested).
- **The law**: between two bursts it adds up to 20 units a second to the built-in 10, growing while the body stands. The first slip (2 °/s) puts it back to 10, and it stays below 80 % of what slipped.
- **Why 3 of 240 turns ended more than 2° off** (asked first by the plan): not the let-down. Traced in two of them: the turn was done and the wheels had come to rest; then the heading hold fired a small burst, because the gyro's heading had drifted
  by its threshold meanwhile, and turned the true heading by 2°. The law as built does it as often (3 of 240, all on the floor with half the grip).
  With the law as it is now none of the 200 turns on the floors that M9 asks for ended more than 1.7° off.
- **One real weakness of the review's sketch is out**: it let the wheels down fast after the last burst too, where nobody waits for it. Now the last let-down is the built-in one.
- The slip threshold matters most. At 1.5 °/s noise alone makes it back off (60 to 83 s), at 1.0 it hardly gets going (100 to 112 s), at 2.0 it gains most.

| Full turn, 19 of 20, worst of left and right | As built | Following the floor |
|---|---|---|
| nominal floor, belt / older drive | 62 / 62 s | 52 / 53 s |
| twice the grip | 112 / 110 s | 59 / 58 s |
| fit of S13, twice the grip | 117 / 117 s | 51 / 52 s |
| fastest wheel over all of them | 57 | 51 |

- 999 other robots on each drive (Monte Carlo): 996 and 995 stand, with and without it. Within the script's time 996 and 995 finish their quarter turn instead of 982 and 979; the fastest wheel is 7 to 8 units slower in the middle.
- New test **M21**. M9 and M20 unchanged. `heading_hold.py` was not run with it: the law does nothing unless somebody turns. On a floor with **half** the grip it gains little, and single turns still end up to 3° off, as without it.
- **Still owed before it can go on the robot**: U6, the owner's yes, and a new CT-11.

### Step 5, PLAN-F1 task 6: no update begins while no key is built in

- Task 5 (a start that answers the wrong way) is **skipped**: its row waits for the owner's agreement to a new rule and reason code.
- In update mode `begin` is now refused (new code 10, "no key built in") before the slot is touched. Until now it erased the slot, and the image sent could never be activated. After bench day 2's writing, with slot A on trial and nothing
  confirmed, that would have been the only program on the chip.
- H7: without a key `begin`, `data`, `end`, `activate` and `abort`, for both slots, leave the whole flash as it was, also with only a trial on it; `hello` still answers and shows key id 0. The same on the linked bootloader on the emulated chip.
- The bootloader grows by 32 bytes. The app shows codes by number; a sentence for code 10 belongs to the app's next work.

### Step 5, PLAN-F1 task 8: a body that is still being moved is not started (Q43)

- Reason 21 now comes from 0.4° in the last 0.5 s or 3 °/s on average over the last 0.1 s, in either angle. Before: 1.5° in 0.5 s.
- **The recordings found a wrong reading of it.** Judged from the present angle, as the old check did, run 00 would have been **started**: it swung to and fro over 0.56° and was never more than 0.39° from where it ended. The proposal's figures are the
  largest angle less the smallest, so that is what counts now. It only refuses more.
- New test **R9**: 33 recorded starts through the whole firmware. Run 00 is refused, the 17 others since 2026-12-14 are taken.
- **To know for bench day 2:** of the 15 hand-held starts of the first day (2026-12-13) 14 would be refused, though most of them stood 20 s and more. The limit asks for hands as calm as on the later days: level, hold still for half a second, start.
  If it annoys, that is a new question for the owner, not a reason to go round it. The app's *Start by itself* already waits for 1 s of stillness.
- Simulated starts (clamped hands): none refused that was taken before (800 robots on each drive).
- The app's sentence for 21 still says "1.5° in half a second"; that is right for 1.x, and needs its own words for 2.x (app work).

### Step 5, PLAN-F1 task 9: the start window sideways is 2.0° (Q39)

- Reason 20 now from 2.0° sideways; front to back stays 3.0°. H1 at both thresholds.
- Simulated, 100 robots on each drive at every offset from the zeros (the true balance point lies up to 0.6° elsewhere), let go at once or 0.3, 0.5, 0.7 s late:

| Off the zeros | Let go at once | Let go late |
|---|---|---|
| sideways up to 1.0° | all stand | all stand |
| sideways 1.5° | all stand | 2 of 1200 stopped (tilt) |
| sideways 1.9° | all that start stand | **12 of 1188 stopped (tilt)** |
| sideways 2.3° | all refused | all refused |
| front to back 2.0 and 2.9° | all that start stand | all that start stand |

- **The plan asked for none, and it is 1 in 100 at the edge** when the hands open late. Before, at 2.5°, it was 21 of 289. A narrower window is the owner's question, not mine; hold it level and let go with the start.
- Every recorded start (R9) lies inside the new window.

### Step 5, PLAN-F1 tasks 10 and 11: looked into, nothing changed

- **11, the throw front to back at a free start, waits for bench day 2.** The suspect was the motor running into the end of the belt's slack. Letting it close the gap more slowly does not help (19 of 20: 51 °/s, then 46 and 45; and one robot
  in 184 falls that stood before). What makes the tail is the **sensor's delay**: 1.25° off, with no extra delay 24 °/s in 19 of 20, with 5 ms 31, with 10 ms 58. Asked are 25. So whether there is anything to repair is known when the
  delay has been measured (part C).
- **10, held and let go late**, is not a question of the delay (57, 57 and 61 at 1.0° off, for 0, 5 and 10 ms) but of how strongly a robot's wheels push its body (correlation -0.8): a weaker push needs more speed for the same lean. The two ways
  tried in the review gain nothing. What is left is to end such a start earlier, and that is a new stop rule: the owner's. It stays the known gap of Q40.

### Step 5, PLAN-F1 tasks 14 and 15: the list, and the start in the recording

- **15** was thought to be there already. The test showed it was **not**: the state frame comes once a second, a soft start lasts about half a second, so a recording mostly never said "starting". Now F2 is also sent 50 ms after every change
  of mode; one F1 is left out for it each time. (Sent at once, it took the place of the second step's telemetry, and every imported run would have begun 5 ms late: R8 found it.) Proven on the linked program (`test_rules.py`): the state frame says off, *starting*, running, off in a free start; off, *starting*, fault hold in a held one, reason 11, and never "running".
- **14**: the list S1 to S7 is in [BENCH-DAY-2](BENCH-DAY-2.md), part G, with the reading that proves each. S1 to S3 move nothing. **S8 (a damaged stop) cannot be done**: no tool may send such a frame, and none should without the owner's approval.
- **5, 13 and 21 are skipped**: their rows ask for the owner's agreement first.

### Step 5, PLAN-F1 task 18: what makes a robot rock

- **It is the sensor's delay**, as with the throw at the start (task 11). New script `rocking.py` gives both, by delay (belt model, 160 robots, two minutes each; middle / 19 of 20):

| Sensor later than in the recordings by | Rocking, first 10 s | Rocking, last 10 s | Throw at a start 1.25° off |
|---|---|---|---|
| 0 ms | 1.2 / 2.5 °/s | 1.2 / 2.1 °/s | 16 / 23 °/s |
| 5 ms | 1.5 / 9.9 | 1.9 / 6.0 | 20 / 31 |
| 10 ms | 6.0 / **28.3** | 4.3 / **27.7** | 31 / **56** |

- The review's one robot of 40 was one with 10 ms; its neighbours in that group do the same. They rock from the first second and stand. It more than doubles in 2 of 159 robots, so growth is rare in simulation.
- **For bench day 2:** if part C measures a long delay, expect rocking, and look at it in the first 3 s run before a longer one. If it measures a short one, there is nothing to repair here.
- Left in the plan: 16, 17, 19 and 20 wait for recordings or the measured delay; 5, 13 and 21 for the owner. **Step 5 ends here.**

### Step 4: verification, on the last commit that changed `firmware/` (`f97750c`)

Done once at the end, because step 5 changed the firmware after step 3. **This commit is the one to build on bench day 2.**

| Test | Result |
|---|---|
| `host_tests.py`: host programs, R1 to R9, 31 model tests; M9 to M11 and M21 over 20 seeds, M1 to M6, M9 to M12, M14 to M21 on both drive models | all passed |
| `test_target.py`: the linked programs on the emulated chip | 85 checks, 0 failed |
| `test_rules.py`, `test_power.py --cuts 20`, `fuzz.py`, `test_bench_day.py` | 25 faults, 20 cut updates, 6 fuzz jobs, 1 bench day: 0 failed |
| `budget.py`: longest control step | 1.45 ms of 2.0 |
| `test_fill_and_build.py`: the dry run of the day's build with made-up values | all passed; image 76,316 bytes, the same from two folders; nothing under `firmware/` touched; its output deleted (the values are not the robot's) |
| Monte Carlo, 999 robots on each drive | 996 and 995 stand, as before |
| `fault_campaign.py`, 1000 robots; `rare_robots.py`; `soak.py` 8 robots of 10 min; `test_sensor_delay.py`; `test_refit.py` | 0 wrong; 23 of 23; passed |
| toolkit: pytest, ruff | 616 passed, clean |

- **Bench programs rebuilt: the same checksums** as in [BENCH-GUIDE](../BENCH-GUIDE.md), part A. Nothing they contain has changed. The checksum of 2.0.0 itself exists only on the day, with the measured values in it.
- **Not run: the two-hour campaign** (`campaign.py`, 10,000 robots a set). Its last full run is from S12; S17 ran nine sets of 1000. What changed in the robot's program since is who may start, when a state frame is sent, and the bootloader's refusal;
  the control law is the same.
- Ticked in [READINESS](BENCH-DAY-2-READINESS.md): the whole of part 2.
