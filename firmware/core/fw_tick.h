/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * One control step, hardware-free (05-timing TM-2). The robot's tick handler
 * fills fw_tick_in_t from the hardware and writes fw_tick_out_t to it; the
 * model tests (M) do the same with the data pack's plant. Same code in both
 * (AT-1, AT-2).
 */
#ifndef FW_TICK_H
#define FW_TICK_H

#include "modules.h"
#include "storage.h"
#include "update.h"

typedef struct {
    bool     sample_new;             /* a sensor sample arrived for this tick */
    bool     false_edge;             /* the ready line showed an edge that was no sample since the last tick */
    int16_t  gyro[3], accel[3];      /* raw, sensor axes */
    int16_t  temperature;            /* the sensor's own, raw (CT-4) */
    int16_t  enc_fly_a, enc_fly_b;   /* counts since the last tick (HW-7), data-pack signs */
    int16_t  enc_drive;
    uint16_t battery_mv;
    uint16_t start_delay_us;         /* data-ready edge to the start of this step (SF-9) */
    uint16_t prev_duration_us;       /* the previous step, start to end (SF-9, TM-7) */
    bool     button_click;
    const uint8_t *rx;               /* Bluetooth bytes received since the last tick */
    uint16_t rx_len;
} fw_tick_in_t;

typedef struct {
    sup_motor_out_t motors;          /* for the pins: already gated (SF-11) */
    bool     feed_watchdog;          /* SF-10 */
    const uint8_t *usb;              /* one telemetry frame to send, or usb_len 0 */
    uint16_t usb_len;
} fw_tick_out_t;

void fw_init(const sup_boot_t *boot);

/* The settings read at power-on (storage_load), after fw_init(). */
void fw_apply_stored(const storage_image_t *image);

/* The bootloader gave up a new image (core/boot_info.h): flag 2048. After fw_init(). */
void fw_note_rolled_back(void);

/* For the main loop, with the tick interrupt masked. */
uint16_t fw_reset_request(void);                   /* a BL_REQUEST_ word to leave before a reset, or none (core/update.h) */
bool fw_take_save_request(void);                   /* command 30 passed its checks */
bool fw_save_begin(const storage_dev_t *dev);      /* SF-16: false = not now; true = call fw_save_step() until false */
bool fw_save_step(uint32_t now_ms);                /* one step of the save; the unmasked part is one chunk */

/* What the status line shows, as of the last tick. The main loop reads it with the tick interrupt masked. */
void fw_status(status_in_t *out);
/* PR-19: frames of fast data that wait for the Bluetooth link, whole ones, oldest first; the bytes copied. Tick interrupt masked. */
uint16_t fw_fast_take(uint8_t *dst, uint16_t max);
void fw_tick(const fw_tick_in_t *in, fw_tick_out_t *out);

#endif
