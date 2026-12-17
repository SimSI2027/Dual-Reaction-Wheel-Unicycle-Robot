/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The bench program (REVIEW-S6 G1, G2) with a small simulated robot around it:
 * hand turns, poses, pushes with every combination of levels, the delay, and
 * above all what must never switch a motor on or keep it on.
 */
#include <math.h>
#include <stdlib.h>
#include <string.h>

#include "bench.h"
#include "t.h"

/* ---- the robot on the bench ---- */

static struct {
    /* how this board is wired: what the program has to find out */
    int enable_active, dir_positive[2], fwd_is_ch1, sign[3];
    int delay_half_ms;             /* of the gyro behind the wheel */
    double noise;
    double breaks_away;            /* PWM the drive needs */
    double answer;                 /* how much the body rocks; 0: clamped */
} world;
static double speed[3], left[3], past[64], drift;
static bench_in_t in;
static bench_motor_t out;
static uint32_t ms;
static char heard[200000];
static size_t heard_len;
static int on_for, longest_on;
static uint8_t eeprom[256];
static int eeprom_at;              /* address, 0: none */
static int writes;

uint32_t bench_lock(void) { return 0; }
void     bench_unlock(uint32_t before) { (void)before; }
bool     bench_send_usb(const uint8_t *data, uint16_t len) { (void)data; (void)len; return true; }
bool     bench_send_bt(const uint8_t *data, uint16_t len)
{
    if (heard_len + len + 1u < sizeof heard) {
        memcpy(heard + heard_len, data, len);
        heard_len += len;
        heard[heard_len] = '\0';
    }
    return true;
}
int bench_eeprom_read(uint8_t address, uint16_t at, uint8_t *dst, uint16_t len)
{
    if (address != eeprom_at) { return 1; }
    if (len > 0u) { memcpy(dst, eeprom + at, len); }
    return 0;
}

static double noise(void) { return world.noise * ((double)(rand() % 2001) / 1000.0 - 1.0); }

static void new_board(int variant, bool motors)
{
    memset(&world, 0, sizeof world);
    world.enable_active = variant & 1;
    world.dir_positive[0] = (variant >> 1) & 1;
    world.dir_positive[1] = (variant >> 2) & 1;
    world.fwd_is_ch1 = (variant >> 3) & 1;
    world.sign[0] = variant & 16 ? 1 : -1;
    world.sign[1] = variant & 32 ? 1 : -1;
    world.sign[2] = variant & 64 ? 1 : -1;
    world.breaks_away = 520;
    world.answer = 1.0;
    memset(speed, 0, sizeof speed);
    memset(left, 0, sizeof left);
    memset(past, 0, sizeof past);
    memset(&in, 0, sizeof in);
    drift = 0;
    in.sample = true;
    in.gap_us = 5000;
    in.took_us = 700;
    in.battery_mv = 24500;
    in.accel[2] = 16384;
    on_for = longest_on = 0;
    heard_len = 0;
    heard[0] = '\0';
    ms = 0;
    eeprom_at = 0x50;
    memset(eeprom, 0xFF, sizeof eeprom);
    const bench_start_t s = {.motors = motors, .sensor_ok = true, .clock_ok = true};
    bench_init(&s);
}

/* 5 ms: 20 substeps, so that a delay of half a millisecond shows. */
static void tick_with(const char *text)
{
    double went[3] = {0, 0, 0};
    for (int k = 0; k < 20; k++) {
        for (int i = 0; i < 3; i++) {
            double a = 0;
            if (i < 2) {
                const bool on = (int)out.which == i && (int)out.fly_enable == world.enable_active;
                const double push = on ? (out.power - 145) * 0.92 - 88 : 0;
                const double to = (int)out.side == world.dir_positive[i] ? 1 : -1;
                if (push > 0) { a = to * push; }
                else if (fabs(speed[i]) > 0.2) { a = speed[i] > 0 ? -45 : 45; }
                else { speed[i] = 0; }
            } else {
                const bool on = out.which == BENCH_DRIVE && out.power >= world.breaks_away;
                const double to = (int)out.side == world.fwd_is_ch1 ? 1 : -1;
                a = ((on ? to * 2.5 : 0) - speed[2]) * 60;
            }
            speed[i] += a * 0.00025;
            went[i] += speed[i] * (i < 2 ? 20 : 1) / 20.0;
        }
        memmove(past + 1, past, sizeof past - sizeof past[0]);
        past[0] = speed[0] - speed[1]; /* after this quarter of a millisecond */
    }
    for (int i = 0; i < 3; i++) {
        left[i] += went[i];
        const int whole = (int)left[i];
        left[i] -= whole;
        in.turned[i] = (int16_t)(in.turned[i] + whole * world.sign[i]);
    }
    in.gyro[0] = (int16_t)lround(world.answer * 0.75 * 16.4 * past[2 * world.delay_half_ms] + drift + noise());
    in.gyro[1] = (int16_t)lround(noise());
    in.gyro[2] = (int16_t)lround(noise());
    in.rx = (const uint8_t *)text;
    in.rx_len = (uint16_t)strlen(text);
    bench_tick(&in, &out);
    memset(in.turned, 0, sizeof in.turned);
    on_for = out.which == BENCH_NONE ? 0 : on_for + 1;
    if (on_for > longest_on) { longest_on = on_for; }
    if (out.which != BENCH_NONE) {
        CHECK(out.power > 0 && out.power <= (out.which == BENCH_DRIVE ? 800 : 300));
    } else {
        CHECK_EQ(out.power, 0);
    }
    for (int i = 0; i < 5; i++) { bench_loop(ms++); }
}
static void wait_ticks(int n) { while (n-- > 0) { tick_with(""); } }

/* Sends a line and returns what came back within half a second, without the live line. */
static char answer[8000];
static const char *ask(const char *line)
{
    char text[64];
    size_t from = heard_len;
    snprintf(text, sizeof text, "%s\r", line);
    tick_with(text);
    tick_with("\n");
    wait_ticks(100);
    CHECK(heard_len - from < sizeof answer);
    memcpy(answer, heard + from, heard_len - from + 1u);
    return answer;
}
static bool says(const char *part) { return strstr(answer, part) != NULL; }

/* pulse ... and the number it asks for. */
static const char *push_once(const char *pulse)
{
    char line[40];
    ask(pulse);
    const char *go = strstr(answer, ": go ");
    if (go == NULL) { return answer; }
    snprintf(line, sizeof line, "go %d", atoi(go + 5));
    longest_on = 0;
    ask(line);
    wait_ticks(300); /* the wheel runs out */
    return answer;
}
static bool ever(const char *part) { return strstr(heard, part) != NULL; }
static void forget(void) { heard_len = 0; heard[0] = '\0'; }

/* ---- tests ---- */

static void by_hand(void)
{
    for (int v = 0; v < 128; v += 16) {
        new_board(v, false);
        CHECK(strstr(heard, "BENCH") == NULL); /* nothing is sent before the loop runs */
        wait_ticks(10);
        CHECK(ever("build LOOK"));
        ask("zero");
        for (int i = 0; i < 50; i++) { in.turned[0] = (int16_t)(82 * world.sign[0]); tick_with(""); }
        CHECK(strstr(ask("turn a"), world.sign[0] > 0 ? "FLY_A_ENCODER_SIGN 1" : "FLY_A_ENCODER_SIGN (-1)"));
        ask("turn b");
        CHECK(says("OTHER"));
        ask("zero");
        ask("turn b");
        CHECK(says("Too little"));
        for (int i = 0; i < 50; i++) { in.turned[1] = (int16_t)(82 * world.sign[1]); tick_with(""); }
        CHECK(strstr(ask("TURN  B"), world.sign[1] > 0 ? "FLY_B_ENCODER_SIGN 1" : "FLY_B_ENCODER_SIGN (-1)"));
        ask("zero");
        for (int i = 0; i < 1000; i++) { in.turned[2] = (int16_t)(12 * world.sign[2]); tick_with(""); }
        ask("roll 5");
        CHECK(says("DRIVE_COUNTS_PER_TURN 2400") && says(world.sign[2] > 0 ? "DRIVE_ENCODER_SIGN 1" : "DRIVE_ENCODER_SIGN (-1)"));
        CHECK(!strstr(ask("roll"), "DRIVE_COUNTS") && !strstr(ask("roll 0"), "#define") && !strstr(ask("roll 99"), "#define"));
        ask("board");
        CHECK(says("DRIVE_COUNTS_PER_TURN 2400") && says("BOARD_FLY_ENABLE_ACTIVE BOARD_OPEN"));
    }
}

/* Every way the sensor can sit: the axes found must turn the poses into the body axes of core/attitude.c. */
static void poses(void)
{
    int tried = 0;
    for (int back = 0; back < 3; back++) {
        for (int right = 0; right < 3; right++) {
            for (int signs = 0; signs < 4 && back != right; signs++) {
                const int sb = signs & 1 ? 1 : -1, sr = signs & 2 ? 1 : -1; /* sensor axis "back" points sb backward, "right" sr to the right */
                const int third = 3 - back - right;
                const int su = sb * sr * ((back + 1) % 3 == right ? 1 : -1);
                char want[60];
                tried++;
                new_board(0, false);
#define POSE(x, y, z) (in.accel[back] = (int16_t)((x) * sb), in.accel[right] = (int16_t)((y) * sr), in.accel[third] = (int16_t)((z) * su))
                POSE(0, 0, 16384);
                ask("forward");
                wait_ticks(150);
                CHECK(ever("First hold it upright"));
                ask("up");
                wait_ticks(150);
                CHECK(ever("Upright noted"));
                POSE(11585, 300, 11585); /* leaning forward: the back of the robot faces up */
                ask("forward");
                wait_ticks(150);
                CHECK(ever("Forward noted"));
                POSE(9000, 9000, 10000);
                ask("left");
                wait_ticks(150);
                CHECK(ever("Not clear"));
                POSE(-200, 11585, 11585); /* leaning left: its right side faces up */
                forget();
                ask("left");
                wait_ticks(150);
                snprintf(want, sizeof want, sb > 0 ? "ROLL_AXIS %d\r\n#define BOARD_IMU_ROLL_SIGN 1" : "ROLL_AXIS %d\r\n#define BOARD_IMU_ROLL_SIGN (-1)", back);
                CHECK(ever(want));
                snprintf(want, sizeof want, sr > 0 ? "PITCH_AXIS %d\r\n#define BOARD_IMU_PITCH_SIGN (-1)" : "PITCH_AXIS %d\r\n#define BOARD_IMU_PITCH_SIGN 1", right);
                CHECK(ever(want));
                /* leaned right instead of left: the third axis gives it away */
                POSE(0, -11585, 11585);
                ask("left");
                wait_ticks(150);
                CHECK(ever("contradict"));
            }
        }
    }
    CHECK_EQ(tried, 24);
    new_board(0, false);
    in.accel[2] = 12000;
    ask("up");
    wait_ticks(150);
    CHECK(ever("No sensor axis"));
    in.accel[2] = 16384;
    ask("up");
    drift = 500;
    wait_ticks(150);
    CHECK(ever("It moved"));
}

static void look_has_no_motors(void)
{
    new_board(0, false);
    CHECK(strstr(ask("enable 0"), "no motor code") && strstr(ask("pulse a 1 300"), "no motor code") && strstr(ask("go 10"), "Refused"));
    CHECK_EQ(longest_on, 0);
    ask("?");
    CHECK(says("eeprom") && !says("pulse"));
}

/* All 128 boards: from nothing known to all seven values the motors have to tell. */
static void every_wiring(void)
{
    for (int v = 0; v < 128; v++) {
        char want[80];
        new_board(v, true);
        ask("zero");
        for (int w = 0; w < 2; w++) {
            for (int i = 0; i < 50; i++) { in.turned[w] = (int16_t)(82 * world.sign[w]); tick_with(""); }
            ask(w == 0 ? "turn a" : "turn b");
            ask("zero");
        }
        for (int i = 0; i < 1000; i++) { in.turned[2] = (int16_t)(12 * world.sign[2]); tick_with(""); }
        ask("roll 5");
        CHECK(strstr(ask("pulse a 1 300"), "first say which level"));
        forget();
        ask("enable 0");
        push_once("pulse a 1 300");
        CHECK_EQ(longest_on, 40);
        if (world.enable_active == 1) {
            CHECK(ever("It did not turn") && !ever("#define"));
            forget();
            ask("enable 1");
            push_once("pulse a 1 300");
        }
        snprintf(want, sizeof want, "FLY_ENABLE_ACTIVE %d", world.enable_active);
        CHECK(ever(want));
        snprintf(want, sizeof want, "FLY_A_DIR_POSITIVE %d", world.dir_positive[0]);
        CHECK(ever(want));
        forget();
        push_once("pulse b 0 300");
        snprintf(want, sizeof want, "FLY_B_DIR_POSITIVE %d", world.dir_positive[1]);
        CHECK(ever(want));
        forget();
        push_once("pulse d 1 400");
        CHECK(ever("100 more") && !ever("#define"));
        push_once("pulse d 1 500");
        CHECK(!ever("#define"));
        push_once("pulse d 0 600");
        snprintf(want, sizeof want, "DRIVE_FWD_IS_CH1 %d", world.fwd_is_ch1);
        CHECK(ever(want));
    }
}

/* What ends a push, and that it ends within the tick. */
static void start_push(const char *pulse)
{
    char line[24];
    ask(pulse);
    snprintf(line, sizeof line, "go %d\r\n", atoi(strstr(answer, ": go ") + 5));
    tick_with(line);
    for (int i = 0; i < 25 && out.which == BENCH_NONE; i++) { tick_with(""); }
    CHECK(out.which != BENCH_NONE);
    wait_ticks(5);
    CHECK(out.which != BENCH_NONE);
}

static void ends(void)
{
    static const char *const KEYS[] = {"s", "\r", "x", " ", "stop\r"};
    new_board(1 + 16 + 32 + 64, true);
    ask("enable 1");
    for (unsigned i = 0; i < sizeof KEYS / sizeof KEYS[0]; i++) {
        start_push("pulse a 1 300 500");
        tick_with(KEYS[i]);
        CHECK_EQ(out.which, BENCH_NONE);
        wait_ticks(400);
        CHECK(ever("stopped by a received key"));
        tick_with("\r");
        forget();
    }
    start_push("pulse a 1 300 500");
    in.sample = false;
    tick_with("");
    CHECK_EQ(out.which, BENCH_NONE);
    in.sample = true;
    wait_ticks(400);
    start_push("pulse a 1 300 500");
    drift = 1700; /* it falls over */
    tick_with("");
    CHECK_EQ(out.which, BENCH_NONE);
    drift = 0;
    wait_ticks(400);
    start_push("pulse d 1 500 500");
    in.turned[2] = 30; /* the wheel races */
    tick_with("");
    CHECK_EQ(out.which, BENCH_NONE);
    wait_ticks(400);
    start_push("pulse b 1 300 500");
    in.turned[1] = -700;
    tick_with("");
    CHECK_EQ(out.which, BENCH_NONE);
    wait_ticks(400);
    /* the longest there is */
    push_once("pulse a 1 300 500");
    CHECK_EQ(longest_on, 100);
}

static void refusals(void)
{
    static const char *const BAD[] = {"pulse", "pulse a", "pulse a 1", "pulse a 2 300", "pulse a 1 301", "pulse a 1 99", "pulse a 1 3000", "pulse a 1 -300",
                                      "pulse b 1 300 501", "pulse b 1 300 49", "pulse b 1 300 99999999", "pulse c 1 300", "pulse d 1 399", "pulse d 1 501",
                                      "pulse d 1 801", "pulse d 3 400", "go", "go 1", "start", "79 62 01", "pulse a 1 300x", "enable 2", "enable"};
    new_board(0, true);
    ask("enable 0");
    for (unsigned i = 0; i < sizeof BAD / sizeof BAD[0]; i++) {
        ask(BAD[i]);
        CHECK(strstr(answer, "READY") == NULL && strstr(answer, "go ") == NULL);
    }
    CHECK_EQ(longest_on, 0);

    /* a wrong number, a number used twice, and one that came too late */
    char line[24];
    ask("pulse a 1 300");
    const int code = atoi(strstr(answer, ": go ") + 5);
    snprintf(line, sizeof line, "go %d", code == 99 ? 10 : code + 1);
    ask(line);
    CHECK(says("Refused"));
    snprintf(line, sizeof line, "go %d", code);
    ask(line);
    CHECK(says("Refused") && longest_on == 0);
    ask("pulse a 1 300");
    snprintf(line, sizeof line, "go %d", atoi(strstr(answer, ": go ") + 5));
    ask(line);
    CHECK_EQ(longest_on, 40);
    longest_on = 0;
    ask(line);
    CHECK(says("Refused"));
    wait_ticks(600);
    CHECK_EQ(longest_on, 0);
    ask("pulse a 1 300");
    snprintf(line, sizeof line, "go %d", atoi(strstr(answer, ": go ") + 5));
    wait_ticks(2000);
    ask(line);
    CHECK(says("Refused") && longest_on == 0);
    ask("pulse a 1 300");
    snprintf(line, sizeof line, "go %d", atoi(strstr(answer, ": go ") + 5));
    ask("stop");
    ask(line);
    CHECK(says("Refused") && longest_on == 0);

    /* something still moves: a wheel, the body */
    forget();
    speed[0] = 60;
    ask("pulse a 1 300");
    snprintf(line, sizeof line, "go %d", atoi(strstr(answer, ": go ") + 5));
    ask(line);
    CHECK(ever("something was moving") && longest_on == 0);
    wait_ticks(400);

    /* no second push right after the first */
    push_once("pulse a 1 300");
    ask("pulse a 1 300");
    start_push("pulse a 1 300 50");
    while (out.which != BENCH_NONE) { tick_with(""); }
    wait_ticks(45);
    ask("pulse a 1 300");
    CHECK(says("one second of rest"));

    /* sensor gone, watchdog reset, USB power only */
    wait_ticks(300);
    in.sample = false;
    CHECK(strstr(ask("pulse a 1 300"), "no angle sensor"));
    for (int fault = 0; fault < 2; fault++) {
        new_board(0, true);
        const bench_start_t s = {.motors = true, .sensor_ok = fault != 0, .clock_ok = true, .by_watchdog = fault == 1};
        bench_init(&s);
        ask("enable 0");
        CHECK(strstr(ask("pulse a 1 300"), "Refused"));
    }
    new_board(0, true);
    ask("enable 0");
    in.battery_mv = 4900;
    push_once("pulse a 1 300");
    CHECK(ever("dry run") && !ever("#define"));
}

/* FABLE-S8, finding 1: the drive's power goes up by steps of 100, and only a push that really ran is a step. */
static void drive_steps(void)
{
    for (int way = 0; way < 2; way++) { /* 0: refused starts, because the body moves; 1: dry runs, battery off */
        new_board(1 + 16 + 32 + 64, true);
        if (way == 1) { in.battery_mv = 4900; }
        for (int power = 500; power <= 700; power += 100) {
            char line[40];
            drift = way == 0 ? 1000 : 0;
            snprintf(line, sizeof line, "pulse d 1 %d 100", power);
            push_once(line);
            CHECK(power > 500 || ever(way == 0 ? "something was moving" : "dry run"));
            drift = 0;
            wait_ticks(300);
        }
        in.battery_mv = 24500;
        longest_on = 0;
        CHECK(strstr(ask("pulse d 1 600 100"), "at most 100 more"));
        CHECK_EQ(longest_on, 0);
        push_once("pulse d 1 500 100"); /* a real one: the next step is free, the one after it not */
        CHECK(longest_on == 20 && strstr(ask("pulse d 1 700 100"), "at most 100 more"));
        push_once("pulse d 1 600 100");
        CHECK_EQ(longest_on, 20);
    }
}

static void sensor_delay(void)
{
    srand(1);
    for (int late = 0; late <= 30; late += 3) {
        char line[40];
        new_board(1 + 2 + 16, true);
        world.delay_half_ms = late;
        world.noise = 14; /* evenly spread: 8 counts standard deviation, as in the recordings */
        ask("enable 1");
        CHECK(strstr(ask("delay"), "No push"));
        for (int i = 0; i < 8; i++) {
            snprintf(line, sizeof line, "pulse %c %d 300 400", "ab"[i % 2], i / 2 % 2);
            push_once(line);
            if (i == 2) { CHECK(strstr(ask("delay"), "eight pushes")); }
        }
        ask("delay");
        const char *at = strstr(answer, "The gyro is ");
        CHECK(at != NULL);
        const double got = at ? atof(at + 12) : -99;
        CHECK(fabs(got - late * 0.5) <= 1.5);
        if (late <= 16) { CHECK(says("GOOD")); }
        if (late >= 24) { CHECK(says("TOO LATE")); }
        printf("%s%.1f as %.1f%s", late ? ", " : "  delay, ms: ", late * 0.5, got, late == 30 ? "\n" : "");
    }
    new_board(1 + 2 + 16, true);
    world.answer = 0.0; /* held too tightly */
    world.noise = 14;
    ask("enable 1");
    for (int i = 0; i < 8; i++) { push_once("pulse a 1 300 400"); }
    CHECK(strstr(ask("delay"), "too poor"));
    ask("delay clear");
    CHECK(strstr(ask("delay"), "No push"));
}

static void eeprom_and_statistics(void)
{
    new_board(0, false);
    CHECK(strstr(ask("eeprom"), "answers at 80 ") && says("blank"));
    eeprom[130] = 7;
    CHECK(strstr(ask("eeprom"), "hold data"));
    eeprom_at = 0x51;
    CHECK(strstr(ask("eeprom"), "answers at 81 ") && !says("Bytes"));
    eeprom_at = 0;
    CHECK(strstr(ask("eeprom"), "No EEPROM"));
    CHECK_EQ(writes, 0);
    in.false_edges = 3;
    ask("zero");
    in.false_edges = 5;
    in.sample = false;
    wait_ticks(2);
    in.sample = true;
    in.gap_us = 5077;
    wait_ticks(1);
    CHECK(strstr(ask("stats"), "missed samples 2, false edges 2,") && says("to 5077 us"));
}

/* Whatever arrives: no push without a right confirmation, no line that kills the program. */
static void noise_on_the_link(void)
{
    static const char ALPHABET[] = "abdgoplseunt 0123456789\r\n;-";
    srand(2);
    new_board(0, true);
    ask("enable 0");
    for (int i = 0; i < 60000; i++) {
        char text[9];
        const int n = rand() % 8;
        for (int k = 0; k < n; k++) { text[k] = rand() % 4 ? ALPHABET[(unsigned)rand() % (sizeof ALPHABET - 1u)] : (char)(1 + rand() % 254); }
        text[n] = '\0';
        tick_with(text);
        if (heard_len > sizeof heard / 2) { forget(); }
    }
    CHECK_EQ(longest_on, 0);
}

int main(void)
{
    by_hand();
    poses();
    look_has_no_motors();
    every_wiring();
    ends();
    refusals();
    drive_steps();
    sensor_delay();
    eeprom_and_statistics();
    noise_on_the_link();
    return t_done("bench");
}
