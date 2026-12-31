# Time and size budget

Made by `python firmware/scripts/budget.py`; do not edit by hand. Measured on the linked programs
(`scripts/build_target.py`, `-Os`, soft float), run instruction by instruction on an emulated Cortex-M3 with a model
of the chip around it (`tests/target/`), while the program balances the simulated robot. Invented board values.

## Time of one tick

Time = instructions × 2 cycles / 72 MHz. The factor is an assumption for flash with two wait states,
chosen high; bench test B7 measures the real time. The longest tick found in each state:

| State | Instructions | Estimate |
|---|---|---|
| Motors off, standing ready | 42,706 | 1.19 ms |
| Balancing | 82,371 | 2.29 ms |
| Turning by 90° | 91,261 | 2.54 ms |
| Balancing, 32 bytes of commands in every tick | 86,409 | 2.40 ms |
| The same, with the fast data on at 50 frames a second (PR-19) | 90,287 | 2.51 ms |
| Turning by 90° with the fast data on | 84,499 | 2.35 ms |

The longest tick of each set of the hold (command `67 01 SS`; the fast data on, the robot with its tension wheel, a sprint with an arc and a turn
ordered in the middle of it):

| Set | Standing | A turn by 90° | A sprint with an arc | A drive back |
|---|---|---|---|---|
| 1 | 2.23 ms | 2.35 ms | 2.53 ms | 2.43 ms |
| 5 | 2.27 ms | 2.35 ms | 2.55 ms | 2.48 ms |
| 7 | 2.31 ms | 2.39 ms | 2.63 ms | 2.54 ms |
| 8 | 2.34 ms | 2.38 ms | 2.70 ms | 2.51 ms |

The simulated robot fell in these moves and another one was flown for the timing (the same robot with other noise): set 8. On this model, the one before, a sprint with an arc at full speed fails about one time in eight under sets 7 and 8.

The limit is 2.75 ms of the 5 ms (05-timing; 2.5 until 3.4.0 and 2.6 until 3.6.0: 3.5.0 is built smaller, not faster, so that set 6 fits its slot, and 3.6.0 builds the attitude filter small as well, for set 7. 3.7.0 has sets 1, 5, 7 and 8 only. Its set 8 plans its lean in every tick, and its longest tick, in a sprint with an arc, is 0.11 ms longer than 3.6.0's longest; set 7's is 0.04 ms longer than it was. The owner's order was to free 0.2 ms first: that was not reached. Tried and measured: soft float built with -O2 (0.09 ms longer), the attitude filter built as before (no gain), the rounding in every file (0.012 ms for 800 bytes), the turning or the law built for speed (do not fit the slot). SF-9 stops at 4.0 ms three times in a row and is not changed); the longest tick takes 2.70 ms. Where an average balancing
tick goes:

| Part | Instructions | Estimate |
|---|---|---|
| Soft-float arithmetic (attitude filter and control law) | 45,944 | 1.28 ms |
| Everything else | 21,577 | 0.60 ms |
| Reading the sensor over its two wires | 13,528 | 0.38 ms |

Nearly all of the sensor's share is the bus itself: 156 bits at 360 kHz (400 is the most it may have, Q35) take 0.43 ms, whatever the program does. If the
bench shows too little room, the chip's own I2C unit could do that on its own.

The main loop locks the tick out for at most 368 instructions (10 µs). From power-on to the first tick:
130 ms, without the bootloader.

## The bootloader and its watchdog

The watchdog resets the chip after 2.0 s without a feed. The longest times without one, with an image that fills its slot (112,128 B):

| While | Time, same estimate |
|---|---|
| checking an upload: hash and signature in one go | 0.33 s |
| checking the image at a reset: hash | 0.25 s |

## Size

| Program | Flash | Limit | Variables | Stack used |
|---|---|---|---|---|
| Firmware | 110,676 B | 112,128 B (one slot) | 41,640 B | 1,764 B |
| Bootloader | 19,760 B | 32,768 B | 1,064 B | not measured |

The chip has 49,152 B of RAM.
