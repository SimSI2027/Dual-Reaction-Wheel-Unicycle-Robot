/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Heading and turns. CT-11, CT-12.
 *
 * The floor holds the body until it is pushed hard. A turn by angle (2.1.0) winds
 * both reaction wheels up slowly to the far side while the tyre holds, carries
 * the body round in one S-shaped sweep that takes the wheels through standstill
 * to the other side, and lets them down gently; what is left of the angle is
 * trimmed by a slow change of their common speed, which the body creeps after.
 * Standing, a small slow offset of that speed holds the heading; a burst puts it
 * right when something has turned the body far. A turn by key is a row of bursts.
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
   fro it lets go of what it holds within some 60 counts. So a short slow burst springs back, and while the wheels are let down the body goes back by some 8 deg for
   every 100 units of A + B, whether they are let down slowly or fast. */
#define BURST_COMMON    140.0f  /* change of A + B in a burst, at most: 70 each (2.0.2: 100) */
#define TURN_LETDOWN    4.0f    /* times gain 12: so fast the wheels are let down after a burst in a turn by angle ... */
#define TURN_SLIPS      12.0f   /* deg/s: ... and back that fast, the let-down waits */
#define TURN_BEFORE     15.0f   /* A + B they are let down to meanwhile, on the side the next sweep is wound up on */
#define TURN_READY      0.0f    /* A + B a burst of a turn by key may start from, counted the way the burst takes it */
#define HOLD_LETDOWN    1.5f    /* the same for the heading hold, whose bursts are smaller */
#define HOLD_SLIPS      5.0f
#define HOLD_READY      20.0f
#define HOLD_RATE       30.0f   /* deg/s of the hold's bursts (2.0.2: 12 to 20, and most of each sprang back) */
#define HOLD_OVER       1.0f    /* deg it goes past what it holds */
#define REACHED_DEG     1.0f    /* a turn by angle is over, by the gyro; CT-12 allows 2, by the truth ... */
#define REACHED_FAR     0.3f    /* ... and over this for a turn of more than REACHED_FAR_FROM: what the gyro's heading is off grows with the angle turned. After a
                                   full turn it was off by up to 1.5 deg, and 18 of 200 ended more than 2 deg off by the truth (S25). 2.1.0: 0.3, was 0.6: where the floor
                                   grips most a full turn takes 66 s now, not 42, and the gyro drifts longer; 6 of 200 were off by more than 2 deg, now 3 (2.0.4: 0) */
#define REACHED_FAR_FROM 135.0f
#define REACHED_LATER   2.0f
/* Driving (2.0.3): rolling turns the body, forward to the right, by some 18 deg/s2 for each count a tick, and the tyre holds little against it. In a drive and just
   after it the reaction wheels steer all the time. 2.1.0 (S30-LOG, C2): stiffer, how much rolling turns this robot is learned, and control.c rolls slower
   while a wheel nears STEER_WHEEL: until then the heading went as soon as the wheels got there. */
#define STEER_HEADING   40.0f   /* units/s2 of A + B for every degree off (2.0.3: 10) ... */
#define STEER_RATE      12.0f   /* ... every deg/s (4) ... */
#define STEER_ROLLING   6.0f    /* ... and every count a tick the wheel rolls, at first (4) ... */
#define STEER_ROLLING_MOST 11.0f
#define STEER_LEARN     1.0f    /* ... then learned */
#define STEER_WHEEL     62.0f   /* a wheel faster than this is let down again ... (2.1.1, Q63: as far as a turn winds them; with 45 a drive of 2 s had used them up
                                   after 1.6 s and swung by 8.6 deg in the middle, with 62 by 3.1) */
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
#define WHEEL_ROOM      76.0f   /* a burst ends when one wheel gets here: the rest up to 80, where control.c begins to hold a wheel back, and to 90, where SF-3 counts, is for
                                   the balance (2.0.1: 70, was 54 of 58; 2.1.1: 76, see SW_ROOM) */
#define OPPOSED_READY   (24.0f + FW_APART)   /* |A - B| a burst may start from: 12 each more than they idle at */
#define READY_TICKS     400     /* ... but it waits no longer than 2 s for that */
#define COAST_MOST      0.2f    /* s: the most that is learned. F3 tried 0.5: two rare robots on a slippery floor then lost 21 and 30 deg in five minutes (rare_robots.py) */
#define TRACK           6.0f    /* 1/s: the wheels' common speed follows its plan ... */
/* PLAN-F1 task 12 (question Q41): between the bursts of a turn the let-down may follow the floor, up to this many units a second. Proven in simulation
   only (M21). Since 2.1.0 only turns by key have such pauses. 0: it is not even compiled, and CT-11's 10 holds. A build for the robot may not ask for more: its floor is not known before test U6. */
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

/* ---- a turn by angle in one sweep (2.1.0; S30-LOG, C1) ----
   The tyre as the data pack has it (results/tyre.md, turning.md): what a unit/s2 of A + B gives, what the floor takes at most, how far the tyre twists before
   it lets go, over how many counts of rolling it forgets, and what it takes for each deg/s. */
#define KZ              2.6f    /* deg/s2 per unit/s2 */
#define TYRE_MOST       405.0f  /* deg/s2 */
#define TYRE_REACH      3.3f    /* deg */
#define TYRE_COUNTS     64.0f
#define TYRE_VISCOUS    2.2f    /* 1/s */
/* the plan */
#define SW_RATE         120.0f  /* deg/s: no sweep is planned slower. The floor takes its share for as long as it lasts, so a slow one cannot be paid for ... */
#define SW_RATEMOST     132.0f  /* ... nor faster: SF-8 takes a reading 150 deg/s from the last one for no sample, and a turning body that is gripped, or runs into something, may stop
                                   that fast. With 220 a quarter turn took 4.3 s for 4.7, and 4 of 1200 robots were stopped as if the sensor had failed (S30-LOG) */
#define SW_FASTEST      132.0f  /* deg/s asked for with the catching up */
#define SW_SOFT         84.0f   /* deg/s: turning law 2 (2.4.0) plans no sweep slower than this, and none faster than 96 ... */
#define SW_SOFTER       1.4f    /* ... and takes so many times as long to get up to speed and to stop */
#define SW_UP           0.24f   /* s to get up to speed ... */
#define SW_DOWN         0.28f   /* ... and to stop */
#define SW_SMALL        36.0f   /* deg: a sweep smaller than this takes less of both ... */
#define SW_PACE         0.6f    /* ... but at least this share */
#define SW_EASE         0.18f   /* s in which the push eases off when the body stands: the twisted tyre takes it back a little */
#define SW_WIND         160.0f  /* units/s2 of A + B at most: winding up ... */
#define SW_LET          160.0f  /* ... and letting down */
#define SW_HOLDS        0.75f   /* ... and of what this floor holds only this share: faster, and the body slides */
#define SW_WINDMOST     124.0f  /* A + B to either side: 62 each */
#define SW_APART        4.0f    /* A + B kept free next to what the balance needs apart */
#define SW_NEARLY       1.3f    /* one sweep that costs so much more than the wheels have is still better than two */
#define SW_ROUNDS       4       /* rounds of planning, one a tick */
#define SW_OVER         1.5f    /* deg planned short: a trim goes on in the same direction more smoothly than back */
/* following it */
#define SW_STIFF        40.0f   /* 1/s */
#define SW_FOLLOW       8.0f    /* 1/s */
#define SW_TRACK        12.0f   /* 1/s: the wheels' common speed follows its plan */
#define SW_ROOM         70.0f   /* a sweep stops in time for no wheel to pass this ... (2.1.0: 64. With 70, and 76 below, 79 of 96 quarter turns of the bench robots are one
                                   sweep and not 57, and of 7000 robots on half the grip and of 12,000 pushed while they turn no more are stopped: F5-LOG) */
#define SW_CEIL         76.0f   /* ... and near this (WHEEL_ROOM) a wheel pushes no harder: the tyre stops the body */
#define SW_CEILK        40.0f   /* 1/s */
#define SW_CEILMILD     8.0f    /* 1/s: the same when it is not sweeping */
#define SW_UNASKED      30.0f   /* deg/s: turning faster than this when no sweep turns it ... */
#define SW_BRAKE        20.0f   /* 1/s: ... is braked */
#define SW_UNASKEDREST  20.0f   /* deg/s: the same standing, up to the wheel speed of steering */
#define SW_BRAKES       1.7f    /* a floor that grips more than this stops the body itself: less time for it */
/* what is learned of the floor, and kept from turn to turn */
#define SW_PRIOR        12.0f   /* units of A + B: so much a sweep must have paid before it changes what is known of the grip */
#define SW_INERT        0.5f    /* getting up to speed, it is the body's inertia that costs */
#define SW_MARGIN       1.3f    /* the wheels' speed a stop costs, against what it should ... */
#define SW_MARGINLEAST  0.5f
#define SW_MARGINMOST   1.8f
#define SW_CREEP0       0.04f   /* deg the body creeps for each unit of A + B as the wheels are wound up or let down ... */
#define SW_CREEP1       0.0004f /* ... and for each count a second the drive wheel rolls to and fro meanwhile */
#define SW_CREEPLEAST   0.15f   /* times that */
#define SW_SURE         40.0f   /* units of A + B: so far a let-down goes before what it showed counts half */
/* winding up and letting down */
#define SW_SLIDES       18.0f   /* deg/s: back faster than this ... */
#define SW_EXPECTS      2.0f    /* ... and than so many times what it should creep, the body slides: gentler ... */
#define SW_GENTLER      4.0f    /* 1/s */
#define SW_GENTLEST     0.2f
#define SW_BOLDER       1.3f    /* ... and the next time a little less so */
#define SW_CALM         2.5f    /* counts a tick: the drive wheel rolls: the tyre holds less, slower ... */
#define SW_ROLLS        0.2f    /* ... down to this share */
#define SW_REST         36.0f   /* A + B the let-down may end at, if the body then stands where it is to */
#define SW_REAIM        40.0f   /* units/s2 */
#define SW_PASSED       1.0f    /* deg: come back so far past where it is to be, and still going: the let-down ends there */
#define SW_GIVES        80.0f   /* units/s2: wound up, the wheels make way like this when the balance needs them further apart */
/* the last degrees */
#define SW_NEAR         1.5f    /* deg off that need no sweep */
#define SW_NEARER       0.4f    /* deg off that need no trim */
#define SW_TRIM         40.0f   /* units/s2 of A + B */
#define SW_TRIMMOST     60.0f   /* A + B: 30 each ... */
#define SW_TRIMFROM     60.0f   /* ... and a trim that would need more is a sweep's work */
#define SW_NUDGE        8.0f    /* deg: on a floor on which nothing creeps a burst as the hold's puts so much right */
/* standing: what a turn left in the wheels goes slowly. (S30 tried to hold the heading with such an offset: it held no better, and the wheels never came to rest.) */
#define SW_YIELD        15.0f   /* units/s2: so fast it makes way for a burst. 300 robots on slippery floors, five minutes: off by 84 deg at the 95 % mark; with 30, 94; 2.0.4 108 */
#define SW_LEAK         0.25f   /* 1/s */

/* ---- 2.3.0: the variants (F7-LOG). 0 is the law above, unchanged ----
   1 "at once": no wind-up when the wheels can pay for the sweep from where they are, and no more of it than is missing: nothing goes the wrong way first.
   2 "rolling": as 1, and the drive wheel rolls on slowly while the body sweeps (a rolling tyre holds less: TYRE_COUNTS), then back to where it stood.
   3 "kept": as 1, but it ends where it is to stand, with its wheels as the sweep left them: nothing is let down, so nothing takes the body back. Their speed
      holds the heading (a trim, no bursts). The next move uses them: a turn back, or a drive that rolling winds the other way; one that needs them the
      other way lets them down first (readies). (F7: a let-down takes the body back 7 to 10 deg however slowly it is made, so 1 and 2 sweep beyond.)
   In a drive, from drive variant 1 on, a diagonal direction is a curve of the same kind instead of bursts. */
#define ROCK_SPEED      5.0f    /* counts a tick: the roll of variant 2 */
#define ROCK_FROM       3.0f    /* ... and so fast the wheel must roll before the sweep begins ... */
#define ROCK_WAITS      160     /* ... or so many ticks have passed */
#define ROCK_SAVES      0.8f    /* of a sweep's cost on a tyre that rolls like that (TYRE_COUNTS says 0.75 at 120 deg/s) */
#define GRIP_FLIGHT     0.55f   /* what the law learned of the floor on 2026-12-23 (0.42 to 0.59): the variants begin there, not at 1 */
#define CREEP_FLIGHT    0.35f
#define CURVE_COST      4.0f    /* 1/s: what a rolling tyre takes for each deg/s (TYRE_VISCOUS, and the twist it lets go of: 405 / 3.3 x 64 / 200 / counts a tick) */
static const float CURVE_RATE[DRIVE_VARIANTS] = {0.0f, 20.0f, 30.0f, 30.0f}; /* deg/s of a curve in a drive */
#define CURVE_GAINS     60.0f   /* deg/s2 */
#define CURVE_ROOM      8.0f    /* units below STEER_WHEEL from which a curve turns no further */
#define LET_GO          8.0f    /* deg: the run that keeps its speed (drive variant 3) lets the heading go beyond this once its wheels are used up, and says so */
#define LET_DOWN        12.0f   /* units/s2: ... and lets its wheels down no faster than this while they are below LET_MOST: letting them down turns the body too */
#define LET_MOST        78.0f
#define KEEP_MOST       116.0f  /* A + B a turn that keeps its wheels may leave in them: 58 each */
#define KEEP_TRIMS      50.0f   /* A + B: so much of them a trim may use for the last degrees */
#define KEEP_GIVES      4.0f    /* deg off at which the heading hold takes over, with its bursts, and lets them down */
#define READY_FROM      40.0f   /* a wheel this fast, the way a drive will speed it up further: the drive lets them down first ... */
#define READY_TICKS_MOST 600    /* ... for 3 s at most */
#define LET_MORE        6.0f    /* 1/s: ... but faster for every unit they are more than LET_OVER above what it winds them to: a robot whose motors are stronger
                                   than the model's speeds them up by 40 units/s2 while this law believes it lets them down by 12 (F7) */
#define LET_OVER        4.0f
#define FULL_ROOM       6.0f    /* units below the most a drive winds its wheels from which they are held there firmly (turn_full) */
#define LET_WHEEL       50.0f   /* ... and winds them no further than this: a wheel near 80 has no push left that way, the balance sideways then brakes the other
                                   one alone, and that turns the body: it spun round at 0.3 m/s (F7, 3 of 96 simulated flights) */
#define SPENT_BRAKES    10.0f   /* counts a tick per s: how a drive stops (control.c's DR_DOWN) */
#define SPENT_ROOM      4.0f    /* units a wheel keeps below STEER_WHEEL after that stop */
#define PRE_SECONDS     4.0f    /* a run (variants 2 and 3) keeps its wheels wound, standing, by what so many seconds of it take: they then last twice as long */
#define PRE_SPEED       23.0f
#define PRE_MOST        100.0f  /* A + B */
#define STEER_EITHER    11.0f   /* from drive variant 1 on rolling may turn the body either way (2.2.0: only to the right) */
#define STEER_LEARNS     0.15f   /* ... learned a good deal slower than the walk does (STEER_LEARN): at speed every sway of the heading would be taken for it */
#define STEER_LEARN_FROM 4.0f   /* counts a tick */
#define STEER_FLIGHT    -2.0f   /* ... and it begins with what the robot's runs of 2026-12-23 show: A + B rose by about 150 for each metre forward (F7-LOG) */

enum { HOLDING, BURST, COASTING, BLEEDING, PLANNING, WINDING, SWEEPING, EASING, LETTING, TRIMMING };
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
    float rest;                 /* A + B the wheels are let down to, or stay at */
    bool  steering;             /* a drive: the wheels steer all the time */
    float strayed;              /* deg the heading is off meanwhile */
#if FW_LETDOWN_MOST
    float extra, extra_most;    /* units/s of let-down above the built-in, and how much of it this floor holds */
#endif
    int   time, limit, bursts;
    float patch;                /* deg the tyre is twisted, as the data pack's model has it */
    /* the wheels' common speed on its way, S-shaped */
    float from, to, seconds, way; /* way: 0 to 1 */
    /* the sweep */
    float sweep, top, up, cruise, down; /* deg, deg/s, s */
    int   tries;                /* planning: one round a tick, all of them in one took 2.3 ms of the 2.0 a control step may take */
    float half;                 /* A + B it is to be wound up to, or to end with */
    float gone, stop_rate;      /* deg the plan has turned; its rate when it began to stop */
    int   stopping;             /* the tick it began to, 0: not yet */
    bool  early, more;          /* stopped for the wheels' sake; planned as one of several */
    float still;                /* units a wheel was to gain in the stop */
    float due, grip_was;        /* A + B the floor should have taken so far; the grip as known before */
    float last_acc, end_common;
    float trim_from, trim_rest;
    bool  stiff;                /* a floor that only rubs: the tyre holds no twist, nothing creeps */
    /* learned, and kept */
    float grip;                 /* how much more than the model's this floor takes */
    float rolling;              /* counts a second the drive wheel rolls, either way, smoothed */
    float creep, gentle, margin; /* times SW_CREEP0 and 1; times the speed of winding and letting down; see SW_MARGIN */
    float rolling_turns;        /* units/s2 of A + B for every count a tick the drive wheel rolls */
    float to_go;                /* deg from the heading to the target, for a recording only */
    /* 2.3.0 */
    float curve_rate;           /* deg/s the heading that is steered to moves at */
    bool  rocking;              /* variant 2: the wheel is to roll */
    bool  let_go;               /* this drive let its heading go */
    bool  kept;                 /* the last turn left its wheels as they were (variant 3) */
    bool  readying;             /* a drive lets its wheels down before it rolls */
    int   ready_ticks;
    bool  full;                 /* steering with a drive variant 1 to 3, and a wheel is as fast as it may get */
    bool  spent;                /* ... or is to stop: its wheels are spent */
    bool  flight;               /* rolling_turns began anew for the variants (STEER_FLIGHT) */
    float arc_way;              /* variant 2 of the turns: the way this turn rolls, once chosen */
    bool  rolled;               /* variant 2: this turn has had its roll */
    bool  floor;                /* grip and creep began anew for the variants (GRIP_FLIGHT) */
    float next_way;             /* +1: the next drive is expected forward, -1: back (after a drive: the other way; after a turn: forward) */
    uint8_t moment;             /* for the black box, once */
    uint8_t note;
    float note_a;
} t;

void turn_init(void)
{
    memset(&t, 0, sizeof t);
    t.coast = 0.09f;
    t.grip = 1.0f;
    t.rolling = 150.0f;
    t.creep = t.gentle = 1.0f;
    t.margin = SW_MARGIN;
    t.rolling_turns = STEER_ROLLING;
#if FW_LETDOWN_MOST
    t.extra_most = (float)FW_LETDOWN_MOST;
#endif
}

bool control_turning(void) { return t.by_angle || t.by_key || t.ask; }

float turn_strayed(void) { return t.steering ? fabsf(t.strayed) : 0.0f; }

float turn_rolls(void)
{
    return t.rocking ? t.arc_way * ROCK_SPEED : 0.0f;
}

bool turn_readies(void) { return t.readying; }

bool turn_spent(void)
{
    const bool spent = t.spent;
    t.spent = false;
    return spent;
}

float turn_curve_rate(void) { return t.steering ? t.curve_rate : 0.0f; }

void turn_box(control_box_t *box)
{
    box->phase = (uint8_t)t.phase;
    box->to_go_deg = (int16_t)fw_round(clampf(t.to_go, 127.0f));
    box->steering_x100 = (int16_t)fw_round(100.0f * t.rolling_turns);
    if (t.moment != 0u) { box->moment = t.moment; box->moment_sub = variant_turn(); }
    if (t.note != 0u) { box->note = t.note; box->note_a = (int16_t)fw_round(clampf(t.note_a, 32000.0f)); }
    t.moment = t.note = 0;
}

/* 2.3.0: the wheels are as fast as a fast drive may wind them. Then a wheel is braked by its motor for 5 units/s2 and not only from 30: the balance
   sideways speeds a pair up that turns the same way (LETDOWN_SLACK in control.c), by 40 units/s2 at 0.3 m/s, past any limit this law sets (F7). */
bool turn_full(void) { return t.full; }
bool turn_firm(void) { return t.phase == BURST || t.steering || t.phase == SWEEPING || t.phase == EASING; }
bool turn_lets_down(void) { return t.phase == COASTING || t.phase == BLEEDING || t.phase == PLANNING || t.phase == WINDING || t.phase == LETTING || t.phase == TRIMMING; }

/* A value as a code of `per` each, 0 to `most`. */
static uint8_t told(float value, float per, float most) { return (uint8_t)fw_round(fminf(most, fmaxf(0.0f, value / per))); }

void turn_told(control_told_t *out)
{
    out->phase = (uint8_t)t.phase;
    out->asked = (uint8_t)((t.by_angle ? 8u : 0u) | (t.by_key ? 4u : 0u) | (t.steering ? 2u : 0u) | (t.for_hold ? 1u : 0u));
    out->age = told((float)t.ticks, 20.0f, 63.0f);
    out->sweeps = told((float)t.bursts, 1.0f, 7.0f);
    out->to_go = (int16_t)fw_round(clampf(10.0f * t.to_go, 2047.0f));
    out->plan_common = (int16_t)fw_round(clampf(t.phase == HOLDING || t.phase == BLEEDING || t.phase == COASTING ? t.rest : t.plan, 127.0f));
    out->grip = told(t.grip, 0.0125f, 255.0f);
    out->creep = told(t.creep, 0.025f, 127.0f);
    out->stop_cost = told(t.margin, 0.03f, 63.0f);
    out->gentle = told(t.gentle, 1.0f / 15.0f, 15.0f);
    out->steering = told(t.rolling_turns, 0.1f, 127.0f);
}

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
        if (outcome != REACHED) { t.rest = 0.0f; }
        control_event(EVENT_TURN_ENDED, 10.0f * (v->att->heading_deg - t.begun), (float)outcome, (float)t.bursts);
    }
    t.by_angle = t.by_key = t.ask = t.ask_end = false;
    t.rocking = false;
    t.next_way = 1.0f;
    drive_wall_forget();
}

void turn_abort(const view_t *v)
{
    turn_over(v, FAULT);
    const float coast = t.coast, grip = t.grip, rolling = t.rolling, creep = t.creep, gentle = t.gentle, margin = t.margin, turns = t.rolling_turns;
    turn_init();
    t.coast = coast;
    t.grip = grip;
    t.rolling = rolling;
    t.creep = creep;
    t.gentle = gentle;
    t.margin = margin;
    t.rolling_turns = turns;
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
    if (!t.by_key || most <= 0.0f || v->joy.drive_target != 0 || t.phase != BLEEDING) { return 0.0f; } /* a rolling wheel holds less */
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
        t.kept = false;
        t.begun = v->att->heading_deg;
        t.target = (fabsf(t.target - t.begun) < TURN_FROM_HELD ? t.target : t.begun) + t.ask_deg;
        t.bursts = 0;
        t.rest = 0.0f;
        t.time = 0;
        t.limit = (int)(200.0f * (10.0f + 0.4f * fabsf(t.ask_deg))); /* 2.0.1: was 0.3 s a degree, and a full turn on a floor that holds twice as much takes 0.35 */
        { /* 2.3.0: the variants begin with what the robot's own runs showed; 2.4.0: every law does */
            if (!t.flight) { t.flight = true; t.rolling_turns = STEER_FLIGHT; }
            if (!t.floor) { t.floor = true; t.grip = fminf(t.grip, GRIP_FLIGHT); t.creep = fminf(t.creep, CREEP_FLIGHT); }
            t.rolled = false;
            t.arc_way = (t.ask_deg > 0.0f ? 1.0f : -1.0f) * (t.rolling_turns < 0.0f ? 1.0f : -1.0f); /* rolling this way turns the body the way that is asked for */
            if (drive_wall() != 0.0f) { t.arc_way = -drive_wall(); }                                 /* ... but away from a wall it has just felt */
        }
        control_event(EVENT_TURN_BEGUN, 10.0f * t.target, 10.0f * t.begun, 0.5f * v->common);
    }
    if (t.by_angle) {
        int outcome = -1;
        if (t.ask_end || !v->joy.released) { outcome = CANCELLED; }
        else if (++t.time > t.limit) { outcome = TIMED_OUT; }
        if (outcome >= 0) {
            turn_over(v, outcome);
            if (t.phase == BURST || t.phase == SWEEPING || t.phase == EASING) { enter(COASTING); }
            else if (t.phase == PLANNING || t.phase == WINDING || t.phase == LETTING || t.phase == TRIMMING) { t.plan = v->common; t.rest = 0.0f; enter(BLEEDING); }
            else { t.target = v->att->heading_deg; }
        }
    }
    t.ask_end = false;
    if (v->joy.turn != 0 && !(v->joy.drive_target != 0 && variant_drive() != 0u)) { /* 2.3.0: in a drive of variant 1 and on, a curve (turn_step) */
        t.by_key = true;
    } else if (t.by_key) {
        t.by_key = false;
        if (t.phase == BURST) { enter(COASTING); }
    }
    if (t.by_angle || t.by_key) { t.for_hold = false; }
}

static float fastest_wheel(const view_t *v) { return 0.5f * (fabsf(v->common) + fabsf(v->opposed)); }

/* 0 to 1, flat at both ends: 3x2 - 2x3, as the chip has no cosine */
static float wave(float x)
{
    x = x < 0.0f ? 0.0f : x > 1.0f ? 1.0f : x;
    return x * x * (3.0f - 2.0f * x);
}

/* deg the body creeps for each unit of A + B that the wheels are let down (or wound up) by: the tyre lets go of what it holds as the drive wheel rolls */
/* 2.4.0 (F8): every turning law keeps its wheels. "Kept" (2.3.0's law 3) won flight 1: a quarter turn in 1.2 s, 1.3 deg beyond, one sweep, 6 of 6; the laws
   that let their wheels down went 6 to 12 deg beyond and came back, as the simulation had said. 0 is that law as it flew; the others build on it:
   1 rolls the drive wheel a little during the sweep (a rolling tyre holds less: the sweep costs less, less stays in the wheels), 2 sweeps more slowly and
   eases in and out for longer, 3 does both. What 2.3.0's laws 0 to 2 did after their sweeps is still below, and no law reaches it. */
static bool keeps(void) { return true; }
static bool rolls_on(void) { return (variant_turn() & 1u) != 0u; }
static bool soft(void) { return (variant_turn() & 2u) != 0u; }
static float rate_least(void) { return soft() ? SW_SOFT : SW_RATE; }
static float rate_most(void) { return soft() ? SW_SOFT + 12.0f : SW_RATEMOST; }
static float ramps(void) { return soft() ? SW_SOFTER : 1.0f; }
static float creeps(void) { return t.creep * (SW_CREEP0 + SW_CREEP1 * t.rolling) / t.grip; }

/* Send the wheels' common speed from `from` to `to`, with no more than `fastest` units/s2. */
static void carry(float from, float to, float fastest)
{
    t.from = from;
    t.to = to;
    t.way = 0.0f;
    t.gentle = fminf(1.0f, SW_BOLDER * t.gentle);
    fastest = fminf(fastest, SW_HOLDS * TYRE_MOST * t.grip / KZ); /* faster, and the tyre slides */
    t.seconds = fmaxf(0.3f, 1.5f * fabsf(to - from) / fastest);
}

static float carried(const view_t *v)
{
    const float before = t.plan;
    /* The body goes back faster than a tyre that holds lets it: it slides. Then gentler, until it holds; and so the next time. */
    const float back = v->att->turn_rate * (t.to > t.from ? -1.0f : 1.0f);
    const float expected = SW_EXPECTS * creeps() / fmaxf(1.0f, t.creep) * fabsf(t.to - t.from) * t.gentle / t.seconds;
    if (back > SW_SLIDES + expected) { t.gentle = fmaxf(SW_GENTLEST, t.gentle * (1.0f - SW_GENTLER * DT)); }
    const float rolls = fminf(1.0f, fmaxf(SW_ROLLS, 1.0f - (fabsf(v->drive_calm) - SW_CALM) / 3.0f)); /* a rolling tyre holds little: wait */
    t.way = fminf(1.0f, t.way + t.gentle * rolls * DT / t.seconds);
    t.plan = t.from + (t.to - t.from) * wave(t.way);
    return (t.plan - before) / DT + SW_TRACK * (t.plan - v->common);
}

/* A small sweep gets up to speed and stops sooner: it costs the wheels less. */
static float pace(float angle) { return fminf(1.0f, fmaxf(SW_PACE, sqrtf(angle / SW_SMALL))); }

/* The change of A + B that a sweep by `angle` takes, with the push eased off after it. */
static float sweep_cost(float angle, float top)
{
    const float seconds = angle / top + 0.5f * ramps() * (SW_UP + SW_DOWN) * pace(angle);
    const float rolling = rolls_on() ? ROCK_SAVES : 1.0f;
    return rolling * t.grip * (TYRE_MOST * (seconds - 0.05f + 0.4f * SW_EASE) + TYRE_VISCOUS * angle) / KZ;
}

/* The slowest sweep by `angle` the wheels can pay for with `room` of A + B. */
static float sweep_top(float angle, float room)
{
    const float quick = 2.0f * angle / (ramps() * (SW_UP + SW_DOWN) * pace(angle));
    float top = rate_least();
    while (top < rate_most() && sweep_cost(angle, top) > room) { top += 10.0f; }
    return fminf(top, quick);
}
/* The angle of the next sweep: the whole rest if the wheels can (nearly) pay for it, else an equal share of the fewest sweeps that can. */
static float share(float left, float room)
{
    const float most = fabsf(left);
    int n = 1;
    while (n < 8 && sweep_cost(most / (float)n + (n == 1 ? creeps() * SW_WINDMOST : 0.0f), rate_most()) > room * (n == 1 ? SW_NEARLY : 1.0f)) { n++; }
    t.more = n > 1;
    return most / (float)n;
}

/* A + B with which no wheel is faster than it may be: what the balance needs apart comes off it. */
static float most(const view_t *v) { return fminf(SW_WINDMOST, 2.0f * WHEEL_ROOM - SW_APART - fabsf(v->opposed)); }

static void wind(const view_t *v, float left)
{
    t.dir = left > 0.0f ? 1.0f : -1.0f;
    t.half = most(v);
    t.tries = 0;
    t.plan = v->common;
    enter(PLANNING);
}

/* How far to wind up: the wind-up itself creeps, and so does the way back, so it takes a few rounds. */
static void plan_wind(const view_t *v, float left)
{
    /* Still to go the way of this sweep, and what the body creeps back while the wheels come over from the far side. (2.1.0 took |left|: after a sweep
       that was cut short the body stands past the target for a moment, and the plan then wound up for a sweep backwards.) */
    const float to_go = fmaxf(0.0f, left * t.dir) + creeps() * fmaxf(0.0f, -v->common * t.dir);
    const float whole = share(to_go + (keeps() ? 0.0f : creeps() * t.half), 2.0f * most(v)) + (t.more || keeps() ? 0.0f : creeps() * t.half);
    t.half = fminf(most(v), 0.5f * sweep_cost(whole, sweep_top(whole, 2.0f * most(v))));
    if (++t.tries < SW_ROUNDS) { return; }
    if (keeps()) {
        /* 2.3.0: from where the wheels are. What they have the sweep's way is most(v) + A + B that way; only what the sweep costs beyond that is wound up. */
        const float cost = sweep_cost(whole, sweep_top(whole, 2.0f * most(v))), has = v->common * t.dir;
        float wound = fminf(most(v), fmaxf(has, cost / SW_NEARLY - most(v)));
        /* ... and so much that the sweep's own plan, made after the wind-up, finds one sweep enough (it asks share() with what the wheels then have, and the
           body has crept back by then). F7: the two did not agree, and a quarter turn came in two sweeps more often than in one. */
        const bool one = !t.more;
        while (one && wound < most(v) && sweep_cost(fmaxf(0.0f, left * t.dir) + creeps() * (fmaxf(0.0f, wound - has) + SW_WINDMOST), rate_most()) > (wound + most(v)) * SW_NEARLY) { wound += 4.0f; }
        wound = fminf(wound, most(v));
        carry(t.plan, t.dir * wound, SW_WIND);
        if (wound <= has + 1.0f) { t.to = t.plan; t.way = 1.0f; } /* nothing to wind: at once */
        t.rocking = rolls_on() && !t.rolled;
        t.rolled = true;
    } else {
        carry(t.plan, t.dir * t.half, SW_WIND);
    }
    t.tries = 0;
    enter(WINDING);
}

/* The turn is over: the wheels stay as they are, and the hold lets them down from there. */
static float trim_most(void) { return keeps() ? KEEP_MOST : SW_TRIMMOST; }

static float stay(const view_t *v)
{
    enter(HOLDING);
    t.plan = v->common;
    t.rest = clampf(v->common, trim_most());
    t.kept = keeps();
    return 0.0f;
}

/* deg off, by the gyro, at which the turn is over */
static float close_enough(void) { return fabsf(t.ask_deg) > REACHED_FAR_FROM ? REACHED_FAR : REACHED_DEG; }

/* Whatever turns the body that no sweep asked for is braked: a sweep makes the drive wheel roll, a rolling tyre lets the body spin up, and then the drive wheel
   runs off (on a floor of half the grip 6 of 1000 robots; with this 3, 2.0.4 2 to 3). */
static float brakes(const view_t *v, float from) { return SW_BRAKE * (v->att->turn_rate - clampf(v->att->turn_rate, from)) / KZ; }

/* Whatever a turn wants: near its limit no wheel is driven further, to either side, and beyond it the pair makes way for the balance. A stop on a slippery floor,
   and a body that slid past its target and was held there, took a wheel to 100 without this (3 of 1500 robots). */
static float within(const view_t *v, float acc)
{
    const float up = v->common > 0.0f ? 1.0f : -1.0f, stiff = t.phase == SWEEPING || t.phase == EASING ? SW_CEILK : SW_CEILMILD;
    if (t.phase != SWEEPING && t.phase != BURST) { acc += brakes(v, SW_UNASKED); }
    return up * fminf(up * acc, stiff * (SW_CEIL - fastest_wheel(v)));
}

static float sweep_turn(const view_t *v)
{
    const float rate = v->att->turn_rate, heading = v->att->heading_deg;
    const float free = heading - t.patch;              /* where the body would stand if nothing twisted it */
    const float close = close_enough();
    const float left = t.target - (t.stiff ? heading : free); /* a floor that only rubs holds no twist */
    if (t.phase == HOLDING || t.phase == BLEEDING || t.phase == COASTING || t.phase == BURST) {
        if (fabsf(left) <= (t.stiff ? close : SW_NEAR) && (t.phase == HOLDING || t.phase == BLEEDING)) {
            turn_over(v, REACHED);
            return stay(v);
        }
        if (t.stiff && fabsf(left) < SW_NUDGE && t.by_angle) { /* a floor on which nothing creeps: one small burst, as the hold's */
            begin_burst(v, left > 0.0f ? 1.0f : -1.0f, fabsf(left) + HOLD_OVER, HOLD_RATE);
            t.plan = v->common;
            return 0.0f;
        }
        t.rest = 0.0f;
        wind(v, left);
        return SW_TRACK * (t.plan - v->common);
    }
    if (t.phase == PLANNING) {
        plan_wind(v, left);
        return SW_TRACK * (t.plan - v->common);
    }
    if (t.phase == WINDING) {
        t.to = towards(t.to, clampf(t.to, fmaxf(0.0f, most(v))), SW_GIVES * DT);
        if (t.way < 1.0f || (fabsf(v->opposed) > OPPOSED_READY && t.ticks < 600)) { return carried(v); }
        if (t.rocking && fabsf(v->drive_calm) < ROCK_FROM && t.ticks < ROCK_WAITS) { return carried(v); } /* variant 2: the wheel rolls first */
        if (t.tries == 0) { t.half = most(v); }
        if (t.tries++ < SW_ROUNDS) {
            t.sweep = share(fmaxf(0.0f, left * t.dir), v->common * t.dir + most(v)) + (t.more || keeps() ? 0.0f : creeps() * t.half);
            t.top = sweep_top(t.sweep, v->common * t.dir + most(v));
            t.half = fmaxf(0.0f, fminf(most(v), sweep_cost(t.sweep, t.top) - v->common * t.dir));
            return carried(v);
        }
        t.sweep = fmaxf(2.0f, t.sweep - SW_OVER);
        t.top = sweep_top(t.sweep, v->common * t.dir + most(v));
        t.up = ramps() * SW_UP * pace(t.sweep);
        t.down = ramps() * SW_DOWN * pace(t.sweep);
        t.cruise = fmaxf(0.0f, t.sweep / t.top - 0.5f * (t.up + t.down));
        t.burst_from = free;
        t.gone = t.due = 0.0f;
        t.stopping = 0;
        t.bursts++;
        t.grip_was = t.grip;
        t.from = v->common;
        t.moment = BB_KIND_TURN;
        enter(SWEEPING);
        return SW_TRACK * (t.plan - v->common);
    }
    if (t.phase == SWEEPING) {
        const float now = DT * (float)t.ticks;
        const float fastest = fastest_wheel(v);
        const float still = 0.5f * (t.grip * (TYRE_MOST * (0.9f * t.down + 0.4f * SW_EASE) + 0.5f * TYRE_VISCOUS * t.top * t.down) - t.top) / KZ; /* what a wheel gains yet */
        float want, change;
        /* what the floor takes, from what the wheels paid so far */
        t.due += DT * (TYRE_MOST * t.patch * t.dir / TYRE_REACH + TYRE_VISCOUS * rate * t.dir) / KZ;
        const float prior = SW_PRIOR + SW_INERT * fabsf(rate) / KZ; /* speeding up, it is the body's own inertia that costs */
        t.grip = fminf(3.0f, fmaxf(0.4f, (prior * t.grip_was + (t.from - v->common) * t.dir - rate * t.dir / KZ) / (prior + fmaxf(0.0f, t.due))));
        if (!t.stopping) { t.down = ramps() * SW_DOWN * pace(t.sweep) * fminf(1.0f, fmaxf(0.5f, SW_BRAKES / t.grip)); }
        if (!t.stopping && (now >= t.up + t.cruise || (fastest + t.margin * still > SW_ROOM && v->common * t.dir < 0.0f))) {
            t.early = now < t.up + t.cruise;
            t.still = still;
            t.stopping = t.ticks;
            t.stop_rate = t.top * wave(now / t.up);
        }
        if (t.stopping) {
            const float x = fminf(1.0f, DT * (float)(t.ticks - t.stopping) / t.down);
            want = t.stop_rate * (1.0f - wave(x));
            change = -t.stop_rate * 6.0f * x * (1.0f - x) / t.down;
        } else {
            const float x = fminf(1.0f, now / t.up);
            want = t.top * wave(x);
            change = t.top * 6.0f * x * (1.0f - x) / t.up;
        }
        t.gone += DT * want;
        const float turned = (free - t.burst_from) * t.dir;
        const float tyre = t.grip * (TYRE_MOST * t.patch * t.dir / TYRE_REACH + TYRE_VISCOUS * want);
        const float acc = -t.dir * (tyre + change + SW_STIFF * (fminf(want + SW_FOLLOW * (t.gone - turned), SW_FASTEST) - rate * t.dir)) / KZ;
        t.plan = v->common;
        const float held = -t.dir * fminf(-t.dir * acc, SW_CEILK * (SW_CEIL - fastest)); /* near its limit a wheel pushes no harder: the tyre stops the body */
        const float push = v->common * t.dir < 0.0f ? held : acc;
        if (!t.stopping || DT * (float)(t.ticks - t.stopping) < t.down) { return push; }
        t.last_acc = push;
        t.rocking = false; /* variant 2: the wheel has rolled long enough; control.c takes it back to where it stood */
        enter(EASING);
    }
    if (t.phase == EASING) { /* the push eases off, and the tyre takes the body back a little */
        const float x = DT * (float)t.ticks / SW_EASE;
        if (x < 1.0f) {
            const float fastest = fastest_wheel(v);
            const float eases = t.last_acc * (1.0f - wave(x));
            t.plan += eases * DT;
            return -t.dir * fminf(-t.dir * (eases + SW_TRACK * (t.plan - v->common)), SW_CEILK * (SW_CEIL - fastest));
        }
        t.end_heading = free;
        t.end_common = v->common;
        if (t.early && t.still > 5.0f) { /* what the stop cost in truth, for the next sweep */
            const float over = fastest_wheel(v) - SW_ROOM;
            t.margin = fminf(SW_MARGINMOST, fmaxf(SW_MARGINLEAST, t.margin + 0.6f * over / t.still));
        }
        t.plan = v->common;
        if (keeps() && left * t.dir < SW_NEAR + creeps() * KEEP_TRIMS) { /* there, or a trim away: the wheels stay as they are */
            t.rest = clampf(v->common, KEEP_MOST);
            enter(TRIMMING);
        } else if (!keeps() && left * t.dir + creeps() * fabsf(v->common) < SW_NEAR + creeps() * SW_REST) {
            carry(v->common, 0.0f, SW_LET);
            enter(LETTING);
        } else {
            /* More to go the same way: the body may stand past the target now, and will be short of it once the wheels have come down. 2.1.0 took the
               way from where the body stood in this tick: of 154 wind-ups of 24 bench robots 24 were for nothing, and 23 sweeps went backwards (F5). */
            wind(v, t.dir);
            return SW_TRACK * (t.plan - v->common);
        }
    }
    if (t.phase == LETTING) {
        const float used = fabsf(t.end_common - v->common), seen = (t.end_heading - free) * t.dir;
        /* Where to leave the wheels so that the body ends where it is to: what it crept so far tells how far it will. */
        const float known = used / (used + SW_SURE), each = fmaxf(0.03f, known * seen / fmaxf(used, 1.0f) + (1.0f - known) * creeps());
        const float rest = clampf(v->common - left / each, SW_REST);  /* the body creeps with the wheels' change, the other way round: down to the left */
        t.to += clampf(rest - t.to, SW_REAIM * DT);
        if (left * t.dir > SW_PASSED && v->att->turn_rate * t.dir < 0.0f) { /* on a floor that only rubs it slides, and would go on */
            t.to = t.plan = v->common;
            t.way = 1.0f;
        }
        if (t.way < 1.0f) { return carried(v); }
        if (used > 40.0f) { t.creep = fminf(3.0f, fmaxf(SW_CREEPLEAST, t.creep + 0.5f * (t.creep * seen / used / creeps() - t.creep))); }
        t.rest = t.to;
        enter(TRIMMING);
    }
    if (t.phase == TRIMMING) { /* the last degrees: the wheels' common speed moves the body slowly, no sweep */
        if (fabsf(left) <= SW_NEARER && fabsf(t.target - heading) < close) {
            turn_over(v, REACHED);
            return stay(v);
        }
        const float before = t.rest;
        t.rest = clampf(t.rest + clampf(-left / creeps() * 2.0f * DT, SW_TRIM * DT), trim_most());
        if (t.ticks <= 1) {
            t.trim_from = fabsf(left);
            t.trim_rest = v->common;
        }
        const float used = fabsf(v->common - t.trim_rest), moved = t.trim_from - fabsf(left);
        const bool in_vain = t.ticks > 60 && ((used > 15.0f && moved < 0.35f * used * creeps()) || (t.ticks > 200 && fabsf(left) <= SW_NEARER)); /* the floor holds the body fast: it creeps nowhere */
        const bool beyond = !keeps() && fabsf(t.rest - left / creeps()) > SW_TRIMFROM; /* a turn that keeps its wheels trims with what it has */
        t.stiff = in_vain || beyond;
        if (in_vain) { t.creep = fmaxf(SW_CREEPLEAST, 0.6f * t.creep); }
        if (in_vain || beyond || (t.rest == before && t.ticks > 200) || t.ticks > 1200) { enter(HOLDING); }
        return t.phase == HOLDING ? TRACK * (t.rest - v->common) : (t.rest - before) / DT + TRACK * (t.rest - v->common);
    }
    return TRACK * (t.rest - v->common);
}

/* 2.3.0: a drive of variant 1 to 3 finds its wheels wound the way rolling will wind them further: a turn kept them (variant 3), or a drive before left them.
   It lets them down first, standing, and control.c waits with the wheel (turn_readies). The body creeps back meanwhile; steering puts that right once it rolls. */
static bool readies(const view_t *v)
{
    if (variant_drive() == 0u || v->joy.drive_target == 0 || t.by_angle || t.by_key || !(v->features & 2u)) { t.readying = false; }
    else if (!t.readying && !t.steering && fabsf(v->drive_calm) < 1.0f && fastest_wheel(v) > READY_FROM
             && -t.rolling_turns * (float)v->joy.drive_target * v->common > 0.0f) {
        t.readying = true;
        t.kept = false;
        t.ready_ticks = 0;
        t.plan = v->common;
        carry(v->common, 0.0f, SW_LET);
        enter(BLEEDING);
    }
    return t.readying;
}

float turn_step(const view_t *v)
{
    const float heading = v->att->heading_deg, rate = v->att->turn_rate;
    float acc = 0.0f;
    if (v->running) { t.rolling += 0.0025f * (200.0f * fabsf(v->drive) - t.rolling); }
    if (v->run_started) {
        turn_abort(v);
        t.target = heading;
        t.plan = v->common;
    }
    if (!v->running) { t.target = heading; t.plan = v->common; t.to_go = 0.0f; return 0.0f; }
    requests(v);
    t.to_go = t.target - heading;
    t.ticks++;
    t.patch = (t.patch + rate * DT) / (1.0f + (fabsf(rate) / TYRE_REACH + 200.0f * fabsf(v->drive) / TYRE_COUNTS) * DT);

    if (readies(v)) {
        attitude_heading_held(false);
        const float lets = carried(v);
        if (t.way >= 1.0f || fastest_wheel(v) < 0.5f * READY_FROM || ++t.ready_ticks > READY_TICKS_MOST) { t.readying = false; }
        return lets;
    }
    if (v->rolls && !t.by_angle && !t.by_key && (v->features & 2u)) {
        t.kept = false;
        t.steering = true;
        t.for_hold = false;
        enter(HOLDING);
        attitude_heading_held(false);
        const float up = v->common > 0.0f ? 1.0f : -1.0f, fastest = fastest_wheel(v), rolls = v->drive_calm;
        const uint8_t dv = variant_drive();
        if (dv != 0u && !t.flight) { t.flight = true; t.rolling_turns = STEER_FLIGHT; }
        if (fabsf(rolls) > 3.0f) { t.next_way = rolls > 0.0f ? -1.0f : 1.0f; }
        if (dv != 0u) { /* 2.3.0: a diagonal direction is a curve: the heading it steers to moves round, as long as the wheels have room for that */
            const bool curve = v->joy.turn != 0 && v->joy.drive_target != 0 && fastest < STEER_WHEEL - CURVE_ROOM;
            t.curve_rate = towards(t.curve_rate, curve ? (float)v->joy.turn * CURVE_RATE[dv] : 0.0f, CURVE_GAINS * DT);
            t.target += t.curve_rate * DT;
        }
        const float puts_right = STEER_HEADING * (heading - t.target) + STEER_RATE * (rate - t.curve_rate);
        /* How much rolling turns this robot is learned: what is still to be put right while it rolls says that it was too little, or too much. */
        if (dv == 0u) {
            t.rolling_turns = fminf(STEER_ROLLING_MOST, fmaxf(0.0f, t.rolling_turns - STEER_LEARN * DT * puts_right * rolls / (4.0f + rolls * rolls)));
        } else if (t.curve_rate == 0.0f && fabsf(rolls) > STEER_LEARN_FROM && fastest < STEER_WHEEL - SPENT_ROOM) { /* slower, either way, and only while it rolls and the wheels can answer */
            t.rolling_turns = clampf(t.rolling_turns - STEER_LEARNS * DT * puts_right * rolls / (4.0f + rolls * rolls), STEER_EITHER);
        }
        float want = puts_right - t.rolling_turns * rolls;
        if (dv != 0u) { want -= t.grip * CURVE_COST * t.curve_rate / KZ; } /* what the rolling tyre takes for the curve */
        t.plan = v->common;
        t.strayed = heading - t.target;
        const float most = dv == 3u ? LET_WHEEL : STEER_WHEEL;
        if (dv == 3u && fastest > most - 2.0f && fabsf(t.strayed) > LET_GO) { /* the run that keeps its speed lets the heading go, and says so */
            t.target = heading - (t.strayed > 0.0f ? LET_GO : -LET_GO);
            t.strayed = heading - t.target;
            if (!t.let_go) { t.let_go = true; t.note = NOTE_HEADING_LET_GO; t.note_a = 0.5f * v->common; }
        }
        /* The stride (1) and the run that holds its line (2) stop while their wheels can still pay for the stop: rolling on takes A + B further the
           way they go. (F7: a stride that began with its wheels used up spun round, 50 deg in a second, in 2 of 100 simulated drives.) */
        const float takes = -t.rolling_turns * rolls;
        if ((dv == 1u || dv == 2u) && takes * v->common > 0.0f && fastest + 0.25f * fabsf(t.rolling_turns) * rolls * rolls / SPENT_BRAKES > STEER_WHEEL - SPENT_ROOM) { t.spent = true; }
        t.full = dv != 0u && fastest > most - FULL_ROOM;
        float back = STEER_BACK * (most - fastest);
        if (dv == 3u && fastest < LET_MOST) { back = fmaxf(back, -(LET_DOWN + LET_MORE * fmaxf(0.0f, fastest - most - LET_OVER))); }
        return up * fminf(up * want, back);
    }
    if (t.steering) {
        t.steering = false;
        t.full = false;
        t.let_go = false;
        t.curve_rate = 0.0f;
        if (!t.by_angle) { t.rest = 0.0f; }
        enter(BLEEDING);
    }
    if (t.by_angle && t.phase != BURST && t.phase != COASTING) { attitude_heading_held(false); return within(v, sweep_turn(v)); }
    const float left = t.target - heading;
    const float dir = t.by_key ? (float)v->joy.turn : left > 0.0f ? 1.0f : -1.0f;
    if (t.by_angle && t.phase == COASTING && fabsf(left) > (t.time > t.limit / 2 ? REACHED_LATER : close_enough())) { t.rest = TURN_BEFORE * dir; }
    const bool room = -dir * v->common < (t.by_key ? TURN_READY : HOLD_READY); /* a turn to the left speeds both wheels up to the right */
    const float off = 0.1f * (float)v->gain[11] * (v->joy.drive_target != 0 ? HOLD_DRIVING : 1.0f); /* deg: a burst puts this right */
    if (t.phase == BLEEDING && ((t.ticks > BLEED_TICKS && room) || fabsf(v->common - t.rest) < BLEED_DONE || !(v->features & 4u))) { enter(HOLDING); }
    if (t.phase == HOLDING && t.kept) { /* 2.3.0: the wheels stay as the turn left them, and their speed holds the heading: no burst, nothing let down */
        if (t.by_key || fabsf(left) > KEEP_GIVES) { t.kept = false; }
        else { t.rest = clampf(t.rest + clampf(-left / creeps() * 2.0f * DT, SW_TRIM * DT), KEEP_MOST); }
    }
    if (t.phase == HOLDING && !t.kept) {
        const float full = (float)v->gain[14];
        if (t.by_key) {
            begin_burst(v, dir, full, (float)v->gain[13]);
        } else if (fabsf(v->opposed) > OPPOSED_READY && t.ticks < READY_TICKS) {
            /* the balance is busy: later */
        } else if ((v->features & 2u) && room && fabsf(left) > off && fabsf(rate) < STOPPED_RATE) {
            begin_burst(v, dir, fminf(fabsf(left) + HOLD_OVER, full), HOLD_RATE);
            t.for_hold = true;
            t.target = heading + clampf(left, full); /* turned further than one burst undoes: not all the way back */
        }
    }

    attitude_heading_held(v->joy.released && (t.phase == HOLDING || (t.phase == BLEEDING && t.ticks > SURELY_HELD)));

    if (t.phase == BURST || t.phase == COASTING) { t.burst_most = fmaxf(t.burst_most, fabsf(heading - t.burst_from)); }
    switch (t.phase) {
    case BURST: {
        const float turned = (heading - t.burst_from) * t.dir, forward = rate * t.dir;
        if (turned + t.coast * fmaxf(forward, 0.0f) >= t.burst_angle || fabsf(v->common - t.burst_common) >= BURST_COMMON
            || (fastest_wheel(v) > WHEEL_ROOM && v->common * t.dir < 0.0f) || t.ticks > BURST_TICKS) {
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
        if (t.by_key) {
            t.rest = 0.0f;
        } else if (variant_drive() >= 1u && v->joy.released) { /* 2.3.0: a run keeps its wheels wound against what rolling will ask of them (2.4.0: law 1 is a run too) */
            if (!t.flight) { t.flight = true; t.rolling_turns = STEER_FLIGHT; }
            t.rest += 4.0f * SW_LEAK * DT * (clampf(PRE_SECONDS * PRE_SPEED * t.rolling_turns * (t.next_way < 0.0f ? -1.0f : 1.0f), PRE_MOST) - t.rest);
            if (!room && fabsf(left) > off) { t.rest = towards(t.rest, 0.0f, SW_YIELD * DT); }
        } else { /* what a turn left in the wheels; at once when a burst needs the room */
            if (!t.kept) { t.rest -= SW_LEAK * DT * t.rest; }
            if (!t.kept && !room && fabsf(left) > off) { t.rest = towards(t.rest, 0.0f, SW_YIELD * DT); }
        }
        acc = bleed(v) + TRACK * (t.plan - v->common);
        if (!t.by_key) { /* a slippery floor lets a rolling wheel turn the body: braked too, and let down from there. of 1000 robots there for five minutes 52 turned away, without it 71, with 2.0.4 87 */
            const float brake = brakes(v, SW_UNASKEDREST);
            if (brake != 0.0f && (brake * v->common < 0.0f || fastest_wheel(v) < STEER_WHEEL)) {
                acc += brake;
                t.plan = v->common;
            }
        }
        break;
    }
    return acc;
}
