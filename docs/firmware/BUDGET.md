# Time and size budget

Made by `python firmware/scripts/budget.py`; do not edit by hand. **Partial** (work plan T14): the attitude filter
(T5) and the control law (T6) are stand-ins, and there is no hardware layer (T10) yet.

## Time

The firmware compiled for Cortex-M3 (`-Os`, soft float) and run on an emulated core, counting instructions. Time =
instructions × 2 cycles / 72 MHz. The factor is an assumption (flash wait states), chosen high;
bench test B7 measures the real time.

| Piece | Instructions | Estimate |
|---|---|---|
| Tick, motors off | 6,612 | 0.184 ms |
| Tick, motors on, one command frame | 6,973 | 0.194 ms |
| Tick, worst found (motors on, F2 frame, 32 received bytes of commands) | 11,019 | 0.306 ms |
| — of which the stand-in attitude filter | 4,240 | 0.118 ms |
| Status line (main loop, five a second) | 1,284 | 0.036 ms |

The tick's budget is 2.0 ms of its 5 ms (05-timing). The worst tick above uses 0.306 ms,
which leaves about 1.7 ms for the sensor read (0.5 ms bit-banged, less with the I2C
peripheral), the real filter and the control law.

Bootloader, at every start: SHA-256 of the image, 63,145 instructions a KB (112 ms for a 64 KB image at 72 MHz). One signature
check at the end of an update: 1,890,234 instructions (53 ms).

## Size

Linked with empty hardware calls. The C library's start-up code is included, the hardware layer is not.

| Program | Flash | RAM (static) | Limit (flash) |
|---|---|---|---|
| Firmware | 15,094 B | 1,720 B | 112,128 B (one slot) |
| Bootloader, without the update protocol (T8) | 16,236 B | 800 B | 32,768 B |
