/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The whole tick (fw_tick.c) with the real core and the two stand-ins
 * (attitude, control): H2 "stop in the first tick after the frame", SF-10's
 * flow, the gate, events and status.
 */
#include <math.h>
#include <string.h>

#include "crc.h"
#include "fw_tick.h"
#include "stub/stub_control.h"
#include "t.h"

static const sup_boot_t BOOT_OK = {.sensor_ok = true, .storage_ok = true, .clock_ok = true};
static fw_tick_in_t in;
static fw_tick_out_t out;
static int16_t jitter;
static uint8_t last_event_id;
static bool all_fed;

/* Upright where it starts from: roll 3.00, pitch 1.00, as the simulation's sensor convention reads it. */
static void posture(double roll, double pitch)
{
    double r = roll * 0.017453292519943295, p = pitch * 0.017453292519943295;
    in.accel[0] = (int16_t)(16384.0 * sin(p) * cos(r));
    in.accel[1] = (int16_t)(16384.0 * sin(r));
    in.accel[2] = (int16_t)(16384.0 * cos(p) * cos(r));
}

static void tick_with(const uint8_t *bytes, uint16_t n)
{
    in.rx = bytes;
    in.rx_len = n;
    in.gyro[0] = (int16_t)(jitter++ % 3); /* a live sensor never repeats 20 times */
    fw_tick(&in, &out);
    all_fed = all_fed && out.feed_watchdog;
    in.button_click = false;
    if (out.usb_len == 16u && out.usb[2] == 0xF3) { last_event_id = out.usb[4]; }
}

static void tick(void) { tick_with(0, 0); }
static void ticks(int n) { for (int i = 0; i < n; i++) { tick(); } }

static const uint8_t START[5] = {0x79, 0x62, 0x01, 0x0A, 0x0D};
static const uint8_t STOP[5] = {0x79, 0x62, 0x02, 0x0A, 0x0D};

static void power_on(void)
{
    memset(&in, 0, sizeof in);
    in.sample_new = true;
    in.battery_mv = 24000;
    posture(3.0, 1.0);
    all_fed = true;
    last_event_id = 0;
    fw_init(&BOOT_OK);
    ticks(1200);
}

static void running(void)
{
    power_on();
    tick_with(START, 5);
    stub_fly_a = 500; stub_fly_b = 500; stub_drive = 700; /* the control "drives"; the wheels stay where they are */
    ticks(SOFT_CALM_TICKS + 5);
    CHECK(out.motors.enable && out.motors.fly_a == 500 && out.motors.drive == 700);
}

int main(void)
{
    status_in_t s;

    /* off after power-on, whatever the control asks for (SF-11) */
    power_on();
    stub_fly_a = 3500; stub_drive = 6000;
    ticks(10);
    CHECK(!out.motors.enable && out.motors.fly_a == 0 && out.motors.drive == 0);

    /* the stop key: off in the first tick after its last byte (H2, SF-17) */
    running();
    tick_with(STOP, 4);
    CHECK(out.motors.enable);
    tick_with(STOP + 4, 1);
    CHECK(!out.motors.enable && out.motors.fly_a == 0 && out.motors.fly_b == 0 && out.motors.drive == 0);
    ticks(5);
    CHECK_EQ(last_event_id, SUP_EV_RUN_ENDED);
    CHECK(all_fed);                              /* every stage of every tick ran (SF-10) */

    /* also inside a frame that never ends, and from the button */
    running();
    const uint8_t broken[9] = {0xAA, 0xAF, 5, 5, 5, 5, 5, '1', '2'};
    tick_with(broken, 9);
    tick_with(STOP, 5);
    CHECK(!out.motors.enable);
    running(); in.button_click = true; tick(); CHECK(!out.motors.enable);

    /* dead-man through the whole tick: 3.0 s without a frame (SF-6) */
    power_on();
    tick_with(START, 5);
    ticks(SF6_LINK_TICKS - 1);
    CHECK(out.motors.enable);
    tick();
    CHECK(!out.motors.enable);
    fw_status(&s);
    CHECK_EQ(s.reason, REASON_LINK);

    /* status follows: page by key 8, the reason and the flags on page 4; flag 128 from a refused command */
    power_on();
    const uint8_t page[5] = {0x79, 0x62, 0x08, 0x0A, 0x0D};
    for (int i = 0; i < 3; i++) { tick_with(page, 5); }
    uint8_t cmd[8] = {0x79, 0x78, 0x99, 0, 0, 0, 0x0A, 0x0D};
    cmd[5] = crc8_smbus(&cmd[2], 3);
    tick_with(cmd, 8);
    fw_status(&s);
    CHECK(s.page == 4 && (s.flags & FLAG_CMD_REFUSED) && s.zero_roll_cd == 300 && s.battery_mv == 24000);
    CHECK(s.roll_cd > 295 && s.roll_cd < 305 && s.pitch_cd > 95 && s.pitch_cd < 105);

    /* a damaged settings frame raises flag 128 (PR-11) */
    power_on();
    const uint8_t damaged[10] = {0xAA, 0xAF, 1, 0, 0, 0, 0, 'x', 0x0A, 0x0D};
    tick_with(damaged, 10);
    fw_status(&s);
    CHECK(s.flags & FLAG_CMD_REFUSED);

    return t_done("tick");
}
