# Time and size budget

Made by `python firmware/scripts/budget.py`; do not edit by hand. Measured on the linked programs
(`scripts/build_target.py`, `-Os`, soft float), run instruction by instruction on an emulated Cortex-M3 with a model
of the chip around it (`tests/target/`), while the program balances the simulated robot. Invented board values.

## Time of one tick

Time = instructions × 2 cycles / 72 MHz. The factor is an assumption for flash with two wait states,
chosen high; bench test B7 measures the real time. The longest tick found in each state:

| State | Instructions | Estimate |
|---|---|---|
| Motors off, standing ready | 42,548 | 1.18 ms |
| Balancing | 82,559 | 2.29 ms |
| Turning by 90° | 92,227 | 2.56 ms |
| Balancing, 32 bytes of commands in every tick | 86,866 | 2.41 ms |
| The same, with the fast data on at 50 frames a second (PR-19) | 89,808 | 2.49 ms |
| Turning by 90° with the fast data on | 84,249 | 2.34 ms |

The longest tick of each set of the hold (command `67 01 SS`; the fast data on, the robot with its tension wheel, a sprint with an arc and a turn
ordered in the middle of it):

| Set | Standing | A turn by 90° | A sprint with an arc | A drive back |
|---|---|---|---|---|
| 1 | 2.24 ms | 2.32 ms | 2.52 ms | 2.46 ms |
| 4 | 2.28 ms | 2.37 ms | 2.50 ms | 2.49 ms |
| 5 | 2.28 ms | 2.37 ms | 2.50 ms | 2.50 ms |
| 6 | 2.29 ms | 2.38 ms | 2.51 ms | 2.51 ms |
| 7 | 2.31 ms | 2.40 ms | 2.59 ms | 2.52 ms |

The limit is 2.6 ms of the 5 ms (05-timing; 2.5 until 3.4.0: 3.5.0 is built smaller, not faster, so that set 6 fits its slot, and 3.6.0 builds the attitude filter small as well, for set 7); the longest tick takes 2.59 ms. Where an average balancing
tick goes:

| Part | Instructions | Estimate |
|---|---|---|
| Soft-float arithmetic (attitude filter and control law) | 46,528 | 1.29 ms |
| Everything else | 21,602 | 0.60 ms |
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
| Firmware | 111,988 B | 112,128 B (one slot) | 41,660 B | 1,748 B |
| Bootloader | 19,760 B | 32,768 B | 1,064 B | not measured |

The chip has 49,152 B of RAM.
