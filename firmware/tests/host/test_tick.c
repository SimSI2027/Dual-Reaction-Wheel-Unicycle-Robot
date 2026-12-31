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

static uint8_t memory[256];
static int mem_read(void *c, uint16_t a, uint8_t *d, uint16_t n) { (void)c; memcpy(d, memory + a, n); return 0; }
static int mem_write(void *c, uint16_t a, const uint8_t *s, uint8_t n) { (void)c; memcpy(memory + a, s, n); return 0; }
static bool mem_busy(void *c) { (void)c; return false; }
static const storage_dev_t MEMORY = {mem_read, mem_write, mem_busy, 0};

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
    ticks(T_STANDS_TICKS); /* let go at its balance point, it stands by itself (CT-13) */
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

    /* a number that is none, in the law or in the attitude: off in the same tick, reason 8 (SF-22) */
    running();
    stub_not_finite = true;
    tick();
    CHECK(!out.motors.enable && out.motors.fly_a == 0 && out.motors.fly_b == 0 && out.motors.drive == 0);
    fw_status(&s);
    CHECK_EQ(s.reason, REASON_SENSOR);
    stub_not_finite = false;
    tick_with(START, 5);
    CHECK(!out.motors.enable); /* held like every fault (SF-12) */
    power_on();
    stub_not_finite = true;
    tick_with(START, 5); /* also when it was there before the start */
    CHECK(!out.motors.enable);

    /* dead-man through the whole tick (SF-6, 2.9.1): 1.0 s without a frame and the link counts as lost, the motors stay on; 63 s, and they go off */
    power_on();
    tick_with(START, 5);
    ticks(SF6_LINK_TICKS + 5);
    CHECK(out.motors.enable);
    fw_status(&s);
    CHECK(s.flags & FLAG_LINK_HELD);
    ticks(SF6_OFF_TICKS - SF6_LINK_TICKS - 10);
    CHECK(out.motors.enable);
    ticks(10);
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

    /* command 30 end to end: lying still, the save runs, the event and the flags say so (H6, SF-16) */
    {
        uint8_t save_cmd[8] = {0x79, 0x78, 0x30, 0x53, 0x56, 0, 0x0A, 0x0D};
        save_cmd[5] = crc8_smbus(&save_cmd[2], 3);
        power_on();
        posture(3.0, -95.0);
        fw_init(&BOOT_OK);
        ticks(STILL_TICKS + 10);
        tick_with(save_cmd, 8);
        CHECK(fw_take_save_request());
        CHECK(fw_save_begin(&MEMORY));
        const uint8_t start_key[5] = {0x79, 0x62, 0x01, 0x0A, 0x0D};
        tick_with(start_key, 5);
        fw_status(&s);
        CHECK_EQ(s.reason, REASON_START_SAVING); /* refused while the save is under way */
        uint32_t ms = 0;
        while (fw_save_step(ms++) && ms < 100) { }
        ticks(3);
        fw_status(&s);
        CHECK((s.flags & FLAG_SAVED_IN_USE) && !(s.flags & FLAG_UNSAVED_CHANGES));
        CHECK_EQ(last_event_id, EVENT_SETTINGS);
    }

    /* PR-19 through the whole tick: asked for, the frames tell what the USB frame of the same tick tells; gone 3 s after the last frame */
    {
        uint8_t frames[64], flags_cmd[8] = {0x79, 0x78, 0x60, 0, 0, 0, 0x0A, 0x0D};
        int data = 0;
        flags_cmd[5] = crc8_smbus(&flags_cmd[2], 3);
        running();
        tick_with(flags_cmd, 8);
        ticks(30);
        CHECK_EQ(fw_fast_take(frames, sizeof frames), 0); /* once: page 5 only */
        fw_status(&s);
        CHECK_EQ(s.page, PAGE_ALL_FLAGS);
        tick_with(flags_cmd, 8);
        CHECK_EQ(fw_fast_take(frames, sizeof frames), FAST_FRAME_SIZE); /* the state, in the tick it came on */
        CHECK_EQ(frames[0], 0xC0);
        CHECK_EQ((frames[4] >> 5) & 7, MODE_RUNNING);
        tick_with(flags_cmd, 8); /* and a third: from 25 a second to 50 */
        fw_fast_take(frames, sizeof frames);
        for (int i = 0; i < 400; i++) {
            if (i % 40 == 0) { const uint8_t released[6] = {0x79, 0x64, 0xFF, 0xFF, 0x0A, 0x0D}; tick_with(released, 6); } else { tick(); }
            const uint16_t n = fw_fast_take(frames, sizeof frames);
            for (uint16_t at = 0; at < n; at += FAST_FRAME_SIZE) {
                const uint8_t *f = &frames[at];
                CHECK_EQ(crc8_smbus(f, FAST_FRAME_SIZE - 1u), f[FAST_FRAME_SIZE - 1u]);
                if (f[0] == 0xC0 || f[0] == 0xE0) { continue; } /* the slow frames: the state, and in odd seconds the law (2.1.1) */
                data++;
                CHECK_EQ(f[0] & 0xE0, 0x80);
                if (out.usb_len == TELEMETRY_F1_SIZE) { /* roll as F1 has it: 12 bits of 0.02 deg (3.7.0) against a float in degrees */
                    uint32_t raw = ((uint32_t)out.usb[4] << 24) | ((uint32_t)out.usb[5] << 16) | ((uint32_t)out.usb[6] << 8) | out.usb[7];
                    float roll;
                    memcpy(&roll, &raw, sizeof roll);
                    const int coded = ((f[1] << 4) | (f[2] >> 4)) - ((f[1] & 0x80) ? 4096 : 0);
                    CHECK(fabs((double)roll * 50.0 - coded) < 0.51);
                }
                CHECK_EQ(((f[9] & 0x1F) << 2) | (f[10] >> 6), 9);    /* command A, bits 75 to 81: the stand-in's 500 PWM is 9 x 56 */
                CHECK_EQ(f[11] & 0x7F, 7);                           /* drive command, the last 7 bits: 700 PWM is 7 x 96 */
            }
        }
        CHECK(data == 99 || data == 100); /* 2 s; the first stretch may have been a short one */
        ticks(SF6_LINK_TICKS + 10); /* the app is gone: after 1.0 s the link counts as lost (SF-6; 2.9.1: the run goes on), ... */
        fw_status(&s);
        CHECK(s.flags & FLAG_LINK_HELD);
        fw_fast_take(frames, sizeof frames);
        ticks(100);
        CHECK(fw_fast_take(frames, sizeof frames) > 0); /* ... and the fast data still tells what follows, ... */
        ticks(FAST_LINK_TICKS - SF6_LINK_TICKS - 110 + 10);
        fw_fast_take(frames, sizeof frames);
        ticks(400);
        CHECK_EQ(fw_fast_take(frames, sizeof frames), 0); /* ... until 3.0 s after the last frame (PR-19) */
        fw_status(&s);
        CHECK_EQ(s.page, PAGE_ALL_FLAGS);
    }

    return t_done("tick");
}
