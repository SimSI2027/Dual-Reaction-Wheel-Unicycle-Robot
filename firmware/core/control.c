/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Balance, drive and motor outputs. CT-5 to CT-10, CT-13.
 *
 * Sideways: the reaction wheels' accelerations apart (A - B). Front to back:
 * the drive wheel. Heading: the accelerations together (A + B), from
 * control_turn.c. Both balance loops are state feedback on what is measured
 * now plus what was commanded in the last ticks and has not arrived yet; the
 * numbers come from the plant model (scripts/design_control.py,
 * docs/firmware/CONTROL.md). The model's motor curves are inverted, so the
 * loops ask for accelerations, not for PWM.
 *
 * Signs: the data pack's. Roll grows leaning left, pitch leaning forward. The
 * drive command is positive backward, as in the recordings (QUESTIONS Q21).
 */
#include "control_parts.h"

#include <stdlib.h>
#include <string.h>

/* ---- the plant, nominal fit of the data pack (params.json) ---- */

/* A reaction wheel: acceleration = push (|u| - back |s| - dead) - drag, or -brake (|u| - brake_dead) - drag when reversed. */
typedef struct { float push, back, dead, brake, brake_dead, drag; } wheel_t;
static const wheel_t WHEEL_A = {0.918f, 4.78f, 146.6f, 0.759f, 88.3f, 45.2f};
static const wheel_t WHEEL_B = {0.844f, 4.61f, 142.5f, 1.077f, 101.7f, 12.5f};

#define DRIVE_SPEED_PER_PWM 0.00552f /* counts per tick */
#define DRIVE_LAG           0.291f   /* share of the way the motor's torque goes in one tick: 1 - exp(-5 ms / 14.5 ms) */
#define LEAN_PER_SPEED      0.2f     /* deg per count per tick: the lean that holds a steady speed */

/* ---- feedback on commands under way, newest first (design_control.py) ---- */
static const float ROLL_PAST[5] = {0.1118f, 0.1169f, 0.1222f, 0.1278f, 0.0459f};
static const float PITCH_PAST[5] = {0.0783f, 0.0811f, 0.0840f, 0.0871f, 0.0808f};
#define PITCH_TORQUE 0.266f           /* PWM per PWM of motor torque on its way */

/* ---- limits ---- */
#define OPPOSED_ACC_MAX   1500.0f     /* units/s2 of A - B */
#define COMMON_ACC_MAX    1500.0f
#define FLY_STEP          800.0f      /* CT-8, per tick */
#define DRIVE_STEP        1000.0f
#define TRIM_MAX          1.5f        /* deg the opposed speed may shift the roll target by (CT-14) */
#define SOFT_OPPOSED      40.0f       /* |A - B| in the soft start: 20 each; CT-13 allows 25, and from 15 the body counts as held */
#define SOFT_LEARN        20.0f       /* 1/s2: how fast the soft start finds out what these motors need */
#define PROBE_DEG         0.5f        /* soft start: lean asked for, to see whether the body answers */
#define SPEED_RAMP        0.05f       /* counts per tick per tick: 10 units a second (CT-9: at most 24) */
#define PITCH_TRIM_RATE   0.3f        /* 1/s, later; at the start 1 / (time + 0.2 s), as a mean would learn */
#define PITCH_FALL        49.4f       /* 1/s2, data pack: w2 */
#define PITCH_ROLLING     -22.3f      /* deg/s2 per count per tick, data pack: cv */
#define PITCH_REACTION    -7.08f      /* deg/s2 per count per tick per second, data pack: c */
#define PITCH_TRIM_MAX    1.5f
#define WHEEL_FULL        58.0f       /* from here a wheel is asked for less and less ... */
#define WHEEL_END         70.0f       /* ... and here for no more: a fall that is lost must not race it */
#define STALL_ACC         20.0f       /* units/s2 asked for */
#define STALL_TICKS       16          /* ticks of that without one encoder count: the wheel sticks or is blocked */
#define STALL_STEP        60.0f       /* PWM more per tick then, until it moves or SF-4 stops the run */
#define POSITION_STANDING 1500.0f     /* counts of error the position hold acts on (CT-10) */
#define POSITION_DRIVING  600.0f

/* ---- static friction of the drive wheel: short kicks ---- */
#define KICK_TICKS   3                /* the torque aimed at is reached after these */
#define KICK_FOLLOW  8
#define KICK_LEAST   215.0f           /* PWM the law must ask for */
#define KICK_PLAIN   840.0f           /* above this the law itself moves the wheel */
static const float KICK_SHARE[KICK_TICKS + 1] = {0.0f, 1.0f / 0.2917f, 1.0f / 0.4983f, 1.0f / 0.6446f}; /* 1 / (1 - (1 - DRIVE_LAG)^k) */
static const float KICK_LEFT[KICK_TICKS + 1] = {0.0f, 0.7083f, 0.5017f, 0.3554f};                      /* (1 - DRIVE_LAG)^k */

static struct {
    float roll_past[5], pitch_past[5];
    float wheel_a, wheel_b;        /* speed still to come from commands under way, units */
    float acc_a[2], acc_b[2];
    float trim;                    /* deg: where the body really balances, seen from the roll target */
    float last_rate, last_opposed;
    float pitch_trim;              /* deg: the same front to back */
    float last_pitch_rate, last_drive;
    float stood;                   /* s the trim has been learning */
    int   stall_a, stall_b;        /* ticks without an answer; negative: pushed backward */
    float probe;                   /* deg */
    float soft;                    /* units/s2 the soft start adds: what these motors need more than the model's */
    float torque;                  /* motor torque the drive command has built up, PWM */
    float position;                /* counts from where the wheel should be */
    float speed;                   /* wanted, after the ramp */
    float fly_a, fly_b, drive;     /* last commands */
    float kick;                    /* learned size as a share of its gain; kept between runs */
    float kick_dir;
    int   kick_tick;
    float kick_peak;
    float torque_now;              /* motor torque all commands so far add up to, PWM */
} c;

static sup_event_t events[2];
static uint8_t n_events;

void control_event(uint8_t id, float a, float b, float d)
{
    if (n_events >= 2u) { return; }
    const sup_event_t e = {id, (int16_t)fw_round(clampf(a, 32000.0f)), (int16_t)fw_round(clampf(b, 32000.0f)),
                           (int16_t)fw_round(clampf(d, 32000.0f))};
    events[n_events++] = e;
}

static void remember(float *past, int n, float now)
{
    for (int i = n - 1; i > 0; i--) { past[i] = past[i - 1]; }
    past[0] = now;
}

static float recall(const float *gain, const float *past, int n)
{
    float sum = 0.0f;
    for (int i = 0; i < n; i++) { sum += gain[i] * past[i]; }
    return sum;
}

static void start_from_zero(void) /* CT-8; only what was learned about the friction stays */
{
    float kick = c.kick;
    memset(&c, 0, sizeof c);
    c.kick = kick;
}

void control_init(void)
{
    c.kick = 1.0f;
    start_from_zero();
    n_events = 0;
    zero_init();
    turn_init();
}

/* ---- sideways ---- */

/* The change of A - B that keeps the body over its balance point, units/s2. */
static float balance_sideways(const view_t *v, bool bounded)
{
    const float lean_gain = (float)v->gain[0];
    float lean = v->att->roll_deg - zero_roll_target();
    if (bounded) {
        if (c.probe == 0.0f) { c.probe = lean > 0.0f ? -PROBE_DEG : PROBE_DEG; }
        lean -= c.probe;
        c.trim = 0.0f;
    } else {
        /* The balance point moves with the place on the floor. The body's own motion shows it:
         * d(rate)/dt = FALL (lean - balance) + REACTION d(A - B)/dt, so balance = lean - (rest) / FALL, smoothed. */
        float gained = v->att->roll_rate - c.last_rate - REACTION * (v->opposed - c.last_opposed);
        c.probe = 0.0f;
        c.trim = clampf(c.trim + 0.01f * (float)v->gain[3] * (DT * (lean - c.trim) - gained / FALL), TRIM_MAX);
        lean -= c.trim;
    }
    c.last_rate = v->att->roll_rate;
    c.last_opposed = v->opposed;
    float acc = -(lean_gain * lean + 0.1f * (float)v->gain[1] * v->att->roll_rate - 0.01f * (float)v->gain[2] * v->opposed)
                - recall(ROLL_PAST, c.roll_past, 5);
    acc = clampf(acc, OPPOSED_ACC_MAX);
    if (bounded) { /* CT-13: a held body must not wind the wheels up */
        const float dir = acc > 0.0f ? 1.0f : -1.0f, room = SOFT_OPPOSED - dir * v->opposed;
        c.soft = clampf(c.soft + SOFT_LEARN * room * DT, 400.0f);
        acc = dir * fminf(fabsf(acc), 12.0f * room) + dir * c.soft;
    }
    remember(c.roll_past, 5, acc);
    return acc;
}

/* The PWM that gives a wheel this acceleration at this speed. */
static float wheel_command(const wheel_t *w, float speed, float acc)
{
    float dir = fabsf(speed) > 0.3f ? (speed > 0.0f ? 1.0f : -1.0f) : (acc > 0.0f ? 1.0f : -1.0f);
    float along = acc * dir + w->drag, u;
    if (along > 0.0f) {
        u = along / w->push + w->back * fabsf(speed) + w->dead;
    } else {
        u = along / w->brake - w->brake_dead;
    }
    return u * dir;
}

/* Has a wheel stopped answering? Then the other one is all there is, and SF-3 and SF-4 are to end the run. */
static bool stalled(void) { return abs(c.stall_a) >= STALL_TICKS || abs(c.stall_b) >= STALL_TICKS; }

/* No wheel is asked to go faster once it is close to what SF-3 allows. */
static float governed(float acc, float speed)
{
    if (stalled()) { return acc; }
    float share = (WHEEL_END - fabsf(speed)) / (WHEEL_END - WHEEL_FULL);
    if (acc * speed <= 0.0f || share >= 1.0f) { return acc; }
    return share > 0.0f ? acc * share : 0.0f;
}

/*
 * A wheel that is asked to move and does not: more and more, up to the full
 * command. A sticky bearing gives way; a blocked wheel keeps the command at its
 * limit, and that is what SF-4 looks for.
 */
static float past_stall(int *ticks, float u, float acc, int16_t counts)
{
    if (counts != 0) { *ticks = 0; return u; }
    int n = *ticks < 0 ? -*ticks : *ticks;
    if (n < STALL_TICKS) {
        if (fabsf(acc) > STALL_ACC) { (*ticks)++; }
        if (n + 1 == STALL_TICKS && u < 0.0f) { *ticks = -*ticks; } /* the direction stays as it is now */
        return u;
    }
    float dir = *ticks > 0 ? 1.0f : -1.0f;
    *ticks += *ticks > 0 ? 1 : -1;
    return dir * ((float)WHEEL_A.dead + STALL_STEP * (float)(n - STALL_TICKS));
}

static void drive_wheels_apart_and_together(const control_in_t *in, float opposed_acc, float common_acc, control_out_t *out)
{
    const float want_a = 0.5f * (common_acc + opposed_acc), want_b = 0.5f * (common_acc - opposed_acc);
    float acc_a = governed(want_a, 0.05f * (float)in->enc_fly_a);
    float acc_b = governed(want_b, 0.05f * (float)in->enc_fly_b);
    /* Balance goes first: what one wheel may not give, the other one gives. The body may turn a little then. */
    const float short_a = want_a - acc_a, short_b = want_b - acc_b;
    acc_a = governed(acc_a - short_b, 0.05f * (float)in->enc_fly_a);
    acc_b = governed(acc_b - short_a, 0.05f * (float)in->enc_fly_b);
    float limit = (float)FLY_CMD_MAX * 0.001f * (float)in->sup->authority_permille;
    float a = wheel_command(&WHEEL_A, 0.05f * (float)in->enc_fly_a + DT * (c.acc_a[0] + c.acc_a[1]), acc_a);
    float b = wheel_command(&WHEEL_B, 0.05f * (float)in->enc_fly_b + DT * (c.acc_b[0] + c.acc_b[1]), acc_b);
    remember(c.acc_a, 2, acc_a);
    remember(c.acc_b, 2, acc_b);
    if (!in->sup->opposed_bounded) {
        a = past_stall(&c.stall_a, a, acc_a, in->enc_fly_a);
        b = past_stall(&c.stall_b, b, acc_b, in->enc_fly_b);
    }
    c.fly_a = clampf(towards(c.fly_a, a, FLY_STEP), limit);
    c.fly_b = clampf(towards(c.fly_b, b, FLY_STEP), limit);
    out->fly_a = fw_round(c.fly_a);
    out->fly_b = fw_round(c.fly_b);
}

/* ---- front to back ---- */

/*
 * The wheel sticks: below about 500 PWM nothing moves, and a law that waits for
 * that lets the body lean first. So while it stands and the law asks for
 * something, it gets a kick of 3 ticks, aimed at the motor torque that is just
 * enough to move it (the motor follows a command slowly, so what it still has
 * from the last ones counts). The torque is learned: up a little when nothing
 * moved, down when the wheel went faster than one count a tick.
 */
static float past_friction(float u, float speed, float first_size)
{
    const float aim = first_size * c.kick * c.kick_dir;
    if (c.kick_tick > 0) {
        c.kick_tick++;
        if (c.kick_tick > 2) { c.kick_peak = fmaxf(c.kick_peak, speed * c.kick_dir); }
        if (c.kick_tick <= KICK_TICKS) {
            int left = KICK_TICKS + 1 - c.kick_tick;
            return (aim - KICK_LEFT[left] * c.torque_now) * KICK_SHARE[left];
        }
        if (c.kick_tick <= KICK_TICKS + KICK_FOLLOW) { return u; }
        if (c.kick_peak < 1.0f) { c.kick *= 1.04f; }
        if (c.kick_peak > 1.0f) { c.kick *= 0.99f; }
        c.kick = fminf(1.6f, fmaxf(0.5f, c.kick));
        c.kick_tick = 0;
    }
    if (speed != 0.0f || fabsf(u) > KICK_PLAIN || first_size == 0.0f) { return u; }
    if (fabsf(u) < KICK_LEAST) { return 0.0f; }
    c.kick_tick = 1;
    c.kick_dir = u > 0.0f ? 1.0f : -1.0f;
    c.kick_peak = 0.0f;
    return (first_size * c.kick * c.kick_dir - KICK_LEFT[KICK_TICKS] * c.torque_now) * KICK_SHARE[KICK_TICKS];
}

static void balance_front_to_back(const control_in_t *in, const view_t *v, control_out_t *out)
{
    const float limit = (float)DRIVE_CMD_MAX * 0.001f * (float)in->sup->authority_permille;
    const bool moving = c.speed != 0.0f;
    c.speed = towards(c.speed, v->running ? (float)v->joy.drive_target : 0.0f, SPEED_RAMP);
    if (moving && c.speed == 0.0f) { c.position = 0.0f; } /* stand where it is now */
    c.position = clampf(c.position + v->drive - c.speed, c.speed != 0.0f ? POSITION_DRIVING : POSITION_STANDING);

    if (v->running && c.speed == 0.0f) { /* as sideways */
        float gained = v->att->pitch_rate - c.last_pitch_rate - PITCH_REACTION * (v->drive - c.last_drive)
                       - PITCH_ROLLING * v->drive * DT;
        float off = v->att->pitch_deg - zero_pitch_target() - c.pitch_trim;
        float learn = fmaxf(PITCH_TRIM_RATE, 1.0f / (c.stood + 0.2f));
        c.stood += DT;
        c.pitch_trim = clampf(c.pitch_trim + learn * (DT * off - gained / PITCH_FALL), PITCH_TRIM_MAX);
    }
    c.last_pitch_rate = v->att->pitch_rate;
    c.last_drive = v->drive;

    /* Standing, every reference is zero. Driving, the lean and the command that go with the speed. */
    const float steady = c.speed / DRIVE_SPEED_PER_PWM;
    const float lean = v->att->pitch_deg - zero_pitch_target() - c.pitch_trim - LEAN_PER_SPEED * c.speed;
    float u = (float)v->gain[5] * lean + 0.1f * (float)v->gain[6] * v->att->pitch_rate + (float)v->gain[7] * (v->drive - c.speed)
              + 0.001f * (float)v->gain[8] * c.position - PITCH_TORQUE * c.torque - recall(PITCH_PAST, c.pitch_past, 5);
    u = clampf(u, (float)DRIVE_CMD_MAX);
    c.torque += DRIVE_LAG * (0.5f * (c.pitch_past[3] + c.pitch_past[4]) - c.torque);
    remember(c.pitch_past, 5, u);
    u = past_friction(u + steady, v->drive, (float)v->gain[9]);
    c.drive = clampf(towards(c.drive, u, DRIVE_STEP), limit);
    c.torque_now += DRIVE_LAG * (c.drive - c.torque_now);
    out->drive = -fw_round(c.drive); /* Q21: positive = backward */
}

/* ---- one tick ---- */

void control_step(const control_in_t *in, control_out_t *out)
{
    const settings_t *set = settings_get();
    view_t v;
    memset(&v, 0, sizeof v);
    v.att = in->att;
    v.opposed = 0.05f * (float)(in->enc_fly_a - in->enc_fly_b);
    v.common = 0.05f * (float)(in->enc_fly_a + in->enc_fly_b);
    v.drive = (float)in->enc_drive;
    v.running = in->sup->mode == MODE_RUNNING;
    v.run_started = in->sup->run_started;
    v.joy = joy_map(in->sup->direction_active ? in->sup->direction_angle : JOY_RELEASED_ANGLE);
    v.features = set->features;
    v.gain = set->gain;

    memset(out, 0, sizeof *out);
    n_events = 0;
    if (v.run_started || !in->sup->motors_on) { start_from_zero(); }
    if (!in->sup->motors_on) {
        turn_abort(&v);
        zero_abort();
        zero_step(&v, false);
    } else {
        float common_acc = turn_step(&v);
        zero_step(&v, v.running && v.joy.released && c.speed == 0.0f && !control_turning());
        float opposed_acc = balance_sideways(&v, in->sup->opposed_bounded);
        drive_wheels_apart_and_together(in, opposed_acc, clampf(common_acc, COMMON_ACC_MAX), out);
        balance_front_to_back(in, &v, out);
    }
    out->flags = (uint16_t)(zero_flags() | (control_turning() ? FLAG_TURNING : 0u));
    control_balance_point(&out->balance_roll_cd, &out->balance_pitch_cd);
    out->n_events = n_events;
    memcpy(out->events, events, sizeof events);
}
