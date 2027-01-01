/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The one file that knows this board (docs/firmware-spec/01-hardware.md).
 * Only the hardware layer (firmware/hal, firmware/boot/boot_hal_f103.c) and
 * app/main.c, which passes the sensor's mounting on, include it.
 *
 * OPEN POINTS: values marked BOARD_OPEN are not measured yet
 * (docs/firmware-spec/09-open-points.md, O1 to O12). A build for the robot
 * does not compile while one of them is open: a wrong enable level would turn
 * "motors off" into "motors on". They are closed one by one in S4, each by
 * its bench test, as a one-line change here. The values measured at bench day 1
 * are from 09-open-points, "Measured on the robot".
 */
#ifndef BOARD_CONFIG_H
#define BOARD_CONFIG_H

#define BOARD_OPEN          (-99)         /* placeholder: not measured yet. Not -1: that is a value some signs will have */
#define BOARD_PIN(port, n)  (((port) << 4) | (n))
#define PORT_A 0
#define PORT_B 1
#define PORT_C 2
#define PORT_D 3

/* ---- MCU and clock (HW-1) ---- */
#define BOARD_HSE_HZ                8000000   /* O1: assumed; measured at every boot against the internal oscillator, +-3 % */
#define BOARD_SYSCLK_HZ             72000000  /* crystal x 9 */
#define BOARD_SYSCLK_FALLBACK_HZ    64000000  /* internal oscillator / 2 x 16; flag 512 */

/* ---- Flywheel motors (HW-4): TIM1, 20 kHz ---- */
#define BOARD_FLY_A_PWM_PIN         BOARD_PIN(PORT_A, 8)   /* TIM1 channel 1 */
#define BOARD_FLY_B_PWM_PIN         BOARD_PIN(PORT_A, 11)  /* TIM1 channel 4 */
#define BOARD_FLY_PWM_PERIOD        3600                   /* counts at 72 MHz; 3200 at 64 MHz, commands scaled */
#define BOARD_FLY_A_DIR_PIN         BOARD_PIN(PORT_C, 1)
#define BOARD_FLY_B_DIR_PIN         BOARD_PIN(PORT_C, 2)
#define BOARD_FLY_ENABLE_PIN        BOARD_PIN(PORT_B, 14)
#define BOARD_FLY_ENABLE_ACTIVE     0           /* low = enabled (measured 2026-12-16) */
#define BOARD_FLY_A_DIR_POSITIVE    0           /* level of the direction pin for a positive command (measured 2026-12-16) */
#define BOARD_FLY_B_DIR_POSITIVE    0           /* measured 2026-12-16 */

/* ---- Drive motor (HW-5): TIM8, 20 kHz (10 kHz until 3.6.0, and by command 6B), two half-bridge inputs ---- */
#define BOARD_DRIVE_PWM_FWD_PIN     BOARD_PIN(PORT_C, 6)   /* TIM8 channel 1 */
#define BOARD_DRIVE_PWM_REV_PIN     BOARD_PIN(PORT_C, 7)   /* TIM8 channel 2 */
#define BOARD_DRIVE_PWM_PERIOD      7200
#define BOARD_DRIVE_ENABLE_PIN      BOARD_PIN(PORT_B, 15)
#define BOARD_DRIVE_ENABLE_ACTIVE   1           /* high = enabled (schematic); the board pulls it low. Confirmed by B3 */
#define BOARD_DRIVE_FWD_IS_CH1      1           /* 1: a duty on channel 1 makes the encoder count up, with the sign below (measured 2026-12-16; provisional like that sign) */
/* O11 (the motor's rated voltage is not known): the law keeps 6,000 of 7,200 (fw_defs.h, DRIVE_CMD_MAX). The owner's approvals go beyond it: up to 7,000 only to
   catch a fall (F27, 3.6.0) and for what a limit run plans (F28, 3.7.0); the core bounds every command at DRIVE_CMD_CATCH. Until 3.6.0 this limit was 6,000: the driver
   cut every command there, so on the chip 3.6.0's catch never had its 7,000 (found in F28 on the emulated chip; the simulations, which have no driver, had it).
   3.8.0 (the owner, F29: "LIMIT RUNS only ...: the drive's command up to 7,200"): all of it, the output high without a gap. The core gives more than 7,000 only in
   a limit run under set 9, for 200 ticks at most (SF-5). Whether this driver holds a duty of 100 % for a second is not measured (O11): flight 13 finds it. */
#define BOARD_DRIVE_CMD_MAX         7200

/* ---- Encoders (HW-7): 16-bit counters, read once per tick ---- */
#define BOARD_ENC_TIM4_PINS         BOARD_PIN(PORT_B, 6)   /* and PB7 */
#define BOARD_ENC_TIM5_PINS         BOARD_PIN(PORT_A, 0)   /* and PA1 */
#define BOARD_ENC_DRIVE_PINS        BOARD_PIN(PORT_A, 15)  /* and PB3: TIM2, partial remap 1, JTAG off */
#define BOARD_FLY_A_ENCODER_TIMER   4           /* schematic; reaction wheel B is on TIM5. Confirmed 2026-12-16 */
#define BOARD_FLY_A_ENCODER_SIGN    (-1)        /* so that the speed has the data pack's sign (measured 2026-12-16) */
#define BOARD_FLY_B_ENCODER_SIGN    (-1)        /* measured 2026-12-16 */
#define BOARD_DRIVE_ENCODER_SIGN    (-1)        /* forward counts up (measured 2026-12-16; provisional: one roll by hand contradicted it) */
#define BOARD_DRIVE_DIRECTION_SEEN  BOARD_OPEN  /* 1 once the sign above was seen right with the motors off: rolled forward, it counts up (BENCH-DAY-2) */
#define BOARD_DRIVE_COUNTS_PER_TURN BOARD_OPEN  /* O5: one wheel turn by hand */
#define BOARD_WHEEL_RADIUS_MM       BOARD_OPEN  /* O5: a ruler */

/* ---- Angle sensor: MPU6050, raw data only (HW-6) ---- */
#define BOARD_IMU_READY_PIN         BOARD_PIN(PORT_B, 12)  /* EXTI line 12, rising edge */
#define BOARD_IMU_SCL_PIN           BOARD_PIN(PORT_B, 10)  /* I2C2 (schematic) */
#define BOARD_IMU_SDA_PIN           BOARD_PIN(PORT_B, 11)  /* I2C2 (schematic) */
#define BOARD_IMU_ADDRESS           0x68        /* AD0 tied low (schematic); the driver still checks register 0x75 */
#define BOARD_IMU_ROLL_AXIS         1           /* sensor axis (0 x, 1 y, 2 z) about which the body rolls (measured 2026-12-16) */
#define BOARD_IMU_ROLL_SIGN         (-1)        /* measured 2026-12-16 */
#define BOARD_IMU_PITCH_AXIS        0           /* measured 2026-12-16 */
#define BOARD_IMU_PITCH_SIGN        (-1)        /* measured 2026-12-16 */
#define BOARD_IMU_HEIGHT_MM         BOARD_OPEN  /* O5: above the floor, for CT-3 */
#define BOARD_IMU_MISFIT_ROLL_CD    249         /* 0.01 deg: the accelerometer's upright against the gyro's. Bench day 6 (data pack results/turning.md): 2.0, 2.2, 2.5, and 220 until 2.7.0. Flights 1 to 3 (F12, results/restless.md): every turn left about 0.5 per cent of its angle in the pitch (the three days' mean; flight 3 alone: 0.7), 0.29 deg more of this. Not learnt */
#define BOARD_IMU_MISFIT_PITCH_CD   (-119)      /* the same front to back. Bench day 6: -0.6, -0.5, -0.5, and -50 until 2.7.0. Flights 1 to 3: every turn left 1.2 per cent of its angle in the roll (0.5, 1.3 and 1.6 on the three days), 0.69 deg more of this. What a day's sensor still differs by, the filter learns (CT-26) */
#define BOARD_IMU_DELAY_US          BOARD_OPEN  /* how late the sensor is at its worst, computed from its settings (scripts/delay_budget.py) and proven in simulation (scripts/delay_proof.py). Nothing computes with it: it is a gate */
#define BOARD_IMU_DELAY_US_MOST     10000       /* more, and the balance law has too little margin (CONTROL.md): no build for the robot */

/* ---- EEPROM, 24-series, on a bit-banged bus of its own (06-storage) ---- */
#define BOARD_EEPROM_SCL_PIN        BOARD_PIN(PORT_B, 4)   /* found in the program on the robot; needs JTAG off */
#define BOARD_EEPROM_SDA_PIN        BOARD_PIN(PORT_D, 2)
#define BOARD_EEPROM_ADDRESS        0x50        /* 7-bit (0xA0) */
#define BOARD_EEPROM_ADDRESS_BYTES  2           /* high byte first (ST-2) */
#define BOARD_EEPROM_ON_IMU_BUS     0           /* TM-5: a page write cannot collide with a sensor read */

/* ---- Links ---- */
#define BOARD_BT_TX_PIN             BOARD_PIN(PORT_A, 2)   /* USART2, 9600 8N1 */
#define BOARD_BT_RX_PIN             BOARD_PIN(PORT_A, 3)
#define BOARD_USB_TX_PIN            BOARD_PIN(PORT_A, 9)   /* USART1, 115200 8N1; the receiver stays off (PR-2) */

/* ---- The rest ---- */
#define BOARD_BATTERY_ADC_CHANNEL   10                     /* PC0 */
#define BOARD_BATTERY_DIVIDER       11
#define BOARD_BUTTON_PIN            BOARD_PIN(PORT_A, 12)
#define BOARD_BUTTON_PRESSED        0           /* pressed = low (schematic); the board pulls it high */
#define BOARD_LED_PIN               BOARD_PIN(PORT_B, 13)
#define BOARD_WATCHDOG_RELOAD_MS    50                     /* O12: at 40 kHz; really 33 to 67 ms. B7 */

/* ---- Guard ---- */
#ifdef FW_INVENTED_BOARD
#ifdef FW_ROBOT_BUILD
#error "invented board values in a build for the robot"
#endif
#include "board/invented_values.h" /* tests/board: for the simulated chip only */
#endif

#define BOARD_OPEN_COUNT \
    ((BOARD_FLY_ENABLE_ACTIVE == BOARD_OPEN) + (BOARD_FLY_A_DIR_POSITIVE == BOARD_OPEN) + (BOARD_FLY_B_DIR_POSITIVE == BOARD_OPEN) \
     + (BOARD_DRIVE_FWD_IS_CH1 == BOARD_OPEN) \
     + (BOARD_FLY_A_ENCODER_SIGN == BOARD_OPEN) + (BOARD_FLY_B_ENCODER_SIGN == BOARD_OPEN) + (BOARD_DRIVE_ENCODER_SIGN == BOARD_OPEN) \
     + (BOARD_DRIVE_COUNTS_PER_TURN == BOARD_OPEN) + (BOARD_WHEEL_RADIUS_MM == BOARD_OPEN) + (BOARD_IMU_ROLL_AXIS == BOARD_OPEN) \
     + (BOARD_IMU_ROLL_SIGN == BOARD_OPEN) + (BOARD_IMU_PITCH_AXIS == BOARD_OPEN) + (BOARD_IMU_PITCH_SIGN == BOARD_OPEN) \
     + (BOARD_IMU_HEIGHT_MM == BOARD_OPEN) + (BOARD_DRIVE_DIRECTION_SEEN == BOARD_OPEN) + (BOARD_IMU_DELAY_US == BOARD_OPEN))

#if defined(FW_ROBOT_BUILD) && (BOARD_OPEN_COUNT > 0)
#error "board_config.h still has open points (09-open-points.md). No build for the robot until every one is measured."
#endif
#if defined(FW_ROBOT_BUILD) && BOARD_OPEN_COUNT == 0 && (BOARD_DRIVE_DIRECTION_SEEN != 1 || BOARD_IMU_DELAY_US < 0 || BOARD_IMU_DELAY_US > BOARD_IMU_DELAY_US_MOST)
#error "NO GO: the drive's direction was not confirmed, or the angle sensor is too late (09-open-points.md)."
#endif

#endif
