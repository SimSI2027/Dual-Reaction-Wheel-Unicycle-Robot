# Time and size budget

Made by `python firmware/scripts/budget.py`; do not edit by hand. Measured on the linked programs
(`scripts/build_target.py`, `-Os`, soft float), run instruction by instruction on an emulated Cortex-M3 with a model
of the chip around it (`tests/target/`), while the program balances the simulated robot. Invented board values.

## Time of one tick

Time = instructions × 2 cycles / 72 MHz. The factor is an assumption for flash with two wait states,
chosen high; bench test B7 measures the real time. The longest tick found in each state:

| State | Instructions | Estimate |
|---|---|---|
| Motors off, standing ready | 37,720 | 1.05 ms |
| Balancing | 61,665 | 1.71 ms |
| Turning by 90° | 63,857 | 1.77 ms |
| Balancing, 32 bytes of commands in every tick | 64,791 | 1.80 ms |
| The same, with the fast data on at 50 frames a second (PR-19) | 67,235 | 1.87 ms |
| Turning by 90° with the fast data on | 65,280 | 1.81 ms |

The limit is 2.0 ms of the 5 ms (05-timing); the longest tick takes 1.87 ms. Where an average balancing
tick goes:

| Part | Instructions | Estimate |
|---|---|---|
| Soft-float arithmetic (attitude filter and control law) | 31,473 | 0.87 ms |
| Reading the sensor over its two wires | 17,483 | 0.49 ms |
| Everything else | 10,873 | 0.30 ms |

Nearly all of the sensor's share is the bus itself: 156 bits at 360 kHz (400 is the most it may have, Q35) take 0.43 ms, whatever the program does. If the
bench shows too little room, the chip's own I2C unit could do that on its own.

The main loop locks the tick out for at most 519 instructions (14 µs). From power-on to the first tick:
126 ms, without the bootloader.

## The bootloader and its watchdog

The watchdog resets the chip after 2.0 s without a feed. The longest times without one, with an image that fills its slot (112,128 B):

| While | Time, same estimate |
|---|---|
| checking an upload: hash and signature in one go | 0.33 s |
| checking the image at a reset: hash | 0.25 s |

## Size

| Program | Flash | Limit | Variables | Stack used |
|---|---|---|---|---|
| Firmware | 51,960 B | 112,128 B (one slot) | 4,724 B | 1,400 B |
| Bootloader | 19,760 B | 32,768 B | 1,064 B | not measured |

The chip has 49,152 B of RAM.
