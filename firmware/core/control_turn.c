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

#include "control_alg.h"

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
#define STEER_WHEEL     (66.0f + ROOM_DRIVE)   /* a wheel faster than this is let down again ... (2.1.1, Q63: as far as a turn winds them; with 45 a drive of 2 s had used them up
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
/* 2.9.2 (F16): the reaction wheels' stops are 20 higher (SF-3: 110 for 1 s, 120 for 0.5 s, 130 at once), and the law uses that room: under the turning laws
   1 to 3 a sweep, a wind-up and what a turn may leave in the wheels reach ROOM_MORE units a wheel further, and under the driving laws 1 to 3 a drive
   steers and lets its wheels down DRIVE_MORE further, and sets out and counts its wheels as spent GO_MORE further (control.c). Between where a sweep stops (96) and SF-3's first stop (110 for 1 s) the balance has
   what it had: control.c asks a wheel for less from 100 on and for nothing more at 115. The law 0 of each is as it was. */
#ifndef ROOM_MORE
#define ROOM_MORE       20.0f
#endif
#ifndef DRIVE_MORE
#define DRIVE_MORE      10.0f   /* half of the room: with 20 the way home missed more often when the balance point moved as it set out (M22: 12 of 54; with 10: 7,
                                   2.9.0: 5), and the laps were no faster (206 and 208 s out and back) */
#endif
#define ROOM_TURN       (variant_turn() != 0u ? ROOM_MORE : 0.0f)
#define ROOM_DRIVE      (variant_drive() != 0u ? DRIVE_MORE : 0.0f)
#ifndef READY_MORE
#define READY_MORE      0.0f      /* the marks from which a dash makes its wheels ready stay where they were: 20 higher, the way home missed when the balance point
                                     moved as it set out (M22: 18 of 54 where 2.9.0 has 5), and half turns to the right were the worse for it */
#endif
#define ROOM_READY      (variant_drive() != 0u ? READY_MORE : 0.0f)
#ifndef WHEEL_ROOM
#define WHEEL_ROOM      dialled(DIAL_BURST, variant_turn() != 0u ? 80.0f + ROOM_MORE : 76.0f) /* (3.8.0: the dial) */   /* a burst ends when one wheel gets here: the rest up to 80, where control.c begins to hold a wheel back, and to 90, where SF-3 counts, is for
                                   the balance (2.0.1: 70, was 54 of 58; 2.1.1: 76, see SW_ROOM) */
#endif
#define OPPOSED_READY   (24.0f + FW_APART)   /* |A - B| a burst may start from: 12 each more than they idle at */
#ifndef READY_TICKS
#define READY_TICKS     400     /* ... but it waits no longer than 2 s for that */
#endif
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
#ifndef SW_RATE
#define SW_RATE         120.0f  /* deg/s: no sweep is planned slower. The floor takes its share for as long as it lasts, so a slow one cannot be paid for ... */
#endif
#ifndef SW_RATEMOST
#define SW_RATEMOST     132.0f  /* ... nor faster: SF-8 takes a reading 150 deg/s from the last one for no sample, and a turning body that is gripped, or runs into something, may stop
                                   that fast. With 220 a quarter turn took 4.3 s for 4.7, and 4 of 1200 robots were stopped as if the sensor had failed (S30-LOG) */
#endif
#ifndef SW_FASTEST
#define SW_FASTEST      132.0f  /* deg/s asked for with the catching up */
#endif
#define SW_SOFT         84.0f   /* deg/s: turning law 2 (2.4.0) plans no sweep slower than this, and none faster than 96 ... */
#define SW_SOFTER       1.4f    /* ... and takes so many times as long to get up to speed and to stop */
#ifndef SW_UP
#define SW_UP           0.24f   /* s to get up to speed ... */
#endif
#ifndef SW_DOWN
#define SW_DOWN         (variant_turn() != 0u ? 0.36f : 0.28f)   /* ... and to stop (the laws 1 to 3 from 2.9.0 on: 0.36. A sweep that stops more gently ends 5 deg
                                   beyond its aim less often: F13, CT-27) */
#endif
#define SW_SMALL        36.0f   /* deg: a sweep smaller than this takes less of both ... */
#define SW_PACE         0.6f    /* ... but at least this share */
#define SW_EASE         0.18f   /* s in which the push eases off when the body stands: the twisted tyre takes it back a little */
#define SW_WIND         160.0f  /* units/s2 of A + B at most: winding up ... */
#define SW_LET          160.0f  /* ... and letting down */
#define SW_HOLDS        0.75f   /* ... and of what this floor holds only this share: faster, and the body slides */
#ifndef SW_WINDMOST
#define SW_WINDMOST     (variant_turn() != 0u ? 140.0f + 2.0f * ROOM_MORE : 124.0f)  /* A + B to either side: 62 each */
#endif
#define SW_APART        4.0f    /* A + B kept free next to what the balance needs apart */
#define SW_SPARE        24.0f   /* A + B more than a sweep costs, when it has to be wound up for anyway (2.5.0) */
#define SW_NEARLY       1.3f    /* one sweep that costs so much more than the wheels have is still better than two */
#define SW_ROUNDS       4       /* rounds of planning, one a tick */
#ifndef SW_OVER
#define SW_OVER         1.5f    /* deg planned short: a trim goes on in the same direction more smoothly than back */
#endif
/* following it */
#define SW_STIFF        40.0f   /* 1/s */
#define SW_FOLLOW       8.0f    /* 1/s */
#define SW_TRACK        12.0f   /* 1/s: the wheels' common speed follows its plan */
#ifndef SW_ROOM
#define SW_ROOM         (variant_turn() != 0u ? 76.0f + ROOM_MORE : 70.0f)   /* a sweep stops in time for no wheel to pass this ... (2.1.0: 64. With 70, and 76 below, 79 of 96 quarter turns of the bench robots are one
                                   sweep and not 57, and of 7000 robots on half the grip and of 12,000 pushed while they turn no more are stopped: F5-LOG) */
#endif
#ifndef SW_CEIL
#define SW_CEIL         (variant_turn() != 0u ? 80.0f + ROOM_MORE : 76.0f)   /* ... and near this (WHEEL_ROOM) a wheel pushes no harder: the tyre stops the body */
#endif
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
/* 2.9.0 (F13; data pack results/sweep-cost.md): on the robot a quarter sweep costs the wheels a fifth to a third less while the tyre rolls at 2.5 to 5 counts a
   tick, and nothing less below 1. A to and fro of the wheel under the sweep itself (forward for its first half, back for its second, within 1 to 2 cm) was built
   and taken out: the body cannot get the wheel up to that speed and back within a sweep's 0.8 s (asked for 8 counts a tick it rolled at 2.4), the sweep cost 5
   in a hundred less, and clean turns fell from 64 to 32 in a hundred because the wheel still rocked while the wheels were let down. */
#define GRIP_FLIGHT     0.55f   /* what the law learned of the floor on 2026-12-23 (0.42 to 0.59): the variants begin there, not at 1 */
#define CREEP_FLIGHT    0.35f
#define CURVE_COST      4.0f    /* 1/s: what a rolling tyre takes for each deg/s (TYRE_VISCOUS, and the twist it lets go of: 405 / 3.3 x 64 / 200 / counts a tick) */
static const float CURVE_RATE[DRIVE_VARIANTS] = {0.0f, 20.0f, 30.0f, 30.0f}; /* deg/s of a curve in a drive */
#define CURVE_GAINS     60.0f   /* deg/s2 */
/* ---- 3.1.0 (F20): an arc. A turn by angle that is asked for while a drive by distance rolls is no stop and no sweep: the course goes round as the
   wheel rolls, along a circle whose radius the turning law says (1: 60 cm, 2: 30 cm, 3: 15 cm), the body leans into it as a rider does (control.c:
   tan lean = v w / g), and the drive rolls on. A tyre that rolls hardly scrubs, and one that leans rolls round by itself, as a cone does (the wheel's
   radius is 3.3 cm: leaning 5 deg it rolls a circle of 38 cm for nothing): the reaction wheels begin the arc and end it. A turn asked for while an
   arc is under way adds to it: ten full turns are one movement. The drive's distance waits while it arcs (control.c). ---- */
static const float ARC_PER_COUNT[TURN_VARIANTS] = {0.0f, 0.00635f, 0.0127f, 0.0254f}; /* deg of heading for a count rolled: 57.3 x 6.652e-5 m / the radius */
#ifndef ARC_GAINS
#define ARC_GAINS       300.0f  /* deg/s2: so fast an arc comes on ... */
#endif
#define ARC_LEAN        2.366e-5f /* tan of the lean for each count a tick and deg/s (as control.c has it) */
#ifndef ARC_FROM
#define ARC_FROM        8.0f    /* counts a tick (0.11 m/s): from here on the lean steers, wholly from twice this */
#endif
#ifndef ARC_STEERS
#define ARC_STEERS      0.6f    /* how much of the lean that is missing, or too much, steers besides */
#endif
#ifndef ARC_DAMPS
#define ARC_DAMPS       0.05f   /* s: ... and of the rate it leans at */
#endif
#ifndef ARC_WAITS
#define ARC_WAITS       0.75f    /* of the driving law's top speed: an arc begins to go round here ... */
#endif
#define ARC_WHOLE       0.1f   /* ... and goes round as its circle asks so much above */
#ifndef ARC_CARRIES
#define ARC_CARRIES      0.08f  /* s (3.4.0, set 5): an arc's course is at its end so much of its rate early */
#endif
#define ARC_CARRIES_MOST 12.0f  /* deg: ... but no more than this */
#ifndef ARC_OUT
#define ARC_OUT         0.6f    /* s: an arc's rate, and with it the lean, comes off with the angle that is left: the angle left / this. (With a rate that came off
                                   only in the arc's last half second the body still leant 4.5 deg when its angle was done, the law sideways stood it up with 150 of
                                   A - B, and it spun round the other way: simulated, 1 circle in 6.) */
#endif
#define ARC_CM_PER_COUNT 0.3811f /* deg of heading for a count rolled round a circle of 1 cm */
#define ARC_CM_LEAST    12u
#define ARC_CM_MOST     60u
#define ARC_SPENT       12.0f   /* units below ARC_WHEEL: an arc that still takes the wheels further ends here */
#define ARC_STEER_MOST  90.0f   /* deg/s the lean may steer away from the circle's own rate */
#define ARC_STEER_GAINS 600.0f  /* deg/s2 */
#ifndef ARC_ENDS
#define ARC_ENDS        80.0f  /* ... and goes off, by the angle that is left */
#endif
#define ARC_RATE_LEAST  10.0f   /* deg/s: the last of it */
#ifndef ARC_RATE_MOST
#define ARC_RATE_MOST   230.0f  /* deg/s */
#endif
#define ARC_MOST        3700.0f /* deg that may be owed: ten full turns and a quarter */
#define ARC_CARRY_MOST  120.0f  /* deg of a cut arc that the next arc takes with it (3.7.0, set 8) */
#ifndef ARC_WHEEL
#ifndef ARC_WHEEL
#define ARC_WHEEL       96.0f   /* units: so far an arc may wind a wheel (a sweep on the spot: SW_ROOM, the same) ... */
#endif
#endif
#define ARC_EASES       20.0f   /* ... and below it, over so many units, it turns slower: the wheels are nearly spent */
#define CURVE_ROOM      8.0f    /* units below STEER_WHEEL from which a curve turns no further */
#define LET_GO          8.0f    /* deg: the run that keeps its speed (drive variant 3) lets the heading go beyond this once its wheels are used up, and says so */
#define LET_DOWN        12.0f   /* units/s2: ... and lets its wheels down no faster than this while they are below LET_MOST: letting them down turns the body too */
#define LET_MOST        (78.0f + ROOM_DRIVE)
#ifndef KEEP_MOST
#define KEEP_MOST       (116.0f + 2.0f * ROOM_TURN)  /* A + B a turn that keeps its wheels may leave in them: 58 each (2.9.2, laws 1 to 3: 78) */
#endif
#define KEEP_TRIMS      50.0f   /* A + B: so much of them a trim may use for the last degrees */
#define KEEP_GIVES      4.0f    /* deg off at which the heading hold takes over, with its bursts, and lets them down */
#ifndef READY_OVER
#define READY_OVER      (10.0f + 2.0f * ROOM_READY)   /* A + B the way a drive will wind it further: from this on the drive lets them down first (2.6.0; until then from 40 a wheel) ... */
#endif
#define READY_TO        (-10.0f + 2.0f * ROOM_READY)   /* ... to this ... */
#ifndef READY_PACE
#define READY_PACE      35.0f   /* ... at so many units a second at most, coming on and going off within READY_RAMP. (2.6.1. 2.6.0 made them ready as fast as the
                                   tyre holds, 85 in 0.06 s, as a turn winds: the body twisted at 100 to 120 deg/s2 for that second, and a drive's beginning
                                   was rougher than 2.5.0's, 110 against 86 deg/s2 in the room's run 2. At this pace it is 93, and one dash in ten waits
                                   1.5 s for it, not 1.2.) */
#endif
#define READY_RAMP      0.2f    /* s */
#ifndef READY_DEEP
#define READY_DEEP      (55.0f + 2.0f * ROOM_READY)   /* ... and wheels deeper than this on the other side ... */
#endif
#define READY_DEEP_TO   (40.0f + 2.0f * ROOM_READY)   /* ... up to this ... */
#define READY_CALM      3.0f    /* counts a tick: a wheel that rocks no faster than this stands (until 2.5.0: 1; after the catch it rocks at 1 to 2, and the first
                                   dash of a run was never made ready) */
#ifndef READY_TICKS_MOST
#define READY_TICKS_MOST 600    /* ... for 3 s at most */
#endif
#define LET_MORE        6.0f    /* 1/s: ... but faster for every unit they are more than LET_OVER above what it winds them to: a robot whose motors are stronger
                                   than the model's speeds them up by 40 units/s2 while this law believes it lets them down by 12 (F7) */
#define LET_OVER        4.0f
#define FULL_ROOM       6.0f    /* units below the most a drive winds its wheels from which they are held there firmly (turn_full) */
#define LET_WHEEL       (50.0f + ROOM_DRIVE)   /* ... and winds them no further than this: a wheel near 80 has no push left that way, the balance sideways then brakes the other
                                   one alone, and that turns the body: it spun round at 0.3 m/s (F7, 3 of 96 simulated flights) */
#ifndef SPENT_SPRINT
#define SPENT_SPRINT    14.0f   /* ... and the sprint (SPRINT_DOWN) */
#endif
#define SPENT_RESERVE   2.0f    /* units a wheel */
#ifndef SPENT_BRAKES
#define SPENT_BRAKES    10.0f   /* counts a tick per s: how a drive stops (control.c's DR_DOWN) */
#endif
#ifndef SPENT_ROOM
#define SPENT_ROOM      4.0f    /* units a wheel keeps below STEER_WHEEL after that stop */
#endif
#define PRE_SECONDS     4.0f    /* a run (variants 2 and 3) keeps its wheels wound, standing, by what so many seconds of it take: they then last twice as long */
#define PRE_SPEED       23.0f
#define PRE_MOST        100.0f  /* A + B */
#define STEER_EITHER    11.0f   /* from drive variant 1 on rolling may turn the body either way (2.2.0: only to the right) */
#define STEER_LEARNS     0.15f   /* ... learned a good deal slower than the walk does (STEER_LEARN): at speed every sway of the heading would be taken for it */
#define STEER_LEARN_FROM 4.0f   /* counts a tick */
#define STEER_STILL     0.2f    /* share of the steering a standing wheel gets ... */
#define STEER_BITES     0.5f    /* ... more from so many counts a tick on ... */
#define STEER_BITES_ALL 3.0f    /* ... and all of it this much faster */
#ifndef SPENT_ASKS
#define SPENT_ASKS      20      /* ticks */
#endif
#define STEER_SAYS      120.0f  /* units/s2: what is still to be put right counts for the learning up to this (3 deg off) */
#define STEER_SIDE      -0.5f   /* the learned value stays on the flights' side of zero */
/* 3.1.2 (F22, flights 3 to 8, eight recordings): what rolling does to A + B is no matter of speed. Rolling straight they rise by 8 units a second forward and
   fall by as much backward, the same at 4 counts a tick and at 40 (6.6 before the tension wheel, 8.4 to 9.3 since): a pull to the left of one size that only
   knows which way the wheel rolls. Until 3.1.1 the law had it as so much for every count a tick, at least 0.5, and asked for 19 at the sprint's 38 where 8
   were needed. From drive variant 1 on it is t.pull: units/s2 of A + B, positive to the left. Every straight stretch of PULL_LEAST ticks or more measures it
   (what A + B gained, less what the body's own turning took), tells it (NOTE_PULL) and moves what is known by PULL_LEARNS; it is kept until power-off. */
#ifndef PULL_FLIGHT
#define PULL_FLIGHT     8.0f
#endif
#define PULL_FULL       4.0f    /* counts a tick from which rolling pulls with all of it */
#define PULL_MOST       25.0f
#define PULL_SKIPS      80      /* ticks at the beginning of a straight stretch that say nothing: the heading is still being put right */
#define PULL_LEAST      140     /* 0.7 s */
#define PULL_LEARNS     0.5f
#define PULL_OFF        4.0f    /* deg off its course: beyond, the stretch ends */
#define STEER_FLIGHT    -2.0f   /* ... and it begins with what the robot's runs of 2026-12-23 show: A + B rose by about 150 for each metre forward (F7-LOG) */

/* ---- 2.5.0: a course (F9-LOG) ----
   Flight 2: every turn landed within a degree, and after 24 turns that cancel out the robot faced 4, 39 and 22 deg away. The law took the heading it
   had for the right one, again and again: after the catch (which turns the body by up to 13 deg), after every stand in which a run's wheels were wound
   up beforehand (20 deg of creep, then a burst back), when a turn was asked for more than 3 deg from where it held, when a turn ran out of time.
   Now the heading in the tick he lets go is the run's course. A turn by angle moves the course by what it asks; a turn by key and a turn he ends
   leave it where the body then stands; nothing else moves it. Standing, the wheels stay as they are and their common speed trims the heading;
   beyond COURSE_SWEEPS a soft sweep of the law's own puts it right. No burst, and no wheel is wound up or let down while it stands. */
#ifndef COURSE_SWEEPS
#define COURSE_SWEEPS   2.5f    /* deg off the course that a sweep puts right ... */
#endif
#define COURSE_TICKS    80      /* ... once it has been so for 0.4 s ... */
#define COURSE_CALM     12.0f   /* ... while the body turns slower than this, deg/s ... */
#define COURSE_ROLLS    4.0f    /* ... and the drive wheel rolls slower than this, counts a tick */
/* Standing, wheels that turn fast the same way are let down, gently: with 58 each (what a turn may leave) the balance has 20 left before a wheel is
   held back (F9: the simulated robots that did not come home). The body creeps round meanwhile; one soft sweep puts that right once they are down.
   2.6.0: only beyond CALM_MOST of A + B, either way. (2.5.0 let them down towards what suits the next drive, beyond 95 on the side a drive winds
   them to and beyond 30 on the other: after every turn to one side 30 units, 2 s of it, and the body crept 2 deg for a drive that might not come.
   Now a turn leaves 50 at most, and a dash makes its wheels ready itself when it is asked for.) */
#define CALM_OVER       8.0f    /* they are let down to this far inside CALM_MOST. (2.5.0 began with 15 and 20: a sweep of the law's own left the wheels at 16
                                   to 25, the let-down took them to -20 and the body 5 deg along, the next sweep put that right and left them at 16 to 25:
                                   every 4 s, for as long as it stood, in half of the simulated robots.) */
#ifndef TRIM_MOST
#define TRIM_MOST       30.0f   /* 2.6.0: A + B, either way, beyond which a standing trim speeds the wheels up no further */
#endif
#define CALM_MOST       (75.0f + 2.0f * ROOM_TURN)   /* 2.6.0: A + B, either way, beyond which standing wheels are let down */
#define CALM_LETS       16.0f   /* ... by so many units a second */
#ifndef CALM_GO
#define CALM_GO         50.0f   /* ... and by so many for a drive by distance that waits for them (2.9.3) ... */
#endif
#ifndef CALM_GO_SPAN
#define CALM_GO_SPAN    2.0f    /* ... less as the drive wheel rocks, over so many counts a tick */
#endif
#define COURSE_AGAIN    600     /* ticks: after a sweep of its own that did not arrive it waits so long, and twice as long after each further one (up to 48 s) */
#define OWN_VAIN        0.2f    /* a sweep of its own that turned the body by less than this share of what was asked did nothing: hands hold it, or a floor
                                   that does not let go. It tries no second one now and waits (the host test's held body: 13 s of winding up for a
                                   second sweep that the turn's time then cut off, the wheels left at 38 each) */
#define OWN_WIND        24.0f   /* units/s2 of A + B: winding up for a sweep of the law's own (carry() takes 1.5 times as long: 16 units a second, as CALM_LETS) */
#define OWN_SWEEPS      2       /* a turn of its own is two sweeps at most: what they do not put right, the next one may. (On a floor a third as firm as
                                   the robot's own, the host test's, winding up drags the body along and the law went to and fro by 30 deg for as long as it
                                   was let: 10 s and more) */

/* ---- 2.6.0: a turn begins at once (F10-LOG) ----
   2.5.0 wound its wheels up before every turn that was asked for, 1.4 to 2.9 s standing: towards what suits the next drive, and gently, because the
   model's tyre crept. Fitted to flights 1 and 2 (data pack, results/flights-1-2-fit.md) the tyre holds 334 deg/s2 while the wheel stands, 106 units/s of
   A + B, and the body creeps 0.05 to 0.07 deg for a unit wound whatever the speed. So: a turn whose wheels can pay for its sweep begins in the tick it is
   asked; one that has to wind winds only what the sweep needs, as fast as the standing tyre holds; and the gyro watches. A body that goes with the push
   further or faster than a tyre that holds lets it slides: the wind-up eases at once, and this floor is wound on more gently from then on. */
#ifndef HOLD_FLIGHT
#define HOLD_FLIGHT     (variant_turn() != 0u ? 50.0f : 85.0f)   /* units/s of A + B a wind-up for a turn begins with: 0.8 of what the tyre held on flights 1 and
                                   2, and under the turning laws 1 to 3 from 2.9.0 on (F13, CT-27) 50. F12's search found the gentler wind-up and did not take
                                   it for the wait after a drive; on the model whose sweeps cost what the flown ones did (sweep_cost.py) the wait is the same,
                                   and with LET_TO, COSTS_FLIGHT and WIND_SURE as they now are the body goes 4 deg the wrong way in 2 hard turns in a hundred
                                   where it was 7, and 81 in a hundred are clean where it was 76 */
#endif
#define HOLD_LEAST      16.0f   /* ... and this floor's is never taken for less than the law's own gentle one (OWN_WIND) */
#define WIND_RAMP       0.06f   /* s in which a quick wind-up comes on, and goes off */
#define AT_ONCE         3.0f    /* units of A + B: so little to wind is no wind-up */
#ifndef WIND_SURE
#define WIND_SURE       (variant_turn() != 0u ? 1.0f : 1.05f)   /* a sweep is begun with so many times what it should cost within the wheels' reach: one that runs out is
                                   two sweeps. (The laws 1 to 3 from 2.9.0 on: 1.0, their cost is the flown one, CT-27) */
#endif
#ifndef WIND_ROLLS
#define WIND_ROLLS      3.0f    /* counts a tick: the drive wheel rolls: no wind-up yet ... */
#endif
#ifndef WIND_WAITS
#define WIND_WAITS      300     /* ... for so many ticks at most */
#endif
#ifndef TURN_DONE
#define TURN_DONE       0.8f    /* deg: a turn that was asked for is over within this of where it is to be. The course keeps the exact direction, the standing
                                   trim takes the rest, and nothing adds up */
#endif
#ifndef SW_SOFTMOST
#define SW_SOFTMOST     120.0f  /* deg/s: the fastest a soft sweep that was asked for is planned at, when the wheels are short */
#endif
#ifndef COSTS_FLIGHT
#define COSTS_FLIGHT    (variant_turn() != 0u ? 0.87f : 0.9f)    /* a sweep's cost begins at this share of what the law's own tyre says (the fitted model: 148 of 167
                                   units for a quarter turn). The laws 1 to 3: 0.7 in 2.9.0 and 2.9.1, the share flight 3 had flown (a brisk quarter sweep cost 77
                                   of A + B where the law's tyre says 117; sweep_cost.py, CT-27). 2.9.2: 0.87, because flight 4 flew 96 for a standing quarter
                                   turn: a first sweep planned too cheaply ends with both wheels full. Each whole sweep still corrects it */
#endif
#ifndef COSTS_LEARNS
#define COSTS_LEARNS    0.5f    /* what a whole sweep cost against the law's own estimate: by so much towards it each time ... */
#endif
#ifndef COSTS_LEAST
#define COSTS_LEAST     0.6f    /* ... within these */
#endif
#define COSTS_MOST      1.4f
/* After its sweep a turn that was asked for lets its wheels down to LET_TO, at once and as fast as the tyre holds: a quarter turn leaves 85 to 95 of
   A + B in them, the drive that follows had a wheel at its limit after 1.7 s (3 in 10 ended early), and the next turn the same way had 120 to 130 to
   wind first. From 50 a drive has room, and a turn the same way is a short wind-up or none. The body creeps back by what the let-down takes (0.07 deg
   a unit, 3 deg for 45), so the sweep is planned that much beyond and the let-down is aimed so that the body ends on its course: it stops where the
   body is there. What the body crept for a unit is learned from every let-down. (Flight 1's laws 1 and 2 let everything down, slowly: 6 to 12 deg.) */
#ifndef LET_TO
#define LET_TO          (variant_turn() != 0u ? 10.0f : 50.0f)   /* A + B a turn that was asked for leaves in its wheels at most (the brisk law until 2.8.0: 20) */
#endif
/* 2.9.2 (F16): a half turn goes the way round its wheels can pay for, when that adds nothing up. A half turn costs 175 to 190 of A + B and the wheels
   hold 190 either way: asked the way they are already wound, it first wound them over, 1 to 3 s and 4 deg and more the wrong way (F16: the cause of
   nearly every half turn that took over 3 s). F11 tried the free choice and took it out: laps then went the same way round every time, and a gyro whose
   scale is 1.5 per cent off put the direction 21 deg off after six laps. So the law counts what its asked turns have added up to (t.net), and goes the
   other way round only when that makes the sum no larger: from 0 either way is free, from half a turn it goes back. And a half turn that leaves the sum
   at half a turn keeps LET_BACK in its wheels, on the side the way back pays from; one that is free next time keeps it too, either side will do. */
#ifndef GRIP_SMALL
#define GRIP_SMALL      20.0f   /* deg: a sweep no larger than this leaves what the law knows of the floor's grip as it was (laws 1 to 3, 2.9.2) */
#endif
#ifndef COSTS_EACH_WAY
#define COSTS_EACH_WAY  (variant_turn() != 0u)
#endif
#ifndef OTHER_WAY
#define OTHER_WAY       (variant_turn() != 0u)
#endif
#ifndef OTHER_BACK
#define OTHER_BACK      1       /* from half a turn or more it goes back, whichever way was asked */
#endif
#ifndef OTHER_FROM
#define OTHER_FROM      10.0f   /* A + B on the side the asked way winds them further: from this on the other way round is taken */
#endif
#ifndef WAY_BY_WHEELS
#define WAY_BY_WHEELS   attitude_scale_known()
#endif
#ifndef LET_BACK
#define LET_BACK        80.0f   /* A + B a half turn leaves in its wheels at most (laws 1 to 3) */
#endif
#ifndef HALF_READY
#define HALF_READY      1
#endif
#ifndef HALF_WOUND
#define HALF_WOUND      55.0f   /* A + B a half turn leaves on the side a drive forward winds them further (2.9.3: 10) ... */
#endif
#ifndef HALF_DEEP
#define HALF_DEEP       75.0f   /* ... and on the side it unwinds them from (no more than READY_DEEP: deeper, and the drive would make them ready first; 2.9.3: 50).
                                   2.9.4 (F18): just what a drive by distance sets out with (control.c: GO_WOUND, GO_DEEP). With 10 and 50 a half turn took 5 s for 3
                                   and went 6 deg beyond for 3, for a drive that waits no less often */
#endif
#ifndef PRE_SHARE
#define PRE_SHARE       0.0f    /* 2.9.4 (F18): none; 2.9.3 had 1: with a gyro that is right its turns were no more exact for it, and rougher. Of what a turn's wheels must shed beyond what its let-down can, so much is wound up before its sweep (2.9.3) ... */
#endif
#ifndef PRE_BACK
#define PRE_BACK        1.0f    /* ... but no more than turns the body this many deg the wrong way first: a body that swings back 2 to 4 deg before it turns
                                   is a second movement to the eye (simulated, 2,560 quarter turns: one movement in 66 of 100 without this limit, 94 with it).
                                   What is not wound up before is let down after, from further beyond (LET_BEYOND 8 for 4.5): one movement, there and back ... */
#endif
#ifndef PRE_BACK_HALF
#define PRE_BACK_HALF   100.0f  /* ... a half turn has no such limit: a drive follows it, and what it left in the wheels the drive would wait for */
#endif
#ifndef PRE_FROM
#define PRE_FROM        15.0f   /* ... if that is more than this */
#endif
#ifndef PIECE
#define PIECE           (variant_turn() != 0u && fabsf(t.ask_deg) > PIECE_OVER)   /* 2.9.3 (CT-36): the wheels come down before a turn is over, and one small sweep makes the last
                                   degrees. 2.9.4 (F18): only after a turn of more than PIECE_OVER, which is several sweeps anyway: a full turn */
#endif
#ifndef PIECE_OVER
#define PIECE_OVER      270.0f  /* deg */
#endif
#ifndef PIECE_SHORT
#define PIECE_SHORT     4.0f    /* deg short of its course, at most, that the let-down leaves the body for it ... */
#endif
#ifndef PIECE_FROM
#define PIECE_FROM      1.0f    /* ... and from so far off, either way, the small sweep is made, once */
#endif
#ifndef PIECE_LEAST
#define PIECE_LEAST     1.0f    /* deg: no smaller sweep */
#endif
#ifndef LET_FROM
#define LET_FROM        8.0f    /* ... if that is at least so much to let down */
#endif
#ifndef LET_SHORT
#define LET_SHORT       (variant_turn() == 0u ? 0.5f : t.half_turn ? 0.8f : 1.5f)    /* deg short of its course the let-down may leave the body, to get the wheels down (2.9.4: a half turn 0.8) */
#endif
#ifndef LET_BEYOND
#define LET_BEYOND      (variant_turn() != 0u ? 4.5f : 4.0f)    /* deg at most a sweep is planned beyond for it (2.9.2, laws 1 to 3: 4.5; a quarter turn the same way again
                                   finds its wheels 20 to 40 a wheel on the wrong side less often: 89 clean in 100 where 4.0 gave 86. 2.9.3: 8, see PRE_BACK; 2.9.4: 4.5 again) */
#endif
#ifndef LET_BEYOND_HALF
#define LET_BEYOND_HALF 3.0f    /* ... and a half turn of the laws 1 to 3 (2.9.2: 2.5, 2.9.3: 8, 2.9.4: 3) */
#endif
#ifndef LET_EXACT
#define LET_EXACT       1       /* 2.9.4 (F18): a let-down goes on past what it may leave while the body stands beyond its course */
#endif
#define LET_SURE        20.0f   /* units let down from which what the body crept so far counts for half */
#define CREPT_MOST      0.2f    /* deg a unit: what is learned of the creep stays below this */
#ifndef WIND_CREEP
#define WIND_CREEP      0.07f   /* deg the body creeps for a unit wound on a tyre that holds (flight 2: 0.055; the fitted model: 0.07) */
#endif
#define SLIP_FROM       8.0f    /* deg/s the body goes with the push: a tyre that holds lets it creep so fast at most (0.07 deg a unit, 85 units/s: 6) ... */
#define SLIP_RATE       24.0f   /* ... and at this it runs: the tyre slides. In between the wind-up eases, down to ... */
#define SLIP_LEAST      0.15f   /* ... this share of its speed, at which it waits for the tyre to hold again */
#define SLIP_CALM       0.25f   /* the gyro's rate is smoothed with this share a tick: its noise is no slide */
#define SLIP_LEARNS     0.5f    /* how gently it had to go is kept for this floor: by so much towards it after each wind-up ... */
#define SLIP_BOLDER     1.15f   /* ... times this: a floor that held is tried a little faster the next time, up to HOLD_FLIGHT */
#define SLIP_COUNTS     15.0f   /* units: a wind-up shorter than this says nothing about the floor */

/* ---- 2.7.0: the wheels' room before a turn (F11-LOG) ---- */
#ifndef LET_TICKS
#define LET_TICKS       (variant_turn() != 0u ? 600 : 400)
#endif
#ifndef STILL_SHARE
#define STILL_SHARE     0.02f   /* a tick: the drive wheel's speed smoothed over a quarter of a second: where it drifts to ... */
#endif
#ifndef STILL_NOW
#define STILL_NOW       0.4f    /* ... and so much of its speed in this moment counts beside it */
#endif
#ifndef STILL_FROM
#define STILL_FROM      0.4f    /* counts a tick: the drive wheel rolls faster than this: a quick wind-up or let-down goes slower ... */
#endif
#ifndef STILL_SPAN
#define STILL_SPAN      0.6f    /* ... and over so many counts a tick more ... */
#endif
#ifndef STILL_SPAN_LET
#define STILL_SPAN_LET  (variant_turn() != 0u ? 2.0f : STILL_SPAN)    /* ... a let-down after a sweep over so many (2.9.2, laws 1 to 3: 2.0. After a sweep the drive wheel
                                   rocks at 1 to 3 counts a tick for seconds, the balance front to back, and with 0.6 the let-down went at a tenth of its pace,
                                   15 units/s: a quarter turn was "over" 3 s after it had arrived. The let-down watches what the body creeps and aims anew; a
                                   wind-up before a sweep cannot, and stays at 0.6: with 2.0 the way home missed when the balance point moved, M22) */
#endif
#ifndef STILL_LEAST
#define READY_STILL     0.5f    /* (3.1.2: a drive by distance that waits: half; what the body creeps meanwhile is steered back as it rolls) */
#define STILL_LEAST     0.1f    /* ... down to this share of its speed */
#endif
#ifndef OPPOSED_FITS
#define OPPOSED_FITS    1
#endif
#ifndef OPPOSED_SPARE
#define OPPOSED_SPARE   -6.0f    /* units a wheel keeps below SW_ROOM at the sweep's end, as planned from where the wheels are when it begins */
#endif
#ifndef OPPOSED_WAITS
#define OPPOSED_WAITS   200     /* ticks */
#endif
#ifndef LET_OFF
#define LET_OFF         (variant_turn() != 0u ? 2.5f : TURN_DONE)    /* deg: a let-down that left the body within this of its course ends the turn; the stand's trim takes it from there */
#endif
#ifndef DRIVE_SWEEPS
#define DRIVE_SWEEPS    1.6f    /* deg off its course from which the law's own sweep is made while a drive waits to face it (control.c: DRIVE_FACES) ... */
#endif
#ifndef DRIVE_TICKS
#define DRIVE_TICKS     30      /* ... after so many calm ticks */
#endif
#ifndef HELD_BEHIND
#define HELD_BEHIND     15.0f   /* deg the body is behind its sweep's plan ... */
#endif
#define HELD_RATE       40.0f   /* ... which turns at this many deg/s or more ... */
#define HELD_SLOW       0.3f    /* ... while the body turns at less than this share of it ... */
#define HELD_ROOM       6.0f    /* ... with its fastest wheel so far under where a wheel pushes no harder ... */
#define HELD_TICKS      8       /* ... for 40 ms: something holds it */
#define HELD_BACK       4.0f    /* deg it turns back from there */

enum { HOLDING, BURST, COASTING, BLEEDING, PLANNING, WINDING, SWEEPING, EASING, LETTING, TRIMMING };
enum { REACHED, CANCELLED, TIMED_OUT, FAULT };

static struct {
    int   phase, ticks;
    bool  by_angle, by_key;     /* what asked for the turn */
    bool  for_hold;             /* the burst puts the heading right; nobody asked for a turn */
    bool  ask, ask_end;
    float coasts;               /* 3.3.0: the way a dropped turn still coasts, 0: it does not */
    bool  drops;                /* 3.3.0: the turn under way makes way for a newer order */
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
    float rolling_turns;        /* units/s2 of A + B for every count a tick the drive wheel rolls (the walk, driving law 0) */
    float pull;                 /* 3.1.2: units/s2 of A + B that rolling forward winds them up by, whatever the speed (PULL_FLIGHT); positive: it pulls to the left */
    float pull_from, pull_rate, pull_rose, pull_side; /* the straight stretch under way: A + B and the body's rate as it began; what whole ones rose by; ... */
    float pull_seen;            /* ... what the last drive showed ... */
    bool  pull_tells;           /* ... and it is to be told */
    uint16_t pull_n, pull_ticks;                      /* ... its ticks, and those of the drive's whole stretches */
    float to_go;                /* deg from the heading to the target, for a recording only */
    /* 2.3.0 */
    float curve_rate;           /* deg/s the heading that is steered to moves at */
    float arc;                  /* 3.1.0: deg an arc still has to turn (left positive); 0: none */
    float arc_rate;             /* ... deg/s its circle asks for ... */
    bool  arc_ends;             /* 3.1.2: the rate that comes off is an arc's, not a stick's curve: the course ends where it was asked, and not beyond */
    bool arc_goes;              /* ... and it rolls fast enough to go round */
    float curve_was;            /* ... and the rate of the tick before, for what its change asks of the wheels */
    bool  rocking;              /* variant 2: the wheel is to roll */
    bool  let_go;               /* this drive let its heading go */
    bool  kept;                 /* the last turn left its wheels as they were (variant 3) */
    bool  readying;             /* a drive lets its wheels down before it rolls */
    float costs_right;          /* what a sweep to the right costs, as t.costs for one to the left (2.9.2) */
    float net;                  /* deg: what the turns that were asked for have added up to since the run began (2.9.2) */
    bool  half_turn;            /* the turn under way is a half turn of the laws 1 to 3: it keeps LET_BACK */
    bool  piece;                /* 2.9.3: the sweep under way is the turn's last small one: nothing beyond, nothing let down after it */
    uint8_t pieces;             /* ... and so many were made in this turn */
    int   ready_ticks;
    bool  full;                 /* steering with a drive variant 1 to 3, and a wheel is as fast as it may get */
    uint8_t asks_more;          /* ticks a wheel at its limit was asked for more while steering */
    bool  spent;                /* ... or is to stop: its wheels are spent */
    bool  flight;               /* rolling_turns began anew for the variants (STEER_FLIGHT) */
    float arc_way;              /* variant 2 of the turns: the way this turn rolls, once chosen */
    bool  rolled;               /* variant 2: this turn has had its roll */
    bool  floor;                /* grip and creep began anew for the variants (GRIP_FLIGHT) */
    float next_way;             /* +1: the next drive is expected forward, -1: back (after a drive: the other way; after a turn: forward) */
    /* 2.5.0 */
    float course;               /* deg: the heading the run is to have: where he let go, and every turn by angle since */
    bool  own;                  /* this turn by angle is the law's own: it puts the heading back on the course */
    bool  loose;                /* a turn by key, or one he ended: the course is where the body comes to rest */
    bool  stands;               /* the run has begun */
    bool  calming;              /* standing, the wheels are let down */
    float ready_at;             /* 3.1.2: ... or for wheels brought to just this A + B, signed (ready_set) */
    bool  ready_set, hurries;   /* (hurries: the let-down goes as fast as for a turn's) */
    float lets_to;              /* 2.7.0: not 0: in this tick a drive by distance asks for wheels let down to this (A + B, either way) */
    float trimmed;              /* A + B the standing trim has used since the last move */
    int   off_ticks, again;
    uint8_t vain;               /* sweeps of its own, one after the other, that did not arrive */
    /* 2.6.0 */
    bool  quick;                /* this wind-up is as fast as the standing tyre holds, and the gyro watches */
    float holds;                /* units/s of A + B this floor's standing tyre holds: learned, and kept */
    float wind_now;             /* units/s this wind-up goes at */
    float pace, ramp;           /* ... at most, and the seconds in which it comes on and goes off */
    float goes;                 /* deg/s the body goes with the push, smoothed */
    float crept;                /* deg the body crept back for a unit let down after a turn: learned */
    float costs;                /* what a sweep cost the wheels, as a share of what the law's own tyre says: learned from every whole sweep */
    float est;                  /* A + B this sweep should cost by that */
    bool  rolled_in;            /* the drive wheel rolled while it swept: what that sweep cost says nothing of a standing one */
    float eased, eased_s;       /* the share of its speed it went at, summed over the seconds it wound */
    /* 2.7.0 */
    float drift;                /* counts a tick: the drive wheel's speed, smoothed over a quarter of a second */
    uint8_t held_n;             /* ticks on end the body has not followed its sweep */
    bool  held;                 /* a sweep was held by something: control.c is told once (turn_held) */
    float held_turned, held_left; /* deg it had turned by then, and had still to go (left positive) */
    uint8_t moment;             /* for the black box, once */
    uint8_t note;
    float note_a, note_b;       /* (note_b: 3.9.1, the ring's notes only) */
    uint8_t arc_cm;             /* 3.1.0, command 67 02 RR: cm an arc's circle is to have; 0: as the turning law has it (60, 30, 15) */
    bool arc_whole;             /* ... the last arc of this radius went round as far as it was asked, half a turn or more */
    bool arc_cut;               /* this arc was ended early: its wheels were spent */
    float arc_asked;            /* deg this arc was asked for, all in all */
    float half_at, half_spent, straight, straight_due; /* 3.8.0, set 9, rounds: deg turned at which this half round ends, what A + B had spent as the first began, s of its straight left and due */
    bool  tight;                /* 3.8.0: the arc goes round tighter than told */
    float owed;                 /* 3.3.0: deg an arc could not make because its wheels were spent: made on the spot once the drive is over */
    int16_t queue[8];           /* 3.8.0, set 9: tenths of a deg, the arcs of a path that wait for the arc under way (ARC_QUEUE) */
    uint8_t queued;
    float carried;              /* 3.7.0, set 8: ... or, when the next arc is ordered first, taken into that one (CT-62) */
    bool  owes;                 /* ... that turn is under way */
} t;

static void eight_forget(void); /* 3.9.0, set 10: the endless eight, below */
void turn_init(void)
{
    memset(&t, 0, sizeof t);
    eight_forget();
    t.coast = 0.09f;
    t.grip = 1.0f;
    t.rolling = 150.0f;
    t.creep = t.gentle = 1.0f;
    t.margin = SW_MARGIN;
    t.rolling_turns = STEER_ROLLING;
    t.pull = PULL_FLIGHT;
    t.holds = HOLD_FLIGHT;
    t.costs = t.costs_right = COSTS_FLIGHT;
    t.crept = WIND_CREEP;
#if FW_LETDOWN_MOST
    t.extra_most = (float)FW_LETDOWN_MOST;
#endif
}

bool control_turning(void) { return t.by_angle || t.by_key || t.ask; }
bool control_arcs(void) { return t.arc != 0.0f; }
bool turn_arc_goes(void) { return t.arc_goes; }
bool turn_arc_tight(void) { return t.tight && t.arc != 0.0f; }

/* 3.1.0 (F20; the chief of staff's advice: "radius step by step, each only after the one before held. The research robot's standard circle is 50 cm
   at 0.2 m/s; below 30 cm nobody has shown it"). Command 67 02 RR: the radius of the arcs to come, ARC_CM_LEAST to ARC_CM_MOST cm, or 0 for the turning
   law's own. A tighter one than it has is taken only after an arc of the one it has went round whole: otherwise it keeps the one it has, and says so
   (NOTE_ARC: ten times the radius it has now, and 1 more if that is the one asked for). A wider one, and 0, are taken at any time. RAM.
   3.1.1 (F21): the ladder begins at ARC_CM_FIRST, which the owner's landing has room for: that one and wider ones need no arc before them. */
#define ARC_CM_FIRST 45u
static uint8_t arc_cm_now(void) { static const uint8_t law[TURN_VARIANTS] = {255u, 60u, 30u, 15u}; return t.arc_cm != 0u ? t.arc_cm : law[variant_turn()]; }
bool control_arc_radius(uint8_t cm)
{
    if (cm != 0u && (cm < ARC_CM_LEAST || cm > ARC_CM_MOST)) { return false; }
    /* 3.4.0 (F25), the set that rides: the asked radius at once. (Flight 9: 20 and 15 cm were asked for, 30 was kept and 44 to 64 driven; the owner: "that rule may go".) */
    const bool taken = cm == 0u || cm >= ARC_CM_FIRST || cm >= arc_cm_now() || t.arc_whole || set_rides();
    if (taken) { if (cm != t.arc_cm) { t.arc_whole = false; } t.arc_cm = cm; }
    t.note = NOTE_ARC;
    t.note_a = 10.0f * (float)arc_cm_now() + (taken ? 1.0f : 0.0f);
    return true;
}

bool turn_own(void) { return t.by_angle && t.own && !t.ask; }

float turn_course(void) { return t.course; }

void turn_course_by(float deg) { t.course += deg; if (!t.loose) { t.target = t.course; } }

void turn_expects(float way) { t.next_way = way; }
bool turn_calms(void) { return t.calming; }
void turn_calm_to(float to) { t.lets_to = to; }
void turn_ready_at(float at) { t.ready_at = at; t.ready_set = true; }
float turn_pull(void) { return t.pull; }
bool turn_pull_note(uint8_t *what, int16_t *a, int16_t *b)
{
    if (!t.pull_tells) { return false; }
    t.pull_tells = false;
    *what = NOTE_PULL;
    *a = (int16_t)fw_round(10.0f * t.pull_seen);
    *b = (int16_t)fw_round(10.0f * t.pull);
    return true;
}

bool turn_held(float *turned, float *left)
{
    const bool was = t.held;
    t.held = false;
    *turned = t.held_turned;
    *left = t.held_left;
    return was;
}

/* A + B with which the drive that is expected next has most to spend. */
/* +1: rolling forward speeds A + B up. Without the cable it does (flights 1 and 2: 7 units a second); what a run has learned since goes first. */
float turn_winds(void) { return t.pull >= 0.0f ? 1.0f : -1.0f; }


float turn_strayed(void) { return t.steering ? fabsf(t.strayed) : 0.0f; }
float turn_beside(void) { return t.strayed; }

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
float turn_arc_rate(void) { return t.steering && t.arc != 0.0f ? t.arc_rate : 0.0f; }
float turn_arc_way(void) { return t.arc > 0.0f ? 1.0f : t.arc < 0.0f ? -1.0f : 0.0f; }
float turn_arc_left(void) { return fabsf(t.arc_asked) >= 360.0f || turn_eight() ? 360.0f : fabsf(t.arc); } /* (3.9.0: and so is a circle of the endless eight, which is a lead short of one) */ /* (a full circle is a circle to its end: the plan is ahead of the body there) */
bool turn_arc_next(void) { return t.queued != 0u; }
float turn_arc_radius(void) { return 57.29578f / (t.arc_cm != 0u ? ARC_CM_PER_COUNT / (float)t.arc_cm : ARC_PER_COUNT[variant_turn()]); }

void turn_box(control_box_t *box)
{
    box->phase = (uint8_t)t.phase;
    box->to_go_deg = (int16_t)fw_round(clampf(t.to_go, 127.0f));
    box->steering_x100 = (int16_t)fw_round(100.0f * (variant_drive() != 0u ? t.pull : t.rolling_turns));
    if (t.moment != 0u) { box->moment = t.moment; box->moment_sub = t.moment != BB_KIND_ARC ? variant_turn() : t.arc < 0.0f ? 1u : 0u; }
    if (t.note != 0u) { box->note = t.note; box->note_a = (int16_t)fw_round(clampf(t.note_a, 32000.0f)); if (t.note == NOTE_RING || t.note == NOTE_RING_ROUND) { box->note_b = (int16_t)fw_round(clampf(t.note_b, 32000.0f)); } }
    t.moment = t.note = 0;
}

/* 2.3.0: the wheels are as fast as a fast drive may wind them. Then a wheel is braked by its motor for 5 units/s2 and not only from 30: the balance
   sideways speeds a pair up that turns the same way (LETDOWN_SLACK in control.c), by 40 units/s2 at 0.3 m/s, past any limit this law sets (F7). */
bool turn_full(void) { return t.full; }
bool turn_firm(void) { return t.phase == BURST || t.steering || t.phase == SWEEPING || t.phase == EASING; }
bool turn_sweeps(void) { return t.phase == SWEEPING || t.phase == EASING; }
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

/* 3.3.0: units, a wheel: from YIELDS_AT less YIELDS_OVER on the heading of a drive gives way, wholly at YIELDS_AT */
#ifndef YIELDS_AT
#define YIELDS_AT   76.0f
#endif
#ifndef YIELDS_OVER
#define YIELDS_OVER 20.0f
#endif
#ifndef YIELDS_GAIN
#define YIELDS_GAIN 5.0f    /* 1/s */
#endif

#ifndef ANS_SWEEP
#define ANS_SWEEP   45.0f   /* 3.3.0: deg */
#endif
/* 3.3.0: standing with nothing asked, wheels beyond ANS_CALM of A + B are let down at ANS_LETS units a second (the tyre holds 66 in the model, 102 were flown),
   so that the next order finds room. (The other sets: beyond 115, at 16.) */
#ifndef ANS_CALM
#define ANS_CALM    60.0f
#endif
#ifndef ANS_LETS
#define ANS_LETS    45.0f
#endif

#ifndef ANS_FIRST
#define ANS_FIRST   0       /* (1: its first sweep is made at once with what the wheels have; the turn begins 0.2 s sooner in the slowest tenth and a full turn takes 28 per cent longer) */
#endif
#ifndef ANS_WHOLE
#define ANS_WHOLE   100.0f  /* deg: what is left of a longer turn after its first sweep is wound up for in one, as ever: it is over sooner */
#endif
#ifndef ANS_ROUND
#define ANS_ROUND   1500.0f /* deg/s x counts a tick: 2 deg of lean */
#endif
#ifndef ANS_SLIDES
#define ANS_SLIDES  0.05f
#endif
#ifndef DROP_ENDS
#define DROP_ENDS   10.0f  /* deg/s: slower than this the dropped turn is over */
#endif
#ifndef ANS_ARC_STANDS
#define ANS_ARC_STANDS   15.0f   /* units of A - B an arc leaves free for each degree it leans */
#endif
#define ANS_ARC_FULL    110.0f  /* the reaction wheels' first stop (SF-3) */
#ifndef ANS_ARC_FROM
#define ANS_ARC_FROM 16.0f
#endif
#ifndef LEAN_ARC_STANDS
#ifndef LEAN_ARC_STANDS9
#define LEAN_ARC_STANDS9 7.0f  /* 3.8.0, set 9, the arc of a limit run (69 02) and rounds: of 48 simulated circles to the left 37 came round whole where 11 left 30; to the right 11 fell where 11 left 7 */
#endif
#define LEAN_ARC_STANDS 11.0f  /* 3.7.0, set 8: units of A - B an arc leaves free for each degree it leans (ANS_ARC_STANDS: 15). The curve holds the lean and stands the body up at its end;
                                 with 15 a circle that leant 11 deg was ended after 230 deg of 360; with 8 nine of 96 eights and circles fell, with 11 four, as without the lean
                                 (simulated, flight 10's numbers, 48 robots) */
#endif
/* deg the body still turns after a turn is dropped at this rate: the wheels brake it, and the tyre does */
#ifndef DROP_COASTS
#define DROP_COASTS 0.12f
#endif
/* His stick, a wall, the end of a run: what an arc still owed is not made any more. */
#define ARC_QUEUE 8u
/* 3.9.0, set 10 (CT-69): THE ENDLESS EIGHT. The owner, F30: "A circle to the left winds A + B one way (0.20 a degree), one to the right the other way (0.28). So
   circles in turn, along the landing, keep the purse balanced: lean without a stop for minutes. Plan it as one path, correct left against right from lap to lap by
   the purse really spent, and raise the lean by half a degree a lap until told to stop or the body says no."
   No new frame tells it. Two full circles asked one way and the other are one eight, as under set 9 (the path's queue). A THIRD full circle asked while the first
   still goes round means: on and on. From then the firmware itself lets the other circle wait behind each one, EIGHT_LAPS laps at most; "come home", a direction,
   command 11, a stop, the drive's end and the fence end it as they end any arc, and so does an arc that its wheels cut short.
   ONE PATH. The figure has one fixed point: the crossing, where the first circle ended. Each circle after it begins there and goes round at its radius; once it has
   turned EIGHT_HOMES_FROM deg, what is left of it is the angle between its course and the line to the crossing: it homes on the crossing, slower as that angle
   closes, and ends as it faces it. Then it rolls straight on until it has passed the crossing by the tail of the next circle, and that circle begins. So every lobe
   closes on the same point whatever the hand-over from lean to lean costs in way (three eights on end by the queue alone walked 24 cm a lap, simulated), and a lobe
   that is led in and out so turns less than 360 deg (a lemniscate's lobes turn 270).
   LEFT AGAINST RIGHT. Rolling, the tyre pulls the heading one way all the time (flown, flight 13: a circle to the left 0.20 units of A + B a degree, one to the
   right 0.28), so two circles of the same angle leave the purse out by the pull times the lap's time, whatever their speeds. What balances it is the angle: the
   kind of circle that winds the purse the way it is out begins further past the crossing (a longer tail), so it turns less before it faces the crossing again; the
   eight then turns slowly round its crossing, as fast as the tyre pulls. At every lap's end the middle of the purse's swing is read (A + B at the lap's two
   crossings): the tail grows by EIGHT_DRIFT counts for each unit the middle moved in the lap and by EIGHT_MIDDLE for each unit it is from nothing.
   THE LEAN. It is told (as a limit run tells it: the circle gets faster, and tighter, until it leans so): EIGHT_LEAN_LEAST in the first lap, half a degree more each
   lap, up to 12 deg, or to what a limit run told (69 02 VV). The body says no when a reaction wheel came within EIGHT_WHEEL of its stop in the lap, or the lean it
   reached stayed EIGHT_SHORT behind what was told: then the lean goes back a degree and stays.
   When the eight ends by itself (its laps are flown, the purse has no room for the next circle, its wheels cut a circle short) the drive it is part of ends
   there too: it brakes and stands (control.c). */
#define EIGHT_LAPS       40u
#define EIGHT_HOMES_FROM 170.0f    /* deg a circle has turned before it homes on the crossing */
#define EIGHT_NEAR       900.0f    /* counts (6 cm): nearer to the crossing than this the line to it says nothing: the circle ends by the angle it had left */
#define EIGHT_OUT        0.3f      /* s: the rate comes off so as the angle to the crossing closes */
#define EIGHT_TAIL       300.0f    /* counts: a circle begins 2 cm past the crossing (before it, the crossing may lie inside the circle, and no line from the circle faces it), ... */
#define EIGHT_TAIL_MOST  600.0f    /* ... or so much further at most, for the purse (4 cm: the figure reaches 2 radii and its tail from its crossing, and the landing is 60 cm to a side) */
#define EIGHT_LOST       430.0f    /* deg: a circle that has turned so far has not found the crossing: the figure ends */
#define EIGHT_PULLS      900.0f    /* counts of tail at first for each unit/s the tyre pulls A + B by, as the drives before learnt it */
#define EIGHT_WAITS      300u      /* ticks: the longest it rolls straight on for a tail */
#define EIGHT_DRIFT      75.0f     /* counts of tail for each unit of A + B the middle of the swing moved in a lap */
#define EIGHT_MIDDLE     15.0f     /* ... and for each unit it is from nothing */
#define EIGHT_ASKS       420.0f    /* deg asked of each circle: it ends by the crossing, not by this */
#define EIGHT_LEAN_STEP  0.5f      /* deg a lap */
#define EIGHT_LEAN_LEAST 4.5f      /* deg: the first lap's */
#define EIGHT_LEAN_MOST  12.0f     /* deg, with no limit run */
#define EIGHT_WHEEL      66.0f     /* units: a wheel beyond this in a lap, and the body says no (the rules cut an arc at 84) */
#define EIGHT_SHORT      2.5f      /* deg */
#define EIGHT_ROOM       160.0f    /* units of A + B: so far a circle may take the purse (two wheels at 80, under the 84 that cut an arc) */
#define EIGHT_TIGHT      38.0f     /* counts a tick (0.5 m/s): a lean that the radius asked would need more speed than this for is flown tighter (15 cm: from 10 deg on) */
static struct {
    bool on, endless, no, over; /* over: it ended by itself, and the drive has not been told yet */
    bool stops;                 /* ... and it still brakes: the fence judges it by the figure's place until it stands */
    bool tails;                 /* the circle under way still rolls straight on, for its tail */
    uint8_t laps, crossings, kind, more; /* kind: of the circle under way; more: the kind that winds A + B up */
    float way;                  /* the first circle's, +1 or -1 */
    float lean, most;
    float at[2];                /* the crossing, counts from home */
    float turned;               /* deg the circle under way has turned */
    float tail;                 /* counts: > 0 the kind `more` begins so far past the crossing, < 0 the other kind */
    float purse, middle;        /* A + B at the crossing before; the middle of the last lap's swing */
    float spent[2];             /* what each circle of the lap took */
    float wheel, leant;         /* in this lap: the fastest reaction wheel, the sum of the lean */
    uint16_t ticks, waited;
} eight;
static bool ring_on(void);
bool turn_eight(void) { return eight.on || ring_on(); } /* (3.9.1, set 11: the ring counts as the eight does: a figure with no end of its own) */
uint8_t turn_eight_laps(void) { return eight.on ? eight.laps : 0u; }
/* deg the circle under way is told to lean; 0: as its radius asks. `most`: what the run allows. */
float turn_eight_lean(float most)
{
    eight.most = most;
    return (eight.on || eight.endless) ? fminf(most, eight.lean) : 0.0f;
}
static float eight_per_count(void) { return t.arc_cm != 0u ? ARC_CM_PER_COUNT / (float)t.arc_cm : ARC_PER_COUNT[variant_turn()]; }
/* counts a tick at which the circle's own radius leans as the eight is told: it gets no faster than that (a circle wider than it was asked has no room). A lean
   that would need more than EIGHT_TIGHT is flown tighter than asked, at the speed the wheel has, as a limit run's told circle is. 0: no eight. */
float turn_eight_speed(void)
{
    if (!(eight.on || eight.endless) || eight.lean == 0.0f) { return 0.0f; }
    const float told = 0.0174533f * fminf(eight.most, eight.lean);
    return sqrtf(told * (1.0f + 0.3333f * told * told) / (ARC_LEAN * eight_per_count() * 200.0f));
}
static void eight_ends(void) { eight.on = eight.endless = false; }
static void eight_forget(void) { memset(&eight, 0, sizeof eight); }
static bool ring_disc(float *x, float *y, float *reach);
/* The eight's place, for the fence (control.c): its crossing, counts from home, and how far from it the figure reaches. False: no eight. */
bool turn_eight_disc(float *x, float *y, float *reach)
{
    if (ring_disc(x, y, reach)) { return true; } /* 3.9.1, set 11: the ring: its centre, its radius and what it may be off it */
    if (!eight.on && !eight.stops) { return false; }
    *x = eight.at[0]; *y = eight.at[1];
    *reach = 2.1f * turn_arc_radius() + EIGHT_TAIL + fabsf(eight.tail) + 450.0f;
    return true;
}
/* true once: the endless eight has ended by itself, and the drive it was part of ends with it (control.c) */
static bool ring_over(void);
bool turn_eight_over(void) { const bool over = eight.over || ring_over(); eight.over = false; return over; }
void turn_eight_seen(float out[6]) { out[0] = eight.tail; out[1] = eight.middle; out[2] = eight.lean; out[3] = (float)eight.laps; out[4] = (float)eight.crossings; out[5] = eight.no ? 1.0f : 0.0f; } /* (for the tests) */
/* The figure begins: its crossing is where the wheel is. */
static void eight_begins(const view_t *v, float way)
{
    eight.on = true;
    eight.way = way;
    eight.purse = v->common;
    eight.at[0] = v->place_x; eight.at[1] = v->place_y;
    eight.more = way > 0.0f ? 1u : 0u; /* a circle to the left takes A + B down */
    eight.tail = clampf(EIGHT_PULLS * alg_pull(), EIGHT_TAIL_MOST);
    eight.kind = 0u; eight.tails = false; eight.turned = 0.0f;
}
/* A circle has ended and the next of the path is taken from the queue: what is asked of it, deg. 0: the figure is over. */
static float eight_next(const view_t *v, float deg)
{
    if (!set_ten() || !eight.endless || fabsf(deg) < 359.0f) { return deg; }
    const float sign = deg > 0.0f ? 1.0f : -1.0f;
    if (t.arc_cut) { eight_ends(); eight.over = eight.stops = true; t.queued = 0u; return 0.0f; } /* its wheels cut the circle short: the figure is broken, and ends */
    if (!eight.on) { eight_begins(v, -sign); }
    const uint8_t kind = sign * eight.way < 0.0f ? 0u : 1u; /* 0: a circle of the first kind has ended */
    const float before = eight.purse;
    eight.spent[kind] = v->common - before;
    eight.purse = v->common;
    if (eight.crossings < 250u) { eight.crossings++; }
    { /* The purse is at its ends at the crossings. Where the circle to come would take it beyond EIGHT_ROOM (what the last of its kind took, or as much as
         this one), the figure ends here, upright at its crossing, and not in the middle of a circle that its wheels cut short (simulated: cut so, a wheel ran
         to 97 in the middle and 106 at most, where the stop is 110). */
        const float next = v->common + (eight.crossings >= 2u ? eight.spent[1u - kind] : -eight.spent[kind]);
        if (fabsf(next) > EIGHT_ROOM || fabsf(v->common) > EIGHT_ROOM) {
            eight_ends(); eight.over = eight.stops = true; t.queued = 0u;
            t.note = NOTE_EIGHT; t.note_a = -(100.0f * (float)eight.laps + 2.0f * eight.lean);
            return 0.0f;
        }
    }
    if (kind == 1u) { /* a lap is over */
        const float leant = eight.ticks != 0u ? eight.leant / (float)eight.ticks : 0.0f, middle = 0.5f * (before + v->common);
        /* left against right: by where the middle of the swing is, and by how far it moved in this lap */
        eight.tail = clampf(eight.tail + EIGHT_MIDDLE * middle + (eight.laps != 0u ? EIGHT_DRIFT * (middle - eight.middle) : 0.0f), EIGHT_TAIL_MOST);
        eight.middle = middle;
        if (eight.laps < 250u) { eight.laps++; }
        if (eight.wheel > EIGHT_WHEEL || leant < eight.lean - EIGHT_SHORT) { if (!eight.no) { eight.lean = fmaxf(EIGHT_LEAN_LEAST, eight.lean - 1.0f); } eight.no = true; }
        else if (!eight.no) { eight.lean = fminf(eight.most, eight.lean + EIGHT_LEAN_STEP); }
        t.note = NOTE_EIGHT;
        t.note_a = (eight.no ? -1.0f : 1.0f) * (100.0f * (float)eight.laps + 2.0f * eight.lean);
        eight.wheel = eight.leant = 0.0f; eight.ticks = 0u;
    } else if (eight.laps != 0u) { t.note = NOTE_EIGHT_PURSE; t.note_a = eight.middle; }
    if (eight.laps < EIGHT_LAPS && t.queued < ARC_QUEUE) { t.queue[t.queued++] = (int16_t)(-sign * 3600.0f); } /* the other circle waits behind this one */
    else { eight.endless = false; }
    eight.kind = (uint8_t)(1u - kind);
    eight.tails = true; eight.waited = 0u; eight.turned = 0.0f;
    return sign * EIGHT_ASKS;
}
/* The circle of the eight that is under way: the rate it goes round at, from what its radius and its lean ask (`round`). */
static float eight_steers(const view_t *v, float way, float round)
{
    float sine, cosine;
    const float faces = t.course - v->place_faces; /* its course, as the place counts it */
    fw_sincos(faces, &sine, &cosine);
    const float dx = eight.at[0] - v->place_x, dy = eight.at[1] - v->place_y;
    if (eight.tails) {
        const float tail = EIGHT_TAIL + (eight.kind == eight.more ? fmaxf(0.0f, eight.tail) : fmaxf(0.0f, -eight.tail));
        if (dx * cosine + dy * sine <= -tail || ++eight.waited > EIGHT_WAITS) { eight.tails = false; }
        else { return 0.0f; }
    }
    eight.turned += fabsf(t.curve_rate) * DT;
    if (eight.turned > EIGHT_LOST) { t.arc_cut = true; t.arc = way * 0.5f; return round; } /* (as an arc that was cut: the figure ends) */
    if (eight.turned > EIGHT_HOMES_FROM && !t.arc_cut) {
        if (dx * dx + dy * dy > EIGHT_NEAR * EIGHT_NEAR) {
            float to = way * (57.29578f * fw_atan2(dy, dx) - faces);
            to -= 360.0f * (float)fw_round(to * (1.0f / 360.0f));
            if (to < -90.0f) { to += 360.0f; }
            t.arc = way * fmaxf(0.5f, to);
        }
        round = fminf(round, ARC_RATE_LEAST + fabsf(t.arc) / EIGHT_OUT);
    }
    return round;
}
/* 3.9.1, set 11 (CT-73): THE RING. The owner, F32: "one path without a stop: rounds on a large circle, then a change of direction through its middle (an S of two
   half circles), rounds the other way, and so on. ... The purse decides how many rounds each way ... It learns the real price round by round and keeps the circle
   round and in its place."
   No new frame tells it. Full circles asked the same way add up to one arc, as ever; under set 11 the THIRD of them, asked while a drive by distance rolls, means:
   the ring, on and on, beginning that way round. "Come home", a direction, command 11, a stop, the drive's end and the fence end it as they end any arc, and so
   does an arc that its wheels cut short.
   ITS PLACE. Where the third circle is asked the wheel rolls straight on for RING_LEAD, so that it has its speed and the app knows where the figure lies: the
   circle touches the drive's line there, its centre one radius to the side it turns to. The centre stays where it is, in the counts of the way home.
   ROUND. Every tick the wheel's place is held against the circle under way: the course is to point along the circle, and inwards by RING_IN for each count
   the wheel is outside it (outwards inside it); what the course is off that, it turns at RING_TURNS a second, RING_STEER at most, beside the rate the circle
   itself asks for at the speed the wheel has. So what a lean that comes late, a tyre that scrubs or a push costs in way is steered back, and the figure does
   not walk (the eight of 3.9.0 homed on one point a lap; rounds by the queue alone walked 24 cm a lap).
   THE PURSE. Going round one way takes A + B one way, the other way gives back (flown, flight 13, at 0.4 m/s: 0.20 units a degree to the left, 0.28 to the
   right; simulated, 45 cm at 0.4 m/s: 0.22 and 0.47, where a whole round to the right is more than the purse holds). So the purse decides in every tick,
   not round by round: the robot keeps what a degree costs each way (read over the stretch it has gone round that way, from 90 deg on; half of the new reading
   at the stretch's end; RING_PRICE until a way has one), and changes direction as soon as A + B, on the side this way takes it to, is within what the S
   takes of RING_ROOM. What the S takes is learnt too: its first half goes the same way round, twice as fast, and the body's own turning is held in the
   wheels meanwhile (simulated: 56 units from a stretch to the left, more than 110 from one to the right); the most A + B went beyond where the S began is
   kept for each way (the larger of the new reading and the mean with the old one), and RING_S_COSTS times the price of its 180 deg and RING_S_HOLDS until
   then. After RING_EACH rounds one way it changes too. A whole round is told (note 40).
   THE S. From where that is decided, anywhere on the ring: half a circle of half the radius, the same way round, to the centre; there half a circle of half
   the radius the other way round, out to the ring on the far side; then round the other way. The second half is begun RING_S_LEADS s early, since the lean
   takes its time to come over.
   ITS SPEED. RING_SPEED, or what the dial DIAL_SPRINT tells (to 50 counts a tick: 0.66 m/s), but no faster than a lean of RING_LEAN and a rate of RING_RATE
   allow on the circle under way; in the round before an S and in the S, on half the radius. It changes by what an arc's speed may (the dial DIAL_ARC_UP).
   When it ends by itself (RING_ROUNDS are flown, its wheels cut it short) the drive it is part of ends there too, as the eight's does. */
#define RING_LEAD       4510.0f   /* counts (30 cm) */
#define RING_SPEED      38.0f     /* counts a tick (0.5 m/s) */
#define RING_LEAN       11.0f     /* deg */
#ifndef RING_RATE
#define RING_RATE       110.0f    /* deg/s: the S's half circles are flown no faster (simulated, rings of 35 cm: 25 of 32 robots flew 5 rounds on end within 3 cm, 17 with 160; of 30 cm 14 and 6) */
#endif
#ifndef RING_IN
#define RING_IN         0.005f    /* deg the course points inwards for each count outside the circle: 7.5 deg for 10 cm */
#endif
#define RING_IN_MOST    35.0f     /* deg */
#ifndef RING_TURNS
#define RING_TURNS      1.0f      /* 1/s */
#endif
#define RING_STEER      70.0f     /* deg/s */
#ifndef RING_ROOM
#define RING_ROOM       135.0f    /* units of A + B: two wheels at 68 (the rules cut an arc at 84, and earlier where it leans: 220 less 11 for each degree) */
#endif
#define RING_PRICE      0.15f     /* units a degree */
#define RING_PRICED     180.0f     /* deg of a stretch before its price is read */
#define RING_S_COSTS    1.5f      /* times the price of 180 deg: what an S takes, until one was flown ... */
#define RING_S_HOLDS    20.0f     /* ... and units more */
#define RING_ROOM_TIGHT 155.0f    /* units of A + B: ... and a ring with no S goes round until two wheels are at 78 */
#define RING_TIGHT_SPARE 5.0f     /* units of A + B: a ring with no S leaves where it faces along its line if half a round more came this near to where the law cuts its arc */
#define RING_OUT_TURNS  0.45f     /* of the angle an arc that is cut still has: so much it does turn before the drive has braked (simulated: cut 55 deg before it faced along its line, it stood 30 deg short of that, 10 cm outside its circle) */
#define RING_S_FROM     30u       /* cm: a ring of this radius or more changes its direction through its middle */
#define RING_EACH       12u       /* rounds one way at most */
#define RING_ROUNDS     250u
#define RING_REACH      450.0f    /* counts (3 cm): so far off its circle the fence counts on it */
#define RING_PRICE_MOST 0.6f      /* units of A + B a degree: a price is never taken as more */
#ifndef RING_SPEED_CALMS
#define RING_SPEED_CALMS 0.01f    /* a tick: half a second */
#endif
#ifndef RING_LEANS_IN
#define RING_LEANS_IN   0.35f     /* s */
#define RING_ON         1500.0f   /* counts (10 cm): a change of direction begins only within this of the circle's rim (with 6 cm the wheels of 9 of 32 rings of 30 cm were spent while they waited for it, for 2) */
#endif
#ifndef RING_S_LEADS
#define RING_S_LEADS    0.6f      /* s: the S's second half is begun so early (simulated: begun 0.3 s early the wheel was 22 cm off that half, with 0.6 s 4) */
#endif
#ifndef RING_OUT_LEADS
#define RING_OUT_LEADS  0.4f      /* s: ... and the ring after it so early (begun at the S's end it went 10 cm inside the ring: the lean of the half circle takes its time to halve) */
#endif
static struct {
    bool leaves;                /* "come home" was asked: it leaves where it next faces along its line towards home */
    bool on, over, stops, begun, last; /* over: it ended by itself, and the drive has not been told yet; stops: ... and it still brakes; begun: the first round goes; last: an S follows this round */
    uint8_t part;               /* a ring with no S: which half of its round it is in, counted from where it faces along the line it came on */
    uint8_t phase, each, rounds, tells; /* phase: 0 rounds, 1 the S's first half, 2 its second; each: rounds this way; tells: the second note of a round is owed */
    bool priced[2];
    float stretch, stretch_purse; /* deg gone round this way since the S, and A + B where that began */
    float s_takes[2], s_from, s_most; bool s_known[2]; uint8_t s_kind; /* what the S after a stretch to the left and to the right takes; in the S under way: A + B where it began and the most beyond it, counted that stretch's way */
    float way;                  /* of the rounds: +1 to the left */
    float at[2], from[2], dir[2]; /* the centre; where it was asked and the drive's line there (counts and a unit vector, as the place counts) */
    float out[2];               /* the unit vector from the centre to where the S began */
    float angle, around;        /* deg: where the wheel was round the circle under way a tick ago; how far it has gone round in this round */
    float purse, price[2];      /* A + B at the round's beginning; units a degree going round to the left and to the right takes (signed) */
    float faces;                /* deg: the line it came on, as the place counts its angles */
    uint8_t home;               /* the part of a round in which it faces home along that line: 1 (its half) if it came on away from home, 0 (a round's end) if it came towards it */
    float apart;                /* a ring with no S: |A - B| where it last faced along its line */
    float off, leant;           /* in this round: counts the wheel was off the circle at most, the sum of the lean */
    uint16_t ticks;
    float speed;                /* counts a tick: the drive wheel's speed, smoothed */
    float s_at;                 /* A + B as the S began */
    float told_a, told_b, now;  /* (now: counts off the circle under way, for the tests) */
} ring;
bool turn_ring(void) { return ring.on; }
bool turn_ring_stops(void) { return ring.stops && !ring.on; }
void turn_ring_leaves(void) { if (ring.on) { ring.leaves = true; } }
static float ring_wrapped(float deg) { return deg - 360.0f * (float)fw_round(deg * (1.0f / 360.0f)); }
static void ring_ends(void) { ring.on = false; }
static float ring_per_count(void) { return (ring.phase != 0u ? 2.0f : 1.0f) * (t.arc_cm != 0u ? ARC_CM_PER_COUNT / (float)t.arc_cm : ARC_PER_COUNT[variant_turn()]); }
/* counts a tick the ring is to roll at; 0: no ring */
float turn_ring_speed(void)
{
    if (!ring.on) { return 0.0f; }
    /* (its square root once for a radius, not in every tick: the ring's tick took 3.10 ms of 3.1, measured on the emulated chip) */
    static float kept_for, kept;
    const float per_count = ring_per_count() * (ring.phase == 0u && ring.last ? 2.0f : 1.0f), told = 0.0174533f * RING_LEAN;
    if (per_count != kept_for) { kept_for = per_count; kept = fminf(sqrtf(told * (1.0f + 0.3333f * told * told) / (ARC_LEAN * per_count * 200.0f)), RING_RATE / (per_count * 200.0f)); }
    return fminf(fminf(50.0f, dialled(DIAL_SPRINT, RING_SPEED)), kept);
}
void turn_ring_seen(float out[8]) { out[0] = ring.now; out[1] = ring.stretch; out[2] = (float)ring.phase; out[3] = ring.way; out[4] = (float)ring.rounds; out[5] = ring.price[0]; out[6] = ring.price[1]; out[7] = ring.on ? 1.0f : 0.0f; } /* (for the tests) */
/* The third full circle the same way was asked: the ring begins, that way round. */
static void ring_asked(float way)
{
    memset(&ring, 0, sizeof ring);
    ring.on = true;
    ring.way = way;
    ring.from[0] = 1.0e9f; /* (its place is taken in the next tick: a command has no view) */
    t.half_at = 0.0f; t.straight = 0.0f; t.straight_due = -1.0f;
}
/* Where the wheel is about a centre: how far, counts, and at which angle, deg. The ring's rounds and its steering ask this of the same centre in the same tick:
   it is computed once (an arctangent and a square root less in every tick of a ring; the same numbers, bit for bit). */
static struct { float px, py, cx, cy, far, deg; bool have; } ring_polar_kept;
static void ring_polar(const view_t *v, const float centre[2], float *far, float *deg)
{
    if (!ring_polar_kept.have || ring_polar_kept.px != v->place_x || ring_polar_kept.py != v->place_y || ring_polar_kept.cx != centre[0] || ring_polar_kept.cy != centre[1]) {
        const float dx = v->place_x - centre[0], dy = v->place_y - centre[1];
        ring_polar_kept.px = v->place_x; ring_polar_kept.py = v->place_y; ring_polar_kept.cx = centre[0]; ring_polar_kept.cy = centre[1];
        ring_polar_kept.far = sqrtf(dx * dx + dy * dy);
        ring_polar_kept.deg = 57.29578f * fw_atan2(dy, dx);
        ring_polar_kept.have = true;
    }
    *far = ring_polar_kept.far; *deg = ring_polar_kept.deg;
}
static float ring_round_at(const view_t *v, const float centre[2]) { float far, deg; ring_polar(v, centre, &far, &deg); return deg; }
/* Every tick of its arc, before the arc's own rule: where the figure is, and what comes next. */
static void ring_turns(const view_t *v)
{
    if (t.arc_cut) { ring_ends(); ring.over = ring.stops = true; t.owed = 0.0f; t.owes = false; return; } /* its wheels cut it short: the figure ends, and the drive with it; a figure with no end owes nothing */
    const float radius = turn_arc_radius();
    if (ring.from[0] > 1.0e8f) {
        float sine, cosine;
        fw_sincos(t.course - v->place_faces, &sine, &cosine);
        ring.from[0] = v->place_x; ring.from[1] = v->place_y; ring.dir[0] = cosine; ring.dir[1] = sine;
        ring.faces = t.course - v->place_faces;
        ring.home = cosine * v->place_x + sine * v->place_y > 0.0f ? 1u : 0u;
        ring.at[0] = ring.from[0] + RING_LEAD * cosine - ring.way * radius * sine;
        ring.at[1] = ring.from[1] + RING_LEAD * sine + ring.way * radius * cosine;
    }
    if (ring.tells != 0u && t.note == 0u) { ring.tells = 0u; t.note = NOTE_RING_ROUND; t.note_a = ring.told_a; t.note_b = ring.told_b; }
    if (!ring.begun) {
        /* (it begins to lean RING_LEANS_IN s before the circle touches its line: the lean takes that long to come) */
        /* (by the wheel's speed as it is, not only as it is smoothed: a drive that still sped up came 5 cm late to its circle at 0.47 m/s, turned in hard and
           spiralled to the centre; whole runs, simulated) */
        if ((v->place_x - ring.from[0]) * ring.dir[0] + (v->place_y - ring.from[1]) * ring.dir[1] < RING_LEAD - RING_LEANS_IN * 200.0f * fmaxf(fabsf(v->drive_calm), fabsf(v->drive))) { t.arc = ring.way * 3600.0f; return; }
        ring.begun = true;
        ring.part = 1u; /* (where it begins it faces along its line: a ring with no S whose purse has no half round ends here) */
        ring.apart = fabsf(v->opposed);
        ring.angle = ring_round_at(v, ring.at);
        ring.purse = ring.stretch_purse = v->common + t.arc_rate / KZ;
    }
    const float rest = v->common + t.arc_rate / KZ; /* the purse at rest: A + B as it would be if the body stood (what it turns at is held in the wheels: its rate / KZ) */
    const float turns = ring.phase == 2u ? -ring.way : ring.way;
    float centre[2] = {ring.at[0], ring.at[1]};
    if (ring.phase != 0u) { const float to = ring.phase == 1u ? 0.5f : -0.5f; centre[0] += to * radius * ring.out[0]; centre[1] += to * radius * ring.out[1]; }
    const float angle = ring_round_at(v, centre);
    if (ring.phase == 0u) {
        float far, at_deg;
        ring_polar(v, ring.at, &far, &at_deg);
        const float dx = v->place_x - ring.at[0], dy = v->place_y - ring.at[1], off = fabsf(far - radius);
        const float gone = turns * ring_wrapped(angle - ring.angle);
        const uint8_t kind = ring.way > 0.0f ? 0u : 1u;
        ring.around += gone;
        ring.stretch += gone;
        ring.angle = angle;
        if (off > ring.off) { ring.off = off; }
        ring.leant += fabsf(v->lean);
        if (ring.ticks < 60000u) { ring.ticks++; }
        if (ring.around >= 360.0f) { /* a round is over: told */
            const float took = rest - ring.purse;
            ring.purse = rest;
            ring.around -= 360.0f;
            if (ring.rounds < 250u) { ring.rounds++; }
            ring.each++;
            t.note = NOTE_RING; t.note_a = ring.way * (float)ring.rounds; t.note_b = 10.0f * took;
            ring.tells = 1u; ring.told_a = 0.06652f * ring.off; ring.told_b = 10.0f * ring.leant / (float)ring.ticks;
            ring.off = ring.leant = 0.0f; ring.ticks = 0u;
            if (ring.rounds >= RING_ROUNDS) { /* its rounds are flown: it ends here, as an arc that was cut */
                t.arc = ring.way * (fabsf(t.arc_rate) * ARC_OUT + 1.0f); t.arc_cut = true;
                ring_ends(); ring.over = ring.stops = true;
                return;
            }
        }
        /* the purse: what a degree this way costs, and whether the S's first half still fits */
        const float costs = clampf(ring.stretch >= RING_PRICED ? (rest - ring.stretch_purse) / ring.stretch : ring.priced[kind] ? ring.price[kind] : -ring.way * RING_PRICE, RING_PRICE_MOST);
        /* A + B, counted the way this stretch's turning takes it; and (3.9.1, whole runs) what A - B has of the faster wheel beyond what RING_ROOM leaves it.
           The law cuts an arc when the faster wheel is at ARC_WHEEL less ARC_SPENT, and that wheel is half of A + B and half of A - B: holding its lean in the
           circle wound A - B to 100 and more in some simulated robots, the law cut the ring at 50 to 90 units of A + B, in the middle of a round, ten times in a
           run of 40 minutes, and the robot braked straight on from where it faced. The ring's own purse counts both, and changes its direction or leaves first. */
        const float held = fmaxf(0.0f, fabsf(v->opposed) - (2.0f * (ARC_WHEEL - ARC_SPENT) - RING_ROOM));
        const float side = -ring.way * v->common + held;
        /* What the S takes beyond that: its first half turns on the same way at half the radius, so the body turns faster, and that is held in the wheels; and what
           half a circle costs on the rubber, and a rest. Once an S was flown from this way, what that one took. */
        const float faster = fmaxf(0.0f, fminf(RING_RATE, 2.0f * fabsf(t.arc_rate)) - fabsf(t.arc_rate)) / KZ;
        /* (A ring tighter than RING_S_FROM has no S: half circles of 12 cm and less are tighter than the body follows at the slowest an arc rolls, 0.29 m/s.
           Simulated, rings of 25 cm: the wheel came out of the S up to 14 cm off, and the wheels of 13 of 32 robots were spent. Such a ring goes round one way
           until its purse is spent, and ends there by itself, upright; the app asks for the next one the other way.) */
        const bool tight = t.arc_cm != 0u && t.arc_cm < RING_S_FROM;
        /* Where it faces along the line it came on: ahead at a round's end, back (towards home) at its half. By where the wheel is round the centre, not by the
           round it counts: after a change of direction its rounds begin elsewhere on the circle. The turn out of the arc is begun so much earlier as it takes. */
        const float out = fabsf(t.arc_rate) * ARC_OUT + 1.0f;
        float gone_round = ring_wrapped(turns * (angle - ring.faces) + 90.0f); /* deg gone since it last faced ahead */
        if (gone_round < 0.0f) { gone_round += 360.0f; }
        const uint8_t part = (uint8_t)((gone_round + RING_OUT_TURNS * out) * (1.0f / 180.0f)) & 1u;
        const bool faces = part != ring.part;
        ring.part = part;
        if (ring.leaves && faces && part == ring.home) {
            /* 3.9.1, whole runs: "come home" asked while it goes round ended the ring where it was, and the robot braked straight on as it faced, 40 to 70 cm,
               from a rim that is 20 cm from the landing's side. Asked to come home, the ring goes on to where it faces home, leaves there, and the way home
               begins once it stands (control.c). */
            t.arc = ring.way * out; t.arc_cut = true;
            t.owed = 0.0f; t.owes = false; t.queued = 0u; /* (a figure with no end owes nothing, and nothing waits behind it) */
            ring_ends(); ring.over = ring.stops = true;
            return;
        }
        const float takes = tight ? RING_ROOM - RING_ROOM_TIGHT : fminf(RING_ROOM, ring.s_known[kind] ? ring.s_takes[kind] : faster + RING_S_COSTS * 180.0f * fabsf(costs) + RING_S_HOLDS);
        if (tight) {
            /* 3.9.1, whole runs (simulated, 32 robots, 40 minutes each): a ring with no S was ended by the law that cuts an arc whose wheels are spent (where it leans
               11 deg, at 99 units of A + B: long before RING_ROOM_TIGHT), wherever it was in its round; it then brakes straight on as it faces, 40 to 70 cm, and where it
               faced a side it stood up to 16 cm beyond it, at the cardboard (5 of 32 robots). It leaves by itself, and only where it faces along the line it came
               on, ahead at a round's end and back at its half, which is where the landing is long: facing home (where the fence's doubt of the sides is
               small) if a whole round more would take its purse to the law's cut, facing away from home if half a round would. (Left facing away whenever
               half a round no longer fitted, 13 of 16 rings of 25 cm stood 40 to 70 cm further ahead, and the fence, which doubts the sides more out there,
               fetched them home.) Its first round is flown whole if half a round more fits: half a round is no circle. Which of the two faces home is by
               how it came on (ring.home): the app begins such a ring facing home, after half a turn on the spot against its way, which winds the wheels
               for it (simulated: 3, 2 and 2 rounds in the middle at 25, 20 and 15 cm, for 1). The turn out of the arc is begun so much earlier as it takes. */
            /* (the law's cut: the faster wheel, counted in `side`; and what must still stand the lean up. What A - B grew by since it last faced along its line it
               is taken to grow by again.) */
            const float grows = fmaxf(0.0f, fabsf(v->opposed) - ring.apart) * (part != 0u ? 2.0f : 1.0f);
            const float most = fminf(RING_ROOM_TIGHT, 2.0f * ANS_ARC_FULL - LEAN_ARC_STANDS * (fabsf(v->lean) + 1.0f)) - (faces ? grows : 0.0f);
            const float mine = -ring.way * v->common + fmaxf(0.0f, fabsf(v->opposed) - (2.0f * (ARC_WHEEL - ARC_SPENT) - RING_ROOM_TIGHT)); /* (as `side`, for its own room) */
            if (faces) { ring.apart = fabsf(v->opposed); }
            const bool first = ring.rounds == 0u && ring.around < 270.0f; /* (its first round is flown whole if it can be: half a round is no circle) */
            if ((faces && (mine + (part == ring.home && !first ? 360.0f : 180.0f) * fabsf(costs) + RING_TIGHT_SPARE > most || (part == 0u && ring.around > 180.0f && ring.each + 1u >= RING_EACH))) || mine > RING_ROOM_TIGHT) {
                if (part == 0u && ring.around > 270.0f && faces) { /* (the round that ends as it turns out is a round flown) */
                    if (ring.rounds < 250u) { ring.rounds++; }
                    t.note = NOTE_RING; t.note_a = ring.way * (float)ring.rounds; t.note_b = 10.0f * (rest - ring.purse);
                }
                t.arc = ring.way * out; t.arc_cut = true;
                t.owed = 0.0f; t.owes = false; t.queued = 0u;
                ring_ends(); ring.over = ring.stops = true;
                return;
            }
        }
        /* (3.9.1, whole runs: only from the rim. The S is two half circles from the rim through the centre; begun 20 cm inside the circle, after a bad entry, it
           came out 30 cm beside the ring, at the cardboard: 3 rings of about 330, simulated.) */
        if ((ring.each >= RING_EACH || side + takes > RING_ROOM) && off < RING_ON) { /* the S: half a circle of half the radius to the centre */
            ring.s_kind = kind; ring.s_from = -ring.way; ring.s_most = 0.0f; ring.s_at = v->common;
            if (ring.stretch >= RING_PRICED) { ring.price[kind] = ring.priced[kind] ? 0.5f * (ring.price[kind] + costs) : costs; ring.priced[kind] = true; }
            ring.out[0] = dx / far; ring.out[1] = dy / far;
            ring.phase = 1u;
        }
        ring.last = !tight && (ring.each + 1u >= RING_EACH || side + (360.0f - ring.around) * fabsf(costs) + takes > RING_ROOM); /* an S comes within this round: it is flown as slowly as the S */
    } else {
        /* deg still to go to this half's end, which lies on the far side of its centre from where it began (the first half), and on the far side of the ring's (the second) */
        float left = turns * ring_wrapped(57.29578f * fw_atan2(-ring.out[1], -ring.out[0]) - angle);
        if (left < -90.0f) { left += 360.0f; }
        { const float beyond = ring.s_from * (v->common - ring.s_at); if (beyond > ring.s_most) { ring.s_most = beyond; } } /* (s_from: the sign of the way the stretch took A + B) */
        if (ring.phase == 1u && left < fabsf(t.arc_rate) * RING_S_LEADS) { ring.phase = 2u; }
        else if (ring.phase == 2u && left < fmaxf(2.0f, fabsf(t.arc_rate) * RING_OUT_LEADS)) { /* out on the ring again: rounds the other way */
            ring.s_takes[ring.s_kind] = ring.s_known[ring.s_kind] ? fmaxf(ring.s_most, 0.5f * (ring.s_takes[ring.s_kind] + ring.s_most)) : ring.s_most;
            ring.s_known[ring.s_kind] = true;
            ring.phase = 0u;
            ring.way = -ring.way;
            ring.each = 0u;
            ring.around = ring.stretch = 0.0f;
            ring.angle = ring_round_at(v, ring.at);
            ring.purse = ring.stretch_purse = rest;
            ring.off = ring.leant = 0.0f; ring.ticks = 0u;
        }
    }
    t.arc = (ring.phase == 2u ? -ring.way : ring.way) * 3600.0f; /* (it has no end of its own: the arc's rule never stands it up) */
}
/* The rate it goes round at, deg/s the way of its arc: the circle's own at this speed (`round`), and what brings the wheel back onto the circle. */
static float ring_steers(const view_t *v, float way, float round)
{
    if (!ring.begun) { return 0.0f; }
    const float radius = turn_arc_radius() * (ring.phase != 0u ? 0.5f : 1.0f);
    float centre[2] = {ring.at[0], ring.at[1]};
    if (ring.phase != 0u) { const float to = ring.phase == 1u ? 0.5f : -0.5f; centre[0] += 2.0f * to * radius * ring.out[0]; centre[1] += 2.0f * to * radius * ring.out[1]; }
    float far, deg;
    ring_polar(v, centre, &far, &deg);
    const float off = far - radius;
    ring.now = off;
    const float along = deg + way * (90.0f + clampf(RING_IN * off, RING_IN_MOST));
    return fmaxf(0.0f, round + way * clampf(RING_TURNS * ring_wrapped(along - (t.course - v->place_faces)), RING_STEER));
}
static bool ring_on(void) { return ring.on; }
static bool ring_over(void) { const bool over = ring.over; ring.over = false; return over; }
/* The ring's place, for the fence (control.c): its centre, counts from home, and how far from it the figure reaches. False: no ring. */
static bool ring_disc(float *x, float *y, float *reach)
{
    if ((!ring.on && !ring.stops) || ring.from[0] > 1.0e8f) { return false; }
    *x = ring.at[0]; *y = ring.at[1];
    *reach = turn_arc_radius() + RING_REACH;
    return true;
}
void turn_owes_none(void) { t.owed = 0.0f; t.owes = false; t.carried = 0.0f; t.queued = 0u; eight_ends(); ring_ends(); }

void turn_drop(void)
{
    turn_owes_none();
    if (t.arc != 0.0f && !t.by_angle) { t.arc = 0.0f; t.ask = false; return; }
    if (!t.by_angle && !t.ask) { return; }
    t.ask = false;
    t.drops = t.by_angle && !t.own;
}

bool control_turn_by(int16_t tenths)
{
    /* 3.8.0, set 9 (CT-65; the owner, F29: "the slalom as one flowing path"; flight 12: "each turn is ordered when the last one is reported done, and until the
       body answers the wheel rolls on": 52 cm to the side where the figure needs 15). A turn ordered while an arc is under way the other way round waits for
       that arc's end and begins in the same tick; so does every order after it, in their order. The app may send a slalom's arcs one after the other as the
       drive begins. (The same way round they add up, as ever: ten circles are one arc.) The drive's end, a stop, a direction and command 11 drop what waits. */
    /* 3.9.0, set 10 (CT-69): a third full circle, asked while the first of an eight still goes round: the endless eight. (Any more of them change nothing.) */
    if (set_ten() && t.arc != 0.0f && !t.by_angle && !t.by_key && (tenths == 3600 || tenths == -3600)
        && (eight.endless || (t.queued == 1u && t.queue[0] == -tenths && t.arc * (float)tenths > 0.0f && fabsf(fabsf(t.arc_asked) - 360.0f) < 1.0f))) {
        if (!eight.endless) { eight_forget(); eight.endless = true; eight.lean = EIGHT_LEAN_LEAST; eight.most = EIGHT_LEAN_MOST; }
        return true;
    }
    /* 3.9.1, set 11 (CT-73): a third full circle the same way, asked while the arc of the first two is under way: the ring. (Any more of them change nothing.) */
    if (set_eleven() && t.arc != 0.0f && !t.by_angle && !t.by_key && t.queued == 0u && (tenths == 3600 || tenths == -3600) && t.arc * (float)tenths > 0.0f
        && (ring_on() || fabsf(fabsf(t.arc_asked) - 720.0f) < 1.0f)) {
        if (!ring_on()) { ring_asked(tenths > 0 ? 1.0f : -1.0f); }
        return true;
    }
    if (set_nine() && t.arc != 0.0f && !t.by_angle && !t.by_key && (t.queued != 0u || t.arc * (float)tenths < 0.0f)) {
        if (t.queued >= ARC_QUEUE) { return false; }
        t.queue[t.queued++] = tenths;
        return true;
    }
    if (set_rides()) { /* 3.3.0: the newest order wins */
        control_turn_takes(0.1f * (float)tenths);
        if (t.by_angle && !t.own) { t.drops = true; }
#ifndef ARC_TAKES_OWED
#define ARC_TAKES_OWED 1
#endif
        /* 3.7.0, set 8 (CT-62; the owner, F28: "a cut arc is carried into the next one, or the figure ends"): what the arc before could not make is not dropped
           by the next order. If that order becomes an arc the other way round, it is that much shorter, so that the course ends where the orders add up to. (An arc
           the same way round is not made longer by it: simulated, that cost falls. 192 slaloms: the heading beyond 20 deg of the orders' sum after 10 of 553 drives
           without the carry and 3 with it; falls 5 and 8, which is no proof either way.) */
        const float carried = ARC_TAKES_OWED && set_eight() && !t.owes ? t.owed + t.carried : 0.0f;
        turn_owes_none();
        t.carried = carried;
        t.ask = true;
        t.ask_deg = 0.1f * (float)tenths;
        return true;
    }
    return turn_begin(tenths);
}

bool turn_begin(int16_t tenths)
{
    if ((t.by_angle && !t.own) || t.by_key || t.ask) { return false; } /* 2.5.0: a sweep of the law's own makes way for one that is asked for */
    t.ask = true;
    t.ask_deg = 0.1f * (float)tenths;
    return true;
}

/* 3.8.0, set 9 (CT-65, CT-66): what the rules' circle asks for, deg/s.
   THE LEAN THAT WAS TOLD (a limit run, 69 02 VV). A circle leans by v2 / (g r), and the wheel has only the speed its room leaves: 0.46 m/s on a weak robot, where
   a circle of 15 cm leans 8 deg. So the radius told is the widest: while the speed is short of the lean that was told the circle is tighter, down to
   TIGHT_CM, and control.c makes it faster until its own radius leans so.
   ROUNDS (the owner, F29: "a PERIODIC circle that ends each round with the wheels as it began, by pumping speed and lean within the round, using the wheel's
   camber"). Turning costs A + B what the tyre does not give: less for a degree the faster it rolls. Rolling straight, the tyre's camber gives some of it
   back, to the left only and as much in a second at a crawl as at speed (the pull: 8 units/s, flown; full from PULL_FULL on). So an arc of two rounds or
   more is flown as half rounds at speed with a straight after each, rolled at a crawl (control.c) for as long as the pull needs to bring A + B back to where the first round began,
   ROUND_STRAIGHT_MOST s at most (the landing); in its last ROUND_UP s the wheel gets fast again. The straights lie where the halves end, all of them
   along the line the arc began on. No pull that pays (to the right), or the last half: no straight, and the arc makes what its wheels pay for, as ever. */
#define ROUNDS_FROM     720.0f  /* deg asked for, all in all */
#define ROUND_LOOKS     45.0f   /* deg before a half's end its straight is decided */
#ifndef ROUND_STRAIGHT_MOST
#define ROUND_STRAIGHT_MOST 10.0f /* s: 80 cm at the crawl */
#endif
#define ROUND_LOOKS_S    1.0f    /* s: for what the rest of the half round, and getting fast again, still cost */
#define ROUND_STRAIGHT_LEAST 0.8f
#define ROUND_UP        0.8f    /* s */
#define ROUND_COASTS    0.1f    /* s */
#define ROUND_PAYS      3.0f    /* units/s of A + B the pull must give */
#define TIGHT_CM        8.0f
#define TIGHT_RATE_MOST 300.0f  /* deg/s */
#ifdef FW_SIM_DEBUG
float turn_seen[6];
#endif
/* 3.9.0, set 10 (CT-70; the owner, F30: "Circles from 12 degrees on turn 20 to 50 too far: end them on target"). An arc's rate comes off with the angle that is left,
   the angle / ARC_OUT, and its lean with the rate. From a lean of 10 deg that asks the lean to come up by 17 deg/s at first, and the body does not: the course
   ended with 5 to 8 deg of lean still on, and a leaning tyre turns the body whatever its course says (simulated, told circles of 12 to 18 deg: up to 65 deg too
   far 0.8 s after the arc's end; flown, flight 13: 20 to 53). Under set 10 the rate comes off over as long as the lean it has needs to come up at
   ARC_STANDS_UP: a steep circle begins to end earlier. */
#define ARC_STANDS_UP 12.0f /* deg/s */
static float arc_out(const view_t *v) { return set_ten() ? fmaxf(ARC_OUT, fabsf(v->lean) * (1.0f / ARC_STANDS_UP)) : ARC_OUT; }
static float round9(const view_t *v, float way, float left, float rolls, float fast, float per_count, float room, float round)
{
    const float speed = fabsf(rolls);
    t.tight = false;
    if (v->arc_tan > 0.0f && speed > ARC_FROM) {
        const float own = per_count * 200.0f * speed, leans = fminf(v->arc_tan / (ARC_LEAN * speed), (ARC_CM_PER_COUNT / TIGHT_CM) * 200.0f * speed);
        if (leans > own && !(turn_eight_speed() != 0.0f && turn_eight_speed() <= EIGHT_TIGHT)) { /* (3.9.0, set 10: the eight first gets fast on the radius it was asked) */
            t.tight = true;
            round = fminf(fast * fminf(TIGHT_RATE_MOST, leans) * (v->common * way < 0.0f ? room : 1.0f), ARC_RATE_LEAST + left / arc_out(v));
        }
    }
    if (fabsf(t.arc_asked) < ROUNDS_FROM || !t.arc_goes || t.arc_cut) { t.straight = 0.0f; return round; }
    /* (counted by what is turned, not by what is left: ten rounds come as ten orders, one after the other) */
    /* (... and less what the body still turns once the straight is told, ROUND_COASTS s of its rate: without it every straight lay 16 to 18 deg across the line the
       rounds began on, a track 60 cm wide where the landing has 120: flight 13's plan, simulated) */
    const float spent = -way * v->common, to_go = t.half_at - (fabsf(t.arc_asked) - left) - ROUND_COASTS * fabsf(v->att->turn_rate);
    if (t.half_at <= 0.0f) { t.half_at = 180.0f; t.half_spent = spent; t.straight_due = -1.0f; return round; }
    if (t.straight > 0.0f) {
        t.straight -= DT;
        if (t.straight <= 0.0f) { t.straight = 0.0f; t.half_at += 180.0f; t.straight_due = -1.0f; }
        return 0.0f;
    }
    if (t.straight_due < 0.0f && to_go < ROUND_LOOKS) {
        const float pays = way * t.pull;
        t.straight_due = left - to_go >= 180.0f && pays > ROUND_PAYS ? fminf(ROUND_STRAIGHT_MOST, (spent - t.half_spent - fabsf(v->att->turn_rate) / KZ) / pays + ROUND_LOOKS_S) : 0.0f; /* (less what the body's own turning holds: it comes back as the turning ends) */
        if (t.straight_due < ROUND_STRAIGHT_LEAST) { t.straight_due = 0.0f; }
    }
#ifdef FW_SIM_DEBUG
    { extern float turn_seen[6]; turn_seen[0] = t.pull; turn_seen[1] = t.straight_due; turn_seen[2] = to_go; turn_seen[3] = t.half_at; turn_seen[4] = spent - t.half_spent; turn_seen[5] = left; }
#endif
    if (t.straight_due > 0.0f) { round = fminf(round, ARC_RATE_LEAST + fmaxf(0.0f, to_go) / ARC_OUT); }
    if (to_go <= 0.0f) {
        if (t.straight_due > 0.0f) { t.straight = t.straight_due; }
        else { t.half_at += 180.0f; t.straight_due = -1.0f; }
    }
    return round;
}
uint8_t turn_arc_straight(void) { return t.arc == 0.0f || t.half_at <= 0.0f ? 0u : t.straight <= 0.0f ? 3u : t.straight > ROUND_UP ? 1u : 2u; }

/* 3.3.0: part of an arc is still owed, or being made on the spot: the drive it was ordered in is not over for the app. */
bool turn_owes(void) { return t.owed != 0.0f || t.owes; }

bool control_turn_end(void)
{
    turn_owes_none();
    if (t.arc != 0.0f && !t.by_angle) { t.arc = 0.0f; t.ask = false; return true; } /* 3.1.0: an arc ends where it is, and the drive goes straight on */
    t.ask_end = t.by_angle || t.ask;
    return t.ask_end;
}

static void turn_over(const view_t *v, int outcome)
{
    if (t.by_angle && t.own) {
        if (outcome != REACHED) { t.again = COURSE_AGAIN << (t.vain < 4u ? t.vain : 4u); t.vain += t.vain < 200u ? 1u : 0u; }
        else { t.vain = 0; }
    } else if (t.by_angle) {
        if (outcome != REACHED) { t.rest = 0.0f; }
        t.vain = 0;
        control_event(EVENT_TURN_ENDED, 10.0f * (v->att->heading_deg - t.begun), (float)outcome, (float)t.bursts);
    }
    if (t.by_angle && !t.own) { t.next_way = 1.0f; } /* after a turn that was asked for, a drive forward is expected */
    t.by_angle = t.by_key = t.ask = t.ask_end = t.own = false;
    t.off_ticks = 0;
    t.rocking = false;
    drive_wall_forget();
}

/* 2.9.0 (CT-27): the turning law was chosen. The laws 1 to 3 begin with another cost of a sweep and a gentler wind-up than law 0: what was learnt under the
   one is not the other's. */
void turn_law(uint8_t before, uint8_t now)
{
    if ((before != 0u) == (now != 0u)) { return; }
    t.costs = t.costs_right = COSTS_FLIGHT;
    t.holds = fminf(t.holds, HOLD_FLIGHT);
}

void turn_abort(const view_t *v)
{
    turn_over(v, FAULT);
    const float coast = t.coast, grip = t.grip, rolling = t.rolling, creep = t.creep, gentle = t.gentle, margin = t.margin, turns = t.rolling_turns, pull = t.pull;
    const float holds = t.holds, costs = t.costs, costs_right = t.costs_right, crept = t.crept;
    const bool flight = t.flight, floor = t.floor;
    turn_init();
    t.holds = holds;
    t.costs = costs;
    t.costs_right = costs_right;
    t.crept = crept;
    t.flight = flight;
    t.floor = floor;
    t.coast = coast;
    t.grip = grip;
    t.rolling = rolling;
    t.creep = creep;
    t.gentle = gentle;
    t.margin = margin;
    t.rolling_turns = turns;
    t.pull = pull;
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
    float step = 2.0f * (float)v->gain[12] * (t.by_angle || t.hurries ? TURN_LETDOWN : HOLD_LETDOWN) * DT;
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
    if (eight.stops && (fabsf(v->drive_calm) < 2.0f || t.arc != 0.0f || t.by_angle)) { eight.stops = false; }
    /* 3.9.1, the ring likewise: once it stands its disc is no figure any more. (As first built the disc of a ring that had ended stayed until the next ring, and the
       fence held it against a doubt that had grown since: whole runs, simulated, "the fence" at home once a second, thirty times in a block.) */
    if (ring.stops && !ring.on && ((fabsf(v->drive_calm) < 2.0f && t.arc == 0.0f) || (t.arc != 0.0f && !t.arc_cut) || t.by_angle)) { ring.stops = false; } /* (its own turn out of the circle is an arc that was cut: that is still the ring, stopping) */
    if (eight.on) { /* 3.9.0, set 10: what a lap of the endless eight is judged by */
        const float fastest = 0.5f * (fabsf(v->common) + fabsf(v->opposed));
        eight.wheel = fmaxf(eight.wheel, fastest);
        eight.leant += fabsf(v->lean);
        if (eight.ticks < 60000u) { eight.ticks++; }
        if (t.arc == 0.0f && t.queued == 0u && !t.ask) { eight_ends(); eight.over = eight.stops = true; }
    } else if (eight.endless && t.arc == 0.0f && t.queued == 0u && !t.ask) { eight.endless = false; }
    else if (eight.endless && t.arc != 0.0f && t.arc_goes) { eight_begins(v, t.arc > 0.0f ? 1.0f : -1.0f); } /* the first circle, as the third is asked: it too ends by the crossing */
    if (t.drops) { /* 3.3.0 */
        t.drops = false;
        if (t.by_angle) {
            const bool ask = t.ask;
            const float deg = t.ask_deg, coasts = ask ? 0.0f : DROP_COASTS * v->att->turn_rate; /* (a new turn counts from where the body faced as it was ordered) */
            t.net += v->att->heading_deg + coasts - t.course;
            turn_over(v, CANCELLED);
            t.course = t.target = v->att->heading_deg + coasts;
            t.loose = false;
            t.plan = v->common;
            t.rest = clampf(v->common, KEEP_MOST);
            t.kept = true;
            enter(HOLDING);
            t.coasts = ask ? 0.0f : v->att->turn_rate > 0.0f ? 1.0f : -1.0f;
            t.ask = ask;
            t.ask_deg = deg;
        }
    }
    if (t.coasts != 0.0f) { /* where a body that coasts further than that comes to rest is its course: it is not turned back for it, and no wall holds it there */
        const float beyond = v->att->heading_deg - t.course;
        if (t.by_angle || t.by_key || t.coasts * v->att->turn_rate < DROP_ENDS) { t.coasts = 0.0f; }
        else if (t.coasts * beyond > 0.0f) { t.net += beyond; t.course = t.target = v->att->heading_deg; }
    }
    if (t.owed != 0.0f || t.owes) { /* 3.3.0: the largest part at once, the rest as there is room: here on the spot. Any newer order ends it (turn_drop, control_turn_by) */
        if (t.owes) { t.owes = t.by_angle || t.ask; }
        else if (!t.ask && (!t.by_angle || t.own) && !t.by_key && t.arc == 0.0f && !v->arcs_may && !v->busy) { t.ask = t.owes = true; t.ask_deg = t.owed; t.owed = 0.0f; }
    }
    if (t.queued != 0u && t.arc == 0.0f && !t.ask && !t.by_angle && !t.by_key) { /* 3.8.0, set 9: the path's next arc */
        if (v->arcs_may) {
            const float next = 0.1f * (float)t.queue[0];
            t.queued--;
            for (uint8_t i = 0u; i < t.queued; i++) { t.queue[i] = t.queue[i + 1u]; }
            t.ask_deg = eight_next(v, next); /* (3.9.0, set 10: the endless eight; else as it was asked) */
            t.ask = t.ask_deg != 0.0f;
        } else { /* the drive is over: what waited is owed, as a cut arc is */
            while (t.queued != 0u) { t.owed += 0.1f * (float)t.queue[--t.queued]; }
        }
    }
    if (ring.on && (t.arc == 0.0f || !v->arcs_may || (t.by_angle && !t.own) || t.by_key)) { t.arc = 0.0f; t.arc_goes = false; ring_ends(); } /* (3.9.1: the ring's arc is ended: by the way home, a direction, the drive's end. A figure with no end owes nothing) */
    if (t.ask && (!t.by_angle || t.own) && !t.by_key && variant_turn() != 0u && variant_drive() != 0u && (t.arc != 0.0f || v->arcs_may)) { /* 3.1.0: an arc */
        t.ask = false;
#ifndef ARC_MADE_UP
#define ARC_MADE_UP 1
#endif
        /* 3.6.0 (CT-55), set 7: ... but what the arc under way had left is made up: the new one is that much shorter or longer, and the course ends where the orders add up to */
        if (set_rides() && t.arc * t.ask_deg < 0.0f && !(ARC_MADE_UP && set_seven())) { t.net -= t.arc; t.arc = 0.0f; } /* 3.3.0: the other way round than the arc under way: the newest order wins, from where the body is */
        if (t.arc == 0.0f) { t.arc_cut = false; t.arc_asked = 0.0f; t.half_at = 0.0f; t.straight = 0.0f; t.tight = false; }
        if (t.carried != 0.0f) { /* 3.7.0, set 8: with what the arc before was cut by, where that makes this one shorter */
            if (t.carried * t.ask_deg < 0.0f) { const float with = t.ask_deg + clampf(t.carried, ARC_CARRY_MOST); t.ask_deg = with * t.ask_deg > 0.0f ? with : 0.0f; }
            t.carried = 0.0f;
        }
        t.arc_asked += t.ask_deg;
        if (t.arc == 0.0f) { t.moment = BB_KIND_TURN; control_event(EVENT_TURN_BEGUN, 10.0f * (t.course + t.ask_deg), 10.0f * v->att->heading_deg, 0.5f * v->common); }
        t.arc = clampf(t.arc + t.ask_deg, ARC_MOST);
        t.net += t.ask_deg;
    }
    if (t.arc != 0.0f && (!v->arcs_may || (t.by_angle && !t.own) || t.by_key)) { if (set_rides()) { t.net -= t.arc; t.owed += t.arc; } t.arc = 0.0f; t.arc_goes = false; } /* the drive is over (a wall, a stop, his stick): so is its arc */
    if (t.ask) {
        t.ask = false;
        t.carried = 0.0f; /* (3.7.0: a turn on the spot is made from where the body is) */
        /* A turn goes the way round it was asked; a half turn of the laws 1 to 3 may go the other way round, from 2.9.2 on, where that adds nothing up
           (OTHER_WAY). (F11 tried "the way its wheels can pay for" without that count and took it out: laps of out, round, back, round then turned the
           same way round every time, and a gyro whose scale is 1.5 per cent off put the direction 21 deg off after six laps in 1 simulated run in 10.
           Asked left and right in turn it stays within 4.) */
        if (t.by_angle && t.own && t.phase != SWEEPING && t.phase != EASING) { enter(HOLDING); } /* its own sweep was under way: planned anew, for what is asked */
        t.by_angle = true;
        t.own = t.loose = false;
        t.kept = false;
        t.begun = v->att->heading_deg;
        t.half_turn = OTHER_WAY && fabsf(fabsf(t.ask_deg) - 180.0f) < 0.5f;
        t.piece = false;
        t.pieces = 0;
        if (t.half_turn && !set_rides()) { /* 2.9.2: the other way round: back, from half a turn or more; else the way the wheels can pay for */
            const float way = t.ask_deg > 0.0f ? 1.0f : -1.0f;
            /* 2.9.3 (CT-34): ... the latter only with a gyro whose scale was calibrated (CT-33). Flight 5: after a drive forward the wheels pay for the way
               round to the left, every time; every lap then went left at the far end and right at the near one, and with a scale 1.5 per cent off each leg
               back ran 2.7 deg askew to the same side: 4 cm a lap beside the line, added up, on course by the robot's own count. Asked left and right in
               turn, as flight 4 went, the legs run askew to either side in turn and it cancels. So without a calibration: as asked. */
            if ((OTHER_BACK && fabsf(t.net) > 90.0f) ? (t.net * way > 0.0f) : (WAY_BY_WHEELS && t.net * way >= -1.0f && v->common * way < -OTHER_FROM)) { t.ask_deg = -t.ask_deg; }
        }
        t.net += t.ask_deg;
        t.course += t.ask_deg; /* 2.5.0: from the course, wherever the body stands (until 2.4.0: from where it stood, if that was 3 deg or more off) */
        t.target = t.course;
        t.bursts = 0;
        t.rest = 0.0f;
        t.time = 0;
        t.limit = (int)(200.0f * (10.0f + 0.4f * fabsf(t.ask_deg))); /* 2.0.1: was 0.3 s a degree, and a full turn on a floor that holds twice as much takes 0.35 */
        { /* 2.3.0: the variants begin with what the robot's own runs showed; 2.4.0: every law does */
            if (!t.flight) { t.flight = true; t.rolling_turns = STEER_FLIGHT; }
            if (!t.floor) { t.floor = true; t.grip = fminf(t.grip, GRIP_FLIGHT); t.creep = fminf(t.creep, CREEP_FLIGHT); }
            t.rolled = false;
            t.arc_way = (t.ask_deg > 0.0f ? 1.0f : -1.0f) * turn_winds(); /* rolling this way turns the body the way that is asked for */
            if (drive_wall() != 0.0f) { t.arc_way = -drive_wall(); }                                 /* ... but away from a wall it has just felt */
        }
        control_event(EVENT_TURN_BEGUN, 10.0f * t.target, 10.0f * t.begun, 0.5f * v->common);
    }
    if (t.by_angle) {
        int outcome = -1;
        if (t.ask_end || !v->joy.released || (v->drive_waits && !t.own)) { outcome = CANCELLED; } /* 2.7.0: a direction ends a turn, also when its drive waits */
        else if (++t.time > t.limit) { outcome = TIMED_OUT; }
        else if (t.own && t.bursts >= OWN_SWEEPS && (t.phase == PLANNING || t.phase == WINDING)) { outcome = TIMED_OUT; }
        else if (t.own && t.bursts >= 1 && (t.phase == PLANNING || t.phase == WINDING) && fabsf(v->att->heading_deg - t.begun) < OWN_VAIN * fabsf(t.ask_deg)) { outcome = TIMED_OUT; }
        if (outcome >= 0) {
            /* 2.5.0: a turn he ends leaves the course where the body comes to rest; one of the law's own, and one that ran out of time, leave it alone */
            const bool ended = outcome == CANCELLED && t.ask_end && !t.own;
            turn_over(v, outcome);
            t.loose = ended;
            if (ended) { t.course = v->att->heading_deg; }
            t.target = t.course;
            if (t.phase == BURST || t.phase == SWEEPING || t.phase == EASING) { enter(COASTING); }
            else { t.plan = v->common; t.rest = clampf(v->common, KEEP_MOST); t.kept = true; enter(HOLDING); }
        }
    }
    t.ask_end = false;
    if (v->joy.turn != 0 && !(v->joy.drive_target != 0 && variant_drive() != 0u)) { /* 2.3.0: in a drive of variant 1 and on, a curve (turn_step) */
        t.by_key = true;
        t.loose = true;
    } else if (t.by_key) {
        t.by_key = false;
        if (t.phase == BURST) { enter(COASTING); }
    }
    if (t.by_angle || t.by_key) { t.for_hold = false; }
}

/* 2.9.3 (CT-35): a half turn leaves its wheels ready for the drive forward that follows it. Rolling forward winds A + B one way (turn_winds(): by 40 to
   70 in 83 cm), so on that side they come down to HALF_WOUND inside the turn, and on the other they may keep HALF_DEEP: the drive unwinds them.
   2.9.4 (F18): they come down only as far as that drive sets out with; 2.9.3's 10 and 50 were heard and seen as a second movement.
   (2.9.2 kept LET_BACK either side. Flight 5: the drive then waited 5 to 12 s for them at 16 units a second, or set out and stood in its middle.) */
static float let_to(void) { return !t.half_turn ? LET_TO : HALF_READY == 0 ? LET_BACK : -t.dir * turn_winds() > 0.0f ? HALF_WOUND : HALF_DEEP; }

/* 2.9.4 (F18): how far the wheels are let down yet, with the body `left` (deg, the way of the turn: negative = beyond its course) and creeping `each` deg a
   unit. Down to let_to(), as long as that leaves the body no more than LET_SHORT short; and further, down to LET_TO, while the body still stands beyond
   its course: a half turn that keeps 55 or 75 in its wheels otherwise stopped beyond, 0.6 deg on the average. */
static float lets_yet(const view_t *v, float left, float each)
{
    const float has = -v->common * t.dir;
    const float most = ((PIECE && t.pieces == 0u ? PIECE_SHORT : LET_SHORT) - left) / each;
    return fminf(most, fmaxf(has - let_to(), LET_EXACT ? fminf(has - LET_TO, -left / each) : -1000.0f));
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
/* 2.5.0 (F9): the soft sweep won flight 2 (18 of 18 arrived, 1.4 s, one movement) and is law 0; 1 is the brisk one, as flown before. The sweeps on a rolling
   tyre are gone: the least sure on the robot, and a turn that rolls leaves its place. What the law does by itself is always soft. */
static bool keeps(void) { return true; }
static bool rolls_on(void) { return false; }
static bool soft(void) { return t.own || variant_turn() == 0u; }
static float rate_least(void) { return soft() ? SW_SOFT : SW_RATE; }
/* 2.6.0: a soft sweep that was asked for may go faster than 96 deg/s when its wheels cannot pay for a slower one, up to SW_SOFTMOST, and then takes as much
   longer to get up to speed and to stop: the body is pushed no harder than in the slowest one (375 deg/s2), and it is over sooner, which is what it costs
   the wheels (a quarter turn: 1.41 s at 84 deg/s, 1.23 s at 120: an eighth less). A wind-up is spared for it, or shortened. */
/* 3.1.0 (F20): turning law 3 is the fast spin. Flights 6 and 7, on the spot at 40 to 137 deg/s: the tyre takes 354 deg/s2 less 0.68 for each deg/s, so
   a full turn at 130 deg/s costs the wheels 290 of A + B and one at 250 about 110 and the half of the time: the faster, the cheaper. (SF-8 takes a
   reading that is 150 deg/s from the last one for no sample: a body that is stopped dead at this speed loses samples, and a tenth of a second of
   that ends the run. The owner's order: be bold.) */
#ifndef SPIN_RATE
#define SPIN_RATE       260.0f  /* deg/s */
#endif
static float rate_most(void) { return soft() ? (t.own ? SW_SOFT + 12.0f : SW_SOFTMOST) : variant_turn() == 3u ? SPIN_RATE : SW_RATEMOST; }
static float ramps(void) { return soft() ? SW_SOFTER : 1.0f; }
static float ramps_at(float top) { return soft() && !t.own ? SW_SOFTER * fmaxf(1.0f, top / SW_SOFT) : ramps(); }
static float creeps(void) { return t.creep * (SW_CREEP0 + SW_CREEP1 * t.rolling) / t.grip; }

/* Send the wheels' common speed from `from` to `to`, with no more than `fastest` units/s2. */
static void carry(float from, float to, float fastest)
{
    t.from = from;
    t.to = to;
    t.way = 0.0f;
    t.quick = false;
    t.gentle = fminf(1.0f, SW_BOLDER * t.gentle);
    fastest = fminf(fastest, SW_HOLDS * TYRE_MOST * t.grip / KZ); /* faster, and the tyre slides */
    t.seconds = fmaxf(0.3f, 1.5f * fabsf(to - from) / fastest);
}

/* 2.6.0: the same as fast as the standing tyre holds, for a turn that was asked for; 2.6.1: or at a pace of its own, for a dash's wheels. */
static void carry_paced(const view_t *v, float from, float to, float fastest, float ramp)
{
    t.pace = fastest; /* no faster than this, and no faster than this floor held */
    t.ramp = ramp;
    t.from = from;
    t.to = to;
    t.way = 0.0f;
    t.quick = true;
    t.wind_now = 0.0f;
    t.goes = 0.0f;
    t.eased = t.eased_s = 0.0f;
    t.seconds = fabsf(to - from) / fminf(t.holds, t.pace) + ramp;
    (void)v;
}

static void carry_quick(const view_t *v, float from, float to) { carry_paced(v, from, to, HOLD_FLIGHT, WIND_RAMP); }

static float carried_quick(const view_t *v)
{
    const float before = t.plan, up = t.to > t.from ? 1.0f : -1.0f;
    /* Winding A + B up pushes the body the other way, and the tyre holds it: it twists, and creeps a little for every unit wound. The gyro watches.
       The faster the body goes with the push, the gentler the wind-up: at SLIP_RATE the tyre slides, and it all but waits until the tyre holds again. */
    t.goes += SLIP_CALM * (-up * v->att->turn_rate - t.goes);
    const float eases = fminf(1.0f, fmaxf(SLIP_LEAST, 1.0f - (t.goes - SLIP_FROM) / (SLIP_RATE - SLIP_FROM)));
    /* 2.7.0: only while the drive wheel stands. What the body creeps for a unit wound grows with every count the tyre rolls meanwhile (flight 3: 0.04 deg
       a unit with the wheel below 1 count a tick, 0.09 up to 2.5, 0.21 up to 5), and after a sweep the wheel rocks at 1 to 2 for half a second. */
    const float rolls = variant_turn() == 0u ? fminf(1.0f, fmaxf(SW_ROLLS, 1.0f - (fabsf(v->drive_calm) - SW_CALM) / 3.0f))
                        : fminf(1.0f, fmaxf(STILL_LEAST, 1.0f - (fmaxf(fabsf(t.drift), STILL_NOW * fabsf(v->drive_calm)) - STILL_FROM) / (t.phase == LETTING ? STILL_SPAN_LET : STILL_SPAN)));
    const float left = fmaxf(0.0f, (t.to - t.plan) * up), slew = t.pace / t.ramp; /* the aim may move, also to behind where it is */
    t.wind_now = towards(t.wind_now, fminf(fminf(t.holds, t.pace) * eases * rolls, sqrtf(2.0f * slew * left)), slew * DT);
    t.eased += eases * DT;
    t.eased_s += DT;
    if (left <= t.wind_now * DT || left < 0.25f) {
        if ((t.to - t.plan) * up > 0.0f) { t.plan = t.to; }
        t.wind_now = 0.0f;
        t.way = 1.0f;
        /* what this floor held: kept, and tried a little faster the next time. One that went at a gentler pace of its own says something only
           if the tyre slipped even so. */
        if (fabsf(t.to - t.from) > SLIP_COUNTS && t.eased_s > 0.0f && (t.pace >= t.holds || t.eased < 0.9f * t.eased_s)) {
            t.holds += SLIP_LEARNS * (fminf(HOLD_FLIGHT, SLIP_BOLDER * fminf(t.holds, t.pace) * t.eased / t.eased_s) - t.holds);
            t.holds = fmaxf(HOLD_LEAST, t.holds);
        }
    } else {
        t.plan += up * t.wind_now * DT;
        t.way = fminf(0.99f, fabsf(t.plan - t.from) / fmaxf(1.0f, fabsf(t.to - t.from)));
    }
    return (t.plan - before) / DT + SW_TRACK * (t.plan - v->common);
}

static float carried(const view_t *v)
{
    if (t.quick) { return carried_quick(v); }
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

/* 2.9.2 (F16): what a sweep costs is learned for each way round by itself (laws 1 to 3). Flight 4: "left and right are not alike"; on the model a sweep to the
   right costs a tenth more than one to the left, the one share went up after every sweep to the right and down after every one to the left, and one half
   turn in ten then ran out of wheels 30 deg short. */
static float *costs_of(void) { return COSTS_EACH_WAY && t.dir < 0.0f ? &t.costs_right : &t.costs; }

/* A small sweep gets up to speed and stops sooner: it costs the wheels less. */
static float pace(float angle) { return fminf(1.0f, fmaxf(SW_PACE, sqrtf(angle / SW_SMALL))); }

/* The change of A + B that a sweep by `angle` takes, with the push eased off after it. */
static float sweep_cost_at(float angle, float top, float paced) /* paced: pace(angle), which a search over `top` works out once (3.2.0: a square root and a division less in each try) */
{
    const float seconds = angle / top + 0.5f * ramps_at(top) * (SW_UP + SW_DOWN) * paced;
    const float rolling = (rolls_on() ? ROCK_SAVES : 1.0f) * (t.own ? 1.0f : *costs_of()); /* 2.6.0: and what this robot's sweeps cost in truth */
    return rolling * t.grip * (TYRE_MOST * (seconds - 0.05f + 0.4f * SW_EASE) + TYRE_VISCOUS * angle) / KZ;
}
static float sweep_cost(float angle, float top) { return sweep_cost_at(angle, top, pace(angle)); }

/* The slowest sweep by `angle` the wheels can pay for with `room` of A + B. */
static float sweep_top(float angle, float room)
{
    const float paced = pace(angle), fastest = rate_most();
    float quick = 2.0f * angle / (ramps() * (SW_UP + SW_DOWN) * paced);
    if (soft() && !t.own && quick > SW_SOFT) { quick = sqrtf(quick * SW_SOFT); } /* 2.6.0: the ramps grow with the speed: no faster than its two ramps make the angle */
    float top = rate_least();
    /* 3.3.0: sweep_cost_at() <= room, put for angle / top: what is the same in every try is worked out once (it was the longest tick of all) */
    const float scale = (rolls_on() ? ROCK_SAVES : 1.0f) * (t.own ? 1.0f : *costs_of()) * t.grip, swings = 0.5f * (SW_UP + SW_DOWN) * paced;
    const float seconds = (room * KZ / scale - TYRE_VISCOUS * angle) / TYRE_MOST + 0.05f - 0.4f * SW_EASE;
    while (top < fastest && angle / top + ramps_at(top) * swings > seconds) { top += 6.0f; }
    return fminf(fminf(top, fastest), quick);
}
/* The angle of the next sweep: the whole rest if the wheels can (nearly) pay for it, else an equal share of the fewest sweeps that can. */
static float share(float left, float room)
{
    const float most = fabsf(left);
    int n = 1;
    /* 2.6.0: a turn that was asked for keeps its wheels, so nothing creeps back after it: the sweep is the angle. (Until 2.5.0 the creep of a let-down
       that no law makes any more was added here, by what the law had learned of creeping: after a drive that is 3 deg a unit, and a quarter turn was
       then planned as two sweeps, or as eight.) */
    const float after = t.own ? creeps() * SW_WINDMOST : 0.0f;
    while (n < 8 && sweep_cost(most / (float)n + (n == 1 ? after : 0.0f), rate_most()) > room * (n == 1 ? SW_NEARLY : 1.0f)) { n++; }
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
    const float whole_cost = sweep_cost(whole, sweep_top(whole, 2.0f * most(v))); /* (3.2.0: worked out once; it was searched for twice in the same tick) */
    t.half = fminf(most(v), 0.5f * whole_cost);
    if (++t.tries < SW_ROUNDS) { return; }
    if (keeps()) {
        /* 2.3.0: from where the wheels are. What they have the sweep's way is most(v) + A + B that way; only what the sweep costs beyond that is wound up. */
        const float cost = whole_cost, has = v->common * t.dir;
        /* 2.5.0: a sweep that has to be wound up for is not planned to end with its wheels at their limit: what is left of the turn then found nothing to
           pay with, wound up for just that again, and so on until the turn's time was over (flight 2: 62 of 90 deg after 17 s; 4 of 8 simulated robots).
           So SW_SPARE more; and from the third sweep of one turn on, at least half of what the wheels can hold, on the side the sweep pays from. */
        float need = cost / SW_NEARLY - most(v);
        if (need > has) { need += SW_SPARE; }
        if (t.bursts >= 2) { need = fmaxf(need, 0.5f * most(v)); }
        if (!t.own) { /* 2.6.0: what the fastest soft sweep the wheels can pay for as they stand costs (it goes faster before it winds) */
            const float angle = fmaxf(0.0f, left * t.dir);
            need = WIND_SURE * sweep_cost(angle, sweep_top(angle, (has + most(v)) / WIND_SURE)) - most(v);
            /* 2.9.3 (CT-35): what a sweep costs must come off the wheels again, standing, and the body creeps for every unit of it: before the sweep the
               wrong way, after it back from beyond. After it is the soft way, as far as the body may go beyond (LET_BEYOND, by what was learned of
               the creep); what is more than that is wound up before, or it would stay in the wheels. (2.9.2 wound up only what the sweep could not be paid
               without: a half turn to the right after a drive took A + B to 185, and eight quarter turns the same way left 39, 80, 116, 143 behind.) */
            if (PRE_SHARE > 0.0f && variant_turn() != 0u && t.bursts == 0) { /* the turn's first sweep only: what is left after it is small */
                const float sheds = sweep_cost(angle, sweep_top(angle, (has + most(v)) / WIND_SURE)) - has - let_to();
                const float before = fminf((t.half_turn ? PRE_BACK_HALF : PRE_BACK) / fmaxf(0.02f, t.crept), PRE_SHARE * (sheds - (t.half_turn ? LET_BEYOND_HALF : LET_BEYOND) / fmaxf(0.02f, t.crept)));
                if (before > PRE_FROM) { need = fmaxf(need, has + before); }
            }
            if (set_rides()) {
                /* 3.3.0: what the wheels can pay for is turned now, and the rest when they can pay again: they are wound up first only for ANS_SWEEP deg of it */
                need = angle > ANS_WHOLE && t.bursts >= ANS_FIRST ? need : WIND_SURE * sweep_cost(fminf(angle, ANS_SWEEP), rate_least()) - most(v);
            }
            /* No wind-up while the drive wheel still rolls (a turn asked for a second after a dash finds it at 0.15 m/s): a rolling tyre holds nothing,
               and the wind-up would turn the body the wrong way and little else (simulated: 10 to 37 deg). It waits until the wheel stands, 1.5 s at most. */
            if (need > has + AT_ONCE && fabsf(v->drive_calm) > WIND_ROLLS && t.ticks < WIND_WAITS && !set_rides()) { t.tries = SW_ROUNDS - 1; return; }
        }
        /* ... and towards what suits the drive that comes next, by SW_SUITS at most: up, or down. Not for a sweep of the law's own: it puts the heading
           right from where the wheels are, when they can pay for it. Winding up first drags the body further off on a floor that holds little (model
           acceptance M20: jerked 7 deg, it went 24 to 34 deg further the wrong way before it swept back). */
        /* 2.6.0: a turn that was asked for winds only what its sweep needs: he waits for it. (2.5.0 wound on towards what suits the next drive,
           SW_SUITS at most, also when the wheels could pay for the sweep as they stood: every turn of flight 3's run 1 would have waited 0.7 to 0.9 s
           for it.) What a drive needs, the drive sees to (readies). */
        float wound = fminf(most(v), fmaxf(need, has));
        /* ... and so much that the sweep's own plan, made after the wind-up, finds one sweep enough (it asks share() with what the wheels then have, and the
           body has crept back by then). F7: the two did not agree, and a quarter turn came in two sweeps more often than in one. */
        const bool one = !t.more;
        /* 2.6.0: for a turn that was asked for, with what the body creeps on a tyre that holds (WIND_CREEP), not with what the law learned of a
           let-down (creeps(): 0.18 deg a unit after a drive, and the wind-up then went to the wheels' limit for a creep that did not come) */
        if (t.own) {
            while (one && wound < most(v) && sweep_cost(fmaxf(0.0f, left * t.dir) + creeps() * (fmaxf(0.0f, wound - has) + SW_WINDMOST), rate_most()) > (wound + most(v)) * SW_NEARLY) { wound += 4.0f; }
        } else if (wound > has) {
            wound += WIND_SURE * (sweep_cost(fmaxf(0.0f, left * t.dir) + WIND_CREEP * (wound - has), rate_least()) - sweep_cost(fmaxf(0.0f, left * t.dir), rate_least()));
        }
        wound = fminf(wound, most(v));
        /* 2.5.0: what the law winds up for a sweep of its own it winds as gently as it lets wheels down: nobody waits for it, and on a floor that holds
           little a fast wind-up is a sweep the wrong way (M20: 84 units took the body 32 deg away, the sweep then brought 16 back). */
        if (t.own) { carry(t.plan, t.dir * wound, OWN_WIND); }
        else { carry_quick(v, t.plan, t.dir * wound); }
        if (fabsf(wound - has) <= (t.own ? 1.0f : AT_ONCE)) { t.to = t.plan; t.way = 1.0f; t.quick = false; } /* nothing to wind: at once */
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
        /* 2.5.0: a sweep of the law's own has done its work once the body is back within what the trim holds: a second sweep for the last degree or two
           is the nervous kind (and on the host test's floor it went 11 deg for 2). */
        if (fabsf(left) <= (t.own && t.bursts > 0 ? COURSE_SWEEPS : t.stiff ? close : SW_NEAR) && (t.phase == HOLDING || t.phase == BLEEDING)) {
            turn_over(v, REACHED);
            return stay(v);
        }
        if (t.stiff && fabsf(left) < SW_NUDGE && t.by_angle && t.own) { /* a floor on which nothing creeps: one small burst, as the hold's (2.6.0: not in a turn that was asked for) */
            begin_burst(v, left > 0.0f ? 1.0f : -1.0f, fabsf(left) + HOLD_OVER, HOLD_RATE);
            t.plan = v->common;
            return 0.0f;
        }
        if (v->retreats && t.phase == HOLDING) { return 0.0f; } /* 2.5.0: first back from the wall, then the turn (the retreat ends by itself, RETREAT_MOST) */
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
        /* 2.7.0: a turn that was asked for waits for wheels that are far apart only if its sweep would take one of them past its room, and for a
           second at most. (Until 2.6.1: whenever they were more than 13 each apart, for up to 3 s. A dash leaves them 40 to 60 apart, the balance takes
           2 s to bring them together, and that was the wait of every second turn after a drive.) */
        const bool apart = t.own || variant_turn() == 0u || OPPOSED_FITS == 0 ? fabsf(v->opposed) > OPPOSED_READY && t.ticks < 600
                           : 0.5f * (fabsf(v->common * t.dir - sweep_cost(fmaxf(0.0f, left * t.dir), rate_most())) + fabsf(v->opposed)) > SW_ROOM - OPPOSED_SPARE && t.ticks < OPPOSED_WAITS;
        if (t.way < 1.0f || apart) { return carried(v); }
        if (t.rocking && fabsf(v->drive_calm) < ROCK_FROM && t.ticks < ROCK_WAITS) { return carried(v); } /* variant 2: the wheel rolls first */
        if (t.tries == 0) { t.half = most(v); }
        if (t.tries++ < SW_ROUNDS) {
            t.sweep = share(fmaxf(0.0f, left * t.dir), v->common * t.dir + most(v)) + (t.more || keeps() ? 0.0f : creeps() * t.half);
            t.top = sweep_top(t.sweep, v->common * t.dir + most(v));
            t.half = fmaxf(0.0f, fminf(most(v), sweep_cost(t.sweep, t.top) - v->common * t.dir));
            return carried(v);
        }
        t.sweep = t.piece ? fmaxf(PIECE_LEAST, left * t.dir) : fmaxf(2.0f, t.sweep - SW_OVER);
        t.top = sweep_top(t.sweep, (v->common * t.dir + most(v)) / (t.own ? 1.0f : WIND_SURE));
        if (!t.own && !t.more && !t.piece) { /* 2.6.0: beyond, by what the let-down after it takes the body back */
            const float lets = -(v->common * t.dir - sweep_cost(t.sweep, t.top)) - let_to();
            if (lets >= LET_FROM) { t.sweep += fminf(t.half_turn ? LET_BEYOND_HALF : LET_BEYOND, t.crept * lets); }
        }
        t.up = ramps_at(t.top) * SW_UP * pace(t.sweep);
        t.down = ramps_at(t.top) * SW_DOWN * pace(t.sweep);
        t.cruise = fmaxf(0.0f, t.sweep / t.top - 0.5f * (t.up + t.down));
        t.burst_from = free;
        t.gone = t.due = 0.0f;
        t.held_n = 0;
        t.stopping = 0;
        t.bursts++;
        t.grip_was = t.grip;
        t.from = v->common;
        t.est = sweep_cost(t.sweep, t.top) / (t.own ? 1.0f : *costs_of());
        t.rolled_in = false;
        t.moment = BB_KIND_TURN;
        enter(SWEEPING);
        return SW_TRACK * (t.plan - v->common);
    }
    if (t.phase == SWEEPING) {
        const float now = DT * (float)t.ticks;
        const float fastest = fastest_wheel(v);
        if (fabsf(v->drive_calm) > WIND_ROLLS) { t.rolled_in = true; }
        const float still = 0.5f * (t.grip * (TYRE_MOST * (0.9f * t.down + 0.4f * SW_EASE) + 0.5f * TYRE_VISCOUS * t.top * t.down) - t.top) / KZ; /* what a wheel gains yet */
        float want, change;
        /* what the floor takes, from what the wheels paid so far */
        t.due += DT * (TYRE_MOST * t.patch * t.dir / TYRE_REACH + TYRE_VISCOUS * rate * t.dir) / KZ;
        const float prior = SW_PRIOR + SW_INERT * fabsf(rate) / KZ; /* speeding up, it is the body's own inertia that costs */
        t.grip = fminf(3.0f, fmaxf(0.4f, (prior * t.grip_was + (t.from - v->common) * t.dir - rate * t.dir / KZ) / (prior + fmaxf(0.0f, t.due))));
        if (!t.stopping) { t.down = ramps_at(t.top) * SW_DOWN * pace(t.sweep) * fminf(1.0f, fmaxf(0.5f, SW_BRAKES / t.grip)); }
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
        /* 2.7.0: a touch from the side while it turns. The body is well behind its sweep and all but stands, though the wheels have room and push:
           something holds it. The sweep lets go where it is, the body turns back a little, away from what it met, and that is its course now: the turn
           is over, and whoever asked goes on from there. */
        t.held_n = t.gone - turned > HELD_BEHIND && want > HELD_RATE && rate * t.dir < HELD_SLOW * want && fastest < SW_CEIL - HELD_ROOM ? (uint8_t)(t.held_n + 1u) : 0u;
        if (t.held_n >= HELD_TICKS) {
            t.held = true;
            t.held_turned = v->att->heading_deg - t.begun;
            t.held_left = t.target - v->att->heading_deg;
            t.held_n = 0;
            turn_over(v, TIMED_OUT);
            t.loose = false;
            t.course = t.target = v->att->heading_deg - t.dir * HELD_BACK;
            enter(COASTING);
            return 0.0f;
        }
        /* 3.3.0: a turn that begins while the wheel still rolls. Going round at speed needs a lean, tan lean = v w / g, and what the lean lacks the reaction wheels
           pay apart: a turn at 230 deg/s at 0.38 m/s took them to their stop, and the robot fell. So no faster than ANS_ROUND / v; and a tyre that rolls holds less,
           so that less is pushed against it. */
        float holds = 1.0f;
        if (set_rides() && !t.own) {
            const float rolls = fabsf(v->drive_calm), most_now = ANS_ROUND / fmaxf(1.0f, rolls);
            if (want > most_now) { want = most_now; change = 0.0f; }
            holds = 1.0f / (1.0f + ANS_SLIDES * rolls);
        }
        const float tyre = holds * t.grip * (TYRE_MOST * t.patch * t.dir / TYRE_REACH + TYRE_VISCOUS * want);
        const float acc = -t.dir * (tyre + change + SW_STIFF * (fminf(want + SW_FOLLOW * (t.gone - turned), fmaxf(SW_FASTEST, rate_most())) - rate * t.dir)) / KZ;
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
        /* 2.6.0: what this sweep cost, against what the law's own tyre said it would: for the next turn's question whether the wheels can pay */
        if (!t.early && !t.rolled_in && t.sweep > 20.0f && t.est > 20.0f) {
            *costs_of() += COSTS_LEARNS * (fminf(COSTS_MOST, fmaxf(COSTS_LEAST, (t.from - v->common) * t.dir / t.est)) - *costs_of());
        }
        /* 2.9.2 (F16): a sweep of a few degrees tells nothing of the floor: what the wheels paid and what the floor should have taken are both small, and their
           ratio is anything. The trim after a half turn, 3 deg, left "grip 1.0" where the half turn itself had found 0.4, and the next half turn was then
           planned at 300 of A + B where it cost 130: it wound 100 further first, 2 s and 4 deg the wrong way, with wheels that could pay as they stood. */
        if (variant_turn() != 0u && t.sweep <= GRIP_SMALL) { t.grip = t.grip_was; }
        if (t.early && t.still > 5.0f) { /* what the stop cost in truth, for the next sweep */
            const float over = fastest_wheel(v) - SW_ROOM;
            t.margin = fminf(SW_MARGINMOST, fmaxf(SW_MARGINLEAST, t.margin + 0.6f * over / t.still));
        }
        t.plan = v->common;
        const bool was_piece = t.piece;
        const float lets = t.own || t.more || t.piece ? 0.0f : lets_yet(v, left * t.dir, t.crept);
        t.piece = false;
        if (was_piece && fabsf(left) <= LET_OFF) { /* the last small sweep was made: the turn is over where it left the body, as after a let-down until 2.9.2 */
            turn_over(v, REACHED);
            return stay(v);
        }
        if (lets >= LET_FROM && left * t.dir <= TURN_DONE) { /* 2.6.0: the wheels are let down at once, and the body comes back to its course with it */
            carry_quick(v, v->common, v->common + t.dir * lets);
            enter(LETTING);
        } else if (!t.own && fabsf(left) <= TURN_DONE) {
            /* 2.6.0: there. (2.5.0 trimmed the last degree with the wheels' common speed, for up to 6 s; on a tyre that holds, that moved nothing, the
               law took the floor for one that only rubs and put the rest right with bursts: 3 deg to and fro, several times.) */
            turn_over(v, REACHED);
            return stay(v);
        } else if (keeps() && left * t.dir < SW_NEAR + creeps() * KEEP_TRIMS) { /* there, or a trim away: the wheels stay as they are */
            t.rest = clampf(v->common, KEEP_MOST);
            enter(TRIMMING);
        } else if (!keeps() && left * t.dir + creeps() * fabsf(v->common) < SW_NEAR + creeps() * SW_REST) {
            carry(v->common, 0.0f, SW_LET);
            enter(LETTING);
        } else if (left * t.dir < 0.0f) { /* 2.5.0: it is to go the other way now (a turn was asked for during a sweep of the law's own): planned anew */
            enter(HOLDING);
            return 0.0f;
        } else {
            /* More to go the same way: the body may stand past the target now, and will be short of it once the wheels have come down. 2.1.0 took the
               way from where the body stood in this tick: of 154 wind-ups of 24 bench robots 24 were for nothing, and 23 sweeps went backwards (F5). */
            wind(v, t.dir);
            return SW_TRACK * (t.plan - v->common);
        }
    }
    if (t.phase == LETTING && t.quick) { /* 2.6.0 */
        const float used = fabsf(t.end_common - v->common), seen = (t.end_heading - free) * t.dir;
        /* Where to leave the wheels so that the body ends on its course: what it crept so far tells how far it will. */
        const float known = used / (used + LET_SURE), each = fminf(CREPT_MOST, fmaxf(0.01f, known * seen / fmaxf(used, 1.0f) + (1.0f - known) * t.crept));
        t.to = v->common + t.dir * fmaxf(0.0f, lets_yet(v, left * t.dir, each));
        const float lets = carried(v);
        if (t.way < 1.0f && t.ticks < LET_TICKS) { return lets; }
        if (used > LET_SURE) { t.crept += 0.5f * (fminf(CREPT_MOST, fmaxf(0.0f, seen / used)) - t.crept); }
        t.quick = false;
        t.plan = v->common;
        if (fabsf(t.target - heading) <= (PIECE && t.pieces == 0u ? PIECE_FROM : LET_OFF)) {
            turn_over(v, REACHED);
            return stay(v);
        }
        /* 2.9.3 (CT-36): the wheels are down and the body is a few degrees off: the tyre let it creep more than was learned, or less. Until 2.9.2 the
           let-down stopped where the body reached its course and the turn was over with the wheels still wound (flight 5: eight quarter turns the same way
           began with A + B at 21, 39, 80, 116, 143, 138, 129 and 164, and from the fourth on the body went the wrong way first), or it ended up to 2.5 deg
           off. Now one small sweep, from wheels that are down, takes it there: it slides, as any sweep, and costs them 10 to 20. */
        if (PIECE && t.pieces == 0u) {
            t.pieces++;
            t.piece = true;
            t.more = false;
            wind(v, left);
            return SW_TRACK * (t.plan - v->common);
        }
        /* Not there by the gyro: the tyre still gives its twist back (a fifth of a second), or the body crept further than it was aimed (a floor that
           lets it go by more than was learned and gives nothing back: the model acceptance's M9, 3.4 deg). The last degrees as 2.5.0 made them, with
           the wheels' common speed; the turn is over as soon as the body is there. */
        t.rest = clampf(v->common, KEEP_MOST);
        enter(TRIMMING);
        return TRACK * (t.rest - v->common);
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
    if (set_rides() || variant_drive() == 0u || v->joy.drive_target == 0 || t.by_angle || t.by_key || !(v->features & 2u) || v->goes) { t.readying = false; }
    else if (!t.readying && !t.steering && fabsf(v->drive_calm) < READY_CALM) {
        /* 2.6.0: by what the dash will do to them, while the tyre stands and holds (2.6.1: at READY_PACE). Rolling winds A + B one way, by 30 to 50 units in a dash of
           4 s, and getting up to speed takes the two wheels 40 to 55 apart. Wheels that begin more than READY_OVER on the side rolling winds them to
           are at their limit before the dash is over (the catch leaves 30 to 80 there: 3 of 10 first dashes ended early), and wheels deep on the other
           side are there in its first second. (Until 2.5.0: only from 40 a wheel on, and slowly, 2 s and more.) */
        /* (the side by turn_winds(): before a run's first dash nothing is learned yet, and the flights' side is taken) */
        const float side = turn_winds() * (float)v->joy.drive_target > 0.0f ? 1.0f : -1.0f, has = v->common * side;
        const float to = has > READY_OVER ? READY_TO : has < -READY_DEEP ? -READY_DEEP_TO : has;
        if (to != has) {
            t.readying = true;
            t.kept = false;
            t.ready_ticks = 0;
            t.plan = v->common;
            carry_paced(v, v->common, side * to, READY_PACE, READY_RAMP);
            enter(BLEEDING);
        }
    }
    return t.readying;
}

/* 3.1.2: one tick of a drive from variant 1 on: how much does rolling pull? (PULL_FLIGHT) */
static void pull_ends(const view_t *v)
{
    if (t.pull_n > PULL_SKIPS + 20) {
        t.pull_rose += t.pull_side * (v->common - t.pull_from + (v->att->turn_rate - t.pull_rate) / KZ);
        t.pull_ticks = (uint16_t)(t.pull_ticks + t.pull_n - PULL_SKIPS);
    }
    t.pull_n = 0;
}
static void pull_step(const view_t *v, float rolls)
{
    const float side = rolls > 0.0f ? 1.0f : -1.0f;
    if (t.arc != 0.0f || t.curve_rate != 0.0f || v->joy.drive_target == 0 || fabsf(rolls) < PULL_FULL || (t.pull_n > 0u && side != t.pull_side)
        || (t.pull_n > PULL_SKIPS && fabsf(t.strayed) > PULL_OFF)) { pull_ends(v); return; }
    t.pull_side = side;
    if (t.pull_n < 60000u) { t.pull_n++; }
    if (t.pull_n == PULL_SKIPS) { t.pull_from = v->common; t.pull_rate = v->att->turn_rate; }
}
static void pull_known(const view_t *v) /* the drive is over */
{
    pull_ends(v);
    if (t.pull_ticks >= PULL_LEAST) {
        const float seen = clampf(t.pull_rose / (DT * (float)t.pull_ticks), PULL_MOST);
        t.pull += PULL_LEARNS * (seen - t.pull);
        t.pull_seen = seen;
        t.pull_tells = true;
    }
    t.pull_ticks = 0;
    t.pull_rose = 0.0f;
}

/* ---- 3.5.0 (F26), set 6: an arc is planned, and the law steers it (control_alg.c: alg_side; algorithm/turn.py; docs/ALGORITHM.md, chapters 6 and 8) ----
   The plan is a turn rate that rises smoothly to the rate of the asked circle (no faster than PLAN_LEAN deg of lean allow), cruises and comes off smoothly, so
   that its angle is the asked one. Lean, A - B and A + B follow from it by the model (alg_side_plan). Before it begins the planner counts what the arc costs in
   A + B (a degree for a price, the tie; the pull pays or costs by the second) and never asks for more than is left: a left arc that the pull can pay for is made
   slower, any other is made shorter, and what was cut is owed on the spot, as under set 4. The plan runs ALG_AHEAD ticks ahead of the course: a command acts that
   much later. Below ALG_HAND_OVER the tyre is no linear thing and the rules of set 5 keep the arc; they also take it back when a wheel is nearly spent. */
#ifndef PLAN_RAMP
#define PLAN_RAMP       0.25f   /* s: so fast the plan's rate comes on and goes off, at least ... */
#endif
#ifndef PLAN_LEANS
#define PLAN_LEANS      25.0f   /* deg/s: ... and no faster than the lean may change: leaning in is paid by A - B, 1.4 units for each deg/s (1 / kr) */
#endif
#ifndef PLAN_LEAN_RATE
#define PLAN_LEAN_RATE  8215.0f /* deg/s times counts a tick: the turn rate at which it leans 11 deg, g tan(11 deg) / v */
#endif
#ifndef PLAN_SLOWS
#define PLAN_SLOWS      2.0f    /* a left arc may take this many times as long, so that the pull pays for it */
#endif
#ifndef PLAN_FOLLOWS
#define PLAN_FOLLOWS    150.0f  /* deg/s2: so fast the cruising rate follows the wheel's speed round the asked circle */
#endif
#ifndef PLAN_DEARER
#define PLAN_DEARER     1.3f    /* times the computed price of a degree: what full circles cost on the simulated robots (0.74 units a degree at 0.41 m/s for the computed 0.56) */
#endif
#ifndef PLAN_OWES
#define PLAN_OWES       1       /* what a plan cuts is owed and made on the spot once the drive is over, as under set 4 (0: the figure is shorter. Simulated: no fewer falls, and the eight scores 9 less) */
#endif
#ifndef PLAN_KEEPS
#define PLAN_KEEPS      8.0f    /* units of A + B the plan leaves in the wheels beyond what it reckons */
#endif
#ifndef PLAN_ROOM
#define PLAN_ROOM       160.0f  /* units of A + B, either way: so far a plan takes the wheels (two wheels at 80; an arc's rules end at ARC_WHEEL - ARC_SPENT = 84 a wheel) */
#endif
#ifndef PLAN_LEAST
#define PLAN_LEAST      4.0f    /* deg: less than this is no plan */
#endif
#define PLAN_MOST       180.0f  /* deg: from here on an arc under set 7 is the rules' */
#ifndef PLAN_WAITS
#define PLAN_WAITS      300u    /* ticks (1.5 s): so long an arc under set 7 waits for the law's speed */
#endif
#ifndef PLAN_BACK
#define PLAN_BACK       0.6f    /* of ALG_HAND_OVER: slower than this, the rules have the arc back */
#endif
static struct {
    bool  on, gave;             /* the law steers this arc; the rules have it back until a newer order */
    uint16_t waited;            /* 3.6.0, set 7: ticks this arc has waited for the speed at which the law takes it */
    bool  ticked;               /* ... and its step was made in this tick (a drive that ended makes none) */
    uint8_t began;
    uint8_t phase;              /* 0: the rate comes on; 1: it cruises; 2: it goes off; 3 and more: over, and the last of it is still on its way */
    float at;                   /* s in this phase, at the tick ALG_AHEAD ahead */
    float from, peak;           /* deg/s it began at (in phase 2: the rate it goes off from), and cruises at */
    float ramp;                 /* s: how long the rate takes to come on, and to go off */
    float togo;                 /* deg the plan has still to tell */
    float told[ALG_AHEAD];      /* the plan's rate as told 1, 2, ... ticks ago: the oldest is the course's of this tick */
    float left, asked;          /* t.arc as the plan left it and t.arc_asked as it found it: other values are a newer order */
    float rate, rate1, rate2;   /* ahead: the plan's rate and its first two derivatives */
} plan;

/* F28, tried and left out: the share of the computed price that a degree of an arc costs, learnt from every whole arc, each way round by itself. Flight 11's arcs
   cost 0.34 to 0.52 units a degree to the left and 0.43 to 0.83 to the right where the computed price says 0.50 to 1.32 (PLAN_DEARER: 1.3 times that, what circles
   cost on the simulated robots). Simulated, 192 slaloms: no arc nearer its order, 8 falls for 5. The pull's side is in the plan (alg_pull). docs/firmware/history/F28-LOG.md. */

/* deg/s: the rate of the asked circle at the speed the wheel has, no faster than the lean allows */
static float plan_round(float rolls)
{
    const float per_count = t.arc_cm != 0u ? ARC_CM_PER_COUNT / (float)t.arc_cm : ARC_PER_COUNT[variant_turn()];
    return fminf(fminf(ARC_RATE_MOST, per_count * 200.0f * rolls), PLAN_LEAN_RATE / rolls);
}

static void plan_rate(float rolls)
{
    if (plan.phase == 1u) { /* it cruises: round the asked circle at the speed the wheel has now, until what is left is what going off takes */
        const float was = plan.peak;
        plan.peak = towards(plan.peak, plan.peak > 0.0f ? plan_round(rolls) : -plan_round(rolls), PLAN_FOLLOWS * DT);
        plan.rate = plan.peak; plan.rate1 = (plan.peak - was) * (1.0f / DT); plan.rate2 = 0.0f;
        if (fabsf(plan.togo) <= 0.5f * plan.ramp * fabsf(plan.peak) + fabsf(plan.peak) * DT) { plan.phase = 2u; plan.from = plan.peak; plan.at = 0.0f; }
    } else if (plan.phase >= 3u) {
        plan.rate = plan.rate1 = plan.rate2 = 0.0f;
        if (plan.phase < 250u) { plan.phase++; }
    } else {
        const bool up = plan.phase == 0u;
        const float per = 1.0f / plan.ramp, x = (up ? plan.at : plan.ramp - plan.at) * per, by = up ? plan.peak - plan.from : plan.from;
        plan.rate = (up ? plan.from : 0.0f) + by * x * x * x * (10.0f + x * (-15.0f + 6.0f * x));   /* 10 x3 - 15 x4 + 6 x5: flat at both ends, in rate and in its change */
        plan.rate1 = (up ? by : -by) * 30.0f * per * x * x * (1.0f + x * (-2.0f + x));
        plan.rate2 = by * 60.0f * per * per * x * (1.0f + x * (-3.0f + 2.0f * x));
        plan.at += DT;
        if (plan.at >= plan.ramp) { plan.phase = up ? 1u : 3u; }
    }
    plan.togo -= plan.rate * DT;
}

/* The arc as the purse allows it, from the rate `from`. False: nothing of it can be planned. */
static bool plan_make(const view_t *v, float deg, float from)
{
    const float rolls = v->drive_calm, way = deg > 0.0f ? 1.0f : -1.0f;
    float left = fabsf(deg), peak = plan_round(rolls);
    /* (the price at the speed the drive is on its way to: a degree is cheaper the faster it rolls, and the drive's own way waits while it arcs) */
    /* the lean that goes with the rate, in deg: 57.3 x 2.366e-5 x counts a tick x deg/s (small angles), 1.875 times its mean rate at the steepest of the ramp */
    const float ramp = fmaxf(PLAN_RAMP, (1.875f * 1.3556e-3f / PLAN_LEANS) * fmaxf(rolls, v->top) * peak);
    /* The purse. A degree has its price at the speed the wheel has now (cheaper the faster it rolls; that it will speed up is not counted on). The room is what
       the fuller wheel has left: a wheel carries half of A + B and half of A - B, and the rules end an arc at ARC_WHEEL - ARC_SPENT a wheel. */
    const float price = PLAN_DEARER * alg_turn_price(rolls), pays = way * alg_pull(), seconds = left / peak + ramp;
    const float room = fminf(PLAN_ROOM, 2.0f * (ARC_WHEEL - ARC_SPENT) - PLAN_KEEPS - fabsf(v->opposed)) + way * v->common;
    if (left * price - pays * seconds > room) {
        const float slow = pays > 1.0f ? (left * price - room) / pays : 1.0e9f;
        if (slow <= PLAN_SLOWS * seconds) { peak = left / (slow - ramp); }
        else {
            const float each = price - pays / peak, can = each > 0.0f ? fmaxf(0.0f, (room + pays * ramp) / each) : left;
            if (can < left) {
                if (PLAN_OWES) { t.owed += way * (left - can); }
                t.net -= way * (left - can);
                left = can; t.arc = way * left; t.arc_cut = true;
                t.note = NOTE_SPENT; t.note_a = 0.5f * v->common;
            }
        }
    }
    if (left < PLAN_LEAST) { return false; }
    float p = way * peak;
    if ((way * left - 0.5f * (from + 2.0f * p) * ramp) * way < 0.0f) { p = way * left / ramp - 0.5f * from; } /* too short to cruise: on and off again, as high as its angle asks */
    plan.from = from; plan.peak = p; plan.ramp = ramp; plan.togo = way * left; plan.at = 0.0f; plan.phase = 0u;
    return true;
}

/* One tick of an arc under the law. False: the rules have this tick. */
static bool plan_step(const view_t *v, float heading)
{
    const float rolls = v->drive_calm;
    plan.ticked = true;
    if (!set_seven() || t.arc == 0.0f) { plan.on = plan.gave = false; plan.waited = 0u; return false; }
    if (plan.gave && plan.asked != t.arc_asked) { plan.gave = false; }
    /* 3.6.0 (CT-55), set 7: a circle is still the rules': the law pays a degree with A + B (flown: 0.55 units at 0.3 m/s, 0.38 at 0.45), a whole circle costs more than the
       wheels have from rest (simulated with flight 10's numbers: 147 deg of 360 under set 6, 343 by the rules, which let the lean steer), and winding them to the far side
       first is not built. */
    if (set_seven() && !plan.on && fabsf(t.arc_asked) >= PLAN_MOST) { return false; }
    if (!plan.on) {
        /* 3.6.0 (CT-55), set 7: an arc asked while the drive is still slower than the law's hand-over waits for its speed, up to PLAN_WAITS, so that the law steers it from
           its first degree (flight 10: the slalom's arcs were asked below 0.2 m/s, the rules began them, and the law had what was left) */
        if (set_seven() && !plan.gave && !t.arc_goes && !v->arc_late && rolls < ALG_HAND_OVER && rolls > 0.0f && v->joy.drive_target > 0 && plan.waited < PLAN_WAITS) { plan.waited++; return true; }
        if (plan.gave || rolls < ALG_HAND_OVER) { return false; }
        const float from = t.curve_rate;
        if (!plan_make(v, t.arc, from)) {
            if (fabsf(t.arc) >= PLAN_LEAST) { plan.gave = true; plan.asked = t.arc_asked; return false; } /* (a few degrees: the rules) */
            t.net -= t.arc; t.arc = 0.0f; t.arc_rate = 0.0f; t.arc_goes = false; /* nothing of it: its wheels are spent before it began; what was cut is owed */
            control_event(EVENT_TURN_ENDED, 10.0f * (heading - t.course), (float)CANCELLED, 0.0f);
            return true;
        }
        for (int i = 0; i < ALG_AHEAD; i++) { plan.told[i] = from; }
        plan.on = true; plan.began = 1u;
        if (!t.arc_goes) { t.moment = BB_KIND_ARC; }
        t.arc_goes = true;
    } else if (t.arc != plan.left) { /* a newer order while this one runs: planned again, from what is already told */
        float ahead = 0.0f;
        for (int i = 0; i < ALG_AHEAD; i++) { ahead += plan.told[i] * DT; }
        if (!plan_make(v, t.arc - ahead, plan.told[0])) { plan.phase = 2u; plan.from = plan.told[0]; plan.at = 0.0f; }
    }
    plan.asked = t.arc_asked;
    const float way = t.arc > 0.0f ? 1.0f : -1.0f;
    if (rolls < PLAN_BACK * ALG_HAND_OVER || (fastest_wheel(v) > ARC_WHEEL - ARC_SPENT && v->common * way < 0.0f)) { plan.on = false; plan.gave = true; return false; }
    plan_rate(rolls);
    const float now = plan.told[ALG_AHEAD - 1];
    for (int i = ALG_AHEAD - 1; i > 0; i--) { plan.told[i] = plan.told[i - 1]; }
    plan.told[0] = plan.rate;
    const bool over = plan.phase >= 3u + ALG_AHEAD;
    const float step = over ? t.arc : now * DT;
    t.arc -= step;
    t.course += step;
    t.curve_rate = t.curve_was = t.arc_rate = over ? 0.0f : now;
    if (over) {
        plan.on = false;
        t.arc = 0.0f; t.arc_ends = false; t.arc_goes = false; t.arc_whole = !t.arc_cut && fabsf(t.arc_asked) >= 180.0f;
        control_event(EVENT_TURN_ENDED, 10.0f * (heading - t.course), (float)REACHED, 0.0f);
    }
    plan.left = t.arc;
    return true;
}

/* 0: no plan; 1: one began in this tick; 2: one runs. The plan's turn rate ALG_AHEAD ticks ahead, deg/s, and its first two derivatives. */
uint8_t turn_planned(float *rate, float *rate1, float *rate2)
{
    if (!plan.on || !plan.ticked) { return 0u; }
    *rate = plan.rate; *rate1 = plan.rate1; *rate2 = plan.rate2;
    const uint8_t began = plan.began;
    plan.began = 0u;
    return began != 0u ? 1u : 2u;
}

float turn_step(const view_t *v)
{
    const float heading = v->att->heading_deg, rate = v->att->turn_rate, lets_to = t.lets_to;
    float acc = 0.0f;
    const bool ready_set = t.ready_set;
    if (!plan.ticked) { plan.on = false; }
    plan.ticked = false;
    t.lets_to = 0.0f; /* asked anew in every tick */
    t.ready_set = t.hurries = false;
    if (v->running) { t.rolling += 0.0025f * (200.0f * fabsf(v->drive) - t.rolling); }
    t.drift += STILL_SHARE * (v->drive - t.drift);
    if (v->run_started) {
        turn_abort(v);
        t.course = heading;
        t.plan = v->common;
    }
    if (v->in_hand) { t.course = heading; } /* 2.5.0: he still aims it; the tick he lets go is the run's course */
    if (!v->running) { t.target = t.course; t.plan = v->common; t.to_go = 0.0f; return 0.0f; }
    if (!t.stands) { /* the catch is over: the wheels stay as it left them */
        t.stands = true;
        t.target = t.course;
        t.rest = clampf(v->common, KEEP_MOST);
        t.kept = true;
        enter(HOLDING);
    }
    requests(v);
    t.to_go = t.target - heading;
    t.ticks++;
    t.patch = (t.patch + rate * DT) / (1.0f + (fabsf(rate) / TYRE_REACH + 200.0f * fabsf(v->drive) / TYRE_COUNTS) * DT);

    if (readies(v)) {
        attitude_heading_held(false);
        const float lets = carried(v);
        if (t.way >= 1.0f || ++t.ready_ticks > READY_TICKS_MOST) { t.readying = false; t.quick = false; t.rest = clampf(v->common, KEEP_MOST); }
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
            if (t.arc != 0.0f && v->arc_late && !t.arc_goes) {
                /* It has waited for its speed all the drive's way: it goes round at the speed it has, and the reaction wheels pay what the tyre does
                   not give; a wheel that hardly rolls makes no arc, and the drive ends as it was ordered. */
                if (rolls > ARC_FROM) { t.arc_goes = true; }
                else { if (set_rides()) { t.owed += t.arc; } t.net -= t.arc; t.arc = 0.0f; t.arc_rate = 0.0f; t.arc_cut = true; control_event(EVENT_TURN_ENDED, 10.0f * (heading - t.course), (float)CANCELLED, 0.0f); }
            }
            if (plan_step(v, heading)) { /* 3.5.0, set 6: planned, and steered by the law */
            } else if (t.arc != 0.0f) {
                /* 3.1.0: an arc. The circle asks for a rate: as fast as the wheel rolls round it, slower as its end comes and as the wheels run out. The lean
                   goes by that rate (control.c), and the body is steered by its lean, as a rider steers: at the rate at which the curve holds the lean it
                   has, g tan(lean) / v, less while it leans too little and more while it leans too much. So the lean falls in by itself and is caught by
                   the curve, and at the end the curve stands it up again; the reaction wheels begin it and damp it. (Steered by the circle's rate alone,
                   with the lean pushed in by A - B, a full circle took 112 of A - B to lean in, and at its end the body leant 6 deg with nothing to hold
                   it: 4 of 16 simulated robots fell there.) Below ARC_FROM the lean says too little of a rate: there the circle's own. */
                if (ring.on) { ring_turns(v); } /* 3.9.1, set 11: the ring: where it is in its figure, and which way its arc goes now */
                const float way = t.arc > 0.0f ? 1.0f : -1.0f, left = fabsf(t.arc);
                const float room = fminf(1.0f, fmaxf(0.0f, (ARC_WHEEL - fastest) / ARC_EASES));
                /* It goes round once it rolls fast: a slow wheel that leans rolls round too little by itself, the reaction wheels turn the rest against the
                   rubber, as on the spot, and an arc begun as the drive began had cost them 80 before the wheel was at its speed (simulated). */
                const float from = set_rides() ? ANS_ARC_FROM : ARC_WAITS * v->top; /* 3.3.0: it goes round as soon as the lean can steer */
                if (rolls > from + ARC_WHOLE * v->top) { if (!t.arc_goes) { t.moment = BB_KIND_ARC; } t.arc_goes = true; } /* ... and once it goes round it does, though the wheel slows as it leans in */
                const float fast = t.arc_goes ? 1.0f : fminf(1.0f, fmaxf(0.0f, (rolls - from) / (ARC_WHOLE * v->top)));
                const float per_count = t.arc_cm != 0u ? ARC_CM_PER_COUNT / (float)t.arc_cm : ARC_PER_COUNT[variant_turn()];
                /* (3.9.0, set 10: a circle of the endless eight does not stand up at its end: the other circle takes the lean over) */
                const bool flows = eight.on && t.queued != 0u;
                float round = fminf(fast * fminf(ARC_RATE_MOST, per_count * 200.0f * fabsf(rolls)) * (v->common * way < 0.0f ? room : 1.0f),
                                         flows ? 1000.0f : ARC_RATE_LEAST + left / arc_out(v));
                if (ring.on) { /* (by the wheel's speed smoothed: a body that rocks front to back must not steer its circle to and fro) */
                    ring.speed = ring.begun ? ring.speed + RING_SPEED_CALMS * (fabsf(rolls) - ring.speed) : fabsf(rolls);
                    round = ring_steers(v, way, fast * fminf(ARC_RATE_MOST, ring_per_count() * 200.0f * ring.speed) * (v->common * way < 0.0f ? room : 1.0f));
                }
                else if (set_nine()) { round = round9(v, way, flows ? 1000.0f : left, rolls, fast, per_count, room, round); }
                if (eight.on) { round = eight_steers(v, way, round); }
                t.arc_rate = towards(t.arc_rate, way * round, ARC_GAINS * DT);
                /* Its wheels are spent: the arc ends here, within the angle its rate needs to come to nothing, and the drive goes straight on. (A turn
                   costs the wheels what the tyre does not give; how much, the floor says. Ten full circles are asked for as one arc, and it makes as many
                   of them as its wheels pay for.) */
                /* 3.3.0: ... and what is left of A - B must still stand it up from the lean it has: ANS_ARC_STANDS units for each degree (algorithm/live/edge.py: the
                   recoverable lean shrinks with the wheels' room). 6 of 160 simulated eights and circles fell without it, as one that ended at 7.6 deg of lean with 85 units of A - B left; none with 15 (one eight in 80 with 18). */
                const bool leans_on = set_rides() && 2.0f * ANS_ARC_FULL - fabsf(v->common) < (set_nine() && (v->arc_tan > 0.0f || t.half_at > 0.0f) ? LEAN_ARC_STANDS9 : set_eight() ? LEAN_ARC_STANDS : ANS_ARC_STANDS) * fabsf(v->lean);
                if ((fastest > ARC_WHEEL - ARC_SPENT || leans_on) && v->common * way < 0.0f && left > fabsf(t.arc_rate) * ARC_OUT + 1.0f) {
                    if (set_rides()) { t.owed += t.arc - way * (fabsf(t.arc_rate) * ARC_OUT + 1.0f); }
                    t.net -= t.arc - way * (fabsf(t.arc_rate) * ARC_OUT + 1.0f);
                    t.arc = way * (fabsf(t.arc_rate) * ARC_OUT + 1.0f);
                    t.note = NOTE_SPENT;
                    t.note_a = 0.5f * v->common;
                    t.arc_cut = true;
                }
                float steer = t.arc_rate;
                if (rolls > ARC_FROM) {
                    const float per_deg = 0.0174533f / (ARC_LEAN * rolls); /* deg/s that hold a degree of lean at this speed */
                    const float held = per_deg * (v->lean + ARC_STEERS * (v->lean - v->lean_asked) + ARC_DAMPS * v->att->roll_rate);
                    float share = fast * fminf(1.0f, (rolls - ARC_FROM) / ARC_FROM); /* (not before it goes round: a degree of lean is 49 deg/s at 0.2 m/s) */
                    if (t.straight > 0.0f) { share = 0.0f; } /* 3.8.0, set 9: a round's straight is steered by its heading, as any straight drive */
                    steer += share * (clampf(held - t.arc_rate, ARC_STEER_MOST));
                }
                t.curve_rate = towards(t.curve_rate, steer, ARC_STEER_GAINS * DT);
                float step = t.curve_rate * DT;
                /* 3.4.0 (F25), the set that rides: an arc ends by where the heading will be, not where it is. The body still turns as its course ends (simulated: at
                   30 deg/s, and 0.1 s later it was 4 to 8 deg too far in every arc of the slalom; flight 9: 8 to 15): the course goes to its end ARC_CARRIES s of
                   that rate early, and the rate that is left carries the body there. */
                const float carries = set_rides() ? fminf(fabsf(t.curve_rate) * ARC_CARRIES, ARC_CARRIES_MOST) : 0.0f;
                if (step * way >= left - carries) { /* 3.1.2: the course ends here (flight 8: arcs of 90 went round by 97 to 120: the rate that was left took it on) */
                    step = t.arc; t.arc = 0.0f; t.arc_ends = true; t.arc_rate = 0.0f; t.arc_goes = false; t.arc_whole = !t.arc_cut && fabsf(t.arc_asked) >= 180.0f; control_event(EVENT_TURN_ENDED, 10.0f * (heading - t.course - step), (float)REACHED, 0.0f); }
                else { t.arc -= step; if (fabsf(t.arc) > ARC_MOST) { t.arc = way * ARC_MOST; } }
                t.course += step;
            } else {
                t.curve_rate = towards(t.curve_rate, curve ? (float)v->joy.turn * CURVE_RATE[dv] : 0.0f, (fabsf(t.curve_rate) > CURVE_RATE[dv] ? ARC_ENDS : CURVE_GAINS) * DT);
                if (curve) { t.arc_ends = false; }
                float step = t.curve_rate * DT;
                if (t.arc_ends) { step = 0.0f; if (t.curve_rate == 0.0f) { t.arc_ends = false; } } /* 3.1.2: an arc's own rate comes off, and the course stays */
                t.course += step; /* 2.5.0: a curve takes the course with it */
            }
        }
        t.target = t.course + v->aim; /* 2.5.0: the course, and what brings the wheel back to its line (control.c) */
        /* 2.5.0: steering bites as the wheel rolls. A tyre that stands holds the body: what the reaction wheels are given then winds them up and turns
           little (simulated: 40 units for a degree, a rolling one 1 to 3), and since the course is kept a drive may begin a few degrees off it. */
        const float bites = dv == 0u ? 1.0f : STEER_STILL + (1.0f - STEER_STILL) * fminf(1.0f, fmaxf(0.0f, (fabsf(rolls) - STEER_BITES) / STEER_BITES_ALL));
        const float puts_right = bites * (STEER_HEADING * (heading - t.target) + STEER_RATE * (rate - t.curve_rate));
        /* How much rolling turns this robot is learned: what is still to be put right while it rolls says that it was too little, or too much. */
        if (dv == 0u) {
            t.rolling_turns = fminf(STEER_ROLLING_MOST, fmaxf(0.0f, t.rolling_turns - STEER_LEARN * DT * puts_right * rolls / (4.0f + rolls * rolls)));
        } else {
            pull_step(v, rolls);
        }
        const float pulls = t.pull * clampf(rolls / PULL_FULL, 1.0f); /* units/s2 of A + B rolling asks for just to go straight (3.1.2) */
        float want = puts_right + (dv != 0u ? pulls : -t.rolling_turns * rolls);
        if (dv != 0u) { want -= t.grip * CURVE_COST * t.curve_rate / KZ; } /* what the rolling tyre takes for the curve */
        if (dv != 0u) { want -= (t.curve_rate - t.curve_was) / (DT * KZ); } /* 3.1.0: ... and the body, to turn faster or slower (an arc comes on at 300 deg/s2) */
        t.curve_was = t.curve_rate;
        t.plan = v->common;
        t.strayed = heading - t.target;
        const bool arcs = t.arc != 0.0f || fabsf(t.curve_rate) > CURVE_RATE[dv];
        const float most = arcs ? ARC_WHEEL : STEER_WHEEL;
        /* 3.1.2: only in an arc, and the drive then stops as one whose wheels are spent. (Until 3.1.1 driving law 3 let its heading go in a straight drive too,
           from 60 a wheel on: flight 8's swerve, 126 deg to the left at half a metre a second, with A + B at 100.) */
        if (arcs && fastest > most - 2.0f && fabsf(t.strayed) > LET_GO) {
            t.spent = true;
            t.target = heading - (t.strayed > 0.0f ? LET_GO : -LET_GO);
            t.course = t.target - v->aim;
            t.strayed = heading - t.target;
            if (!t.let_go) { t.let_go = true; t.note = NOTE_HEADING_LET_GO; t.note_a = 0.5f * v->common; }
        }
        /* The stride (1) and the run that holds its line (2) stop while their wheels can still pay for the stop: rolling on takes A + B further the
           way they go. (F7: a stride that began with its wheels used up spun round, 50 deg in a second, in 2 of 100 simulated drives.) */
        /* 3.1.2: every law from 1 on, the sprint too; and by the time the stop takes, since the pull goes by time. */
        const float brakes_at = dv == 3u ? SPENT_SPRINT : SPENT_BRAKES;
        if (dv != 0u && !arcs && pulls * v->common > 0.0f && fastest + 0.5f * fabsf(pulls * rolls) / brakes_at + SPENT_RESERVE > STEER_WHEEL - SPENT_ROOM) { t.spent = true; }
        /* 2.5.0: and whichever way this robot's rolling takes them (one simulated robot's took them up both ways): a wheel at the limit that the
           heading still asks more of, for 0.1 s, is spent as well */
        t.asks_more = fastest > STEER_WHEEL - SPENT_ROOM && up * want > 0.0f ? (uint8_t)fminf(250.0f, (float)t.asks_more + 1.0f) : 0u;
        if (dv != 0u && !arcs && t.asks_more > SPENT_ASKS) { t.spent = true; }
        if (set_rides()) {
            /* 3.3.0: the drive goes before the heading. Rolling straight winds A + B up by turn_pull() a second, and no wheel takes that for ever; rolling
               round the circle the tyre rolls by itself takes none. So near the wheels' limit the heading gives way and the course goes with the body: the
               drive curves on instead of stopping. */
            t.spent = false;
            const float room = fminf(1.0f, fmaxf(0.0f, (YIELDS_AT - fastest) / YIELDS_OVER));
            if (!arcs && up * want > 0.0f && room < 1.0f) {
                want *= room;
                t.course += YIELDS_GAIN * DT * (1.0f - room) * (heading - t.target);
                t.net += YIELDS_GAIN * DT * (1.0f - room) * (heading - t.target);
            }
        }
        t.full = dv != 0u && fastest > most - FULL_ROOM;
        float back = STEER_BACK * (most - fastest);
        if (dv == 3u && fastest < LET_MOST) { back = fmaxf(back, -(LET_DOWN + LET_MORE * fmaxf(0.0f, fastest - most - LET_OVER))); }
        return up * fminf(up * want, back);
    }
    if (t.steering) { /* 2.5.0: the drive is over: the wheels stay as it left them (until 2.4.0 they were let down, and that turned the body) */
        t.steering = false;
        if (variant_drive() != 0u) { pull_known(v); }
        t.arc_ends = false;
        t.full = false;
        t.let_go = false;
        t.curve_rate = t.curve_was = t.arc_rate = 0.0f;
        t.arc_goes = false;
        if (!v->arcs_may) { t.arc = 0.0f; } /* 3.1.2: the arc of a drive that waits to set out is still owed (it rolled out of the one before) */
        t.target = t.course;
        t.plan = v->common;
        if (!t.by_angle) { t.rest = clampf(v->common, KEEP_MOST); t.kept = true; }
        enter(HOLDING);
    }
    if (!t.by_angle && !t.by_key) { /* 2.5.0: standing off its course for a while, calmly: a soft sweep of its own */
        const float off = t.course - heading;
        const bool waits = t.phase == HOLDING && v->joy.released && (v->features & 2u) && fabsf(rate) < COURSE_CALM && fabsf(v->drive_calm) < COURSE_ROLLS && (!v->busy || (v->goes && v->drive_waits));
        if (t.again > 0) { t.again--; }
        /* counted up while it is so, down twice as fast while it is not: the wheel rocks and the gyro has its noise, and neither is to keep it waiting for ever */
        /* (not while the zero is calibrated: that wants a body at rest, and a sweep of the law's own ended every calibration of the model's M10) */
        /* 2.7.0: a drive waits for it (control.c): sooner, and from less */
        const float from = v->drive_waits ? DRIVE_SWEEPS : COURSE_SWEEPS;
        const int after = v->drive_waits ? DRIVE_TICKS : COURSE_TICKS;
        if (t.phase != HOLDING || !v->joy.released || t.again > 0 || fabsf(off) <= from || t.calming || control_calibrating() || t.ask) { t.off_ticks = 0; }
        else if (waits) { t.off_ticks++; }
        else if (t.off_ticks > 1) { t.off_ticks -= 2; }
        if (t.off_ticks > after && (fabsf(v->opposed) < OPPOSED_READY || t.off_ticks > after + READY_TICKS)) {
            t.by_angle = t.own = true;
            t.loose = t.kept = false;
            t.begun = heading;
            t.target = t.course;
            t.ask_deg = off;
            t.bursts = t.time = 0;
            t.limit = (int)(200.0f * (10.0f + 0.4f * fabsf(off)));
            t.rolled = true;
        }
    }
    if (t.by_angle && t.phase != BURST && t.phase != COASTING) { attitude_heading_held(false); return within(v, sweep_turn(v)); }
    if (!t.loose) { t.target = t.course; }
    const float left = t.target - heading;
    const float dir = t.by_key ? (float)v->joy.turn : left > 0.0f ? 1.0f : -1.0f;
    if (t.by_angle && t.phase == COASTING && fabsf(left) > (t.time > t.limit / 2 ? REACHED_LATER : close_enough())) { t.rest = TURN_BEFORE * dir; }
    const bool room = -dir * v->common < (t.by_key ? TURN_READY : HOLD_READY); /* a turn to the left speeds both wheels up to the right */
    const float off = 0.1f * (float)v->gain[11] * (v->joy.drive_target != 0 ? HOLD_DRIVING : 1.0f); /* deg: a burst puts this right */
    if (t.phase == BLEEDING && ((t.ticks > BLEED_TICKS && room) || fabsf(v->common - t.rest) < BLEED_DONE || !(v->features & 4u))) { enter(HOLDING); }
    if (t.phase == HOLDING && !t.by_key) { /* 2.5.0: standing, the wheels' common speed trims the heading: no burst */
        /* They are only ever let down: wheels at rest stay at rest (wound up to what suits after the release, the body crept 4 deg, and a sweep had to
           put that right).
           2.6.0: and only wheels faster than CALM_MOST, either way, down to CALM_OVER below it. (2.5.0 let them down towards what suits the next drive:
           after every turn to the right 30 units, 2 s of it, and the body crept 2 deg for a drive that might not come. Now the drive itself makes its
           wheels ready, in half a second, when it is asked for.) */
        const float up = t.rest > 0.0f ? 1.0f : -1.0f, fast = fabsf(t.rest);
        /* (2.6.0 tried a trim that begins a degree off the course, because the flights stood within 0.8 to 1.0 deg: the heading then stayed off for
           longer, the law's own sweeps came two to four times as often, and one of them moved the wheel in model acceptance M6. Not taken.) */
        float trim = (v->features & 2u) && fabsf(left) < KEEP_GIVES ? clampf(-left / creeps() * 2.0f * DT, SW_TRIM * DT) : 0.0f; /* CT-17: bit 1 off, the heading is not held */
        const float most = lets_to > 0.0f ? lets_to + CALM_OVER : set_rides() ? ANS_CALM : CALM_MOST; /* 2.7.0: a drive by distance that waits to set out wants them lower */
        const bool out = fast > most;
        t.kept = true;
        if (out && v->joy.released) { t.calming = true; }
        if (fast <= most - CALM_OVER || !v->joy.released) { t.calming = false; }
        /* 2.9.3 (CT-35): for a drive by distance that waits to set out, as fast as a turn lets its wheels down, while the drive wheel stands (2.9.2: at
           CALM_LETS, 16 units a second; flight 4's turns let theirs down at 40 to 59 with the body within a degree) */
        if (t.calming) { trim = -up * (lets_to > 0.0f ? CALM_GO * fminf(1.0f, fmaxf(STILL_LEAST, 1.0f - (fabsf(v->drive_calm) - STILL_FROM) / CALM_GO_SPAN)) : set_rides() ? ANS_LETS * fminf(1.0f, fmaxf(STILL_LEAST, 1.0f - (fabsf(v->drive_calm) - STILL_FROM) / CALM_GO_SPAN)) : CALM_LETS) * DT; }
        /* ... and a trim takes them no further than TRIM_MOST, either way: 2.5.0's bound on the side the next drive winds them to, now on both.
           (2.5.0's trim took them on to where the let-down begins, the let-down took them back by CALM_OVER, and so on for as long as the body
           stood 3 deg off: the sweep of the law's own never got its 0.4 s.) */
        else if (fast > TRIM_MOST && trim * up > 0.0f) { trim = 0.0f; }
        if (ready_set && v->joy.released) { /* 3.1.2: a drive by distance wants its wheels just there, wound to the other side than it will wind them */
            const float still = fminf(1.0f, fmaxf(READY_STILL, 1.0f - (fabsf(v->drive_calm) - STILL_FROM) / CALM_GO_SPAN));
            trim = clampf(t.ready_at - t.rest, CALM_GO * still * DT);
            t.calming = t.hurries = true;
        }
        if (control_calibrating()) { trim = 0.0f; } /* 2.5.0: a calibration wants wheels that keep their speed (CT-15): the heading waits those seconds */
        /* A trim has KEEP_TRIMS of A + B to work with, as in a turn: 2 deg on a floor that lets the body creep. On one that holds the tyre fast it moves
           nothing, and without this bound it wound the wheels on to 44 each in 6 s for 2 deg that stayed (the host test's floor). */
        if (t.calming || !v->joy.released) { t.trimmed = 0.0f; }
        else if (fabsf(t.trimmed + trim) > KEEP_TRIMS && trim * t.trimmed > 0.0f) { trim = 0.0f; }
        else { t.trimmed += trim; }
        t.rest = clampf(t.rest + trim, KEEP_MOST);
    } else {
        t.calming = false;
        t.trimmed = 0.0f;
    }
    if (t.phase == HOLDING && t.by_key) { begin_burst(v, dir, (float)v->gain[14], (float)v->gain[13]); }
    (void)room;
    (void)off;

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
            /* 2.5.0: only a turn by key, or one he ended, leaves the course where the body then stands */
            if (!t.by_angle && t.loose) { t.course = t.target = heading; t.loose = false; }
            t.plan = v->common;
            t.rest = clampf(v->common, KEEP_MOST);
            t.kept = true;
            enter(HOLDING);
        }
        break;
    default:
        /* 2.5.0: no wheel is wound up for a run while it stands (2.3.0 and 2.4.0 did: 100 units of A + B, and the body crept round by up to 20 deg), and
           none is let down: a leg of the floor there is takes 40 units, and the leg back gives them back */
        if (t.by_key) { t.rest = 0.0f; }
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
