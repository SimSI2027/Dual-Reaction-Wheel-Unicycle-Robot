/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * H8: the status line. Exact lines for known values, the settings pages
 * (PR-14, PR-16, PR-17, PR-18) and the extremes. Every line made here is also printed
 * with the prefix "LINE " and checked against the app's pattern (PR-13) by
 * host_tests.py.
 */
#include <string.h>

#include "modules.h"
#include "t.h"

static status_in_t in;
static char line[STATUS_LINE_MAX + 1];

static const char *format(void)
{
    uint16_t n = status_line_format(line, STATUS_LINE_MAX, &in);
    CHECK(n > 0 && n <= STATUS_LINE_MAX);
    line[n] = 0;
    printf("LINE %s", line);
    return line;
}

static void expect(const char *want)
{
    const char *got = format();
    CHECK(strcmp(got, want) == 0);
    if (strcmp(got, want) != 0) { printf("  got  %s  want %s", got, want); }
}

int main(void)
{
    memset(&in, 0, sizeof in);
    in.roll_cd = 174; in.pitch_cd = -9904; in.battery_mv = 24600; in.page = 1;
    in.gain[0] = 700; in.gain[1] = 3; in.gain[2] = 33; in.gain[3] = 5; in.gain[4] = 25;
    for (int i = 5; i < 15; i++) { in.gain[i] = (uint32_t)i * 100u; }
    expect("A:1.7B:-99.0C:24.60VD:0E:0F:0G700H3I33J5K25;\r\n");
    in.page = 2; expect("A:1.7B:-99.0C:24.60VD:0E:0F:0G500H600I700J800K900;\r\n");
    in.page = 3; expect("A:1.7B:-99.0C:24.60VD:0E:0F:0G1000H1100I1200J1300K1400;\r\n");

    in.page = 4; in.zero_roll_cd = 300; in.zero_pitch_cd = -50; in.reason = 23; in.flags = 0x0FFF;
    expect("A:1.7B:-99.0C:24.60VD:0E:0F:0G300H-50I250J23K31;\r\n");   /* PR-16: flags 1 to 16 only */
    in.page = 5;
    expect("A:1.7B:-99.0C:24.60VD:0E:0F:0G5H4095I0J0K0;\r\n");         /* PR-17: all flags */

    in.page = 6; in.belt[0] = 90; in.belt[1] = 400;
    expect("A:1.7B:-99.0C:24.60VD:0E:0F:0G90H400I0J0K6;\r\n");           /* PR-18: the drive belt */

    /* rounding: half away from zero, no "-0.0" */
    in.page = 1; in.roll_cd = -4; in.pitch_cd = -5; in.battery_mv = 4804; in.fly_a = -3; in.fly_b = 7; in.drive = -12;
    expect("A:0.0B:-0.1C:4.80VD:-3E:7F:-12G700H3I33J5K25;\r\n");
    in.roll_cd = 4; in.pitch_cd = 95; in.battery_mv = 25005;
    expect("A:0.0B:1.0C:25.01VD:-3E:7F:-12G700H3I33J5K25;\r\n");

    /* extremes */
    in.roll_cd = -18000; in.pitch_cd = 18000; in.battery_mv = 65535; in.fly_a = -32768; in.fly_b = 32767; in.drive = -32768;
    for (int i = 0; i < 15; i++) { in.gain[i] = 99999u; }
    expect("A:-180.0B:180.0C:65.54VD:-32768E:32767F:-32768G99999H99999I99999J99999K99999;\r\n");
    in.roll_cd = -2000000000; in.pitch_cd = 2000000000;
    for (int i = 0; i < 15; i++) { in.gain[i] = 0xFFFFFFFFu; }
    format();
    in.page = 4; in.zero_roll_cd = -32768; in.zero_pitch_cd = 32767; in.reason = 255; in.flags = 0xFFFF;
    format();
    in.page = 6; in.belt[0] = in.belt[1] = 0xFFFF; format();
    in.page = 0; format(); /* not a page: shown as page 5, never as settings */

    /* no room: nothing is half written into a longer buffer */
    in.page = 1;
    CHECK_EQ(status_line_format(line, 20, &in), 0);
    CHECK_EQ(status_line_format(line, 0, &in), 0);
    return t_done("status");
}
