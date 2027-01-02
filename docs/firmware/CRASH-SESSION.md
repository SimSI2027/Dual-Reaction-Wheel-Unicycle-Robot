# The crash session: a plan of its own

**Not for flight 14's day.** The owner's order F32 (2027-01-01): "THE CRASH SESSION, a plan of its own, not for that day: 30 minutes, every test in which it
may fall (largest lean, tightest circle, hardest stop, the catch), at most 12 falls, one start after the other in order of what we learn." And after flight
13: "short ones only for tests that end in a fall on purpose (the tilt limit), best in a session of their own."

Written in F32 ([log](history/F32-LOG.md)). **Nothing here is built into the app yet** (what it needs is at the end), and no number here is simulated under
set 11: the predictions are what flights 12 and 13 flew ([flight 12's log](history/FLIGHT-12-LOG.md), [flight 13's log](history/FLIGHT-13-LOG.md)) and what
F30 simulated for limit runs ([F30's log, section 4](history/F30-LOG.md#4-deeper-the-room-in-a-limit-run-circles-that-end-on-target-ct-70)).

## The rules of the session

- **Every test is a limit run** (command `69`, as in 3.7.0 and 3.8.0): the robot's own lean stop is at 30° front to back and 25° sideways there, the drive
  wheel's and the reaction wheels' stops are the limit run's, the app's stops behind them. Nothing else is changed. **Space stops it at any time.**
- **A fall is the result, not an accident.** It falls, its motors go off by themselves, he stands it up at the rear centre; nobody catches it. The floor
  around the landing is clear, the cardboard stands, the stairs are blocked as on every flight day.
- **At most 12 falls.** The app counts them aloud ("Fall 5 of 12."); with the twelfth the session is over, whatever is left.
- **One start a test.** A test is a ladder: each rung is one figure from the rear centre and back home, harder than the one before. A rung that held is not
  flown again. **A ladder ends with its second fall** (one fall may be chance; two are the limit), or with its last rung.
- **The fence holds** (it is the firmware's, in limit runs too): every rung is sized to the safe zone, and a stop that fails ends in front of the start.
- The safe zone run is not flown again: the zone is the saved one. One "Am I home and straight?" before each ladder.
- About 30 minutes: five starts of 3 to 6 minutes, and the standing up in between.

## The five tests, in the order of what we learn

What we learn most from comes first, so that the twelve falls are spent where they buy the most.

| # | Test | The question | The rungs | What flew so far | Sure when |
|---|---|---|---|---|---|
| 1 | **The largest lean, from speed** (front to back: a told lean, a sprint, the stop) | How far can the body lean front to back and come back, and what ends it: the body, the motor at its limit, or the plan that holds back? | told 14, 16, 18, 20, 22, 24° from 0.5 m/s; begun 125 cm ahead, so that a stop that fails stays in front of the start | Flight 13: 14.9° leant in ten rungs, nothing broke, the command stopped at 6,050 of 7,200: **the plan held back, not the body** | two rungs broke, or 24° held. The number: the largest lean that came back, and the command it took |
| 2 | **The catch** (a tip on the spot: the body is tipped by so much, and must come back without a drive) | How large a tip does it catch standing, and is it still the reaction wheels that end it? | 6, 7, 8, 9, 10° | Flight 13: 6° held (the wheels to 119), 7 and 8° broke with a reaction wheel at 150 and 162 | two rungs broke. The number: the largest tip caught, and which stop ended the next |
| 3 | **The hardest stop** (full speed, then "stand" at once, no lean told) | From how fast does it stop in how many centimetres, and does it stand after it? | from 0.3, 0.4, 0.5, 0.6 m/s (the sprint's dial), each twice | Flight 12: came back from 12° in a hard stop, 15° in a slow one | two broke, or 0.6 m/s held twice. The numbers: the stopping way and the lean at each speed |
| 4 | **The tightest circle** (a told lean into the arc, one full circle, on the zone's middle line) | How tight and how leant can a circle be before it falls inwards or its wheels are spent? | 15 cm at 12, 14, 16°; then 12 cm at 12, 14, 16°; each way once | Flight 12: 14° in a circle; flight 13: circles told 8 to 14°, the lean told was not reached. Simulated (F30): 9 to 14 of 32 fall where 15° is told | two broke, or all held. The number: the tightest radius and the lean flown there, left and right |
| 5 | **Again, what broke first** (the rung below the first break of tests 1 and 2, three times each) | Is the limit a limit, or was the break chance? | 6 rungs | - | always flown if falls are left: three of three held says the limit is real one rung up |

**The order within the session**: 1, 2, 3, 4, 5. Test 1 first because flight 13 left its question open (no rung broke there: we do not know the body's
limit front to back at all); test 2 second because its limit is known to be near (7°) and cheap to confirm; tests 3 and 4 have held so far and may hold
again, so they spend few falls; test 5 takes what is left.

**What the falls cost at most**: tests 1 to 4 end with their second fall, 8 in all; test 5 has 4 left.

## What the owner does

1. Cardboard up, stairs blocked, floor clear; the robot at the rear centre; the day's sentence typed; "Fly the crash session".
2. Watch. After a fall: wait until the motors are off, stand it up at the rear centre. Nothing else: no key but Space if something is wrong.
3. At "Am I home and straight?" before each ladder: Enter if it is, the arrow keys first if it is not.

## What must be built before it is flown

- **The app**: one pattern list `TestPattern.CrashSession` for a firmware 3.9.1 or later, made of frames the app has (`69 01`, `69 02`, `69 03`, `69 00 00`,
  the sprint's dial, drives by distance, arcs, "come home", the question at home), each ladder a run in blocks; the count of falls aloud and the end at
  twelve; the ladder's end at its second fall (flight 12's run B had that rule). Flight 13's short runs (`TestPattern.Flight13Short`) are the nearest thing
  that exists: they are made for 3.8.0 and fly under set 9.
- **Simulation first**, as for every flight: each ladder on 32 robots under set 11, with its predictions written into this plan before the day, and a check
  that every rung stays inside the safe zone when it fails.
- **The owner's approval for the day**, as for every flight day: one typed sentence. Whether a limit run under set 11 needs a word of its own is his to say;
  the frames and the stops are the ones he approved for 3.7.0 and 3.8.0, and none is new.
