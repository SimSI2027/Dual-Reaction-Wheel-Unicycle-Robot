/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The bench program (REVIEW-S6, G1): measures what board_config.h still has
 * open. It is a program of its own, not a mode of the firmware: it holds no
 * control law, no supervisor, no start, no key frames and no button. Two
 * builds: "look" has no motor code at all; "push" can give one motor one
 * short push per confirmed command.
 *
 * Commands come over Bluetooth as lines of plain text; answers go to both
 * links, the live line every 0.2 s to USB and every 2 s to Bluetooth. Nothing
 * is ever received over USB (PR-2). Guide: docs/firmware/BENCH-GUIDE.md.
 *
 * This part is portable (same code in the host tests). Two contexts: the tick
 * (interrupt, 5 ms) and the main loop.
 */
#ifndef BENCH_H
#define BENCH_H

#include <stdbool.h>
#include <stdint.h>

#define BENCH_LINE_MAX 124

/* What a push may be. The firmware's own limits are ten times as high. */
#define BENCH_FLY_LEAST    100
#define BENCH_FLY_MOST     300
#define BENCH_DRIVE_LEAST  400   /* it breaks away at 450 to 520 (MODEL.md) */
#define BENCH_DRIVE_MOST   800
#define BENCH_DRIVE_STEP   100   /* at most this much above the strongest push so far */
#define BENCH_MS_LEAST     50
#define BENCH_MS_MOST      500
#define BENCH_TICKS_MOST   (BENCH_MS_MOST / 5)

typedef enum { BENCH_A, BENCH_B, BENCH_DRIVE, BENCH_NONE } bench_which_t;
typedef struct {
    bench_which_t which;
    bool    side;         /* reaction wheel: level of its direction pin; drive: true = PWM channel 1 */
    int16_t power;        /* PWM, as the firmware counts it: of 3600, the drive's of 7200 */
    uint8_t fly_enable;   /* the level tried as "enabled" */
} bench_motor_t;

typedef struct {
    int16_t  gyro[3], accel[3]; /* sensor axes, counts */
    int16_t  temperature;       /* the sensor's own, raw */
    bool     sample;
    int16_t  turned[3];         /* encoder counts of this tick as the timers give them: TIM4, TIM5, TIM2 */
    uint16_t battery_mv, gap_us, took_us, false_edges;
    const uint8_t *rx;
    uint16_t rx_len;
} bench_in_t;

typedef struct {
    bool motors;                /* the "push" build */
    bool sensor_ok, clock_ok, by_watchdog;
} bench_start_t;

void bench_init(const bench_start_t *start);
void bench_tick(const bench_in_t *in, bench_motor_t *out);
void bench_loop(uint32_t ms);

/* From the program around it. */
uint32_t bench_lock(void);
void     bench_unlock(uint32_t before);
bool     bench_send_usb(const uint8_t *data, uint16_t len); /* false: busy */
bool     bench_send_bt(const uint8_t *data, uint16_t len);
int      bench_eeprom_read(uint8_t address, uint16_t at, uint8_t *dst, uint16_t len); /* 0: read. len 0: does it answer? */

#endif
