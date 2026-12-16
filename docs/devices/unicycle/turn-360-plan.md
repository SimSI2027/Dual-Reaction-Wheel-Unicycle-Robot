# One attempt at a 360° turn on the spot (plan, 2026-12-14)

> **Not attempted.** The burst run before it (2026-12-14, [findings](findings.md)) turned 1° to 5° per burst: firmware 1.0.0 ends a turn itself
> once a reaction wheel reads 30, and the reaction wheels stood 13 to 20 apart. With 1.0.0 the attempt would not get far. The owner's approval was for one
> attempt; ask again before using it.

The owner approved **one** run of up to 90 s for one attempt at a full turn on the spot in short bursts (2026-12-14). Runs over
30 s otherwise stay forbidden. This page is the written plan the [safety rules](../../guides/safety.md) ask for.

## Why bursts

A held spin cannot turn the robot round: the floor holds the body, and both reaction wheels gain about 60 a second until a limit
ends the run ([findings](findings.md)). A short burst turns the body about 10°, then the reaction wheels slow down again while the
floor holds the body where it is (seen in stage 4, test 4c: common speed 22 -> 5 in 1.5 s, the body stayed turned). About 36
bursts make a full turn.

## Before

- App 0.6.1 or later (a turn ends when a reaction wheel has gained 30 since it began, or after 0.6 s), the reworked firmware 1.0.0 with its
  zero calibrated in this power cycle, reaction wheels standing near 0.
- At least one 30 s run with short left and right bursts first, with no reaction wheel above 60 and no stop by the firmware.
- Battery at least 24.0 V. Mat, glasses, 2 m clear, the owner at the switch. The arm checklist read to the owner and confirmed item
  by item.

## The run

- A private build of the app with one more run length, 90 s; used for this attempt only and not released.
- One direction only. A burst = the turn key held 0.5 s (the app lets go at 0.6 s or 30 gained), then 2.0 s released. 32 bursts at
  most, so the run ends by itself at 90 s at the latest.
- **Every limit stays**: the app stops at a reaction wheel above 60 standing or 100 while turning, at 8° of lean, at stale telemetry; the
  firmware stops at its own reaction wheel limits (72 for 0.5 s, 85 at once) and 3 s after the last frame. Space or Esc at any time.

## Stop at once (and do not try again in this session)

- A stop by the app or the firmware, a reaction wheel above 60 that does not come down within 2 s, the common reaction wheel speed growing from
  burst to burst, the robot drifting off the mat, or anything the owner does not like.

## After

Record: degrees turned (owner, and the yaw rate in the USB recording), bursts sent, reaction wheel peaks, the end reason. Whether a full
turn needs firmware 1.1 (turn to a target angle by the yaw gyro) goes into the session summary.
