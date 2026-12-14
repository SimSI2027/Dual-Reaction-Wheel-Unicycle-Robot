# Roadmap

The project is **paused at 0.5.1**. These are the three large pieces. The [improvement review](IMPROVEMENTS.md) ranks all open work
and puts the bike check (number 3 here) first.

## 1. Unicycle: driving test

Supervised runs with the app's calm settings: forward, back, spins and the four diagonals (never run
yet), longer runs, carpet. Then decide which movements can leave supervised verification. Still
untested: a Bluetooth drop during a run (the app's side of it was corrected in 0.5.1, in the simulator only).

## 2. Unicycle: open firmware

What is left of the jitter cannot be tuned away: the drive motor sticks at low power, and no gain
removes that. It needs a firmware change.

1. Back up the robot's own firmware and settings, and prove that the backup can be restored.
2. Rebuild a working firmware from source, and check it against the robot's behaviour.
3. Then the rework: compensation for the motor's dead zone, start checks, a command timeout and a
   parser that cannot lock up.

**Nothing in this repository writes firmware today**, and its safety rules forbid it. This step needs its
own written plan first.

## 3. Bike: battery and charger

The reading drops from 4.2 to between 2.4 and 3.6 V per cell while the reaction wheel runs fast, and
one charger did not charge. Check the pack, its connector, the wiring and the charger before longer runs.

## Smaller open items

**Bike**

- 0.4.0, 0.5.0 and 0.5.1 have not run on it. Its code path did not change, except that the app now lists all
  Bluetooth services when it connects: reconnect once to check.
- Closing the app while a stop is unconfirmed must show the blocking warning ([audit](audit-2026-12.md) H3).
  Passes in the simulator.
- Steering 3.00 has passed on its side, not on the floor. Left looks weaker than right: check the servo
  linkage.
- Switched on lying on one side it can shake: its angle sensor rests next to the -180/+180 jump. Switch
  it on upright, as the start guide does.

**App**

- Nobody has listened to it with Narrator. Every control has a name and takes the keyboard.
- In high contrast the filled and empty parts of the battery bar look the same; the text tells.
- "Connection lost" stays up after reconnecting has given up.
- The runaway and "Restart before the next try" cards alternate quickly while the bike is moved by hand.
- Disarmed, the arrow keys do nothing and nothing says why at that moment.
- The unicycle's gauge shows the sideways lean only; front to back is a number.
- Gamepad support has never been tried with a real controller.

## Done

How it got here: [development log](development-log.md).
