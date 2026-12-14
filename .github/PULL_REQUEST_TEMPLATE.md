## What and why

<!-- One or two sentences. Link the issue if there is one. -->

## Checks

- [ ] `pytest toolkit` and `ruff check toolkit` pass
- [ ] `dotnet build -c Release` has no warnings and `dotnet test` passes (in `app/`)
- [ ] No new transmit path, no weaker limit, no settings frames in a whitelist ([docs/guides/safety.md](../docs/guides/safety.md))
- [ ] No vendor files, firmware, captures, names, absolute paths or Bluetooth addresses
- [ ] CHANGELOG updated, if users will notice

## Tested on

<!-- Simulator, or which robot. Say what you saw. -->
