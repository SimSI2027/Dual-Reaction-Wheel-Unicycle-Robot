# Bench day 3

> **Replaced by [BENCH-DAY-4](BENCH-DAY-4.md)** (F2, 2026-12-20): the delay is computed instead of measured, the bench program and the pushes are gone. Kept as the record of the day.

> **Done on 2026-12-20, up to step 2: NO GO.** The delay test gave no result five times; 2.0.0 was not written. Firmware 1.0.0 stood its three runs ([ledger, section 4i](../../development/LEDGER.md)).
> Before this plan is used again: (1) the delay measurement needs a clean-room session first; (2) step 5 needs **three** holds within 1° of each other, or the app does not arm: short ones, about 12 s, the plate pinched at the middle of its long edges; (3) the PC checks by gravity that the robot lies on its **side**, not on its back, before it pushes.

Replaces [BENCH-DAY-2](BENCH-DAY-2.md) and its readiness list (S21, 2026-12-20). Nothing is measured by hand any more. **Six steps at the robot, one after the other, and the sixth is the first start of 2.0.0.**

**Nothing here is approved by being written here.** The flash approval is typed by the user on the day. Besides, each of the three writes (bench program, 2.0.0, firmware 1.0.0 back) needs a typed yes of its own, after its checksum was read out.
The arming checklist is confirmed point by point before every start. The power switch is the only sure stop.

You = the user, alone at the robot. PC = the bench session (Claude Code). It says one step, waits for the answer, and then the next.

## The evening before

- [ ] **You**: say whether the PC may send the pushes of step 2 by itself. The project's rules (`.claude/CLAUDE.md`) do not list `push_runner.py` yet, and only you change them. Without it step 2 cannot run.
- [ ] **You**: batteries charged. Ready beside the mat: two **thick, soft** cushions, safety glasses, the game controller, the FORWARD mark on the robot, the checksums on paper (table below).
- [ ] **You**: the USB cable hangs **from above**, with slack, so that it pulls to no side, and its plug is secured: on bench day 2 it dropped out twelve times in two minutes, and while 2.0.0 is on trial each dropout is a reset. A better cable if there is one.
- [ ] **PC**: the commands of the day tried once against the simulator and the simulated chip: the write tool with `build/bench-day-3/` and today's images, the app with "Open firmware 2.x" and "Bench day" on, loudspeaker on.
- [ ] **PC**: `git diff --stat f97750c -- firmware/app firmware/core firmware/hal firmware/boot firmware/bench firmware/board firmware/link` is empty; CI is green.
- [ ] **PC**: `python firmware/scripts/build_target.py --bench --out build/bench-day-3` gives `bench_push.bin` with the sum below.

| File | SHA-256 |
|---|---|
| `bench_push.bin` | `261ae17576866f1a98cd3a16f9cf1085b59a62751466b6aa1e8fdcd7cb2f5a2d` |
| 2.0.0 for the whole chip, as it will come out of the build | `eb46b16afff57219a3766de765f41e4c633a321ab84e4dbf37e0a4b73c04977b` |
| firmware 1.0.0 | from the private notes |

## The block: six steps

| # | You do | Then the PC does, and you wait | Good when |
|---|---|---|---|
| **1** | Switch **off**. Lay the robot on its side on the two cushions, only the frame touching, all three wheels free. Plug USB in. Push the frame with one finger: it must **sway softly and not knock**. Say "lies" | Reads the chip, compares it with firmware 1.0.0. Reads you the bench program's checksum; you type your yes. Writes it, reads it back | both comparisons "the same" |
| **2** | Switch **on**. Hands off, one hand near the switch. Say "on" | `push_runner.py <Bluetooth port> <USB port> --record build/bench-day-3/delay.txt`: about 17 short pushes by itself, 3 to 4 minutes. Each wheel turns for 0.4 s and runs out | **GOOD**, between 2 and 10 ms |
| **3** | Switch **off**. Say "off" | `fill_and_build.py --delay build/bench-day-3/delay.txt` (2 min 20 s). Reads you the checksum; you compare it with the paper and type your yes. Writes 2.0.0, reads it back, leaves the loader, connects the app at once. **Do not touch robot or cable now**, for about a minute, until the app says **"Firmware confirmed"**. Disconnects, reads out, compares (`--started`) | "GO as far as the PC can tell"; the sum on the paper; confirmed; "the same" |
| **4** | Switch **on**. Hands off, watch all three wheels. Say "on" | Starts `stm32bc uni record <USB port>`, connects the app. Battery; the longest control step from the state frames | nothing moves; at least 24 V; step at most 2.0 ms |
| **5** | Glasses on. Lift it onto the mat, wheel on the floor, both hands on the plate, **away from the reaction wheels**. Hold it where it feels weightless for ten seconds. Lean it a little towards **FORWARD** and back | Reads the angles, notes the balance point, reads the list below aloud | sideways 2.5 to 3.6, front to back 0.3 to 1.3, and **front to back grows towards FORWARD** |
| **6** | Keep holding. Follow the voice: "left one ... forward a half ... good ... hold". On **"GO" open both hands and step back.** Let it fall if it falls, then the switch | The arming checklist, one yes for each point. Levels you to within half a degree of step 5. "Three, two, one, GO": **the first start, 3 s** | it stands until the run ends by itself |

**When something is not good:**

- Step 2 says **MORE CUSHION** (after four to eight pushes): switch off, another cushion under the frame, step 2 again with `--record build/bench-day-3/delay-2.txt`. That is the only step that may have to be repeated. No result three times: NO GO.
- Step 2 says **STOPPED**: switch off. It names the reason. A wheel that turned the wrong way, another wheel that turned, or a watchdog reset is NO GO. USB or Bluetooth gone: cable, then once more.
- **TOO LATE**, over 10 ms: NO GO.
- **Another checksum** than on the paper in step 3: do not write. Something differs from what was tested; find out what.
- "On trial" still there after two minutes: stop, switch nothing, see [the review](BENCH-DAY-2-REVIEW-F1.md), point 1. After three resets 2.0.0 must be written again, with a new yes.
- NO GO at any point: the last part, "firmware 1.0.0 back". With 1.0.0 only standing runs of up to 30 s.

### GO for step 6: every line, read aloud in step 5

- [ ] The delay test said GOOD and the build said GO, with the checksum on the paper. No limit and no number was changed for it.
- [ ] 2.0.0 was read back the same and has confirmed itself.
- [ ] Nothing moved today that should not have. No watchdog message.
- [ ] Switched on with 2.0.0: nothing moved. Longest step at most 2.0 ms. Battery at least 24 V.
- [ ] The angles of step 5 are in their ranges, and forward makes front to back grow.
- [ ] The cable hangs from above and pulls nowhere, or it is out and Bluetooth records alone.
- [ ] The app: recording on, supervised verification on, *Start by itself* off, run length 3 s, **"Bench day is on" beside Start**.
- [ ] Mat on a hard floor, two metres clear, nobody else in the room. You are rested. You know: open on "GO", step back, never grab it, stand clear of the reaction wheels.
- [ ] You say "go".

**Refused?** Nothing moved. 21 = not still enough, 20 = not upright (2° sideways, 3° front to back), 22 = a wheel still turns: level again. 11 = held too long: once more is fine, twice: stop. Any other: [04-safety](../../firmware-spec/04-safety.md).

## Standing

Each run: arming checklist, levelling, count, as in step 6. Lay it down in between. **The next run only if the last one was good.**

| Run | Length | Limits |
|---|---|---|
| 1 (step 6) | 3 s | "Bench day" |
| 2 | 10 s | "Bench day" |
| 3, 4, 5 | 30 s, three times | "Bench day" |

**Good**: ended by its time limit; reaction wheels at most 60 in the first 2 s and 40 after; lean at most 5°; soft start under 1 s; longest step at most 2.0 ms; the balance point the firmware found within half a degree of step 5.
The PC reads that from the recording after each run, before the next.

**One fall, or one stop by a limit: no further run today.** Look at the recording, then 1.0.0 back.

## Data runs

Only if all five standing runs were good. In this order, each only after a good one. Nothing is measured by hand: the recordings are the result.

| Run | What | Limits | In simulation, 300 robots on each of two drive models |
|---|---|---|---|
| 6 | Stand 30 s, touched by nothing | "Bench day" | 0 stopped |
| 7 | 5 s standing, **forward 0.8 s**, 6 s standing, **back 0.8 s**, 6 s standing | "Bench day" | 0 and 2 stopped (at 1.0 s: 0 and 10, too many) |
| | *Now "Bench day" **off** in Settings, robot lying, not armed. Say it aloud* | | |
| 8 | 4 s standing, **15° left**; next run **15° right** | the app's usual ones | 0 stopped; wheels 38 in the middle, 60 at worst |
| 9 | 4 s standing, **90° left**, run length 30 s | the app's usual ones | 0 stopped; wheels 54 in the middle, 63 at worst |
| 10 | 4 s standing, **90° right**, run length 30 s | the app's usual ones | the same |

- **Why "Bench day" goes off for the turns**: its limit of 40 is for standing; a turn needs the reaction wheels, and it would end 4 of 5 runs with a healthy robot. The usual limits stay: a wheel above 60, above 100 while it turns, a lean over 8°. So do the firmware's own.
- **Say "stop", or B on the controller, yourself**: at a lean you do not like, a wheel that howls, or more than half a metre from where it stood.
- After run 8: each turned 10° or more, and no wheel read above 60. Else no 90° today: the floor grips more than any that was simulated.
- A 90° turn may still be at 70° when its 30 s are over (1 in 20 robots). That is no fault; do not repeat it.
- The cable: it winds up by a quarter turn. If it could reach the robot, take USB out for runs 8 to 10 and record over Bluetooth alone.

## 1.0.0 against 2.0.0

Which stands better, and by how much? Only the same runs on the same day, on the same mat and without the cable can say it. The runs of 19 December cannot: the cable hung to one side in all four.

**After 2.0.0 has stood its three runs of 30 s (runs 3 to 5), and after firmware 1.0.0 is back on the robot** (the next part, steps 1 to 3):

- [ ] **You**: the USB cable **lifted overhead**, with slack, as in the runs of 2.0.0. If it was out then, it stays out now: both firmwares are recorded the same way.
- [ ] **PC**: "Bench day" on, run length 30 s, recording on, and `stm32bc uni record` again if the cable is in.
- [ ] **Three times 30 s with 1.0.0**, touched by nothing, each with the arming checklist, the levelling and the count. One fall or one stop by a limit: no further run, the comparison is made with what there is. *(2.0.0 stopped before its runs of 30 s: nothing to compare, leave this part out.)*
- [ ] A start that is refused or falls counts too: say nothing, change nothing, the recording has it.
- [ ] If the cable pulled or touched anything in a run: say so at once, with the run's number.
- [ ] **PC**: exports the recordings and compares:

```
python docs/research/data-pack/scripts/compare_firmware.py <exported session> [<another>] [--cable <run> ...] --out build/bench-day-3/comparison.md
```

It says for each firmware the wheels' peak, how much it rocks (both directions), how long it takes to settle, how far it drifts and how many starts worked, and the difference of each in %. A run named with `--cable` is marked and left out. "Apart: yes" = every run of one
is better than every run of the other; with three runs of each, anything else may be chance. Both firmwares work out their angles themselves, each in its own way, so a small difference in rocking proves little; the wheels and the way come from the same counters.

What to expect, from simulated robots and the 1.0.0 runs without a cable so far: 2.0.0 with much slower wheels (peak about 10 against 20 to 50) and wandering a little further from its place (about 15 mm against 5).

## Firmware 1.0.0 back, always last

1. **You**: switch off, USB in, robot lying. **PC**: ends `uni record`, copies the recordings and `build/bench-day-3/`.
2. **PC** reads you the checksum of firmware 1.0.0; **you** type your yes. It writes it, reads it out, compares with `--whole`: "the same".
3. **You**: switch on once. **PC**: version 1.0.0, four pages of settings. Then the three runs of [1.0.0 against 2.0.0](#100-against-200), if 2.0.0 stood its own. **You**: switch off, USB out. Now the day is over.
4. **PC**: ledger and log: 1.0.0 is on the robot. The recordings wait for review; 2.0.0 stays on the robot only on a later day.

## What bench day 2 asked for and this day does not

| Dropped | Why that is safe |
|---|---|
| Poses, marks on tyre and floor, five turns twice, the way twice, diameter, sensor height | read on bench day 2; good to a few percent where 30 % is enough and a factor of two for the height ([S21-LOG](S21-LOG.md), steps 1 and 2) |
| Second set of pushes; typing each push | 8 + 8 good pushes in one set, both halves must agree; `push_runner.py` (step 3) |
| Typing the wheels' directions | read from the recording, at both levels of both wheels |
| Five times off and on | once in step 4. `test_target.py` (`switched_on`) does the five on the emulated chip with the linked 2.0.0: from the first instruction on, through the bootloader, lying, with the app linked, nothing drives a motor. The wheels are watched at every later switching on |
| The robot's button while lying | pressed in each of those five: nothing moves. On the robot it is an extra, below |
| Three times upright for the balance point | once; the start itself checks the angles again and refuses beyond 2° and 3° |

**Extras, only if there is time and you want to, after the data runs and before 1.0.0 goes back**: the proofs S1 to S7 of [BENCH-DAY-2, part G](BENCH-DAY-2.md#g-looking-then-longer), each with its own yes and "Bench day" on again. None is needed for a start of this day. 2.0.0 needs them before it may stay on the robot.
