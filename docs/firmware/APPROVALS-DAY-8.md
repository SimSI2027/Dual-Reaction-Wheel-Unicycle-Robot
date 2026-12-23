# Bench day 8: everything the owner approves, on one page

**Used up on 2026-12-23** (lines 1 to 5; line 6 was not typed): [log](history/BD8-LOG.md).

Written in F5 (2026-12-23) for [BENCH-DAY-8](BENCH-DAY-8.md). Each line is a sentence to type, on the day, at the PC, in the order the day needs them.
The PC logs each with its time. **A line not typed = that part is left out, and the day goes on with what is left.** Nothing here is approved by this page.

| # | When | Type this | What it allows, and nothing more |
|---|---|---|---|
| 1 | Before step 1 | `I approve writing open firmware 2.1.1 to the robot today.` | One write over USB with the private write tool, robot switched off and lying, of the file whose sum is in BENCH-DAY-8 |
| 2 | Before step 1 | `I approve the new movements of 2.1.1 today: turns in sweeps, and planned drives forward and back of up to 2 s.` | What the robot does with the commands it already has: both reaction wheels run up to 62 to 76 each before a turn, the body turns at up to about 150°/s and goes past its target by about 15° before it comes back; a drive is steered with the wheels up to 62 each (until now 45). No frame, limit or way to arm is new |
| 3 | In step 1, after the PC read out the sum | `The sum is right. Write it.` | The write itself |
| 4 | Before step 3 | `I approve one single turn by 90 degrees today, asked for by the PC in a run of 60 s.` | The PC presses the app's own "90° left" once, in a supervised run you started |
| 5 | Before run 1 | `I approve the data day pattern today: one hand release, up to 420 s, three runs.` and then, **in the app** (Drive page, under the turn buttons), the sentence the app shows, which ends with today's date: `I approve the data day pattern for <date>` | The app plays its second fixed pattern by itself after one hand release: stand 20 s; 90° left and right; forward and back 2 s; 45° and 15° left and right; forward and back 1 s; 90° left twice and right twice; forward and back 2 s; stand 60 s. Only commands the app has anyway, the same gates and stops as the pattern approved on 2026-12-21. The app forgets the approval when it is closed, and at midnight. For more than three runs the switch is turned on again; the approval of the day still holds |
| 6 | Only if you want 2.0.3 back at the end | `I approve writing open firmware 2.0.3 back to the robot today.` and, after the sum was read out, `The sum is right. Write it.` | One write, as lines 1 and 3 |

**Without line 2**: nothing is written, the day is not made. **Without line 4**: step 3 is left out. **Without line 5**: runs 1 to 3 are left out, and the day
is step 3 and run 4 (the single runs of [DATA-DAY](DATA-DAY.md) can be made by hand another day).

## Already approved, and used today as it stands (CLAUDE.md)

- Runs without the USB cable; the stored balance point; the normal arming flow in supervised verification, the checklist confirmed point by point before every run.
- The automatic test pattern of 2026-12-21 (run 4): runs of up to 420 s after one hand release.
- The fast data (the CoS's decision of 2026-12-22 for this bench day): the app asks for it with the approved "show page 5" twice within a second.
- Turns by 15, 45 and 90° and their end, pages 5 and 6, for a firmware 2.x behind the app's experimental setting.

## Never, whatever is typed today

The commands `30` (save), `32` and `50` (update over Bluetooth); keys 3 and 9; any write to `FFE2`; a start without the checklist; a run with nobody at the power switch.
