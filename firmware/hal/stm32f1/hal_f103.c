/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * hal.h for the STM32F103RC, from RM0008, DS5792 and 01-hardware.
 *
 * The tick: the sensor's data-ready edge on PB12 raises EXTI line 12, whose
 * handler runs one control step. A 1 kHz timer of lower priority raises the
 * same line by software when the sensor has been silent for 6 ms, so there is
 * only ever one way into the step and it cannot interrupt itself.
 */
#include "hal.h"

#include <string.h>

#include "board_config.h"
#include "chip.h"
#include "eeprom.h"
#include "imu.h"
#include "regs.h"
#include "serial.h"
#include "wiring.h"

#define FLY_PWM_HZ        20000u
#define DRIVE_PWM_HZ      10000u
#define SILENT_US         6000u
#define TICK_US           5000u
#define BUTTON_TICKS      4u     /* 20 ms the same: a press or a release */

#define PRIO_TICK         2u
#define PRIO_MILLISECOND  3u

void app_tick(void); /* app/main.c */

static uint32_t fly_period, drive_period; /* timer counts: 3600 and 7200 at 72 MHz */
static uint16_t last_fly_a, last_fly_b, last_drive;
static volatile uint32_t milliseconds;
static volatile uint32_t last_start;      /* cycle counter at the start of the last tick */
static volatile bool silent;              /* this tick comes from the timer, not from the sensor */
static uint32_t start_delay_us;
static uint8_t sensor_address;
static bool sensor_ok, ticking;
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
    ticking = false;
    milliseconds = 0;
    found->clock_ok = chip_clock_crystal();
    cause = chip_take_reset_cause(); /* for a start without the bootloader; otherwise it has read and cleared them */
    found->reset_by_watchdog = cause.watchdog;
    found->power_on_reset = cause.power_on;

    set32(RCC_APB2ENR, APB2_AFIO | APB2_GPIO(PORT_A) | APB2_GPIO(PORT_B) | APB2_GPIO(PORT_C) | APB2_GPIO(PORT_D));
    set32(RCC_APB1ENR, APB1_TIM2 | APB1_TIM4 | APB1_TIM5 | APB1_TIM6);
    wr32(AFIO_MAPR, MAPR_JTAG_OFF | MAPR_TIM2_PARTIAL_1); /* frees PA15, PB3, PB4; serial-wire debug stays */

    motors_start();
    wiring_encoders_start();
    last_fly_a = last_fly_b = last_drive = 0;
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

static void priority(uint32_t irq, uint32_t level)
{
    const uint32_t shift = 8u * (irq & 3u) + 4u; /* this chip has the upper four bits */
    wr32(NVIC_PRIO_WORD(irq), (rd32(NVIC_PRIO_WORD(irq)) & ~(0xFu << shift)) | (level << shift));
}

void hal_start_tick(void)
{
    wr32(SCB_AIRCR, AIRCR_KEY | AIRCR_PRIGROUP_4_0);
    priority(IRQ_EXTI15_10, PRIO_TICK);
    priority(IRQ_TIM6, PRIO_MILLISECOND);

    wr32(AFIO_EXTICR(3), PORT_B); /* line 12 from port B, lines 13 to 15 unused */
    wr32(EXTI_RTSR, BIT(12));
    wr32(EXTI_PR, BIT(12));
    wr32(EXTI_IMR, BIT(12));

    wr32(TIM_PSC(TIM6_BASE), chip_clock_hz() / 1000000u - 1u);
    wr32(TIM_ARR(TIM6_BASE), 999);
    wr32(TIM_EGR(TIM6_BASE), TIM_UG);
    wr32(TIM_SR(TIM6_BASE), 0);
    wr32(TIM_DIER(TIM6_BASE), TIM_UIE);

    last_start = chip_cycles();
    ticking = true;
    chip_watchdog(BOARD_WATCHDOG_RELOAD_MS); /* SF-10: from here on only a complete tick feeds it */
    wr32(NVIC_ISER(IRQ_EXTI15_10 / 32u), BIT(IRQ_EXTI15_10 % 32u));
    wr32(NVIC_ISER(IRQ_TIM6 / 32u), BIT(IRQ_TIM6 % 32u));
    wr32(TIM_CR1(TIM6_BASE), TIM_CEN);
}

/* ---- interrupts (startup.c puts them into the vector table) ---- */

void hal_on_data_ready(void)
{
    const uint32_t now = chip_cycles(), gap_us = hal_cycles_to_us(now - last_start);
    wr32(EXTI_PR, BIT(12));
    last_start = now;
    /* Start to start, minus the 5 ms it should be: this also sees what masks the interrupt (SF-9, QUESTIONS Q2). */
    start_delay_us = gap_us > TICK_US ? gap_us - TICK_US : 0u;
    app_tick();
    silent = false;
}

void hal_on_millisecond(void)
{
    wr32(TIM_SR(TIM6_BASE), 0);
    milliseconds++;
    const uint32_t before = chip_lock(); /* the tick may start between the look and the act */
    if (ticking && hal_cycles_to_us(chip_cycles() - last_start) >= SILENT_US) {
        silent = true;
        wr32(EXTI_SWIER, BIT(12));
    }
    chip_unlock(before);
}

uint32_t hal_millis(void) { return milliseconds; }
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
    in->sample_new = sensor_ok && !silent && imu_read(&SENSOR_BUS, sensor_address, in->gyro, in->accel);
    const int16_t tim4 = counted(WIRING_TIM4, &last_fly_a, BOARD_FLY_A_ENCODER_TIMER == 4 ? BOARD_FLY_A_ENCODER_SIGN : BOARD_FLY_B_ENCODER_SIGN);
    const int16_t tim5 = counted(WIRING_TIM5, &last_fly_b, BOARD_FLY_A_ENCODER_TIMER == 4 ? BOARD_FLY_B_ENCODER_SIGN : BOARD_FLY_A_ENCODER_SIGN);
    in->enc_fly_a = BOARD_FLY_A_ENCODER_TIMER == 4 ? tim4 : tim5;
    in->enc_fly_b = BOARD_FLY_A_ENCODER_TIMER == 4 ? tim5 : tim4;
    in->enc_drive = counted(WIRING_DRIVE, &last_drive, BOARD_DRIVE_ENCODER_SIGN);
    in->battery_mv = wiring_battery_mv();
    in->start_delay_us = start_delay_us > 0xFFFFu ? 0xFFFFu : (uint16_t)start_delay_us;
    in->button_click = clicked();
}

static uint32_t duty(int32_t command, int32_t limit, uint32_t period, uint32_t full)
{
    uint32_t size = (uint32_t)(command < 0 ? -command : command);
    if (size > (uint32_t)limit) { size = (uint32_t)limit; }
    return period == full ? size : size * period / full; /* HW-1: the same share of the voltage at any clock */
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
    /* The command's sign is the data pack's: positive = the encoder counts down; one input at a time (HW-5). */
    const uint32_t drive = duty(m->drive, BOARD_DRIVE_CMD_MAX, drive_period, BOARD_DRIVE_PWM_PERIOD);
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
