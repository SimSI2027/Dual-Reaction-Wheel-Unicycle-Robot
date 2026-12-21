/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Heading and turns. CT-11, CT-12.
 *
 * The floor holds the body until it is pushed hard, so a turn is a row of
 * bursts: both reaction wheels speed up together, the body turns, the floor
 * stops it again; then the wheels slow down gently while the floor holds the
 * body. The heading is held by the floor alone; a burst puts it right when
 * something has turned the body. Steering all the time would not work: what the
 * floor takes while the body creeps round winds the wheels up in a few seconds.
 */
#include "control_parts.h"

#include <string.h>

#define YAW_PER_ACC     2.07f   /* deg/s2 per unit/s2 of A + B (negative: the body turns against the wheels), data pack: kz */
#define FLOOR_STATIC    60.5f   /* deg/s2, data pack: cz */
#define FLOOR_VISCOUS   4.45f   /* 1/s, data pack: dz */

#define FLOOR_AHEAD     1.6f    /* floors differ: a little more than the model's, the feedback sees to the rest */

/* S17: the body follows a heading that runs ahead at the burst's rate (CT-12). A floor that holds more than FLOOR_AHEAD slows it to 42 deg/s
   of 45, and a slow burst is a dear one: the floor brakes as long as it lasts. Not in the first swing, which is fast enough by itself. */
#define CATCH_UP        40.0f   /* 1/s: deg/s more per degree it is behind */
#define CATCH_MOST      6.0f    /* deg/s more, or less, at most */
#define CATCH_FROM      10      /* ticks into the burst */

#define BURST_COMMON    100.0f  /* change of A + B in a burst: 50 each (CT-12; 2.0.1, CD-22: was 75, and on a floor that holds twice as much that bought 12 of the 15 deg) */
#define BURST_TICKS     200     /* 1 s: longer than any burst that works */
#define STOPPED_RATE    1.0f    /* deg/s */
#define SLIPS_RATE      2.5f    /* deg/s: the floor lets go while the wheels are let down. The warm gyro alone may read 1.5 (S10: at 1.0 the wheels kept their speed for good) */
#define SLIPS_TURNING   5.0f    /* ... in a turn by angle: the body turns to and fro by 5 to 9 deg/s RMS (S23), and at 2.5 half of the let-down was lost to that.
                                   The heading hold keeps the 2.5: with more, a body jerked round again and again lost 20 deg (M20) */
#define TURN_LETDOWN    1.8f    /* 2.0.2 (Q41, the owner's approval of 2026-12-21): between the bursts of a turn by angle the wheels are let down 1.8 times as fast as
                                   gain 12 says, 18 units/s of 10. Most of a turn's time was this wait: a full turn on a floor that holds twice as much took 122 s, now 76 */
#define TURN_FROM_HELD  3.0f    /* deg: a turn by angle starts from the heading that was held, if the body is this near it. Four quarter turns are then a full one:
                                   from where the body just was, the 1 to 2 deg each one was short of added up to 7 */
#define COAST_TICKS     100     /* it has stopped by then, or something else is wrong */
#define BLEED_TICKS     600     /* 3 s (CT-12) */
#define SURELY_HELD     40      /* ticks into the pause */
#define BLEED_DONE      10.0f   /* |A + B|: 5 each */
#define REACHED_DEG     0.6f    /* turn by angle, inside the 2 of CT-12 (2.0.2: was 1.0, which left M9 1.5 of the 2 deg) */
#define HOLD_IN_VAIN    0.3f    /* a burst of the hold that turns the body by less than this share of what it was to: hands or the floor keep it, let it be */
#define HOLD_DRIVING    2.5f    /* driving, the heading may be off by this much more: the wheel rolls along a slight arc */
#define WHEEL_ROOM      70.0f   /* a burst ends when one wheel gets here: the rest up to 80, where control.c begins to hold a wheel back, is for the balance (2.0.1; was 54 of 58) */
#define OPPOSED_READY   (24.0f + FW_APART)   /* |A - B| a burst may start from: 12 each more than they idle at */
#define READY_TICKS     400     /* ... but it waits no longer than 2 s for that */
#define COMMON_READY    (28.0f + FW_IDLE)   /* |A + B| a burst may start from if it makes it larger (CT-12). S17, was 34: WHEEL_ROOM then cut most bursts short */
#define LAST_BURST      10.0f   /* deg: the last burst of a turn by angle, if it is shorter than this, changes the wheels' speed less ... */
#define LAST_SPARE      4.0f    /* ... by at least this much for each degree, and may start from so much more. WHEEL_ROOM still ends it */
#define COAST_MOST      0.2f    /* s: the most that is learned. F3 tried 0.5: two rare robots on a slippery floor then lost 21 and 30 deg in five minutes (rare_robots.py) */
#define SMALL_RATE      12.0f   /* deg/s: a burst shorter than a full one is this fast ... */
#define SMALL_MORE      3.0f    /* ... and so much faster for every degree */
#define TRACK           6.0f    /* 1/s: the wheels' common speed follows its plan ... */
#define TRACK_TURN      4.0f    /* ... and so between the bursts of a turn by angle (2.0.2; 2.0.1 had 2, which left the wheels fast for longer: S23). With 6 there, what it added to the let-down was more than the floor
                                   holds: the body crept back 0.2 to 0.3 deg after every burst, the gyro's bias was learned from that, and a full turn ended
                                   1 to 2.4 deg short. The heading hold needs the 6: with less it lost 35 to 75 deg in M20 */
#ifndef FW_IDLE
#define FW_IDLE         0.0f    /* A + B the wheels are let down to. F3 tried 20 (10 each, the same way round), so that no wheel stands still: the body rocked
                                   less, but every push then speeds A + B up, and on a slippery floor the heading crept by 24 deg in a minute. The wheels idle
                                   apart instead (control.c, FW_APART), which turns nothing. */
#endif

/* PLAN-F1 task 12 (question Q41): between the bursts of a turn the let-down may follow the floor, up to this many units a second. Proven in simulation
   only (M21). 0: it is not even compiled, and CT-11's 10 holds. A build for the robot may not ask for more: its floor is not known before test U6. */
#ifndef FW_LETDOWN_MOST
#define FW_LETDOWN_MOST 0
#endif
#if defined(FW_ROBOT_BUILD) && FW_LETDOWN_MOST != 0
#error "the let-down that follows the floor is not for the robot yet (QUESTIONS.md, Q41)"
#endif
#define LETDOWN_GROWS   20.0f   /* units/s more for every second the body stands */
#define LETDOWN_STANDS  1.0f    /* deg/s: below, it stands. A warm gyro reads more: then the built-in rate stays */
#define LETDOWN_SLIP    2.0f    /* deg/s: the first slip, before SLIPS_RATE stops the let-down */
#define LETDOWN_SHARE   0.8f    /* of what slipped it goes no further ... */
#define LETDOWN_FORGET  0.5f    /* ... but tries this many units/s more every second */

enum { HOLDING, BURST, COASTING, BLEEDING };
enum { REACHED, CANCELLED, TIMED_OUT, FAULT };

static struct {
    int   phase, ticks;
    bool  by_angle, by_key;     /* what asked for the turn */
    bool  for_hold;             /* the burst puts the heading right; nobody asked for a turn */
    bool  ask, ask_end;
    float ask_deg;
    float target;               /* heading to hold, or to reach */
    float begun;                /* heading at the start of the turn */
    float burst_from, burst_common, burst_rate, burst_angle, dir;
    float burst_most;           /* deg: the furthest the body was from where the burst began, either way, until it stood again */
    float coast;                /* s: way after a burst per deg/s at its end, learned */
    float end_rate, end_heading;
    float plan;                 /* common speed the wheels should have */
#if FW_LETDOWN_MOST
    float extra, extra_most;    /* units/s of let-down above the built-in, and how much of it this floor holds */
#endif
    int   time, limit, bursts;
} t;

void turn_init(void)
{
    memset(&t, 0, sizeof t);
    t.coast = 0.09f;
#if FW_LETDOWN_MOST
    t.extra_most = (float)FW_LETDOWN_MOST;
#endif
}

bool control_turning(void) { return t.by_angle || t.by_key || t.ask; }

bool turn_firm(void) { return t.phase == BURST; }
bool turn_lets_down(void) { return t.phase == COASTING || t.phase == BLEEDING; }

bool control_turn_by(int16_t tenths)
{
    if (control_turning()) { return false; }
    t.ask = true;
    t.ask_deg = 0.1f * (float)tenths;
    return true;
}

bool control_turn_end(void)
{
    t.ask_end = t.by_angle || t.ask;
    return t.ask_end;
}

static void turn_over(const view_t *v, int outcome)
{
    if (t.by_angle) {
        control_event(EVENT_TURN_ENDED, 10.0f * (v->att->heading_deg - t.begun), (float)outcome, (float)t.bursts);
    }
    t.by_angle = t.by_key = t.ask = t.ask_end = false;
}

void turn_abort(const view_t *v)
{
    turn_over(v, FAULT);
    float coast = t.coast;
    turn_init();
    t.coast = coast;
}

static void enter(int phase)
{
    t.phase = phase;
    t.ticks = 0;
}

static void begin_burst(const view_t *v, float dir, float angle, float rate)
{
    t.dir = dir;
    t.burst_from = v->att->heading_deg;
    t.burst_common = v->common;
    t.burst_angle = angle;
    t.burst_rate = rate;
    t.burst_most = 0.0f;
    t.bursts++;
    enter(BURST);
}

/* The change of A + B that turns the body at `rate`: what the floor takes, and the rest for getting there. */
static float acc_for_rate(float rate, float now, float stiffness)
{
    float floor = (rate > 0.0f ? FLOOR_STATIC : rate < 0.0f ? -FLOOR_STATIC : 0.0f) + FLOOR_VISCOUS * rate;
    return -(FLOOR_AHEAD * floor + stiffness * (rate - now)) / YAW_PER_ACC;
}

#if FW_LETDOWN_MOST
/* How much faster than the built-in rate. It creeps up while the body stands; at the first slip it is 0 again, and then stays below what slipped.
   Only while another burst waits for it: after the last one, and when nobody turns, there is no hurry. */
static float letdown_extra(const view_t *v, float body)
{
    const float most = (float)FW_LETDOWN_MOST - (float)v->gain[12];
    const bool waits = t.by_key || (t.by_angle && fabsf(t.target - v->att->heading_deg) > REACHED_DEG);
    if (!waits || most <= 0.0f || v->joy.drive_target != 0 || t.phase != BLEEDING) { return 0.0f; } /* a rolling wheel holds less */
    if (body > LETDOWN_SLIP) {
        if (t.extra > 0.0f) { t.extra_most = LETDOWN_SHARE * t.extra; }
        t.extra = 0.0f;
    } else if (fabsf(v->att->turn_rate) < LETDOWN_STANDS) {
        t.extra_most = fminf(most, t.extra_most + LETDOWN_FORGET * DT);
        t.extra = fminf(t.extra_most, t.extra + LETDOWN_GROWS * DT);
    }
    return t.extra;
}
#endif

/* Where the wheels' common speed is let down to: the idle speed, the way they turn now. */
static float idle(void) { return t.plan < 0.0f ? -FW_IDLE : FW_IDLE; }

/* Slow the wheels down together, gently enough for the floor to hold the body. */
static float bleed(const view_t *v)
{
    if (!(v->features & 4u)) { return 0.0f; }
    float step = 2.0f * (float)v->gain[12] * (t.by_angle ? TURN_LETDOWN : 1.0f) * DT;
    float body = v->att->turn_rate * (v->common > 0.0f ? 1.0f : -1.0f);
#if FW_LETDOWN_MOST
    step += 2.0f * letdown_extra(v, body) * DT;
#endif
    if (body > (t.by_angle ? SLIPS_TURNING : SLIPS_RATE)) { step = 0.0f; } /* the body starts to slip back */
    float before = t.plan;
    t.plan = towards(t.plan, idle(), step);
    return (t.plan - before) / DT;
}

static void requests(const view_t *v)
{
    if (t.ask) {
        t.ask = false;
        t.by_angle = true;
        t.begun = v->att->heading_deg;
        t.target = (fabsf(t.target - t.begun) < TURN_FROM_HELD ? t.target : t.begun) + t.ask_deg;
        t.bursts = 0;
        t.time = 0;
        t.limit = (int)(200.0f * (10.0f + 0.4f * fabsf(t.ask_deg))); /* 2.0.1: was 0.3 s a degree, and a full turn on a floor that holds twice as much takes 0.35 */
        control_event(EVENT_TURN_BEGUN, 10.0f * t.target, 10.0f * t.begun, 0.5f * v->common);
    }
    if (t.by_angle) {
        int outcome = -1;
        if (t.ask_end || !v->joy.released) { outcome = CANCELLED; }
        else if (++t.time > t.limit) { outcome = TIMED_OUT; }
        if (outcome >= 0) {
            turn_over(v, outcome);
            if (t.phase == BURST) { enter(COASTING); }
            else { t.target = v->att->heading_deg; }
        }
    }
    t.ask_end = false;
    if (v->joy.turn != 0) {
        t.by_key = true;
    } else if (t.by_key) {
        t.by_key = false;
        if (t.phase == BURST) { enter(COASTING); }
    }
    if (t.by_angle || t.by_key) { t.for_hold = false; }
}

float turn_step(const view_t *v)
{
    const float heading = v->att->heading_deg, rate = v->att->turn_rate;
    float acc = 0.0f;
    if (v->run_started) {
        turn_abort(v);
        t.target = heading;
        t.plan = v->common;
    }
    if (!v->running) { t.target = heading; t.plan = v->common; return 0.0f; }
    requests(v);
    t.ticks++;

    const float left = t.target - heading;
    const float dir = t.by_key ? (float)v->joy.turn : left > 0.0f ? 1.0f : -1.0f;
    const float spare = t.by_angle ? LAST_SPARE * fmaxf(0.0f, LAST_BURST - fabsf(left)) : 0.0f;
    const bool room = -dir * v->common < COMMON_READY + spare; /* a turn to the left speeds both wheels up to the right */
    if (t.phase == BLEEDING && ((t.ticks > BLEED_TICKS && room) || fabsf(v->common - idle()) < BLEED_DONE || !(v->features & 4u))) { enter(HOLDING); }
    if (t.phase == HOLDING) {
        const float off = 0.1f * (float)v->gain[11] * (v->joy.drive_target != 0 ? HOLD_DRIVING : 1.0f);
        const float full = (float)v->gain[14], fast = (float)v->gain[13];
        if (t.by_key) {
            begin_burst(v, dir, full, fast);
        } else if (t.by_angle && fabsf(left) <= REACHED_DEG) {
            turn_over(v, REACHED);
        } else if (fabsf(v->opposed) > OPPOSED_READY && t.ticks < READY_TICKS) {
            /* the balance is busy: later */
        } else if (t.by_angle || ((v->features & 2u) && room && fabsf(left) > off && fabsf(rate) < STOPPED_RATE)) {
            begin_burst(v, dir, fminf(fabsf(left), full), fminf(fast, SMALL_RATE + SMALL_MORE * fabsf(left)));
            t.for_hold = !t.by_angle;
            if (t.for_hold) { t.target = heading + clampf(left, full); } /* turned further than one burst undoes: not all the way back */
        }
    }

    attitude_heading_held(v->joy.released && (t.phase == HOLDING || (t.phase == BLEEDING && t.ticks > SURELY_HELD)));

    if (t.phase == BURST || t.phase == COASTING) { t.burst_most = fmaxf(t.burst_most, fabsf(heading - t.burst_from)); }
    switch (t.phase) {
    case BURST: {
        const float turned = (heading - t.burst_from) * t.dir, forward = rate * t.dir;
        if (turned + t.coast * fmaxf(forward, 0.0f) >= t.burst_angle || fabsf(v->common - t.burst_common) >= BURST_COMMON
            || (0.5f * (fabsf(v->common) + fabsf(v->opposed)) > WHEEL_ROOM && v->common * t.dir < 0.0f) || t.ticks > BURST_TICKS) {
            t.end_rate = forward;
            t.end_heading = heading;
            enter(COASTING);
        } else {
            const float behind = t.burst_rate * DT * (float)t.ticks - turned;
            const float more = t.ticks > CATCH_FROM ? clampf(CATCH_UP * behind, CATCH_MOST) : 0.0f;
            acc = acc_for_rate(t.dir * (t.burst_rate + more), rate, (float)v->gain[10]);
        }
        t.plan = v->common;
        break;
    }
    case COASTING: /* the wheels may slow down already: it helps the floor a little */
        acc = bleed(v) + TRACK * (t.plan - v->common);
        if (fabsf(rate) < STOPPED_RATE || t.ticks > COAST_TICKS) {
            if (t.end_rate > 10.0f) {
                float seen = (heading - t.end_heading) * t.dir / t.end_rate;
                t.coast = fminf(COAST_MOST, fmaxf(0.02f, t.coast + 0.5f * (seen - t.coast)));
            }
            /* CT-11: after a turn, hold where the body really is. The hold's own bursts do not move what it holds (Q34): on a slippery floor
               each goes a little too far, and taking that for the new target let the errors add up, 190 deg in a minute once. */
            /* 2.0.1 (Q54): held is not thrown. A jerk that came with the burst took the body far from where the burst began; taken for hands,
               that jerk became the new target once in the campaign (M20: 19.8 deg). Held means it stayed all the while. The hold tries again. */
            const bool in_vain = t.burst_most < HOLD_IN_VAIN * t.burst_angle;
            if (!t.by_angle && (!t.for_hold || in_vain)) { t.target = heading; }
            enter(BLEEDING);
        }
        break;
    default:
        acc = bleed(v) + (t.by_angle && t.phase == BLEEDING ? TRACK_TURN : TRACK) * (t.plan - v->common);
        break;
    }
    return acc;
}
