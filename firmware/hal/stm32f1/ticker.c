/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#include "ticker.h"

#include "board_config.h"
#include "chip.h"
#include "regs.h"

#define SILENT_US         6000u
#define TICK_US           5000u
/* The sensor's own clock is good to 1 %, so a real edge is never this early. After a step raised by the timer the next
   real edge comes 3 to 4 ms later: that one must count, or the two would miss each other for ever. */
#define EARLIEST_US       4000u
#define EARLIEST_SILENT_US 2000u

#define PRIO_TICK         2u
#define PRIO_MILLISECOND  3u

static volatile uint32_t milliseconds;
static volatile uint32_t last_start;  /* cycle counter at the start of the last step */
static volatile bool silent, raised;  /* this step comes from the timer; the timer has just asked for one */
static uint32_t gap_us;
static uint16_t false_edges;
static bool ticking;

static uint32_t to_us(uint32_t cycles) { return cycles / (chip_clock_hz() / 1000000u); }

void ticker_init(void)
{
    ticking = silent = raised = false;
    milliseconds = 0;
    false_edges = 0;
    gap_us = TICK_US;
}

static void priority(uint32_t irq, uint32_t level)
{
    const uint32_t shift = 8u * (irq & 3u) + 4u; /* this chip has the upper four bits */
    wr32(NVIC_PRIO_WORD(irq), (rd32(NVIC_PRIO_WORD(irq)) & ~(0xFu << shift)) | (level << shift));
}

void ticker_start(void)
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

    silent = true; /* whatever comes first is taken */
    last_start = chip_cycles() - EARLIEST_SILENT_US * (chip_clock_hz() / 1000000u);
    ticking = true;
    chip_watchdog(BOARD_WATCHDOG_RELOAD_MS); /* SF-10: from here on only a complete tick feeds it */
    wr32(NVIC_ISER(IRQ_EXTI15_10 / 32u), BIT(IRQ_EXTI15_10 % 32u));
    wr32(NVIC_ISER(IRQ_TIM6 / 32u), BIT(IRQ_TIM6 % 32u));
    wr32(TIM_CR1(TIM6_BASE), TIM_CEN);
}

void hal_on_data_ready(void)
{
    const uint32_t now = chip_cycles(), gap = to_us(now - last_start);
    const bool by_timer = raised;
    wr32(EXTI_PR, BIT(12));
    raised = false;
    if (!by_timer && gap < (silent ? EARLIEST_SILENT_US : EARLIEST_US)) {
        false_edges++;
        return;
    }
    silent = by_timer;
    last_start = now;
    gap_us = gap;
    app_tick();
}

void hal_on_millisecond(void)
{
    wr32(TIM_SR(TIM6_BASE), 0);
    milliseconds++;
    const uint32_t before = chip_lock(); /* the tick may start between the look and the act */
    if (ticking && to_us(chip_cycles() - last_start) >= SILENT_US) {
        raised = true;
        wr32(EXTI_SWIER, BIT(12));
    }
    chip_unlock(before);
}

bool ticker_silent(void) { return silent; }
/* Start to start, minus the 5 ms it should be: this also sees what masks the interrupt (SF-9, QUESTIONS Q2). */
uint32_t ticker_start_delay_us(void) { return gap_us > TICK_US ? gap_us - TICK_US : 0u; }
uint32_t ticker_gap_us(void) { return gap_us; }
uint16_t ticker_false_edges(void) { return false_edges; }
uint32_t ticker_millis(void) { return milliseconds; }
