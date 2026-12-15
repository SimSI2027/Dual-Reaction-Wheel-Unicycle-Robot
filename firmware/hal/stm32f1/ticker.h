/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The 5 ms rhythm, shared by the firmware and the bench program: one step per
 * data-ready edge of the angle sensor, and a 1 kHz timer of lower priority
 * that raises the same interrupt when the sensor has been silent for 6 ms.
 * So there is only one way into the step and it cannot interrupt itself.
 *
 * An edge that comes too soon after the last step is not a sample but a
 * disturbance on the line: it is counted and gives no step (S7, REVIEW-S6 S3).
 */
#ifndef FW_TICKER_H
#define FW_TICKER_H

#include <stdbool.h>
#include <stdint.h>

void app_tick(void); /* the program's step */

void     ticker_init(void);           /* before anything asks for the time */
void     ticker_start(void);          /* from here on only a fed watchdog keeps the program alive (SF-10) */
bool     ticker_silent(void);         /* this step comes from the timer: there is no new sample */
uint32_t ticker_start_delay_us(void); /* how much later than 5 ms after the last one this step began */
uint32_t ticker_gap_us(void);         /* start to start */
uint16_t ticker_false_edges(void);    /* since power-on; wraps */
uint32_t ticker_millis(void);

/* the two interrupts */
void hal_on_data_ready(void);
void hal_on_millisecond(void);

#endif
