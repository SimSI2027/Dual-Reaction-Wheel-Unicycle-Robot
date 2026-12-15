/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* Vector table order and reset behaviour after the core manual PM0056 and RM0008, "Interrupts and events". */
#include "startup.h"

#include "chip.h"
#include "regs.h"

extern uint32_t link_data_from[], link_data_start[], link_data_end[], link_bss_start[], link_bss_end[];
extern const vector_table_t vectors;
int main(void);

void start_up(void)
{
    chip_safe_state(); /* HW-9: before the memory, before the clocks. Uses neither. */
    wr32(SCB_VTOR, (uint32_t)&vectors);
    for (uint32_t *from = link_data_from, *to = link_data_start; to < link_data_end;) { *to++ = *from++; }
    for (uint32_t *to = link_bss_start; to < link_bss_end;) { *to++ = 0; }
    (void)main();
    start_up_fault();
}

void start_up_fault(void)
{
    chip_safe_state();
    wr32(RCC_CIR, rd32(RCC_CIR) | CIR_CSSC);
    wr32(IWDG_KR, IWDG_START); /* if it does not run yet: at most 0.5 s from here to the reset */
    for (;;) { }
}
