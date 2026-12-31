/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The fast data of the Bluetooth link (02-protocol PR-19): the frames bit by bit, their rate, the state frame, what a full queue
 * loses and what switching it on and off does. Every frame made here is also printed with the prefix "FAST " and read again by
 * host_tests.py with the decoder that the data pack uses (prep/fast_frames.py).
 */
#include <string.h>

#include "crc.h"
#include "modules.h"
#include "t.h"

static attitude_t att;
static fast_in_t in;
static uint8_t got[FAST_QUEUE * FAST_FRAME_SIZE + 8];

static void tick_at(uint32_t tick, uint8_t level)
{
    in.att = &att;
    in.tick = tick;
    in.level = level;
    fast_tick(&in);
}

static uint32_t bits(const uint8_t *f, int from, int n)
{
    uint32_t v = 0;
    for (int i = from; i < from + n; i++) { v = (v << 1) | ((f[i >> 3] >> (7 - (i & 7))) & 1u); }
    return v;
}

static int32_t sbits(const uint8_t *f, int from, int n)
{
    const uint32_t v = bits(f, from, n);
    return (v >> (n - 1)) & 1u ? (int32_t)v - (int32_t)(1u << n) : (int32_t)v;
}

static int take(void)
{
    const uint16_t n = fast_take(got, sizeof got);
    CHECK_EQ(n % FAST_FRAME_SIZE, 0);
    for (uint16_t i = 0; i < n; i += FAST_FRAME_SIZE) {
        CHECK_EQ(crc8_smbus(&got[i], FAST_FRAME_SIZE - 1u), got[i + FAST_FRAME_SIZE - 1u]);
        CHECK(got[i] & 0x80u);
        printf("FAST ");
        for (unsigned k = 0; k < FAST_FRAME_SIZE; k++) { printf("%02x", got[i + k]); }
        printf("\n");
    }
    return n / (int)FAST_FRAME_SIZE;
}

static void set(int roll, int pitch, int heading, int a, int b, int drive, int ua, int ub, int uc)
{
    att.roll_cd = roll; att.pitch_cd = pitch; att.heading_cd = heading;
    in.enc_fly_a = (int16_t)a; in.enc_fly_b = (int16_t)b; in.enc_drive = (int16_t)drive;
    in.motors.fly_a = (int16_t)ua; in.motors.fly_b = (int16_t)ub; in.motors.drive = (int16_t)uc;
}

static void test_off(void)
{
    fast_init(); memset(&in, 0, sizeof in); memset(&att, 0, sizeof att);
    for (uint32_t t = 1; t <= 1000; t++) { tick_at(t, FAST_OFF); }
    CHECK_EQ(fast_take(got, sizeof got), 0); /* never asked for: not one byte */
}

static void test_data_frame(void)
{
    fast_init(); memset(&in, 0, sizeof in); memset(&att, 0, sizeof att);
    in.mode = 2; in.battery_mv = 24560;
    set(312, -95, 4321, 240, -260, 3, 1000, -1200, 400);
    /* on at tick 1002: the state at once; the stretch up to tick 1004 is short, so the first data frame is that of tick 1008 */
    for (uint32_t t = 1002; t <= 1007; t++) { tick_at(t, FAST_50); }
    CHECK_EQ(take(), 1); CHECK_EQ(got[0], 0xC0);
    tick_at(1008, FAST_50);
    CHECK_EQ(take(), 1);
    CHECK_EQ(got[0], 0x80 | ((1008 / 4) & 31));                 /* data at 50 a second, count 252 mod 32 = 28 */
    CHECK_EQ(sbits(got, 8, 12), 156); CHECK_EQ(sbits(got, 20, 12), -48); /* 3.7.0: steps of 0.02 deg, half away from 0 */
    CHECK_EQ(bits(got, 32, 14), 4321);
    CHECK_EQ(sbits(got, 46, 10), 48); CHECK_EQ(sbits(got, 56, 10), -52); /* 240 counts a tick are 12 units: 48 quarters */
    CHECK_EQ(sbits(got, 66, 9), 12);                           /* 3 counts a tick */
    CHECK_EQ(sbits(got, 75, 7), 18); CHECK_EQ(sbits(got, 82, 7), -21); CHECK_EQ(sbits(got, 89, 7), 4); /* 1000 / 56, -1200 / 56, 400 / 96, rounded */

    /* means over the four ticks, angles as in the last one */
    set(0, 0, 0, 100, 0, 1, 56, 0, 0); tick_at(1009, FAST_50);
    set(0, 0, 0, 0, 0, 0, 0, 0, 0); tick_at(1010, FAST_50); tick_at(1011, FAST_50);
    set(-7, 9, -1, 0, -20, 0, 0, -112, 96 * 4); tick_at(1012, FAST_50);
    CHECK_EQ(take(), 1);
    CHECK_EQ(got[0], 0x80 | 29);
    CHECK_EQ(sbits(got, 8, 12), -4); CHECK_EQ(sbits(got, 20, 12), 5); CHECK_EQ(bits(got, 32, 14), 16383); /* -0.01 deg modulo 163.84 */
    CHECK_EQ(sbits(got, 46, 10), 5); CHECK_EQ(sbits(got, 56, 10), -1); CHECK_EQ(sbits(got, 66, 9), 1);
    CHECK_EQ(sbits(got, 75, 7), 0); CHECK_EQ(sbits(got, 82, 7), -1); CHECK_EQ(sbits(got, 89, 7), 1);     /* 14 / 56 rounds to 0, -28 / 56 away from 0 */

    /* what does not fit stays at the end of its range, with its sign */
    set(9000, -18000, 2000000000, 3000, -3000, 500, 3500, -3500, -6000);
    for (uint32_t t = 1013; t <= 1016; t++) { tick_at(t, FAST_50); }
    CHECK_EQ(take(), 1);
    CHECK_EQ(sbits(got, 8, 12), 2047); CHECK_EQ(sbits(got, 20, 12), -2047); CHECK_EQ(bits(got, 32, 14), 2000000000u % 16384u);
    CHECK_EQ(sbits(got, 46, 10), 511); CHECK_EQ(sbits(got, 56, 10), -511); CHECK_EQ(sbits(got, 66, 9), 255);
    CHECK_EQ(sbits(got, 75, 7), 63); CHECK_EQ(sbits(got, 82, 7), -63); CHECK_EQ(sbits(got, 89, 7), -63);
}

static void test_rates_and_state(void)
{
    int data = 0, state = 0, law = 0;
    fast_init(); memset(&in, 0, sizeof in); memset(&att, 0, sizeof att);
    in.mode = 2; in.reason = 0; in.battery_mv = 24567; in.balance_roll_cd = 345; in.balance_pitch_cd = -112;
    att.heading_cd = -123456;
    /* what the law tells (2.1.1), each field with a value of its own; what does not fit stays at the end of its range */
    const control_told_t told = {.phase = 6, .asked = 8, .age = 12, .sweeps = 2, .to_go = -873, .plan_common = -124, .plan_speed = 80, .grip = 97, .creep = 44,
                                 .stop_cost = 43, .gentle = 15, .strength = 37, .steering = 61, .tyre = 13};
    const control_told_t beyond = {.phase = 9, .asked = 15, .age = 200, .sweeps = 9, .to_go = 5000, .plan_common = -300, .plan_speed = -200, .grip = 255, .creep = 200,
                                   .stop_cost = 99, .gentle = 20, .strength = 70, .steering = 130, .tyre = 40};
    tick_at(1, FAST_50); take(); /* its first state frame */
    for (uint32_t t = 2; t <= 2001; t++) { /* 10 s: 500 data frames; one slow frame a second, the state in even seconds and the law in odd ones */
        in.sample_late = t == 150 || t == 151;
        in.told = t == 1000 ? beyond : told;
        CHECK_EQ(fast_law_due(t), t % 400 == 200);
        tick_at(t, FAST_50);
        const int n = take();
        for (int i = 0; i < n; i++) {
            const uint8_t *f = &got[(unsigned)i * FAST_FRAME_SIZE];
            if ((f[0] & 0x60) == 0x40) {
                state++;
                CHECK_EQ(f[0], 0xC0);
                CHECK_EQ(t % 400, 0); CHECK_EQ(bits(f, 8, 24), t); CHECK_EQ(bits(f, 32, 3), 2); CHECK_EQ(bits(f, 35, 6), 0);
                CHECK_EQ(bits(f, 41, 12), 2456); CHECK_EQ(sbits(f, 53, 18), -12346); /* 0.1 deg, rounded away from 0 */
                CHECK_EQ(sbits(f, 71, 11), 345); CHECK_EQ(sbits(f, 82, 11), -112);
                CHECK_EQ(bits(f, 93, 3), t == 400 ? 2 : 0);    /* two late samples before the first of them, told once */
            } else if ((f[0] & 0x60) == 0x60) {
                law++;
                CHECK_EQ(f[0], 0xE0);
                CHECK_EQ(t % 400, 200);
                if (t == 1000) {
                    CHECK_EQ(bits(f, 8, 4), 9); CHECK_EQ(bits(f, 12, 4), 15); CHECK_EQ(bits(f, 16, 6), 63); CHECK_EQ(bits(f, 22, 3), 7);
                    CHECK_EQ(sbits(f, 25, 12), 2047); CHECK_EQ(sbits(f, 37, 8), -127); CHECK_EQ(sbits(f, 45, 8), -127);
                    CHECK_EQ(bits(f, 53, 8), 255); CHECK_EQ(bits(f, 61, 7), 127); CHECK_EQ(bits(f, 68, 6), 63); CHECK_EQ(bits(f, 74, 4), 15);
                    CHECK_EQ(bits(f, 78, 6), 63); CHECK_EQ(bits(f, 84, 7), 127); CHECK_EQ(bits(f, 91, 5), 31);
                } else {
                    CHECK_EQ(bits(f, 8, 4), 6); CHECK_EQ(bits(f, 12, 4), 8); CHECK_EQ(bits(f, 16, 6), 12); CHECK_EQ(bits(f, 22, 3), 2);
                    CHECK_EQ(sbits(f, 25, 12), -873); CHECK_EQ(sbits(f, 37, 8), -124); CHECK_EQ(sbits(f, 45, 8), 80);
                    CHECK_EQ(bits(f, 53, 8), 97); CHECK_EQ(bits(f, 61, 7), 44); CHECK_EQ(bits(f, 68, 6), 43); CHECK_EQ(bits(f, 74, 4), 15);
                    CHECK_EQ(bits(f, 78, 6), 37); CHECK_EQ(bits(f, 84, 7), 61); CHECK_EQ(bits(f, 91, 5), 13);
                }
            } else {
                data++;
                CHECK_EQ(t % 4, 0); CHECK_EQ(f[0], 0x80 | ((t / 4) & 31));
            }
        }
    }
    CHECK_EQ(data, 500); CHECK_EQ(state, 5); CHECK_EQ(law, 5); /* 13 bytes of slow frames a second, as before the law's frame */

    /* a change of mode is told at once, with the reason */
    in.mode = 3; in.reason = 5; tick_at(2002, FAST_50);
    CHECK_EQ(take(), 1); CHECK_EQ(got[0], 0xC0); CHECK_EQ(bits(got, 32, 3), 3); CHECK_EQ(bits(got, 35, 6), 5);
    in.reason = 200; in.battery_mv = 65535; att.heading_cd = 2621440 + 70; in.balance_roll_cd = 5000; in.mode = 4; tick_at(2003, FAST_50);
    CHECK_EQ(take(), 1); CHECK_EQ(bits(got, 35, 6), 63); CHECK_EQ(bits(got, 41, 12), 4095); CHECK_EQ(sbits(got, 53, 18), 7); CHECK_EQ(sbits(got, 71, 11), 1023);

    /* the slower rate: every 8 ticks, means over 8, its own kind; the stretch under way is dropped at the change */
    data = 0;
    set(100, 200, 300, 200, -200, -2, 560, -560, 960);
    for (uint32_t t = 2004; t <= 2400; t++) {
        tick_at(t, FAST_25);
        const int n = take();
        for (int i = 0; i < n; i++) {
            const uint8_t *f = &got[(unsigned)i * FAST_FRAME_SIZE];
            if ((f[0] & 0x40) != 0u) { continue; } /* a slow frame: the state, or the law */
            data++;
            CHECK_EQ(t % 8, 0); CHECK_EQ(f[0], 0xA0 | ((t / 8) & 31)); CHECK(t >= 2016);
            CHECK_EQ(sbits(f, 46, 10), 40); CHECK_EQ(sbits(f, 56, 10), -40); CHECK_EQ(sbits(f, 66, 9), -8);
            CHECK_EQ(sbits(f, 75, 7), 10); CHECK_EQ(sbits(f, 82, 7), -10); CHECK_EQ(sbits(f, 89, 7), 10);
        }
    }
    CHECK_EQ(data, (2400 - 2016) / 8 + 1);
}

static void test_queue_and_off(void)
{
    fast_init(); memset(&in, 0, sizeof in); memset(&att, 0, sizeof att);
    in.mode = 2;
    /* nobody takes them: the queue keeps the oldest twelve, and the count of the next one taken shows the gap */
    for (uint32_t t = 1; t <= 400; t++) { tick_at(t, FAST_50); }
    CHECK_EQ(take(), FAST_QUEUE);
    CHECK_EQ(got[0], 0xC0); CHECK_EQ(got[FAST_FRAME_SIZE], 0x80 | 1); CHECK_EQ(got[11 * FAST_FRAME_SIZE], 0x80 | 11); /* ticks 4 to 44 */
    for (uint32_t t = 401; t <= 404; t++) { tick_at(t, FAST_50); }
    CHECK_EQ(take(), 1); CHECK_EQ(got[0], 0x80 | (101 & 31));
    /* taken a few at a time: whole frames only */
    for (uint32_t t = 405; t <= 420; t++) { tick_at(t, FAST_50); }
    CHECK_EQ(fast_take(got, 12), 0); CHECK_EQ(fast_take(got, 2 * FAST_FRAME_SIZE + 5), 2 * FAST_FRAME_SIZE); CHECK_EQ(fast_take(got, sizeof got), 2 * FAST_FRAME_SIZE);
    /* off: what waits is dropped, and nothing more comes */
    for (uint32_t t = 421; t <= 440; t++) { tick_at(t, FAST_50); }
    tick_at(441, FAST_OFF);
    CHECK_EQ(fast_take(got, sizeof got), 0);
    for (uint32_t t = 442; t <= 900; t++) { tick_at(t, FAST_OFF); }
    CHECK_EQ(fast_take(got, sizeof got), 0);
    /* on again: the state first */
    tick_at(901, FAST_25); CHECK_EQ(take(), 1); CHECK_EQ(got[0], 0xC0); CHECK_EQ(bits(got, 8, 24), 901);
}

/* What a code cannot say is carried: the codes of a stretch add up to the wheel's way (F4: at 25 a second each frame lost up to a count, always the same way). */
static void test_carry(void)
{
    fast_init(); memset(&in, 0, sizeof in); memset(&att, 0, sizeof att);
    int32_t drive = 0, fly = 0, way = 0, turned = 0;
    for (uint32_t t = 2001; t <= 2000 + 8 * 41; t++) {
        const int d = t % 8u == 3u ? -1 : 0, a = 7;     /* one count of the drive wheel in every frame: half a code; 7 counts a tick of wheel A: 2.8 codes a frame */
        set(0, 0, 0, a, 0, d, 0, 0, 0);
        tick_at(t, FAST_25);
        way += d; turned += a;                            /* on at tick 2001: the first stretch is whole, its frame is that of tick 2008 */
        const int n = take();
        for (int i = 0; i < n; i++) {
            const uint8_t *f = &got[(unsigned)i * FAST_FRAME_SIZE];
            if (((f[0] >> 5) & 3u) >= 2u) { continue; } /* a slow frame: the state, or the law */
            CHECK_EQ((f[0] >> 5) & 3u, 1u);              /* data at 25 a second */
            drive += sbits(f, 66, 9); fly += sbits(f, 46, 10);
        }
    }
    CHECK_EQ(way, -41);
    CHECK(way - 2 * drive <= 1 && 2 * drive - way <= 1);                           /* a code is two counts a frame: within half a code of the way */
    CHECK(fly * 40 - turned <= 20 && turned - fly * 40 <= 20);                    /* a code is 40 counts a frame here */
}

/* 2.3.0: a note for the app is a frame of the same size with a start byte that no fast data has; only while the fast data is on. */
static void test_note(void)
{
    fast_init(); memset(&in, 0, sizeof in); memset(&att, 0, sizeof att);
    CHECK(!fast_note(5000, NOTE_BUMP, 1, 2, -123, 4567));               /* off: nothing is queued, and the caller is told */
    CHECK_EQ(fast_take(got, sizeof got), 0);
    tick_at(5001, FAST_50); CHECK_EQ(take(), 1);                        /* on: the state frame */
    CHECK(fast_note(0x123456, NOTE_BUMP, 1, 2, -123, 4567));
    CHECK_EQ(fast_take(got, sizeof got), FAST_FRAME_SIZE);
    CHECK_EQ(got[0], BB_FRAME_NOTE);
    CHECK_EQ(crc8_smbus(got, FAST_FRAME_SIZE - 1u), got[FAST_FRAME_SIZE - 1u]);
    CHECK_EQ(bits(got, 8, 24), 0x123456); CHECK_EQ(bits(got, 32, 4), NOTE_BUMP); CHECK_EQ(bits(got, 36, 4), 1); CHECK_EQ(bits(got, 40, 4), 2);
    CHECK_EQ(sbits(got, 44, 16), -123); CHECK_EQ(sbits(got, 60, 16), 4567); CHECK_EQ(bits(got, 76, 20), 0);
    CHECK(fast_note(7, NOTE_ORDER, 3, 3, 1, -250));                    /* 3.1.0: a note from 16 on has its upper bits behind the two numbers */
    CHECK_EQ(fast_take(got, sizeof got), FAST_FRAME_SIZE);
    CHECK_EQ(bits(got, 32, 4) | bits(got, 76, 4) << 4, NOTE_ORDER); CHECK_EQ(bits(got, 36, 4), 3); CHECK_EQ(sbits(got, 60, 16), -250); CHECK_EQ(bits(got, 80, 16), 0);
    CHECK(fast_note(0x123456, NOTE_BUMP, 1, 2, -123, 4567));
    CHECK_EQ(fast_take(got, sizeof got), FAST_FRAME_SIZE);
    printf("NOTE ");
    for (unsigned k = 0; k < FAST_FRAME_SIZE; k++) { printf("%02x", got[k]); }
    printf("\n");
    for (unsigned k = 0; k < FAST_QUEUE; k++) { CHECK(fast_note(k, NOTE_SPENT, 0, 0, 0, 0)); }
    CHECK(!fast_note(99, NOTE_SPENT, 0, 0, 0, 0));                      /* a full queue: not now (fw_tick offers it again) */
    CHECK_EQ(fast_take(got, sizeof got), FAST_QUEUE * FAST_FRAME_SIZE);
}

int main(void)
{
    test_off();
    test_data_frame();
    test_carry();
    test_rates_and_state();
    test_queue_and_off();
    test_note();
    return t_done("fast");
}
