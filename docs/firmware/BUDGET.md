# Time and size budget

Made by `python firmware/scripts/budget.py`; do not edit by hand. Measured on the linked programs
(`scripts/build_target.py`, `-Os`, soft float), run instruction by instruction on an emulated Cortex-M3 with a model
of the chip around it (`tests/target/`), while the program balances the simulated robot. Invented board values.

## Time of one tick

Time = instructions × 2 cycles / 72 MHz. The factor is an assumption for flash with two wait states,
chosen high; bench test B7 measures the real time. The longest tick found in each state:

| State | Instructions | Estimate |
|---|---|---|
| Motors off, standing ready | 42,800 | 1.19 ms |
| Balancing | 82,785 | 2.30 ms |
| Turning by 90° | 94,038 | 2.61 ms |
| Balancing, 32 bytes of commands in every tick | 86,123 | 2.39 ms |
| The same, with the fast data on at 50 frames a second (PR-19) | 87,402 | 2.43 ms |
| Turning by 90° with the fast data on | 85,085 | 2.36 ms |

The longest tick of each set of the hold (command `67 01 SS`; the fast data on, the robot with its tension wheel, a landing told (3.8.0: the fence's sums are in every tick), a sprint
with a full circle and a turn ordered in the middle of it):

| Set | Standing | A turn by 90° | A sprint with an arc | A drive back |
|---|---|---|---|---|
| 1 | 2.38 ms | 2.37 ms | 2.63 ms | 2.63 ms |
| 8 | 2.41 ms | 2.46 ms | 2.70 ms | 2.61 ms |
| 9 | 2.43 ms | 2.47 ms | 2.74 ms | 2.63 ms |
| 10 | 2.43 ms | 2.48 ms | 2.88 ms | 2.64 ms |
| 11 | 2.54 ms | 2.47 ms | 3.00 ms | 2.64 ms |

Each set is flown three times, the same robot with other noise (the seeds 3, 5, 11), and the longest tick of the robots that stand counts: the longest
tick of all is the one in which an arc is ordered at speed, and its length depends on where the robot is in its sprint. On this model, the one before, a
sprint with an arc at full speed fails about one time in eight under sets 8 and 9, and a robot that fell has no timing to give.

The limit is 3.10 ms of the 5 ms (05-timing; 2.5 until 3.4.0 and 2.6 until 3.6.0: 3.5.0 is built smaller, not faster, so that set 6 fits its slot, and 3.6.0 builds the attitude filter small as well, for set 7. 3.7.0 had sets 1, 5, 7 and 8 only, and 3.8.0 has 0, 1, 8 and 9. Set 8 plans its lean in every tick: a tick of a sprint with an arc takes about 2.67 ms, and the one tick in which the arc is ordered up to 2.81 (3.6.0's longest: 2.59). The limit was 2.75 when one robot had been timed, and 2.9 with three. 3.8.0 builds control.c small as well, which frees 3.2 KB and costs 0.08 ms, and its set 9 counts the rounds of its arcs: its longest tick is 2.91 ms, and the limit is 3.1, 62 % of the tick. The owner's order was to free 0.2 ms first: that was not reached. Tried and measured: soft float built with -O2 (0.09 ms longer), the attitude filter built as before (no gain), the rounding in every file (0.012 ms for 800 bytes), the turning or the law built for speed (do not fit the slot). 3.9.0 (F30) has one slot of 220 KB, so that what runs in the tick is built for speed again (the control law, the turning, the attitude filter, soft float as it was): every set is 0.07 to 0.08 ms quicker; the owner's goal of 2.5 ms was not reached by the hour he set, and the limit stays at 3.1. Set 10's row counts the endless eight among its drives. 3.9.1 (F32): set 11's rows count the owner's fix among its standing and the ring among its drives; a tick in which the ring steers took 3.10 ms as first built, at the limit: the wheel's place round the centre (an arctangent and a square root), the square root of the ring's speed and the eight points at which the fence judges its disc are now worked out once and kept, not twice in every tick (the same numbers, bit for bit: every simulated flight is the same). SF-9 stops at 4.0 ms three times in a row and is not changed); the longest tick takes 3.00 ms. Where an average balancing
tick goes:

| Part | Instructions | Estimate |
|---|---|---|
| Soft-float arithmetic (attitude filter and control law) | 47,081 | 1.31 ms |
| Everything else | 20,743 | 0.58 ms |
| Reading the sensor over its two wires | 13,528 | 0.38 ms |

Nearly all of the sensor's share is the bus itself: 156 bits at 360 kHz (400 is the most it may have, Q35) take 0.43 ms, whatever the program does. If the
bench shows too little room, the chip's own I2C unit could do that on its own.

The main loop locks the tick out for at most 358 instructions (10 µs). From power-on to the first tick:
130 ms, without the bootloader.

## The bootloader and its watchdog

The watchdog resets the chip after 2.0 s without a feed. The longest times without one, with an image that fills its slot (224,768 B):

| While | Time, same estimate |
|---|---|
| checking an upload: hash and signature in one go | 0.06 s |
| checking the image at a reset: hash | 0.13 s |

## Size

| Program | Flash | Limit | Variables | Stack used |
|---|---|---|---|---|
| Firmware | 149,336 B | 224,768 B (one slot) | 42,148 B | 1,840 B |
| Bootloader | 19,464 B | 32,768 B | 1,064 B | not measured |

The chip has 49,152 B of RAM.
