# S20 log: the app's "bench day" setting

Running log of session S20 (2026-12-19), newest entry last. Clean-room mode. No robot, no flashing, no release; nothing under `firmware/` changes.

## Step 1: the decisions (done)

The owner works alone on bench day 2, so nobody sits at Space. Decided by the Chief of Staff for the owner (CoS decisions, 2026-12-19), each also in the [ledger](../LEDGER.md), section 4d:

| # | CoS decision |
|---|---|
| 1 | **The app gets a "bench day" setting** (Settings, Experimental, off by default). While it is on the app stops a run by itself at a wheel above 40 later than 2 s after GO, at any wheel at 60, or at a lean over 5°. **It can only stop sooner, never later.** Space, B and the word "stop" still stop |
| 2 | **The day's limits**: standing only, no driving and no turning; runs of 3 s, then 10 s, then 30 s |
| 3 | **2.0.0 does not stay on the robot.** Firmware 1.0.0 goes back at the end of the day, whatever the runs were like. 2.0.0 may stay only on a later day, after its recordings are reviewed |
| 4 | **The flash approval is the user's own**, typed in the bench session on the day. Nothing written before that day is one, these lines included |

They settle three open lines of the [readiness list](../../firmware/history/BENCH-DAY-2-READINESS.md): the day's limits, whether 2.0.0 may stay, and the empty chair at Space. The fourth, the flash approval, stays open until the day.

## Step 2: the setting (done)

[Decision 48](../decisions.md) has the reasons. In short:

- `BenchDay` (Core, Safety) holds the three limits; `SafetyController` asks it in every run while the setting is on, after link, battery and garbled lines and before the two rules that always hold (60, or 100 while turning; 8°). Those are
  asked as before whenever it has no objection.
- **Shown**: "Bench day is on" with its limits in the card with Start, armed or not; the wheel dials and their legend show 60, then 40 as the limit in force. When it ends a run: a red alert and "The last run", both with the number and the limit.
- **Spoken**: "Bench day limit. A wheel above 40. The app ended the run. Keep clear." A test script waits until it was heard.
- **"stop" is listened for while armed.** Found on the way: the microphone was open during a test script or a countdown only, and the plan's first starts use neither, so the word would not have worked. With the setting on it is open from
  arming to disarming.
- **Found while preparing the proof**: status lines come every 200 ms, and a wheel can pass 60 from one line to the next. The rule that always holds would then have ended the run without a word. Now the bench day is asked first, at the same
  look: the run ends at the same moment, and the reason is said.

What it does not do: it acts with the next status line, so up to about 0.2 s late, and not without the link. The day's "standing only" and the run lengths are the plan's, not the setting's: it does not block a direction key or choose 3 s.

**Tests**: `BenchDayTests` (each stop at, below and above its number; 45 at 1.9 s and at 2.1 s; the robot's own button; while turning; 400 made-up runs with and without it, never later; every other end of a run unchanged; Space, B, STOP and the
word; shown, spoken, recorded), `BenchDayUiTests`, and Space and Esc through the real key handling against the simulated robot.

**Proof in the simulator** (demo mode of the real app, led by its own picture script, `--screenshots`, with throw-away settings; run length 10 s; three connections, so three recordings, each with `bench_day: true`). Times from the start frame:

| Run | Last reading | The app's reason | Run ended | Stop frame | Said (as recorded) |
|---|---|---|---|---|---|
| wheel late | 43 and -43 at 3.227 s | "the reaction wheels read 43 and -43, 3.2 s after GO; the limit is 40 from 2 s on" | 3.248 s | 3.268 s | "Bench day limit. A wheel above 40. The app ended the run. Keep clear." |
| wheel at once | 58, then 85 and -85 at 0.856 s | "the reaction wheels read 85 and -85; the limit is 60 at any time" | 0.876 s | 0.876 s | "Bench day limit. A wheel reached 60. The app ended the run. Keep clear." |
| lean | 6.2° | "it is 6.2° away from its zeros; the limit is 5°" | 1.673 s | 1.733 s | "Bench day limit. Leaning more than 5 degrees. The app ended the run. Keep clear." |

- In each the next status line showed it no longer balancing. Looked at: the pictures of the setting, of an armed run and of an ended one.
- **The second run shows what "at 60" means**: 58 in one line, 85 in the next, 0.2 s later. The app can only act on the lines it gets, so a fast wheel is well past 60 when the stop goes out.
- **No sound**: the script has a silent voice. The words are in the recordings as said; nobody has heard them. The spoken "stop" was tested with a made-up recogniser, not with a microphone.
- The recordings are not in the repository; the script makes them again (`BalanceControl.exe --screenshots <folder> --shot light-100`, about 5 minutes).
- **Do the tests notice a fault?** Seven faults were built into throw-away copies, one each: 60 not counting as 60, the 2 s left out, the age of a reading left out, 6° for 5°, switching while armed, no microphone while armed, the next
  instruction talking over the reason. Six were caught; the age of a reading was not. `A_reading_counts_for_the_moment_it_arrived` is there since, and catches it.

962 C# tests pass (910 before), 616 Python tests, ruff clean.

## Step 3: the plan of the day and the readiness list (done)

- [BENCH-DAY-2](../../firmware/history/BENCH-DAY-2.md): the decisions at the top; "Bench day" on (E3) and read beside Start before every Arm (F, F1, G2, G3); F8 is the app, no longer a hand over Space; a stop by it counts as a stop by a safety
  rule, so no further run that day; S7 has no link, so the setting cannot help there. Part H now ends with firmware 1.0.0 back and seen running; copying the recordings comes before it (H1a). It goes back after a NO GO or a day stopped half way too.
- [The readiness list](../../firmware/history/BENCH-DAY-2-READINESS.md): the limits, "2.0.0 does not stay" and the empty chair at Space are ticked. New and open: the setting seen on before every start, and the evening before with the
  loudspeaker on. The flash approval stays open: the user types it in the bench session on the day.
- [The GO list](../../firmware/history/BENCH-DAY-2-REVIEW-F1.md) says the same.
