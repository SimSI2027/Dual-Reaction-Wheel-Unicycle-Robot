# Questions to the specification

Where `docs/firmware-spec/` is unclear, incomplete or contradicts itself (CLEANROOM.md, "How to work", 2). Each question has the
reading the code takes meanwhile, always the most conservative one. Answers come back as a reviewed change to the specification.

| # | Requirement | Question | Reading taken in the code |
|---|---|---|---|
| Q1 | CT-13, SF-14 | "0.5 s have passed with the opposed speed under 15": at 0.5 s, in any 0.5 s, or all of the first 0.5 s? | 100 ticks in a row with \|A − B\| < 30, anywhere in Starting. Replay R1 passes with it |
| Q2 | SF-9 | "starts more than 2.5 ms late": late against what? | The time from the data-ready edge to the first instruction of the step. The step's length is measured start to end and judged in the next step |
| Q3 | SF-10 | After a watchdog reset "the motors stay off": until when? SF-13 has no such check | **Answered** (owner, 2026-12-14): no start until the power was fully off; SF-10. Built: backup register 3 counts the watchdog resets since power-on |
| Q4 | SF-12 | "angles within 1°": of what? And roll near ±90° makes pitch noisy (finding 8) | Roll and pitch stay within 1.00° of where they were when the stillness began, wheels below 3, for 400 ticks after the stop |
| Q5 | 03 modes, HW-1, ST-3, SF-20 | Do a crystal that failed and an EEPROM that does not answer block starts? | **Answered** (owner): the crystal blocks (reason 27, flag 512), the EEPROM does not (built-in settings, flags 2 and 256, no saving) |
| Q6 | SF-16, SF-19, PR table | "lying still for 2 s": must it lie, or only be still? | Both: still for 2 s as in Q4 and more than 15° from the zeros. An upright robot is being held by somebody |
| Q7 | SF-8 | Is a pitch step across ±180° a jump? | No: the shortest way round the circle counts |
| Q8 | SF-8 | "unchanged for 20 samples": 20 equal samples or 20 repeats? | 20 equal samples in a row (19 repeats), the earlier of the two |
| Q9 | PR-3, H5 | "each followed by a valid frame that must be understood" cannot hold for every pair (finding 3) | The good frame is understood, or the damage and its start form another valid frame; then the next frame is understood. The five stop bytes in a row always stop |
| Q10 | 07-bootloader | Which slot may be a fallback; what does an empty journal mean; how many trial starts; what entry does the button give while its level is unknown (O3)? | **Answered** (owner; 07-bootloader): only a slot confirmed once, or the one on trial, is started; empty journal: update mode; three trial starts, one if the watchdog fired; the button is pressed = low (schematic), so button entry is on |
| Q11 | CLEANROOM, scan | The start-up names CMSIS uses for interrupt handlers are among the names the public notes quote from the original program | Own start-up code and vector table with our own handler names; the scan stays strict |
| Q12 | SF-13 (21) | "changed by less than 1.5° over the last 0.5 s": end to end, or anywhere in between? | Every sample of the last 0.5 s is within 1.50° of the present one |
| Q13 | PR-4, PR-5 | 0.5 s per frame does not fit a 34-byte frame sent byte by byte at 20 ms (finding 6) | **Answered** (owner): 0.2 s between two bytes, 1.5 s a frame (PR-4). `PP_GAP_TICKS`, `PP_FRAME_TICKS` |
| Q14 | PR-16 | How does a 2.x app read the flags from 32 up over Bluetooth? | **Answered** (owner): page 5, command `60` (PR-17). Built with the command and status-line modules (S3) |
| Q15 | PR-11, PR-3 | A settings frame with a wrong length byte or a non-digit: "refused, flag 128" or "broken frame"? | Both: dropped and counted as a link error, and flag 128 is raised |
| Q16 | SF-3, SF-4 | "a flywheel at 85 or more for 5 ticks": the same flywheel, or either? | Either: the faster of the two each tick. Trips no later than the other reading |
| Q17 | 02 back diagonals | 111° to 159° is "back, turning right" here; the app calls its frame at 134° `back_left`; never run on the robot | As the table says. To be checked on the robot before U3 |
| Q18 | 02 commands `22`, `23`; 06 ST-3; 02-protocol page 4 | The command table allows zeros up to 3° from the factory ones (roll 0 to 600, pitch −200 to 400), but a 1.x app takes a page 4 with a zero more than 2° off for another firmware (review finding 1) | Zeros within 2° everywhere (commands, calibration, stored records), as the work plan's T1 says. **For the owner**: keep 2°, or 3° and change the app |
| Q19 | 07 BL-4; Q5 | A trial image confirms itself only once "settings read". With no EEPROM (which Q5 allows) there is nothing to read | "Read" means the attempt is over, with or without an answer. Otherwise a robot with a broken EEPROM could never be updated |
