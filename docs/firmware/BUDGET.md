# Time and size budget

Made by `python firmware/scripts/budget.py`; do not edit by hand. Measured on the linked programs
(`scripts/build_target.py`, `-Os`, soft float), run instruction by instruction on an emulated Cortex-M3 with a model
of the chip around it (`tests/target/`), while the program balances the simulated robot. Invented board values.

## Time of one tick

Time = instructions × 2 cycles / 72 MHz. The factor is an assumption for flash with two wait states,
chosen high; bench test B7 measures the real time. The longest tick found in each state:

| State | Instructions | Estimate |
|---|---|---|
| Motors off, standing ready | 44,169 | 1.23 ms |
| Balancing | 57,119 | 1.59 ms |
| Turning by 90° | 56,380 | 1.57 ms |
| Balancing, 32 bytes of commands in every tick | 58,960 | 1.64 ms |

The limit is 2.0 ms of the 5 ms (05-timing); the longest tick takes 1.64 ms. Where an average balancing
tick goes:

| Part | Instructions | Estimate |
|---|---|---|
| Reading the sensor over its two wires | 24,950 | 0.69 ms |
| Soft-float arithmetic (attitude filter and control law) | 20,868 | 0.58 ms |
| Everything else | 7,947 | 0.22 ms |

More than half of the sensor's share is waiting for the wires. If the bench shows too little room, the chip's own I2C
unit would shorten it.

The main loop locks the tick out for at most 365 instructions (10 µs). From power-on to the first tick:
126 ms, without the bootloader.

## Size

| Program | Flash | Limit | Variables | Stack used |
|---|---|---|---|---|
| Firmware | 29,844 B | 112,128 B (one slot) | 3,964 B | 1,008 B |
| Bootloader | 19,728 B | 32,768 B | 1,064 B | not measured |

The chip has 49,152 B of RAM.
