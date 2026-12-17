# Security and safety

## Reporting

Please report privately, with **Security > Report a vulnerability** in this repository:

- any way to make the app or the tools transmit something outside their whitelists, or without the checks in
  [docs/guides/safety.md](../docs/guides/safety.md);
- any case where a stop is owed and not sent, or where the app claims a stop that did not happen;
- a way to write to a chip, or to toggle DTR/RTS outside the bootloader client;
- a leak of personal data, such as Bluetooth addresses or names in a report, log or export.

Problems that are not sensitive can go into a normal issue. This is a hobby project: there is no guaranteed response
time. **If a robot misbehaves, switch it off first**, then write.

## Supported versions

Only the latest release.

## Scope and limits

- The tools are for hardware you own.
- Neither robot's Bluetooth link is protected: anyone nearby can connect to it and send commands. That is how the robots
  are built, and this project cannot change it. Switch them off when you are not using them.
- Neither robot's firmware stops by itself when the link drops. That is a known limit, not a vulnerability.
- The released exe is not signed. Check it against `SHA256SUMS.txt` on the release page. From 0.5.2 on, GitHub also
  records which workflow run built it: `gh attestation verify BalanceControl.exe --repo SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot`.

## Your data

- Nothing is sent to any server. The app keeps its settings in `%APPDATA%\BalanceControl`, its logs (14 days), run files
  (90 days) and a note of a stop that was never confirmed in `%LOCALAPPDATA%\BalanceControl`, and the CSV files you export
  or record in `Documents\Balance Control`. The settings and that note hold no Bluetooth address.
- Captures and scan results can contain Bluetooth addresses and the names of nearby devices. The toolkit writes them outside the
  repository or to `.local/`, which git ignores. `stm32bc report` masks addresses and leaves out device names, but read a report before you share it.
- Raw `.bin`, `.log` and `.json` captures are **not** cleaned.
