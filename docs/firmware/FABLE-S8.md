# Session S8: why the item 4 build crashed on the emulated chip

2026-12-15. Software only: no robot, nothing flashed, no keys. Q25 confirmed by the owner ([QUESTIONS](../../firmware/QUESTIONS.md)).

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
