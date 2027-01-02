/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The control law's rules that need no plant: limits, what starts from zero,
 * what is kept, the soft start's bound, turns and calibration as state
 * machines (CT-8, CT-11 to CT-17). How well it balances: tests/model.
 */
#include <stdlib.h>
#include <string.h>

#include "t.h"
#include "control_parts.h"
#include "control_alg.h"

static attitude_t att;
static sup_out_t sup;
static control_in_t in;
static control_out_t out;
static bool held_note;

void attitude_heading_held(bool held) { held_note = held; }
void attitude_curves(bool on) { (void)on; }
void attitude_forward(bool on) { (void)on; }
void attitude_forward_ten(bool on) { (void)on; }
float attitude_zero_unsure(void) { return 0.006f; }
void attitude_forward_eleven(bool on, bool free) { (void)on; (void)free; }
uint8_t attitude_zero_lost(void) { return 0; }
bool attitude_knocked(void) { return false; }
void attitude_zero_forgiven(void) { }
void attitude_felt(bool start, int16_t *peak, int16_t *still) { (void)start; *peak = 123; *still = 45; }
static bool scale_known; /* CT-33: the gyro's scale was calibrated and told */
bool attitude_scale_known(void) { return scale_known; }
void attitude_zero_told(int16_t *rate, int16_t *warmth) { *rate = 12; *warmth = 3050; }
int8_t attitude_scale(int right) { return (int8_t)(scale_known ? (right ? -8 : 12) : 0); }

static void upright(void)
{
    memset(&att, 0, sizeof att);
    memset(&sup, 0, sizeof sup);
    memset(&in, 0, sizeof in);
    att.roll_deg = 3.0f;
    att.pitch_deg = 1.0f;
    in.enc_fly_a = 4; /* wheels that turn a little: one that answers with no count at all is taken as stuck */
    in.enc_fly_b = -4;
    in.att = &att;
    in.sup = &sup;
}

static void fresh(void)
{
    upright();
    settings_init();
    control_init();
    (void)control_hold_choose(1); /* 3.4.0: set 5 is on after switch-on; the tests written before it are of set 1, as 67 01 01 chooses it (f25_rides is set 5's, f26_laws set 6's) */
}

static void motors(fw_mode_t mode)
{
    sup.run_started = !sup.motors_on && mode != MODE_OFF;
    sup.mode = mode;
    sup.motors_on = mode == MODE_STARTING || mode == MODE_RUNNING;
    sup.authority_permille = 1000;
}

static void tick(void)
{
    control_step(&in, &out);
    sup.run_started = false;
}

static void ticks(int n) { while (n-- > 0) { tick(); } }

static const sup_event_t *event(uint8_t id)
{
    for (uint8_t i = 0; i < out.n_events; i++) {
        if (out.events[i].id == id) { return &out.events[i]; }
    }
    return NULL;
}

/* The first tick, of at most n, that sends this event. */
static const sup_event_t *until(uint8_t id, int n)
{
    while (n-- > 0) {
        tick();
        if (event(id)) { return event(id); }
    }
    return NULL;
}

static float noise(float size) { return size * (2.0f * (float)rand() / (float)RAND_MAX - 1.0f); }

/* CT-8: whatever comes in, the commands stay within their limits and change by no more than allowed. */
static void limits(void)
{
    for (int round = 0; round < 40; round++) {
        fresh();
        motors(MODE_RUNNING);
        const int hum = (round & 1) != 0 ? 2 * DRIVE_CMD_MAX : 0; /* set 1, the firmware's own from 3.1.2 on: while the wheel hums its command may change by any amount a tick (3.1.1) */
        CHECK(control_hold_choose(hum != 0 ? 1 : 0));
        int32_t a = 0, b = 0, d = 0;
        float size = round < 20 ? 3.0f : 60.0f;
        for (int k = 0; k < 2000; k++) {
            att.roll_deg = 3.0f + noise(size);
            att.pitch_deg = 1.0f + noise(size);
            att.roll_rate = noise(20.0f * size);
            att.pitch_rate = noise(20.0f * size);
            att.turn_rate = noise(10.0f * size);
            att.heading_deg += noise(size);
            in.enc_fly_a = (int16_t)noise(2000.0f);
            in.enc_fly_b = (int16_t)noise(2000.0f);
            in.enc_drive = (int16_t)noise(40.0f);
            if (k % 400 == 100) { control_turn_by((int16_t)noise(3600.0f)); }
            if (k % 700 == 50) { control_calibrate(); }
            sup.direction_active = k % 300 > 200;
            sup.direction_angle = (uint16_t)(k % 360);
            tick();
            CHECK(abs(out.fly_a) <= FLY_CMD_MAX && abs(out.fly_b) <= FLY_CMD_MAX && abs(out.drive) <= DRIVE_CMD_MAX);
            CHECK(abs(out.fly_a - a) <= 801 && abs(out.fly_b - b) <= 801 && abs(out.drive - d) <= 1001 + hum);
            a = out.fly_a;
            b = out.fly_b;
            d = out.drive;
        }
    }
}

/* CT-1, CT-13: no motors, no commands; the soft start's share limits them. */
static void authority(void)
{
    fresh();
    att.roll_deg = 6.0f;
    att.pitch_deg = 5.0f;
    ticks(10);
    CHECK(out.fly_a == 0 && out.fly_b == 0 && out.drive == 0 && out.n_events == 0);
    motors(MODE_STARTING);
    sup.opposed_bounded = true; sup.opposed_bound = HELD_OPPOSED_X2; sup.held_stage = SF_STAGE_IN_HAND;
    for (uint16_t share = 0; share <= 1000; share = (uint16_t)(share + 20)) {
        sup.authority_permille = share;
        tick();
        CHECK(abs(out.fly_a) <= 35 * share / 10 + 1 && abs(out.fly_b) <= 35 * share / 10 + 1 && abs(out.drive) <= 6 * share + 1);
    }
}

/* CT-8: a stop forgets everything that was built up; the second run begins exactly as the first. */
static void from_zero(void)
{
    int32_t first[50][3];
    fresh();
    for (int run = 0; run < 2; run++) {
        upright();
        motors(MODE_RUNNING);
        for (int k = 0; k < 50; k++) {
            tick();
            if (run == 0) { first[k][0] = out.fly_a; first[k][1] = out.fly_b; first[k][2] = out.drive; }
            else { CHECK(first[k][0] == out.fly_a && first[k][1] == out.fly_b && first[k][2] == out.drive); }
        }
        att.roll_deg = 5.0f; /* pushed about for a while: integrators fill */
        att.pitch_deg = 2.0f;
        in.enc_fly_a = 400;
        in.enc_drive = 5;
        ticks(100);
        motors(MODE_OFF);
        ticks(3);
        CHECK(out.fly_a == 0 && out.fly_b == 0 && out.drive == 0);
    }
}

/* CT-13: held in the hands, the body does not answer, and the wheels must not wind up: the law takes where it is held for its target. */
static void held_start(void)
{
    for (int lean = -3; lean <= 3; lean++) {
        float a = 0.0f, b = 0.0f, worst = 0.0f;
        int32_t late[2][4] = {{0}};
        fresh();
        att.roll_deg = 3.0f + 0.5f * (float)lean;
        motors(MODE_STARTING);
        sup.opposed_bounded = true; sup.opposed_bound = HELD_OPPOSED_X2; sup.held_stage = SF_STAGE_IN_HAND;
        for (int k = 0; k < 400; k++) {
            sup.authority_permille = (uint16_t)(k < 50 ? 20 * k : 1000);
            in.enc_fly_a = (int16_t)(20.0f * a);
            in.enc_fly_b = (int16_t)(20.0f * b);
            tick();
            memmove(&late[0][1], &late[0][0], 3 * sizeof late[0][0]);
            memmove(&late[1][1], &late[1][0], 3 * sizeof late[1][0]);
            late[0][0] = out.fly_a;
            late[1][0] = out.fly_b;
            /* a plain reaction wheel: pushes above its dead band, nothing else */
            for (int w = 0; w < 2; w++) {
                float *s = w ? &b : &a, u = (float)late[w][3], dead = 146.0f + 4.7f * fabsf(*s);
                float push = fabsf(u) > dead ? 0.9f * (fabsf(u) - dead) * (u > 0.0f ? 1.0f : -1.0f) : 0.0f;
                *s += 0.005f * (push - (*s > 0.0f ? 30.0f : *s < 0.0f ? -30.0f : 0.0f));
            }
            worst = fmaxf(worst, fabsf(a - b) / 2.0f);
        }
        if (!(worst <= 0.5f * HELD_OPPOSED_X2 + 1.5f)) { printf("  lean %d: opposed %.1f\n", lean, (double)worst); }
        CHECK(worst <= 0.5f * HELD_OPPOSED_X2 + 1.5f); /* within the bound of the hand and what the last push carries them over: the catch has their range */
    }
}

/* Reaction wheels that run as they are told, 3 ticks late, and a body that they turn on a floor that rubs: what a turn by angle needs since it winds the
   wheels up first (2.1.0). The balance is not in it: both report
   their mean. */
static float wheel[2], turning;
static int32_t told[2][4];

static void at_rest(void)
{
    memset(wheel, 0, sizeof wheel);
    memset(told, 0, sizeof told);
    turning = 0.0f;
}

static void world_tick(void)
{
    const float before = wheel[0] + wheel[1];
    in.enc_fly_a = in.enc_fly_b = (int16_t)(10.0f * before); /* what they turn apart is the balance's */
    att.turn_rate = turning;
    att.heading_deg += DT * turning;
    tick();
    for (int w = 0; w < 2; w++) {
        memmove(&told[w][1], &told[w][0], 3 * sizeof told[w][0]);
        told[w][0] = w ? out.fly_b : out.fly_a;
        const float u = (float)told[w][3], s = wheel[w], dead = 146.0f + 4.7f * fabsf(s); /* a motor pushes above its dead band; below, the wheel runs on */
        const float push = fabsf(u) > dead ? 0.9f * (fabsf(u) - dead) * (u > 0.0f ? 1.0f : -1.0f) : 0.0f;
        wheel[w] += DT * (push - (s > 0.0f ? 30.0f : s < 0.0f ? -30.0f : 0.0f));
    }
    const float push = -2.07f * (wheel[0] + wheel[1] - before) / DT, dir = turning != 0.0f ? (turning > 0.0f ? 1.0f : -1.0f) : push > 0.0f ? 1.0f : -1.0f;
    if (turning != 0.0f || fabsf(push) > 60.5f) {
        const float rate = turning + DT * (push - dir * 60.5f - 4.45f * turning);
        turning = rate * dir < 0.0f ? 0.0f : rate;
    }
}

/* CT-12: a turn by angle begins, ends and is reported; what may end it, ends it. */
static void turns(void)
{
    const sup_event_t *e;
    fresh();
    at_rest();
    att.heading_deg = 100.0f;
    motors(MODE_RUNNING);
    ticks(10);
    CHECK(!control_turning() && !control_turn_end());
    CHECK(control_turn_by(900));
    CHECK(control_turning() && !control_turn_by(100)); /* one at a time */
    e = until(EVENT_TURN_BEGUN, 1);
    CHECK(e && e->a == 1900 && e->b == 1000 && (out.flags & FLAG_TURNING));
    for (int k = 0; k < 60; k++) { world_tick(); }
    CHECK(wheel[0] > 2.0f || wheel[1] > 2.0f); /* 2.5.0: the soft turn (law 0) winds its wheels up the other way first, slowly, and then sweeps. (2.4.0 swept at once, from wheels that
                                                  it had wound up while it stood, and that winding turned the body: flight 2) */
    float lowest = 0.0f, fastest = 0.0f;
    e = NULL;
    for (int k = 0; k < 8000 && !e; k++) {
        world_tick();
        lowest = fminf(lowest, fminf(wheel[0], wheel[1]));
        fastest = fmaxf(fastest, fabsf(turning));
        e = event(EVENT_TURN_ENDED);
    }
    CHECK(e && e->b == 0 && abs(e->a - 900) <= 20 && e->c >= 1 && e->c <= 6);
    CHECK(lowest < -10.0f);                    /* ... a sweep's worth */
    CHECK(fastest > 60.0f);                    /* a sweep, no creeping. (How fast at most: this floor holds too little to say. tests/model and fault_campaign.py do) */
    CHECK(!control_turning());

    /* a direction, command 11, a stop, the time limit */
    for (int how = 0; how < 4; how++) {
        fresh();
        motors(MODE_RUNNING);
        ticks(5);
        CHECK(control_turn_by(how == 3 ? -100 : -900));
        ticks(5);
        if (how == 0) { sup.direction_active = true; sup.direction_angle = 270; }
        if (how == 1) { CHECK(control_turn_end()); }
        if (how == 2) { motors(MODE_FAULT_HOLD); }
        e = until(EVENT_TURN_ENDED, how == 3 ? 2900 : 1); /* 10 s and 0.4 s a degree (2.0.1) */
        CHECK(e && e->b == (how == 3 ? 2 : how == 2 ? 3 : 1));
        CHECK(!(out.flags & FLAG_TURNING) && !control_turning());
    }

    /* a spin key turns in bursts while it is held */
    fresh();
    motors(MODE_RUNNING);
    ticks(5);
    sup.direction_active = true;
    sup.direction_angle = 180;
    ticks(20);
    CHECK(control_turning() && out.fly_a < 0 && out.fly_b < 0);
    sup.direction_active = false;
    ticks(2);
    CHECK(!control_turning());
}

/* CT-11: 2.5.0: standing, the heading is trimmed to the course, gently, and a soft sweep of the law's own puts right what is further off; no burst.
   Feature bit 1 switches both off. */
static void heading_hold(void)
{
    for (int on = 0; on < 2; on++) {
        fresh();
        at_rest();
        settings_set_features(on ? 7 : 5);
        motors(MODE_RUNNING);
        ticks(100);
        att.heading_deg = 1.5f;
        int32_t most = 0;
        for (int k = 0; k < 100; k++) { world_tick(); most = abs(out.fly_a + out.fly_b) > most ? abs(out.fly_a + out.fly_b) : most; }
        /* so near, a trim: the wheels are asked to run a little, and the body comes back slowly */
        CHECK(most < (on ? 500 : 150) && (on ? att.heading_deg > 0.0f && att.heading_deg < 1.5f : att.heading_deg == 1.5f));
        at_rest();
        att.heading_deg = 8.0f;
        most = 0;
        bool own = false;
        for (int k = 0; k < 1500; k++) { world_tick(); most = abs(out.fly_a + out.fly_b) > most ? abs(out.fly_a + out.fly_b) : most; own = own || turn_own(); }
        /* 8 deg off: once its wheels are where the next move can use them, a sweep of its own, and back on its course; never a turn that anybody is told of */
        CHECK(on ? own && fabsf(att.heading_deg) < 2.5f : !own && most < 150 && fabsf(att.heading_deg - 8.0f) < 0.5f);
        CHECK(!event(EVENT_TURN_BEGUN) && !(out.flags & FLAG_TURNING));
    }
}

/* A body on a floor, turned by what turn_step() asks for. The wheels answer 3 ticks late, the gyro shows it 2 ticks later, as in the plant with the
   latest sensor. `floor`: how hard it holds, 1 = as the law reckons. */
static view_t body;
static float floor_holds, true_rate, true_heading, asked_late[3], seen_late[2][2];
static int hold_bursts, quiet, own_sweeps, rocked;
static bool own_was;
static float stands_firmer; /* 2.6.0's tests: how many times harder the standing tyre holds than the sliding one rubs (the flights' tyre: 4) ... */
static bool wheel_rocks;    /* ... and a drive wheel that rocks under the balance, 1.5 counts a tick to and fro: a tyre that rocks gives its twist back */

static void body_stands(float floor)
{
    fresh();
    body = (view_t){.att = &att, .running = true, .run_started = true, .features = 7, .gain = settings_get()->gain, .joy = {.released = true}};
    floor_holds = floor;
    hold_bursts = own_sweeps = rocked = 0;
    own_was = false;
    stands_firmer = 1.0f;
    wheel_rocks = false;
    quiet = 1000;
    true_rate = true_heading = att.heading_deg = att.turn_rate = 0.0f;
    memset(asked_late, 0, sizeof asked_late);
    memset(seen_late, 0, sizeof seen_late);
}

static void jerk(float deg)
{
    true_heading += deg;
}

static void body_turns(int n)
{
    for (int k = 0; k < n; k++) {
        const float acc = turn_step(&body), now = asked_late[2], push = -2.07f * now, holds = 60.5f * 1.6f * floor_holds;
        const bool hard = fabsf(acc) > 25.0f; /* letting the wheels down asks for 20 at most, following the plan for little more */
        if (hard && quiet > 50 && !control_turning()) { hold_bursts++; } /* one burst pushes, and may push back at its end */
        quiet = hard ? 0 : quiet + 1;
        if (turn_own() && !own_was) { own_sweeps++; }
        own_was = turn_own();
        body.run_started = false;
        asked_late[2] = asked_late[1];
        asked_late[1] = asked_late[0];
        asked_late[0] = acc;
        body.common += now * DT;
        if (wheel_rocks) { body.drive = (rocked++ / 30) % 2 ? 1.5f : -1.5f; }
        if (true_rate != 0.0f || fabsf(push) > holds * stands_firmer) {
            const float dir = true_rate != 0.0f ? (true_rate > 0.0f ? 1.0f : -1.0f) : (push > 0.0f ? 1.0f : -1.0f);
            const float rate = true_rate + DT * (push - dir * holds - 4.45f * true_rate);
            true_rate = rate * dir < 0.0f ? 0.0f : rate;
            true_heading += DT * true_rate;
        }
        att.turn_rate = seen_late[1][0];
        att.heading_deg = seen_late[1][1];
        seen_late[1][0] = seen_late[0][0];
        seen_late[1][1] = seen_late[0][1];
        seen_late[0][0] = true_rate;
        seen_late[0][1] = true_heading;
    }
}

/* CT-11, Q34: a slippery floor. The balance jerks the body round, always the same way. Errors must not add up.
   2.5.0: the course is kept by a trim and by soft sweeps of the law's own, two at most and then a wait; no bursts. On this floor, a third as firm as
   the robot's own, winding up drags the body along, and jerked 1.2 deg/s one way the law may be up to 30 deg behind before it has caught up (2.4.0's
   bursts: 12). That is the price of a robot that stands still on its own floor; it comes back all the way. */
static void hold_keeps_its_target(void)
{
    for (int way = -1; way <= 1; way += 2) {
        float worst = 0.0f;
        body_stands(0.3f);
        body_turns(200);
        for (int n = 0; n < 40; n++) {
            jerk(3.0f * (float)way);
            for (int k = 0; k < 500; k++) { body_turns(1); worst = fmaxf(worst, fabsf(att.heading_deg)); }
        }
        if (!(worst < 30.0f)) { printf("  jerked %+d: off by %.1f deg\n", way, (double)worst); }
        CHECK(worst < 30.0f && fabsf(att.heading_deg) < 8.0f);
        CHECK(hold_bursts + own_sweeps > 5); /* it did something (2.6.0: mostly sweeps of its own; the trim ends at 30 of A + B) */
    }
    /* jerked once on a floor as the law knows it: one sweep of its own, at once, and back within what the trim holds (2.5 deg). This floor holds
       the tyre fast against a trim: the trim uses what it may (50 of A + B) and no more; before that bound it wound the wheels on to 44 each */
    body_stands(1.0f);
    body_turns(200);
    jerk(6.0f);
    body_turns(2000);
    CHECK(fabsf(att.heading_deg) <= 2.5f && hold_bursts <= 2 && own_sweeps == 1 && fabsf(body.common) < 60.0f);
}

/* CT-11: what it cannot undo, it does not fight; what was turned comes back to the course (2.5.0). */
static void hold_gives_up(void)
{
    body_stands(50.0f); /* in the hands, or a floor that does not let go */
    body_turns(200);
    jerk(8.0f);
    body_turns(8000);
    /* 2.5.0: it tries; a sweep that turned nothing is not followed by a second; then it waits 3 s, 6 s, 12 s ...: at most four tries in 40 s, and
       between them the wheels are let down */
    CHECK(att.heading_deg == 8.0f && own_sweeps >= 2 && own_sweeps <= 4 && fabsf(body.common) < 70.0f); /* 2.6.0: let down to 67 (was: towards what suits a drive) */

    /* 2.0.1 (Q54): held is not thrown. A second jerk comes while it puts the first right: the course stays, and the body comes back all the way. */
    for (int f = 0; f < 4; f++) {
        for (int j = 0; j < 3; j++) {
            for (int late = 0; late <= 20; late += 10) {
                body_stands((float[]){0.3f, 0.5f, 1.0f, 2.0f}[f]);
                body_turns(200);
                jerk(4.0f);
                for (int k = 0; k < 400 && hold_bursts == 0; k++) { body_turns(1); }
                body_turns(late);
                jerk((float[]){6.0f, 10.0f, 20.0f}[j]);
                body_turns(8000);
                CHECK(fabsf(att.heading_deg) <= 5.0f);
            }
        }
    }

    for (int way = -1; way <= 1; way += 2) { /* somebody turned it far: 2.5.0 comes back all the way, the course is the run's (2.4.0: by one burst's 25 deg) */
        body_stands(1.0f);
        body_turns(200);
        jerk(90.0f * (float)way);
        body_turns(8000);
        CHECK(fabsf(att.heading_deg) <= 2.5f);
    }
}

/* CT-11: after a turn by key the place where the body stops is the course, not the one from before it; also when the key comes in the middle of a sweep of the law's own. */
static void new_place_after_a_turn(void)
{
    for (int during = 0; during < 2; during++) {
        body_stands(1.0f);
        body_turns(200);
        if (during) {
            jerk(-10.0f);
            for (int k = 0; k < 200 && !turn_own(); k++) { body_turns(1); }
            CHECK(turn_own());
            body_turns(5);
        }
        body.joy.turn = 1;
        body.joy.released = false;
        body_turns(during ? 10 : 300);
        body.joy.turn = 0;
        body.joy.released = true;
        body_turns(200);
        const float there = att.heading_deg;
        CHECK(during ? there > -14.0f : there > 10.0f); /* the sweep's winding may have taken it 2 deg further */
        hold_bursts = own_sweeps = 0;
        body_turns(4000);
        CHECK(att.heading_deg == there && hold_bursts == 0 && own_sweeps == 0);
    }
}

/* CT-12, 2.6.0 (F10): a turn that was asked for. `floor` here: 1 holds 47 units a second of A + B, the flights' tyre 106; 4 holds what the law asks. */
static float winds_fastest, wrong_way;
static int moved_after;

static void turn_asked(int deg)
{
    const float way = deg > 0 ? 1.0f : -1.0f, from = att.heading_deg;
    bool slides = false;
    winds_fastest = wrong_way = 0.0f;
    moved_after = -1;
    CHECK(control_turn_by((int16_t)(10 * deg)));
    for (int k = 0; k < 4000 && (k < 2 || control_turning()); k++) {
        const float before = body.common;
        body_turns(1);
        const float turned = (att.heading_deg - from) * way;
        if (moved_after < 0 && turned > 3.0f) { moved_after = k; }
        if (moved_after < 0) { /* the wind-up */
            winds_fastest = fmaxf(winds_fastest, (body.common - before) * way / DT);
            wrong_way = fmaxf(wrong_way, -turned);
            /* the gyro watches: a body that has run with the push at 30 deg/s and more for 0.1 s is wound on at a third of the speed at most */
            static int runs;
            runs = -att.turn_rate * way > 30.0f ? runs + 1 : 0;
            if (runs > 20 && (body.common - before) * way / DT > 0.35f * 85.0f) { slides = true; }
        }
    }
    CHECK(!slides);
}

static void stands_as_flown(float floor, float firmer)
{
    body_stands(floor);
    stands_firmer = firmer;
    wheel_rocks = true;
}

static void turn_begins_at_once(void)
{
    for (int way = -1; way <= 1; way += 2) {
        /* its wheels can pay: the body is on its way within half a second, nothing goes the wrong way, one turn, and the wheels are let down after it */
        stands_as_flown(1.0f, 4.0f);
        body.common = 60.0f * (float)way;
        body_turns(200);
        turn_asked(90 * way);
        CHECK(moved_after >= 0 && moved_after < 100 && wrong_way < 0.5f && winds_fastest < 5.0f);
        CHECK(!control_turning() && fabsf(att.heading_deg - 90.0f * (float)way) <= 2.5f);
        CHECK(fabsf(body.common) <= 62.0f);
        /* ... and stays there: no sweep of its own, no let-down (2.5.0 let the wheels down towards what suits a drive after every turn one way) */
        const float there = att.heading_deg, kept = body.common;
        own_sweeps = 0;
        body_turns(1000);
        CHECK(fabsf(att.heading_deg - there) <= 1.5f && own_sweeps == 0 && fabsf(body.common) <= fmaxf(31.0f, fabsf(kept) + 1.0f)); /* a trim: to 30 at most */

        /* its wheels are short, on a tyre that holds: it winds what is missing as fast as the standing tyre holds (85 units a second, and what
           following the plan adds), and sweeps */
        stands_as_flown(1.0f, 4.0f);
        body.common = -40.0f * (float)way;
        body_turns(200);
        turn_asked(45 * way);
        CHECK(winds_fastest > 70.0f && winds_fastest < 110.0f && wrong_way < 0.5f && moved_after < 400);
        CHECK(!control_turning() && fabsf(att.heading_deg - 45.0f * (float)way) <= 2.5f);

        /* the same on a tyre that slips under that (it holds 23 units a second): the wind-up eases as soon as the body runs with it (turn_asked
           checks that), and the next turn there is wound on more gently from its beginning */
        stands_as_flown(0.5f, 1.0f);
        body.common = -40.0f * (float)way;
        body_turns(200);
        turn_asked(45 * way);
        const float first = winds_fastest;
        CHECK(!control_turning());
        body_turns(400);
        body.common = -40.0f * (float)way;
        body_turns(400);
        turn_asked(45 * way);
        if (!(winds_fastest < 0.8f * first)) { printf("  a floor that slips: wound at %.0f, then at %.0f units a second\n", (double)first, (double)winds_fastest); }
        CHECK(winds_fastest < 0.8f * first && !control_turning());
    }
}

/* 2.9.2 (CT-31): under the turning laws 1 to 3 a half turn goes round the way its wheels can pay for, and the half turn after it goes back: the body is
   never more than half a turn from where the run's turns would have it. Under law 0 it goes the way it was asked.
   2.9.3 (CT-34): the way its wheels can pay for only with a gyro whose scale was calibrated; without, the way it was asked, and back after that. */
static float half_turn(int way)
{
    const float from = att.heading_deg;
    CHECK(control_turn_by((int16_t)(1800 * way)));
    for (int k = 0; k < 6000 && (k < 2 || control_turning()); k++) { body_turns(1); }
    CHECK(!control_turning());
    return att.heading_deg - from;
}

static void half_turn_either_way(void)
{
    for (int law = 0; law <= 2; law++) {
        for (int way = -1; way <= 1; way += 2) {
            scale_known = law == 1;
            stands_as_flown(1.0f, 4.0f);
            CHECK(control_choose((uint8_t)(law > 0), 0));
            body.common = -60.0f * (float)way; /* the wheels are on the side from which the other way round is paid for */
            body_turns(200);
            const float first = half_turn(way), second = half_turn(way), third = half_turn(way);
            if (law == 0) {
                CHECK(fabsf(first - 180.0f * (float)way) < 4.0f && fabsf(second - 180.0f * (float)way) < 4.0f);
            } else if (law == 2) { /* no calibration: as asked, back, as asked */
                if (!(fabsf(first - 180.0f * (float)way) < 4.0f && fabsf(second + 180.0f * (float)way) < 6.0f)) { printf("  half turns asked %+d, no scale: went %.0f, %.0f, %.0f deg\n", 180 * way, (double)first, (double)second, (double)third); }
                CHECK(fabsf(first - 180.0f * (float)way) < 4.0f);
                CHECK(fabsf(second + 180.0f * (float)way) < 6.0f);  /* from where the first left it (2.9.3 goes 8 deg beyond and comes back with its let-down: on this floor 3 deg are left) */
                CHECK(fabsf(third - 180.0f * (float)way) < 6.0f);  /* from where the one before left it: each ends within 2.5 deg of its course on this floor, which slides under a let-down */
            } else {
                if (!(fabsf(first + 180.0f * (float)way) < 4.0f && fabsf(second - 180.0f * (float)way) < 6.0f)) { printf("  half turns asked %+d: went %.0f, %.0f, %.0f deg\n", 180 * way, (double)first, (double)second, (double)third); }
                CHECK(fabsf(first + 180.0f * (float)way) < 4.0f);  /* the other way round ... */
                CHECK(fabsf(second - 180.0f * (float)way) < 6.0f); /* ... and back, from where the first left it */
                CHECK(fabsf(fabsf(third) - 180.0f) < 6.0f);        /* then again the way its wheels have it (from where the one before left it) */
            }
        }
    }
    scale_known = false;
    CHECK(control_choose(0, 0));
}

/* 2.6.0: a dash (drive laws 1 to 3) makes its wheels ready when it is asked for (2.6.1: at 35 units a second, not as fast as a turn winds): down from the side rolling winds them to, up from deep
   on the other side, and not at all in between. Standing, wheels are let down only beyond 75 of A + B, and a trim takes them to 30 at most. */
static void ready_and_calm(void)
{
    for (int side = 0; side < 3; side++) {
        stands_as_flown(1.0f, 4.0f);
        CHECK(control_choose(0, 1));
        body.common = (float[]){40.0f, -90.0f, -30.0f}[side]; /* forward winds A + B up (flights 1 and 2) */
        body_turns(100);
        body.joy.drive_target = 1;
        body.joy.released = false;
        body_turns(1);
        CHECK(turn_readies() == (side < 2));
        int took = 0;
        const float had = body.common;
        while (turn_readies() && took < 1000) { body_turns(1); took++; }
        CHECK(took < 400); /* 2.6.1: at 35 units a second: 50 units in 1.6 s */
        CHECK(took == 0 || fabsf(body.common - had) / ((float)took * 0.005f) < 40.0f);
        CHECK(fabsf(body.common - (float[]){-10.0f, -40.0f, -30.0f}[side]) < 6.0f);
    }

    for (int way = -1; way <= 1; way += 2) {
        stands_as_flown(1.0f, 4.0f);
        body.common = 60.0f * (float)way;
        body_turns(800);
        CHECK(fabsf(body.common - 60.0f * (float)way) < 3.0f && !turn_calms());
        stands_as_flown(1.0f, 4.0f);
        body.common = 100.0f * (float)way;
        body_turns(800);
        CHECK(body.common * (float)way < 70.0f && body.common * (float)way > 58.0f);

        stands_as_flown(1.0f, 4.0f); /* a tyre that holds fast against a trim: 2 deg off, the trim takes the wheels to 30 of A + B and no further */
        body_turns(200);
        jerk(2.0f * (float)way);
        body_turns(1600);
        CHECK(fabsf(body.common) > 3.0f && fabsf(body.common) <= 31.0f && own_sweeps == 0 && !turn_calms());
    }
}

/* CT-14: the estimate is quick, the target slow; both are kept between runs and stay near the zeros. */
static void balance_point(void)
{
    int16_t roll, pitch;
    fresh();
    att.roll_deg = 3.5f;
    ticks(10);
    motors(MODE_RUNNING);
    tick(); /* 2.0.1: a run begins where the hands hold the body, no more than 1 deg from the estimate */
    float before = zero_roll_target();
    CHECK(fabsf(before - 3.5f) < 0.01f);
    att.roll_deg = 3.8f; /* and from there the target is slow, as it always was */
    for (int k = 0; k < 8000; k++) { /* 2.0.3: 0.01 deg a second; was 0.03 */
        tick();
        float now = zero_roll_target();
        CHECK(fabsf(now - before) <= 0.01f * DT + 1e-6f);
        before = now;
    }
    CHECK(out.balance_roll_cd == 380 && fabsf(before - 3.8f) < 0.01f);
    motors(MODE_OFF);
    ticks(50);
    control_balance_point(&roll, &pitch);
    CHECK(roll == 380 && pitch == 100);
    motors(MODE_RUNNING);
    tick();
    CHECK(fabsf(zero_roll_target() - 3.8f) < 0.01f); /* the start target of the next run */
    motors(MODE_OFF);
    ticks(50);
    att.roll_deg = 5.3f; /* held 1.5 deg from the estimate: the target begins 1 deg from it */
    motors(MODE_RUNNING);
    tick();
    CHECK(fabsf(zero_roll_target() - 4.8f) < 0.01f);

    att.roll_deg = 5.5f; /* 2.5 deg from the stored zero: with a weight on one side it balances there (3.1.2: up to 4.5 deg; until then 1.5) */
    ticks(20000);
    CHECK(abs(out.balance_roll_cd - 550) <= 2 && fabsf(zero_roll_target() - 5.5f) < 0.05f);
    for (int k = 0; k < 40; k++) { att.roll_deg = 5.5f + 0.1f * (float)k; ticks(2000); }
    CHECK(out.balance_roll_cd == 750 && zero_roll_target() <= 7.5f); /* ... and no further */

    motors(MODE_OFF); /* new zeros are a new start */
    CHECK(settings_set_zeros(250, 50));
    tick();
    CHECK(out.balance_roll_cd == 250 && out.balance_pitch_cd == 50 && fabsf(zero_roll_target() - 2.5f) < 1e-3f);

    fresh(); /* feature bit 0 off: the target stays on the zero */
    settings_set_features(6);
    motors(MODE_RUNNING);
    att.roll_deg = 3.5f;
    ticks(2000);
    CHECK(zero_roll_target() == 3.0f && out.balance_roll_cd == 350);
}

/* CT-15: waits for calm, averages 5 s, refuses, gives up, is cancelled. */
static void calibration(void)
{
    const sup_event_t *e;
    fresh();
    motors(MODE_RUNNING);
    ticks(10);
    att.roll_deg = 3.3f;
    att.pitch_deg = 0.8f;
    CHECK(control_calibrate() && !control_calibrate() && control_calibrating());
    for (int k = 0; k < 300; k++) { in.enc_fly_a = (int16_t)(2 * k + 4); tick(); CHECK(out.flags & FLAG_CALIBRATING); } /* not calm: A gains 30 */
    e = until(EVENT_CALIBRATION, 1400);
    CHECK(e && e->a == 0 && e->b == 330 && e->c == 80);
    CHECK(settings_get()->zero_roll_cd == 330 && settings_get()->zero_pitch_cd == 80 && !(out.flags & (FLAG_CALIBRATING | FLAG_CAL_REFUSED)));
    CHECK(out.balance_roll_cd == 330);

    att.roll_deg = 5.2f; /* more than 2 deg from the factory zeros */
    CHECK(control_calibrate());
    e = until(EVENT_CALIBRATION, 1100);
    CHECK(e && e->a == 1 && e->b == 520 && (out.flags & FLAG_CAL_REFUSED) && settings_get()->zero_roll_cd == 330);

    att.roll_deg = 3.3f; /* never calm: it sways by more than half a degree */
    CHECK(control_calibrate());
    CHECK(control_calibrating());
    e = NULL;
    int k = 0;
    for (; k < 4000 && !e; k++) { att.roll_deg = 3.3f + ((k / 60) % 2 ? 0.8f : -0.8f); e = until(EVENT_CALIBRATION, 1); }
    CHECK(e && e->a == 3 && k > 2990 && k < 3010 && settings_get()->zero_roll_cd == 330);

    att.roll_deg = 3.3f; /* a direction cancels, so does a stop */
    for (int how = 0; how < 2; how++) {
        motors(MODE_RUNNING);
        CHECK(control_calibrate());
        ticks(500);
        if (how) { motors(MODE_OFF); } else { sup.direction_active = true; sup.direction_angle = 270; }
        e = until(EVENT_CALIBRATION, 1);
        CHECK(e && e->a == 2 && (out.flags & FLAG_CAL_REFUSED));
        sup.direction_active = false;
        ticks(300);
    }
}

/* CT-16: any gain within its bounds gives finite commands; all at the lowest and all at the highest. */
static void gains(void)
{
    for (int end = 0; end < 2; end++) {
        fresh();
        for (uint8_t i = 0; i < SETTINGS_GAINS; i++) {
            uint32_t lo, hi, def;
            settings_bounds(i, &lo, &hi, &def);
            CHECK(lo <= def && def <= hi && settings_set_gain(i, end ? hi : lo));
        }
        motors(MODE_RUNNING);
        for (int k = 0; k < 3000; k++) {
            att.roll_deg = 3.0f + noise(1.0f);
            att.pitch_deg = 1.0f + noise(1.0f);
            if (k == 100) { control_turn_by(900); }
            tick();
            CHECK(abs(out.fly_a) <= FLY_CMD_MAX && abs(out.fly_b) <= FLY_CMD_MAX && abs(out.drive) <= DRIVE_CMD_MAX);
        }
        CHECK(isfinite(zero_roll_target()) && isfinite(turn_step(&(view_t){.att = &att, .gain = settings_get()->gain})));
    }
}

/* CT-11, S10: the warm gyro drifts by up to 1.5 deg/s, and that is no slipping body: the wheels are let down all the same.
   2.5.0: only wheels that are wound far beyond what the next drive can use (A + B beyond 95 one way, 15 the other) are let down while it stands. */
static void let_down(void)
{
    for (int way = -1; way <= 1; way += 2) {
        for (int drifts = 0; drifts <= 1; drifts++) {
            fresh();
            view_t v = {.att = &att, .common = 110.0f * (float)way, .running = true, .run_started = true, .features = 7,
                        .gain = settings_get()->gain, .joy = {.released = true}};
            att.turn_rate = (drifts ? 1.5f : 7.0f) * (float)way; /* 7 deg/s: it really slips. 2.0.3: was 4, but the hold's let-down goes on up to 5 (control_turn.c) */
            float acc = 0.0f;
            for (int k = 0; k < 200; k++) { acc = turn_step(&v) * (float)way; v.run_started = false; }
            CHECK(drifts ? acc < -60.0f : acc == 0.0f);
        }
    }
}

/* CT-37: a body that swings front to back 9 times a second is answered with less; one that sways slowly, or is pushed once, as before. */
static int drive_swing(int period, int from, int ticks_long)
{
    fresh();
    settings_t slack = *settings_get(); /* 3.0.0: the rule is for a belt with slack (told 8.5 counts, as 2.9.4 had built in); a taut one holds its place more firmly */
    slack.belt[BELT_SLACK] = 85;
    CHECK(settings_apply(&slack));
    motors(MODE_RUNNING);
    int lo = 100000, hi = -100000;
    for (int k = 0; k < ticks_long; k++) {
        const float phase = 6.2831853f * (float)k / (float)period;
        att.pitch_rate = 15.0f * cosf(phase);
        att.pitch_deg = 1.0f + 15.0f * (float)period * 0.005f / 6.2831853f * sinf(phase);
        in.enc_drive = 6; /* a wheel that rolls: none of the kicks for one that stands */
        tick();
        if (k >= from && k < from + period) { lo = out.drive < lo ? out.drive : lo; hi = out.drive > hi ? out.drive : hi; }
    }
    return hi - lo;
}

static void fast_swing(void)
{
    const int first = drive_swing(22, 0, 22), later = drive_swing(22, 220, 242);
    CHECK(first > 1000);                       /* the law answers a tipping body in earnest ... */
    CHECK(later < first * 7 / 10);             /* ... and with less once it has swung for a second (2114 and 1277) */
    const int slow_first = drive_swing(100, 100, 200), slow_later = drive_swing(100, 400, 500);
    CHECK(slow_later > slow_first * 8 / 10);   /* two swings a second are no fast swing (2851 and 2468: the trim and the place it holds, not this rule) */
}

/* 3.1.0 (F20), CT-40 and CT-41: the hold's sets and the lab, its pushes and its random orders; CT-42: the radius of the arcs to come. */
/* the wheel rolls as the plan says, to the quarter count */
static int rolled_rest;
static void roll_tick(void)
{
    const int all = out.box.plan_speed_q + rolled_rest;
    in.enc_drive = (int16_t)(all / 4);
    rolled_rest = all - 4 * in.enc_drive;
    tick();
}
static void rolls(int n) { for (int k = 0; k < n; k++) { roll_tick(); } }

/* 3.7.0 (the catch map): shoved front to back, the body tips while the wheel runs after it, and SF-21 took the first tenths of a second of that for a wheel
   in the air. Under set 8 the rule waits while the body falls off its plan by 40 deg/s or more (w times the lean plus the rate), for half a second in a row at
   most and 0.3 s after; under set 7, and for a body that does not fall, it waits as little as before. */
static int swept_ticks(int set, float rate, int ticks)
{
    upright(); settings_init(); control_init();
    fresh();
    CHECK(control_hold_choose((uint8_t)set));
    motors(MODE_RUNNING);
    rolls(400);
    int swept = 0;
    att.pitch_rate = rate;
    for (int k = 0; k < ticks; k++) { roll_tick(); swept += out.swept ? 1 : 0; }
    att.pitch_rate = 0.0f;
    return swept;
}
static void f28_fall_waits(void)
{
    CHECK_EQ(swept_ticks(8, 0.0f, 300), 0);                           /* standing: nothing waits */
    CHECK_EQ(swept_ticks(8, 30.0f, 300), 0);                          /* a body that tips slowly: no fall */
    CHECK_EQ(swept_ticks(1, 80.0f, 300), 0);                          /* the old law has the rule as it was */
    CHECK_EQ(swept_ticks(8, 80.0f, 40), 40);                          /* a fall: the rule waits from its first tick ... */
    CHECK_EQ(swept_ticks(8, -80.0f, 40), 40);                         /* ... either way ... */
    CHECK_EQ(swept_ticks(8, 80.0f, 300), 100 + 60 - 1);               /* ... for half a second in a row and 0.3 s more, and then no longer */
    /* The second attack: a body swung to and fro in soft hands falls, pauses for a moment and falls again. The wait is a purse, not ticks in a row: it is
       spent after about a second, however the falling is cut up, and a second of rest fills it again. */
    upright(); settings_init(); control_init();
    fresh();
    CHECK(control_hold_choose(8));
    motors(MODE_RUNNING);
    rolls(400);
    int swept = 0;
    for (int k = 0; k < 2000; k++) {                                  /* ten seconds: 0.15 s falling, 0.05 s not */
        att.pitch_rate = k % 40 < 30 ? (k % 80 < 40 ? 80.0f : -80.0f) : 0.0f;
        roll_tick();
        swept += out.swept ? 1 : 0;
    }
    CHECK(swept >= 100 && swept <= 300);                              /* (ticks in a row: all 2000) */
    att.pitch_rate = 0.0f;
    rolls(300);                                                       /* at rest the purse fills ... */
    swept = 0;
    att.pitch_rate = 80.0f;
    for (int k = 0; k < 40; k++) { roll_tick(); swept += out.swept ? 1 : 0; }
    att.pitch_rate = 0.0f;
    CHECK_EQ(swept, 40);                                              /* ... and the next catch has its wait */
}

/* 3.7.0, the gate after part 4: a limit run ended only with 69 00 00 and with the run. Now "come home", another set, the stick and the link's hold end it too; its
   wide stops go half a second after the body is back within 10 deg of its zeros, so that an end in the middle of a lean does not switch the motors off. */
static void f28_limit_run_ends(void)
{
    upright(); settings_init(); control_init();
    fresh();
    CHECK(control_hold_choose(8));
    motors(MODE_RUNNING);
    rolls(400);
    CHECK(!control_limit_on());
    CHECK(control_limit_run(1, 20)); CHECK(control_limit_on());
    rolls(300); CHECK(control_limit_on());                           /* it holds while nothing ends it */
    CHECK(control_limit_run(0, 0)); CHECK(control_limit_on());        /* 69 00 00: the stops stay ... */
    rolls(99); CHECK(control_limit_on());
    rolls(2); CHECK(!control_limit_on());                            /* ... for half a second upright */
    CHECK(control_limit_run(2, 12)); CHECK(control_limit_on());
    CHECK(control_limit_run(0, 0)); rolls(50);
    CHECK(control_limit_run(1, 14)); rolls(200); CHECK(control_limit_on()); /* a new limit ends the fading */
    CHECK(control_hold_choose(1)); CHECK(!control_limit_on());       /* another set: at once (a set is chosen standing) */
    CHECK(control_hold_choose(8));
    CHECK(control_limit_run(1, 14));
    sup.direction_active = true; sup.direction_angle = 0;            /* the stick */
    rolls(1); CHECK(control_limit_on());
    sup.direction_active = false;
    rolls(700); CHECK(!control_limit_on());                          /* after 3 s at the latest */
    rolls(400);
    CHECK(control_limit_run(1, 14));
    sup.link_held = true;                                            /* the link's hold: the power switch is the only stop then */
    rolls(1); CHECK(control_limit_on());
    rolls(700); CHECK(!control_limit_on());
    sup.link_held = false;
    rolls(400);
    CHECK(control_limit_run(1, 14));
    CHECK(control_home()); CHECK(control_limit_on());                /* "come home" */
    CHECK(!control_limit_run(1, 14));                                /* and no limit is taken on the way home ... */
    rolls(700); CHECK(!control_limit_on());
    rolls(2000);
    CHECK(control_go(8)); rolls(20);
    CHECK(!control_limit_run(1, 14)); CHECK(!control_limit_on());     /* ... nor in a drive by distance */
    sup.link_held = false; sup.direction_active = false;
}

/* 3.8.0 (the owner, F29): "LIMIT RUNS only, told and ended as in 3.7.0: the drive's command up to 7,200; the stop for a drive at its limit after 200 ticks instead
   of 100; the reaction wheels' stop at 150 at once and 135 for half a second". Under set 9 only, as long as the lean stop is wide there; and the dials that move stops. */
static void f29_stops(void)
{
    uint8_t s[3];
    upright(); settings_init(); control_init();
    fresh();
    CHECK(control_hold_choose(9));
    motors(MODE_RUNNING);
    rolls(400);
    control_stops(s); CHECK(s[0] == 0 && s[1] == 0 && s[2] == 0);              /* as built */
    CHECK(control_limit_run(1, 20));
    control_stops(s); CHECK(s[0] == 20 && s[1] == 0x80 && s[2] == 0);          /* 200 ticks, 150 and 135 */
    CHECK(control_limit_run(0, 0)); rolls(50);
    control_stops(s); CHECK(s[0] == 20 && s[1] == 0x80);                       /* ... while the lean stop is wide still */
    rolls(60);
    CHECK(!control_limit_on());
    control_stops(s); CHECK(s[0] == 0 && s[1] == 0);
    CHECK(control_hold_choose(8)); CHECK(control_limit_run(1, 20));            /* set 8's limit run is 3.7.0's */
    control_stops(s); CHECK(s[0] == 0 && s[1] == 0 && s[2] == 0);
    CHECK(control_limit_run(0, 0)); rolls(120);
    /* the dials: the drive at its limit 100 to 200 ticks, the wheels' stops 10 or 20 higher, the planned lean with SF-1 4 deg behind it from 12 on */
    CHECK(control_dial(2, 15)); CHECK(control_dial(4, 20)); CHECK(control_dial(11, 14));
    control_stops(s); CHECK(s[0] == 15 && s[1] == 20 && s[2] == 18);
    CHECK(!control_dial(2, 21)); CHECK(!control_dial(2, 9)); CHECK(!control_dial(4, 15)); CHECK(!control_dial(4, 12)); CHECK(!control_dial(4, 30)); CHECK(!control_dial(11, 17));
    CHECK(control_dial(4, 10)); CHECK(control_dial(11, 11));
    control_stops(s); CHECK(s[0] == 15 && s[1] == 10 && s[2] == 0);            /* a lean of 11 deg keeps SF-1's 15 */
    CHECK(control_dial(11, 16));
    control_stops(s); CHECK(s[2] == 20);
    CHECK(control_dial(0xFF, 0xFF));                                           /* every rule as built again */
    control_stops(s); CHECK(s[0] == 0 && s[1] == 0 && s[2] == 0);
}

static void f20_sets_lab_arc_sprint(void)
{
    upright(); settings_init(); control_init();
    CHECK_EQ(control_hold(), 11);                /* 3.9.1: set 11 (3.9.0: set 10; (3.8.0: set 9; (3.7.0: set 8, the lean; (3.6.0: set 7; 3.4.0 and 3.5.0: set 5; until 3.3.0: set 1)) */
    CHECK(control_answers()); CHECK(control_rides()); CHECK(control_laws()); CHECK(control_seven());
    fresh();
    CHECK_EQ(control_hold(), 1);
    CHECK(!control_hold_choose(HOLD_SETS));
    CHECK_EQ(HOLD_SETS, 12);                     /* 3.9.1: and the map and the ring (11). 3.9.0: and silk and long runs (10). 3.8.0: the old law without and with the hum (0, 1), the lean as 3.7.0 had it (8), the lean by the speed that is left (9) */
    for (uint8_t gone = 2; gone <= 7; gone++) { CHECK(!control_hold_choose(gone)); } /* 2, 3, 4 and 6 went with 3.7.0, 5 and 7 with 3.8.0: for room */
    CHECK_EQ(control_hold(), 1);
    CHECK(control_hold_choose(9)); CHECK_EQ(control_hold(), 9); CHECK(control_answers()); CHECK(control_rides()); CHECK(control_laws()); CHECK(control_seven());
    CHECK(control_hold_choose(8)); CHECK_EQ(control_hold(), 8); CHECK(control_answers()); CHECK(control_rides()); CHECK(control_laws()); CHECK(control_seven());
    CHECK(control_hold_choose(0)); CHECK_EQ(control_hold(), 0); CHECK(!control_answers());
    CHECK(control_hold_choose(1));
    /* PR-29 (3.7.0): the limit run is set 8's, within its bounds, and over when it is told so */
    CHECK(!control_limit_on());
    CHECK(control_hold_choose(1)); CHECK(!control_limit_run(1, 12)); CHECK(!control_limit_on());   /* not under the old law */
    CHECK(control_hold_choose(8));
    CHECK(!control_limit_run(1, 7)); CHECK(!control_limit_run(1, 27)); CHECK(!control_limit_run(2, 23)); CHECK(!control_limit_run(3, 4)); CHECK(!control_limit_run(3, 101));
    CHECK(!control_limit_run(4, 10)); CHECK(!control_limit_run(0, 1)); CHECK(!control_limit_on());
    CHECK(control_limit_run(1, 26)); CHECK(control_limit_on());
    CHECK(control_limit_run(2, 22)); CHECK(control_limit_run(3, 100)); CHECK(!control_limit_run(3, 50)); /* one tip at a time */
    CHECK(control_limit_run(0, 0)); CHECK(control_limit_on()); /* (the gate: its plan is over; the wide stops go when the body is back, or with the motors off) */
    tick(); CHECK(!control_limit_on());
    CHECK(control_hold_choose(1));
    CHECK(!control_lab(LAB_PUSHES));             /* no lab with the motors off: nobody has let go */
    CHECK(!control_lab(LAB_END));                /* and none to end */
    motors(MODE_RUNNING);
    rolls(400);
    CHECK(!control_lab(5));                      /* no such program */
    CHECK(!control_lab(LAB_ALL)); CHECK(!control_lab(LAB_SETS)); CHECK(!control_lab(LAB_ORDERS)); /* 3.7.0: the tuning, the duel in pairs and the random orders are gone */
    CHECK(!control_lab_on());
    const int best = 1;
    /* the pushes alone: twelve, each told; and "come home" ends a lab */
    CHECK(control_lab(LAB_PUSHES));
    CHECK(!control_lab(LAB_PUSHES));             /* one at a time */
    int pushes = 0;
    for (int k = 0; k < 18000; k++) {            /* twelve pushes, each told */
        roll_tick();
        if (k == 10) { CHECK(out.flags & FLAG_HOMING); }
        if (out.box.note == NOTE_PUSH) { pushes++; CHECK(out.box.note_a >= 1 && out.box.note_a <= 3); }
        CHECK(out.box.note != NOTE_ORDER);
    }
    CHECK_EQ(pushes, 12);
    CHECK(!(out.flags & FLAG_HOMING));
    /* the radius of the arcs to come: 12 to 60 cm, a tighter one only after the one before went round whole */
    CHECK(!control_arc_radius(11)); CHECK(!control_arc_radius(61));
    CHECK(control_choose(1, 3));
    CHECK(control_arc_radius(60)); rolls(2);
    CHECK(control_arc_radius(45)); rolls(1); CHECK_EQ(out.box.note, NOTE_ARC); CHECK_EQ(out.box.note_a, 451);   /* 3.1.1: the ladder's first, with no arc before it */
    CHECK(control_arc_radius(30)); rolls(1); CHECK_EQ(out.box.note, NOTE_ARC); CHECK_EQ(out.box.note_a, 450);   /* no arc of 45 cm yet: it keeps 45 */
    CHECK(control_arc_radius(0)); rolls(1); CHECK_EQ(out.box.note_a, 601);                                      /* the law's own, 60 cm, at any time */
    {   /* 3.4.0, the set that rides: the asked radius at once, with no arc before it; the sets before it keep their ladder */
        const uint8_t was = control_hold();
        CHECK(control_hold_choose(8)); rolls(2); CHECK(control_arc_radius(15)); rolls(1); CHECK_EQ(out.box.note, NOTE_ARC); CHECK_EQ(out.box.note_a, 151);
        CHECK(control_hold_choose(1)); rolls(2); CHECK(control_arc_radius(12)); rolls(1); CHECK_EQ(out.box.note, NOTE_ARC); CHECK_EQ(out.box.note_a, 150);
        CHECK(control_arc_radius(0)); rolls(1); CHECK(control_hold_choose(was)); rolls(2);
    }
    CHECK(control_lab(LAB_PUSHES));
    rolls(300);
    CHECK(control_lab(LAB_END));                 /* ended by hand */
    (void)control_turn_end();
    CHECK_EQ(control_hold(), best);
}

/* 3.1.1 (F21), CT-40: the hum holds only while it stands, on a taut belt, out of the hand; a drive has none. 3.2.0: so under the algorithm (set 3), with its own size. */
static void f21_hum_and_simple(void)
{
    for (int set = 0; set < HOLD_SETS; set++) {
        if (((HOLD_ARE >> set) & 1u) == 0u) { continue; }
        fresh();
        settings_t s = *settings_get();
        s.belt[BELT_SLACK] = 10;                 /* a taut belt */
        CHECK(settings_apply(&s));
        rolled_rest = 0;
        CHECK(control_hold_choose((uint8_t)set));
        sup.held_stage = SF_STAGE_IN_HAND;
        motors(MODE_RUNNING);
        sup.held_stage = SF_STAGE_IN_HAND;
        int swaps = 0, was = 0;
        for (int k = 0; k < 100; k++) { tick(); swaps += abs(out.drive - was) > 700; was = out.drive; }
        CHECK_EQ(swaps, 0);                      /* in the hand nothing hums */
        sup.held_stage = 0;
        ticks(300);
        swaps = 0; was = out.drive;
        int sum = 0;
        for (int k = 0; k < 100; k++) { tick(); swaps += abs(out.drive - was) > 700; sum += out.drive; was = out.drive; }
        if (set == 1) { CHECK(swaps >= 95); } else { CHECK(swaps <= 5); }   /* 400 one way and the other, tick by tick */
        (void)sum;
        CHECK(control_go(20));
        rolls(300);
        CHECK(out.box.plan_speed_q != 0);
        swaps = 0; was = out.drive;
        for (int k = 0; k < 100; k++) { roll_tick(); swaps += abs(out.drive - was) > 700; was = out.drive; }
        CHECK(swaps <= 5);                       /* not in a drive */
    }
}

/* 3.1.0, CT-42 and CT-43: an arc is a turn asked for while a drive by distance rolls forward, under laws other than 0: no wheel is turned on the spot, and
   the drive does not end. The sprint plans 38 counts a tick. */
static void f20_arc_and_sprint(void)
{
    fresh();
    in.enc_fly_a = in.enc_fly_b = -240; /* A + B 24 to the side that rolling unwinds: a drive needs no wait for its wheels (3.1.2) */
    rolled_rest = 0;
    motors(MODE_RUNNING);
    ticks(400);
    CHECK(control_choose(2, 3));
    CHECK(control_go(20));
    rolls(20);
    CHECK(control_turn_by(900));
    rolls(2);
    CHECK(control_arcs());
    CHECK(out.flags & FLAG_TURNING);
    int fastest = 0;
    for (int k = 0; k < 500; k++) { roll_tick(); fastest = out.box.plan_speed_q > fastest ? out.box.plan_speed_q : fastest; }
    CHECK(fastest > 4 * 20 && fastest <= 4 * 31); /* 3.1.2: in an arc even the sprint plans 31 counts a tick at most (0.41 m/s), and what it had as the arc began */
    CHECK(control_turn_end());                   /* 11 ends an arc where it is ... */
    rolls(2);
    CHECK(!control_arcs());
    CHECK(out.box.plan_speed_q != 0);            /* ... and the drive goes on */
    CHECK(control_turn_by(900)); rolls(2); CHECK(control_arcs());
    CHECK(control_turn_by(3600)); rolls(2);      /* several add up */
    CHECK(control_arcs());
}

/* SF-6, 2.9.3: a drive that loses its link stops firmly (flight 5: it rolled on for half a metre), and the black box keeps that second (kind 7). */
static void lost_link_stops(void)
{
    fresh();
    in.enc_fly_a = in.enc_fly_b = -240; /* as above */
    motors(MODE_RUNNING);
    ticks(400);
    CHECK(control_choose(1, 1));
    CHECK(control_go(16));
    int moments = 0;
    for (int k = 0; k < 600; k++) {
        in.enc_drive = (int16_t)(out.box.plan_speed_q / 4);
        tick();
        if (out.box.moment == BB_KIND_LINK) { moments++; }
    }
    const int fast = out.box.plan_speed_q;
    CHECK(fast >= 4 * 12);  /* it drives: 12 counts a tick or more ... */
    CHECK_EQ(moments, 0);   /* ... and nothing is kept for a link that is there */
    sup.link_held = true;
    int after_1s = fast;
    for (int k = 0; k < 400; k++) {
        in.enc_drive = (int16_t)(out.box.plan_speed_q / 4);
        tick();
        if (out.box.moment == BB_KIND_LINK) { moments++; CHECK_EQ(k, 0); }
        if (k == 199) { after_1s = out.box.plan_speed_q; }
    }
    CHECK_EQ(moments, 1);   /* the tick in which the order was ended, once */
    if (!(after_1s * 10 < fast * 3)) { printf("  a drive's plan: %d, and %d a second after its link was lost (quarter counts a tick)\n", fast, after_1s); }
    CHECK(after_1s * 10 < fast * 3); /* 69 and 13: under a third within a second (as a drive ends by itself, 10 counts a tick per second: 33) */
    CHECK(out.box.plan_speed_q * 10 < fast);
}

/* 3.4.0 (F25), CT-51: under set 5 a drive by distance brakes as hard as it speeds up, and its plan stands on the goal; under set 4 the same drive is 3.3.0's
   (slow down at 16 counts a tick per s, creep in). The wheel follows its plan here, tick for tick. */
static void f25_rides(void)
{
    int brake[2] = {0, 0}, top[2] = {0, 0}, done[2] = {0, 0}, read[2] = {0, 0};
    for (int set = 8; set <= 8; set++) {     /* (3.7.0: set 4, 3.3.0's behaviour beside it, is gone; 3.8.0: set 5 is set 8's) */
        fresh();
        settings_t s = *settings_get();
        s.belt[BELT_SLACK] = 10;                 /* a taut belt: only there it is bold */
        CHECK(settings_apply(&s));
        rolled_rest = 0;
        CHECK(control_hold_choose((uint8_t)set));
        in.enc_fly_a = in.enc_fly_b = -240;
        motors(MODE_RUNNING);
        ticks(400);
        CHECK(control_choose(1, 3));
        CHECK(control_go(28));
        int last_fast = 0, stood = 0, way = 0;
        for (int k = 0; k < 2400 && !stood; k++) {
            roll_tick();
            way += in.enc_drive;
            if (out.box.note == NOTE_LEANS) { read[1]++; CHECK(out.box.note_a >= 70 && out.box.note_a <= 130); } /* its own lean for an acceleration, within the owner's 30 % */
            if (out.box.plan_speed_q > top[1]) { top[1] = out.box.plan_speed_q; }
            if (out.box.plan_speed_q * 10 >= top[1] * 9) { last_fast = k; }
            if (k > 100 && out.box.plan_speed_q == 0) { stood = k; }
        }
        CHECK(stood > 0);
        brake[1] = stood - last_fast; done[1] = way;
    }
    if (!(brake[1] < 180)) { printf("  a leg of 28 quarter turns: set 5 brakes %d ticks from %d (quarter counts a tick); it rolled %d counts\n", brake[1], top[1], done[1]); }
    CHECK(read[1] >= 1);                         /* set 5 reads its lean (note 29), and has by the end of its first speed-up */
    CHECK(brake[1] < 180);                       /* 0.9 s from nine tenths of its speed to nothing */
    CHECK(top[1] > 4 * 30);
    (void)done;                                  /* (the black box's plan speed ends at 31.75 counts a tick, so this wheel is slower than the plan and says nothing of the place: brake.py does) */
}

/* 3.5.0 (F26), CT-52: under set 6 an arc at speed is a plan. Its course goes round by a rate that comes on and goes off smoothly, and ends by itself on the
   asked angle, whatever the body does (here the heading stands still: the rules of set 5 wait for it, the plan does not); with wheels that are full on the side
   the arc winds them to, the plan is cut before it begins and says so (note 5), and the rest is owed. */
static void f26_laws(void)
{
    int ended[2] = {0, 0}, spent[2] = {0, 0};
    for (int set = 8; set <= 8; set++) {     /* (3.7.0: set 6 is gone; 3.8.0: sets 5 and 7: set 8 has the plan) */
        for (int full = 0; full < 2; full++) {
            fresh();
            settings_t s = *settings_get();
            s.belt[BELT_SLACK] = 10;
            CHECK(settings_apply(&s));
            rolled_rest = 0;
            CHECK(control_hold_choose((uint8_t)set));
            in.enc_fly_a = in.enc_fly_b = (int16_t)(full ? -700 : -240); /* A + B at -70: a turn to the left takes it further down */
            motors(MODE_RUNNING);
            ticks(400);
            CHECK(control_choose(1, 3));
            CHECK(control_arc_radius(20)); rolls(2);
            CHECK(control_go(28));
            rolls(200);
            CHECK(out.box.plan_speed_q > 4 * 20);
            CHECK(control_turn_by(full ? 3600 : 900));
            int k = 0, notes = 0;
            for (; k < 600; k++) {
                roll_tick();
                if (out.box.note == NOTE_SPENT) { notes++; }
                if (k > 2 && !control_arcs()) { break; }
            }
            if (!full) { ended[1] = k; } else { spent[1] = notes; }
        }
    }
    if (!(ended[1] > 100 && ended[1] < 400)) { printf("  an arc of 90 deg with the heading standing still: set 8 ends after %d ticks\n", ended[1]); }
    CHECK(ended[1] > 100 && ended[1] < 400);     /* 90 deg at about 100 deg/s, a quarter of a second to come on and one to go off (set 7: within 300 ticks; set 8, whose arc
                                                    may gain speed meanwhile: 345, in 3.7.0 as here) */
    (void)ended[0];
    (void)spent;                                 /* (set 6 cut a full circle with 70 units in the wheels before it began and said so; set 7 lets the arc wait instead: turns.py) */
    CHECK(alg_turn_price(20.0f) > alg_turn_price(36.0f) && alg_turn_price(36.0f) > 0.2f && alg_turn_price(20.0f) < 2.0f); /* units of A + B a degree: cheaper the faster it rolls */
}

/* 3.8.0 (F29), CT-64 and PR-36: rules as dials, each within its bounds, RAM only; and the fence. The landing is told once (dials 12 to 15, 5 cm each); a drive that
   would end beyond it is ended before the edge, the plan brakes and stands, and the robot comes home by itself. The wheel follows its plan here, tick for tick. */
static void f29_fence_and_dials(void)
{
    fresh();
    for (uint8_t d = 0; d < 16; d++) { CHECK_EQ(control_dial_is(d), 0); }           /* after switch-on every rule is as built, and there is no fence */
    CHECK(!control_dial(16, 10)); CHECK(!control_dial(0, 1)); CHECK(!control_dial(0, 61)); CHECK(!control_dial(4, 15)); CHECK(!control_dial(11, 17));
    CHECK(control_dial(0, 4)); CHECK_EQ(control_dial_is(0), 4);
    CHECK(control_dial(4, 20)); CHECK(control_dial(11, 16)); CHECK(control_dial(2, 20));
    CHECK(control_dial(0, 0)); CHECK_EQ(control_dial_is(0), 0);                     /* 0: as built again */
    CHECK(!control_dial(12, 19)); CHECK(!control_dial(12, 201)); CHECK(!control_dial(13, 3)); CHECK(!control_dial(14, 101)); CHECK(!control_dial(15, 0));
    CHECK(control_dial(12, 20)); CHECK(control_dial(13, 4)); CHECK(control_dial(14, 4)); CHECK(control_dial(15, 4)); /* 1 m ahead, 20 cm behind and to either side */
    CHECK(control_dial(0xFF, 0xFF));                                                 /* every rule as built again ... */
    CHECK_EQ(control_dial_is(4), 0); CHECK_EQ(control_dial_is(11), 0); CHECK_EQ(control_dial_is(2), 0);
    CHECK_EQ(control_dial_is(12), 20); CHECK_EQ(control_dial_is(15), 4);             /* ... and the landing stays */
    for (int set = 1; set <= 9; set += (set == 1 ? 7 : 1)) {                         /* under the old law, under set 8 and under set 9 */
        fresh();
        settings_t st = *settings_get();
        st.belt[BELT_SLACK] = 10;
        CHECK(settings_apply(&st));
        rolled_rest = 0;
        CHECK(control_hold_choose((uint8_t)set));
        CHECK(control_dial(12, 20)); CHECK(control_dial(13, 4)); CHECK(control_dial(14, 4)); CHECK(control_dial(15, 4));
        in.enc_fly_a = in.enc_fly_b = -240;
        motors(MODE_RUNNING);
        ticks(400);
        CHECK(control_choose(1, 3));
        CHECK(control_go(28));                                                       /* 1.46 m: half a metre beyond the edge */
        int way = 0, furthest = 0, fenced = 0, home = 0;
        for (int k = 0; k < 6000 && !home; k++) {
            roll_tick();
            way += in.enc_drive;
            if (way > furthest) { furthest = way; }
            if (out.box.note == NOTE_FENCE) { fenced++; CHECK(out.box.note_a > 10 && out.box.note_a < 95); CHECK(out.box.note_b > -10 && out.box.note_b < 10); }
            if (out.box.note == NOTE_HOME) { home = k; }
        }
        if (!(fenced == 1 && furthest < 14280 && furthest > 2500 && (set == 1 || (home > 0 && abs(way) < 900)))) {
            printf("  the fence, set %d: told %d times; furthest %d counts (the edge: 15,033), home after %d ticks, %d counts from it\n", set, fenced, furthest, home, way);
        }
        CHECK_EQ(fenced, 1);                                                         /* said once (note 34) */
        CHECK(furthest < 14280);                                                     /* 5 cm before the edge at the least, by the plan */
        CHECK(furthest > 2500);                                                      /* (early: a first drive, before it has read its own lean, is counted on to brake as the old law does) */
        if (set != 1) { CHECK(home > 0 && abs(way) < 900); }                         /* it came home by itself, within 6 cm (the old law turns round first, and no heading turns here) */
    }
}

int main(void)
{
    srand(1);
    limits();
    authority();
    from_zero();
    held_start();
    turns();
    heading_hold();
    hold_keeps_its_target();
    hold_gives_up();
    new_place_after_a_turn();
    turn_begins_at_once();
    ready_and_calm();
    half_turn_either_way();
    let_down();
    fast_swing();
    lost_link_stops();
    f20_sets_lab_arc_sprint();
    f28_limit_run_ends();
    f29_stops();
    f28_fall_waits();
    f29_fence_and_dials();
    f20_arc_and_sprint();
    f21_hum_and_simple();
    f25_rides();
    f26_laws();
    balance_point();
    calibration();
    gains();
    return t_done("control");
}
