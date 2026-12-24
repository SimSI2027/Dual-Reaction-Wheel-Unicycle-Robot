# Flight 1: log

2026-12-24, morning: [its plan](../FLIGHT-1.md). Bench mode, the owner alone at the robot, one typed sentence for the day. Written afterwards from the recordings, because the session was closed before it saved its work.
The day's record, with times and the owner's words, is in the owner's private folder. Figures only; what they mean is for the next clean-room session. Nothing under `firmware/` is changed.

**The outcome: 2.3.0 is on the robot and stays. 13 starts, 9 taken, 4 refused; 7.2 minutes on its wheels; none of the 9 fell by itself. One whole turns pattern, and all four driving laws once forward and once back.
The link stalled seven times, four of them in a run. The app now writes without response. The battery ended the day: curves, roam and fast roam were not flown.**

## What was done, against the plan

| Step | |
|---|---|
| 1 Write | **2.3.0 written** over 2.1.1: all bytes read back the same, 102 s, SHA-256 `89a607164687ebc41ab2cde475f906e16de280b8a31ba37e677a741a896404ad`. "The firmware has confirmed itself" in the same connection; each later connection read 2.3.0, no longer on trial. The way back is 2.1.1. The write tool is locked again |
| 2 Link and Space | done: every Space sent stop at once; after 10 s without Bluetooth the link came back by itself, settings read after 7 s |
| 3 Careless starts | 7 tried, 3 stood |
| 4 Turns | 3 runs broken off by the link, then one whole (123 s) |
| 5 Drives | the straight half whole; broken off by the link in the leg-and-round part (step 26 of 53) |
| 6 to 8 Curves, roam, roam fast | **not flown** |

## Every start

Lean: degrees from the robot's zeros, sideways / front to back, when the start frame was sent. Moved: how far the lean travelled in the half second before it. "Upright" is within 10° of both zeros. When the hands really let go is not recorded; "let go" is said when a wheel turns.

| Start | Began by | Upright to start, s | Lean | Moved in 0.5 s | First wheel after, s | Taken? | Fastest wheel in the run | Then |
|---|---|---|---|---|---|---|---|---|
| 1 | the app by itself | 1.1 | 2.1 / -3.6 | 4.8 / 1.1 | 0.16 | yes | 50 | stood 20.4 s, Space |
| 2 | the app by itself | 0.3 | 0.4 / 2.3 | 3.9 / **23.8** | | **refused** | 0 | |
| 3 | the app by itself | 0.3 | 3.3 / -1.6 | 3.9 / **12.1** | | **refused** | 0 | |
| 4 | the app by itself | 0.2 | -0.4 / 1.7 | 4.5 / **23.2** | | **refused** | 0 | |
| 5 | the app by itself | 0.5 | 0.6 / -3.4 | 1.1 / 6.9 | 0.31 | yes | 20 | stood 2.5 s, Space pressed by accident |
| 6 | the app by itself | 1.5 | -2.5 / 1.4 | **7.1** / 3.8 | | **refused** | 0 | |
| 7 | Enter, held still | 5.6 | 0.9 / -1.9 | 0.6 / 0.4 | 0.15 | yes | 54 | stood 24.5 s, Space |
| Turns 1 | Enter, held still | 2.7 | 1.0 / -1.3 | 0.7 / 0.8 | 0.15 | yes | 84 | stood until the link stalled, 90 s |
| Turns 2 | Enter, held still | 2.2 | 1.6 / -1.8 | 0.8 / 1.1 | 0.15 | yes | 51 | stood until the link stalled, 23 s |
| Turns 3 | Enter, held still | 7.7 | -0.7 / 0.3 | 2.5 / 1.7 | 0.20 | yes | 49 | stood until the link stalled, 15 s |
| Turns 4 | Enter, held still | 2.5 | 1.3 / -1.5 | 0.6 / 0.8 | 0.16 | yes | 80 | **whole pattern**, 123 s |
| Drives 1 | Enter, held still | 2.6 | -1.0 / -1.1 | 0.5 / 0.2 | 0.29 | yes | 71 | stood until the link stalled, 127 s |
| 8 | Enter, held still | 1.4 | 1.3 / -1.5 | 0.6 / 1.4 | 0.17 | yes | 46 | stopped after 0.7 s: battery 22.78 V |

- **All four refusals have one reason**, 21: "still moving, 1.5° or more in the last half second, or faster than 7° a second". The app's start by itself sends the frame two status lines after the robot enters the window, while it is still being raised.
- "Enter, held still" is the day's mend: start by itself off, and the leading script presses Enter once the lean shown is under 3.0° and has stayed within 0.7° for 0.7 s. **7 of 7 were taken**, against 2 of 6 before. It lives in the script, not in the app.

## Turns and drives, flown against predicted

The whole page: [flight-1-report](../../research/data-pack/results/flight-1-report.md) (`flight_report.py` over the day). Middle values.

| Turning law | Arrived within 5° | Seconds, quarter turn | The wrong way first, deg | Beyond, deg | Sweeps | Fastest wheel |
|---|---|---|---|---|---|---|
| 0 wound up | 16 of 18 | 3.3 (4.6) | 5.9 (5.6) | 6.1 (11.7) | 2.1 (2.3) | 65 (76) |
| 1 at once | 14 of 14 | 2.7 (3.4) | 0.0 (0.2) | 9.8 (14.5) | 2.0 (2.4) | 79 (83) |
| 2 rolling | 7 of 8 | 4.6 (4.3) | 0.4 (0.3) | 11.6 (13.5) | 2.2 (2.4) | 84 (93) |
| **3 kept** | 6 of 6 | **1.2** (0.9) | 0.0 (0.2) | **1.3** (1.9) | **1.0** (1.3) | 62 (83) |

| Driving law, 8 s | Metres | Top speed, m/s | Heading moved, deg | Ended by |
|---|---|---|---|---|
| 0 walk | 0.9 (0.8) | 0.12 (0.12) | 6.0 (7.3) | the stick |
| 1 stride | 1.6 (1.4) | 0.25 (0.22) | 2.2 (5.7) | the stick |
| 2 run that holds its line | 2.2 (1.8) | 0.31 (0.29) | 2.5 (12.4) | the stick |
| 3 run that keeps its speed | 2.2 (2.1) | 0.31 (0.30) | **2.7 (79.4)** | the stick |

- In brackets: predicted. Law 3 of the turns comes out first, as predicted. **The arc of 80° did not come**: every driving law drove straight.
- **Few numbers**: one forward and one back for each driving law (the stride one more), six turns for law 3. A turn the link broke off counts as "not arrived".
- **The page's column "Ended by" is not to be trusted**: the robot goes on telling the last reason of its own, also after a stop that was asked for. The table of starts above has the real ends.

## What cost the owner time

1. **The link, about half an hour.** Seven stalls: a write gets no answer, the app disarms and closes the link, and is connected again half a minute later. Four ended a run (turns 1 to 3, drives 1), three came while the robot lay
   (armed, while a black box was fetched, in a link test). Two rounds of finding out, about ten minutes each.
2. **Four refused starts**, and the script's guide, which took a refused start for a run still on. A quarter of an hour until the first clean start.
3. **Arming and holding at once**: the owner had to press Enter and raise the robot. From start 5 on the script armed, on the points the owner had confirmed.
4. **The day's sentence typed four times**: the app forgets it when it is closed, and it was closed four times for mends and tests.
5. **One Space by accident** (start 5), and once the window lost the focus because the owner typed to the session.
6. **Black boxes**: of 13 only 4 came whole (starts 6, 7 and 8, turns 4). Those of starts 1 to 4 broke off after 3 s each time, start 5's and the four broken runs' were lost with the link. **There is none of the drives.** A whole one takes 24 to 65 s of waiting.
7. **The battery**: 25.1 V in the morning, 23.6 V lying before the last start, and 22.78 V under its load, below the app's 23.0 V. No second battery was ready. That ended the day.

## The link: what was found and changed

| | Fast data, a second | Writes | Result |
|---|---|---|---|
| Turns 1 to 3 | 50 | with response | stalled after 90, 23 and 15 s |
| Link test A, lying, armed | 50 | with response | stalled after 42 s |
| Link test B, lying, armed | 25 | with response | none in 180 s |
| Turns 4; drives 1 | 25 | with response | none in 123 s; stalled after 127 s |
| **Link test C, lying, armed** | 50 | **without response** | **none in 180 s**, 191 writes, the slowest 8 ms |

- **The app writes to the unicycle without response** (the owner's yes, that day). In six of the seven stalls the robot's data went on arriving and only the answers stopped (in the first, both stopped). Bluetooth then holds back every later write, a stop included. The bike is written to with response as before.
  A stop still goes before everything else, and its frames are the same. The stop of start 8 went out this way and arrived.
- **What that costs**: the Bluetooth stack no longer says whether the module got a frame. For the unicycle "the stop was acknowledged" now means "handed to Bluetooth"; whether it stopped is read from its telemetry, as before.
- **A flight pattern asks for 50 a second only if the owner's setting does.** 25 makes the stall rarer, not gone: the drives' stall came at 25, and so did one while the robot lay armed.
- **While a black box arrives the app sends the released stick every 2 s**: the firmware ends a fetch 3 s after the last frame it got. Since then every box that was not cut off by the link came whole.
- **Not proven yet**: the new way of writing in a long run. It has flown for 0.7 s.
- **2.3.0's own link-loss stop worked four times**, motors off about 1.2 s after the last answered frame. The app's text still says "no command arrived for 3 seconds": that was 2.1.1.

App: 1,270 C# tests pass (the setting, the black box's frames and the stop before them have tests of their own).

## The data

`incoming/2026-12-24-a` to `-g`: 13 runs, 25 or 50 rows a second, no cable; the black boxes are the `bb` lines of each `recording.jsonl.gz`. The importer finds nothing wrong. Like every session with fast data they stay in `incoming/`.

| Session | Runs | Black boxes |
|---|---|---|
| -a | starts 1 to 4 | parts only |
| -b | start 5 | part |
| -c | starts 6 and 7, turns 1 | starts 6 and 7 whole; none of turns 1 |
| -d, -e | turns 2, turns 3 | none |
| -f | turns 4, drives 1 | turns 4 whole; none of the drives |
| -g | start 8 | whole |

The three link tests hold no run and are not in the pack.
