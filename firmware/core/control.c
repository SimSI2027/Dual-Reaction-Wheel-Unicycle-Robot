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
 * drive command is positive backward, as in the recordings (HW-5).
 */
#include "control_parts.h"

#include <stdlib.h>
#include <string.h>

/* ---- the plant, nominal fit of the data pack (params.json) ---- */

/* A reaction wheel: acceleration = push (|u| - back |s| - dead) - drag, or -brake (|u| - brake_dead) - drag when reversed. */
typedef struct { float push, back, dead, brake, brake_dead, drag; } wheel_t;
static const wheel_t WHEEL_A = {0.918f, 4.78f, 146.6f, 0.759f, 88.3f, 45.2f};
static const wheel_t WHEEL_B = {0.844f, 4.61f, 142.5f, 1.077f, 101.7f, 12.5f};

/* The drive behind its slack belt (data pack, model/belt.json). */
#define DRIVE_SPEED_PER_PWM 0.0075f  /* counts per tick */
#define DRIVE_LAG           0.291f   /* share of the way the motor's torque goes in one tick */
#define DRIVE_FRICTION      235.0f   /* PWM that only keeps the motor turning: added to what the law asks for ... */
#define FRICTION_SOFT       198.0f   /* ... in full from this many PWM on, less below */
#define LEAN_PER_SPEED      0.05f   /* deg per count per tick: lean while rolling; the plants say 0.11 with a belt, -0.2 to 0.3 without */
#define WHEEL_COASTS        0.64f    /* of its speed a wheel keeps in a tick while the belt is loose: exp(-5 ms / 11 ms) */

/* ---- feedback on commands under way, newest first (design_control.py) ---- */
static const float ROLL_PAST[5] = {0.1118f, 0.1169f, 0.1222f, 0.1278f, 0.0459f};
#define PITCH_PAST_1 0.541f
#define PITCH_PAST_2 0.48f
#define PITCH_TORQUE (-0.337f)           /* PWM per PWM of motor torque on its way */

/* ---- limits ---- */
#define OPPOSED_ACC_MAX   1500.0f     /* units/s2 of A - B */
#define COMMON_ACC_MAX    1500.0f
#define FLY_STEP          800.0f      /* CT-8, per tick */
#define TRIM_MAX          1.5f        /* deg the opposed speed may shift the roll target by (CT-14) */
#define SOFT_OPPOSED      40.0f       /* |A - B| in the soft start: 20 each; CT-13 allows 25, and from 15 the body counts as held */
#define SOFT_COMMON       10.0f       /* 1/s: in the soft start A + B is held near 0, or the stronger motor's wheel runs on in the hands */
#define SOFT_LEARN        20.0f       /* 1/s2: how fast the soft start finds out what these motors need */
#define PROBE_DEG         0.5f        /* soft start: lean asked for, to see whether the body answers */
#define SPEED_RAMP        0.03f       /* counts per tick per tick: 6 units a second. S9: at 10, robots with a late sensor began to swing and fell */
#define SPEED_BRAKE       0.05f       /* 10 units a second, the most CT-9 allows */
#define PITCH_TRIM_RATE   0.5f        /* 1/s, later; at the start 1 / (time + 0.2 s), as a mean would learn */
#define PITCH_FALL        49.4f       /* 1/s2, data pack: w2 */
#define PITCH_REACTION    -5.56f      /* deg/s2 per count per tick per second, data pack, belt: c */
#define SENSOR_LATE       0.8f        /* ticks the angle sensor is taken to be later than identified; more bears more delay, but rolls more at rest */
#define SPEED_EASE        10.0f       /* counts per tick */
#define SPEED_REST        0.6f        /* share of what is beyond */
#define PITCH_TRIM_MAX    1.5f
#define WHEEL_FULL        58.0f       /* from here a wheel is asked for less and less ... */
#define WHEEL_END         70.0f       /* ... and here for no more: a fall that is lost must not race it */
#define HELD_BACK         1.0f        /* PWM: less is rounding */
#define STALL_ACC         10.0f       /* units/s2 asked for */
#define STALL_TICKS       16          /* ticks of that without one encoder count: the wheel sticks or is blocked */
#define STALL_SPEED       0.5f        /* units: so much change of speed asked for, all in all, and not one encoder count (a twentieth of one) */
#define STALL_STEP        150.0f      /* PWM more per tick then, until it moves or SF-4 stops the run. S9: 60 took 1.06 s once, M4 allows 1 */
#define STRENGTH_LEARN    2.0f        /* 1/s: how fast the law finds out that a wheel's motor answers more weakly (warm, battery low) */
#define STRENGTH_LEAST    1.0f        /* what its commands may be multiplied by */
#define STRENGTH_MOST     1.6f
#define STRENGTH_SMOOTH   0.05f       /* a tenth of a second */
#define STRENGTH_SURE     0.05f       /* so much is left alone: noise, and what the loops bear anyway */
#define STRENGTH_SWING    3.0f        /* deg/s on the average over the last quarter of a second: rocking */
#define STRENGTH_SPEED    5.0f        /* units: slower, friction decides, not the motor (S9: from 1 on, a wheel with more friction got too much help) */
#define POSITION_STANDING 1500.0f     /* counts of error the position hold acts on (CT-10) */
#define POSITION_DRIVING  600.0f

/* ---- the slack of the drive belt: a gentle push closes it before the law pushes the body ---- */
#define TAKE_UP_LEAST  286.0f          /* PWM the law must ask for, towards the loose side */
#define TAKE_UP_SPEED  2.52f           /* counts per tick the motor may reach in the gap ... */
#define TAKE_UP_MORE   3.96f           /* ... and this much more for every 1000 PWM the law asks for */
#define TAKE_UP_START  528.0f         /* PWM that sets the motor going */
#define TAKE_UP_GAIN   20.4f         /* PWM per count per tick of speed it lacks */
#define TAKE_UP_MOST   900.0f         /* PWM, whatever happens */
#define BELT_TIGHT     1.18f           /* counts from its end the gap counts as closed */

/* ---- static friction of the drive wheel: short kicks ---- */
#define KICK_TICKS   3                /* the torque aimed at is reached after these */
#define KICK_FOLLOW  8
#define KICK_LEAST   261.0f           /* PWM the law must ask for */
#define KICK_PLAIN   730.0f           /* above this the law itself moves the wheel */
static const float KICK_SHARE[KICK_TICKS + 1] = {0.0f, 1.0f / 0.2917f, 1.0f / 0.4983f, 1.0f / 0.6446f}; /* 1 / (1 - (1 - DRIVE_LAG)^k) */
static const float KICK_LEFT[KICK_TICKS + 1] = {0.0f, 0.7083f, 0.5017f, 0.3554f};                      /* (1 - DRIVE_LAG)^k */

/* A reaction wheel's last three ticks: asked for and commanded, newest first; and by how much more it has to be commanded. */
typedef struct { float acc[3], u[3], speed, lacked, worth, more; } answer_t;

static struct {
    float roll_past[5], pitch_past[3];
    float wheel_a, wheel_b;        /* speed still to come from commands under way, units */
    answer_t a, b;
    float swing;                   /* deg/s: how fast the body rocked sideways lately, the mean size */
    float trim;                    /* deg: where the body really balances, seen from the roll target */
    float last_rate, last_opposed;
    float pitch_trim;              /* deg: the same front to back */
    float last_pitch_rate, last_drive;
    float stood;                   /* s the trim has been learning */
    int   stall_a, stall_b;        /* ticks without an answer; negative: pushed backward */
    float asked_a, asked_b;        /* change of speed asked for since the last encoder count, units */
    float probe;                   /* deg */
    float soft;                    /* units/s2 the soft start adds: what these motors need more than the model's */
    float torque;                  /* motor torque the drive command has built up, PWM */
    float gap;                     /* counts: where the motor is in the belt's slack; + half of it = tight for a push forward */
    float wheel;                   /* counts per tick: the wheel's own speed, behind the belt */
    float position;                /* counts from where the wheel should be */
    float speed;                   /* wanted, after the ramp */
    float fly_a, fly_b, drive;     /* last commands */
    float kick;                    /* learned size as a share of its gain; kept between runs */
    float kick_dir;
    int   kick_tick;
    float kick_peak;
    float torque_now;              /* motor torque all commands so far add up to, PWM */
    float drive_short, opposed_short; /* what the last command lacked of what was asked: not 0 = held back by a limit (CT-8) */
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

/* CT-8: what adds up waits while the command is held back, unless it takes the command away from the limit.
   `pushes`: which way the command goes when the sum grows by `more`. */
static float unwound(float more, float pushes, float held_back)
{
    return more * pushes * held_back > 0.0f ? 0.0f : more;
}

static void start_from_zero(void) /* CT-8; only what was learned about the friction stays */
{
    float kick = c.kick;
    memset(&c, 0, sizeof c);
    c.kick = kick;
    c.a.more = c.b.more = 1.0f;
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
        const float more = 0.01f * (float)v->gain[3] * (DT * (lean - c.trim) - gained / FALL);
        c.trim = clampf(c.trim + unwound(more, 1.0f, c.opposed_short), TRIM_MAX); /* a larger trim asks for more A - B */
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

/*
 * What the encoder shows is what was asked for three ticks ago, if the motor is as strong as the model's. A warm one, or one on a
 * low battery, gives less of everything: less push, but also less against friction and its own back voltage, and then the wheel
 * stays behind all the time. So its commands are multiplied by what it lacked lately.
 * That must not feed itself (S9): too much of it makes the body rock sideways, and a wheel that is driven to and fro while it
 * spins seems to lack even more, and so on until SF-3 stops the run. So while the body rocks, nothing is learned; nor during a
 * turn, whose short bursts and the slow braking after them would change the help from burst to burst.
 */
static void learn_strength(answer_t *w, const wheel_t *m, float speed)
{
    const float gained = speed - w->speed, u = w->u[2], push = u * speed > 0.0f ? m->push : m->brake;
    const bool spinning = fabsf(speed) > STRENGTH_SPEED && speed * w->speed > 0.0f;
    w->speed = speed;
    if (control_turning() || c.swing > STRENGTH_SWING || !spinning || fabsf(u) >= (float)FLY_CMD_MAX) { return; }
    /* Both smoothed first: command and answer jump from tick to tick, and the answer is spread over some ticks. Tick by tick,
       a jumping command would always seem to be answered too weakly. */
    w->lacked += STRENGTH_SMOOTH * (w->acc[2] - 200.0f * gained - w->lacked);
    w->worth += STRENGTH_SMOOTH * (push * u - w->worth); /* units/s2 all of the command is worth */
    w->more += STRENGTH_LEARN * DT * w->lacked * w->worth / (w->worth * w->worth + 10000.0f);
    if (w->more > STRENGTH_MOST) { w->more = STRENGTH_MOST; } /* a number that is none passes: SF-22 is to see it */
    if (w->more < STRENGTH_LEAST) { w->more = STRENGTH_LEAST; }
}

/* Only a motor that is clearly weaker than the model's gets more: a healthy robot drives as the model says. */
static float helped(float more)
{
    return more > 1.0f + STRENGTH_SURE ? more - STRENGTH_SURE : 1.0f;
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
 * limit, and that is what SF-4 looks for. While the body stands calmly, little is
 * asked at a time, so what was asked is also added up.
 */
static float past_stall(int *ticks, float *asked, float u, float acc, int16_t counts)
{
    if (counts != 0) { *ticks = 0; *asked = 0.0f; return u; }
    int n = *ticks < 0 ? -*ticks : *ticks;
    if (n < STALL_TICKS) {
        if (fabsf(acc) > STALL_ACC) { (*ticks)++; }
        *asked += DT * acc;
        if (fabsf(*asked) > STALL_SPEED) {
            *ticks = *asked > 0.0f ? STALL_TICKS : -STALL_TICKS;
            return u;
        }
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
    c.swing += 0.02f * (fabsf(in->att->roll_rate) - c.swing);
    learn_strength(&c.a, &WHEEL_A, 0.05f * (float)in->enc_fly_a);
    learn_strength(&c.b, &WHEEL_B, 0.05f * (float)in->enc_fly_b);
    float a = helped(c.a.more) * wheel_command(&WHEEL_A, 0.05f * (float)in->enc_fly_a + DT * (c.a.acc[0] + c.a.acc[1]), acc_a);
    float b = helped(c.b.more) * wheel_command(&WHEEL_B, 0.05f * (float)in->enc_fly_b + DT * (c.b.acc[0] + c.b.acc[1]), acc_b);
    remember(c.a.acc, 3, acc_a);
    remember(c.b.acc, 3, acc_b);
    if (!in->sup->opposed_bounded) {
        a = past_stall(&c.stall_a, &c.asked_a, a, acc_a, in->enc_fly_a);
        b = past_stall(&c.stall_b, &c.asked_b, b, acc_b, in->enc_fly_b);
    }
    c.fly_a = clampf(towards(c.fly_a, a, FLY_STEP), limit);
    c.fly_b = clampf(towards(c.fly_b, b, FLY_STEP), limit);
    /* Only the limit itself counts here, not the 800 per tick: that passes within a few ticks. */
    c.opposed_short = (fabsf(a) > limit && fabsf(c.fly_a) >= limit ? a - c.fly_a : 0.0f) - (fabsf(b) > limit && fabsf(c.fly_b) >= limit ? b - c.fly_b : 0.0f);
    remember(c.a.u, 3, c.fly_a);
    remember(c.b.u, 3, c.fly_b);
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

/*
 * The encoder sits on the motor, in front of a belt with slack: while the gap is open the motor turns and the wheel does
 * not. This follows the motor through the gap, so that the law knows the wheel's own speed and whether a push would reach it.
 */
static void follow_belt(float motor, float slack)
{
    const float half = 0.5f * slack;
    c.wheel *= WHEEL_COASTS;
    c.gap += motor - c.wheel;
    const float over = c.gap > half ? c.gap - half : c.gap < -half ? c.gap + half : 0.0f;
    c.wheel += over; /* tight: the rest goes to the wheel */
    c.gap -= over;
}

/* The command that closes the gap: up to a small speed, with bounded force. */
static float take_up(float u, float motor)
{
    const float dir = u > 0.0f ? 1.0f : -1.0f;
    const float speed = TAKE_UP_SPEED + TAKE_UP_MORE * 0.001f * fabsf(u);
    const float push = TAKE_UP_START + TAKE_UP_GAIN * (speed - dir * motor);
    return dir * fminf(TAKE_UP_MOST, fmaxf(0.0f, push));
}

/*
 * The law pushes harder the faster the wheel already turns: it has to, to catch a lean. But with the command at its limit that
 * feeds on itself and the wheel runs away. So beyond SPEED_EASE a faster wheel counts for less.
 */
static float eased(float speed)
{
    const float small = clampf(speed, SPEED_EASE);
    return small + SPEED_REST * (speed - small);
}

static void balance_front_to_back(const control_in_t *in, const view_t *v, control_out_t *out)
{
    const float limit = (float)DRIVE_CMD_MAX * 0.001f * (float)in->sup->authority_permille;
    const bool moving = c.speed != 0.0f;
    const float slack = 0.1f * (float)v->belt[BELT_SLACK], step = (float)v->belt[BELT_STEP];
    follow_belt(v->drive, slack);
    const float goal = v->running ? (float)v->joy.drive_target : 0.0f;
    c.speed = towards(c.speed, goal, fabsf(goal) > fabsf(c.speed) ? SPEED_RAMP : SPEED_BRAKE);
    if (moving && c.speed == 0.0f) { c.position = 0.0f; } /* stand where it is now */
    c.position = clampf(c.position + unwound(c.wheel - c.speed, 1.0f, c.drive_short), c.speed != 0.0f ? POSITION_DRIVING : POSITION_STANDING);

    if (v->running && c.speed == 0.0f) { /* as sideways */
        const float gained = v->att->pitch_rate - c.last_pitch_rate - PITCH_REACTION * (c.wheel - c.last_drive);
        const float off = v->att->pitch_deg - zero_pitch_target() - c.pitch_trim - LEAN_PER_SPEED * c.wheel;
        const float learn = fmaxf(PITCH_TRIM_RATE, 1.0f / (c.stood + 0.2f));
        c.stood += DT;
        c.pitch_trim = clampf(c.pitch_trim + unwound(learn * (DT * off - gained / PITCH_FALL), -1.0f, c.drive_short), PITCH_TRIM_MAX);
    }
    /* The gyro tells late what the wheel has done to the body; the encoder tells at once. So lean and rate are carried
       SENSOR_LATE ticks on, with what the wheel did meanwhile. */
    const float standing_lean = v->att->pitch_deg - zero_pitch_target() - c.pitch_trim - LEAN_PER_SPEED * c.speed;
    const float rate = v->att->pitch_rate + SENSOR_LATE * (PITCH_FALL * DT * standing_lean + PITCH_REACTION * (c.wheel - c.last_drive));
    const float lean = standing_lean + SENSOR_LATE * DT * v->att->pitch_rate;
    c.last_pitch_rate = v->att->pitch_rate;
    c.last_drive = c.wheel;

    /* Standing, every reference is zero. Driving, the lean and the command that go with the speed. */
    const float steady = c.speed / DRIVE_SPEED_PER_PWM;
    float u = (float)v->gain[5] * lean + 0.1f * (float)v->gain[6] * rate + (float)v->gain[7] * eased(c.wheel - c.speed)
              + 0.001f * (float)v->gain[8] * c.position - PITCH_TORQUE * c.torque - PITCH_PAST_1 * c.pitch_past[0] - PITCH_PAST_2 * c.pitch_past[1];
    float asked;
    u = clampf(u, (float)DRIVE_CMD_MAX);
    c.torque += DRIVE_LAG * (c.pitch_past[2] - c.torque);
    const float push = u + steady, dir = push > 0.0f ? 1.0f : -1.0f, loose = 0.5f * slack - dir * c.gap;
    if (loose > BELT_TIGHT && fabsf(push) > TAKE_UP_LEAST) {
        asked = 0.0f; /* nothing of this reaches the body */
        c.kick_tick = 0;
        u = take_up(push, v->drive);
    } else {
        asked = u;
        u = past_friction(push + DRIVE_FRICTION * clampf(push / FRICTION_SOFT, 1.0f), v->drive, (float)v->gain[9]);
    }
    c.drive = clampf(towards(c.drive, u, step), limit);
    const bool own = asked != 0.0f && c.kick_tick == 0; /* the law's own push, not a kick or the belt's take-up */
    const float lacks = own ? u - c.drive : 0.0f;
    c.drive_short = fabsf(u) > limit && fabsf(c.drive) >= limit ? u - c.drive : 0.0f; /* the limit itself, as sideways */
    /* The prediction counts on what the motor gets, not on what was asked for. A kick is no push of the law's: it stays as asked. */
    remember(c.pitch_past, 3, asked - lacks);
    c.torque_now += DRIVE_LAG * (c.drive - c.torque_now);
    out->drive = -fw_round(c.drive); /* HW-5: positive = backward */
}

/* SF-22: every number that lasts, and what came in. A comparison with a number that is none is false, so a limit may hide it. */
static bool all_finite(const attitude_t *a, float common_acc)
{
    const float all[] = {a->roll_deg, a->pitch_deg, a->heading_deg, a->roll_rate, a->pitch_rate, a->turn_rate, common_acc,
                         zero_roll_target(), c.roll_past[0], c.roll_past[4], c.pitch_past[0], c.pitch_past[2], c.a.acc[0], c.a.acc[2],
                         c.b.acc[0], c.b.acc[2], c.a.more, c.b.more, c.swing,
                         c.a.lacked, c.a.worth, c.b.lacked, c.b.worth, c.trim, c.last_rate, c.pitch_trim, c.last_pitch_rate, c.last_drive, c.soft, c.torque,
                         c.gap, c.wheel, c.position, c.speed, c.fly_a, c.fly_b, c.drive, c.kick, c.torque_now};
    for (size_t i = 0; i < sizeof all / sizeof all[0]; i++) {
        if (!fw_finite(all[i])) { return false; }
    }
    return true;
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
    v.belt = set->belt;
    float common_acc = 0.0f;

    memset(out, 0, sizeof *out);
    n_events = 0;
    if (v.run_started || !in->sup->motors_on) { start_from_zero(); }
    if (!in->sup->motors_on) {
        turn_abort(&v);
        zero_abort();
        zero_step(&v, false);
    } else {
        common_acc = turn_step(&v);
        zero_step(&v, v.running && v.joy.released && c.speed == 0.0f && !control_turning());
        if (in->sup->opposed_bounded) { common_acc -= SOFT_COMMON * v.common; }
        float opposed_acc = balance_sideways(&v, in->sup->opposed_bounded);
        drive_wheels_apart_and_together(in, opposed_acc, clampf(common_acc, COMMON_ACC_MAX), out);
        balance_front_to_back(in, &v, out);
    }
    if (!all_finite(in->att, common_acc)) {
        control_init();
        memset(out, 0, sizeof *out);
        out->not_finite = true;
    }
    out->flags = (uint16_t)(zero_flags() | (control_turning() ? FLAG_TURNING : 0u));
    control_balance_point(&out->balance_roll_cd, &out->balance_pitch_cd);
    out->n_events = n_events;
    memcpy(out->events, events, sizeof events);
}
