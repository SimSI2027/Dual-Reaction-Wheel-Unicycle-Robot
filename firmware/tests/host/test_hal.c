/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * H4: the hardware layer on a simulated register map (sim_chip.h), with the
 * real firmware core behind it. Enables off before any clock change; the
 * watchdog's reset path; the hardware faults; what reaches the motor pins and
 * what does not. Built with invented board values (tests/board).
 */
#include <string.h>

#include "sim_chip.h"
#include "fw_tick.h"
#include "hal.h"
#include "stm32f1/chip.h"
#include "stm32f1/serial.h"
#include "stm32f1/ticker.h"
#include "t.h"

extern uint8_t serial_bt_in[SERIAL_BT_RX_SIZE];
extern uint16_t hal_adc_samples[16];

/*
 * The program itself, app/main.c, with its real tick: the motor pins are
 * written from there and from nowhere else (SF-11), here too. Only what
 * fw_tick() answers can be replaced by a fixed motor command.
 */
static int ticks;
static fw_tick_in_t seen;
static bool last_sample;
static bool use_core;
static sup_motor_out_t wanted; /* without the core */

static void tick_under_test(const fw_tick_in_t *in, fw_tick_out_t *out)
{
    ticks++;
    seen = *in;
    last_sample = in->sample_new;
    if (use_core) { fw_tick(in, out); return; }
    memset(out, 0, sizeof *out);
    out->motors = wanted;
}
#define fw_tick tick_under_test
#define main    app_main
#include "../../app/main.c"
#undef main
#undef fw_tick

static void drive(const sup_motor_out_t *m)
{
    use_core = false;
    wanted = *m;
    app_tick();
}

#define FLY_OFF   1 /* the invented board: low = enabled */
#define DRIVE_OFF 0

static bool all_off(void)
{
    return pin_driven(BOARD_FLY_ENABLE_PIN) == FLY_OFF && pin_driven(BOARD_DRIVE_ENABLE_PIN) == DRIVE_OFF;
}

static void power_on(void) { sim_power_on(); ticks = 0; use_core = false; memset(&wanted, 0, sizeof wanted); }

/* HW-9, SF-11: replay of every write since power-on: the pins are safe before anything else happens, and no wrong level in between. */
static void safe_first(void)
{
    power_on();
    chip_safe_state();
    const int n = n_log;
    CHECK(all_off());
    CHECK(pin_driven(BOARD_FLY_A_PWM_PIN) == 0 && pin_driven(BOARD_FLY_B_PWM_PIN) == 0);
    CHECK(pin_driven(BOARD_DRIVE_PWM_FWD_PIN) == 0 && pin_driven(BOARD_DRIVE_PWM_REV_PIN) == 0);
    CHECK(n < 40 && cycles < 1000); /* 0.1 ms at 8 MHz */
    static write_t copy[40];
    memcpy(copy, log_, (size_t)n * sizeof copy[0]);
    power_on();
    for (int i = 0; i < n; i++) {
        CHECK(copy[i].address == RCC_APB2ENR || (copy[i].address >= GPIO_BASE(0) && copy[i].address < GPIO_BASE(3))); /* ports only: no clock change */
        wr32(copy[i].address, copy[i].value);
        CHECK(pin_driven(BOARD_FLY_ENABLE_PIN) != 1 - FLY_OFF && pin_driven(BOARD_DRIVE_ENABLE_PIN) != 1 - DRIVE_OFF);
    }
    /* also from a running state, and with every register full of nonsense */
    power_on();
    for (uint32_t port = 0; port < 3u; port++) { *reg(GPIO_CRL(port)) = *reg(GPIO_CRH(port)) = 0xBBBBBBBBu; *reg(ODR(port)) = 0x4000u; }
    chip_safe_state();
    CHECK(all_off() && pin_driven(BOARD_FLY_A_PWM_PIN) == 0 && pin_driven(BOARD_DRIVE_PWM_REV_PIN) == 0);
}

static void whole_start(sup_boot_t *found)
{
    hal_safe_state();
    const int safe = n_log;
    hal_init(found);
    CHECK(first_write(RCC_CFGR) > safe && first_write(TIM_CCER(TIM1_BASE)) > safe); /* clocks and timers come later */
    CHECK(all_off());
}

static void start(void)
{
    sup_boot_t found;
    power_on();
    whole_start(&found);
    CHECK(found.clock_ok && found.sensor_ok && found.power_on_reset && !found.reset_by_watchdog);
    CHECK_EQ(chip_clock_hz(), 72000000);
    CHECK_EQ(core_hz, 72e6);
    CHECK_EQ(now_in(FLASH_ACR_ADDR), 0x12);
    CHECK(now_in(RCC_CR) & CR_CSSON);
    /* PWM: 20 kHz for all three from 3.7.0 on (the drive's was 10 kHz, and is again by command 6B), duty 0, no complementary output (HW-3) */
    CHECK(now_in(TIM_ARR(TIM1_BASE)) == 3599 && now_in(TIM_ARR(TIM8_BASE)) == 3599);
    CHECK(now_in(TIM_CCR(TIM1_BASE, 1)) == 0 && now_in(TIM_CCR(TIM1_BASE, 4)) == 0);
    CHECK_EQ(now_in(TIM_CCER(TIM1_BASE)) & 0x0CCCu, 0);
    CHECK(pin_driven(BOARD_FLY_A_PWM_PIN) == 2 && pin_driven(BOARD_DRIVE_PWM_REV_PIN) == 2);
    /* serial: dividers for 9600 and 115200; the USB receiver stays off (PR-2) */
    CHECK_EQ(now_in(USART_BRR(USART2_BASE)), 3750);
    CHECK_EQ(now_in(USART_BRR(USART1_BASE)), 625);
    CHECK((now_in(USART_CR1(USART1_BASE)) & USART_RE) == 0 && pin_mode(BOARD_PIN(PORT_A, 10)) == PIN_INPUT);
    /* JTAG off, serial-wire debug on, TIM2 on PA15 and PB3 */
    CHECK_EQ(now_in(AFIO_MAPR), (2u << 24) | (1u << 8));
    /* the sensor is set up, and nothing was written to the EEPROM */
    CHECK(sensor.mem[0x19] == 4 && sensor.mem[0x38] == 1 && eeprom.writes_stored == 0);
    /* HW-2: pins nobody uses are left as they were */
    CHECK(pin_mode(BOARD_PIN(PORT_C, 5)) == 4 && pin_mode(BOARD_PIN(PORT_A, 6)) == 4);
    CHECK(now_in(NVIC_ISER(1)) == 0); /* no tick before hal_start_tick() */
}

/* HW-1: every way for the crystal to be wrong ends at 64 MHz from the internal oscillator, with the same PWM and baud rates. */
static void clocks(void)
{
    static const struct { double crystal; bool dead, pll_dead, rtc_dead, ok; uint32_t hz; } CASES[] = {
        {8e6, false, false, false, true, 72000000},   {8.2e6, false, false, false, true, 72000000},
        {7.8e6, false, false, false, true, 72000000}, {8.3e6, false, false, false, false, 64000000},
        {7.7e6, false, false, false, false, 64000000}, {12e6, false, false, false, false, 64000000},
        {16e6, false, false, false, false, 64000000}, {4e6, false, false, false, false, 64000000},
        {8e6, true, false, false, false, 64000000},   {8e6, false, false, true, false, 64000000},
        {8e6, false, true, false, false, 8000000},
    };
    for (unsigned i = 0; i < sizeof CASES / sizeof CASES[0]; i++) {
        sup_boot_t found;
        power_on();
        chip.crystal_hz = CASES[i].crystal;
        chip.crystal_dead = CASES[i].dead;
        chip.pll_dead = CASES[i].pll_dead;
        chip.rtc_dead = CASES[i].rtc_dead;
        whole_start(&found);
        CHECK_EQ(found.clock_ok, CASES[i].ok);
        CHECK_EQ(chip_clock_hz(), CASES[i].hz);
        CHECK(found.sensor_ok); /* everything else works all the same */
        const double real = CASES[i].ok ? core_hz / 9.0 * 9.0 : (double)CASES[i].hz;
        CHECK(core_hz == real && core_hz <= 74e6);
        CHECK_EQ(now_in(TIM_ARR(TIM1_BASE)) + 1u, CASES[i].hz / 20000u);
        CHECK_EQ(now_in(TIM_ARR(TIM8_BASE)) + 1u, CASES[i].hz / 20000u);
        const double baud = (double)CASES[i].hz / 2.0 / now_in(USART_BRR(USART2_BASE));
        CHECK(baud > 9600 * 0.99 && baud < 9600 * 1.01);
        /* the motors get the same share of the voltage */
        const sup_motor_out_t m = {1750, -1750, -3600, true, true};
        drive(&m);
        const double share = (double)now_in(TIM_CCR(TIM1_BASE, 1)) / (now_in(TIM_ARR(TIM1_BASE)) + 1u);
        CHECK(share > 0.483 && share < 0.4865);
    }
}

/* SF-10: the watchdog's reset arrives as reason 9 and flag 8, and only a power-on reset ends the lockout. */
static void watchdog_reset(void)
{
    sup_boot_t found;
    power_on();
    *reg(RCC_CSR) = CSR_IWDGRSTF;
    whole_start(&found);
    CHECK(found.reset_by_watchdog && !found.power_on_reset);
    CHECK_EQ(now_in(RCC_CSR), 0); /* cleared: the next reset is judged on its own */
    hal_backup_write(HAL_BKP_WATCHDOG_COUNT, sup_watchdog_count(hal_backup_read(HAL_BKP_WATCHDOG_COUNT), false, true));
    CHECK_EQ(hal_backup_read(HAL_BKP_WATCHDOG_COUNT), 1);
    found.watchdog_resets = hal_backup_read(HAL_BKP_WATCHDOG_COUNT);
    fw_init(&found);
    use_core = true;
    hal_start_tick();
    for (int i = 0; i < 10; i++) { pass(360000); hal_on_data_ready(); }
    status_in_t st;
    fw_status(&st);
    CHECK_EQ(st.reason, REASON_WATCHDOG);
    CHECK(st.flags & FLAG_WATCHDOG_RESET);
    CHECK(all_off());
    /* the words in the backup registers outlive the choice of the crystal as clock source, which resets that domain */
    power_on();
    *reg(BKP_DR(1)) = 0x1234; *reg(BKP_DR(2)) = 0xB101; *reg(BKP_DR(3)) = 7;
    *reg(RCC_BDCR) = 1u << 8; /* another source chosen before */
    whole_start(&found);
    CHECK(found.clock_ok && hal_backup_read(1) == 0x1234 && hal_backup_read(2) == 0xB101 && hal_backup_read(3) == 7);
}

/* SF-20: no sensor, or another chip in its place: reported, and the core refuses every start with reason 27. */
static void hardware_faults(void)
{
    for (int fault = 0; fault < 3; fault++) {
        sup_boot_t found;
        power_on();
        if (fault == 0) { sensor.absent = true; }
        if (fault == 1) { sensor.mem[0x75] = 0x70; }
        if (fault == 2) { chip.crystal_dead = true; }
        whole_start(&found);
        CHECK(found.sensor_ok == (fault == 2) && found.clock_ok == (fault != 2));
        fw_init(&found);
        use_core = true;
        hal_start_tick();
        static const uint8_t START[5] = {0x79, 0x62, 0x01, 0x0A, 0x0D};
        memcpy(serial_bt_in, START, 5);
        *reg(DMA1_CNDTR(6)) = SERIAL_BT_RX_SIZE - 5u;
        for (int i = 0; i < 20; i++) { pass(360000); hal_on_data_ready(); CHECK(all_off()); }
        status_in_t st;
        fw_status(&st);
        CHECK(st.reason == REASON_START_HW_FAULT && (st.flags & FLAG_HW_FAULT));
        CHECK(((st.flags & FLAG_INTERNAL_CLOCK) != 0) == (fault == 2));
    }
}

static void motors(void)
{
    sup_boot_t found;
    power_on();
    whole_start(&found);
    sup_motor_out_t m = {1000, 2000, 3000, true, true};
    drive(&m);
    /* 3.7.0: at 20 kHz the drive's period is 3,600 counts: the same share of the voltage is half the count.
       3.8.0 (HW-5): and there a command counts half as much again up to 512, and beyond it less and less more, nothing from 6,000 on: 3,000 is 3,139, of
       3,600 counts 1,569 */
    CHECK(now_in(TIM_ARR(TIM8_BASE)) == 3599 && now_in(TIM_CCR(TIM8_BASE, 1)) == 0 && now_in(TIM_CCR(TIM8_BASE, 2)) == 1569);
    m.drive = -400; /* ... a small one, the other way: 600, of 3,600 counts 300 */
    drive(&m);
    CHECK(now_in(TIM_CCR(TIM8_BASE, 1)) == 300 && now_in(TIM_CCR(TIM8_BASE, 2)) == 0);
    m.drive = 7200; /* ... and never more than all of it */
    drive(&m);
    CHECK(now_in(TIM_CCR(TIM8_BASE, 1)) == 0 && now_in(TIM_CCR(TIM8_BASE, 2)) == 3600);
    m.drive = 3000;
    m.drive_fast = false; /* command 6B with 10: the period and the count follow in the same call, the share stays */
    drive(&m);
    CHECK(now_in(TIM_ARR(TIM8_BASE)) == 7199);
    CHECK(pin_driven(BOARD_FLY_ENABLE_PIN) == 0 && pin_driven(BOARD_DRIVE_ENABLE_PIN) == 1);
    CHECK(now_in(TIM_CCR(TIM1_BASE, 1)) == 1000 && now_in(TIM_CCR(TIM1_BASE, 4)) == 2000);
    CHECK(pin_latch(BOARD_FLY_A_DIR_PIN) == 1 && pin_latch(BOARD_FLY_B_DIR_PIN) == 0);
    CHECK(now_in(TIM_CCR(TIM8_BASE, 1)) == 0 && now_in(TIM_CCR(TIM8_BASE, 2)) == 3000); /* positive = backward (HW-5) */
    m = (sup_motor_out_t){-1000, -2000, -3000, true, false};
    drive(&m);
    CHECK(pin_latch(BOARD_FLY_A_DIR_PIN) == 0 && pin_latch(BOARD_FLY_B_DIR_PIN) == 1);
    CHECK(now_in(TIM_CCR(TIM8_BASE, 1)) == 3000 && now_in(TIM_CCR(TIM8_BASE, 2)) == 0);
    /* HW-5: never a duty on both inputs, not even for the moment between two writes */
    for (int i = 0; i < 200; i++) {
        const int from = n_log;
        uint32_t one = now_in(TIM_CCR(TIM8_BASE, 1)), two = now_in(TIM_CCR(TIM8_BASE, 2));
        m.drive = (int16_t)((i * 7919) % 12001 - 6000);
        drive(&m);
        for (int k = from; k < n_log; k++) {
            if (log_[k].address == TIM_CCR(TIM8_BASE, 1)) { one = log_[k].value; }
            if (log_[k].address == TIM_CCR(TIM8_BASE, 2)) { two = log_[k].value; }
            CHECK(one == 0 || two == 0);
        }
    }
    /* beyond the limits: cut off here too */
    m = (sup_motor_out_t){32767, -32768, 32767, true, false};
    drive(&m);
    CHECK(now_in(TIM_CCR(TIM1_BASE, 1)) == 3500 && now_in(TIM_CCR(TIM1_BASE, 4)) == 3500 && now_in(TIM_CCR(TIM8_BASE, 2)) == 7200); /* 3.8.0: all of the drive's period (a limit run under set 9) */
    /* 3.7.0: what the owner approved beyond the law's 6,000 reaches the motor whole (a catch's 7,000, a limit run's plan): until 3.6.0 the driver cut it at 6,000 */
    m = (sup_motor_out_t){0, 0, 7000, true, true};
    drive(&m);
    CHECK(now_in(TIM_ARR(TIM8_BASE)) == 3599 && now_in(TIM_CCR(TIM8_BASE, 2)) == 3500);
    m = (sup_motor_out_t){0, 0, -6500, true, false};
    drive(&m);
    CHECK(now_in(TIM_ARR(TIM8_BASE)) == 7199 && now_in(TIM_CCR(TIM8_BASE, 1)) == 6500 && now_in(TIM_CCR(TIM8_BASE, 2)) == 0);
    /* off: the enables go first, then the duties, whatever the commands say */
    const int from = n_log;
    m.enable = false;
    drive(&m);
    int off_at = -1, duty_at = -1;
    for (int k = from; k < n_log; k++) {
        const bool off = log_[k].address == GPIO_BSRR(PORT_B) && (log_[k].value & (BIT(BOARD_FLY_ENABLE_PIN & 15) | BIT(16 + (BOARD_DRIVE_ENABLE_PIN & 15)))) != 0u;
        if (off) { off_at = k; }
        if (duty_at < 0 && log_[k].address == TIM_CCR(TIM1_BASE, 1)) { duty_at = k; }
    }
    CHECK(off_at >= 0 && duty_at > off_at);
    CHECK(all_off());
    for (uint32_t ch = 1; ch <= 4; ch++) { CHECK(now_in(TIM_CCR(TIM1_BASE, ch)) == 0 && now_in(TIM_CCR(TIM8_BASE, ch)) == 0); }
    /* the safe state takes the pins away from the running timers */
    m = (sup_motor_out_t){3000, 3000, 3000, true, false};
    drive(&m);
    hal_safe_state();
    CHECK(all_off() && pin_driven(BOARD_FLY_A_PWM_PIN) == 0 && pin_driven(BOARD_DRIVE_PWM_REV_PIN) == 0);
}

static void inputs(void)
{
    static const uint8_t DATA[14] = {0x01, 0x00, 0x02, 0x00, 0x40, 0x00, 0xF0, 0xC4, 0x00, 0x10, 0xFF, 0xF0, 0x00, 0x01};
    sup_boot_t found;
    power_on();
    whole_start(&found);
    memcpy(&sensor.mem[0x3B], DATA, 14);
    for (int i = 0; i < 16; i++) { hal_adc_samples[i] = 2707; }
    hal_start_tick();
    CHECK(now_in(EXTI_IMR) == BIT(12) && now_in(EXTI_RTSR) == BIT(12) && (now_in(AFIO_EXTICR(3)) & 15u) == PORT_B);
    CHECK(now_in(NVIC_ISER(1)) == (BIT(40 - 32) | BIT(54 - 32)) && now_in(IWDG_RLR) == 124 && now_in(IWDG_PR) == 2); /* 50 ms at 40 kHz */
    CHECK((now_in(NVIC_PRIO_WORD(40)) & 0xFFu) == 0x20 && ((now_in(NVIC_PRIO_WORD(54)) >> 16) & 0xFFu) == 0x30); /* the tick before the timer */

    /* HW-7: encoder differences with their signs, over the wrap */
    *reg(TIM_CNT(TIM4_BASE)) = 100; *reg(TIM_CNT(TIM5_BASE)) = 100; *reg(TIM_CNT(TIM2_BASE)) = 65530;
    pass(360000);
    uint64_t edge = cycles;
    hal_on_data_ready();
    CHECK(ticks == 1 && seen.sample_new && seen.accel[2] == 0x4000 && seen.temperature == -3900 && seen.gyro[0] == 16 && seen.gyro[1] == -16);
    CHECK(seen.enc_fly_a == 100 && seen.enc_fly_b == -100 && seen.enc_drive == -6);
    CHECK_EQ(seen.battery_mv, 23991); /* 2707 of 4095 of 3.3 V, times 11 */
    *reg(TIM_CNT(TIM4_BASE)) = 65436; *reg(TIM_CNT(TIM2_BASE)) = 4;
    CHECK(cycles - edge > 156u * 180u && cycles - edge < 45000u); /* the read itself: 156 bits of at least 2.5 us (Q35), under 0.63 ms */
    pass((uint32_t)(edge + 360000u - cycles)); /* the sensor's edges come every 5 ms, however long the step took */
    hal_on_data_ready();
    CHECK(seen.enc_fly_a == -200 && seen.enc_drive == 10);
    CHECK(seen.start_delay_us < 20); /* a step on time has no delay */

    /* a start 3 ms late is seen as such (SF-9) */
    pass(360000 + 216000);
    hal_on_data_ready();
    CHECK(seen.start_delay_us >= 3000 && seen.start_delay_us < 3500);

    /* no sample for 6 ms: the timer raises the tick's own interrupt, and the step sees no sample */
    *reg(EXTI_SWIER) = 0;
    pass(72 * 5500);
    hal_on_millisecond();
    CHECK_EQ(now_in(EXTI_SWIER), 0);
    pass(72 * 600);
    hal_on_millisecond();
    CHECK_EQ(now_in(EXTI_SWIER), BIT(12));
    hal_on_data_ready();
    CHECK(!last_sample);
    pass(360000);
    hal_on_data_ready();
    CHECK(last_sample);
    sensor.absent = true; /* the edge came, but the sensor does not answer */
    pass(360000);
    const uint64_t before = cycles;
    hal_on_data_ready();
    CHECK(!last_sample && cycles - before < 72 * 1000);
    sensor.absent = false;
    sensor.stretch_forever = true; /* it holds the clock line low: given up within a bounded time */
    const uint64_t stuck = cycles;
    hal_on_data_ready();
    CHECK(!last_sample && cycles - stuck < 72 * 1000);
    sensor.stretch_forever = false;

    /* the button: one click a press, after 20 ms; bouncing and holding give none */
    int clicks = 0;
    for (int i = 0; i < 200; i++) {
        const bool pressed = (i >= 50 && i < 120) || i % 50 == 3 || i % 50 == 6;
        pulled_low[PORT_A] = pressed ? BIT(12) : 0u;
        pass(360000);
        hal_on_data_ready();
        clicks += seen.button_click;
        CHECK(!seen.button_click || (i >= 53 && i <= 54));
    }
    CHECK_EQ(clicks, 1);
}

/*
 * REVIEW-S6 S3: an edge on the ready line that is too early is a disturbance, not a sample: counted, no step.
 * And the way back after a silent step: the next real edge comes 3 to 4 ms after it and must count.
 */
static void false_edges(void)
{
    enum { MS = 72000 };
    sup_boot_t found;
    power_on();
    whole_start(&found);
    hal_start_tick();
    CHECK_EQ(ticker_false_edges(), 0);
    pass(5 * MS);
    const uint64_t edge = cycles;
    hal_on_data_ready();
    CHECK_EQ(ticks, 1);
    /* half way between two samples, and right after one */
    pass((uint32_t)(edge + 5 * MS / 2 - cycles));
    hal_on_data_ready();
    CHECK(ticks == 1 && ticker_false_edges() == 1);
    pass((uint32_t)(edge + 5 * MS - cycles));
    hal_on_data_ready();
    CHECK(ticks == 2 && ticker_false_edges() == 1 && last_sample && seen.start_delay_us < 20);
    CHECK(seen.false_edge); /* the next real step is told (SF-8) */
    pass(MS / 2);
    hal_on_data_ready();
    CHECK(ticks == 2 && ticker_false_edges() == 2);
    pass(9 * MS / 2);
    hal_on_data_ready();
    CHECK(ticks == 3 && last_sample);

    /* one real edge is lost: the timer steps in, and every edge after it is taken again */
    pass(5 * MS); /* lost */
    for (int ms = 1; ms <= 2; ms++) {
        pass(MS);
        *reg(EXTI_SWIER) = 0;
        hal_on_millisecond();
        if (now_in(EXTI_SWIER) == BIT(12)) { break; }
    }
    CHECK_EQ(now_in(EXTI_SWIER), BIT(12));
    hal_on_data_ready();
    CHECK(ticks == 4 && !last_sample);
    pass(4 * MS - MS / 2); /* 10 ms after the last good one, half a millisecond early at worst */
    for (int i = 0; i < 20; i++) {
        hal_on_data_ready();
        CHECK(ticks == 5 + i && last_sample);
        pass(5 * MS);
    }
    CHECK_EQ(ticker_false_edges(), 2);
}

static void links(void)
{
    sup_boot_t found;
    uint8_t got[600];
    uint8_t text[200] = "hello";
    power_on();
    whole_start(&found);
    /* receive: the ring wraps, nothing is read twice */
    CHECK_EQ(hal_bt_receive(got, sizeof got), 0);
    unsigned at = 0, sum_in = 0, sum_out = 0, n_in = 0, n_out = 0;
    for (int round = 0; round < 300; round++) {
        for (int i = 0; i < round % 37; i++) { serial_bt_in[at] = (uint8_t)(n_in * 31u); sum_in += serial_bt_in[at]; n_in++; at = (at + 1u) % SERIAL_BT_RX_SIZE; }
        *reg(DMA1_CNDTR(6)) = SERIAL_BT_RX_SIZE - at;
        uint16_t n = hal_bt_receive(got, 32);
        for (int i = 0; i < n; i++) { sum_out += got[i]; n_out++; }
        while ((n = hal_bt_receive(got, 32)) != 0) { for (int i = 0; i < n; i++) { sum_out += got[i]; n_out++; } }
    }
    CHECK(n_in == n_out && sum_in == sum_out);
    /* send: refused while the last one is going, or too long; never waits */
    CHECK(hal_bt_send(text, 5) && now_in(DMA1_CNDTR(7)) == 5 && (now_in(DMA1_CCR(7)) & DMA_EN));
    CHECK(!hal_bt_send(text, 5));
    *reg(DMA1_CNDTR(7)) = 0;
    CHECK(hal_bt_send(text, 128) && !hal_usb_send(text, 129) && !hal_usb_send(text, 0));
    CHECK(hal_usb_send(text, 53) && now_in(DMA1_CPAR(4)) == 0x40013804u && now_in(DMA1_CPAR(7)) == 0x40004404u && now_in(DMA1_CPAR(6)) == 0x40004404u);

    /* the EEPROM on its own two pins */
    CHECK_EQ(hal_eeprom_write_chunk(96, text, 8), 0);
    CHECK(eeprom.writes_stored == 8 && memcmp(&eeprom.mem[96], text, 8) == 0);
    CHECK(hal_eeprom_read(96, got, 64) == 0 && memcmp(got, text, 8) == 0 && got[8] == 0xFF);
    hal_reset();
    CHECK_EQ(now_in(SCB_AIRCR), 0x05FA0004u);
}

int main(void)
{
    safe_first();
    start();
    clocks();
    watchdog_reset();
    hardware_faults();
    motors();
    inputs();
    false_edges();
    links();
    return t_done("hal");
}
