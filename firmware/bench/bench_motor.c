/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Between two pushes every pin is as chip_safe_state() leaves it: PWM pins low,
 * the drive's enable off, the reaction wheels' enable not driven at all, as
 * after a reset, because its level is what is being looked for (O3). A push
 * gives one PWM pin to its timer and one enable its level, and takes both back.
 */
#include "bench_motor.h"

#include "board_config.h"
#include "stm32f1/chip.h"
#include "stm32f1/regs.h"

static int on_ticks;
static uint32_t on_since; /* chip_cycles() */

static void timer(uint32_t t, uint32_t hz, uint32_t ccmr1, uint32_t ccmr2, uint32_t outputs)
{
    wr32(TIM_CR1(t), 0);
    wr32(TIM_PSC(t), 0);
    wr32(TIM_ARR(t), chip_clock_hz() / hz - 1u);
    for (uint32_t ch = 1; ch <= 4u; ch++) { wr32(TIM_CCR(t, ch), 0); }
    wr32(TIM_CCMR1(t), ccmr1);
    wr32(TIM_CCMR2(t), ccmr2);
    wr32(TIM_CCER(t), outputs); /* HW-3: no complementary output */
    wr32(TIM_EGR(t), TIM_UG);
    wr32(TIM_BDTR(t), BDTR_MOE);
    wr32(TIM_CR1(t), TIM_ARPE | TIM_CEN);
}

static void all_off(void)
{
    chip_pin_mode(BOARD_FLY_ENABLE_PIN, PIN_INPUT);
    chip_pin_write(BOARD_DRIVE_ENABLE_PIN, BOARD_DRIVE_ENABLE_ACTIVE == 0);
    for (uint32_t ch = 1; ch <= 4u; ch++) {
        wr32(TIM_CCR(TIM1_BASE, ch), 0);
        wr32(TIM_CCR(TIM8_BASE, ch), 0);
    }
    static const int PWM[4] = {BOARD_FLY_A_PWM_PIN, BOARD_FLY_B_PWM_PIN, BOARD_DRIVE_PWM_FWD_PIN, BOARD_DRIVE_PWM_REV_PIN};
    for (int i = 0; i < 4; i++) {
        chip_pin_write(PWM[i], false);
        chip_pin_mode(PWM[i], PIN_OUT_2MHZ);
    }
}

void bench_motor_init(void)
{
    set32(RCC_APB2ENR, APB2_TIM1 | APB2_TIM8);
    timer(TIM1_BASE, 20000u, CCMR_PWM1_LOW, CCMR_PWM1_HIGH, CCER_CC1E | CCER_CC4E);
    timer(TIM8_BASE, 10000u, CCMR_PWM1_LOW | CCMR_PWM1_HIGH, 0, CCER_CC1E | CCER_CC2E);
    chip_pin_write(BOARD_FLY_A_DIR_PIN, false);
    chip_pin_mode(BOARD_FLY_A_DIR_PIN, PIN_OUT_2MHZ);
    chip_pin_write(BOARD_FLY_B_DIR_PIN, false);
    chip_pin_mode(BOARD_FLY_B_DIR_PIN, PIN_OUT_2MHZ);
    on_ticks = 0;
    all_off();
}

static uint32_t duty(int power, uint32_t hz, uint32_t full) { return (uint32_t)power * (chip_clock_hz() / hz) / full; }

void bench_motor_write(const bench_motor_t *m)
{
    const bool fly = m->which == BENCH_A || m->which == BENCH_B;
    const bool asked = fly ? m->power > 0 && m->power <= BENCH_FLY_MOST && m->fly_enable <= 1u
                           : m->which == BENCH_DRIVE && m->power > 0 && m->power <= BENCH_DRIVE_MOST;
    if (!asked) {
        on_ticks = 0;
        all_off();
        return;
    }
    /* By the steps, and by the clock: the sensor gives the steps, and one that runs slow makes them longer. */
    if (on_ticks > 0 && chip_cycles() - on_since >= BENCH_MS_MOST * (chip_clock_hz() / 1000u)) { on_ticks = BENCH_TICKS_MOST; }
    if (on_ticks >= BENCH_TICKS_MOST) {
        all_off();
        return;
    }
    if (on_ticks++ > 0) { return; } /* on already: a push has one power from beginning to end */
    on_since = chip_cycles();
    all_off();
    if (fly) {
        const bool a = m->which == BENCH_A;
        chip_pin_write(a ? BOARD_FLY_A_DIR_PIN : BOARD_FLY_B_DIR_PIN, m->side);
        wr32(TIM_CCR(TIM1_BASE, a ? 1u : 4u), duty(m->power, 20000u, BOARD_FLY_PWM_PERIOD));
        chip_pin_mode(a ? BOARD_FLY_A_PWM_PIN : BOARD_FLY_B_PWM_PIN, PIN_ALT_2MHZ);
        chip_pin_write(BOARD_FLY_ENABLE_PIN, m->fly_enable == 1u);
        chip_pin_mode(BOARD_FLY_ENABLE_PIN, PIN_OUT_2MHZ);
    } else {
        wr32(TIM_CCR(TIM8_BASE, m->side ? 1u : 2u), duty(m->power, 10000u, BOARD_DRIVE_PWM_PERIOD));
        chip_pin_mode(m->side ? BOARD_DRIVE_PWM_FWD_PIN : BOARD_DRIVE_PWM_REV_PIN, PIN_ALT_2MHZ);
        chip_pin_write(BOARD_DRIVE_ENABLE_PIN, BOARD_DRIVE_ENABLE_ACTIVE == 1);
    }
}
