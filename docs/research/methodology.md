# Methodology

How two undocumented robots were understood and driven without changing their firmware. The order
matters: each step was finished, and its limits written down, before the next one could send more.

## 1. Read before touching

1. Read each vendor app's manifest: package, version, permissions.
2. Identify the framework before reading code (App Inventor, uni-app, React Native, Flutter, Unity,
   native, packed).
3. Decompile with [jadx](https://github.com/skylot/jadx) into a folder that git ignores.
4. For App Inventor, all logic is in `Screen1`: resolve the constants, then read each button handler for
   what it sends and the timer handler for what it expects back.
5. If an app is packed beyond reasonable effort, record that and stop.

Only facts about the protocol are copied into this repository, never vendor code.

## 2. Listen

1. `stm32bc ports` and `stm32bc bt-info`, once with the robot off and once on: what appears is the robot.
2. `stm32bc baud-scan` on the USB port, `stm32bc ble-inspect` on Bluetooth. Nothing is written.
3. Labelled captures in known physical states (`side-idle`, `upright-held`, `side-again`), so that
   anything that follows orientation or motors stands out.
4. `stm32bc diff` finds the fields that change; `stm32bc report` writes it up.

## 3. Try known commands, from a whitelist

A closed list of frames with their sources, the stop frame first, telemetry live, one frame at a
time, every movement stopped within a second. No fuzzing and no value sweeps. On the bike all three
known families failed, which is a result too: it ended the guessing.

## 4. Read the firmware, never write it

1. `stm32bc dump` talks to the STM32 ROM bootloader and can only read: every outgoing byte is
   checked, and tests prove that no other command can reach the chip.
2. If the chip refuses (readout protection), stop. Removing the protection erases the firmware.
3. Read twice and compare. Confirm afterwards that the robot still boots and streams telemetry.
4. Ghidra, headless, with the two scripts in `docs/research/ghidra/`: set up the memory map and the interrupt
   vectors, then start from what is known. The Bluetooth receive interrupt leads to the buffer, the
   buffer to the parser, the parser to the variables, the variables to the motors.
5. Publish behaviour and addresses, never bytes, disassembly or decompiled code.

## 5. Verify on the robot

On its side with the wheels free first, upright later, on the floor last. Before each test one line on
what to watch, afterwards one question about what moved.

## 6. Record, reproduce, change one thing

1. Record at the control loop's own speed (200 Hz on the unicycle).
2. Feed the recorded angles and speeds through the firmware's formula. If the recorded motor command
   comes out, the formula and the gains are right.
3. Split the command into its terms: the one that carries the vibration is the one to change.
4. One gain per run, at most 20 % per step, RAM only, read back before the run.
5. Compare the same measures before and after. Write down what did not improve.

## Evidence grades

- **Verified**: observed directly on the robot, with a saved capture or the owner's report.
- **Vendor-claimed**: stated in vendor text, photos or apps; not checked.
- **Assumed**: inferred from how such boards are usually built.

Findings carry a confidence (high, medium, low). Vendor material may describe a different board
revision or a different product. Raw captures stay local, because they can contain the Bluetooth
addresses and names of nearby devices.
