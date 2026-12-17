/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The bench program's chip side on the simulated register map (sim_chip.h),
 * as it goes onto the robot (FW_BENCH). Compiled twice: with BENCH_MOTORS
 * (build "push") and without (build "look").
 */
#include <setjmp.h>
#include <stdlib.h>
#include <string.h>

#include "bench.h"
#include "sim_chip.h"
#include "stm32f1/ticker.h"
#include "t.h"

#if !defined(FW_BENCH) || defined(FW_INVENTED_BOARD)
#error "this test is about the bench program, which is told nothing of what it is to find out"
#endif

static jmp_buf out_of_main;
static int loops;
static void one_loop(uint32_t ms);
#define main bench_main
#define bench_loop one_loop
#include "../../bench/main.c"
#undef bench_loop
#undef main
static void one_loop(uint32_t ms)
{
    if (loops-- <= 0) { longjmp(out_of_main, 1); }
    bench_loop(ms);
}

extern uint8_t serial_bt_in[SERIAL_BT_RX_SIZE];
extern uint16_t hal_adc_samples[16];
static unsigned rx_at;
static uint32_t ms;

static const int PWM[4] = {BOARD_FLY_A_PWM_PIN, BOARD_FLY_B_PWM_PIN, BOARD_DRIVE_PWM_FWD_PIN, BOARD_DRIVE_PWM_REV_PIN};

static bool quiet(void)
{
    bool ok = pin_driven(BOARD_FLY_ENABLE_PIN) == -1 && pin_driven(BOARD_DRIVE_ENABLE_PIN) == 0;
    for (int i = 0; i < 4; i++) { ok = ok && pin_driven(PWM[i]) == 0; }
    return ok;
}

static void power_on(uint32_t why)
{
    sim_power_on();
    *reg(RCC_CSR) = why;
    sensor.mem[0x3F] = 0x40; /* 1 g on z */
    for (int i = 0; i < 16; i++) { hal_adc_samples[i] = 2707; }
    rx_at = 0;
    ms = 0;
    loops = 3;
    if (setjmp(out_of_main) == 0) { (void)bench_main(); }
}

static void type(const char *s)
{
    for (; *s; s++) { serial_bt_in[rx_at] = (uint8_t)*s; rx_at = (rx_at + 1u) % SERIAL_BT_RX_SIZE; }
    *reg(DMA1_CNDTR(6)) = SERIAL_BT_RX_SIZE - rx_at;
}

static void ticks(int n)
{
    while (n-- > 0) {
        pass(360000);
        n_log = 0;
        hal_on_data_ready();
        for (int i = 0; i < 5; i++) {
            *reg(DMA1_CNDTR(7)) = 0;
            *reg(DMA1_CNDTR(4)) = 0;
            bench_loop(ms++);
        }
    }
}

static void starts_quiet(void)
{
    power_on(CSR_PORRSTF);
    CHECK(quiet());
    CHECK(first_write(GPIO_BSRR(PORT_B)) >= 0 && first_write(GPIO_BSRR(PORT_B)) < first_write(RCC_CFGR)); /* HW-9: safe before the clocks */
    CHECK(now_in(NVIC_ISER(1)) == (BIT(40 - 32) | BIT(54 - 32)) && now_in(IWDG_RLR) == 124);
    CHECK((now_in(USART_CR1(USART1_BASE)) & USART_RE) == 0); /* PR-2 */
    /* not one write on the way switched anything on */
    static write_t copy[4000];
    const int n = n_log;
    CHECK(n < 4000 * 100);
    int kept = 0;
    for (int i = 0; i < n && kept < 4000; i++) {
        if (log_[i].address == RCC_APB2ENR || (log_[i].address >= GPIO_BASE(0) && log_[i].address < GPIO_BASE(3)
            && log_[i].address != GPIO_BSRR(PORT_B))) { copy[kept++] = log_[i]; }
    }
    CHECK(kept > 10 && kept < 4000);
    for (int i = 0; i < kept; i++) {
        if (copy[i].address != GPIO_CRH(PORT_B)) { continue; }
        CHECK(((copy[i].value >> (4 * (14 - 8))) & 15u) == PIN_INPUT); /* PB14 stays an input */
    }
    CHECK_EQ(eeprom.writes_stored, 0);
    ticks(300);
    CHECK(quiet());
    type("eeprom\r");
    ticks(20);
    CHECK_EQ(eeprom.writes_stored, 0);
#ifndef BENCH_MOTORS
    CHECK(first_write(TIM_CCR(TIM1_BASE, 1)) < 0 && now_in(TIM_CR1(TIM1_BASE)) == 0 && now_in(TIM_CR1(TIM8_BASE)) == 0);
    type("enable 1\r"); ticks(5);
    type("pulse a 1 300\r"); ticks(5);
    for (int c = 10; c < 100; c++) {
        char line[20];
        snprintf(line, sizeof line, "go %d\r", c);
        type(line);
        ticks(30);
        CHECK(quiet());
    }
    CHECK(now_in(TIM_CR1(TIM1_BASE)) == 0 && now_in(TIM_CR1(TIM8_BASE)) == 0);
#endif
}

#ifdef BENCH_MOTORS
static void one(bench_motor_t m, int enable, int fly_dir_pin, int pwm_pin, uint32_t ccr, uint32_t want)
{
    static const bench_motor_t NONE = {BENCH_NONE, false, 0, 0};
    bench_motor_write(&NONE);
    CHECK(quiet());
    n_log = 0;
    bench_motor_write(&m);
    const bool fly = m.which != BENCH_DRIVE;
    CHECK_EQ(pin_driven(BOARD_FLY_ENABLE_PIN), fly ? enable : -1);
    CHECK_EQ(pin_driven(BOARD_DRIVE_ENABLE_PIN), fly ? 0 : 1);
    if (fly) { CHECK_EQ(pin_latch(fly_dir_pin), m.side); }
    for (int i = 0; i < 4; i++) { CHECK_EQ(pin_driven(PWM[i]), PWM[i] == pwm_pin ? 2 : 0); }
    CHECK_EQ(now_in(ccr), want);
    /* its duty is there before its pin, its pin before its enable */
    int duty_at = -1, enable_at = -1;
    for (int i = 0; i < n_log; i++) {
        if (log_[i].address == ccr && log_[i].value == want) { duty_at = i; }
        if (log_[i].address == GPIO_BSRR(PORT_B)) { enable_at = i; }
    }
    CHECK(duty_at >= 0 && enable_at > duty_at);
    bench_motor_write(&NONE);
    CHECK(quiet());
}

static void motors(void)
{
    power_on(CSR_PORRSTF);
    for (int side = 0; side < 2; side++) {
        for (uint8_t level = 0; level < 2; level++) {
            one((bench_motor_t){BENCH_A, side, 300, level}, level, BOARD_FLY_A_DIR_PIN, BOARD_FLY_A_PWM_PIN, TIM_CCR(TIM1_BASE, 1), 300);
            one((bench_motor_t){BENCH_B, side, 150, level}, level, BOARD_FLY_B_DIR_PIN, BOARD_FLY_B_PWM_PIN, TIM_CCR(TIM1_BASE, 4), 150);
        }
        one((bench_motor_t){BENCH_DRIVE, side, 600, 0}, 1, 0, side ? BOARD_DRIVE_PWM_FWD_PIN : BOARD_DRIVE_PWM_REV_PIN,
            TIM_CCR(TIM8_BASE, side ? 1 : 2), 600);
    }
    /* nonsense switches off */
    static const bench_motor_t BAD[] = {{BENCH_A, true, 301, 0}, {BENCH_A, true, 0, 0}, {BENCH_A, true, -300, 0}, {BENCH_A, true, 300, 2},
                                        {BENCH_DRIVE, true, 801, 0}, {BENCH_DRIVE, true, -5, 0}, {BENCH_NONE, true, 300, 1}, {(bench_which_t)7, true, 300, 1}};
    const bench_motor_t good = {BENCH_A, true, 300, 1};
    for (unsigned i = 0; i < sizeof BAD / sizeof BAD[0]; i++) {
        bench_motor_write(&good);
        CHECK(!quiet());
        bench_motor_write(&BAD[i]);
        CHECK(quiet());
    }
    /* the limit of its own: half a second, then off until it was let go */
    for (int i = 0; i < 100; i++) { bench_motor_write(&good); CHECK(!quiet()); }
    for (int i = 0; i < 1000; i++) { bench_motor_write(&good); CHECK(quiet()); }
    bench_motor_write(&BAD[6]);
    bench_motor_write(&good);
    CHECK(!quiet());
}

/* The whole way: typed lines in, pins out. The number is guessed: 180 pulse lines, and the steps between them are such that
   every one of the 90 numbers is right once. Returns the ticks with a motor on. */
static int guesses(void)
{
    int on = 0;
    type("enable 1\r\n");
    ticks(5);
    for (int c = 0; c < 180; c++) {
        char line[40];
        type("pulse b 1 250 100\r\n");
        ticks(3);
        snprintf(line, sizeof line, "go %d\r\n", 10 + c % 90);
        type(line);
        for (int i = 0; i < 63; i++) {
            ticks(1);
            if (quiet()) { continue; }
            on++;
            CHECK(pin_driven(BOARD_FLY_ENABLE_PIN) == 1 && pin_driven(BOARD_FLY_B_PWM_PIN) == 2 && pin_driven(BOARD_DRIVE_ENABLE_PIN) == 0);
        }
    }
    return on;
}

static void by_command(void)
{
    power_on(CSR_PORRSTF);
    const int on = guesses();
    CHECK(on >= 20 && on % 20 == 0); /* 100 ms each */
    power_on(CSR_PORRSTF | CSR_PINRSTF);
    CHECK(guesses() > 0);
    power_on(CSR_IWDGRSTF); /* reset by the watchdog: no push any more */
    CHECK_EQ(guesses(), 0);
    /* FABLE-S8, finding 3: and the reset button after it is not "switched off and on" */
    power_on(now_in(RCC_CSR) | CSR_PINRSTF);
    CHECK_EQ(guesses(), 0);
}

/* FABLE-S8, finding 2: half a second is half a second, also when the sensor's clock makes the steps longer than 5 ms. */
static void slow_steps(void)
{
    const bench_motor_t NONE = {BENCH_NONE, false, 0, 0}, GOOD[2] = {{BENCH_A, true, 300, 1}, {BENCH_DRIVE, false, 800, 0}};
    for (int i = 0; i < 2; i++) {
        for (uint32_t step_us = 4500; step_us <= 6900; step_us += 200) {
            power_on(CSR_PORRSTF);
            const uint32_t per_us = chip_clock_hz() / 1000000u;
            bench_motor_write(&GOOD[i]);
            const uint64_t from = cycles;
            uint64_t last_on = from;
            for (int k = 0; k < 400; k++) {
                last_on = quiet() ? last_on : cycles;
                pass(step_us * per_us);
                last_on = quiet() ? last_on : cycles;
                bench_motor_write(&GOOD[i]);
            }
            const uint32_t on_us = (uint32_t)((last_on - from) / per_us);
            CHECK(on_us >= 440000u && on_us < 500000u + step_us); /* off in the first step after it */
            CHECK(quiet());
            bench_motor_write(&NONE);
            bench_motor_write(&GOOD[i]);
            CHECK(!quiet()); /* let go once: a new push may run */
        }
    }
}
#endif

int main(void)
{
    starts_quiet();
#ifdef BENCH_MOTORS
    motors();
    by_command();
    slow_steps();
    return t_done("bench_push");
#else
    return t_done("bench_look");
#endif
}
