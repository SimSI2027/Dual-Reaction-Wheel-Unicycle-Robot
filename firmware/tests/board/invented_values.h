/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * INVENTED values for what was measured or is still open in board_config.h, so that the hardware
 * layer can run on a simulated chip (-DFW_INVENTED_BOARD). They are guesses,
 * chosen to exercise the code (one level each way, one sign each way) and to
 * fit the simulated robot of tests/model (sensor axes, encoder count). A
 * program built with them must never go onto the robot: its enable level may
 * be exactly the wrong one. board_config.h refuses them in a robot build.
 */
#ifndef INVENTED_VALUES_H
#define INVENTED_VALUES_H

#undef BOARD_FLY_ENABLE_ACTIVE
#undef BOARD_FLY_A_DIR_POSITIVE
#undef BOARD_FLY_B_DIR_POSITIVE
#undef BOARD_DRIVE_FWD_IS_CH1
#undef BOARD_FLY_A_ENCODER_SIGN
#undef BOARD_FLY_B_ENCODER_SIGN
#undef BOARD_DRIVE_ENCODER_SIGN
#undef BOARD_DRIVE_COUNTS_PER_TURN
#undef BOARD_WHEEL_RADIUS_MM
#undef BOARD_IMU_ROLL_AXIS
#undef BOARD_IMU_ROLL_SIGN
#undef BOARD_IMU_PITCH_AXIS
#undef BOARD_IMU_PITCH_SIGN
#undef BOARD_IMU_HEIGHT_MM
#undef BOARD_DRIVE_DIRECTION_SEEN
#undef BOARD_IMU_DELAY_US

#define BOARD_FLY_ENABLE_ACTIVE     0
#define BOARD_FLY_A_DIR_POSITIVE    1
#define BOARD_FLY_B_DIR_POSITIVE    0
#define BOARD_DRIVE_FWD_IS_CH1      1
#define BOARD_FLY_A_ENCODER_SIGN    1
#define BOARD_FLY_B_ENCODER_SIGN    (-1)
#define BOARD_DRIVE_ENCODER_SIGN    1
#define BOARD_DRIVE_COUNTS_PER_TURN 2356
#define BOARD_WHEEL_RADIUS_MM       75
#define BOARD_IMU_ROLL_AXIS         0
#define BOARD_IMU_ROLL_SIGN         1
#define BOARD_IMU_PITCH_AXIS        1
#define BOARD_IMU_PITCH_SIGN        (-1)
#define BOARD_IMU_HEIGHT_MM         200
#define BOARD_DRIVE_DIRECTION_SEEN  1
#define BOARD_IMU_DELAY_US          5000

#endif
