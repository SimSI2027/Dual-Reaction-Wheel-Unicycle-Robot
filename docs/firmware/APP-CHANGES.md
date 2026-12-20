# What the app needs for open firmware 2.x

Collected in S4 (2026-12-15) from the specification and the app's public source. **Nothing here is built**: app changes are ordinary
work on `main`, not clean-room work. The unchanged 1.x app can connect, read the version, start, stop and drive firmware 2.0.0.

| # | Change | Why | Needed for |
|---|---|---|---|
| 1 | Repeat a held direction every 0.4 s (today once a second after the first three) to any firmware that shows a version | 2.x lets a direction go 0.6 s after its last frame (PR-10), so a held key would stutter: 0.6 s on, 0.4 s off | the first drive |
| 2 | No automatic calibration (`C1`, and `C2` if the result is more than 0.3° from 3.5) from version 200 on | 2.x finds the balance point itself in every run; the app's fixed target would throw away good results, since the point moves between 2.5° and 3.6° | the first run |
| 3 | Say "reaction wheel", not "flywheel" | the agreed term | looks only |
| 4 | Turn by angle: command `10` and its taken or refused answer (flag 128) | a turn of 360° takes about a minute in simulation. That is longer than the app's run limit of 30 s: **a longer limit needs the owner's approval** | turns by angle |
| 5 | Read page 5 (command `60`) for the flags from 32 up | page 4 carries only flags 1 to 16, so that the 1.x app accepts it (PR-16) | showing warnings |
| 6 | An updater: command `50`, then the frames of [07-bootloader](../firmware-spec/07-bootloader.md) | updates over Bluetooth. It writes flash, so it needs its own plan, safety rules and approval | updates |
| 7 | A page "Drive belt": command `61` shows [page 6](../firmware-spec/02-protocol.md#page-6-the-drive-belt) (mark 6 in K, 0 in I and J). Two fields: **slack** (G, 0.1 counts, 0 to 200, built-in 85) and **largest change of the drive command** (H, PWM per tick, 250 to 1000, built-in 380). Changing one: motors off, a settings frame (`AA AF`) for page 6 with only that value, read back on the page. Save with command `30`, built-in values back with command `32` | tuning on the robot after the belt is tightened. Settings frames are outside today's whitelist: **sending them needs the owner's approval** | tuning the belt |
| 8 | The export of a 200 Hz recording of firmware 2.x: put a row where a step carried no telemetry | 2.x sends its state (once a second) and its events **instead of** that step's telemetry, also while it balances. Without a row for it the CSV file is 0.5 % too short in time. The [importer](../research/data-pack/prep/import_session.py) repeats the row before, and takes exports made either way as long as `usb.jsonl.gz` is in the folder | exact times |
| 9 | *(S18)* Reasons 20 and 21 in words of their own for 2.x: 20 = more than 2° from the zeros sideways or 3° front to back; 21 = moved by 0.4° or more in the last half second, or faster than 3 °/s *(F2, 2026-12-20: 1.5° and 7 °/s, and 11 also says "a reaction wheel reached 60 in the first 2 seconds"; done in F2)* | **done** 2026-12-19 (S19) | the first start |
| 10 | *(S18)* The updater's refusal code 10: "no key built in" | `begin` is refused until the owner's key is in the bootloader. Waits for the updater (6): the app has none | updates |

**Zeros (Q18): no change.** The recordings put the balance point between 2.5° and 3.6°, at most 0.9° from the built-in zeros, so the
limit of ±2° stays. The 1.x app accepts every zero that can occur; page 4 needs no clamping.
