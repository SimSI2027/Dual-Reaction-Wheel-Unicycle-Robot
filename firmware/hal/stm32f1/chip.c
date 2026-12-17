/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* After the reference manual RM0008, the datasheet DS5792 and the core manual PM0056. */
#include "chip.h"

#include "board_config.h"
#include "regs.h"

#define INTERNAL_HZ   8000000u
#define LOCK_TIMEOUT  (INTERNAL_HZ / 100u) /* HW-1: 10 ms, counted on the internal oscillator */

static uint32_t clock_hz = INTERNAL_HZ;

/* ---- pins ---- */

void chip_pin_mode(int pin, uint32_t mode)
{
    const uint32_t port = (uint32_t)pin >> 4, n = (uint32_t)pin & 15u, shift = 4u * (n & 7u);
    const uint32_t address = n < 8u ? GPIO_CRL(port) : GPIO_CRH(port);
    wr32(address, (rd32(address) & ~(0xFu << shift)) | (mode << shift));
}

void chip_pin_write(int pin, bool high)
{
    const uint32_t port = (uint32_t)pin >> 4, n = (uint32_t)pin & 15u;
    wr32(GPIO_BSRR(port), high ? BIT(n) : BIT(n + 16u));
}

bool chip_pin_read(int pin) { return (rd32(GPIO_IDR((uint32_t)pin >> 4)) & BIT((uint32_t)pin & 15u)) != 0u; }

static void rest_at(int pin, bool high)
{
    chip_pin_write(pin, high); /* the level first, then the output: no wrong level in between */
    chip_pin_mode(pin, PIN_OUT_2MHZ);
}

void chip_safe_state(void)
{
    set32(RCC_APB2ENR, APB2_GPIO(PORT_A) | APB2_GPIO(PORT_B) | APB2_GPIO(PORT_C)); /* the ports answer at once, at any clock */
#if BOARD_FLY_ENABLE_ACTIVE != BOARD_OPEN && !defined(FW_BENCH) /* the bench program finds the level out and leaves the pin alone until then */
    rest_at(BOARD_FLY_ENABLE_PIN, BOARD_FLY_ENABLE_ACTIVE == 0);
#endif
    rest_at(BOARD_DRIVE_ENABLE_PIN, BOARD_DRIVE_ENABLE_ACTIVE == 0);
    rest_at(BOARD_FLY_A_PWM_PIN, false);
    rest_at(BOARD_FLY_B_PWM_PIN, false);
    rest_at(BOARD_DRIVE_PWM_FWD_PIN, false);
    rest_at(BOARD_DRIVE_PWM_REV_PIN, false);
}

/* ---- time ---- */

void chip_cycles_start(void)
{
    set32(DEMCR, DEMCR_TRCENA);
    set32(DWT_CTRL, DWT_CYCCNTENA);
}

uint32_t chip_cycles(void) { return rd32(DWT_CYCCNT); }

void chip_wait_us(uint32_t us)
{
    const uint32_t from = chip_cycles(), cycles = us * (clock_hz / 1000000u);
    while (chip_cycles() - from < cycles) { }
}

/* ---- clocks ---- */

static bool wait_for(uint32_t address, uint32_t mask, uint32_t value)
{
    const uint32_t from = chip_cycles();
    while ((rd32(address) & mask) != value) {
        if (chip_cycles() - from > LOCK_TIMEOUT) { return false; }
    }
    return true;
}

void chip_clock_as_after_reset(void)
{
    chip_cycles_start();
    set32(RCC_CR, CR_HSION);
    (void)wait_for(RCC_CR, CR_HSIRDY, CR_HSIRDY);
    clr32(RCC_CFGR, CFGR_SW_MASK);
    (void)wait_for(RCC_CFGR, CFGR_SWS_MASK, 0);
    clr32(RCC_CR, CR_PLLON | CR_CSSON);
    (void)wait_for(RCC_CR, CR_PLLRDY, 0);
    clr32(RCC_CR, CR_HSEON);
    wr32(RCC_CFGR, 0);
    clock_hz = INTERNAL_HZ;
}

static bool run_from_pll(uint32_t source_and_factor, uint32_t hz)
{
    wr32(RCC_CFGR, source_and_factor | CFGR_PPRE1_2 | CFGR_ADCPRE_6);
    set32(RCC_CR, CR_PLLON);
    if (!wait_for(RCC_CR, CR_PLLRDY, CR_PLLRDY)) { return false; }
    wr32(FLASH_ACR_ADDR, ACR_2_WAIT_STATES_PREFETCH); /* before the clock gets fast */
    set32(RCC_CFGR, CFGR_SW_PLL);
    if (!wait_for(RCC_CFGR, CFGR_SWS_MASK, CFGR_SWS_PLL)) { return false; }
    clock_hz = hz;
    return true;
}

void chip_clock_internal(void)
{
    chip_clock_as_after_reset();
    if (!run_from_pll(CFGR_PLLMUL(16u), BOARD_SYSCLK_FALLBACK_HZ)) { chip_clock_as_after_reset(); } /* 8 MHz will do */
}

/*
 * The crystal against the internal oscillator. The real-time clock divides the
 * crystal by 128; its divider register counts those periods, 16 us each, and
 * the cycle counter runs on the internal oscillator meanwhile.
 */
static bool crystal_is_8_mhz(void)
{
    enum { PERIODS = 256 }; /* 4 ms */
    const uint32_t expected = PERIODS * 128u * (INTERNAL_HZ / 1000u) / (BOARD_HSE_HZ / 1000u);
    uint32_t last, from, took;

    if ((rd32(RCC_BDCR) & BDCR_RTCSEL_MASK) != BDCR_RTCSEL_HSE) {
        /* The choice can be made once only, unless the backup domain is reset: keep our three words (hal.h) across that. */
        uint16_t kept[4];
        for (uint8_t i = 1; i <= 3u; i++) { kept[i] = chip_backup_read(i); }
        set32(RCC_BDCR, BDCR_BDRST);
        clr32(RCC_BDCR, BDCR_BDRST);
        for (uint8_t i = 1; i <= 3u; i++) { chip_backup_write(i, kept[i]); }
        set32(RCC_BDCR, BDCR_RTCSEL_HSE);
    }
    set32(RCC_BDCR, BDCR_RTCEN);
    clr32(RTC_CRL, RTC_RSF); /* the register copies are fresh once this is set again */
    if (!wait_for(RTC_CRL, RTC_RSF, RTC_RSF)) { return false; }

    from = chip_cycles();
    last = rd32(RTC_DIVL);
    for (int seen = -1; seen < PERIODS;) { /* the first change only marks the beginning */
        uint32_t now = rd32(RTC_DIVL);
        if (now != last) {
            last = now;
            if (seen < 0) { from = chip_cycles(); }
            seen++;
        } else if (chip_cycles() - from > LOCK_TIMEOUT) {
            return false;
        }
    }
    took = chip_cycles() - from;
    return took >= expected - expected * 3u / 100u && took <= expected + expected * 3u / 100u;
}

bool chip_clock_crystal(void)
{
    chip_clock_as_after_reset();
    chip_backup_open();
    set32(RCC_CR, CR_HSEON);
    if (wait_for(RCC_CR, CR_HSERDY, CR_HSERDY) && crystal_is_8_mhz()
        && run_from_pll(CFGR_PLLSRC_HSE | CFGR_PLLMUL(9u), BOARD_SYSCLK_HZ)) {
        set32(RCC_CR, CR_CSSON); /* should the crystal die later: an interrupt that cannot be masked, see startup.c */
        return true;
    }
    chip_clock_internal();
    return false;
}

uint32_t chip_clock_hz(void) { return clock_hz; }

/* ---- backup registers ---- */

void chip_backup_open(void)
{
    set32(RCC_APB1ENR, APB1_PWR | APB1_BKP);
    set32(PWR_CR, PWR_DBP);
}

uint16_t chip_backup_read(uint8_t index) { return (uint16_t)rd32(BKP_DR(index)); }
void     chip_backup_write(uint8_t index, uint16_t value) { wr32(BKP_DR(index), value); }

/* ---- reset and watchdog ---- */

chip_reset_cause_t chip_take_reset_cause(void)
{
    const uint32_t flags = rd32(RCC_CSR);
    const chip_reset_cause_t cause = {(flags & CSR_IWDGRSTF) != 0u, (flags & CSR_PORRSTF) != 0u};
    set32(RCC_CSR, CSR_RMVF);
    return cause;
}

void chip_watchdog(uint32_t ms)
{
    /* Its own oscillator / 64: 1.6 ms a step at 40 kHz; / 16 for the short ones. */
    const bool short_one = ms <= 1600u;
    const uint32_t steps = short_one ? ms * 5u / 2u : ms * 5u / 8u;
    const uint32_t from = chip_cycles();
    wr32(IWDG_KR, IWDG_START);
    wr32(IWDG_KR, IWDG_UNLOCK);
    wr32(IWDG_PR, short_one ? 2u : 4u);
    wr32(IWDG_RLR, steps > 0u ? steps - 1u : 0u);
    while (rd32(IWDG_SR) != 0u && chip_cycles() - from < clock_hz / 200u) { } /* taken over within a few of its periods */
    wr32(IWDG_KR, IWDG_FEED);
}

void chip_watchdog_feed(void) { wr32(IWDG_KR, IWDG_FEED); }

void chip_reset(void)
{
    wr32(SCB_AIRCR, AIRCR_KEY | AIRCR_SYSRESETREQ);
#ifndef FW_SIM_REGS
    for (;;) { }
#endif
}

#ifdef FW_SIM_REGS
uint32_t chip_lock(void) { return 0; }
void     chip_unlock(uint32_t before) { (void)before; }
#else
uint32_t chip_lock(void)
{
    uint32_t before;
    __asm volatile("mrs %0, primask\n cpsid i" : "=r"(before) : : "memory");
    return before;
}
void chip_unlock(uint32_t before) { __asm volatile("msr primask, %0" : : "r"(before) : "memory"); }
#endif
