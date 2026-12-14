# Live test plan: Balance Control on the bike

How to take a build of the app to the real bike in small steps: on its side first (Bench), then on the
floor. Each step has a pass rule; any fail means **stop, switch the bike off, and log it** in
[findings.md](../../research/findings.md).

**State:** 0.2.0 passed steps 1 to 4 on 2026-12-11 after four fixes
([results](../../research/findings.md#balance-control-020-first-live-test-2026-12-11)). 0.3.0 passed most of step 6 on 2026-12-12
([results](../../research/findings.md#balance-control-030-first-hardware-test-2026-12-12)). Later versions have not run on the bike.

What to have ready: the bike charged, USB **unplugged**, the bike's power switch within reach,
`stm32bc` working as a fallback, and the app from `.local\publish\BalanceControl.exe`.

## Step 1: preflight (no bike)

1. Run `BalanceControl.exe --demo`. Find the bike, arm Bench, drive with the arrow keys,
   release, press Space.
2. In the Simulator page, try Drop the link, Stop telemetry, Low battery and Change a PID value
   while armed.

**Pass:** every fault shows a banner and the Drive state goes to Disarmed. The Event log
shows a stop frame (`f:0.00s:0.00`) before each disarm; for the dropped link, the stop is
the first frame after reconnecting.

## Step 2: receive only (bike on its side, switched on)

Watch: nothing moves. The app does not send anything while disarmed.

1. Start the app without `--demo` (Settings > Demo mode off). Press **Find robots**.
2. Check the Dashboard: name starts with `@`, telemetry about 25 Hz, roll matches lying on its
   side, battery shown, balance settings read `375.0 0.000 -2.20 65.00 0.050 0.000`.
3. Switch the bike off, wait 5 s, switch it on again.

**Pass:** connects within 10 s; values match `stm32bc monitor`; the message "Same as the
values recorded on 11 Dec 2026" appears; the Event log has **no TX lines**; after the power
cycle the app shows Reconnecting, then Connected, and is still disarmed.
**Fail:** any TX line while disarmed, wrong PID values, or roll/battery that disagree with
`stm32bc monitor`.

## Step 3: Bench (on its side, wheels free)

Watch: the rear wheel and the front wheel; hand on the switch.

1. Drive page > **Arm…** > Bench. Tick the three points, press Arm.
2. Hold Up for 2 s, release. Then Down, Left, Right, and Up+Left together.
3. Hold Up, then press Space while holding.
4. Hold Up, then click another window (focus loss).
5. Arm again, hold Up, then go to the Dashboard page.
6. Arm again, hold Up, switch the bike off (link drop), switch on again.

**Pass:**
- Each direction turns the expected wheel the expected way (+speed forward, +steer left);
  releasing stops the rear wheel within 0.5 s.
- Space, Esc, STOP and leaving Drive each stop the wheel and show Disarmed. Focus loss stops
  the wheel and stays armed until every key is seen released again (decision 5).
- After the link drop, the app reconnects disarmed and its first frame is a stop.
- Event log: frames at least 50 ms apart, about every 200 ms while held, and each movement
  ends with `f:0.00s:0.00`.
- PID values unchanged afterwards.

**Fail:** a wheel keeps turning after release, STOP or Space; any frame other than the
listed shapes; a PID change. Switch off at once.

## Step 4: Floor (balancing), only after the owner agrees

Watch: the whole bike; stand clear of the reaction wheel; hand ready for the switch.

1. Stand the bike up and let it balance. Drive page > Arm > Floor (the readiness pill must
   say Ready).
2. Short forward pulses (under 1 s), then back, then a left and a right turn at walking
   pace, in a clear area of at least 3 m.
3. Tip the bike gently past the lean limit (or let it lean on a hand).

**Pass:** it drives and steers as with `stm32bc drive --floor`; release stops it; leaning out
of the upright band sends stop and pauses (still armed); lying down disarms.
**Fail:** any movement that does not stop on release or STOP. Switch off.

## Step 5: wrap up

- Export the Event log (CSV) and the app log (`%LOCALAPPDATA%\BalanceControl\logs`).
- Add a dated entry to `docs/research/findings.md` with the results and the log names.
- Note anything that felt slow, unclear or surprising.

## Step 6: what 0.3.0 must show on the bike

**Run on 2026-12-12** ([results](../../research/findings.md#balance-control-030-first-hardware-test-2026-12-12)). 6a and 6b
passed after four fixes, and 6c M2 passed. Still owed, on the bike's side with a wheel turning when the power goes
off: **6c H3** (blocking message on close). Also open: steering 3.00 on the floor, the checklist cleared on a link drop, the cue against the OLED by eye (film it), and all of 6d.

Everything new in 0.3.0 was built and tested against the simulator. Before relying on it:
run steps 1 to 3 once more as a regression (the safety core changed, always towards
stricter), then the checks below. One at a time; any fail means stop, switch off, log it.

### 6a. Release cue (receive only; the app sends nothing)

Watch: the app's guide and the bike's OLED together; hands on the frame, away from the wheel.

1. Bike on its side, switched on, connected. Dashboard > Start guide.
2. Follow it: switch off; hold upright at the balance point and switch on; keep still.
3. Let go on "Release now" (screen and tone).

**Pass, each of these:**

- The app reconnects **before** the OLED shows its normal screen (step 3 "Keep still" appears
  while the start-up messages still show). This is the main unknown: the simulator assumes
  Bluetooth answers about 1 s after power-on and telemetry starts at about 3.5 s; the app
  retries every 0.5 s during the guide. If the link comes back late the guide says "Missed"
  and gives no cue (safe, but then the cue is of no use and the retry timing needs work).
- "Release now" appears at the same moment as the normal OLED screen, not noticeably later.
- Letting go on the cue: the bike balances and the guide says so after about 3 s.
- Repeat five times. Note for each: cue or "Missed", balanced or not.
- Once, hold on for two seconds after the cue: the wheel runs up, the guide says "Released
  too late", the red health card appears with a falling tone. **Lay the bike down and switch
  off at once.** After a restart through the guide, the "Restart before the next try" card
  must be gone.
- Once, hold the bike clearly crooked (about 10° off) through the start. Known limit: the
  firmware's first packet always reads 88.0 whatever the real angle, so the cue shows first;
  the following packets carry the real angle and the guide must change to "not upright"
  within about half a second. Note how long the cue stayed. If it stays long enough to act
  on, the cue should wait for the second packet (a Core change, with tests).

**Fail:** a cue before the loop starts; a cue that stays on while the bike is held crooked or
lies down; no cue on a good start (five times in a row); a cue that comes visibly after the
wheel has started to run.

### 6b. Start-up trials still open from 2026-12-11

With the guide, so each trial also tests the cue:

- 7 to 10 starts held straight up: how many balance.
- 3 starts leaning a little left and 3 a little right (inside the band): how many balance.
- One retry **without** a restart after a runaway: the "Restart before the next try" card
  should show, and the start should be worse (this confirms the wound-up integral).

### 6c. Audit fixes that need a real radio

Bench mode, bike on its side, wheels free.

- **H2, stop retry.** While a wheel turns, walk the PC or the bike out of range until the
  link struggles (or shield the bike briefly). Pass: the app shows the stop as not confirmed
  and keeps retrying about once a second; when the link recovers the stop goes through and
  the message clears. The power switch is the real stop here: use it if the wheel keeps
  turning.
- **M2, reconnect while a stop is owed.** Switch the bike off while armed and holding a key,
  wait more than 30 s, switch on. Pass: the app is still trying, reconnects, and its first
  frame is stop.
- **H3, closing with the stop unconfirmed.** With the bike switched off mid-drive (so the
  stop cannot be confirmed), close the app. Pass: the blocking message "The stop was not
  confirmed. If the robot is moving, switch it off now." appears before the window closes.
- **Checklist cleared on a link drop.** Open the arm dialog, tick two boxes, switch the bike
  off and on. Pass: the boxes are empty again after the reconnect.

### 6d. Still open from 0.2.0

- Gamepad (none was connected).
- Floor mode: tip the bike past the lean limit (step 4.3).
- Other speeds (5.25 to 7.00): only with the owner's approval on the day.
