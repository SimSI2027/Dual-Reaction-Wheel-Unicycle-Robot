# Clean-room rules for the implementing session

The open firmware must be our own work, provably. These rules are for the session that writes it (S2) and every later session that
changes it. Read them before anything else, and follow them even when breaking one would be quicker.

## Where to work

Until 2026-12-17 (sessions S2 to S13) the firmware was written in a clone of its own, which never held anything private. Since then there is
one project folder, and the private and vendor material is outside it, in the owner's private folder. Two modes keep them apart:

```powershell
claude          # clean-room mode, the default: the only one that may change firmware/
.\bench.ps1     # bench mode: app and bench work, may read the private folder, never changes firmware/
```

1. Firmware work is done in **clean-room mode** only. The session says so at its start; if it does not, stop.
2. Always a **new conversation**. Never continue or resume one that analysed the robot's programs or ran in bench mode, and carry no notes or
   memories over from them (the mode switches Claude's own memory off).
3. `git status --ignored` may show build output (`.local/`, `.venv/`, `build/`, `firmware/build/`, caches) and, until the owner deletes it, `.local-moved/`,
   the old copy of the private material. Neither is ever opened.

### What the guard does, and what it does not

- `.claude/settings.json` (in git, loaded by every ordinary session): the file tools refuse everything outside the project folder, and the private folder, local folders, vendor
  folders and other sessions' transcripts wherever they are. In Claude Code a "deny" from any settings file beats every "allow", so nothing a session adds can lift it.
- `.claude/cleanroom_guard.py` runs before every tool call and looks at shell commands too: their paths, and recursive searches from a folder above the
  private material. If it fails, the call is blocked. It needs `python` on the path.
- `bench.ps1` starts Claude Code without that settings file, with the safety rules of `.claude/CLAUDE.md` in the system prompt and with edits to `firmware/` refused.
- `toolkit/tests/test_cleanroom_guard.py` fails, here and in CI, when a rule is missing or changed.
- **The limit**: it stops mistakes, not intent. A program that puts the path together itself could still open a file; Claude Code's operating-system sandbox, which would prevent that,
  does not run on Windows itself. So the rules below still hold by themselves, and a block is never worked round.

## What you may read

- `docs/firmware-spec/` (this specification) and `docs/research/data-pack/` (recordings, plant model, scripts).
- The other public documents of this repository, for context. Some of them name functions or files of the robot's original program;
  **never copy such a name** into code, comments, tests or commit messages.
- Public datasheets and reference manuals of the parts, from their makers' sites (list in [01-hardware.md](01-hardware.md#datasheets)).
- General textbooks and papers on control, sensor fusion, CRCs, signatures and bootloaders.
- Libraries under licences compatible with MIT: the Arm CMSIS core headers and ST's device header for the STM32F103 (Apache-2.0 or
  BSD-3-Clause), and a small public-domain or BSD/MIT-licensed SHA-256 and Ed25519 implementation for the bootloader. Record each one
  with its licence in `firmware/THIRD-PARTY.md`.

## What you must never read or use

- The private folder, and anything under `.local/` or `.local-moved/`, in any copy of the repository, on any machine.
- The robot's original program in any form: its source, its binary, a dump of the chip, a disassembly or decompilation, and anything
  derived from them, including the project's private reworked firmware 1.0.0 and its tests, tools and reports.
- The vendor's documents, schematics, apps, manuals and example code, and copies of them found on the web.
- ST's Standard Peripheral Library and HAL (the original program was built on one of them; using register-level code keeps any
  resemblance out of question). The MPU6050's DMP firmware image (its licence does not allow it here): the open firmware computes its
  own attitude from the raw sensor data.
- The web, searched for this robot's firmware or source.

If a rule seems to block necessary work, stop and ask the owner; do not look "just once".

## How to work

1. Write the tests from [08-acceptance.md](08-acceptance.md) first, then the code.
2. Where this specification is unclear, incomplete or wrong, **do not fill the gap from memory of any program**. Write the question
   into `firmware/QUESTIONS.md` and pick the most conservative reading. Answers come back as a change to this specification, made by a
   session that may read the analysis material, and reviewed before it is merged.
3. Keep `firmware/PROVENANCE.md`: for each module, what it was written from (spec sections, datasheet chapters, textbooks, libraries).
4. Every source file starts with the MIT licence line and `SPDX-License-Identifier: MIT`.
5. Name things after what they do in this specification, in your own words.

## What the session must not do

- Connect to, send to, flash or power any robot or board. S2 and S3 are software only. Running code on a robot is S4, and only with the
  owner's explicit approval for each step, under `docs/guides/safety.md`.
- Push to `origin` unless the owner asks. Git identity: the repository's local one (`ED`, the project's GitHub no-reply address); no
  co-author lines unless the owner says otherwise.

## Before every commit

Scan the change for: names that appear in the robot's original program as quoted in the public documents (function and file names in
backticks in `docs/devices/unicycle/protocol.md` and `findings.md`), addresses of real devices (MAC addresses, serial ports), user
names, machine names and absolute paths. None may appear.
