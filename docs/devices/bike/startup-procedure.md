# Start-up procedure (self-balancing bike)

Tested 2026-12-11. Why it works: [findings.md](../../research/findings.md#balance-start-up-experiments-2026-12-11).

## Start it upright, let go at once

1. **Switch off.** Bike on a flat, hard floor.
2. **Stand it up while it is off** and hold the frame lightly with your fingertips at the point
   where it feels weightless (straight up, or a hair to the left as seen from the saddle).
   Keep your hands away from the reaction wheel.
3. **Switch on and keep it still.** The OLED shows `MPU6050 init...`, then `VL5310` messages
   (about 3.5 s). The motors are off during this time.
4. **Let go the moment the normal screen appears** (the one with `voltage:`). Open your hands
   at once; do not wait to see whether it is steady. The bike balances from here, with the
   reaction wheel only twitching.

## If the reaction wheel runs at full speed

It cannot recover by itself, and the controller stays wound up until a restart.

1. Lay the bike on its side (the reaction wheel stops below 60° and above 120° of roll).
2. Switch off. A few seconds are enough; a long wait is not needed.
3. Start again from step 2 above.

## Why

- The balance controller works only while the bike is **free**. Held by hand (or stood up
  slowly, or stuck), the reaction wheel speeds up on its own and reaches full speed in about
  1 s. From full speed the controller cannot bring it back.
- Each full-speed run also fills a hidden wheel-speed integral that the firmware clears only at
  power-on, so a second try without a restart starts with a false lean of up to 2.7°.
- The control loop starts exactly when the normal OLED screen appears, so that is the moment to
  let go.

With the app's start guide and its "Release now" cue, 12 of 12 starts balanced on 2026-12-12
([findings.md](../../research/findings.md#balance-control-030-first-hardware-test-2026-12-12)).

Switched on lying down, the bike jerks once or twice: the firmware first assumes it is upright. That is
normal and harmless; keep the wheels and hands clear.

The Balance Control app shows a **Balance health** warning when the wheel runs at full speed,
when the controller is wound up, and when the board restarts.

## Not needed

- No waiting time after power-on: the firmware has no gyro or zero calibration, so moving the
  bike during start-up does no harm.
- No recalibration of the centre angle: the stored 88.0° is within 0.4° of where the bike
  actually balances (88.1-88.4°).

## Centre angle (button menu): only if ever needed

The stored centre is 88.0° and does not need changing (the bike balances at 88.1-88.4°, and the
controller trims up to ±2.7° by itself). If it ever does, the firmware's own menu sets it. This
writes the bike's flash; the project never triggers it.

1. Bike switched on, **lying on its side** (holding both buttons stops the motors, so a standing
   bike would fall).
2. Hold **S1 and S2 together** until `SET_UP` / `Entering...` appears, then release both.
3. Press **one** button to step the centre (`Cen_SET` on the OLED) by 0.1° about every 0.2 s:
   one button lowers it (minimum 70.0), the other raises it (maximum 110.0). Which is which is
   not known from the firmware (pins PB12/PB13); watch `Cen_SET` after the first press.
4. Press **both** together to save: `BParameters` / `Saving...` shows for about 2 s.
5. **Switch off and on**: the new centre is used only after a restart.

To undo, set `Cen_SET` back to 88.0 the same way.
