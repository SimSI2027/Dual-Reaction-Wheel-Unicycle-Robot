# Contributing

Thank you for looking. Issues, protocol notes from other kits, fixes and better explanations are all welcome.

## Before you start

1. Read [docs/guides/safety.md](../docs/guides/safety.md). These pull requests are not accepted:
   - a transmit path outside `toolkit/src/stm32bc/transmit.py`, `toolkit/src/stm32bc/uni_transmit.py` or the app's `SafetyController`;
   - free-form bytes, fuzzing or value sweeps;
   - weaker limits, or settings frames added to a whitelist;
   - anything that toggles DTR/RTS outside the bootloader client, or that writes, erases or unprotects a chip.
2. For a larger change, open an issue first.
3. You need no robot: the Python tests use a fake serial port and fake Bluetooth, and the app has simulated robots
   (`.\Start-BalanceControl.ps1 -Demo`).

## Checks

All of these must pass; GitHub Actions runs them on every pull request.

```powershell
pip install -r toolkit/requirements-dev.txt
pip install -e toolkit
pytest toolkit
ruff check toolkit
cd app
dotnet build -c Release     # warnings are errors
dotnet test
```

## Code

- A change to frames or limits goes into `protocol/test-vectors.json` too, so that the Python and the C# side stay equal.
- Open serial ports only through `stm32bc.safety.ListenOnlyPort`.
- A new robot type is one device profile (`IDeviceProfile`), monitor only until its commands are verified on the
  hardware ([decisions](../docs/development/decisions.md) 2 and 14). Pages must not name a robot.
- A safety fix comes with a test that fails without it.

## Findings

Add observations to `docs/research/findings.md` or `docs/devices/unicycle/findings.md` with the date, the evidence and your
confidence. Say what you saw and what you concluded separately.

## Never commit

Vendor files, firmware, decompiled code, captures, user names, computer names, absolute paths or Bluetooth addresses.
By contributing you agree that your work is published under the [MIT licence](../LICENSE).
