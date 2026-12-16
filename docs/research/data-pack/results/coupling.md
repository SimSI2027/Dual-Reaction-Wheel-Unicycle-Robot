# Couplings between leaning, pitching and turning

Made by `scripts/coupling.py`; do not edit by hand. Method and limits: see there.

25 runs, 3813 stretches of 0.15 s. Roll acceleration (deg/s²) per unit of each term:

| Gyro behind the wheels, ticks | Reaction wheels, A − B | Pitch rate × (A + B) | as ratio of inertias, `yaw` in body.py | Turn rate × drive speed | of body.py's | Turn rate × (A + B) |
|---|---|---|---|---|---|---|
| 0 | 0.58 ± 0.01 | +0.0079 ± 0.0019 | 0.28 | -0.099 ± 0.027 | 96 % | -0.0023 ± 0.0019 |
| 1 | 0.57 ± 0.01 | +0.0090 ± 0.0019 | 0.32 | -0.079 ± 0.028 | 77 % | -0.0023 ± 0.0020 |
| 2 | 0.58 ± 0.01 | +0.0096 ± 0.0020 | 0.34 | -0.083 ± 0.028 | 80 % | -0.0027 ± 0.0020 |
| 3 | 0.64 ± 0.01 | +0.0103 ± 0.0019 | 0.33 | -0.103 ± 0.027 | 90 % | -0.0026 ± 0.0019 |

- **Pitching with both reaction wheels spinning the same way pushes the body sideways**, with the sign mechanics says and 4 to 5 times its uncertainty. It asks for a ratio of 0.28 to 0.34; the mounting angle of 30° gives 0.63, body.py takes 0.6.
- **Turning while rolling pushes it to the outside**: 77 to 96 % of what body.py computes.
- Turning with both wheels spinning the same way should do next to nothing. It does.
