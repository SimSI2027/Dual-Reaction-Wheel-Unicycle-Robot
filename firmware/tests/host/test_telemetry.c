/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * H9: the USB frames F1, F2 and F3 (02-protocol, PR-15): layout, lengths,
 * checksums, how often each comes. Given a file name, it also writes F1 frames
 * there for the data pack's decoder (host_tests.py checks them with it).
 */
#include <string.h>

#include "modules.h"
#include "t.h"

static attitude_t att;
static telemetry_in_t in;
static const uint8_t *frame;

static uint32_t be16(const uint8_t *p) { return (uint32_t)p[0] << 8 | p[1]; }
static uint32_t be32(const uint8_t *p) { return be16(p) << 16 | be16(p + 2); }
static float be_float(const uint8_t *p)
{
    uint32_t bits = be32(p);
    float f;
    memcpy(&f, &bits, sizeof f);
    return f;
}

static bool frame_ok(uint16_t len, uint8_t function, uint16_t size)
{
    uint8_t sum = 0;
    if (len != size || frame[0] != 0xAA || frame[1] != 0xAA || frame[2] != function || frame[3] != size - 5u) { return false; }
    for (uint16_t i = 0; i + 1u < len; i++) { sum = (uint8_t)(sum + frame[i]); }
    return sum == frame[len - 1u];
}

static void reset(void)
{
    telemetry_init();
    memset(&att, 0, sizeof att);
    memset(&in, 0, sizeof in);
    in.att = &att;
    in.tick = 1;
}

static uint16_t step(void)
{
    uint16_t len = telemetry_tick(&in, &frame);
    in.tick++;
    return len;
}

static void fill_f1(void)
{
    att.roll_cd = -9312; att.pitch_cd = 101; att.heading_cd = 123456;
    att.rate_roll = -12.4f; att.rate_pitch = 3000.0f; att.rate_yaw = -32768.0f;
    in.fly_a = -101; in.fly_b = 99; in.drive = -12;
    in.motors.fly_a = -3500; in.motors.fly_b = 3500; in.motors.drive = -6000;
}

static void test_f1(void)
{
    static const float WANT[12] = {-93.12f, 1.01f, 1234.56f, -12.4f, 3000.0f, -32768.0f, -101, 99, -12, -3500, 3500, -6000};
    reset();
    fill_f1();
    uint16_t len = step();
    CHECK(frame_ok(len, 0xF1, TELEMETRY_F1_SIZE));
    for (int i = 0; i < 12; i++) { CHECK(be_float(frame + 4 + 4 * i) == WANT[i]); }
}

static void test_f2(void)
{
    reset();
    in.mode = MODE_RUNNING; in.reason = REASON_LINK; in.flags = 0x0ABC; in.zero_roll_cd = 310; in.zero_pitch_cd = -50;
    in.balance_roll_cd = 348; in.balance_pitch_cd = 77; in.features = 5; in.battery_mv = 24100; in.watchdog_resets = 3;
    in.link_errors = 70000; /* more than the field holds */
    int f2 = 0;
    for (int t = 1; t <= 1000; t++) {
        in.step_us = (uint16_t)(t == 57 ? 1900 : t == 450 ? 1200 : 400);
        in.sample_late = t % 100 == 0;
        in.valid_frames += t % 50 == 0;
        uint16_t len = step();
        if (t == 11) { CHECK(frame_ok(len, 0xF2, TELEMETRY_F2_SIZE)); continue; } /* the mode was new */
        if (frame[2] != 0xF2) { CHECK(frame_ok(len, 0xF1, TELEMETRY_F1_SIZE)); continue; }
        f2++;
        CHECK(frame_ok(len, 0xF2, TELEMETRY_F2_SIZE));
        const uint8_t *p = frame + 4;
        CHECK_EQ(frame[3], 34);
        CHECK_EQ(be16(p), FW_VERSION); CHECK_EQ(FW_VERSION, 203); CHECK_EQ(p[2], MODE_RUNNING); CHECK_EQ(p[3], REASON_LINK); CHECK_EQ(be16(p + 4), 0x0ABC);
        CHECK_EQ(be16(p + 6), 310); CHECK_EQ((int16_t)be16(p + 8), -50); CHECK_EQ(be16(p + 10), 348); CHECK_EQ(be16(p + 12), 77);
        CHECK_EQ(be16(p + 14), 5);
        CHECK_EQ(be16(p + 16), 1900);                                           /* longest since power-on */
        CHECK_EQ(be16(p + 18), f2 == 1 ? 1900 : f2 == 3 ? 1200 : 400);          /* since the last F2 */
        CHECK_EQ(be16(p + 20), 24100);
        CHECK_EQ(be32(p + 22), (uint32_t)t);
        CHECK_EQ(be16(p + 26), (uint32_t)(t / 100));
        CHECK_EQ(be16(p + 28), 4);                                              /* valid frames since the last F2 */
        CHECK_EQ(be16(p + 30), 65535);
        CHECK_EQ(be16(p + 32), 3);
    }
    CHECK_EQ(f2, 5); /* once a second */
}

/* A soft start may be over between two seconds: every change of mode is told, 50 ms after it. Until then the steps keep their telemetry. */
static void test_f2_at_a_change(void)
{
    const sup_event_t taken = {SUP_EV_START_TAKEN, 300, 100, 2400};
    reset();
    in.tick = 10;
    CHECK(frame_ok(step(), 0xF1, TELEMETRY_F1_SIZE));
    in.mode = MODE_STARTING;
    telemetry_event(&taken, in.tick);
    CHECK(frame_ok(step(), 0xF3, TELEMETRY_F3_SIZE));
    for (int i = 0; i < 10; i++) { CHECK(frame_ok(step(), 0xF1, TELEMETRY_F1_SIZE)); }
    CHECK(frame_ok(step(), 0xF2, TELEMETRY_F2_SIZE) && frame[4 + 2] == MODE_STARTING);
    telemetry_not_sent();
    CHECK(frame_ok(step(), 0xF2, TELEMETRY_F2_SIZE) && frame[4 + 2] == MODE_STARTING);
    for (int i = 0; i < 50; i++) { CHECK(frame_ok(step(), 0xF1, TELEMETRY_F1_SIZE)); }
    in.mode = MODE_RUNNING;
    for (int i = 0; i < 10; i++) { CHECK(frame_ok(step(), 0xF1, TELEMETRY_F1_SIZE)); }
    CHECK(frame_ok(step(), 0xF2, TELEMETRY_F2_SIZE) && frame[4 + 2] == MODE_RUNNING);
    CHECK(frame_ok(step(), 0xF1, TELEMETRY_F1_SIZE));
}

static void test_f3(void)
{
    reset();
    for (int i = 0; i < 30; i++) {
        sup_event_t e = {(uint8_t)(1 + i % 9), (int16_t)i, -1, 300};
        telemetry_event(&e, 1000u + (uint32_t)i);
    }
    int events = 0, in_window = 0, f1 = 0;
    for (int t = 1; t <= 3 * 200; t++) {
        uint16_t len = step();
        if ((t - 1) % 200 == 0) { in_window = 0; }
        if (frame[2] == 0xF3) {
            CHECK(frame_ok(len, 0xF3, TELEMETRY_F3_SIZE));
            CHECK_EQ(frame[3], 11);
            CHECK_EQ(frame[4], 1 + events % 9);
            CHECK_EQ(be32(frame + 5), 1000u + (uint32_t)events);
            CHECK_EQ((int16_t)be16(frame + 9), events);
            CHECK_EQ((int16_t)be16(frame + 11), -1);
            CHECK_EQ(be16(frame + 13), 300);
            events++;
            in_window++;
        }
        f1 += frame[2] == 0xF1;
        CHECK(in_window <= (int)TELEMETRY_EVENTS_PER_SECOND);
    }
    CHECK_EQ(events, 15);       /* five a second; the queue held 16 of the 30 */
    CHECK(f1 >= 3 * 200 - 3 - 15);
    for (int t = 0; t < 400; t++) { step(); events += frame[2] == 0xF3; }
    CHECK_EQ(events, (int)TELEMETRY_QUEUE);

    /* at least 199 F1 frames in every second without events (PR-15) */
    reset();
    f1 = 0;
    for (int t = 0; t < 200; t++) { step(); f1 += frame[2] == 0xF1; }
    CHECK(f1 >= 199);
}

/* PR-15: the port may still be busy with the last frame. An F1 is then left out; an event or the state frame is not lost (S9). */
static void test_not_sent(void)
{
    reset();
    const sup_event_t e = {3, 1, 4, 250}, later = {1, 2, 3, 4};
    telemetry_event(&e, 77);
    telemetry_event(&later, 78);
    CHECK(frame_ok(step(), 0xF3, TELEMETRY_F3_SIZE) && be16(frame + 9) == 1u);
    telemetry_not_sent();
    CHECK(frame_ok(step(), 0xF3, TELEMETRY_F3_SIZE) && frame[4] == 3u && be32(frame + 5) == 77u && be16(frame + 9) == 1u);
    CHECK(frame_ok(step(), 0xF3, TELEMETRY_F3_SIZE) && frame[4] == 1u);
    CHECK(frame_ok(step(), 0xF1, TELEMETRY_F1_SIZE));
    telemetry_not_sent();
    CHECK(frame_ok(step(), 0xF1, TELEMETRY_F1_SIZE));

    /* five a second still, however often they have to be tried */
    for (int i = 0; i < 8; i++) { telemetry_event(&e, 100); }
    int sent = 0;
    for (int i = 0; i < 100; i++) {
        if (step() != TELEMETRY_F3_SIZE) { continue; }
        if (i % 2 == 0) { telemetry_not_sent(); } else { sent++; }
    }
    CHECK_EQ(sent, 3); /* and the two above */

    reset();
    in.valid_frames = 1234;
    in.step_us = 1500;
    in.tick = 199;
    (void)step();
    in.step_us = 10;
    CHECK(frame_ok(step(), 0xF2, TELEMETRY_F2_SIZE));
    telemetry_not_sent();
    in.valid_frames = 1236;
    CHECK(frame_ok(step(), 0xF2, TELEMETRY_F2_SIZE) && be16(frame + 4 + 18) == 1500u && be16(frame + 4 + 28) == 1236u);
    CHECK(frame_ok(step(), 0xF1, TELEMETRY_F1_SIZE));
    in.tick = 400;
    CHECK(frame_ok(step(), 0xF2, TELEMETRY_F2_SIZE) && be16(frame + 4 + 18) == 10u && be16(frame + 4 + 28) == 0u);
}

int main(int argc, char **argv)
{
    test_f1();
    test_f2();
    test_f2_at_a_change();
    test_f3();
    test_not_sent();
    if (argc > 1) { /* F1 frames for the data pack's decoder: a ramp with known values */
        FILE *f = fopen(argv[1], "wb");
        CHECK(f != 0);
        if (f) {
            reset();
            for (int t = 0; t < 100; t++) {
                fill_f1();
                att.roll_cd = 100 + t;
                in.fly_a = (int16_t)t;
                in.tick = 1u + (uint32_t)t;
                uint16_t len = telemetry_tick(&in, &frame);
                fwrite(frame, 1, len, f);
            }
            fclose(f);
        }
    }
    return t_done("telemetry");
}
