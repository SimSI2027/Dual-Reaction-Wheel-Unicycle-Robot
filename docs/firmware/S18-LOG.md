# S18 log: the decisions after review F1, and the four tasks before bench day 2

Running log of session S18 (2026-12-19), newest entry last. No robot, no flashing, no signing key, no release.

## Step 1: the decisions (done, except QUESTIONS.md)

**This part ran in bench mode.** The order asked for a clean-room session, but the session had been started with `bench.ps1`, which refuses every change under `firmware/`. Nothing there was changed, built or run. So the decisions are
here and in the [ledger](../development/LEDGER.md); **`firmware/QUESTIONS.md` and steps 2 to 4 wait for a new conversation in clean-room mode** ([CLEANROOM](../firmware-spec/CLEANROOM.md), "Where to work").

"CoS decision" = decided by the Chief of Staff for the owner, 2026-12-19. D1 to D4 and Q46 were given; Q39 to Q45 were chosen by this session under the rule given with them: the safest option that keeps every limit and safety rule;
what needs robot data stays open.

| # | CoS decision | Why this one |
|---|---|---|
| D1 | The app keeps the name Balance Control | given |
| D2 | Ink for controls instead of the Windows accent colour | given |
| D3 | The new mark becomes the app's icon | given |
| D4 | The robot picture beside the Drive page | given |
| Q39 | **Yes**: start check 2.0° sideways, 3.0° front to back | it only refuses more |
| Q40 | **The sentence stays**: no flywheel above 40. M3's new rows (held off balance, let go late) are reported, not judged, and named a known gap where they pass 40. 60 within 1° is **not** written down as good | the proposal would have raised a limit to what the firmware does today. Even held at the balance point the worst of 300 reached 43 to 44, so that row is reported too |
| Q41 | **Open** until test U6 has shown the real floor. CT-11's 10 units a second stays what a robot build does. The law may be built and proven in simulation, switched off by default | the floor is robot data. U6 is a turning test and is *not* part of bench day 2 |
| Q42 | **No change**: three trial starts end a trial, also with no confirmed slot behind it (Q10) | the proposal relaxes a rule the owner had answered. What is at stake is a lost day, not safety, and the day's plan covers it (E6a, no port opened, cable laid free). PLAN-F1 task 7 falls away |
| Q43 | **Yes**: less than 0.4° in 0.5 s and less than 3 °/s over 0.1 s, else reason 21 | it only refuses more, and the numbers come from published recordings |
| Q44 | **Open** until 2.0.0 has been recorded standing. CT-10's limit of 2000 counts stays | what holding the place costs in rocking is robot data |
| Q45 | **The app keeps 60 at once**, the firmware keeps SF-3 as it is | the stricter of the two acts first |
| Q46 | **Claude Code runs the three build commands** (A2, A3, D1). The owner only gives the written flash approval on the day | given. They write under `firmware/`, so a **clean-room session** runs them, beside the bench session that leads the day; the bench session still changes nothing there |

Two things follow from Q46, and are in the [plan of the day](BENCH-DAY-2.md):

- D1 reads the two delay recordings, and a clean-room session cannot open the private folder. The bench session puts sanitised copies into the data pack first.
- Every write to the chip still needs the owner's yes on the day, with the checksum read first. Q46 changes who types, not who approves.

**Not decided**: Q37 (the review says keep 37.5; 37.5 is what is built).

## Steps 2 to 4: not begun

To do in clean-room mode, in this order: the decisions into `firmware/QUESTIONS.md`; PLAN-F1 tasks 1 to 4; the verification (20 seeds, emulated chip, dry run, checksums); then 9, 8 and the others that need no robot data.
The start prompt is in the [ledger](../development/LEDGER.md), section 6.
