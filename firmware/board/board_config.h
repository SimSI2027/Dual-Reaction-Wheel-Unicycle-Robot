/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The one file that knows this board (docs/firmware-spec/01-hardware.md).
 * Only the hardware layer (firmware/hal, firmware/boot/boot_hal) includes it.
 *
 * OPEN POINTS: values marked BOARD_OPEN are not measured yet
 * (docs/firmware-spec/09-open-points.md, O1 to O12). A build for the robot
 * does not compile while one of them is open: a wrong enable level would turn
 * "motors off" into "motors on". They are closed one by one in S4, each by
 * its bench test, as a one-line change here.
 */
#ifndef BOARD_CONFIG_H
#define BOARD_CONFIG_H

#define BOARD_OPEN          (-1)          /* placeholder: not measured yet */
#define BOARD_PIN(port, n)  (((port) << 4) | (n))
#define PORT_A 0
#define PORT_B 1
#define PORT_C 2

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
#define BOARD_FLY_ENABLE_ACTIVE     BOARD_OPEN  /* O3: level (0 or 1) that enables the drivers. Bench test B3 */
#define BOARD_FLY_A_DIR_POSITIVE    BOARD_OPEN  /* O3: level of the direction pin for a positive command. B3 */
#define BOARD_FLY_B_DIR_POSITIVE    BOARD_OPEN  /* O3. B3 */

/* ---- Drive motor (HW-5): TIM8, 10 kHz, two half-bridge inputs ---- */
#define BOARD_DRIVE_PWM_FWD_PIN     BOARD_PIN(PORT_C, 6)   /* TIM8 channel 1 */
#define BOARD_DRIVE_PWM_REV_PIN     BOARD_PIN(PORT_C, 7)   /* TIM8 channel 2 */
#define BOARD_DRIVE_PWM_PERIOD      7200
#define BOARD_DRIVE_ENABLE_PIN      BOARD_PIN(PORT_B, 15)
#define BOARD_DRIVE_ENABLE_ACTIVE   BOARD_OPEN  /* O3. B3 */
#define BOARD_DRIVE_FWD_IS_CH1      BOARD_OPEN  /* O3: 1 if a duty on channel 1 makes the encoder count up. B3 */
#define BOARD_DRIVE_CMD_MAX         6000        /* O11: kept until the motor's rated voltage is known */

/* ---- Encoders (HW-7): 16-bit counters, read once per tick ---- */
#define BOARD_ENC_TIM4_PINS         BOARD_PIN(PORT_B, 6)   /* and PB7 */
#define BOARD_ENC_TIM5_PINS         BOARD_PIN(PORT_A, 0)   /* and PA1 */
#define BOARD_ENC_DRIVE_PINS        BOARD_PIN(PORT_A, 15)  /* and PB3: TIM2, partial remap 1, JTAG off */
#define BOARD_FLY_A_ENCODER_TIMER   BOARD_OPEN  /* O4: 4 or 5; flywheel B has the other one. B3, by hand */
#define BOARD_FLY_A_ENCODER_SIGN    BOARD_OPEN  /* O4: +1 or -1 so that the speed has the data pack's sign. B3 */
#define BOARD_FLY_B_ENCODER_SIGN    BOARD_OPEN  /* O4. B3 */
#define BOARD_DRIVE_ENCODER_SIGN    BOARD_OPEN  /* +1 or -1: forward counts up. B3 */
#define BOARD_DRIVE_COUNTS_PER_TURN BOARD_OPEN  /* O5: one wheel turn by hand */
#define BOARD_WHEEL_RADIUS_MM       BOARD_OPEN  /* O5: a ruler */

/* ---- Angle sensor: MPU6050, raw data only (HW-6) ---- */
#define BOARD_IMU_READY_PIN         BOARD_PIN(PORT_B, 12)  /* EXTI line 12, rising edge */
#define BOARD_IMU_SCL_PIN           BOARD_OPEN  /* O2: continuity test */
#define BOARD_IMU_SDA_PIN           BOARD_OPEN  /* O2 */
#define BOARD_IMU_ADDRESS           BOARD_OPEN  /* O8: 0x68 or 0x69; the driver tries both and checks register 0x75 */
#define BOARD_IMU_ROLL_AXIS         BOARD_OPEN  /* O6: sensor axis (0 x, 1 y, 2 z) about which the body rolls. B4 */
#define BOARD_IMU_ROLL_SIGN         BOARD_OPEN  /* O6: +1 or -1. B4 */
#define BOARD_IMU_PITCH_AXIS        BOARD_OPEN  /* O6. B4 */
#define BOARD_IMU_PITCH_SIGN        BOARD_OPEN  /* O6. B4 */
#define BOARD_IMU_HEIGHT_MM         BOARD_OPEN  /* O5: above the floor, for CT-3 */

/* ---- EEPROM, 24-series at device address 0xA0 (06-storage) ---- */
#define BOARD_EEPROM_SCL_PIN        BOARD_OPEN  /* O2 */
#define BOARD_EEPROM_SDA_PIN        BOARD_OPEN  /* O2 */
#define BOARD_EEPROM_ON_IMU_BUS     BOARD_OPEN  /* O2: 1 if it shares the sensor's bus (TM-5) */
#define BOARD_EEPROM_ADDRESS_BYTES  BOARD_OPEN  /* O7: 1 or 2, from the marking on the chip */

/* ---- Links ---- */
#define BOARD_BT_TX_PIN             BOARD_PIN(PORT_A, 2)   /* USART2, 9600 8N1 */
#define BOARD_BT_RX_PIN             BOARD_PIN(PORT_A, 3)
#define BOARD_USB_TX_PIN            BOARD_PIN(PORT_A, 9)   /* USART1, 115200 8N1; the receiver stays off (PR-2) */

/* ---- The rest ---- */
#define BOARD_BATTERY_ADC_CHANNEL   10                     /* PC0 */
#define BOARD_BATTERY_DIVIDER       11
#define BOARD_BUTTON_PIN            BOARD_PIN(PORT_A, 12)
#define BOARD_BUTTON_PRESSED        BOARD_OPEN  /* O3: level when pressed. Until known, the bootloader ignores the button */
#define BOARD_LED_PIN               BOARD_PIN(PORT_B, 13)
#define BOARD_WATCHDOG_RELOAD_MS    50                     /* O12: at 40 kHz; really 33 to 67 ms. B7 */

/* ---- Guard ---- */
#define BOARD_OPEN_COUNT \
    ((BOARD_FLY_ENABLE_ACTIVE == BOARD_OPEN) + (BOARD_FLY_A_DIR_POSITIVE == BOARD_OPEN) + (BOARD_FLY_B_DIR_POSITIVE == BOARD_OPEN) \
     + (BOARD_DRIVE_ENABLE_ACTIVE == BOARD_OPEN) + (BOARD_DRIVE_FWD_IS_CH1 == BOARD_OPEN) + (BOARD_FLY_A_ENCODER_TIMER == BOARD_OPEN) \
     + (BOARD_FLY_A_ENCODER_SIGN == BOARD_OPEN) + (BOARD_FLY_B_ENCODER_SIGN == BOARD_OPEN) + (BOARD_DRIVE_ENCODER_SIGN == BOARD_OPEN) \
     + (BOARD_DRIVE_COUNTS_PER_TURN == BOARD_OPEN) + (BOARD_WHEEL_RADIUS_MM == BOARD_OPEN) + (BOARD_IMU_SCL_PIN == BOARD_OPEN) \
     + (BOARD_IMU_SDA_PIN == BOARD_OPEN) + (BOARD_IMU_ADDRESS == BOARD_OPEN) + (BOARD_IMU_ROLL_AXIS == BOARD_OPEN) \
     + (BOARD_IMU_ROLL_SIGN == BOARD_OPEN) + (BOARD_IMU_PITCH_AXIS == BOARD_OPEN) + (BOARD_IMU_PITCH_SIGN == BOARD_OPEN) \
     + (BOARD_IMU_HEIGHT_MM == BOARD_OPEN) + (BOARD_EEPROM_SCL_PIN == BOARD_OPEN) + (BOARD_EEPROM_SDA_PIN == BOARD_OPEN) \
     + (BOARD_EEPROM_ON_IMU_BUS == BOARD_OPEN) + (BOARD_EEPROM_ADDRESS_BYTES == BOARD_OPEN) + (BOARD_BUTTON_PRESSED == BOARD_OPEN))

#if defined(FW_ROBOT_BUILD) && (BOARD_OPEN_COUNT > 0)
#error "board_config.h still has open points (09-open-points.md). No build for the robot until every one is measured."
#endif

#endif
