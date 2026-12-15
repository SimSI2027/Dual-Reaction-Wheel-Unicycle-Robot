/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* The bootloader uses no interrupt at all: every one is a fault. */
#include "stm32f1/startup.h"

#define F start_up_fault
__attribute__((section(".vectors"), used)) const vector_table_t vectors = {
    VECTORS_COMMON,
    .chip = {F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F,
             F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F, F},
};
