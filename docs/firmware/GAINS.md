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
| 2 | G | pitch, lean | PWM per degree | 470 | 235 to 705 |
| 2 | H | pitch, rate | PWM per 10 °/s | 663 | 332 to 995 |
| 2 | I | drive speed | PWM per count per tick | 404 | 202 to 606 |
| 2 | J | position hold | PWM per 1000 counts | 1700 | 0 to 3400 |
| 2 | K | kick against static friction, motor torque aimed at | PWM | 600 | 0 to 900 |
| 3 | G | burst, turn-rate error | 1/s | 60 | 20 to 90 |
| 3 | H | heading hold acts beyond | 0.1° | 20 | 10 to 100 |
| 3 | I | common-speed bleed (CT-11) | units per second | 10 | 0 to 10 |
| 3 | J | turn rate of a burst (CT-12) | degrees per second | 45 | 10 to 45 |
| 3 | K | angle of a burst (CT-12) | degrees | 15 | 5 to 15 |

Zeros: roll 1.00 to 5.00, pitch −1.00 to 3.00 (within 2° of 3.00 and 1.00; see `firmware/QUESTIONS.md`, Q18).
Features (command `40`): bit 0 balance-point estimate, bit 1 heading hold, bit 2 common-speed bleed; all on after power-on.
