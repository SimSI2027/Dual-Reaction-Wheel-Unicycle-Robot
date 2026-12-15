/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The firmware's start and its two contexts: the tick (interrupt, 5 ms) and
 * the main loop (everything slow). Skeleton: the order is fixed here, the
 * bodies marked TODO belong to WORKPLAN tasks.
 */
#include "fw_tick.h"
#include "hal.h"
#include "modules.h"

#define RX_PER_TICK 32 /* 9600 baud is 5 bytes a tick; room for a burst */

static uint32_t last_step_cycles;

/* Called by the data-ready interrupt, or by the 1 kHz timer if the sensor is silent (SF-8, SF-20). */
void app_tick(void)
{
    uint32_t t0 = hal_cycles();
    uint8_t rx[RX_PER_TICK];
    hal_inputs_t hw;
    fw_tick_in_t in;
    fw_tick_out_t out;

    hal_read_inputs(&hw);
    in.sample_new = hw.sample_new;
    for (int i = 0; i < 3; i++) {
        in.gyro[i] = hw.gyro[i];
        in.accel[i] = hw.accel[i];
    }
    in.enc_fly_a = hw.enc_fly_a;
    in.enc_fly_b = hw.enc_fly_b;
    in.enc_drive = hw.enc_drive;
    in.battery_mv = hw.battery_mv;
    in.start_delay_us = hw.start_delay_us;
    in.prev_duration_us = (uint16_t)hal_cycles_to_us(last_step_cycles);
    in.button_click = hw.button_click;
    in.rx = rx;
    in.rx_len = hal_bt_receive(rx, sizeof rx);

    fw_tick(&in, &out);

    hal_write_motors(&out.motors);
    if (out.usb_len != 0u) { (void)hal_usb_send(out.usb, out.usb_len); }
    if (out.feed_watchdog) { hal_watchdog_feed(); }
    last_step_cycles = hal_cycles() - t0;
}

int main(void)
{
    sup_boot_t found;

    hal_safe_state();  /* HW-9, SF-11: before anything else */
    hal_init(&found);  /* clocks, peripherals; the tick interrupt stays off until fw_init() is done */
    /* TODO T7: read the saved settings (ST-3) into settings; found.storage_ok */
    /* TODO T13: boot info from HAL_BKP_BOOT_INFO: trial image, rolled-back note */
    /* SF-10, Q3: the watchdog lockout outlives every reset except a power-on reset. */
    found.watchdog_resets = sup_watchdog_count(hal_backup_read(HAL_BKP_WATCHDOG_COUNT), found.power_on_reset,
                                               found.reset_by_watchdog);
    hal_backup_write(HAL_BKP_WATCHDOG_COUNT, found.watchdog_resets);
    fw_init(&found);
    /* TODO T10: enable the tick interrupt */

    for (;;) {
        /* Never blocks for more than 2 ms (TM-5). */
        /* TODO T3: status line, five a second, formatted here (TM-4), sent in one piece */
        /* TODO T7: one step of a save (command 30) between sup_begin_write() and sup_end_write() */
        /* TODO T13: command 50 and the trial confirmation: sup_may_enter_update(), request word, hal_reset() */
        /* TODO T10: LED: battery warning (SF-2), fault codes */
    }
}
