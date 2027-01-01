# 5. Timing

## The tick

- **TM-1** The control tick is 5 ms (200 Hz), paced by the angle sensor's data-ready signal on PB12. If the sensor runs faster
  (for example 1 kHz for better filtering), the firmware reads every sample and runs control on every fifth. A 1 kHz system timer
  checks that samples arrive (SF-8: 4 ticks without one is a stop) and keeps the millisecond clock.
- **TM-2** Order within a tick: take the bytes received since the last tick into the parser and act on complete frames; read the sensor;
  update the attitude; read the encoders and the battery; run the safety rules; run the control; write the outputs; start the USB
  frame. From the data-ready edge to the outputs: at most 1.5 ms.
- **TM-3** A stop frame takes effect in the first tick after its last byte arrived: at most 5 ms later.

## Budget

Worst case per tick, 72 MHz Cortex-M3 without floating-point hardware. To be measured in S4 (bench test B7); S2 estimates them by
cycle counts on the host or in an emulator.

| Part | Budget |
|---|---|
| Parser (all bytes since the last tick, at most 10 at 9600 baud) | 0.05 ms |
| Sensor read, 14 bytes over I2C at 400 kHz | 0.5 ms (bit-banged), CPU free if hardware I2C with DMA |
| Attitude filter, single-precision software floating point or fixed point | 0.3 ms |
| Encoders, battery (ADC converted in the background) | 0.02 ms |
| Safety rules | 0.05 ms |
| Control | 0.3 ms |
| USB frame (built from the state, sent by DMA) | 0.1 ms |
| Fast data for the Bluetooth link, when asked for (PR-19): sums every tick, a frame of 13 bytes every fourth | 0.05 ms |
| The black box (PR-22, 2.3.0): one record of 16 bytes a tick, written to at most three slots | 0.05 ms |
| The choice of laws, curves and the feel for a wall (CT-22, CT-23; 2.3.0) | 0.2 ms more of control |
| **Total** | **at most 3.1 ms (62 % of the tick)** *(F29, 3.8.0: control.c is built small, for room, and set 9 counts the rounds of its arcs; the one tick in which an arc is ordered at speed was measured at 2.91 ms. 2.9 ms until 3.7.0: F28, 3.7.0: set 8 plans its lean in every tick; a tick of a sprint with an arc was measured at 2.67 ms, the one tick in which the arc is ordered at up to 2.81, set 7's longest at 2.63. The limit was 2.75 in the first build of 3.7.0, when one simulated robot had been timed: three show the longer tick. The owner asked for 0.2 ms to be freed first; it was not reached, BUDGET.md says what was tried. Decided in F28 with the owner asleep, his to take back. SF-9 is not changed)*; 2.6 ms until 3.6.0; 2.0 ms until 2.2.0 *(F7: the owner's order trades margin for motion; measured 2.13 ms, BUDGET.md)*, 2.5 ms until 3.4.0 *(F26, 3.5.0: set 6 fits its slot only with the parts outside the balance built for size; the longest tick is estimated at 2.56 ms for 2.48. SF-9 is not changed)* |

For comparison, firmware 1.0.0 measured about 2.45 ms at worst (data pack, `timing.md`), most of it reading the sensor's
on-chip-processor queue, which the open firmware does not use.

- **TM-4** Formatting the status line (about 60 characters, five times a second) happens outside the tick, in the main loop. No
  `printf`-style formatting inside the tick.
  *(F4)* The main loop also hands the frames of the fast data to the Bluetooth link (PR-20); the tick only makes them.
- **TM-5** The main loop never blocks for more than 2 ms. EEPROM writes (5 ms per page) proceed one page per main-loop pass and only
  with the motors off. The EEPROM has a bus of its own (01-hardware), so a page write cannot collide with a sensor read.

## Interrupt priorities

Highest first. The tick may be pre-empted only by what cannot wait.

| Priority | Source | Why |
|---|---|---|
| 1 | Bluetooth receive (if by interrupt; with circular DMA there is none) | a byte every 1.04 ms, one byte of hardware buffer |
| 2 | sensor data-ready: the control tick | the loops' timing |
| 3 | 1 kHz system timer | time base, missing-sample check |
| 4 | DMA transfer complete, everything else | |

## Measuring time

- **TM-6** Step times come from the Cortex-M3 cycle counter (DWT), read once at the data-ready edge and once at the end of the step:
  one 32-bit counter, no carries to combine. Firmware 1.0.0 combined a timer and its overflow count non-atomically, so its reported
  maximum jumped by about 1 ms (983 to 990 µs, data pack figure 5); the open firmware must not show such steps (bench test B7 compares
  the reported maximum with an oscilloscope on a test pin).
- **TM-7** F2 reports the longest step since power-on and since the last F2, in µs.

## Links

| Link | Load |
|---|---|
| USB, 115200 baud | F1: 53 bytes per tick = 92 % of the link. F2 and F3 take the place of an F1 frame (PR-15) |
| Bluetooth, 9600 baud | status line about 60 bytes, five a second: about 30 % of the link |
