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
