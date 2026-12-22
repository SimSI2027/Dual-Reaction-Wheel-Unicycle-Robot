/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The firmware's start and its two contexts: the tick (interrupt, 5 ms) and
 * the main loop (everything slow).
 */
#include "board_config.h"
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
    in.false_edge = hw.false_edge;
    for (int i = 0; i < 3; i++) {
        in.gyro[i] = hw.gyro[i];
        in.accel[i] = hw.accel[i];
    }
    in.temperature = hw.temperature;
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
    if (out.usb_len != 0u && !hal_usb_send(out.usb, out.usb_len)) { telemetry_not_sent(); }
    if (out.feed_watchdog) { hal_watchdog_feed(); }
    last_step_cycles = hal_cycles() - t0;
}

static int ee_read(void *ctx, uint16_t address, uint8_t *dst, uint16_t len) { (void)ctx; return hal_eeprom_read(address, dst, len); }
static int ee_write(void *ctx, uint16_t address, const uint8_t *src, uint8_t len) { (void)ctx; return hal_eeprom_write_chunk(address, src, len); }
static bool ee_busy(void *ctx) { (void)ctx; return hal_eeprom_busy(); }

/* O5, O6: how the sensor sits on this body, and how far one count of the drive encoder goes. */
static const attitude_config_t SENSOR = {
    (uint8_t)BOARD_IMU_ROLL_AXIS, (uint8_t)BOARD_IMU_PITCH_AXIS, BOARD_IMU_ROLL_SIGN, BOARD_IMU_PITCH_SIGN,
    (float)BOARD_WHEEL_RADIUS_MM * 0.001f * 6.2831853f / (float)BOARD_DRIVE_COUNTS_PER_TURN,
    (float)BOARD_IMU_HEIGHT_MM * 0.001f,
    (float)BOARD_IMU_MISFIT_ROLL_CD * 1.7453293e-4f, (float)BOARD_IMU_MISFIT_PITCH_CD * 1.7453293e-4f};

/*
 * Five times a second the status line (TM-4), and the LED: dark for a moment
 * every second while all is well, blinking twice a second after a fault, five
 * times a second when the battery runs low (SF-2).
 *
 * PR-19: between two status lines the fast data, if an app asked for it. A
 * line that is due goes first and in one piece; frames go in transfers of
 * their own, at most four at a time, so that a line waits for 55 ms at most.
 * With the fast data off the link carries what 2.0.3 sent.
 */
#define FAST_AT_ONCE (4u * FAST_FRAME_SIZE)

static void show(uint32_t now)
{
    static uint32_t last;
    static uint8_t turn;
    static char line[STATUS_LINE_MAX];
    static uint8_t frames[FAST_AT_ONCE];
    static uint16_t line_waits, frames_wait; /* bytes that the link has not taken yet */
    status_in_t status;
    uint32_t lock;

    if (now - last >= 100u) {
        last = now;
        turn = (uint8_t)((turn + 1u) % 10u);
        lock = hal_lock();
        fw_status(&status);
        hal_unlock(lock);
        if (turn % 2u == 0u) { line_waits = status_line_format(line, sizeof line, &status); }
        if (status.battery_mv >= USB_ONLY_MV && status.battery_mv < SF2_WARN_MV) { hal_led(turn % 2u == 0u); }
        else if (status.reason != 0u || (status.flags & FLAG_HW_FAULT) != 0u) { hal_led(turn % 5u < 3u); }
        else { hal_led(turn != 0u); }
    }
    if (line_waits != 0u) {
        if (hal_bt_send((const uint8_t *)line, line_waits)) { line_waits = 0u; }
        return;
    }
    if (frames_wait == 0u) {
        lock = hal_lock();
        frames_wait = fw_fast_take(frames, sizeof frames);
        hal_unlock(lock);
    }
    if (frames_wait != 0u && hal_bt_send(frames, frames_wait)) { frames_wait = 0u; }
}

int main(void)
{
    static const storage_dev_t EEPROM = {ee_read, ee_write, ee_busy, 0};
    sup_boot_t found;
    storage_image_t stored;
    boot_info_t boot;
    bool from_bootloader;
    bool saving = false;

    hal_safe_state();  /* HW-9, SF-11: before anything else */
    hal_init(&found);  /* clocks, peripherals; the tick interrupt stays off until fw_init() is done */
    storage_load(&EEPROM, &stored); /* ST-3: reads only */
    found.storage_ok = stored.answered;
    /* What the bootloader passed on: it read the reset flags before this program could (core/boot_info.h). */
    from_bootloader = boot_info_decode(hal_backup_read(HAL_BKP_BOOT_INFO), &boot);
    if (from_bootloader) {
        found.trial_unconfirmed = boot.trial;
        found.reset_by_watchdog = boot.reset_by_watchdog;
        found.power_on_reset = boot.power_on_reset;
    }
    /* SF-10, Q3: the watchdog lockout outlives every reset except a power-on reset. */
    found.watchdog_resets = sup_watchdog_count(hal_backup_read(HAL_BKP_WATCHDOG_COUNT), found.power_on_reset,
                                               found.reset_by_watchdog);
    hal_backup_write(HAL_BKP_WATCHDOG_COUNT, found.watchdog_resets);
    attitude_configure(&SENSOR);
    fw_init(&found);
    if (from_bootloader && boot.rolled_back) { fw_note_rolled_back(); }
    fw_apply_stored(&stored);
    hal_start_tick();

    for (;;) {
        /* Never blocks for more than 2 ms (TM-5). What the tick also touches is read with the tick locked out. */
        const uint32_t now = hal_millis();
        uint32_t lock;
        uint16_t request;

        show(now);

        lock = hal_lock();
        if (!saving && fw_take_save_request()) { saving = fw_save_begin(&EEPROM); }
        hal_unlock(lock);
        if (saving) { saving = fw_save_step(now); }
        if (!saving) { /* command 50, or the trial image confirming itself (BL-4) */
            lock = hal_lock();
            request = fw_reset_request();
            if (request != BL_REQUEST_NONE) { /* still locked: no tick after this */
                hal_safe_state();
                hal_backup_write(HAL_BKP_REQUEST, request);
                hal_reset();
            }
            hal_unlock(lock);
        }
    }
}
