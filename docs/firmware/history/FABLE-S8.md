# Session S8: why the item 4 build crashed on the emulated chip

2026-12-15. Software only: no robot, nothing flashed, no keys. Q25 confirmed by the owner ([QUESTIONS](../../../firmware/QUESTIONS.md)).

## 1. The crash: a fault of the chip model, not of the firmware

**Root cause.** Unicorn (the emulator) does not do by itself what a Cortex-M3 does when an interrupt comes: put away and clear the state of a running
conditional block (Thumb `IT`). `chip.py` starts a handler by setting registers, and until commit b56f794 it left that state as it was. The handler's first
instruction then counted as the interrupted program's conditional one.

**The crash, step by step** (commit 80cbef6 in a clean copy, balance test, interrupt 8888):

1. The main loop is in `memcpy`: `cmp; it eq; popeq {r4, pc}`. The `popeq` lies at `0x08010800`, on a 1 KB page, and there Unicorn ends a block. So the model can
   interrupt exactly between `it` and `popeq`, with the condition false. It is the only one of the 8888 interrupts that hit such a place.
2. The millisecond handler's first instruction, `push {r4, r5, r7, lr}`, is skipped.
3. Its last one, `pop {r4, r5, r7, pc}`, takes what happens to lie on the stack as the return address: a jump to `0x1f4`, the reported crash.

**Proof**, same balance test, program and model exchanged:

| Program | Chip model | Interrupts inside an IT block | Result |
|---|---|---|---|
| item 4 | old | 1 | crash in that one |
| item 4 | IT state cleared (b56f794) | 14 | passes, motor commands as on the PC to the last digit |
| today's | old | 0 | passes, by luck |
| today's | today's | 0 | passes |

**Other suspects, ruled out** (balance test with the RAM filled with other values and interrupts at other moments; item 4 and today's program, all pass):
stack depth (at most 1144 of 45068 bytes used; a tick on top of the millisecond handler is not emulated, but there is 40 times the room), uninitialised data,
stack alignment. Start-up and link script: nothing found.

**Is it still in today's code?** In the firmware: it never was. The real chip saves and clears the IT state at every interrupt (PM0056, EPSR). In the chip model: fixed in
b56f794, and the fix is right. But **no test showed that**: today's firmware has two IT blocks over a page (in `sup_step` and `eeprom_busy`) and the balance test hits neither, so it
passes with the old model too. Any change of the code's length can bring it back into play.

**Done:** `interrupted_condition()` in `test_target.py`, four checks with a program of ten instructions that always has the conditional instruction on a page.
The old model fails two of them, today's passes all.

All 74 checks pass on today's code.

## 2. Bench program, the motor pulse: what bounds it, and three findings

Read: `bench/bench.c`, `bench_motor.c`, `main.c`, `hal/stm32f1/chip.c`, `ticker.c`, `startup.c`. Findings 1 and 2 were reproduced on the emulated chip with `bench_push`, the third is from
reading. **No code changed**: the fixes below are for the next session (Opus), each with a host test that fails before it.

| Question | Answer |
|---|---|
| Power above 300 (reaction wheels) or 800 (drive)? | **No.** Checked when prepared and again at the pin driver, which takes one power per push and cannot change it while on |
| On after the link is lost? | **To its planned end, not beyond**: a push that was confirmed runs on (0.1 s of waiting, then at most its time). No new one can start without its number. There is no link check during a push |
| On after a reset? | **No.** The program starts with everything off and waits for a new `pulse` and `go` |
| On when the program hangs or faults? | A fault handler switches off at once. A hang, or a core that stands still: until the watchdog, 33 to 67 ms |
| On when the sensor falls silent? | Off in the next step, at most 7 ms after the last sample, plus the step itself |
| Longer than 500 ms? | **Yes, if the sensor's clock is slow**: finding 2 |

**Finding 1 (fix before F10 of the bench day): the drive wheel's steps of 100 can be climbed without a push.** `go()` raises `drive_most` when the number is typed, not when the motor was
on. Pushes of 500, 600 and 700 that ended with "not started, something was moving" (motor never on) let the first real push be 800. By the same line, so do dry runs with the battery off (from reading).
800 itself is never exceeded. *Fix:* delete the `drive_most` line in `go()`; in `judge_push()`, right after the "battery is off" return, add
`if (!fly && push.power > drive_most) { drive_most = push.power; }`. *Test:* three such refused starts, then `pulse d 1 600 100` must be refused; the same after a dry run.
**Until it is fixed:** on the bench day go up by 100 only after a push that really ran with the battery on.

**Finding 2 (small): time is counted in steps of the sensor, not in milliseconds.** 100 steps are 500 ms only at 5 ms a step. With edges 5.9 ms apart a push of 500 ms lasted 590 ms; the
limit is just under 700 ms, because the timer ends it after a gap of 6 to 7 ms. Both limits (`bench.c` and `bench_motor.c`) count the same steps, so the second does not help. A healthy
sensor is good to 1 %. *Fix:* in `bench_motor_write()` keep `chip_cycles()` from the moment of switching on and call `all_off()` once
`BENCH_MS_MOST * (chip_clock_hz() / 1000u)` cycles have passed, then stay off until asked for nothing, as with `BENCH_TICKS_MOST`. *Test:* `test_bench_chip.c` with steps of 5.9 ms.

**Finding 3 (small): the lockout after a watchdog reset ends with the reset button**, not only with "switched off and on" as the program says: `chip_take_reset_cause()` clears the flags, so
the next start no longer sees the watchdog's. No push starts by itself. *Fix:* in `bench/main.c` read `RCC_CSR` without clearing it; the chip clears it at power-on only. *Test:*
start with the watchdog's flag, start again with the button's flag added: `pulse` must be refused.

**Fixed in S9** ([S9-LOG](S9-LOG.md), step 0), each with a test that failed before it. The rule in bold above is no longer needed.

**Verdict for the bench day:** no way found for a push to run on without end or above its power limit. F10 only with finding 1 fixed, or by the rule in bold above.
