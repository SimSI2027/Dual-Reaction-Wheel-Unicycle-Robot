# The reworked firmware's state frames

| session | state frames | loop time max, first frame (us) | loop time max, last frame (us) | steps of the maximum (us) | telemetry frames per 200 ticks, median (min) | battery min..max (V) | imu missing |
|---|---|---|---|---|---|---|---|
| 2026-12-14-s3 | 634 | 3426 | 3425 | 1, 3, 7, 984 | 199 (199) | 24.79..25.03 | 0 |
| 2026-12-14-s4 | 2259 | 3423 | 3561 | 2, 5, 7, 50, 139, 983 | 199 (199) | 21.37..24.99 | 0 |
| 2026-12-14-s5 | 508 | 2457 | 3573 | 1, 2, 122, 990 | 199 (199) | 24.31..24.70 | 0 |
| 2026-12-16-a | 779 | 3470 | 3585 | 1, 10, 104 | 199 (199) | 24.33..24.59 | 0 |

The state frame is sent once a second while the motors are off, in place of one telemetry frame. Loop time max is the longest control step since power-on as the firmware measured it. Battery: readings above 20 V only (below that the board ran on USB power).
