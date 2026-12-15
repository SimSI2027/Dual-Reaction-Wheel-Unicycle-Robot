# Gains, zeros and features

The 15 gains of CT-16, five per settings page, as `core/settings.c` holds them. **The values and bounds are placeholders until the
control law is designed** (work plan T6); the slots and their meanings are what T6 builds on, and may still change there.

No safety rule reads a gain: every limit of [04-safety](../firmware-spec/04-safety.md) is a constant. The built-in pages differ from
the pages of the robot's original settings, so that a 1.x tool written for those changes nothing.

| Page | Slot | Gain | Unit | Built-in | Bounds |
|---|---|---|---|---|---|
| 1 | G | roll P: lean into reaction-wheel torque | PWM per degree | 600 | 0 to 5000 |
| 1 | H | roll D: lean rate | PWM per 100 counts of gyro | 40 | 0 to 1000 |
| 1 | I | roll I | PWM per degree second | 0 | 0 to 500 |
| 1 | J | differential speed P: steers (A − B) / 2 to zero | PWM per unit | 30 | 0 to 1000 |
| 1 | K | differential speed I | PWM per unit second | 5 | 0 to 500 |
| 2 | G | pitch P | PWM per degree | 1200 | 0 to 5000 |
| 2 | H | pitch D | PWM per 100 counts of gyro | 45 | 0 to 1000 |
| 2 | I | drive speed P | PWM per count per tick | 60 | 0 to 1000 |
| 2 | J | drive speed I | PWM per count | 10 | 0 to 500 |
| 2 | K | position hold P | PWM per 100 counts | 20 | 0 to 500 |
| 3 | G | heading P | PWM per degree | 20 | 0 to 1000 |
| 3 | H | heading D | PWM per 100 counts of gyro | 30 | 0 to 1000 |
| 3 | I | common-speed bleed (CT-11: at most 10) | units per second | 8 | 0 to 10 |
| 3 | J | turn rate of a burst (CT-12: at most 40) | degrees per second | 30 | 5 to 40 |
| 3 | K | angle of a burst (CT-12: at most 15) | degrees | 12 | 5 to 15 |

Zeros: roll 1.00 to 5.00, pitch −1.00 to 3.00 (within 2° of 3.00 and 1.00; see `firmware/QUESTIONS.md`, Q18).
Features (command `40`): bit 0 balance-point estimate, bit 1 heading hold, bit 2 common-speed bleed; all on after power-on.
