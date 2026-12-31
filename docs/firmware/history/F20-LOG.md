# F20: open firmware 3.1.0: the quiet stand, the lab, arcs, the sprint

Clean room, one afternoon, one agent, no robot (the owner's order of 2026-12-28 after flight 7: "jagged front to back, too slow, it must stop to turn, the spins were terrible.
Be bold. The simulation was wrong about the shake, so do not polish numbers in it; the robot decides, in flight"). One page. The plan it ends in: [FLIGHT-8](FLIGHT-8.md).
**3.1.0: its bytes, sum and commit are in the [ledger](../../development/LEDGER.md). Built, not written.** The rules: [CT-40 to CT-44](../../firmware-spec/03-control.md),
[PR-27](../../firmware-spec/02-protocol.md). Everything simulated here is `python firmware/scripts/f20.py` (32 robots, the model's tight belt, a cone tyre).

## 1. Why flight 7 shook, and what makes it smooth again

Flight 7's recordings show a limit cycle 3.5 times a second while it stands: the wheel hops 2 mm to and fro across the window of the firm hold on the place (3.0.0: five times
the hold beyond 2 mm, a kick that grows at once), the drive's command swings ±770 to ±1,540 PWM and the body 0.6°. In a sweep the command stays on one side, and there the
same hold gave 46 clean quarter turns of 47. So **3.1.0 has the firm hold only inside a turn and 2.9.4's quiet stand otherwise** (CT-40), and a drive keeps 3.0.0's hold on its
speed (no driving second of flight 7 shook). The four suspects are not argued about: they are **six sets that can be switched in flight** (`67 01 SS`): 0 quiet stand, firm in a
turn; 1 firm only while the body sweeps; 2 quiet throughout (2.9.4); 3 firm throughout (3.0.0 as flown); 4 half as firm, from 4 mm; 5 quiet on the place with 3.0.0's speed and
kick. The model hardly tells them apart (scores 11.6 to 13.3), which is the point of the next part.

## 2. The lab

One order (`67 00 PP`) and the robot does the rest (CT-41). **The sets**: twelve slots, each set twice in an order that is its own mirror; a slot is 4 s of standing, a quarter
turn and 21 cm of driving; it counts what the owner saw (flips of the drive's command as `jagged.py` counts them, the body's rate front to back and sideways, the standing
wheel's rolling, its way in the turn, the time the moves take), tells each slot (notes 15 to 18), **keeps the set with the least score** (note 19) until power-off, and the app
tells that set to the runs after it. **The pushes**: twelve, two sizes each way on the drive, on A − B and on A + B, a note for each. **The random orders** (the chief of
staff's advice, as a small wheeled balancer's data set was made; ideas only, no code): six rounds of 5 s of random small targets for lean, speed and turn, each held 0.2 to 2 s,
then 5 s of calm that is scored. Simulated: the sets 32 of 32 whole in 182 s; pushes and orders 32 of 32 in 105 s, lean 1.3° at most. Every stop holds; a key ends it.

## 3. The chief of staff's three points

1. **The tilt in curves** (CT-44). He was right: the filter took the curve's own sideways force, v × the turn rate, for gravity. Proven by the physics (a wheel on a circle
   pushes the body towards the middle with v ω; the accelerometer's "up" then lies along the leaning body) and in simulation, after the model's accelerometer was made to feel it:
   in circles of 30 and 15 cm at 0.4 m/s the filter's pitch was 0.6 to 1.5° off (the turn carries the error from the roll into the pitch); with v ω / g taken out of the sideways
   force, from the drive encoder and the gyro, 0.15 to 0.34°; with the sign reversed 1.5 to 2.6°, which settles the sign. Only while a drive is planned: a wheel that spins in the
   air proves nothing (M19 passes).
2. **The radius step by step**: `67 02 RR` with 60, 45, 30, 20, 15, 12 cm, and the firmware takes a tighter one only after an arc of the one before went round whole (note 22
   says which it has). Run 7 of the day is that ladder.
3. **Random orders**: built, part 2.

## 4. Arcs, the tiny circle, the spins, the sprint

**An arc** (CT-42) is a turn asked for while a drive by distance rolls: nothing stops. The lean the circle asks for is atan(v ω / g), up to 11°; **the body is steered by its
lean**, at the rate at which the curve holds the lean it has, so the lean falls in and the curve catches it, and the reaction wheels only begin and end it. Steered by the
circle's rate alone, 4 of 16 simulated robots fell at the end of a full circle. **Why a tight circle can be cheap**: a wheel that leans rolls round by itself as a cone does;
that and the lean the circle needs agree at v² = g × the wheel's radius, **0.57 m/s for this wheel, whatever the circle**. Below it the tyre gives (v / 0.57)² of the turn and
the reaction wheels pay the rest: at 0.35 m/s 38 parts in 100. So ten spins are **one arc of ten circles of 15 cm at the sprint's speed, as many as the wheels pay for**:
simulated 2.3 s a turn at 9° of lean, but **1.2 turns in the middle run and 2.8 in the best tenth**, then it goes straight on. Wound up the other way first (a full turn right on
the spot) to the left is the better side (26 of 32 whole, 4 fell; to the right 21, 5 to 8 fell). **The sprint** (CT-43): driving law 3 plans 38 counts a tick, 0.5 m/s; simulated
0.43 m/s on legs of 156 cm (31 of 32 whole). 0.56 m/s was dropped: at 38 counts a tick about 30 % of the drive motor is left for the balance. **On the spot** turning law 3
sweeps at 260 °/s (140): a full turn is there after 3.8 s, 32 of 32. The whole table is in [the plan](FLIGHT-8.md).

## 5. Faults found on the way

- **The note frame carried four bits of a note's number**: notes 16 to 23 would have been read as 0 to 7. Their upper bits are now in the frame's spare bits (PR-23).
- **An arc that never came to its speed rolled straight on**: 6 simulated robots in 32 went 2 to 4 m with their arc owed (on the leash far from home, or a drive train that
  sticks), and the run counted as whole. Now what it rolls while it waits is of the drive's distance; once that is used up the arc goes round at the speed it has or is given up.
- **The lab walked away**: 21 cm to the left and 21 back in every pair of slots, 1.2 m in a run. The second slot now undoes the first (back, then the turn back).
- **The floor each run uses** is measured (`f20.py` prints it, `--far` lists the runs that went far), and is in the plan.

## 6. A harder or narrower tyre, for spins on the spot

A spin on the spot is paid by the reaction wheels against the twist of the tyre's contact patch; that torque goes with the patch's width, so half the patch is about twice the
angle for the same wheels, and a full turn in one sweep. Its price: less hold against being twisted while it stands and drives, less grip sideways for a lean, a harder ride.

## 7. What is a gamble, and what is not done

Whether the quiet stand is quiet on the robot (the lab decides); 0.5 m/s; circles below 30 cm and how many spins the wheels pay for; the tilt's mend, proven in simulation only;
falls of 1 in 10 simulated in the ladder, the eight and the spins (the owner allows that there). **Not done**: the model is not refitted to flight 7 (the order: do not polish
there); ten spins to the right (that side of the gyro's scale stays open); the two web pages. **The app** flies it ([APP-CHANGES](../APP-CHANGES.md), row 23;
[decision 67](../../development/decisions.md)): ten patterns in "Fly the day", a voice that says what comes, the lean's stop at 14° in the lab and in arcs.
