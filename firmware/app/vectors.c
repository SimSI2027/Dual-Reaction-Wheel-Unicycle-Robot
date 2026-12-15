/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* The firmware's interrupts: the tick and the millisecond (05-timing). Everything else is a fault. */
#include "stm32f1/regs.h"
#include "stm32f1/startup.h"

void hal_on_data_ready(void);  /* hal_f103.c */
void hal_on_millisecond(void);

#define F start_up_fault
__attribute__((section(".vectors"), used)) const vector_table_t vectors = {
    VECTORS_COMMON,
    .chip = {F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F,
             F, F, F, F, F, F, F, F, F, F, hal_on_data_ready, F, F, F, F, F, F, F, F, F, F, F, F, F, hal_on_millisecond, F, F, F, F, F},
};
_Static_assert(IRQ_EXTI15_10 == 40u && IRQ_TIM6 == 54u, "the two positions in the table above");
