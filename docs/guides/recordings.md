# Recordings of hands-on sessions

*New in 0.6.2. Tested in the simulator and against earlier raw captures; no session with a robot has been recorded by it yet (2026-12-16).*

The app records every session with a robot by itself, from connecting to disconnecting: all telemetry as it arrived, every command and
what became of it, the safety events, the steps of a [hands-on test](test-conductor.md), the words it heard, the firmware's version and
the settings. You do nothing for it.

- **On your PC only**: `%LOCALAPPDATA%\BalanceControl\recordings`, a few KB a minute, one packed file for each session. Nothing is sent
  anywhere. The app never deletes a recording of a real robot; of the simulated ones it keeps the last ten.
- Not even these files hold a Bluetooth address, a device name or a port. They do hold the time of day.
- The switch on the **Recordings** page turns it off.
- A recording can never hold up a stop: it listens, and a full disk only ends the recording.

## All 200 steps a second

Bluetooth carries about five readings a second. The unicycle's firmware sends every control step over USB; to record those too, start this
in a terminal before the test, with a cable long enough not to pull:

```powershell
.\.venv\Scripts\stm32bc.exe uni record COM3     # Ctrl+C ends it
```

It listens only and refuses a Bluetooth port. Its file lies beside the app's, and the export joins the two. **Only for the unicycle**:
USB stays unplugged from the bicycle while it runs. USB powers the board also with the switch off.

## Export

**Export…** on the Recordings page writes a copy for others into a folder you choose, in the form of the
[test-data pack](../research/data-pack/README.md): one CSV for each run, an index, and the sanitised recording. Left out are clock times (the
date stays), names of people and PCs, Bluetooth addresses, device names, ids, ports and paths. At the end the finished files are searched
once more; if anything is found, the export is deleted and says so. Read through it yourself before you publish it all the same: the notes are
free text.

## What happened

Each row of the list says how long its run lasted and what ended it, in the words the recording holds. **Two runs side by side** draws any two of them on one scale, counted from their starts.

## Play

**Play** shows a recording again in the simulator, at its own pace, on all pages. Nothing can be sent to it, not even a stop, and the app
refuses while a real robot is connected. The time line shows both leans, the reaction wheels against each other and every start and stop; drag its handle to another moment, or pick one run. While it is held, the other pages say that the readings stopped.

**On the Robot page** shows it there without the simulator: the robot leans as it leant, each of its three wheels turns as fast as it did, and the charts beside it show the same moment. It takes this app's recordings, the toolkit's, the 200 Hz recordings
made over USB, and a run exported as `.csv` or `.csv.gz`. Play, hold, 5 s back or ahead, click or drag in the charts, one run or the whole recording, at real, half, a tenth or twice the speed. **Play the 120 s run** is always there: the real robot
on 20 December 2026. The page then says "Recorded, not live"; beside a real robot there is no replay, and it ends when one is connected.

The format: [protocol/recording-format.md](../../protocol/recording-format.md).
