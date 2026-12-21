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

/* 2.0.3 (S25, data pack results/turning.md): how the tyre really holds. It gives like a spring, 3 deg and more, before it lets go, and while the wheel rolls to and
   fro it lets go of what it holds within some 60 counts. So a short slow burst springs back, and while the wheels are let down after any burst the body goes
   back by some 8 deg for every 100 units of A + B, whether they are let down slowly or fast. (On a floor that holds more, faster than this costs more than it saves: M9.) Nothing below counts on the floor to hold the body still: bursts are
   long and fast, the wheels come down quickly, start each burst from the other side of standstill, and the last burst goes past the target by what
   the body came back the last times. A quarter turn to the right took 2.0.2 up to 46 s on the robot. */
#define BURST_COMMON    140.0f  /* change of A + B in a burst, at most: 70 each (2.0.2: 100) */
#define TURN_LETDOWN    4.0f    /* times gain 12: so fast the wheels are let down between the bursts of a turn by angle (2.0.2: 1.8) */
#define TURN_SLIPS      12.0f   /* deg/s: back that fast, and the let-down waits */
#define TURN_BEFORE     15.0f   /* A + B the wheels are let down to in a turn, on the side that leaves room for the next burst */
#define TURN_READY      0.0f    /* A + B a burst of a turn may start from, counted the way the burst takes it */
#define HOLD_LETDOWN    1.5f    /* the same three for the heading hold, whose bursts are smaller: standing, the wheels are to be slow, so they rest at none */
#define HOLD_SLIPS      5.0f
#define HOLD_READY      20.0f
#define HOLD_RATE       30.0f   /* deg/s of the hold's bursts (2.0.2: 12 to 20, and most of each sprang back) */
#define HOLD_OVER       1.0f    /* deg it goes past what it holds */
#define REACHED_DEG     1.0f    /* a turn by angle is over, by the gyro; CT-12 allows 2, by the truth ... */
#define REACHED_FAR     0.6f    /* ... and over this for a turn of more than REACHED_FAR_FROM: what the gyro's heading is off grows with the angle turned. After a
                                   full turn it was off by up to 1.5 deg, and 18 of 200 ended more than 2 deg off by the truth (S25); 0.6 for every turn cost the 15 deg
                                   burst its angle on a floor that grips more (M9) */
#define REACHED_FAR_FROM 135.0f
#define REACHED_LATER   2.0f    /* and that is enough once half its time is over (23 s of a quarter turn): near the target the smallest burst may throw the
                                   body past it again and again */
#define BACK_FIRST      6.0f    /* deg the last burst of a turn goes past the target, at first ... */
#define BACK_LEARN      0.6f    /* ... then learned from where the body came to stand, each way for itself: a steady twist makes them differ */
#define BACK_MOST       20.0f
#define LAST_LONGER     1.2f    /* the last burst may be so much longer than a full one, rather than leave a small one over */
/* Driving (2.0.3): rolling turns the body, forward to the right, by some 18 deg/s2 for each count a tick, and the tyre holds little against it. In a drive and just
   after it the reaction wheels steer all the time; it is over before they are fast. */
#define STEER_HEADING   10.0f   /* units/s2 of A + B for every degree off ... */
#define STEER_RATE      4.0f    /* ... every deg/s ... */
#define STEER_ROLLING   4.0f    /* ... and every count a tick the wheel rolls: over half of what would cancel it */
#define STEER_WHEEL     45.0f   /* a wheel faster than this is let down again ... */
#define STEER_BACK      8.0f    /* ... 1/s */
#define BURST_TICKS     200     /* 1 s: longer than any burst that works */
#define STOPPED_RATE    1.0f    /* deg/s */
#define TURN_FROM_HELD  3.0f    /* deg: a turn by angle starts from the heading that was held, if the body is this near it. Four quarter turns are then a full one:
                                   from where the body just was, the 1 to 2 deg each one was short of added up to 7 */
#define COAST_TICKS     100     /* it has stopped by then, or something else is wrong */
#define BLEED_TICKS     600     /* 3 s (CT-12) */
#define SURELY_HELD     40      /* ticks into the pause */
#define BLEED_DONE      10.0f   /* |A + B|: 5 each */
#define HOLD_IN_VAIN    0.3f    /* a burst of the hold that turns the body by less than this share of what it was to: hands or the floor keep it, let it be */
#define HOLD_DRIVING    2.5f    /* driving, the heading may be off by this much more: the wheel rolls along a slight arc */
#define WHEEL_ROOM      70.0f   /* a burst ends when one wheel gets here: the rest up to 80, where control.c begins to hold a wheel back, is for the balance (2.0.1; was 54 of 58) */
#define OPPOSED_READY   (24.0f + FW_APART)   /* |A - B| a burst may start from: 12 each more than they idle at */
#define READY_TICKS     400     /* ... but it waits no longer than 2 s for that */
#define LAST_BURST      10.0f   /* deg: the last burst of a turn by angle, if it is shorter than this, changes the wheels' speed less ... */
#define LAST_SPARE      4.0f    /* ... by at least this much for each degree, and may start from so much more. WHEEL_ROOM still ends it */
#define COAST_MOST      0.2f    /* s: the most that is learned. F3 tried 0.5: two rare robots on a slippery floor then lost 21 and 30 deg in five minutes (rare_robots.py) */
#define TRACK           6.0f    /* 1/s: the wheels' common speed follows its plan ... */
#define TRACK_TURN      4.0f    /* ... and so between the bursts of a turn by angle (2.0.2; 2.0.1 had 2, which left the wheels fast for longer: S23). With 6 there, what it added to the let-down was more than the floor
                                   holds: the body crept back 0.2 to 0.3 deg after every burst, the gyro's bias was learned from that, and a full turn ended
                                   1 to 2.4 deg short. The heading hold needs the 6: with less it lost 35 to 75 deg in M20 */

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
    float rest;                 /* A + B the wheels are let down to: not standstill, but the side the next burst starts from */
    float back[2];              /* deg the body comes back after the last burst of a turn to the right, to the left; learned */
    bool  last;                 /* the burst was to be a turn's last one */
    bool  steering;             /* a drive: the wheels steer all the time */
#if FW_LETDOWN_MOST
    float extra, extra_most;    /* units/s of let-down above the built-in, and how much of it this floor holds */
#endif
    int   time, limit, bursts;
} t;

void turn_init(void)
{
    memset(&t, 0, sizeof t);
    t.coast = 0.09f;
    t.back[0] = t.back[1] = BACK_FIRST;
#if FW_LETDOWN_MOST
    t.extra_most = (float)FW_LETDOWN_MOST;
#endif
}

bool control_turning(void) { return t.by_angle || t.by_key || t.ask; }

bool turn_firm(void) { return t.phase == BURST || t.steering; }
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
        t.rest = 0.0f;
        t.last = false;
        control_event(EVENT_TURN_ENDED, 10.0f * (v->att->heading_deg - t.begun), (float)outcome, (float)t.bursts);
    }
    t.by_angle = t.by_key = t.ask = t.ask_end = false;
}

void turn_abort(const view_t *v)
{
    turn_over(v, FAULT);
    float coast = t.coast, right = t.back[0], to_left = t.back[1];
    turn_init();
    t.coast = coast;
    t.back[0] = right;
    t.back[1] = to_left;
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

/* Slow the wheels down together, gently enough for the floor to hold the body. */
static float bleed(const view_t *v)
{
    if (!(v->features & 4u)) { return 0.0f; }
    float step = 2.0f * (float)v->gain[12] * (t.by_angle ? TURN_LETDOWN : HOLD_LETDOWN) * DT;
    float body = v->att->turn_rate * (v->common > 0.0f ? 1.0f : -1.0f);
#if FW_LETDOWN_MOST
    step += 2.0f * letdown_extra(v, body) * DT;
#endif
    if (body > (t.by_angle ? TURN_SLIPS : HOLD_SLIPS)) { step = 0.0f; } /* the body starts to slip back */
    float before = t.plan;
    t.plan = towards(t.plan, t.rest, step);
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
        t.rest = t.ask_deg > 0.0f ? TURN_BEFORE : -TURN_BEFORE;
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

    if (v->rolls && !t.by_angle && !t.by_key && (v->features & 2u)) {
        t.steering = true;
        t.for_hold = t.last = false;
        enter(HOLDING);
        attitude_heading_held(false);
        const float up = v->common > 0.0f ? 1.0f : -1.0f, fastest = 0.5f * (fabsf(v->common) + fabsf(v->opposed));
        const float want = STEER_HEADING * (heading - t.target) + STEER_RATE * rate - STEER_ROLLING * v->drive_calm;
        t.plan = v->common;
        return up * fminf(up * want, STEER_BACK * (STEER_WHEEL - fastest));
    }
    if (t.steering) {
        t.steering = false;
        if (!t.by_angle) { t.rest = 0.0f; }
        enter(BLEEDING);
    }
    const float left = t.target - heading, near = t.time > t.limit / 2 ? REACHED_LATER : fabsf(t.ask_deg) > REACHED_FAR_FROM ? REACHED_FAR : REACHED_DEG;
    const float dir = t.by_key ? (float)v->joy.turn : left > 0.0f ? 1.0f : -1.0f;
    const float spare = t.by_angle ? LAST_SPARE * fmaxf(0.0f, LAST_BURST - fabsf(left)) : 0.0f;
    const bool room = -dir * v->common < (t.by_angle || t.by_key ? TURN_READY : HOLD_READY) + spare; /* a turn to the left speeds both wheels up to the right */
    /* The side the next burst starts from. In a turn that went too far that is the other one: left where it was, a wheel whose friction took all of the
       gentle let-down stood at 16 for ever, and the turn ran out of time (S25: 7 of 768 turns in simulation). So nor is the wait without an end there. */
    if (t.phase != BURST && t.by_angle && fabsf(left) > near) { t.rest = TURN_BEFORE * dir; }
    if (t.phase == BLEEDING && ((t.ticks > BLEED_TICKS && (room || t.by_angle)) || fabsf(v->common - t.rest) < BLEED_DONE || !(v->features & 4u))) { enter(HOLDING); }
    if (t.phase == HOLDING) {
        if (t.last) { /* where did it come to stand? */
            float *back = &t.back[t.dir > 0.0f];
            *back = fminf(BACK_MOST, fmaxf(0.0f, *back + BACK_LEARN * left * t.dir));
            t.last = false;
        }
        const float off = 0.1f * (float)v->gain[11] * (v->joy.drive_target != 0 ? HOLD_DRIVING : 1.0f);
        const float full = (float)v->gain[14], fast = (float)v->gain[13];
        if (t.by_key) {
            begin_burst(v, dir, full, fast);
        } else if (t.by_angle && fabsf(left) <= near) {
            turn_over(v, REACHED);
        } else if (fabsf(v->opposed) > OPPOSED_READY && t.ticks < READY_TICKS) {
            /* the balance is busy: later */
        } else if (t.by_angle || ((v->features & 2u) && room && fabsf(left) > off && fabsf(rate) < STOPPED_RATE)) {
            if (t.by_angle) {
                const float past = fabsf(left) + fminf(t.back[dir > 0.0f], BACK_FIRST + fabsf(left)); /* a small correction does not bring much more with it */
                t.last = past <= LAST_LONGER * full;
                begin_burst(v, dir, t.last ? past : full, fast);
            } else {
                begin_burst(v, dir, fminf(fabsf(left) + HOLD_OVER, full), HOLD_RATE);
            }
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
