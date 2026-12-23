# stm32bc

Discovery toolkit and safe Bluetooth controller of the Dual-Reaction-Wheel Unicycle Robot project: for the unicycle and for its second robot, a self-balancing bicycle. Rules before anything is sent to a robot:
[safety](../docs/guides/safety.md).

Python 3.11 or newer on Windows, no administrator rights needed. In the repository's folder:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r toolkit/requirements-dev.txt
pip install -e toolkit
stm32bc --help
```

| Command | What it does |
|---|---|
| `stm32bc ports`, `stm32bc bt-info` | List COM ports; check the Bluetooth adapter and scan |
| `stm32bc ble-inspect <address>` | List GATT services, read values, listen to notifications |
| `stm32bc baud-scan COM3`, `stm32bc log COM3` | Listen on a serial port, never write |
| `stm32bc diff a.json b.json`, `stm32bc report <file>` | Compare captures; write a report with masked addresses |
| `stm32bc monitor <address>` | Live view of the bike's telemetry (read only) |
| `stm32bc drive <address> [--floor]` | Keyboard controller for the bike: arrows drive and steer, Space stops, Esc quits |
| `stm32bc send <address> --family F --action A` | One whitelisted frame, followed by stop |
| `stm32bc dump <port>` | Read-only copy of the flash through the STM32 ROM bootloader |
| `stm32bc uni monitor <port or address>` | Live view of the unicycle (read only) |
| `stm32bc uni record <port>` | Record the unicycle's 200 steps a second over USB beside the app (listen only) |
| `stm32bc uni check`, `uni send`, `uni tune`, `uni drive` | Unicycle: prove the link, one safe frame, one gain in RAM, keyboard fallback (Space or Esc stops; letting go keeps it balancing) |

Every command has `--help`. `send` and `drive` can only use the frames in
[protocol/candidates.yaml](../protocol/candidates.yaml).

While one of the sending commands runs, it has the robot for itself: a second one, or the app on the same PC, is refused, and the other way
round. `uni send <address> stop` is never held up.

The commands work in any folder: the frame lists come from the repository that the package is installed from. Captures, reports and dumps
go to the folder that the environment variable `DRW_PRIVATE` names, else to `../../Private/DRW-Unicycle` seen from the repository if that
exists, else to `.local/` in the current folder.

Tests: `python -m pytest -q toolkit`. They need no robot and run on a virtual clock (`tests/conftest.py`), so they take seconds and do
not depend on the speed of the machine.
