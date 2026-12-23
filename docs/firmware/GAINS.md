# Gains, zeros and features

The 15 gains of CT-16, five per settings page, as `core/settings.c` holds them. How they were found: [CONTROL.md](CONTROL.md).

No safety rule reads a gain: every limit of [04-safety](../firmware-spec/04-safety.md) is a constant. The built-in pages differ from
the pages of the robot's original settings, so that a 1.x tool written for those changes nothing. The bounds of the balance gains are half
to one and a half times the built-in value.

The table is **2.0.3's** (S25), and 2.0.4's, 2.1.0's and 2.1.1's: none changed a gain. 2.1.0 takes page 2's G, H and I times 1.2, 0.9 and 0.93 while it stands calmly ([CONTROL](CONTROL.md)). What changed on the way:

| | 1 G | 1 H | 1 I | 1 J | 1 K | 2 G | 2 H | 2 I | 2 J | 2 K | 3 J | 3 K |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2.0.0 | 400 | 500 | 350 | 300 | 30 | 602 | 910 | 375 | 1500 | 560 | 45 | 15 |
| 2.0.1 | 480 | 600 | 350 | 300 | 30 | 360 | 460 | 175 | 250 | 560 | 45 | 15 |
| 2.0.2 | 480 | 600 | 350 | 300 | 30 | 440 | 500 | 180 | 200 | 560 | 45 | 15 |
| **2.0.3** | **720** | **900** | **600** | **100** | **10** | **620** | **560** | **200** | **250** | **300** | **90** | **25** |

With page 2's gains go constants in `core/control.c` that no page shows: the commands under way (`PITCH_PAST_1`, `PITCH_PAST_2`, `PITCH_TORQUE`), the pitch trim's rate, the
command from which the slack is taken up. `python firmware/scripts/design_control.py --check` judges them together.

| Page | Slot | Gain | Unit | Built-in | Bounds |
|---|---|---|---|---|---|
| 1 | G | roll, lean | units/s² of A − B per degree | 720 | 360 to 1080 |
| 1 | H | roll, rate | units/s² per 10 °/s | 900 | 450 to 1350 |
| 1 | I | roll, opposed speed: brings A − B back to zero | units/s² per 100 units | 600 | 300 to 900 |
| 1 | J | how fast the roll loop follows the moving balance point | 0.01 per second | 100 | 0 to 800 |
| 1 | K | how fast the roll target follows the estimate (CT-14: at most 30) | 0.001 °/s | 10 | 0 to 30 |
| 2 | G | pitch, lean | PWM per degree | 620 | 310 to 930 |
| 2 | H | pitch, rate | PWM per 10 °/s | 560 | 280 to 840 |
| 2 | I | speed of the drive wheel itself, not of its motor | PWM per count per tick | 200 | 100 to 300 |
| 2 | J | position hold | PWM per 1000 counts | 250 | 0 to 500 |
| 2 | K | kick against static friction, motor torque aimed at | PWM | 300 | 0 to 900 |
| 3 | G | burst, turn-rate error | 1/s | 60 | 20 to 90 |
| 3 | H | heading hold acts beyond | 0.1° | 20 | 10 to 100 |
| 3 | I | common-speed bleed (CT-11); 1.5 times as much, between the bursts of a turn by angle 4 times *(2.0.3, CT-11, CT-12)* | units per second | 10 | 0 to 10 |
| 3 | J | turn rate of a burst (CT-12) | degrees per second | 90 | 10 to 90 |
| 3 | K | angle of a burst (CT-12) | degrees | 25 | 5 to 30 |

Two more settings belong to the drive belt (CT-18), on page 6. Like the gains they act at once, live in RAM until saved, and are reset with them.

| Page | Slot | Setting | Unit | Built-in | Bounds |
|---|---|---|---|---|---|
| 6 | G | slack of the belt, at the motor's encoder; 0 = no gentle push | 0.1 counts | 85 | 0 to 200 |
| 6 | H | largest change of the drive command | PWM per tick | 380 | 250 to 1000 |

After tightening the belt: turn the drive wheel by hand against its motor, robot off its wheel, and lower G to what is left. If unsure, leave it: in simulation
any value from 3 to 20 counts keeps as many robots standing; 0 does not, and below 8 the push gets harder again. H: between 300 and 450 about equally good. Higher, and fewer
robots of the older drive model stand; lower, and hard pushes are lost. **Keep G at 3 counts or more.** With 0 there is no gentle push, and no value of H is good for both drive models: of 500 simulated robots whose
sensor is 10 ms late, 380 keeps 480 (belt) and 498 (older drive), 1000 keeps 496 and 342; with the built-in pair it is 498 and 498. *(S7, with the gains 602 / 365 / 1339.)*

Zeros: roll 1.00 to 5.00, pitch −1.00 to 3.00 (within 2° of 3.00 and 1.00; see `firmware/QUESTIONS.md`, Q18).
Features (command `40`): bit 0 balance-point estimate, bit 1 heading hold, bit 2 common-speed bleed; all on after power-on.
