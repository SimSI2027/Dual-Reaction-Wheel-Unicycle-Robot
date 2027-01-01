/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * hal.h for the STM32F103RC, from RM0008, DS5792 and 01-hardware.
 * The 5 ms rhythm is in ticker.c, the sensors' wiring in wiring.c.
 */
#include "hal.h"

#include <string.h>

#include "board_config.h"
#include "chip.h"
#include "eeprom.h"
#include "imu.h"
#include "regs.h"
#include "serial.h"
#include "ticker.h"
#include "wiring.h"

#define FLY_PWM_HZ        20000u
#define DRIVE_PWM_HZ      20000u      /* 3.7.0 (the owner, F28): 20 kHz, above what can be heard; 10 kHz until 3.6.0, and still by command 6B */
#define DRIVE_PWM_SLOW_HZ 10000u
#define BUTTON_TICKS      4u     /* 20 ms the same: a press or a release */

static uint32_t fly_period, drive_period; /* timer counts: 3600 each at 72 MHz (the drive: 7200 at 10 kHz) */
static bool drive_fast = true;
static uint16_t last_fly_a, last_fly_b, last_drive, last_edges;
static uint8_t sensor_address;
static bool sensor_ok;
static uint8_t button_same;
static bool button_down;

static void delay_ms(uint32_t ms) { while (ms-- > 0u) { chip_wait_us(1000); } }

/* ---- start ---- */

void hal_safe_state(void) { chip_safe_state(); }

static void pwm_timer(uint32_t t, uint32_t period)
{
    wr32(TIM_CR1(t), 0);
    wr32(TIM_PSC(t), 0);
    wr32(TIM_ARR(t), period - 1u);
    for (uint32_t ch = 1; ch <= 4u; ch++) { wr32(TIM_CCR(t, ch), 0); }
}

static void pwm_run(uint32_t t)
{
    wr32(TIM_EGR(t), TIM_UG); /* the zeros are in force before the outputs are */
    wr32(TIM_BDTR(t), BDTR_MOE);
    wr32(TIM_CR1(t), TIM_ARPE | TIM_CEN);
}

/* The PWM pins go from "held low" to the timers, whose duty is 0. The enables stay off. */
static void motors_start(void)
{
    fly_period = chip_clock_hz() / FLY_PWM_HZ;
    drive_fast = true;
    drive_period = chip_clock_hz() / DRIVE_PWM_HZ;
    set32(RCC_APB2ENR, APB2_TIM1 | APB2_TIM8);
    pwm_timer(TIM1_BASE, fly_period);
    wr32(TIM_CCMR1(TIM1_BASE), CCMR_PWM1_LOW);
    wr32(TIM_CCMR2(TIM1_BASE), CCMR_PWM1_HIGH);
    wr32(TIM_CCER(TIM1_BASE), CCER_CC1E | CCER_CC4E); /* HW-3: no complementary output */
    pwm_run(TIM1_BASE);
    pwm_timer(TIM8_BASE, drive_period);
    wr32(TIM_CCMR1(TIM8_BASE), CCMR_PWM1_LOW | CCMR_PWM1_HIGH);
    wr32(TIM_CCER(TIM8_BASE), CCER_CC1E | CCER_CC2E);
    pwm_run(TIM8_BASE);

    chip_pin_write(BOARD_FLY_A_DIR_PIN, false);
    chip_pin_mode(BOARD_FLY_A_DIR_PIN, PIN_OUT_2MHZ);
    chip_pin_write(BOARD_FLY_B_DIR_PIN, false);
    chip_pin_mode(BOARD_FLY_B_DIR_PIN, PIN_OUT_2MHZ);
    chip_pin_mode(BOARD_FLY_A_PWM_PIN, PIN_ALT_2MHZ);
    chip_pin_mode(BOARD_FLY_B_PWM_PIN, PIN_ALT_2MHZ);
    chip_pin_mode(BOARD_DRIVE_PWM_FWD_PIN, PIN_ALT_2MHZ);
    chip_pin_mode(BOARD_DRIVE_PWM_REV_PIN, PIN_ALT_2MHZ);
}

void hal_init(sup_boot_t *found)
{
    chip_reset_cause_t cause;

    memset(found, 0, sizeof *found);
    ticker_init();
    found->clock_ok = chip_clock_crystal();
    cause = chip_take_reset_cause(); /* for a start without the bootloader; otherwise it has read and cleared them */
    found->reset_by_watchdog = cause.watchdog;
    found->power_on_reset = cause.power_on;

    set32(RCC_APB2ENR, APB2_AFIO | APB2_GPIO(PORT_A) | APB2_GPIO(PORT_B) | APB2_GPIO(PORT_C) | APB2_GPIO(PORT_D));
    set32(RCC_APB1ENR, APB1_TIM2 | APB1_TIM4 | APB1_TIM5 | APB1_TIM6);
    wr32(AFIO_MAPR, MAPR_JTAG_OFF | MAPR_TIM2_PARTIAL_1); /* frees PA15, PB3, PB4; serial-wire debug stays */

    motors_start();
    wiring_encoders_start();
    last_fly_a = last_fly_b = last_drive = last_edges = 0;
    wiring_battery_start();
    serial_bt_start();
    serial_usb_start();

    chip_pin_write(BOARD_LED_PIN, false);
    chip_pin_mode(BOARD_LED_PIN, PIN_OUT_2MHZ);
    chip_pin_write(BOARD_BUTTON_PIN, BOARD_BUTTON_PRESSED == 0);
    chip_pin_mode(BOARD_BUTTON_PIN, PIN_INPUT_PULL);
    button_same = 0;
    button_down = true; /* held through the start: not a click */

    chip_pin_mode(BOARD_IMU_READY_PIN, PIN_INPUT);
    wiring_buses_start();
    sensor_ok = imu_init(&SENSOR_BUS, delay_ms, &sensor_address);
    found->sensor_ok = sensor_ok;
}

void hal_start_tick(void) { ticker_start(); }

uint32_t hal_millis(void) { return ticker_millis(); }
uint32_t hal_lock(void) { return chip_lock(); }
void     hal_unlock(uint32_t before) { chip_unlock(before); }

/* ---- the tick's inputs and outputs ---- */

static int16_t counted(int encoder, uint16_t *last, int sign)
{
    const uint16_t now = wiring_count(encoder);
    const int32_t change = (int16_t)(uint16_t)(now - *last); /* HW-7 */
    *last = now;
    return (int16_t)(sign < 0 ? (change == -32768 ? 32767 : -change) : change);
}

static bool clicked(void)
{
    const bool now = chip_pin_read(BOARD_BUTTON_PIN) == (BOARD_BUTTON_PRESSED != 0);
    if (now == button_down) { button_same = 0; return false; }
    if (++button_same < BUTTON_TICKS) { return false; }
    button_same = 0;
    button_down = now;
    return now;
}

void hal_read_inputs(hal_inputs_t *in)
{
    memset(in, 0, sizeof *in);
    /* A sensor that failed at the start may still be there; but the fault stays until power-off (SF-20). */
    in->sample_new = sensor_ok && !ticker_silent() && imu_read(&SENSOR_BUS, sensor_address, in->gyro, in->accel, &in->temperature);
    const int16_t tim4 = counted(WIRING_TIM4, &last_fly_a, BOARD_FLY_A_ENCODER_TIMER == 4 ? BOARD_FLY_A_ENCODER_SIGN : BOARD_FLY_B_ENCODER_SIGN);
    const int16_t tim5 = counted(WIRING_TIM5, &last_fly_b, BOARD_FLY_A_ENCODER_TIMER == 4 ? BOARD_FLY_B_ENCODER_SIGN : BOARD_FLY_A_ENCODER_SIGN);
    in->enc_fly_a = BOARD_FLY_A_ENCODER_TIMER == 4 ? tim4 : tim5;
    in->enc_fly_b = BOARD_FLY_A_ENCODER_TIMER == 4 ? tim5 : tim4;
    in->enc_drive = counted(WIRING_DRIVE, &last_drive, BOARD_DRIVE_ENCODER_SIGN);
    const uint16_t edges = ticker_false_edges();
    in->false_edge = edges != last_edges;
    last_edges = edges;
    in->battery_mv = wiring_battery_mv();
    const uint32_t start_delay_us = ticker_start_delay_us();
    in->start_delay_us = start_delay_us > 0xFFFFu ? 0xFFFFu : (uint16_t)start_delay_us;
    in->button_click = clicked();
}

static uint32_t duty(int32_t command, int32_t limit, uint32_t period, uint32_t full)
{
    uint32_t size = (uint32_t)(command < 0 ? -command : command);
    if (size > (uint32_t)limit) { size = (uint32_t)limit; }
    return period == full ? size : size * period / full; /* HW-1: the same share of the voltage at any clock */
}

/* 3.8.0 (F29, HW-5): at 20 kHz a small command moves the drive less than at 10. FLOWN, flight 12, file 00: standing, the wheel crept against its belt with
   900 to 1,000 at 20 kHz and with 500 to 670 at 10; at 0.27 m/s it took 2,112 for 1,920; and it stood rougher. One input is pulsed and the other is low (HW-5),
   so the current dies away between two pulses: at a small command it does not flow on, and the same share of the voltage then makes less of it the shorter the
   period is. So at 20 kHz a command counts half as much again up to DRIVE_KNEE; beyond it the addition shrinks evenly to nothing at DRIVE_WHOLE, the law's own
   bound (190 at 1,920, as flown), so that what the owner approved beyond it (7,000, a limit run's 7,200) is exactly that. At 10 kHz it is as it was. */
#define DRIVE_KNEE        512
#define DRIVE_WHOLE       6000
static int32_t at_20(int32_t command)
{
    const int32_t size = command < 0 ? -command : command;
    const int32_t more = size < DRIVE_KNEE ? size / 2 : size < DRIVE_WHOLE ? (DRIVE_KNEE / 2) * (DRIVE_WHOLE - size) / (DRIVE_WHOLE - DRIVE_KNEE) : 0;
    return command < 0 ? command - more : command + more;
}

void hal_write_motors(const sup_motor_out_t *m)
{
    /* Both levels are open points (O3): until they are measured there is no "on" at all. */
    const bool known = BOARD_FLY_ENABLE_ACTIVE != BOARD_OPEN && BOARD_FLY_A_DIR_POSITIVE != BOARD_OPEN
                       && BOARD_FLY_B_DIR_POSITIVE != BOARD_OPEN && BOARD_DRIVE_FWD_IS_CH1 != BOARD_OPEN;
    const bool on = m->enable && known;

    if (!on) { /* the enables first */
        if (BOARD_FLY_ENABLE_ACTIVE != BOARD_OPEN) { chip_pin_write(BOARD_FLY_ENABLE_PIN, BOARD_FLY_ENABLE_ACTIVE == 0); }
        chip_pin_write(BOARD_DRIVE_ENABLE_PIN, BOARD_DRIVE_ENABLE_ACTIVE == 0);
        wr32(TIM_CCR(TIM1_BASE, 1), 0);
        wr32(TIM_CCR(TIM1_BASE, 4), 0);
        wr32(TIM_CCR(TIM8_BASE, 1), 0);
        wr32(TIM_CCR(TIM8_BASE, 2), 0);
        return;
    }
    /* 3.7.0 (command 6B): the drive's PWM rate. The timer's period is preloaded and both compare values are written below in the same call, so the share of the
       voltage is the commanded one from the next period on. */
    if (m->drive_fast != drive_fast) {
        drive_fast = m->drive_fast;
        drive_period = chip_clock_hz() / (drive_fast ? DRIVE_PWM_HZ : DRIVE_PWM_SLOW_HZ);
        wr32(TIM_ARR(TIM8_BASE), drive_period - 1u);
    }
    /* The command's sign is the data pack's: positive = the encoder counts down; one input at a time (HW-5). */
    const uint32_t drive = duty(drive_fast ? at_20(m->drive) : m->drive, BOARD_DRIVE_CMD_MAX, drive_period, BOARD_DRIVE_PWM_PERIOD);
    const uint32_t forward = m->drive < 0 ? drive : 0u, backward = m->drive > 0 ? drive : 0u;
    const uint32_t fwd_ch = BOARD_DRIVE_FWD_IS_CH1 ? 1u : 2u, rev_ch = 3u - fwd_ch;
    if (forward == 0u) { wr32(TIM_CCR(TIM8_BASE, fwd_ch), 0); wr32(TIM_CCR(TIM8_BASE, rev_ch), backward); }
    else               { wr32(TIM_CCR(TIM8_BASE, rev_ch), 0); wr32(TIM_CCR(TIM8_BASE, fwd_ch), forward); }

    chip_pin_write(BOARD_FLY_A_DIR_PIN, (m->fly_a >= 0) == (BOARD_FLY_A_DIR_POSITIVE == 1));
    chip_pin_write(BOARD_FLY_B_DIR_PIN, (m->fly_b >= 0) == (BOARD_FLY_B_DIR_POSITIVE == 1));
    wr32(TIM_CCR(TIM1_BASE, 1), duty(m->fly_a, FLY_CMD_MAX, fly_period, BOARD_FLY_PWM_PERIOD));
    wr32(TIM_CCR(TIM1_BASE, 4), duty(m->fly_b, FLY_CMD_MAX, fly_period, BOARD_FLY_PWM_PERIOD));
    chip_pin_write(BOARD_DRIVE_ENABLE_PIN, BOARD_DRIVE_ENABLE_ACTIVE == 1);
    chip_pin_write(BOARD_FLY_ENABLE_PIN, BOARD_FLY_ENABLE_ACTIVE == 1);
}

/* ---- the rest ---- */

void     hal_watchdog_feed(void) { chip_watchdog_feed(); }
uint32_t hal_cycles(void) { return chip_cycles(); }
uint32_t hal_cycles_to_us(uint32_t cycles) { return cycles / (chip_clock_hz() / 1000000u); }
uint16_t hal_backup_read(uint8_t index) { return chip_backup_read(index); }
void     hal_backup_write(uint8_t index, uint16_t value) { chip_backup_write(index, value); }

uint16_t hal_bt_receive(uint8_t *dst, uint16_t max) { return serial_bt_receive(dst, max); }
bool     hal_bt_send(const uint8_t *data, uint16_t len) { return serial_bt_send(data, len); }
bool     hal_usb_send(const uint8_t *data, uint16_t len) { return serial_usb_send(data, len); }

int  hal_eeprom_read(uint16_t address, uint8_t *dst, uint16_t len) { return eeprom_read(&EEPROM_BUS, address, dst, len); }
int  hal_eeprom_write_chunk(uint16_t address, const uint8_t *src, uint8_t len) { return eeprom_write_chunk(&EEPROM_BUS, address, src, len); }
bool hal_eeprom_busy(void) { return eeprom_busy(&EEPROM_BUS); }

void hal_led(bool on) { chip_pin_write(BOARD_LED_PIN, on); }
void hal_reset(void) { chip_reset(); }
