# Roadmap

The project is **at 0.6.2**. These are the three large pieces. The [improvement review](IMPROVEMENTS.md) ranks all open work
and puts the bike check (number 3 here) first.

## 1. Unicycle: driving test

Supervised runs: forward, back, turns and the four diagonals (never run yet), longer runs, carpet. Then decide which
movements can leave supervised verification. With the open firmware (section 2) the robot has driven forward and back for 1 s
and turned by 90° at a time, in one fixed test pattern, three times out of three on bench days 6 and 7 (2026-12-21). Not yet:
the diagonals, drives longer than about 1 s, a full turn in one go, carpet. A cut link was tried on the robot: the reworked
and the open firmware switched the motors off 3.0 s after the last frame; that is a backup, and the power switch stays the only sure stop.

## 2. Unicycle: open firmware

What is left of the jitter cannot be tuned away: the drive motor sticks at low power, and no gain
removes that. It needs a firmware change.

1. Back up the robot's own firmware (done, read twice) and its 17 saved settings (not readable yet), and prove that the backup can be
   restored (**done 2026-12-14**).
2. Rebuild a working firmware from source, and check it against the robot's behaviour: **done on the PC**, in private.
3. The rework (start checks, a command timeout, its own wheel limits, a parser that cannot lock up): **built and tested on the PC**,
   in private. The app has supported it since 0.6.0 ([decisions](decisions.md) 39).
4. On the robot: **written on 2026-12-14; balances**, and its stops work there: the stop key, a damaged frame, a cut link (3.0 s), its own speed stop
   ([findings](../devices/unicycle/findings.md)). Open: the stop on a frozen sensor, calibrating its sideways zero, turns (360° on the spot).

**Nothing in this repository writes firmware.** Every write since then was made on a bench day, over USB, with a tool kept outside the
repository, and each needed the owner's approval typed on that day. The app and the toolkit cannot write to a chip.

**The open firmware** (in `firmware/`; on the robot: 2.0.0 since 2026-12-20, 2.0.2 and 2.0.3 since 2026-12-21, 2.1.1 since 2026-12-23, 2.3.0 since 2026-12-24). What comes next, in order
([ledger](LEDGER.md), section 2):

1. **Flight 2** ([plan](../firmware/FLIGHT-2.md)): 2.4.0 written to the robot, then four runs that the app flies by itself: every turning and driving law several times, long drives,
   curves, and a roam with a wall. One typed sentence approves the day. [Flight 1](../firmware/history/FLIGHT-1-LOG.md) put 2.3.0 on the robot on 2026-12-24.
2. A clean-room session on the flight's data: flown against predicted law by law, the model fitted to both flights as a whole.
3. The rest of the bench and upright tests, a signing key and a sender for updates over Bluetooth, one approval at a time.

Later, not now (the owner, 2026-12-23, with the order F7): driving up and across a sloping board; outdoors with a laptop; firmware updates over Bluetooth, so
that USB is never needed; the OLED screen (and its LED as a help when holding the robot at its balance point: the CoS, 2026-12-23).

## 2a. The app, 0.7.0: the robot on the screen

The [work plan](../design/WORKPLAN.md): first what bench day 2 needs from the app, then the robot's picture on the Drive page and the screens round it
([brand](../design/BRAND.md), [design system](../design/DESIGN-SYSTEM.md), [screens](../design/SCREENS.md)). Before any release:
[the final review](FINAL-REVIEW-F1.md).

## 3. Bike: battery and charger

The reading drops from 4.2 to between 2.4 and 3.6 V per cell while the reaction wheel runs fast, and
one charger did not charge. Check the pack, its connector, the wiring and the charger before longer runs.

## Smaller open items

**Bike**

- 0.4.0 to 0.5.2 have not run on it. Its code path did not change, except that the app now lists all
  Bluetooth services when it connects: reconnect once to check.
- Closing the app while a stop is unconfirmed must show the blocking warning ([audit](history/audit-2026-12.md) H3).
  Passes in the simulator.
- Steering 3.00 has passed on its side, not on the floor. Left looks weaker than right: check the servo
  linkage.
- Switched on lying on one side it can shake: its angle sensor rests next to the -180/+180 jump. Switch
  it on upright, as the start guide does.

**App**

- Nobody has listened to it with Narrator. Every control has a name and takes the keyboard.
- The runaway and "Restart before the next try" cards alternate quickly while the bike is moved by hand.
- The unicycle's gauge shows the sideways lean only; front to back is a number.
- Gamepad support has never been tried with a real controller.

## Done

How it got here: [development log](development-log.md).
