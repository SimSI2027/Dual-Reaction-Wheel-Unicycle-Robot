/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Start-up and the vector table. The program that links this says in its own
 * table (app/vectors.c, boot/vectors.c) which interrupts it uses; everything
 * else ends in start_up_fault().
 */
#ifndef FW_STARTUP_H
#define FW_STARTUP_H

#include <stdint.h>

typedef void (*handler_t)(void);

#define VECTORS_CORE  16
#define VECTORS_CHIP  60 /* DS5792 is the high-density part: 60 interrupts */

typedef struct {
    uint32_t *stack;
    handler_t core[VECTORS_CORE - 1]; /* [0] = start */
    handler_t chip[VECTORS_CHIP];
} vector_table_t;

extern uint32_t link_stack_top[]; /* link script */

void start_up(void);       /* the reset vector: safe state, memory, main() */
void start_up_fault(void); /* safe state, then the watchdog ends it (SF-10): also the crystal's failure and stray interrupts */

/* The table's fixed part. */
#define VECTORS_COMMON \
    .stack = link_stack_top, .core = {start_up, start_up_fault, start_up_fault, start_up_fault, start_up_fault, start_up_fault, 0, 0, \
                                      0, 0, start_up_fault, start_up_fault, 0, start_up_fault, start_up_fault}

#endif
