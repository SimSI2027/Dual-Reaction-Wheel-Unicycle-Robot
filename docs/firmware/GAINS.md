# Gains, zeros and features

The 15 gains of CT-16, five per settings page, as `core/settings.c` holds them. How they were found: [CONTROL.md](CONTROL.md).

No safety rule reads a gain: every limit of [04-safety](../firmware-spec/04-safety.md) is a constant. The built-in pages differ from
the pages of the robot's original settings, so that a 1.x tool written for those changes nothing. The bounds of the balance gains are half
to one and a half times the built-in value.

| Page | Slot | Gain | Unit | Built-in | Bounds |
|---|---|---|---|---|---|
| 1 | G | roll, lean | units/s² of A − B per degree | 400 | 200 to 600 |
| 1 | H | roll, rate | units/s² per 10 °/s | 500 | 250 to 750 |
| 1 | I | roll, opposed speed: brings A − B back to zero | units/s² per 100 units | 350 | 150 to 600 |
| 1 | J | how fast the roll loop follows the moving balance point | 0.01 per second | 300 | 0 to 800 |
| 1 | K | how fast the roll target follows the estimate (CT-14: at most 30) | 0.001 °/s | 30 | 0 to 30 |
| 2 | G | pitch, lean | PWM per degree | 602 | 301 to 903 |
| 2 | H | pitch, rate | PWM per 10 °/s | 910 | 455 to 1365 |
| 2 | I | speed of the drive wheel itself, not of its motor | PWM per count per tick | 375 | 187 to 563 |
| 2 | J | position hold | PWM per 1000 counts | 1500 | 0 to 3000 |
| 2 | K | kick against static friction, motor torque aimed at | PWM | 560 | 0 to 900 |
| 3 | G | burst, turn-rate error | 1/s | 60 | 20 to 90 |
| 3 | H | heading hold acts beyond | 0.1° | 20 | 10 to 100 |
| 3 | I | common-speed bleed (CT-11) | units per second | 10 | 0 to 10 |
| 3 | J | turn rate of a burst (CT-12) | degrees per second | 45 | 10 to 45 |
| 3 | K | angle of a burst (CT-12) | degrees | 15 | 5 to 15 |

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
