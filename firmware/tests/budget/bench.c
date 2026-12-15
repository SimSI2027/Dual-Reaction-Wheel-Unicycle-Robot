/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The pieces whose instructions scripts/budget.py counts, on an emulated
 * Cortex-M3. A *_setup() prepares (not counted); the matching function is the
 * piece counted.
 */
#include <string.h>

#include "bl_verify.h"
#include "crc.h"
#include "fw_tick.h"
#include "sha256.h"
#include "stub/stub_control.h"

int main(void) { return 0; }

static fw_tick_in_t in;
static fw_tick_out_t out;
static uint8_t rx[32];
static int16_t jitter;

static void posture(void)
{
    memset(&in, 0, sizeof in);
    in.sample_new = true;
    in.battery_mv = 24000;
    in.accel[0] = 286;
    in.accel[1] = 857;
    in.accel[2] = 16359;
    in.enc_fly_a = 3;
}

static void one(uint16_t rx_len)
{
    in.gyro[0] = (int16_t)(jitter++ % 3);
    in.rx = rx;
    in.rx_len = rx_len;
    fw_tick(&in, &out);
}

static const uint8_t START[5] = {0x79, 0x62, 0x01, 0x0A, 0x0D};

static void power_on(uint32_t ticks)
{
    const sup_boot_t boot = {.sensor_ok = true, .storage_ok = true, .clock_ok = true};
    posture();
    fw_init(&boot);
    for (uint32_t i = 0; i < ticks; i++) { one(0); }
}

/* a tick with the motors off */
void idle_setup(void) { power_on(1000); }
void idle_tick(void) { one(0); }

/* a tick with the motors on; a command frame has just arrived */
static void running(uint32_t until)
{
    static const uint8_t NEUTRAL[6] = {0x79, 0x64, 0xFF, 0xFF, 0x0A, 0x0D};
    power_on(1200);
    memcpy(rx, START, 5);
    one(5);
    stub_fly_a = 500;
    stub_fly_b = -500;
    while (1201u + 1u < until) {
        memcpy(rx, NEUTRAL, 6);
        one(until % 400u == 0u ? 6 : 0);
        until--;
    }
    memcpy(rx, NEUTRAL, 6);
}
void running_setup(void) { running(1700); }
void running_tick(void) { one(6); }

/* the worst found: motors on, the once-a-second F2 frame, a full receive buffer of commands */
void worst_setup(void)
{
    static const uint8_t BURST[32] = {0x79, 0x62, 0x08, 0x0A, 0x0D, 0x79, 0x64, 0x00, 0x2D, 0x0A, 0x0D, 0x79, 0x78, 0x10,
                                      0x00, 0x10, 0x00, 0x0A, 0x0D, 0xAA, 0xAF, 0x05, 0x31, 0x32, 0x33, 0x0A, 0x0D, 0x79,
                                      0x62, 0x08, 0x0A, 0x0D};
    power_on(1200);
    memcpy(rx, START, 5);
    one(5);
    stub_fly_a = 500;
    stub_fly_b = -500;
    for (int i = 1202; i < 1599; i++) { one(0); } /* the next tick is number 1600: F2 */
    memcpy(rx, BURST, sizeof BURST);
}
void worst_tick(void) { one(32); }

/* main loop: the status line */
static char line[STATUS_LINE_MAX];
static status_in_t status;
void status_setup(void)
{
    power_on(500);
    fw_status(&status);
}
void status_line(void) { (void)status_line_format(line, sizeof line, &status); }

/* bootloader at start-up: hash of 1 KB of the image; at the end of an update: one signature check */
static uint8_t block[1024];
static sha256_t sha;
void sha_setup(void) { sha256_init(&sha); }
void sha_1k(void) { sha256_update(&sha, block, sizeof block); }

/* RFC 8032, 7.1, test 3 */
static const uint8_t KEY[32] = {0xfc, 0x51, 0xcd, 0x8e, 0x62, 0x18, 0xa1, 0xa3, 0x8d, 0xa4, 0x7e, 0xd0, 0x02, 0x30, 0xf0, 0x58,
                                0x08, 0x16, 0xed, 0x13, 0xba, 0x33, 0x03, 0xac, 0x5d, 0xeb, 0x91, 0x15, 0x48, 0x90, 0x80, 0x25};
static const uint8_t SIG[64] = {
    0x62, 0x91, 0xd6, 0x57, 0xde, 0xec, 0x24, 0x02, 0x48, 0x27, 0xe6, 0x9c, 0x3a, 0xbe, 0x01, 0xa3,
    0x0c, 0xe5, 0x48, 0xa2, 0x84, 0x74, 0x3a, 0x44, 0x5e, 0x36, 0x80, 0xd7, 0xdb, 0x5a, 0xc3, 0xac,
    0x18, 0xff, 0x9b, 0x53, 0x8d, 0x16, 0xf2, 0x90, 0xae, 0x67, 0xf7, 0x60, 0x98, 0x4d, 0xc6, 0x59,
    0x4a, 0x7c, 0x15, 0xe9, 0x71, 0x6e, 0xd2, 0x8d, 0xc0, 0x27, 0xbe, 0xce, 0xea, 0x1e, 0xc4, 0x0a};
volatile uint32_t verified;
void verify_setup(void) { verified = 0; }
void verify(void)
{
    static const uint8_t MSG[2] = {0xaf, 0x82};
    verified = bl_verify_ed25519(SIG, MSG, 2, KEY) ? 1u : 0u;
}

/* the stand-in attitude filter alone, to say how much of a tick it is */
static attitude_t att;
void filter_setup(void)
{
    posture();
    attitude_init();
    for (int i = 0; i < 300; i++) { attitude_update(in.gyro, in.accel, true, false, &att); }
}
void filter(void) { attitude_update(in.gyro, in.accel, true, false, &att); }
