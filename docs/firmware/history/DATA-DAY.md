# The data day: what the model assumes and no recording shows

Written in F5 (2026-12-23). 2.1.x turns and drives by a model of the tyre and the motors that was fitted to runs of 2.0.x: no recording has a wind-up, a
sweep, a drive of 2 s, or a drive without the cable with its heading. This page lists what is assumed, the shortest run that measures each, and how the fit
uses it. The runs are made on [bench day 8](BENCH-DAY-8.md); the fit is tonight's clean-room session ([LEDGER](../../development/LEDGER.md)).

A recording of 2.1.1 shows what the others could not: the heading and all three motor commands 50 times a second (`fd`), and once in two seconds what the
firmware learned and wanted (`fl`, in an export `law/<session>.csv`: grip, creep, cost of a stop, motor strength, steering, tyre, the phase of a turn, the
planned speed, the heading still to go; [02-protocol](../../firmware-spec/02-protocol.md), "Law").

## What is assumed

| # | The model assumes | Where it is | Never recorded because | The shortest run that shows it | Read from | How the fit uses it |
|---|---|---|---|---|---|---|
| 1 | **The tyre while both wheels wind up**: the patch holds the body; it creeps 0.04° the wrong way for each unit of A + B, about 10° in a wind-up of a quarter turn | `side.patch` (holds 405°/s², lets go at 3.3°), the firmware's `creep` | 2.0.x never ran both wheels up before it turned | one turn by 90° (step 3 of the day): 1 to 2 s of wind-up | heading against A + B while `phase` is 5; `creep` in `law/` | the patch's reach and hold, from degrees crept for each unit; the firmware's learned creep against the fitted one |
| 2 | **The creep back**: after a sweep the body comes back while the wheels run down, about as far as it crept before, and stands within 2° | the same patch, its viscous part (2.2 for each °/s), `SW_OVER` | no let-down of 120 units has been seen | the same turn: `phase` 8 and 9 | heading and A + B in the let-down, the last degrees | the viscous part and how fast the patch forgets (64 counts); whether going past by 15° and coming back is what the floor does |
| 3 | **What a sweep costs and gives**: a unit/s² of A + B turns the body by 2.6°/s² while the tyre holds 405°/s² against it; a stop costs 1.29 times what the wheels pay | `side.kz`, the patch's hold, the firmware's `grip` and `stop_cost` | bursts of 2.0.x were a tenth as long | turns by 90, 45 and 15°: three sizes of sweep, both ways | degrees turned for each unit of A + B in `phase` 6 and 7; the peak rate; `grip`, `stop_cost`, `gentle` | `kz` and the hold in a sweep, apart, from the three sizes; the peak rate against SF-8's 150 (Q64) |
| 4 | **The heading in a drive without the cable**: rolling turns the body, by more the faster it rolls, more back than forward; the robot has no steady twist of its own | `side.kyv`, the patch's twist, the firmware's `steering` | the cable-free run of bench day 7 has no heading; drives were 1.1 s at most | forward 2 s and back 2 s, and 1 s each | heading, A + B and the drive speed in the drive and 3 s after; `steering`, `plan_speed`, bit 2 of `asked` | `kyv` and the robot's own twist (Q56), forward and back apart: M6's model loses the heading in a drive back of 3 s, the bench robots' model does not (Q65) |
| 5 | **The drive motor cold and warm**: a warm motor answers 10 to 30 % more weakly; the firmware learns the strength within a drive | `pitch` (kv, uc), `drive_strength`, the firmware's `strength` and `tyre` | no drive longer than 1.1 s, and none straight after a long run (Q58) | the first drive of run 1 against the last drive of run 3 | drive command against drive speed; `strength` and `tyre` over the day | the motor's strength at both ends of the day; whether the firmware learned it rightly and how fast |
| 6 | **Stick and slip, standing**: at rest the tyre holds the heading, and the body rocks by 0.1° sideways and 0.16° front to back | the patch at rest, `sense.unrest`, `sense.wander` (none without the cable) | one run without the cable, without heading | 20 s at the start and 60 s at the end of every run | heading, both angles and the wheels in those stretches | the heading's creep and jumps at rest (stick and slip), the rocking, the wheel peaks; the same measures as bench days 6 and 7 for run 4 |

## The runs, in order of value

The data day's pattern (the app's `TestPattern.DataDay`; `python firmware/scripts/data_day.py` plays it in simulation) holds all six in one run of about three
minutes. In it: 10 turns (six by 90°, two by 45°, two by 15°; half left, half right), 6 drives (four of 2 s, two of 1 s; half forward, half back) and 80 s of standing.

| Run | Shows | If only this one is made |
|---|---|---|
| The first turn (step 3) | 1, 2, 3 once | the fit knows whether the tyre holds in a wind-up at all: the question 2.1.x stands on |
| Run 1, the pattern cold | all six, the motor cold | every number above once |
| Run 2, straight after | 5 (warm), and all again on a floor the firmware has learned | cold against warm; how fast it learns |
| Run 3 | the spread from run to run | what is the robot's and what is chance |
| Run 4, the old pattern | 6, and the comparison with 2.0.3 and 1.0.0 on the same steps | whether 2.1.1 is smoother than what it replaces ([S30-LOG](S30-LOG.md), the measures of part A) |

## The same as single runs, by hand

If the pattern is not approved on the day, each of these is a run of 60 s made with the app's own buttons and keys, after the stand of 10 s, one movement a run:
one turn by 90° left; one by 90° right; forward held for 2 s; back held for 2 s; one turn by 45°; one by 15°; and a run of 120 s that only stands. In that
order: the first three answer most.

## Judged how

The fit is judged by Q59's rule ([QUESTIONS](../../../firmware/QUESTIONS.md), `refit.py`): one score over all held-out runs together, the geometric mean of
the five errors after the fit, each as a share of what it was before; below 0.93 the fit is better, above 1.07 worse, in between the same. Runs 1 and 2 are
fitted; run 3 and run 4 are held out and judge.
