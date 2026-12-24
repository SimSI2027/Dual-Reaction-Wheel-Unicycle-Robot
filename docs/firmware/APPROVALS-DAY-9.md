# Bench day 9: everything the owner approves, on one page

Written in F6 (2026-12-23) for [BENCH-DAY-9](BENCH-DAY-9.md). Each line is a sentence to type, on the day, at the PC, in the order the day needs them.
The PC logs each with its time. **A line not typed = that part is left out, and the day goes on with what is left.** Nothing here is approved by this page.

| # | When | Type this | What it allows, and nothing more |
|---|---|---|---|
| 1 | Before step 1 | `I approve writing open firmware 2.2.0 to the robot today.` | One write over USB with the private write tool, robot switched off and lying, of the file whose sum is in BENCH-DAY-9 |
| 2 | Before step 1 | `I approve the easy start of 2.2.0 today: it starts in my hands within 4 degrees sideways and 5 front to back, and catches itself when I let go.` | What the robot does with the start it already has: the motors come on while it is held, the reaction wheels within 12 each and the drive wheel within 8, for up to 10 s; let go, the wheels may run to 100 in the catch. The app sends the start within 3.5° and 4.5° after two status lines. Its link-loss stop comes after 1.0 s. No frame, key or limit of a run is new |
| 3 | In step 1, after the PC read out the sum | `The sum is right. Write it.` | The write itself |
| 4 | Before step 3 | `I approve one link-loss test today: in a run of 30 s the PC switches its Bluetooth off, and the robot must stop itself.` | One supervised run that you started. The PC switches off its own Bluetooth, nothing is sent; the robot falls onto its mat about 1 s later |
| 5 | Before step 4 | `I approve ten starts in a row today, with Start by itself, armed again with Enter on my keyboard after the first.` | The experimental setting "Run again with Enter" for today: the first run by the checklist, point by point; each further one by Enter at the robot within 3 minutes of the last run's end. Runs of 10 s |
| 6 | Before step 5 | `I approve the data day pattern today: one hand release, up to 420 s, one run, with fast data at 25 a second.` and then, **in the app** (Drive page, under the turn buttons), the sentence the app shows, which ends with that day's date: `I approve the data day pattern for <date>` | The app plays its second fixed pattern by itself after one hand release, as on bench day 8, and asks for the fast data with "show page 5" twice within a second. Every stop ends it |
| 7 | Only if you want 2.1.1 back at the end | `I approve writing open firmware 2.1.1 back to the robot today.` and, after the sum was read out, `The sum is right. Write it.` | One write, as lines 1 and 3 |

**Without line 2**: nothing is written, the day is not made. **Without line 4**: step 3 is left out; the firmware's stop after 1 s then stays unseen on the robot.
**Without line 5**: step 4 is made with the checklist before every start, as many as the time allows. **Without line 6**: step 5 is left out.

## Already approved, and used that day as it stands (CLAUDE.md)

- Runs without the USB cable; the stored balance point; the normal arming flow in supervised verification, the checklist confirmed point by point.
- The start by itself, with both hands on the robot (2026-12-13); the easy start's window and "let go" are the owner's order of 2026-12-23 (F6).
- Space and Esc as the stop at all times; the stop at the robot is Space on the wireless keyboard.
- Pages 5 and 6 and turns, for a firmware 2.x behind the app's experimental setting.

## Never, whatever is typed that day

The commands `30` (save), `32` and `50` (update over Bluetooth); keys 3 and 9; any write to `FFE2`; a start without the checklist before the first run; arming by
voice, script or timer; a run with nobody at the power switch.
