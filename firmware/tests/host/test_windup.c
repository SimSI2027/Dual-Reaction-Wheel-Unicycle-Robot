/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * CT-8, every integrator: waits while the command it adds to is at its limit,
 * unless it takes the command away from there. The prediction counts on the
 * command the motor got. SF-22: a number that is not finite is reported, gives
 * no command and is gone in the next run.
 *
 * What is checked cannot be seen from outside, so this includes the source.
 */
#include "../../core/control.c"

#include "t.h"

static attitude_t att;
static sup_out_t sup;
static control_in_t in;
static control_out_t out;

void attitude_heading_held(bool held) { (void)held; }
void attitude_curves(bool on) { (void)on; }
void attitude_forward(bool on) { (void)on; }
void attitude_forward_ten(bool on) { (void)on; }
float attitude_zero_unsure(void) { return 0.006f; }
void attitude_forward_eleven(bool on, bool free) { (void)on; (void)free; }
uint8_t attitude_zero_lost(void) { return 0; }
bool attitude_knocked(void) { return false; }
void attitude_zero_forgiven(void) { }
void attitude_felt(bool start, int16_t *peak, int16_t *still) { (void)start; *peak = 123; *still = 45; }
bool attitude_scale_known(void) { return false; }
void attitude_zero_told(int16_t *rate, int16_t *warmth) { *rate = 0; *warmth = 0; }
int8_t attitude_scale(int right) { (void)right; return 0; }

/* Balanced, running, and with this share of the full command allowed. */
static void fresh(uint16_t share)
{
    memset(&att, 0, sizeof att);
    memset(&sup, 0, sizeof sup);
    memset(&in, 0, sizeof in);
    att.roll_deg = 3.0f;
    att.pitch_deg = 1.0f;
    in.enc_fly_a = 4;
    in.enc_fly_b = -4;
    in.att = &att;
    in.sup = &sup;
    settings_init();
    CHECK(settings_set_gain(9, 0)); /* no kicks */
    control_init();
    CHECK(control_hold_choose(0)); /* without the hum, which goes to and fro beside the law's command (test_control.c has it) */
    sup.mode = MODE_RUNNING;
    sup.motors_on = true;
    sup.authority_permille = share;
}

static void ticks(int n) { while (n-- > 0) { control_step(&in, &out); } }

/* The wheel is off its place and rolls further away, or back. */
static void position(void)
{
    for (int dir = -1; dir <= 1; dir += 2) {
        fresh(1000);
        in.enc_drive = (int16_t)(2 * dir);
        ticks(20);
        CHECK(c.position * (float)dir > 20.0f); /* free: it adds up */

        fresh(50);
        in.enc_drive = (int16_t)(2 * dir);
        att.pitch_deg = 1.0f + 4.0f * (float)dir; /* the lean alone asks for more than the limit */
        ticks(10);
        CHECK(abs(out.drive) == 300);
        const float before = c.position;
        ticks(200);
        CHECK(abs(out.drive) == 300 && c.position == before);
        in.enc_drive = (int16_t)(-2 * dir); /* back: that may always be counted */
        ticks(20);
        CHECK((before - c.position) * (float)dir > 10.0f);
    }
}

/* Leaning against the limit the trim may only grow towards the lean, which asks for less; not away from it. */
static void pitch_trim(void)
{
    for (int dir = -1; dir <= 1; dir += 2) {
        fresh(50);
        att.pitch_deg = 1.0f + 4.0f * (float)dir;
        ticks(10);
        float before = c.pitch_trim;
        ticks(100);
        CHECK(abs(out.drive) == 300 && (c.pitch_trim - before) * (float)dir > 0.1f);
        before = c.pitch_trim;
        for (int k = 0; k < 20; k++) { att.pitch_rate += 10.0f * (float)dir; ticks(1); } /* falls faster than its lean explains */
        CHECK(abs(out.drive) == 300 && c.pitch_trim == before);

        fresh(1000); /* free: the same motion moves it */
        for (int k = 0; k < 5; k++) { att.pitch_rate += 10.0f * (float)dir; ticks(1); }
        CHECK(c.pitch_trim * (float)dir < -0.1f);
    }
}

/* 2.9.2 (CT-32): the trim a run begins with is behind by how fast the body comes up: 0.027 deg for every deg/s, 1.2 deg at most, either way. */
static void trim_after_a_raise(void)
{
    float began[5];
    for (int n = 0; n < 5; n++) {
        fresh(1000);
        sup.mode = MODE_STARTING; /* in his hands: nothing learns yet */
        sup.held_stage = SF_STAGE_IN_HAND;
        sup.run_started = true;
        att.pitch_rate = (float[]){0.0f, 30.0f, -30.0f, 60.0f, -60.0f}[n];
        ticks(1);
        began[n] = c.pitch_trim;
    }
    if (!(fabsf(began[1] - began[0] + 0.81f) < 0.02f)) { printf("  the trim begins at %.2f still, %.2f and %.2f raised at 30, %.2f and %.2f at 60 deg/s\n", (double)began[0], (double)began[1], (double)began[2], (double)began[3], (double)began[4]); }
    CHECK(fabsf(began[0]) < 0.01f);
    CHECK(fabsf(began[1] - began[0] + 0.81f) < 0.02f && fabsf(began[2] - began[0] - 0.81f) < 0.02f);
    CHECK(fabsf(began[3] - began[0] + 1.2f) < 0.02f && fabsf(began[4] - began[0] - 1.2f) < 0.02f);
}

static void roll_trim(void)
{
    for (int dir = -1; dir <= 1; dir += 2) {
        fresh(50);
        att.roll_deg = 3.0f - 2.0f * (float)dir; /* asks for more A - B with dir = 1 */
        ticks(10);
        CHECK(abs(out.fly_a) == 175 && abs(out.fly_b) == 175);
        float before = c.trim;
        ticks(20);
        CHECK((before - c.trim) * (float)dir > 0.1f); /* towards the lean: asks for less */
        before = c.trim;
        for (int k = 0; k < 20 + CALM_TAPS; k++) { /* would move the trim with dir, once the rate has come through its filter (2.0.1) */
            if (k == CALM_TAPS) { before = c.trim; }
            att.roll_rate -= 5.0f * (float)dir;
            ticks(1);
            CHECK((c.trim - before) * (float)dir <= 0.0f);
        }
        CHECK(abs(out.fly_a) == 175 && abs(out.fly_b) == 175 && c.trim == before);

        fresh(1000);
        for (int k = 0; k < 5; k++) { att.roll_rate -= 5.0f * (float)dir; ticks(1); }
        CHECK(c.trim * (float)dir > 0.01f);
    }
}

static void tight(void)
{
    settings_t s = *settings_get();
    s.belt[BELT_SLACK] = 0;
    CHECK(settings_apply(&s));
}

/* What the law adds for the drive's friction, as control.c works it out. */
static float rolling(void)
{
    return c.moved_age < FRICTION_TICKS ? c.moved * drive_friction(c.pace) : 0.0f;
}

/* Step limit and soft start hold the command back: the prediction holds what went out, not what was asked. What is added for the drive's
   friction is no push on the body: a standing wheel gets none (2.0.1), a rolling one gets it the way it rolls, and the prediction leaves it out. */
static void prediction(void)
{
    for (float pace = 0.0f; pace < 30.0f; pace += 0.25f) { /* the friction's curve without an exponential function: within 5 PWM of the model's */
        const float x = pace / FRICTION_PACE, model = FRICTION_SHARE * (FRICTION_FAST + (FRICTION_CRAWL - FRICTION_FAST) * expf(-x * x));
        CHECK(fabsf(drive_friction(pace) - model) < 5.0f);
    }
    fresh(1000);
    tight();
    ticks(5);
    att.pitch_deg = 5.0f;
    ticks(1);
    CHECK(out.drive == -380);
    CHECK(rolling() == 0.0f && fabsf(c.pitch_past[0] - 380.0f) < 1.0f);
    fresh(50);
    tight();
    att.pitch_deg = 5.0f;
    ticks(30);
    CHECK(out.drive == -300 && fabsf(c.pitch_past[0] - 300.0f) < 1.0f);
    for (int dir = -1; dir <= 1; dir += 2) { /* rolling, either way */
        fresh(50);
        tight();
        in.enc_drive = (int16_t)(3 * dir);
        att.pitch_deg = 5.0f;
        ticks(30);
        CHECK(c.moved == (float)dir && fabsf(rolling()) > 0.5f * FRICTION_FAST && fabsf(rolling()) < FRICTION_CRAWL);
        CHECK(fabsf(c.pitch_past[0] - (c.drive - rolling())) < 1.0f);
        CHECK(dir < 0 || out.drive == -300); /* rolling the way of the push, the limit holds it back as well */
        in.enc_drive = 0; /* it stands: the share for friction goes after FRICTION_TICKS */
        ticks(FRICTION_TICKS - 1);
        CHECK(rolling() != 0.0f);
        ticks(1);
        CHECK(rolling() == 0.0f && fabsf(c.pitch_past[0] - 300.0f) < 1.0f);
    }
}

/*
 * How strong the reaction wheels' motors are: learned from what the encoders show, within an eighth (the loops bear far more), never more
 * than 1.6 or less than 1, not while a wheel stands or its command is at the limit, and forgotten at the next start.
 */
static void strength(void)
{
    static const float REAL[] = {0.5f, 0.7f, 0.85f, 1.0f, 1.05f, 1.3f}; /* of the model's */
    for (size_t k = 0; k < sizeof REAL / sizeof REAL[0]; k++) {
        float speed = 10.0f, real[2] = {0.0f, 0.0f}, acts = 0.0f;
        fresh(1000);
        for (int n = 0; n < 4000; n++) {
            const float want = (n / 40 % 2 == 0 ? 60.0f : -60.0f) + 4.0f * (15.0f - speed); /* speeding up and braking, always turning one way */
            const spin_t a = spin_of(&WHEEL_A, &c.a, speed + DT * c.a.acc[0], want);
            float acc = unreversed(&a, want);
            acc += braked(&a, want - acc);
            const float asked = command_for(&a, acc), u = c.a.more * asked;
            remember(c.a.acc, 3, arrives(&a, asked));
            remember(c.a.u, 3, u);
            /* what this motor makes of it: its driver builds the command up as the model's, and all of it is worth REAL[k] */
            const float had = u * acts < 0.0f ? 0.0f : fabsf(acts);
            acts = (u < 0.0f ? -1.0f : 1.0f) * fminf(fabsf(u), had + c.a.more * WHEEL_A.rise);
            const float pushed = REAL[k] * acts;
            remember(real, 2, pushed > 0.0f ? WHEEL_A.push * fmaxf(pushed - WHEEL_A.back * speed - WHEEL_A.dead, 0.0f) - WHEEL_A.drag
                                            : -WHEEL_A.brake * fmaxf(-pushed - WHEEL_A.brake_dead, 0.0f) - WHEEL_A.drag);
            speed += DT * (0.2f * real[0] + 0.8f * real[1]); /* the motors answer 0.8 ticks late */
            learn_strength(&c.a, &WHEEL_A, speed);
            CHECK(c.a.more >= STRENGTH_LEAST && c.a.more <= STRENGTH_MOST);
        }
        const float right = fminf(STRENGTH_MOST, fmaxf(STRENGTH_LEAST, 1.0f / REAL[k]));
        if (fabsf(c.a.more - right) > 0.125f * right) { printf("  motor of %.2f: learned %.2f, right %.2f\n", (double)REAL[k], (double)c.a.more, (double)right); }
        CHECK(fabsf(c.a.more - right) <= 0.125f * right);
    }
    const float before = c.a.more;
    c.a.speed = 0.0f;
    for (int n = 0; n < 100; n++) { learn_strength(&c.a, &WHEEL_A, 0.0f); } /* it stands */
    CHECK(c.a.more == before);
    for (int i = 0; i < 3; i++) { c.a.u[i] = (float)FLY_CMD_MAX; }
    c.a.speed = 20.0f;
    for (int n = 0; n < 100; n++) { learn_strength(&c.a, &WHEEL_A, 20.0f); } /* at the limit it cannot give more */
    CHECK(c.a.more == before);
    /* S9: while the body rocks, what a wheel seems to lack is the rocking (robots 41124 and 47132, scripts/rare_robots.py) */
    for (int i = 0; i < 3; i++) { c.a.u[i] = 600.0f; c.a.acc[i] = 60.0f; }
    c.swing = 2.0f * STRENGTH_SWING;
    for (int n = 0; n < 100; n++) { learn_strength(&c.a, &WHEEL_A, 20.0f); }
    CHECK(c.a.more == before);
    c.swing = 0.0f;
    for (int n = 0; n < 100; n++) { learn_strength(&c.a, &WHEEL_A, 20.0f); }
    CHECK(c.a.more > before);
    fresh(1000);
    CHECK(c.a.more == 1.0f && c.b.more == 1.0f);
}

/* SF-22 */
static void not_finite(void)
{
    static const float BAD[] = {NAN, INFINITY, -INFINITY};
    float *const value[] = {&att.roll_deg, &att.pitch_deg, &att.heading_deg, &att.roll_rate, &att.pitch_rate, &att.turn_rate,
                            &c.trim, &c.pitch_trim, &c.position, &c.kick, &c.gap, &c.wheel, &c.torque, &c.torque_now,
                            &c.roll_past[4], &c.pitch_past[2], &c.speed, &c.a.acc[1], &c.b.acc[0], &c.a.more, &c.b.more,
                            &c.a.lacked, &c.b.worth, &c.swing, &c.last_rate, &c.last_pitch_rate};
    for (size_t k = 0; k < sizeof value / sizeof value[0]; k++) {
        for (int b = 0; b < 3; b++) {
            fresh(1000);
            att.pitch_deg = 2.0f;
            ticks(20);
            CHECK(!out.not_finite && out.drive != 0);
            *value[k] = BAD[b];
            bool seen = false;
            for (int n = 0; n < 5 && !seen; n++) { /* an old command needs a few ticks to come up */
                ticks(1);
                seen = out.not_finite;
                CHECK(!seen || (out.fly_a == 0 && out.fly_b == 0 && out.drive == 0));
                CHECK(abs(out.fly_a) <= FLY_CMD_MAX && abs(out.fly_b) <= FLY_CMD_MAX && abs(out.drive) <= DRIVE_CMD_MAX);
            }
            CHECK(seen || (b > 0 && all_finite(&att, 0.0f))); /* an infinite one may have been cut to its limit: gone as well */
            att = (attitude_t){.roll_deg = 3.0f, .pitch_deg = 2.0f};
            ticks(20);
            CHECK(!out.not_finite && out.drive != 0); /* nothing of it is left */
        }
    }
    CHECK(fw_finite(0.0f) && fw_finite(-3e38f) && !fw_finite(NAN) && !fw_finite(INFINITY) && !fw_finite(-INFINITY));
    CHECK(fw_round(NAN) == 0 && fw_round(INFINITY) == 0 && fw_round(-INFINITY) == 0 && fw_round(-2.5f) == -3);
}

int main(void)
{
    position();
    pitch_trim();
    trim_after_a_raise();
    roll_trim();
    prediction();
    strength();
    not_finite();
    return t_done("windup");
}
