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

#include "control_alg.h"

#include <stdlib.h>
#include <string.h>

/* ---- the plant, nominal fit of the data pack (params.json) ---- */

/* A reaction wheel: acceleration = push (|u| - back |s| - dead) - drag, or -brake (|u| - brake_dead) - drag when reversed.
   Its driver lets the size of a command rise by `rise` PWM a tick, drops it at once, and begins at nothing after a reversal
   (2.0.1; data pack, results/motors.md: 2.0.0 took a command to arrive as given, and its own never did). */
typedef struct { float push, back, dead, brake, brake_dead, drag, rise; } wheel_t;
static const wheel_t WHEEL_A = {1.074f, 4.75f, 166.7f, 1.108f, 61.9f, 34.5f, 81.0f};
static const wheel_t WHEEL_B = {0.856f, 4.63f, 147.0f, 1.141f, 108.9f, 12.3f, 105.7f};

/* The drive behind its slack belt (data pack, model/belt.json). */
#define DRIVE_SPEED_PER_PWM 0.0109f  /* counts per tick: belt.json, kv (0.0106 to 0.0113 over its plants); 2.0.0 had 0.0075, between this and the older model's */
#define DRIVE_LAG           0.291f   /* share of the way the motor's torque goes in one tick */
/* What the drive's friction takes while it turns (data pack, model/belt.json: us, uc, vs): most at a crawl, less the faster it goes.
   FRICTION_SHARE of it is added the way the motor turns, and for FRICTION_TICKS after it last turned (2.0.1; with 0.6 the wheel wandered three
   times as far, with 1.0 the body rocked nearly twice as much front to back). 2.0.0 added 235 PWM the way
   the law pushed: that changed sign with every swing of the law, 14 to 16 times a second on the robot (F3-LOG, step 3). */
#define FRICTION_CRAWL      367.0f   /* PWM */
#define FRICTION_FAST       178.5f
#define FRICTION_PACE       3.65f    /* counts per tick */
#define FRICTION_SHARE      0.8f
#define FRICTION_TICKS      6
#define LEAN_PER_SPEED      0.09f    /* deg per count per tick: lean while rolling; the belt's plants say 0.06 to 0.12 */
#define WHEEL_COASTS        0.64f    /* of its speed a wheel keeps in a tick while the belt is loose: exp(-5 ms / 11 ms) */

/* ---- feedback on commands under way, newest first (design_control.py) ---- */
#define ROLL_PASTS 6
static const float ROLL_PAST[ROLL_PASTS] = {0.1758f, 0.1837f, 0.1920f, 0.2007f, 0.2098f, 0.1470f}; /* 2.0.3: with 1.5 times the gains, 1.3 times 2.0.2's */

/* ---- the frame rings near 48 Hz under the reaction wheels' torque, and the angle sensor sits on it (2.0.1; data pack, results/motors.md) ----
   What the sideways loop reads goes through the mean of 4 ticks, twice: nothing of 50 Hz, a fiftieth and less of 44 to 55 Hz, and 3 ticks late,
   which ROLL_PAST knows. 2.0.0 fed the ringing back with a gain of 2 to 3 and swung on it at 47 Hz. */
#define CALM_TAPS 7
static const float CALM[CALM_TAPS] = {0.0625f, 0.125f, 0.1875f, 0.25f, 0.1875f, 0.125f, 0.0625f};
/* Front to back (2.0.1): between the drive motor and the body there is a spring (data pack, results/drive_sway.md: 17 to 22 Hz, little
   damping). The gains of 2.0.0 left no margin against it. 2.0.2: with the stiffer law of S23 (the tyre's resistance asks for it: data pack,
   results/tyre.md) the commands under way count 1.4 times as much; 2.0.3: stiffer again, 1.9 times that; margins from design_control.py, on the plant with the spring. */
#define PITCH_PAST_1 0.192f
#define PITCH_PAST_2 0.198f
#define PITCH_TORQUE 0.144f              /* PWM per PWM of motor torque on its way */

/* ---- limits ---- */
#define OPPOSED_ACC_MAX   1500.0f     /* units/s2 of A - B */
#define COMMON_ACC_MAX    1500.0f
#define CATCH_ACC_MAX     3000.0f     /* 2.4.0: of A - B while it is caught out of his hands: nearly all the motors have. Flight 1: the catch asked for 1500, the
                                         commands went to 1100 of 3500, and the body leaned 1.2 deg further before it turned */
#define CATCH_TICKS       100         /* for half a second from the tick he let go */
#define FLY_STEP          800.0f      /* CT-8, per tick */
#ifndef TRIM_MAX
#define TRIM_MAX          2.2f        /* deg the opposed speed may shift the roll target by (CT-14). 3.0.0: was 1.5. Where the floor moves the balance point by 2 deg
                                         within a wheel's turn or two, the trim stood at its limit, A - B ran to theirs and it fell sideways (simulated on the tight belt:
                                         9 runs of 960, all of them the 3 robots in 160 whose floor does that; none with 2.2) */
#endif
#define HELD_DRIVE_CMD    300.0f      /* in the hand: command per count per tick of room up to HELD_DRIVE; SF-14 ends the start above SF14_DRIVE */
#define SOFT_COMMON       10.0f       /* 1/s: in the hand A + B is held near 0, or the stronger motor's wheel runs on in the hands */
#define HOLD_FOLLOWS      20.0f       /* 1/s: in the hand, once the wheels are at half their bound, the target follows the body within 0.05 s */
#define HOLD_RETURNS      60.0f       /* deg/s: free, it goes back to the balance point */
/* ---- a planned drive (2.1.0; S30-LOG, C2) ----
   The speed asked for follows a plan whose change changes slowly, and the lean that goes with it is asked for in advance. CT-9's rates stay: 6 counts a
   tick more in a second and 10 less. */
#define DR_JERK           20.0f       /* counts a tick per s2; twice that to stop */
#ifndef DR_NEAR
#define DR_NEAR           2.0f        /* 1/s: near the speed it is to have, the change gets smaller */
#endif
#define DR_UP             6.0f        /* counts a tick per s. S9: at 10, robots with a late sensor began to swing and fell */
#define DR_DOWN           10.0f       /* the most CT-9 allows */
#define DR_ACC            0.06f       /* deg of lean for each count a tick per s ... */
#define DR_HOLD           0.5f        /* ... and what the tyre's resistance to rolling asks for ... */
#define DR_ON             1.0f        /* ... all of it from this speed on ... */
#define DR_FADE           4.0f        /* ... and half of it gone at this one: the faster the wheel rolls the less the tyre resists */
#define DR_LEAD           9.0f        /* 1/s: how fast the lean follows */
#define DR_LET            2.0f        /* counts a tick: slower than this, the drive is over */
/* A wheel that rolls turns the body and the reaction wheels hold against it, until they are at STEER_WHEEL. When the heading then strays, it rolls slower. */
#define DR_TYRE           0.5f        /* how fast it is learned how much this tyre resists: for each count a tick that is missing, in a second */
#define DR_TYREMOST       3.0f
#define DR_EASES          0.2f        /* 1/s: so gradually it slows down for the heading's sake */
#define DR_STRAY          6.0f        /* deg off from which it does ... */
#define DR_STRAYS         4.0f        /* ... and fully at so much more */
#define DR_FULL           35.0f       /* units: ... if a wheel is this fast; from OVER less on, a little */
#define DR_OVER           30.0f
#define DR_SLOW           1.0f        /* counts a tick: down to this */
/* How strong the drive motor is today is learned while it rolls (Q58). */
#define DR_KNOWN          3.0f        /* counts a tick: slower, friction decides */
#define DR_GIVEN          100.0f      /* PWM beyond the friction's */
#define DR_TAU            12.0f       /* ticks: the motor's own lag */
#define DR_PRIOR          150.0f      /* so much rolling (counts) an ordinary motor counts for */
#define DR_MEMORY         2000.0f     /* and what is older than this fades */
#define DR_WEAKEST        0.6f
#define DR_STRONGEST      1.1f
#define DR_STRONGEST_CMD  4700.0f       /* PWM: so far the drive command goes for a weak motor's sake */
#define SPEED_TOP         8.0f        /* counts a tick. 2.0.3: the joystick asks for 12. Held for 2 s the wheel ran on to 18 or 20, the floor let go and the body spun (S25-LOG) */
#define PITCH_TRIM_RATE   0.045f      /* 1/s, later; at the start 1 / (time + 0.2 s), as a mean would learn. 2.0.3; 2.0.2 had 0.15, 2.0.1 0.5, and the trim ran after every swing (S23) */
#define PITCH_FALL        49.4f       /* 1/s2, data pack: w2 */
#define PITCH_REACTION    -5.10f      /* deg/s2 per count per tick per second, data pack, belt: c */
#ifndef PITCH_TRIM_MAX
#define PITCH_TRIM_MAX    1.5f
#endif
#ifndef PITCH_TRIM_AWAY
#define PITCH_TRIM_AWAY   3.5f        /* 2.7.0: on the way home and in a drive by distance. Flight 3: one run stood at +0.3 deg before "come home" and at -2.2 after; what the
                                         trim could not take, the wheel rolled off. Afterwards the limit comes back to PITCH_TRIM_MAX as slowly as the trim learns */
#endif
#ifndef TRIM_AWAY
#define TRIM_AWAY         1.2f        /* 1/s: the fastest the trim learns from a hold on its place that stays used ... */
#endif
#ifndef TRIM_HOLD_COUNTS
#define TRIM_HOLD_FROM    90.0f       /* ... PITCH_TRIM_RATE up to so many counts of it (0.6 cm: a stand uses 20 to 30, a sweep's push more) ... */
#define TRIM_HOLD_COUNTS  15.0f       /* ... and as much again for every so many counts beyond (0.1 cm) ... */
#endif
#define TRIM_HOLD_SHARE   0.005f      /* ... smoothed with this share a tick (a second) */
#ifndef PLAN_STANDS
#define PLAN_STANDS       100u        /* ticks (0.5 s) */
#endif
#ifndef TRIM_SOON
#define TRIM_SOON         0.2f        /* s: the pitch trim learns at 1 / (the time it has stood + this): fast at first */
#endif
#ifndef START_STILL
#define START_STILL       5.0f        /* deg/s: ... all of it while it tips no faster front to back (held still, the gyro's noise is 2 to 3) ... */
#endif
#ifndef START_MOVES
#define START_MOVES       15.0f       /* ... and none of it from this speed on */
#endif
#ifndef START_PITCH
#define START_PITCH       1.0f        /* deg from the zero that the pitch trim may begin at */
/* 2.9.2 (F16): after it was raised the robot balances at a reading behind the one it balances at later: 2 to 3.5 s after the motors came on the 23 starts
   of flights 2 to 4 read 0.9 deg behind where they stood a minute later (21 of 23; the one start raised from its front 1.0 in front), the more the faster
   the body came up (0.027 deg per deg/s), and from 7 s on they read as later. Why is not known. A trim that began at the hand's angle or at none learnt
   that with the wheel: it rolled 5.5 cm forward in 2 s (22 of 23 forward, up to 22 cm) and came back in the next 3 (data pack, results/catch-apart.md). */
#ifndef START_LAGS
#define START_LAGS        0.027f      /* s: the trim begins behind by this times the speed at which the body comes up ... */
#endif
#ifndef START_LAG_MOST
#define START_LAG_MOST    1.2f        /* deg: ... by this at most ... */
#endif
#ifndef LEAN_SOON
#define LEAN_SOON         0.27f       /* deg per count per tick: ... and in the first SOON_FOR s of the run a wheel that rolls under a standing body says so much of
                                         the balance point (later LEAN_PER_SPEED, 0.09: the trim then learns three times as fast from the way the wheel rolls; not
                                         while it turns. In the model, with the flown reading in it, the catch rolls 5.5 cm with neither, 4.5 with the first and
                                         3.8 with both. 0.45 gives 3.4 and is not taken: the way home then missed by over a metre in 5 of M22's 54 runs for 2, and
                                         2.0.1's trim, which learnt fast for good, ran after every swing of the wheel, S23) */
#endif
#ifndef SOON_FOR
#define SOON_FOR          3.0f        /* s */
#endif
#endif
#define WHEEL_FULL        100.0f      /* from here a wheel is asked for less and less ... */
#define WHEEL_END         115.0f      /* ... and here for no more: a fall that is lost must not race it. CD-22: from what the motors were measured to do
                                         (were 58 and 70, then 80 and 95). 2.9.2: 20 higher with SF-3's stops; 15 below its 130, because a wheel under a
                                         full push gains 5 to 9 units while the law lets go */
#define APART_RAMP        20.0f       /* units a second */
#define REST_SPEED        0.3f        /* units: slower, a wheel has no direction of its own */
#define REST_TURN         5.0f        /* units/s2 a wheel at rest must be asked for the other way before its motor is turned round */
#define PRIMED            0.7f        /* of the command that just holds its speed: a wheel that is let run keeps its driver that far up, so the next push is there in a tick */
#define BRAKE_FROM        30.0f       /* units/s2 a wheel would have to give by braking before its motor is reversed for that ... */
#define BRAKE_KEEP        5.0f        /* ... and with less than this left to brake it is let run again */
#define COMMON_SLACK      150.0f      /* units/s2 of A + B that may go missing before a motor is reversed for them, outside a turn's burst */
#define LETDOWN_SLACK     20.0f       /* ... and while the wheels are let down after a burst. Both turn the same way then: a wheel can speed up at once but
                                         slow down only by braking, so every correction of the balance speeds the pair up, whichever way it goes. With 150
                                         the pair ran up to 100 and stayed there, and 120 of 200 random robots did not finish a turn of 90 deg. The same holds
                                         whenever both turn the same way: standing, one that had run through standstill let the pair run away, the floor
                                         let go, and the heading hold kicked it back, again and again (F3-LOG) */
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
#define STRENGTH_HARD     150.0f      /* units/s2 a wheel is to gain: a hard push */
#define STRENGTH_SPEED    5.0f        /* units: slower, friction decides, not the motor (S9: from 1 on, a wheel with more friction got too much help) */
#define POSITION_STANDING 1500.0f     /* counts of error the position hold acts on (CT-10) */
#define POSITION_DRIVING  2000.0f     /* 2.0.3: was 600. How hard the drive may insist on its speed: with 600 some robots crawled at 3 counts a tick and others ran on to 20 */

/* ---- 2.3.0: the driving laws aboard (F7-LOG). 0 is the law above, unchanged: a walk of 8 counts a tick, 0.11 m/s ----
   1 a stride: 16 counts a tick (0.21 m/s). 2 a run: 23 (0.31 m/s; SF-5 counts from 25), which never slows down for the heading's sake, keeps its wheels
   wound while it stands and lets the heading go when they are used up. 3: a run that leans into its curves. From 1 on a wall is felt, and a diagonal
   direction is a curve. */
/* 2.4.0 (F8): law 1 was the stride (16 counts a tick, up at 7 a second): on flight 1 it was no straighter than the runs (2.2 deg against 2.5 and 2.7) and went
   0.6 m less far. In its place the dash: the run that holds its line, off the mark nearly twice as fast (1.5 s to its speed, not 2.7). */
/* 3.0.0 (F19, the owner: "faster"; SF-5 counts from 38 now, and from 55): the dash and the runs have DRIVE_FAST, where 2.9.4 had 21.5. */
#ifndef DRIVE_FAST
#define DRIVE_FAST        25.0f       /* counts a tick: 0.33 m/s (2.9.4: 21.5). Simulated on the tight belt, laps of 83 cm: 16 of 16 whole in 240 s with 21.5, 15 of 16
                                         in 200 s with 25, 8 of 12 with 30 (three fell): so far the simulation carries */
#endif
/* 3.1.0 (F20, the owner: "faster: 0.5 m/s on legs of 1.5 to 2 m, brisk starts and stops, still soft"; SF-5 counts from 52 now, and from 70): driving
   law 3 is the sprint. It plans DRIVE_SPRINT, gets there in 2 s and stops in 2.4, leans into its arcs, and no leash slows a drive by distance of its. */
#ifndef DRIVE_SPRINT
#define DRIVE_SPRINT      38.0f       /* counts a tick: 0.5 m/s */
#endif
#ifndef SPRINT_UP
#define SPRINT_UP         20.0f       /* counts a tick per s */
#endif
#ifndef SPRINT_DOWN
#define SPRINT_DOWN       16.0f
#endif
#ifndef SPRINT_JERK
#define SPRINT_JERK       3.0f        /* times DR_JERK */
#endif
#ifndef SPRINT_SLOWS
#define SPRINT_SLOWS      8.5f        /* counts to go for each (count a tick) squared, as GO_SLOWS for the other laws */
#endif
static const float DRIVE_TOP[DRIVE_VARIANTS] = {SPEED_TOP, DRIVE_FAST, DRIVE_FAST, DRIVE_SPRINT}; /* the wheel runs a little ahead of its plan, and SF-5 counts from SF5_HIGH */
static const float DRIVE_UP[DRIVE_VARIANTS] = {DR_UP, 14.0f, 8.0f, SPRINT_UP}; /* counts a tick per s: 23 are reached after 3 s and half a metre */
#define CURVE_SHARE       0.8f        /* of its speed in a curve */
/* 3.4.0 (F25, the owner: "then more top speed, up to 0.65 m/s, if the falls allow it"; SF-5 stays at 52 and 70): set 5's sprint plans RIDE_SPRINT and keeps RIDE_RESERVE
   free below what its motor can turn. What made 42 fall forward in 3.1.0, the drive's command at its end, is what the reference of set 5 now counts with. */
#ifndef RIDE_SPRINT
#define RIDE_SPRINT       42.0f       /* counts a tick: 0.56 m/s */
#endif
#ifndef RIDE_RESERVE
#define RIDE_RESERVE      10.0f       /* counts a tick (ANS_RESERVE: 14) */
#endif
#ifndef RIDE_AFTER_ARC
#define RIDE_AFTER_ARC    1           /* 1: once its arc is over a drive brakes as every drive of set 5 (simulated: as set 4 it crept on for 4 s and 32 cm after a quarter circle) */
#endif
static bool ride_arced; /* a drive by distance while its arc goes round: there set 5 plans and brakes as set 4 does (go_step) */
static bool ride_knows(void); /* set 5, once it has learned its own lean (ride_learns) */
/* 3.7.0, set 8 (the owner, F28: "a lean is held by the curve and its speed, not by the wheels"). A circle of radius R at speed v leans by atan(v2 / (g R)): the
   lean is the speed's. What the heading costs is the reaction wheels' (A + B): on the fitted tyre about 0.3 units for every degree, at any speed (it is the tyre's
   rubbing on the floor; a leaning wheel's own rolling round, as a cone does, is a small part of it: ALGORITHM.md, chapter 10). So an arc that goes round under
   set 8 begins at the speed it rolls at and gets faster while the wheels pay for its turn and its lean has room, up to the lean the owner allows (LEAN_SIDE) and
   the reserve below the wheel-speed stop: the faster it is round, the less time the wheels pay for. In a limit run (69 02 VV) it speeds up until its circle
   leans VV degrees, whatever the wheels pay: there the lean is what is looked for. */
#ifndef LEAN_ARC_UP
#define LEAN_ARC_UP       12.0f       /* counts a tick per s (0.16 m/s2): the most its planned speed changes by */
#endif
#ifndef LEAN_ARC_GAIN
#define LEAN_ARC_GAIN     0.3f        /* counts a tick per s for each unit/s2 the wheels pay */
#endif
#ifndef LEAN_ARC_EASES
#define LEAN_ARC_EASES    4.0f        /* 1/s: so fast the price is read */
#endif
#ifndef LEAN_ARC_ROOM
#define LEAN_ARC_ROOM     1.0f        /* deg below the limit of the lean from which on it gets no faster */
#ifndef ROUND_CRAWL
#define ROUND_CRAWL       6.0f        /* counts a tick, 0.08 m/s: a round's straight (3.8.0, set 9) */
#endif
#ifndef ROUND_BRAKES
#define ROUND_BRAKES      12.0f       /* counts a tick per s: into the crawl and out of it (with 24 the same falls and 15 cm less of a track) */
#endif
#endif
#ifndef LEAN_ARC_TOP
#define LEAN_ARC_TOP      46.0f       /* counts a tick: 0.61 m/s (the reserve below SF-5 bounds it before: 42) */
#endif
#ifndef LEAN_ARC_LEAST
#define LEAN_ARC_LEAST    22.0f       /* counts a tick: 0.29 m/s */
#endif
static float arc_fast;                /* 3.8.0, set 9: counts a tick the round had before its straight */
static bool  arc9;                    /* 3.8.0, set 9: an arc was under way in the tick before */
#ifndef RING_UNDER
#define RING_UNDER      3.0f     /* counts a tick */
#endif
#define RING_CAN_FALLS  2.0f     /* 1/s: what the plan can falls quickly ... */
#define RING_CAN_RISES  0.3f     /* ... and comes back slowly */
static float ring_doubt;              /* 1/1024: the fence's doubt as the ring was placed (0: no ring) */
static float ring_can;                /* 3.9.1, set 11: counts a tick: what the plan's own limits leave a ring, smoothed (0: not known yet) */
static float arc8, arc_pays;          /* counts a tick: what an arc under set 8 may plan now; units/s2 of A + B its heading costs, eased (positive: the wheels pay for the turn) */
static float drive_top(void)
{
    if (set_eight() && control_arcs() && variant_drive() == DRIVE_VARIANTS - 1) { return dialled(DIAL_ARC_TOP, LEAN_ARC_TOP); }
    return ride_knows() && !ride_arced && !control_arcs() && variant_drive() == DRIVE_VARIANTS - 1 ? dialled(DIAL_SPRINT, RIDE_SPRINT) : DRIVE_TOP[variant_drive()];
}
#ifndef ANS_RESERVE
#define ANS_RESERVE       14.0f       /* counts a tick */
#endif
#ifndef ANS_RESERVE_OLD
#define ANS_RESERVE_OLD   24.0f       /* ... once the old law has the robot: it catches with less than full power (the model before F23: 20 falls in 288 runs of flight 9's day for 27 with 14) */
#endif
/* 3.3.0: how fast it may roll is also what the two reaction wheels have left. In a curve the lean grows with the speed, and with both wheels run up together a
   push bends the drive and no wheel is left to hold it (two of 32 simulated runs with pushes at 0.45 m/s and A + B near 155 fell so). */
#ifndef ANS_DEEP
#define ANS_DEEP          110.0f      /* units of A + B from which on its top speed goes down ... */
#endif
#ifndef ANS_DEEP_SLOWS
#define ANS_DEEP_SLOWS    0.35f       /* ... so many counts a tick for each unit more ... */
#endif
#ifndef ANS_DEEP_LEAST
#define ANS_DEEP_LEAST    14.0f       /* ... to this */
#endif
#ifndef ANS_FRICTION
#define ANS_FRICTION      600.0f      /* PWM the drive's friction takes at speed */
#endif
#ifndef ANS_AHEAD
#define ANS_AHEAD         6.0f        /* 3.3.0: counts a tick the wheel of the set that always answers may be ahead of its top speed before its plan gives way */
#endif
#define GOVERN            2.0f        /* what a wheel has beyond the top speed and a count a tick more comes off its plan so many times over */
/* 3.1.2 (F22): the speed does not run away. Flight 8 rolled 34 counts a tick on 4,000 PWM; its limit is 6,048. */
#ifndef ARC_TOP
#define ARC_TOP           31.0f       /* counts a tick, 0.41 m/s: the most in an arc */
#endif
#ifndef ARC_SLOWEST
#define ARC_SLOWEST       12.0f
#endif
#define WORKS_EASES       10.0f       /* 1/s: the drive's command, smoothed over 0.1 s ... */
#ifndef WORKS_FROM
#define WORKS_FROM        4700.0f     /* PWM: ... beyond this it is short of what the balance may need ... */
#endif
#define WORKS_COUNT       150.0f      /* ... and each so many beyond count as a count a tick too fast */
#define CURVE_LEAN        0.001356f   /* deg of lean into a curve for each count a tick and deg/s: v w / g, a count a tick being 0.0133 m/s */
#ifndef CURVE_LEAN_MOST
#define CURVE_LEAN_MOST   1.5f
#endif
#define CURVE_LEANS       4.0f        /* deg/s: so fast the lean comes and goes */
/* 3.1.0 (F20): in an arc and in a curve that is asked for, the lean is the rider's: tan lean = v w / g with the rate the course goes round at, up to
   ARC_LEAN_MOST (the owner allows 12 deg; SF-1 stops at 15 from the zero, as ever). The trim sideways may follow by ARC_TRIM there: the lean a real
   tyre asks for is not known to a degree. */
#define ARC_LEAN          2.366e-5f   /* tan of the lean for each count a tick and deg/s */
#ifndef ARC_LEAN_MOST
#define ARC_LEAN_MOST     11.0f
#endif
#ifndef LEAN_SIDE
#define LEAN_SIDE         12.0f       /* deg: 3.7.0, set 8 (the owner, F28: "planned lean may go to 12 degrees sideways") */
#endif
#ifndef ARC_LEANS
#define ARC_LEANS         20.0f       /* deg/s */
#endif
#ifndef ARC_TRIM
#define ARC_TRIM          4.0f        /* deg */
#endif
#ifndef ARC_FELT
#define ARC_FELT          0.7f        /* the share of the lean that goes by the turn the gyro feels; the rest by the turn that is planned */
#endif
#define ARC_FELT_EASES    25.0f       /* 1/s */
#ifndef ARC_FOLLOW
#define ARC_FOLLOW        0.0f        /* in an arc the law sideways aims at the lean the circle asks for (0), at the lean the body has (1: A - B only damp), or between.
                                         Simulated, 1 leant in too little and too late: the steering alone does not tip it in */
#endif
#ifndef ARC_FOLLOWS
#define ARC_FOLLOWS       8.0f        /* 1/s */
#endif
#define ARC_TRIMS         2.0f        /* deg/s: so fast that bound comes and goes */
/* A wall: the wheel stays behind its plan and does not catch up, while the motor works. Then it lets go: the plan is the wheel's speed, it rolls back
   RETREAT counts and stands; nothing more is driven until the stick is released. */
#define BUMP_FROM         3.0f        /* counts a tick planned: slower, nothing is felt */
#define BUMP_SLOW         0.4f        /* the wheel lacks this share of its planned speed ... */
#define BUMP_SLOWEST      2.5f        /* ... and at least so many counts a tick ... */
#define BUMP_GAINS        0.05f       /* ... gains less than so many counts a tick in a tick ... */
#ifndef BUMP_EFFORT
#define BUMP_EFFORT       800.0f      /* ... while the motor's torque is so many PWM above what that speed takes: the effort (until 2.9.4: 500; the tight belt's
                                         drive takes 200 to 300 more than the belt model knows); */
#endif
#define BUMP_JOLT         25.0f       /* or the body tips the way it rolls at so many deg/s: the jolt */
#ifndef BUMP_TICKS
#define BUMP_TICKS        16          /* for 80 ms (until 2.9.4: 8). 3.0.0 (F19): on the tight belt a wheel that sticks for a moment as it sets out lags its plan by 5 to 8
                                         counts a tick while the motor works: that was "a wall", the answer to a wall is gentle, and the robot fell forward on the
                                         open floor. Simulated, 512 runs with drives: 51 fell; with 80 ms and 800 PWM: 8. The wall run: 82 of 128 whole for 72.
                                         A hard touch is felt by its jolt, as before (TOUCH_JOLT, 10 ms) */
#endif
#define BUMP_BEHIND       600.0f      /* or the wheel is so many counts behind its plan, 4 cm (a cushion gives: nothing jolts; free drives: 350, 1 in 10 beyond 700) ... */
#define BUMP_ROLLED       5.0f        /* ... after it rolled at so many counts a tick in this drive (a wheel that never got going: BUMP_STUCK behind, 13 cm) ... */
#define BUMP_STUCK        2000.0f
#define BUMP_LOST         0.6f        /* ... and has less than this share of the speed it had, and of its plan's ... */
#ifndef BUMP_SLOW_TICKS
#define BUMP_SLOW_TICKS   20          /* ... for 0.1 s */
#endif
#define BUMP_FORGETS      1.0f        /* ... of the last second or so */
#define BUMP_BRAKES       2.0f        /* counts a tick per second: in a drive by distance, a plan that slows down faster than this feels the touch alone (2.7.0).
                                         Only there: a stick's drive that slows to a walk before a soft wall must still feel it by the wheel that stays behind */
#define SIDE_ON           4.0f        /* 2.7.0, a touch from the side: deg within which the heading was where the steering wants it, in this drive ... */
#ifndef SIDE_OFF
#define SIDE_OFF          8.0f        /* ... and so many deg off it ... */
#endif
#ifndef SIDE_TICKS
#define SIDE_TICKS        50          /* ... for 0.25 s since ... */
#endif
#define SIDE_ROOM         50.0f       /* ... while its fastest reaction wheel is under this: wheels that are spent cannot steer either, and that is no touch */
/* 2.5.0: the touch itself. Flight 2 met two walls at 0.24 and 0.31 m/s: the body tipped by 1 to 2.6 deg within 20 ms, and 30 ms after the touch the motor,
   stopped by its belt, threw the body back at 150 to 200 deg/s; the wheel's speed fell only after that, so nothing above felt it in time. What the wheel and
   gravity do not explain of the pitch rate's change over 4 ticks is 5 to 12 deg/s in a free drive, 35 at most in all of flight 2's; at a wall 84 to 202,
   at a carpet's edge 52. */
#define TOUCH_SPAN        4           /* ticks */
#ifndef TOUCH_JOLT
#define TOUCH_JOLT        45.0f       /* deg/s unexplained ... */
#endif
#define TOUCH_TICKS       2           /* ... for so many ticks */
#define TOUCH_ROLLS       2.0f        /* counts a tick the wheel really rolls: slower, a jolt is no wall */
#ifndef JOLT_WAITS
#define JOLT_WAITS        12u         /* ticks after the drive's command changed its sign in which a jolt is no wall (3.7.0, set 8): the motor is in the belt's play */
#endif
#ifndef WALL_PUSH
#define WALL_PUSH         750.0f      /* PWM towards a wall it has felt, until it has rolled WALL_CLEAR back: there the wall answers the body itself, and a little is
                                         enough (flight 2: 3600 PWM into the wall threw the body back at 200 deg/s) */
#endif
#ifndef WALL_LEANS
#define WALL_LEANS        3.5f        /* deg towards the wall: flight 2's two touches tipped the body 1 to 2.6 deg before they threw it back */
#endif
#ifndef WALL_CATCH
#define WALL_CATCH        2000.0f     /* PWM at most while it catches itself after a touch. With all the motor has (5800) the body came back so fast that it swung
                                         past upright and the wheel was at the wall again, 0.3 s later and faster (simulated, 16 robots at 0.28 m/s, two walls a
                                         run: whole 5 with 5800, 8 with 3000, 10 with 2000, 8 with 1400; 2.4.0: 4) */
#endif
#ifndef WALL_CLEAR
#define WALL_CLEAR        300.0f      /* counts, 2 cm */
#endif
#define WALL_WAITS        600         /* ticks: 3 s */
/* 3.7.0 (F28, the catch map; the owner, F9: SF-21 is not sacred): a shove is no wheel in the air. Shoved front to back, the body tips one way while the wheel
   runs after it, and for the first tenths of a second the pitch rate shows the shove and not the wheel's answer: SF-21 took that for a wheel without hold and
   switched the motors off 0.13 s into a catch (simulated: every shove from 120 deg/s on, at 2 to 6 deg of lean, where the wheel can catch 258). Under set 8
   it waits while the body falls off its plan by FALL_FROM or more (w times the lean plus the rate, against what the plan asks), for FALL_WAITS and
   SWEPT_TICKS after. A robot lifted or held still does not fall and is stopped as before. One that is swung to and fro in the hands
   is not: while the rule waits, a wheel in the air reaches its top speed, and then the rule, which sees only a change of the wheel's speed, has nothing left
   to see. SF-5's wheel speed, SF-3's reaction wheels and SF-1's lean, which wait for nothing, end it then (simulated: lifted and swung, off after 1.3 s in the
   middle and 3.6 at most, where set 7 needs 0.2 and 0.8; in 1,200 such runs every one was stopped, the last after 5.4 s).
   The second attack (F28): the wait was counted as ticks in a row, and one tick without a fall began it anew. A robot held softly in the hands and swung
   to and fro passes through "no fall" twice a swing: its motors stayed on for 5 to 8 s where they went off after 1 (simulated, 16 robots), and for some
   not at all. So the wait is a purse: a falling tick takes two from it, every second tick without a fall gives one back (2 s fill it), and it holds
   FALL_WAITS falling ticks; motors off, it is full. One catch has its half second as before; a body that keeps falling to and fro has spent the purse
   after about a second (simulated, the same 16 robots, held on the floor and swung: off after 1.9 to 2.6 s, every one by this rule; set 7: 1 to 1.6). */
#define FALL_FROM         40.0f       /* deg/s */
#ifndef FALL_WAITS
#define FALL_WAITS        100u        /* ticks: 0.5 s (0 on the PC: the rule as it was, for a comparison) */
#endif
#ifndef TOUCH_FIRM
#define TOUCH_FIRM        60          /* ticks after a touch, and after it left the wall, in which the belt's slack is not taken up gently: the catch cannot wait for that */
#endif
#ifndef RETREAT_SPEED
#define RETREAT_SPEED     6.0f        /* counts a tick */
#endif
#define RETREAT_UP        25.0f
#define RETREAT_DOWN      25.0f       /* counts a tick per s: how the plan slows down after the catch at a wall */
#define RETREAT_COUNTS    2250.0f     /* 0.15 m */
#define RETREAT_MOST      800         /* ticks: a retreat that has not got there in 4 s ends where it is (something is behind it too, or its wheels are spent) */
#define SWEPT_TICKS       60u         /* 0.3 s after a sweep or a retreat SF-21 still waits */
/* Variant 2 of the turns rolls on while it sweeps, and then back to where it stood. */
#define ROCK_UP           12.0f       /* counts a tick per s */
#define ROCK_BACK         4.0f        /* counts a tick */
#define ROCK_HOME         200.0f      /* counts: so near, it stops */

/* ---- 2.5.0: home (F9-LOG) ----
   The tick he lets go, the robot is at home: that place and that direction are kept for the whole run, through turns, drives, curves and a touch
   at a wall. Where the wheel stands is counted from there, from the wheel's own counts and the heading (x ahead as home faces, y to its left); and
   where the plan has it, from the planned speed and the course. Standing with nothing asked, it rolls to the plan's place, as far as that lies the
   way it faces: a quarter turn later the other half is in reach. In a drive the heading aims a little beside the course, back onto
   the line. "Come home" (command 64): the shorter turn that points its front or its back home, the drive there, the turn to home's direction. */
#define STEP_FROM         300.0f      /* counts (2 cm) from where the plan has it, the way it faces: it rolls there, a small drive of its own ... */
#define STEP_THERE        100.0f      /* ... until it is this near ... */
#define STEP_GAIN         0.005f      /* ... at so many counts a tick for each count that is left ... */
#define STEP_TOP          4.0f        /* ... and no faster than this (5 cm/s) ... */
#define STEP_WAITS        100         /* ... once it has stood for half a second with nothing asked ... */
#define STEP_MOST         1200        /* ... and for 6 s at most: then something holds it, and this is its place */
#define SILK_CREEP        5.0f        /* counts a tick: 7 cm/s ... */
#define SILK_CREEP_MOST   14.0f       /* ... 19 cm/s at most ... */
#define SILK_CREEPS       0.006f      /* ... for each count it is off */
#define SILK_STAYS        902.0f      /* counts (6 cm), 3.9.0, set 10: standing calmly so near its mark it stays, and the mark moves (the owner, F30) */
#ifndef LINE_IN_GO
#define LINE_IN_GO        1
#endif
#ifndef HOME_AIM
#define HOME_AIM          0.008f      /* deg of heading for each count the wheel is beside its line (6 deg for 5 cm) */
#endif
#ifndef HOME_AIM_MOST
#define HOME_AIM_MOST     8.0f
#endif
#ifndef HOME_AIMS
#define HOME_AIMS         6.0f        /* deg/s */
#endif
#ifndef HOME_AIM_FROM
#define HOME_AIM_FROM     3.0f        /* counts a tick planned: slower, the heading is the course */
#endif
#define HOME_NEAR         600.0f      /* counts (4 cm): nearer, it is at home and no drive is made */
#define HOME_MISSED       1500.0f     /* counts (10 cm): standing further from home than this once its drive is over, it sets out again */
#define HOME_TOP          16.0f       /* counts a tick: the way home is driven at 0.21 m/s (rolling costs the reaction wheels by the second, not by the metre) ... */
#define HOME_SUITS      45.0f   /* A + B with which a drive has most to spend (what 2.5.0 let standing wheels down to: its CALM_SUITS in control_turn.c), on the side rolling takes them from */
#ifndef HOME_WAITS
#define HOME_WAITS      1400    /* ticks at most that the drive home waits for its reaction wheels to be let down */
#endif
#define HOME_TURN_COSTS   1.1f        /* A + B a degree of turning takes, about */
#define HOME_TURN_WEIGHS  0.3f        /* ... and what a degree more of turning counts against wheels that suit the drive better */
#define HOME_TRIES        5           /* so often it sets out again when its reaction wheels were spent on the way */
#define HOME_BUMPS        2           /* ... and so often of those after a touch on the way (2.7.0) */
#define HOME_SLOWS        30.0f       /* ... and slower towards its end: counts to go for each (count a tick) squared */
#define HOME_BACKS        100.0f      /* deg: home further round than this, it backs home */
#define HOME_TURNS        3.0f        /* deg: less is not turned for: the drive steers there as it sets out */
#define HOME_MOST         12000       /* ticks (60 s): after that it faces as at home where it is */
#ifndef HOME_RESTS
#define HOME_RESTS        160         /* ticks it stands before it sets out again */
#endif
#define HOME_SETTLES      1600        /* ticks at most for the last centimetres */
#define HOME_STILL        100         /* ticks */
#define PLACE_MOST        7500.0f     /* counts (0.5 m) the plan's place and the wheel's may be apart: beyond, the plan gives way */
/* Where a wall is likely it drives at a walk: far from home on the way out (it knows how far it has come), and towards where one was felt. */
#ifndef LEASH_FROM
#define LEASH_FROM        10500.0f    /* counts from home (0.7 m): from here the way out is slower ... */
#endif
#ifndef LEASH_TO
#define LEASH_TO          15000.0f    /* ... and from 1.0 m on a walk; the way back is free */
#endif
#ifndef LEASH_GO
#define LEASH_GO          12000.0f    /* 3.0.0: counts (0.8 m) further out for a drive by distance, whose order says how far the floor goes: from 1.5 m, a walk from 1.8 m */
#endif
#define TOUCH_NEAR        7500.0f     /* counts (0.5 m) before where a wall was felt, driving towards it: a walk */
#ifndef WALL_WALK
#define WALL_WALK         SPEED_TOP   /* counts a tick: that walk */
#endif
#define TOUCHES           4

/* ---- after a drive ---- */
#define ROLL_OUT      60              /* ticks: so long after it the heading is still steered as in it (control_turn.c) ... */
#define ROLL_OUT_MOST 300             /* ... and up to so long while the wheel still rolls. Not longer: one that rocks would be steered for ever (S25) */
#define ROLLS_ON      1.5f            /* counts a tick */
#define ROLLS_PLAN    0.5f            /* counts a tick planned: less is the plan's last rest, kept alive by a wheel that rocks (2.5.0) */
#define ROLL_CALM     0.15f           /* share a tick: the wheel's speed, smoothed */

/* ---- the slack of the drive belt: a gentle push closes it before the law pushes the body ---- */
#define TAKE_UP_LEAST  130.0f          /* PWM the law must ask for, towards the loose side; 2.0.2: was 170 at 360 PWM a degree, 2.0.0 had 286 */
#define TAKE_UP_SPEED  2.52f           /* counts per tick the motor may reach in the gap ... */
#define TAKE_UP_MORE   3.96f           /* ... and this much more for every 1000 PWM the law asks for */
#define TAKE_UP_START  528.0f         /* PWM that sets the motor going */
#define TAKE_UP_GAIN   20.4f         /* PWM per count per tick of speed it lacks */
#define TAKE_UP_MOST   900.0f         /* PWM, whatever happens */
#define BELT_TIGHT     1.18f           /* counts from its end the gap counts as closed */

/* ---- 3.0.0 (F19, CT-38): the drive is learned, nothing of it is told by hand ----
   Flight 6: with a tension wheel on the belt there was no slack left and the drive took 1.6 times the push; the firmware believed its 8.5 counts,
   crossed a gap that was not there with 900 PWM at most while the wheel stood still for 0.3 s and more, and fell twice. Told 1.0 by hand it flew.
   From now on page 6's slack is only where the belief begins, and that is 1.0 count: the tight belt is the robot now (the owner, F19).
   The slack: a motor in a gap turns at once under the gentle push that crosses it. One that stands under that push has the belt against it: the gap
   ends where it stands, the law's own push takes over in the next tick, and the belief moves there (down within the first pushes on a tight belt,
   whatever was told). Nothing shows as surely that a gap is wider than believed (the body's answer was tried: the spring between motor and body
   answers a motor in the gap too; and a belief that crept back up to try cost 3 clean quarter turns in 10), so the belief never grows by itself: on a
   loose belt the law pushes straight through the gap, stands and drives, only rougher (2.9.4 with 1.0 told: none of 32 simulated runs fell).
   The friction: rolling evenly at a crawl, what the motor is given beyond what its speed takes is the friction itself. It is read and told (note 14:
   the tension wheel's drive reads 1.9 to 2.4 times the belt model's), and the law does not use it: a drive that rubs more looks to learn_drive like a
   weaker motor, every push of the law's is made larger for it, and the sticky drive holds the body the better for that. With the friction added as
   it was read, and the motor's strength learned only at speed, 38 quarter turns in 100 were clean where 62 are (simulated, the tight belt).
   A wheel that does not move: when the body leans by URGENT_LEAN, tips at URGENT_RATE or a drive is under way, the kick that started nothing is
   over at once and the next is a quarter larger, and the law's own push grows in every tick the motor stands. Standing calmly the kick keeps its
   small steps: there a wheel that jumps too far rocks the body, and the turn waits for it. */
#ifndef URGENT_LEAN
#define URGENT_LEAN    1.0f            /* deg */
#endif
#ifndef URGENT_RATE
#define URGENT_RATE    12.0f           /* deg/s */
#endif
#ifndef SLACK_LEARNS
#define SLACK_LEARNS   0.5f            /* share of the way to where the motor stood */
#endif
#define SLACK_TELLS    1.0f            /* counts: told again (note 14) when it has moved by this, or the friction by RUB_TELLS */
#ifndef RUB_LEARNS
#define RUB_LEARNS     0.004f          /* share a tick while it rolls evenly (a second and a quarter) */
#endif
#define RUB_FROM       1.0f            /* counts a tick: from here ... */
#define RUB_TO         5.0f            /* ... to here the friction is learned; DR_KNOWN and faster, the motor's strength */
#define RUB_EVEN       0.04f           /* counts a tick per tick: speeding up or slowing down less than this */
#define RUB_LEAST      0.7f            /* of the belt model's friction */
#define RUB_MOST       3.2f
#define RUB_TELLS      0.15f
#ifndef RUB_READS
#define RUB_READS      0.72f           /* what this reading makes of the belt model's own friction (simulated, the loose belt's robots: 0.70 to 0.74) */
#endif
#ifndef STUCK_TICKS
#define STUCK_TICKS    3               /* ticks a motor stands under the gap's own push before the gap counts as closed: there is none on this side */
#endif
#define SLACK_NONE     1.0f            /* counts: a belief that has come down to this is none at all (BELT_TIGHT is 1.18: no gap is crossed any more) */
#ifndef STUCK_GRACE
#define STUCK_GRACE    4               /* ticks a motor may stand under the gap's push before that push grows: a free one needs two or three for its first count,
                                          and a push that grew from the first tick threw it across the gap (acceptance M9, M19, M21) */
#endif
#ifndef STUCK_PUSH
#define STUCK_PUSH     750.0f          /* PWM: ... and the push it stands under is this at least. A motor in a gap has only its own friction against it and turns under
                                          half of this; with the 0.8 x TAKE_UP_START this began with, the model's slack belts lost their slack in the belief too
                                          (acceptance M3, M9, M23) */
#endif
#ifndef STUCK_GROWS
#define STUCK_GROWS    30.0f           /* PWM more in every tick the motor stands under a push of the law's (the kick's ticks apart): 6000 a second. 110 was tried: where the floor
                                          holds the standing wheel, as flight 6 shows it (it stands for half a second and more under 400 to 500 PWM), that was a blow ... */
#endif
#define STUCK_MOST     1800.0f         /* ... up to this, and gone by half in every tick it turns */
#ifndef KICK_UP
#define KICK_UP        1.04f           /* a kick that started nothing: the next is this much larger, as until 2.9.4. 1.25 was tried: on a wheel the floor holds, 2.5 % of the
                                          seconds shook (the command there and back by 700 PWM six times a second), which is flight 5's shake; with 1.04: 0.9 % */
#endif
#ifndef KICK_MOST
#define KICK_MOST      2.0f            /* of gain 9 (until 2.9.4: 1.6). 3.0 was built first: on a wheel the floor holds, a kick that starts nothing grows to that, and of 512
                                          simulated runs 1.6 % of the seconds shook; with 2.0: 0.8 % (with 1.6 the wheel rolls 2.2 cm in one quarter turn in ten, with 2.0 1.8) */
#endif
static struct {
    float told;                    /* counts: page 6's slack as last seen; a new one is where the learning begins again */
    float slack;                   /* counts: the belt's slack as learnt; outlives a run, not a power-off */
    float rub;                     /* the drive's friction, as a multiple of the belt model's */
    float told_slack, told_rub;    /* as last told (note 14) */
    bool  known;
} learnt;

#ifndef SWING_LESS
#define SWING_LESS     0.4f            /* 2.9.3: share of the law's answer to leaning and tipping that is left out while the body swings fast */
#endif
#ifndef SWING_RATE
#define SWING_RATE     8.0f            /* deg/s: the fast part of the pitch rate counts beyond this (the gyro's noise is 2 to 3) */
#endif
#ifndef SWING_FROM
#define SWING_FROM     3.0f            /* changes of side still remembered: from here on ... */
#endif
#ifndef SWING_FULL
#define SWING_FULL     2.0f            /* ... and in full so many later */
#endif
#define SWING_SLOW     0.1f            /* share a tick: the slow part follows within 10 ticks */
#define SWING_TICKS    60.0f           /* ticks a change of side is remembered for */
/* 2.9.1 (F14): a crossing that goes to and fro comes on gently. The gap is crossed with TAKE_UP_START and more, whatever the law asked for above
   TAKE_UP_LEAST, and that command comes on at the belt setting's 380 PWM a tick: at once. The body feels the motor start (the spring between them, 17 to
   22 Hz), tips the other way by a few tenths of a degree, the law asks the other way after 6 to 10 ticks and the motor is sent back as hard: to and fro
   11 to 16 times a second, the shake of flights 1 to 4 (16 % of flight 4's seconds; simulated: 3 % on ordinary robots, 27 to 43 % on those whose drive
   breaks away easily). The law now counts its crossings to and fro (more than RELAY_FLIPS with a memory of RELAY_TICKS: no balancing does that, the
   relay does), and for RELAY_HOLDS ticks from then on the crossing's command rises by TAKE_UP_RISES a tick. Not within WALL_NEAR ticks of a wall that
   was felt: there the hard crossing is what catches the body.
   A crossing that is always gentle takes the shake as well and loosens every stand: the wheel rocks 0.8 cm for 0.5, turns wait for it, and of 100 quarter
   turns 74 are clean where 87 were (480 simulated flights). This way 82 are where 85 were, and 2.2 % of all seconds shake where 11.0 % did (4,320
   simulated flights on robots no choice was made on; F14-LOG, parts 2 and 5). */
#define RELAY_FLIPS    6.0f            /* crossings to and fro, each forgotten at RELAY_TICKS (with 4 a turn's own settling sets it off: 7 quarter turns in a hundred lost) */
#define RELAY_TICKS    100.0f
#define RELAY_HOLDS    600u            /* ticks (8 crossings and 400 ticks: every turn clean that was, and three times the shake that is left) */
#define WALL_NEAR      4000u           /* ticks; 2000, 1200 and 400 lose 7 more of 288 wall runs to falls, and the shake at a wall stays as it was */
#define TAKE_UP_RISES  120.0f          /* PWM a tick */

/* ---- standing calmly (2.1.0; S30-LOG, C3): less damping, a little more on the lean, and a gentler way through the slack. The wheel sticks and slips less;
   a hard push is caught as before, because leaning or tipping faster brings the full law back at once. Not in a turn by angle. ---- */
#define CALMLY_LEAN    1.2f            /* times gain 5 */
#define CALMLY_RATE    0.9f            /* times gain 6 */
#define CALMLY_SPEED   0.93f           /* times gain 7 */
#define CALMLY_GAIN    10.0f           /* for TAKE_UP_GAIN */
#define CALMLY_MORE    1.5f            /* for TAKE_UP_MORE */
#define FIRM_LEAN      2.0f            /* deg: leaning so much, or ... */
#ifndef FIRM_RATE
#define FIRM_RATE      20.0f           /* deg/s: ... tipping so fast, the law is the full one */
#endif
#ifndef FIRM_FADES
#define FIRM_FADES     5.0f            /* 1/s: and it is let go like this */
#endif

/* ---- static friction of the drive wheel: short kicks ---- */
#define KICK_TICKS   3                /* the torque aimed at is reached after these */
#define KICK_FOLLOW  8
#define KICK_LEAST   160.0f           /* PWM the law must ask for; 2.0.1: was 261, at 602 PWM a degree: the same lean now */
#define KICK_PLAIN   730.0f           /* above this the law itself moves the wheel */
static const float KICK_SHARE[KICK_TICKS + 1] = {0.0f, 1.0f / 0.2917f, 1.0f / 0.4983f, 1.0f / 0.6446f}; /* 1 / (1 - (1 - DRIVE_LAG)^k) */
static const float KICK_LEFT[KICK_TICKS + 1] = {0.0f, 0.7083f, 0.5017f, 0.3554f};                      /* (1 - DRIVE_LAG)^k */

/* A reaction wheel's last three ticks: asked for and commanded, newest first; and by how much more it has to be commanded. */
typedef struct { float acc[3], u[3], speed, lacked, worth, more; float acts; bool braking; } answer_t; /* acc: as the driver's rise lets them arrive; acts: what the driver acts on */

static struct {
    float roll_past[ROLL_PASTS], pitch_past[3];
    float roll_in[CALM_TAPS], rate_in[CALM_TAPS], opposed_in[CALM_TAPS]; /* the last readings, newest first */
    int   seen;                    /* of them, since the start */
    float wheel_a, wheel_b;        /* speed still to come from commands under way, units */
    answer_t a, b;
    float swing;                   /* deg/s: how fast the body rocked sideways lately, the mean size */
    float trim;                    /* deg: where the body really balances, seen from the roll target */
    float last_rate, last_opposed;
    float apart;                   /* units: the A - B the wheels are to idle at */
    float pitch_trim;              /* deg: the same front to back */
    float firm;                    /* 0: standing calmly, 1: the full law */
    float rate_slow, swung, swings; /* 2.9.3 (CT-37): the pitch rate's slow part, the side its fast part was last on, and how often that changed lately */
    float pace;                    /* counts a tick: how fast the drive motor turns, smoothed, without its sign */
    float moved;                   /* +1 or -1: the way the drive motor last turned */
    int   moved_age;               /* ticks since then */
    float last_pitch_rate, last_drive;
    float stood;                   /* s the trim has been learning */
    uint16_t soon;                 /* 2.9.2: ticks left of the first SOON_FOR s of the run, in which the trim learns from the wheel's roll */
    int   stall_a, stall_b;        /* ticks without an answer; negative: pushed backward */
    float want_a, want_b;          /* 3.3.0: units/s2, for the black box: what this tick asked of each */
    float asked_a, asked_b;        /* change of speed asked for since the last encoder count, units */
    float hold, hold_pitch;        /* deg from the zeros: where hands hold the body (CT-13); 0 unless they do */
    float torque;                  /* motor torque the drive command has built up, PWM */
    float gap;                     /* counts: where the motor is in the belt's slack; + half of it = tight for a push forward */
    float wheel;                   /* counts per tick: the wheel's own speed, behind the belt */
    float position;                /* counts from where the wheel should be */
    float speed;                   /* wanted, after the ramp */
    float may;                        /* 1: the drive may be as fast as it is to be; 0: as slow as DR_SLOW, for the heading's sake */
    float tyre;                       /* how much more than expected the tyre resists rolling */
    float strength, seen_speed, seen_given, last_motor, calm_motor, calm_faster, calm_torque; /* the drive motor's strength, 1: the belt model's */
    float plan_acc, lead, lead_rate;  /* its change, counts a tick per s; the lean led in advance, deg, and its rate */
    float speed_lean, acc_led, place_led, jerk_led; /* 3.4.0: counts a tick the wheel is beside its plan's speed while the plan's lean changes (alg_pitch_jerk); the plan's change of speed as the
                                         law is given it (RIDE_LEADS); counts the wheel is beside the plan's place for both */
    float calm_drive;              /* counts per tick: the drive wheel's speed, smoothed */
    int   rolled;                  /* ticks since the drive, while the heading is steered; 0: it is not */
    float fly_a, fly_b, drive;     /* last commands */
    float kick;                    /* learned size as a share of its gain; kept between runs */
    float kick_most;               /* 3.1.0: the most of it that is used in this tick (the hold's set) */
    float kick_dir;
    int   kick_tick;
    float kick_peak;
    float torque_now;              /* motor torque all commands so far add up to, PWM */
    float drive_short, opposed_short; /* what the last command lacked of what was asked: not 0 = held back by a limit (CT-8) */
    /* 2.3.0 */
    bool  bumped;                  /* a wall was felt: no drive until the stick is released */
    bool  side_on;                 /* 2.7.0: in this drive the heading was where the steering wants it */
    uint8_t side_n;                /* ... and has been held off it for so many ticks since */
    uint8_t lingers;               /* 2.7.0: ticks the plan has been nearly nothing with nothing asked */
    float held_place;              /* 2.7.0: counts: what the position hold is used by, smoothed over a second */
    float trim_most;               /* 2.7.0: deg the pitch trim may be: PITCH_TRIM_MAX, more on the way home and in a drive by distance */
    bool  spent;                   /* 2.5.0: ... or rather, the last drive that ended by itself ended with its reaction wheels spent */
    bool  stepping;                /* 2.5.0: it rolls back to its place, a small drive of its own */
    int   stood_ticks, step_ticks, off_ticks; /* off_ticks: in a row further than STEP_FROM from its place */
    float wall;                    /* +1: it was ahead, -1: behind; 0: none since the last turn */
    float retreat;                 /* counts still to roll back from it */
    int   bump_n;
    float jolt_rate[8], jolt_wheel[8]; /* 2.5.0: the last pitch rates and wheel speeds, for the touch */
    uint8_t jolt_at, jolt_n, touch;    /* ... where the next goes, ticks in a row beyond TOUCH_JOLT, ticks the law still answers at once */
    float behind;                  /* counts the wheel is behind its plan */
    float peak;                    /* the fastest it rolled in this drive */
    int   slow_n;
    bool  in_hand;                 /* the start's first stage, in the tick before */
    bool  alg_pitch, alg_roll;     /* 3.2.0: the algorithm commanded the drive, A - B, in the tick before */
    bool  law_on;                  /* 3.5.0: the law of sideways and round steered the arc in the tick before */
    uint8_t alg_bad;               /* 3.2.0: ticks for which the old law has the robot back after the algorithm let it lean too far or shake */
    uint8_t alg_shook;             /* 3.2.0: what the guard's eye saw in the tick before: bit 0 it shakes front to back, bit 1 it sways */
    uint8_t moment_sub;            /* 3.3.0: of a moment of the fast kinds: 0 forward or to the left, 1 back or to the right */
    bool    was_fast, bold;
    uint16_t proven;               /* 3.3.0: ticks it has stood under the algorithm in this run */
    uint16_t quiet_ticks;          /* 3.3.0: since the last drive or turn that was asked for */
    uint8_t alg_leans;             /* 3.2.0: ticks since a curve last asked for a lean, counted down from ALG_LEANS */
    uint8_t tips;                  /* 3.7.0, set 8: ticks since the drive's command last changed its sign, counted down from JOLT_WAITS */
    int8_t pulls;                  /* ... and that sign */
    uint8_t alg_trips;             /* ... how often in this run: after ALG_TRIPS the old law keeps it */
    uint16_t trip_ticks;           /* 3.4.0, set 5: ticks since the last of them */
    uint16_t free_ticks;           /* 3.8.0, set 9: ticks since the hands let this run go (FRESH at most) */
    uint8_t strikes;               /* 3.8.0, set 9: strikes of the guard that counted, less one for each RIDE_FORGIVES without */
    bool doubted;                  /* ... and that one of them came in the proof of long standing: nothing is bold until that proof is whole */
    uint8_t full;                  /* ... and ticks the drive's command has been at its end */
#ifdef ALG_TWO_LAWS
    uint8_t law_calm;              /* (PC only) set 8: ticks it has stood calm with no drive planned */
#endif
    bool  alg_failed;              /* ... and that this happened since it was last asked (the lab drops the set) */
    int   catching;                /* 2.4.0: ticks of the catch that are left */
    uint8_t swept;                 /* ticks for which SF-21 still waits */
    uint16_t wall_ticks;           /* 2.5.0: ticks in a row a wall has been answered */
    uint8_t fall_ticks;            /* 3.7.0, set 8: the purse of SF-21's wait: two a tick in which the body falls off its plan, one back every second tick otherwise (2 x FALL_WAITS at most) */
    bool  falls_off;               /* ... and that it does so in this tick */
    uint16_t retreat_ticks;        /* 2.5.0: ticks this retreat has lasted */
    bool hard;                     /* 2.5.0: what it rolls back from threw the body back or took the motor's effort: a wall. Not so: the wheel was merely behind its plan */
    float rocked;                  /* counts rolled for a turn of variant 2, to be rolled back */
    bool  rock_on;
    float curve_lean;              /* deg of lean into a curve */
    float arc_lean;                /* 3.1.0: deg an arc's circle asks it to lean (the steering's target; curve_lean is the law's sideways) */
    float leans;                   /* 3.1.0: deg it leans sideways from where it balances, as of the tick before */
    float turns_calm;              /* 3.1.0: deg/s the body turns at, calmed (40 ms) */
    float arc_speed, works;        /* 3.1.2: counts a tick an arc began to go round at; PWM the drive has needed for the last 0.1 s */
    float trim_room;               /* 3.1.0: deg the trim sideways may be: TRIM_MAX, ARC_TRIM in an arc */
    float took, flips;             /* 2.9.1: which way the gap was last crossed, and how often to and fro of late (RELAY_TICKS) */
    /* 3.0.0 (CT-38) */
    uint8_t stuck;                 /* ticks in a row the motor has stood under the gap's own push */
    float more_stuck;              /* PWM added because the motor stands under the law's push */
    bool  urgent;                  /* the body leans or tips, or a drive is under way: a wheel that stands must move now */
    uint16_t relay;                /* ticks the crossing still comes on gently */
    uint16_t wall_near;            /* ticks until a wall that was felt is forgotten for that */
    float want_opposed;            /* for the black box */
    uint8_t moment, note;
    float note_a, note_b;
} c;

static struct { uint8_t turn, drive; bool told; } variant; /* which laws; outlives a run, not a power-off */
#define FIT_TELLS       0.001f /* 0.1 per cent of a turn: the learnt misfit is told again (note 11) once it has moved by this ... */
#define FIT_TELLS_EVERY 400u   /* ... and 2 s have passed */
static struct { float was[2]; uint16_t wait; bool owed; } fit_told;
static bool scale_owed;      /* 2.9.3, CT-33: this run has not told its gyro's scale yet (note 13) */
#define ZERO_TELLS_EVERY 6000u /* ticks, 30 s */
#define FREE_FROM 200u /* ticks: a second after the hands let go it is in free flight (3.9.1: a knock counts from here) */
static uint16_t free_ticks; static uint8_t lost_said, lost_owed; static bool felt_owed, felt_ran, felt_first = true; /* 3.9.1, set 11: notes 38 and 39 */
static uint16_t zero_waits;  /* 3.7.0, set 8: ticks until the gyro's zero about the vertical and its temperature are told again (note 33) */

/* 2.5.0: home. Counts are the drive wheel's; angles deg. */
enum { HOME_NOT = 0, HOME_BEGINS, HOME_DRIVES, HOME_FACES, HOME_SETTLING };
static struct {
    float faces;                   /* the heading in the tick he let go: home's direction */
    float x, y;                    /* where the wheel stands, from home */
    float px, py;                  /* where the plan has it */
    float sine, cosine;            /* of the heading, from home's direction */
    float along;                   /* counts the wheel is ahead of the plan's place, the way it faces */
    float beside;                  /* counts it is to the left of the plan's line */
    float aim;                     /* deg beside the course, back onto the line */
    float wall[TOUCHES][3];        /* where walls were felt: the direction it drove in (x, y) and how far from home that way */
    uint8_t walls, next_wall;
    uint8_t stage, tries;          /* of coming home */
    bool  stopped;                 /* its drive home was stopped: a wall, or the reaction wheels spent */
    float way, left;               /* +1: forward, -1: backward; counts still to drive */
    uint8_t bumps;                 /* 2.7.0: tries that followed a touch on the way */
    bool touched;                  /* ... and this stop on the way was one */
    float barred;                  /* 2.7.0: +1 or -1: a turn this way round was held by something; the next try turns the other way round if it can */
    int   ticks, still;
    uint16_t told;                 /* ticks since the place was told */
    uint16_t waits;                /* ticks the drive home has waited for calm reaction wheels */
    bool  let_go;                  /* he has let go in this run */
    float gx, gy;                  /* 3.9.0, set 10: counts the mark was moved to where the wheel stood, since the last order (SILK_STAYS) */
} h;

static float wrapped(float deg) { return deg - 360.0f * (float)fw_round(deg * (1.0f / 360.0f)); }
static bool drive_by_distance(void); /* 2.7.0: an order to drive so far is under way, and it rolls (below) */
static float drive_left(void);       /* ... counts still to go */
static bool drive_arced(void);       /* 3.1.0: ... and an arc was made in it */
static bool drive_arc_late(void);    /* ... one that still waits for its speed has used up the order's way */
static bool drives_itself(void);     /* coming home, or in a drive by distance: there the pitch trim learns fast and far (F11-LOG: come home stops at home) */
#ifndef GO_SLOWS
#define GO_SLOWS          13.0f       /* counts to go for each (count a tick) squared: the plan slows down at 10 counts a tick per s, which is 10 */
#endif
#ifndef GO_LAG
#define GO_LAG            160.0f      /* ticks the wheel is behind its plan when the plan slows down */
#endif

/* ---- 2.7.0: no drive begins until it faces its course (F11-LOG) ----
   Flight 3: of 36 straight drives 10 began more than 2 deg off their course, three of them 12 to 15 deg (the turn before them had not arrived), and
   those went 7 deg off on their way, against 2 for the drives that began on their course with fresh wheels. A drive that is asked for while the body
   stands off its course, or while a turn that was asked for is still under way, waits: the joystick counts as released, the turn ends as it would,
   and the law's own sweep puts the rest right (control_turn.c makes it sooner for a drive that waits). Not for ever: something may hold the body. */
#ifndef DRIVE_FACES
#define DRIVE_FACES       2.0f        /* deg off its course from which a drive waits ... */
#endif
#ifndef DRIVE_WAITS
#define DRIVE_WAITS       500         /* ... for so many ticks at most (2.5 s): then it sets out, and steers there as it rolls */
#endif
static struct {
    bool  held, set_out;           /* a drive is asked for; it has set out (or was let go without waiting) */
    uint16_t ticks;                /* how long this one has waited */
} faces;

static bool faces_first(const view_t *v)
{
    if (set_rides()) { return false; } /* 3.3.0: it sets out in this tick, and steers onto its course as it rolls */
    if (v->joy.drive_target == 0 || !v->running || !h.let_go) { faces.held = faces.set_out = false; faces.ticks = 0; return false; }
    if (!faces.held) { faces.held = true; faces.set_out = false; faces.ticks = 0; }
    if (faces.set_out) { return false; }
    const bool off = fabsf(wrapped(turn_course() - v->att->heading_deg)) > DRIVE_FACES || (control_turning() && !turn_own());
    /* a wheel that still rolls is steered as it rolls; at a wall the retreat has the say */
    if (!off || faces.ticks >= DRIVE_WAITS || (c.speed != 0.0f && !c.stepping) || c.bumped || c.rock_on) { faces.set_out = true; return false; }
    faces.ticks++;
    return true;
}

static void control_go_ends(void);
static void limit_run_fades(void); /* 3.7.0: a limit run's plan ends; its wide stops go once the body is back (below, at the limit run) */
static void dials_built(void);     /* 3.8.0: every rule as built again (below, at the fence) */
static void hold_init(void);         /* 3.1.0: the hold's set is 0 again (below, at the law front to back) */

static struct { bool owed; uint16_t ticks; } ring_home; /* 3.9.1 (CT-73): "come home" was asked while a ring went round: it begins once the ring has left and the robot stands */
#define RING_HOME_MOST 3000u /* ticks, 15 s: a ring that has not left by then is ended where it is */
static bool fence_acts(void);
bool control_home(void)
{
    if (set_eleven() && turn_ring() && !fence_acts() && h.stage == HOME_NOT && h.let_go && !c.rock_on && !c.bumped) {
        if (!ring_home.owed) { ring_home.owed = true; ring_home.ticks = 0u; turn_ring_leaves(); }
        return true;
    }
    ring_home.owed = false;
    /* Taken while it still rolls out, or steps back to its place: it begins once it stands (come_home). */
    if (set_rides() && h.let_go && !c.rock_on && !c.bumped) { h.stage = HOME_NOT; turn_drop(); } /* 3.3.0: the newest order wins */
    if ((control_turning() && !turn_own() && !set_rides()) || c.rock_on || c.bumped || h.stage != HOME_NOT || !h.let_go) { return false; }
    control_go_ends(); /* 2.7.0: a drive by distance makes way */
    lab_end();         /* 3.1.0: and so does the lab */
    limit_run_fades(); /* 3.7.0: and a limit run is over: the way home is flown as in any run */
    h.stage = HOME_BEGINS;
    h.tries = h.bumps = 0;
    h.touched = false;
    h.ticks = 0;
    h.stopped = false;
    return true;
}

#define AIM_CALM        4.0f    /* deg/s: turning slower than this ... */
#define AIM_CALM_TICKS  50      /* ... for so long, the body is held still: its heading is where he aims it */
#define AIM_EVERY       25      /* ticks between the headings kept ... */
#define AIM_KEPT        8       /* ... and how many: the oldest is a second old */
static struct {
    float now, was[AIM_KEPT];
    uint8_t calm, ticks, next;
    bool  known;
} aimed;

static void truth_step(const view_t *v); /* 3.9.1, set 11: the true place and heading (command 6A), below the fence */
/* Every tick the motors are on: where it is, and where the plan has it. */
static void place_step(const view_t *v)
{
    if (v->in_hand || !h.let_go) { /* he still holds it: this is home */
        /* Its direction is the one he held it in. The firmware knows that he let go half a second to two seconds after he did, and the body turns
           a few degrees meanwhile (simulated: up to 5): so home faces as the body did a second before, while it was calm in his hands. */
        const float heading = v->att->heading_deg;
        aimed.calm = fabsf(v->att->turn_rate) < AIM_CALM ? (uint8_t)fminf(250.0f, (float)aimed.calm + 1.0f) : 0u;
        if (!aimed.known || aimed.calm >= AIM_CALM_TICKS) { aimed.now = heading; }
        if (!aimed.known) { for (uint8_t i = 0; i < AIM_KEPT; i++) { aimed.was[i] = heading; } aimed.known = true; }
        if (++aimed.ticks >= AIM_EVERY) { aimed.ticks = 0; aimed.was[aimed.next] = aimed.now; aimed.next = (uint8_t)((aimed.next + 1u) % AIM_KEPT); }
        memset(&h, 0, sizeof h);
        h.faces = aimed.was[aimed.next]; /* the oldest */
        h.cosine = 1.0f;
        h.let_go = !v->in_hand;
        if (h.let_go) { turn_course_by(wrapped(h.faces - turn_course())); } /* and that is the run's course */
        return;
    }
    truth_step(v);
    fw_sincos(v->att->heading_deg - h.faces, &h.sine, &h.cosine);
    h.x += v->drive * h.cosine;
    h.y += v->drive * h.sine;
    float ps, pc;
    fw_sincos(turn_course() - h.faces, &ps, &pc);
    if (!c.stepping) { /* a step back to its place is not the plan's */
        h.px += c.speed * pc;
        h.py += c.speed * ps;
    }
    if (drive_arced()) { h.px = h.x; h.py = h.y; } /* 3.1.0: round an arc the plan's place is the wheel's */
    if (drive_arced() || h.stage != HOME_NOT) { h.gx = h.gy = 0.0f; }
    float ex = h.x - h.px, ey = h.y - h.py;
    const float apart = sqrtf(ex * ex + ey * ey);
    if (apart > PLACE_MOST) { /* carried, pushed, a floor that slips: the plan gives way */
        h.px += ex * (1.0f - PLACE_MOST / apart);
        h.py += ey * (1.0f - PLACE_MOST / apart);
        ex = h.x - h.px;
        ey = h.y - h.py;
    }
    h.along = ex * h.cosine + ey * h.sine;
    h.beside = ey * pc - ex * ps;
    /* 2.7.0: also in a drive by distance, whose stick is the firmware's own and is moved after this step (until then such a drive held its heading
       and never came back onto its line) */
    const bool lined = (v->joy.drive_target != 0 || (LINE_IN_GO && drive_by_distance())) && fabsf(c.speed) > HOME_AIM_FROM && !c.bumped && !drive_arced();
    h.aim = towards(h.aim, lined ? clampf(-HOME_AIM * h.beside * (c.speed > 0.0f ? 1.0f : -1.0f), HOME_AIM_MOST) : 0.0f, HOME_AIMS * DT);
    if (v->running && ++h.told >= 100u) { /* told twice a second, in turn: the place, the direction */
        h.told = 0;
        if (c.note == 0u) {
            const float m = 0.006652f; /* cm a count */
            h.next_wall ^= 0x80u;
            c.note = (h.next_wall & 0x80u) ? NOTE_PLACE : NOTE_FACES;
            c.note_a = (h.next_wall & 0x80u) ? m * h.x : 10.0f * wrapped(v->att->heading_deg - h.faces);
            c.note_b = (h.next_wall & 0x80u) ? m * h.y : 10.0f * wrapped(turn_course() - h.faces);
        }
    }
}

#define FENCE_HIT_CM 8u /* 3.8.0: the fence, below the drive by distance */
/* A wall was felt, driving this way: remembered as a line across the way it drove. */
static void fence_tighter(uint8_t cm);
static void wall_felt(float way)
{
    fence_tighter(FENCE_HIT_CM);
    const uint8_t i = (uint8_t)(h.next_wall & 0x7Fu);
    h.wall[i][0] = way * h.cosine;
    h.wall[i][1] = way * h.sine;
    h.wall[i][2] = h.x * h.wall[i][0] + h.y * h.wall[i][1];
    h.next_wall = (uint8_t)((h.next_wall & 0x80u) | ((i + 1u) % TOUCHES));
    if (h.walls < TOUCHES) { h.walls++; }
}

/* Counts a tick the drive may have, this way (+1 forward): slower where a wall is likely, and on the last of the way home. */
static float leash(float way, float top)
{
    float most = top;
    const float out = way * (h.x * h.cosine + h.y * h.sine), far = sqrtf(h.x * h.x + h.y * h.y);
    const float further = drive_by_distance() ? (variant.drive == 3u ? 1e9f : LEASH_GO) : 0.0f; /* 3.1.0: the sprint's order says how far the floor goes */
    if (out > 0.0f && far > LEASH_FROM + further && !(set_rides() && h.stage == HOME_NOT)) { /* 3.3.0: a drive that is asked for keeps its speed however far it goes; a wall that was felt still counts (below) */
        most = fminf(most, SPEED_TOP + fmaxf(0.0f, top - SPEED_TOP) * fmaxf(0.0f, (LEASH_TO + further - far) / (LEASH_TO - LEASH_FROM))); }
    for (uint8_t i = 0; i < h.walls; i++) {
        const float towards_it = way * (h.wall[i][0] * h.cosine + h.wall[i][1] * h.sine), to_go = h.wall[i][2] - (h.x * h.wall[i][0] + h.y * h.wall[i][1]);
        if (towards_it > 0.3f && to_go < TOUCH_NEAR) { most = fminf(most, WALL_WALK); }
    }
    if (h.stage == HOME_DRIVES) { most = fminf(most, fminf(HOME_TOP, 1.0f + sqrtf(fmaxf(0.0f, h.left) / HOME_SLOWS))); }
    if (drive_by_distance() && !control_arcs() && !(ride_knows() && c.bold)) { most = fminf(most, 1.0f + sqrtf(fmaxf(0.0f, drive_left()) / (variant.drive == 3u ? SPRINT_SLOWS : GO_SLOWS))); } /* 2.7.0; 3.1.0: an arc rolls on */
    return most;
}

/* Coming home, step by step; the joystick it drives with is its own. */
static void come_home(view_t *v)
{
    if (h.stage == HOME_NOT) { return; }
    if (!v->running || !v->joy.released) { h.stage = HOME_NOT; return; } /* he drives: it is his */
    v->busy = true;
    if (++h.ticks > HOME_MOST && h.stage < HOME_FACES && c.speed == 0.0f && !c.bumped) { h.stage = HOME_FACES; }
    if (control_turning() && !turn_own()) { return; }
    switch (h.stage) {
    case HOME_BEGINS: {
        if (c.speed != 0.0f) { break; } /* it rolls out first */
        const float far = sqrtf(h.x * h.x + h.y * h.y);
        if (far < HOME_NEAR) { h.px = h.py = 0.0f; h.stage = HOME_FACES; break; }
        /* Its front towards home, or its back: the turn that leaves the reaction wheels where the drive after it has most of them, and a small one rather
           than a large one. A turn to the left slows A + B down; rolling speeds them up one way and slows them down the other (control_turn.c). */
        float to = wrapped(57.29578f * fw_atan2(-h.y, -h.x) + h.faces - turn_course());
        const float back = wrapped(to + 180.0f), winds = turn_winds();
        const float front_costs = fabsf(v->common - HOME_TURN_COSTS * to + winds * HOME_SUITS) + HOME_TURN_WEIGHS * fabsf(to);
        const float back_costs = fabsf(v->common - HOME_TURN_COSTS * back - winds * HOME_SUITS) + HOME_TURN_WEIGHS * fabsf(back);
        h.way = 1.0f;
        if (h.barred != 0.0f ? to * h.barred > 0.0f && back * h.barred < 0.0f : back_costs < front_costs || fabsf(to) > 180.0f - 0.5f * HOME_TURNS) { to = back; h.way = -1.0f; }
        h.barred = 0.0f; /* 2.7.0: (after a turn that something held: the turn the other way round, if one of the two is) */
        h.left = far;
        h.px = h.x;
        h.py = h.y;
        h.stage = HOME_DRIVES;
        h.waits = 0;
        turn_expects(h.way);
        if (fabsf(to) <= HOME_TURNS) { turn_course_by(to); }
        else if (!turn_begin((int16_t)fw_round(10.0f * to))) { h.stage = HOME_NOT; }
        break;
    }
    case HOME_DRIVES:
        if (c.bumped || h.stopped) { /* a wall: it rolls back, and faces as at home where it is. Its reaction wheels spent: it stands, and sets out again */
            h.stopped = true;
            if (c.bumped && (c.speed != 0.0f || c.retreat > 0.0f)) { /* its own joystick stays as it is until it stands, as the app's would */
                v->joy.drive_target = (int8_t)(h.way > 0.0f ? JOY_SPEED_STRAIGHT : -JOY_SPEED_STRAIGHT);
                v->joy.released = false;
                h.still = 0;
                h.touched = true;
            } else if (!c.bumped && c.rolled == 0 && ++h.still > (set_rides() ? 0 : HOME_RESTS)) {
                /* 2.7.0: after a touch on the way too (until 2.6.1 it gave up there), HOME_BUMPS times: what stood in the way twice stands there a
                   third time (simulated: a carpet's ridge, five tries of 15 s each, and the app's pattern gave the run up after its 75 s) */
                const bool again = ++h.tries < HOME_TRIES && (!h.touched || ++h.bumps <= HOME_BUMPS);
                h.stopped = h.touched = false;
                h.stage = again ? HOME_BEGINS : HOME_FACES;
            }
            break;
        }
        turn_expects(h.way);
        if (!set_rides() && c.speed == 0.0f && h.waits < HOME_WAITS && (turn_calms() || h.waits == 0u)) { h.waits++; break; } /* its reaction wheels are let down first */
        h.waits = HOME_WAITS;
        h.left = -h.way * (h.x * h.cosine + h.y * h.sine); /* what is left of the way, as the wheel has really rolled: home is abeam when this is nothing */
        if (h.left > 0.0f) {
            v->joy.drive_target = (int8_t)(h.way > 0.0f ? JOY_SPEED_STRAIGHT : -JOY_SPEED_STRAIGHT);
            v->joy.released = false;
        } else if (c.speed == 0.0f) {
            /* 2.7.0: home is abeam, and it stands. If that is not at home (it ran past: flight 3, 1.37 m; or home lay beside its way), it sets out again */
            if (h.x * h.x + h.y * h.y > HOME_MISSED * HOME_MISSED && ++h.tries < HOME_TRIES) { h.stage = HOME_BEGINS; break; }
            h.px = h.py = 0.0f; /* the plan is at home now: what is left, the stand point is pulled to */
            h.stage = HOME_FACES;
        }
        break;
    case HOME_FACES: {
        const float to = wrapped(h.faces - turn_course());
        h.stage = HOME_SETTLING;
        h.ticks = HOME_MOST;
        h.still = 0;
        if (fabsf(to) > 0.05f && !turn_begin((int16_t)fw_round(10.0f * to))) { h.stage = HOME_NOT; }
        break;
    }
    default:
        h.still = fabsf(h.along) < STEP_FROM && !c.stepping && c.speed == 0.0f ? h.still + 1 : 0; /* the wheel has rolled what was left, as far as it lies the way it faces */
        if (h.ticks > HOME_MOST + HOME_SETTLES || h.still > HOME_STILL) {
            h.stage = HOME_NOT;
            c.note = NOTE_HOME;
            c.note_a = 0.06652f * sqrtf(h.x * h.x + h.y * h.y);
            c.note_b = 10.0f * wrapped(v->att->heading_deg - h.faces);
        }
        break;
    }
}

/* ---- 2.7.0: a drive by distance (command 65; F11-LOG) ----
   The owner's order for flight 4: a lap is driven by distance, not by time, so that it ends where it began. So many quarter turns of the drive wheel
   (780 counts, 5.2 cm each: 16 are 83 cm), forward or back, along the course, at the speed of the driving law that is chosen. The joystick it drives
   with is its own, as on the way home. It waits until the body faces its course, drives, slows down towards its end, and its plan ends exactly where
   the order said: what the wheel is short or beyond, the stand's step back puts right, and nothing adds up from lap to lap. A direction of the app's
   ends it, "come home" ends it, and a wall ends it as it ends any drive: back from it, then nothing more. FLAG_HOMING is up while it lasts. */
#define GO_QUARTER        780.0f      /* counts a quarter turn of the drive wheel */
#define GO_SHORT          100.0f      /* counts: so near its end the stick is let go */
#define GO_MOST           6000        /* ticks (30 s): an order that has not ended by then is over */
#ifndef GO_TRIES
#define GO_TRIES          8           /* so often it goes on after its reaction wheels were spent on the way (3.0.0: was 4. A drive that gave up short left the app's
                                         pattern a leg behind: the way back, driven in full, ended at the wall behind home; simulated, legs of 1.46 m) */
#endif
#ifndef GO_MORE
#define GO_MORE           10.0f       /* 2.9.2 (F16): under the driving laws 1 to 3 both are so many units a wheel higher: the wheels' stops are 20 higher (control_turn.c, ROOM_MORE).
                                         Not all 20: in 672 simulated out-and-back runs the laps took 245, 236, 227, 223 and 216 s with 0, 5, 10, 15 and 20, and 11, 12, 13,
                                         17 and 21 of them fell, at the wall at the far end (F16-LOG, part 4) */
#endif
#ifndef GO_FROM
#define GO_FROM           (variant.drive != 0u ? 55.0f + 2.0f * GO_MORE : 55.0f)       /* A + B, either way: with more than this a drive by distance does not set out, and does not go on after spent wheels ... */
#endif
#ifndef GO_READY
#define GO_READY          (variant.drive != 0u ? 30.0f + 2.0f * GO_MORE : 30.0f)       /* ... until they are let down to this, standing ... */
#endif
#ifndef GO_LETS
#define GO_LETS           800         /* ... for so many ticks at most (4 s) */
#endif
#define GO_LETS_LEAST     20
/* 2.9.3 (CT-35): by the side. Rolling winds A + B one way (40 to 70 in 83 cm): wheels on that side must be down to GO_WOUND for the drive to fit below
   where a wheel is spent, and on the other side the drive unwinds them: GO_DEEP will do. (2.9.2: 50 either side; a drive that set out with 76 to 114 on
   the winding side stood in its middle with spent wheels, flight 5.) */
#ifndef GO_SIDES
#define GO_SIDES          (variant.drive != 0u)
#endif
#ifndef GO_WOUND
#define GO_WOUND          45.0f       /* 2.9.4 (F18): with GO_OVER it sets out with up to 60, and 85 on the other side (2.9.3: 25 and 70): what a half turn leaves fits (HALF_WOUND, HALF_DEEP) */
#endif
#ifndef GO_DEEP
#define GO_DEEP           70.0f
#endif
#ifndef GO_FACES
#define GO_FACES          5.0f
#endif
#ifndef GO_FACES_LET
#ifndef GO_CREEPS
#define GO_CREEPS         2.0f    /* counts a tick */
#endif
#define GO_FACES_LET      8.0f    /* deg off its course, at most, with which a drive sets out after it let its wheels down */
#endif
#ifndef GO_OVER
#define GO_OVER           (GO_SIDES ? 15.0f : GO_FROM - GO_READY)
#endif
static struct {
    bool  on, begun, stopped;
    float way, far, left;          /* +1 forward; counts in all, and still to go */
    float x0, y0, px0, py0;        /* where the wheel stood when it set out, and where the plan had it */
    uint16_t waits, ticks, let_ticks;
    uint8_t tries;
    bool lets;                     /* after spent wheels: they are let down before it goes on */
    bool arced;                    /* 3.1.0: an arc was made in this drive: its way is counted as the wheel rolls, and it ends where it stands */
    float done;                    /* ... counts rolled so far, outside its arcs */
    bool let_down;                 /* 2.9.3: it let its wheels down before it set out: the body crept meanwhile, and it steers back as it rolls */
    bool braked;                   /* 3.4.0: set 5 has let its stick go at its stopping distance: it brakes to its end */
    uint8_t puts, rests;           /* ... and how often it has driven on to its goal after it stood (RIDE_PUTS), and the ticks it waited for a wheel that stands (RIDE_RESTS) */
    float tx, ty;                  /* ... which is here, in the counts of the way home */
    bool ring_left;                /* 3.9.1 (CT-73): the ring it carried has left its circle: it ends now, and does not wait for the turn out of the circle */
} go;

/* (3.7.0 had the true place and heading here, command 6A, for a camera above the floor. 3.8.0, the owner, F29: "NO CAMERA: assume there is none": it made way for the
   fence, and the frame is refused.) */

/* 3.1.2 (F22, flight 8's swerve): a drive by distance begins with A + B wound to the other side than its rolling will wind them. It knows how far it goes and
   what a second of rolling costs (turn_pull()), so it begins with half of that on the other side, GO_AHEAD_MOST at most, and ends with half on this one. Less
   than GO_AHEAD_OVER from there it sets out at once. The other side has room for GO_DEEP, as before. */
#ifndef GO_AHEAD_MOST
#define GO_AHEAD_MOST     25.0f       /* A + B */
#endif
#ifndef GO_AHEAD_OVER
#define GO_AHEAD_OVER     15.0f
#endif
#define GO_AHEAD_NEAR     5.0f
/* 3.2.0 (F23, the planner's one rule aboard; docs/ALGORITHM.md, chapters 6 and 8): a drive in which an arc is expected sets out wound for the arc. A turn
   to the left takes A + B down and one to the right takes it up, a degree for a price (the sum that no command can change), so the arc's purse is what
   lies between where A + B sets out and the far end. Expected is what the drive before it did: its first arc's side, until a drive goes by without an arc
   or the run ends. How far: as far as a drive may set out at all (GO_WOUND on the side rolling winds it to, GO_DEEP on the other). */
#ifndef GO_ARC_AHEAD
#define GO_ARC_AHEAD      1
#endif
static struct { int8_t side; bool made; } arc_ahead; /* side: +1 the last drive's first arc went left, -1 right, 0 none expected; made: this drive had an arc */
static bool go_winds(const view_t *v, float counts, bool begun, float *at)
{
    const float pulls = turn_pull() * go.way, side = pulls >= 0.0f ? 1.0f : -1.0f, has = v->common * side;
    if (GO_ARC_AHEAD && arc_ahead.side != 0 && go.way > 0.0f && !go.stopped && variant.turn != 0u) {
        const float up = arc_ahead.side > 0 ? 1.0f : -1.0f; /* to the left: it sets out with A + B up */
        *at = up * (up * side > 0.0f ? GO_WOUND : GO_DEEP);
        return fabsf(v->common - *at) > (begun ? GO_AHEAD_NEAR : GO_AHEAD_OVER);
    }
    const float want = -fminf(GO_AHEAD_MOST, 0.5f * fabsf(pulls) * (1.5f + counts / (160.0f * drive_top())));
    *at = side * (has > want ? want : -GO_DEEP);
    return begun ? fabsf(v->common - *at) > GO_AHEAD_NEAR && (has > want || has < -GO_DEEP) : has > want + GO_AHEAD_OVER || has < -GO_DEEP - GO_OVER;
}
static float go_ready(const view_t *v) { return !GO_SIDES ? GO_READY : v->common * turn_winds() * go.way > 0.0f ? GO_WOUND : GO_DEEP; }

static bool fence_acts(void);
bool control_go(int16_t quarters)
{
    if (fence_acts()) { return false; } /* (the first attack, F29: ordered again and again, each drive ended the fence's way home and crept on) */
    if (quarters != 0 && set_rides() && h.let_go && !c.rock_on && !c.bumped) { /* 3.3.0: the newest order wins, from where the robot is now */
        h.stage = HOME_NOT;
        go.on = false;
        lab_end();
        turn_drop();
        h.px = h.x;
        h.py = h.y;
    }
    return go_begin(quarters);
}

/* The drive itself, for the lab as well: its own short drive must not end the lab, as an order from outside does. */
bool go_begin(int16_t quarters)
{
    if (quarters == 0 || (control_turning() && !turn_own() && !set_rides()) || c.rock_on || c.bumped || h.stage != HOME_NOT || !h.let_go || go.on) { return false; }
    memset(&go, 0, sizeof go);
    if (!arc_ahead.made) { arc_ahead.side = 0; } /* the drive before made no arc: none is expected in this one */
    arc_ahead.made = false;
    go.on = true;
    go.way = quarters > 0 ? 1.0f : -1.0f;
    go.far = go.left = GO_QUARTER * fabsf((float)quarters);
    return true;
}

#ifndef ANS_GO_LAG
#define ANS_GO_LAG        90.0f       /* ticks */
#endif
/* 3.4.0 (F25): how set 5 brakes. Flight 9, run 4: a leg of 1.46 m sped up in 1.3 s and braked for 3.2 s with a degree of lean. Why: a drive by distance ends by letting its
   own stick go, a released stick's plan slows at SPRINT_DOWN (16 counts a tick per second: 1.8 deg of lean) and creeps to nothing at DR_NEAR, and so that it still ends at
   its place the stick is let go ANS_GO_LAG x speed early. Only a plan that is to turn round slowed at ANS_UP (45). Set 5 slows every plan at RIDE_DOWN, whatever ends it
   (the leg's end, a released stick, a new order the other way), and a drive by distance lets go where the plan's own stopping distance says (ride_way).
   RIDE_DOWN is from the edge of falling (algorithm/live/edge.py, FLIGHT-9-LOG): a robot that rolls one way and leans the other can be caught from 36 deg at 0.5 m/s, the weakest
   of 24 from 29, standing from 24 and 18; and flown, a plan of 5 deg was 6 to 9 on the robot. RIDE_DOWN plans RIDE_DOWN x 0.112 deg; with that overshoot it stays below
   the 20 deg at which the robot itself stops while it brakes (SF-1, 3.4.0). */
#ifndef RIDE_DOWN
#define RIDE_DOWN         80.0f       /* counts a tick per s: 8.9 deg of lean planned */
#endif
#ifndef RIDE_JERK
#define RIDE_JERK         600.0f      /* counts a tick per s2: the lean comes on in RIDE_DOWN / RIDE_JERK s */
#endif
#ifndef RIDE_NEAR
#define RIDE_NEAR         10.0f       /* 1/s: below RIDE_DOWN / RIDE_NEAR counts a tick the braking eases off */
#endif
#ifndef RIDE_LEADS
#define RIDE_LEADS        6.0f        /* ticks: the plan's change of speed is given to the law smoothed over so long (0.03 s) */
#endif
#ifndef RIDE_AHEAD
#define RIDE_AHEAD        10.0f       /* counts a tick the plan may be ahead of its wheel (PLAN_AHEAD_LEAST: 6) ... */
#endif
#ifndef RIDE_AHEAD_SPAN
#define RIDE_AHEAD_SPAN   8.0f        /* ... and over so many more its gain of speed goes to nothing */
#endif
#ifndef RIDE_DOWN_OLD
#define RIDE_DOWN_OLD     45.0f       /* counts a tick per s: 5 deg, what a reversal has had since 3.3.0 */
#endif
#ifndef RIDE_OFF
#define RIDE_OFF          450.0f      /* counts: 3 cm */
#endif
#ifndef RIDE_OFF_MOST
#define RIDE_OFF_MOST     15000.0f    /* counts: a metre; further off, the count of the way is not to be trusted */
#endif
#ifndef RIDE_RESTS
#define RIDE_RESTS        160u        /* ticks */
#endif
#ifndef RIDE_PUTS
#define RIDE_PUTS         2u
#endif
#ifndef RIDE_DEEP
#define RIDE_DEEP         70.0f       /* units of A + B from which on set 5's top speed goes down (ANS_DEEP: 110) ... */
#endif
#ifndef RIDE_DEEP_SLOWS
#define RIDE_DEEP_SLOWS   0.5f        /* ... so many counts a tick for each unit more (ANS_DEEP_SLOWS: 0.35) */
#endif
#ifndef RIDE_CMD_FROM
#define RIDE_CMD_FROM     0.8f        /* of the drive's full command: from here on the plan gains less speed ... */
#endif
#ifndef RIDE_CMD_FULL
#define RIDE_CMD_FULL     0.97f       /* ... and none from here */
#endif
#ifndef RIDE_WAIT_JERK
#define RIDE_WAIT_JERK    150.0f      /* counts a tick per s2 at which a plan that waits for its wheel takes its gain of speed back: the lean's rate goes with the plan's jerk
                                         (17 deg/s here), and at RIDE_JERK (67 deg/s, thousands of PWM) the waiting itself swung a robot with a weak motor until it fell */
#endif
#ifndef RIDE_UPRIGHT
#define RIDE_UPRIGHT      3.0f        /* deg sideways: beyond, and in a drive with an arc, set 5 plans and brakes as set 4 (simulated: 6 of 48 eights fell with a hard brake in the lean, 1 so) */
#endif
#ifndef RIDE_LEANS_FIRST
#define RIDE_LEANS_FIRST  1.0f        /* of the computed lean, after switch-on */
#endif
#ifndef RIDE_LEARNS
#define RIDE_LEARNS       0.4f        /* of each reading */
#endif
#ifndef RIDE_LEARN_FROM
#define RIDE_LEARN_FROM   12.0f       /* counts a tick the wheel must have gained or lost for a reading */
#endif
#ifndef RIDE_LEARN_ACC
#define RIDE_LEARN_ACC    4.0f        /* counts a tick per s: a plan that changes its speed */
#endif
#ifndef RIDE_LEARN_QUIET
#define RIDE_LEARN_QUIET  8.0f        /* deg/s: a lean that is quiet (what the rate at the two ends leaves out is that / w2: 0.2 deg s of 4) */
#endif
#ifndef RIDE_LEARN_CALM
#define RIDE_LEARN_CALM   8u          /* ticks of that, with a plan that no longer changes */
#endif
#ifndef RIDE_LEARN_MOST
#define RIDE_LEARN_MOST   600u        /* ticks: a reading that has not ended by then is dropped */
#endif
static struct {
    float leans;                   /* this robot's lean for an acceleration over the computed one; kept until power-off */
    float sum, from;               /* a reading under way: deg s of lean, and the wheel's speed as it began */
    uint16_t ticks;
    uint8_t calm, read;            /* (read: how many readings it has had) */
    bool on;
} ride;
#ifndef RIDE_READS
#define RIDE_READS        1u          /* readings of its own lean before set 5 rides: until then (the first change of speed after switch-on) it drives as set 4 does */
#endif
static bool ride_knows(void) { return set_rides() && ride.read >= RIDE_READS; }
/* The brake is planned by its lean: a robot that needs more lean for an acceleration than the computed one brakes that much less hard, at the same RIDE_DOWN x 0.112 deg.
   (Planned by the acceleration, with the learned share of 1.2 the lean was 10.7 deg, and with what comes on top SF-1 ended 5 of 48 simulated slaloms in a hard reversal.) */
/* 3.7.0 (F28), set 8: lean as the way to move (the owner: "lean hard and counter with acceleration"; "in all other runs ... planned lean may go to 12 degrees"). Every
   start, stop and reversal of a plan leans by LEAN_PLAN, where the motor's room allows it (CT-54). A short drive leans less, in proportion to its length from
   LEAN_FULL_FAR down: a drive of 6 cm that puts the robot right after a stop (RIDE_PUTS) and leans 9 deg to do it overshoots by more than it set out to mend, and the
   next one by more again (simulated: one robot of 24 hunted so round its goal until the wheel's speed ended the run). */
#ifndef LEAN_PLAN
#define LEAN_PLAN         10.5f       /* deg */
#endif
#ifndef LEAN_START
#define LEAN_START        10.5f       /* deg: a start */
#endif
#ifndef LEAN_JERK_UP
#define LEAN_JERK_UP      150.0f      /* counts a tick per s2: how fast a start's lean comes on */
#endif
#ifndef LEAN_FULL_FAR
#define LEAN_FULL_FAR     6000.0f     /* counts: 40 cm */
#endif
#ifndef LEAN_SHARE_LEAST
#define LEAN_SHARE_LEAST  0.3f
#endif
static float lean_plan = LEAN_PLAN;    /* (a limit run plans more: control_limit_run) */
/* 3.7.0 (F28): the limit run, command 69. The owner: "LIMIT RUNS only, told by one new frame, RAM only, over at the end of the run: the robot's lean stop at 30 degrees
   front to back and 25 sideways, the app's stop behind it, planned drive command up to 7,000. Falls are the purpose there." In one the plan leans as far as it is told:
   front to back (69 01 VV, deg), into an arc (69 02 VV, deg), and on the spot the body is tipped sideways and caught (69 03 VV, 0.1 deg, to the left and to the right in
   turn). It ends with 69 00 00 and with the run. Only under set 8, which plans by its lean. */
#define LIMIT_PITCH_LEAST 8u
#define LIMIT_PITCH_MOST  26u          /* deg front to back: below SF-1's 30 of a limit run */
#define LIMIT_ROLL_LEAST  8u
#define LIMIT_ROLL_MOST   22u          /* deg into an arc: below SF-1's 25 */
#define LIMIT_TIP_LEAST   5u
#define LIMIT_TIP_MOST    100u         /* 0.1 deg: a tip of 10 deg on the spot */
#define LIMIT_TIP_TICKS   50u          /* so long the tip is asked for: a quarter of a second, then it is to stand again */
#define LIMIT_TIPS        60.0f        /* deg/s: how fast the asked lean comes and goes */
#define LIMIT_FADES       600u         /* ticks, 3 s: so long at most the wide stops stay once a limit run's plan has ended ... */
#define LIMIT_CALM_CD     1000         /* 0.01 deg from the stored zeros: ... or until the body has been within this of both ... */
#define LIMIT_CALM_TICKS  100u         /* ... for half a second */
static struct { bool on; uint8_t pitch, roll, tip_ticks, calm; uint16_t fades; float tip, tip_now, tip_side; } limit_run;
bool control_limit_on(void) { return limit_run.on; }
static float arc_told; /* deg: the lean into an arc that was told, by a limit run (69 02 VV) or by the endless eight; 0: none */
static float arc_lean_most(void) { return limit_run.roll != 0u ? (float)limit_run.roll : set_eight() ? LEAN_SIDE : ARC_LEAN_MOST; }
#ifndef LAW_RIDE
#define LAW_RIDE          1u          /* the law a ride has: 1, the one for both drives; 0, the law of sets 5 and 7 */
#endif
#ifndef LAW_CALM
#define LAW_CALM          100u        /* ticks after a ride until the law for standing has the robot again */
#endif
#ifndef LEAN_CMD
#define LEAN_CMD          0.8f        /* of the command a plan may count on: what a start that speeds up plans to use (a motor 15 % weaker than believed is then at 0.94) */
#endif
#ifndef LEAN_NEAR_UP
#define LEAN_NEAR_UP      4.5f        /* 1/s: set 8 comes up to its speed over the last LEAN_PLAN's acceleration / this (17 counts a tick): at RIDE_NEAR_UP, 8, a lean of 9 deg
                                         had to come off in a fifth of a second as the top speed was reached, and robots with a weak motor swung there (simulated) */
#endif
#define LEAN_TAU          0.148f      /* s: the drive's time constant under the robot's weight (flight 11's fit) */
#define ROOM_RATE         3.36f       /* 1/s: w / (1 + w tau): so many counts a tick per s of plan for each count a tick of room (CT-54, with the other ROOM numbers below) */
#ifndef ROOM_DOWN_LEAST
#define ROOM_DOWN_LEAST   10.0f       /* counts a tick per s: a brake is never gentler than this (a wall may be ahead) */
#endif
static float plan_cmd = (float)DRIVE_CMD_MAX; /* PWM: the most a plan counts on (a limit run: DRIVE_CMD_CATCH) */
/* 3.8.0 (F29), set 9: LEAN BY THE SPEED THAT IS LEFT. The owner: "with the motor's true top (0.73 to 0.79 m/s) and the battery's voltage: deep where it is slow, less
   where it is fast, never asked for what the motor cannot catch. Goal: 15 degrees from 0.25 m/s." FLOWN, flight 12: to come back from a lean the wheel must run ahead
   of the body, 2.5 counts a tick for each degree (ROOM_PER_FALL x ROOM_W), and there is only the speed the motor has left. Set 8 counted that room from a top of
   DRIVE_SPEED_PER_PWM x strength x the command: 70 counts a tick (0.93 m/s) at 7,000 for a drive of strength 1, and the strength it learns rolling at half the command
   read 0.6 to 1.1 on that flight. The drive held 51 to 53 at 6,000 and 55 to 59 at 7,000 (0.68 to 0.79 m/s): its battery, 24 V standing, read 21 to 23.4 V under
   full load, and the speed follows the voltage. Set 9 counts the top so:
   - by the strength as it learns it (on flight 12 that promised 56 at 7,000 in the middle, and 42 to 77 from minute to minute),
   - and no more than TOP_PER_VOLT for each V under load, what this drive held on that flight: the battery at rest is what it reads while the drive's command is
     small (rest_volts); under a command it is TOP_SAG x command / 7,200 lower;
   - and no more than it has shown: a wheel that no longer gains with the command at its end for RIDE_FULL ticks is at its top (top_seen, until power-off).
     (Simulated with the flown top: the robots whose motor is a fifth weaker than this one ran their first sprint at 6,000 for a second, knew nothing of it in the
     next, and swung there until they fell.)
   What the plan does with the room is set 8's (CT-54: a start gains speed only as the lean fits below the top, a brake begins only as hard as the wheel can run
   ahead), so the lean is deep where the wheel is slow and comes off as it gets fast. */
#define TOP_SAG           2.5f        /* V at the drive's full command */
#define TOP_PER_VOLT      2.64f       /* counts a tick per V under load, at 7,000 (57 at 21.6 V) */
#define LEAN_NINE         12.0f       /* deg: what set 9 plans front to back outside a limit run (the owner, F28: "planned lean may go to 12 degrees sideways and 12 front to back") */
#define LEAN_OPENS        25.0f       /* counts a tick per s of planned change of speed (3 deg of lean) from which on the command has all of DRIVE_CMD_CATCH (the owner, F29:
                                         "Everywhere: the command up to 7,000 while the plan leans, not only while the body falls") */
#define TOP_SEEN_LEAST    0.006f      /* counts a tick per PWM: 38 at 7,000 */
#define TOP_SEEN_MORE     1.03f
static float rest_volts = 24.0f, top_seen = 1.0f;
static __attribute__((noinline)) float top9(float cmd) /* counts a tick the wheel holds at this command, today */
{
    const float volts = rest_volts - TOP_SAG * (1.0f / 7200.0f) * cmd;
    return (cmd - ANS_FRICTION) * fminf(top_seen, fminf(DRIVE_SPEED_PER_PWM * c.strength, TOP_PER_VOLT * (1.0f / 6400.0f) * volts));
}
static bool limit_plans(void);
static float lean_cmd9(void) { return limit_plans() ? (float)DRIVE_CMD_FULL : (float)DRIVE_CMD_CATCH; } /* the command a lean may count on under set 9 (the owner, F29: 7,200 in a limit run) */
static void limit_run_ends(void)
{
    memset(&limit_run, 0, sizeof limit_run);
    lean_plan = LEAN_PLAN;
    plan_cmd = (float)DRIVE_CMD_MAX;
}
/* The gate after part 4 (F28): a limit run ended only with 69 00 00 and with the run, so its wide stops held through every way home, through the link's hold (where
   the power switch is the only stop) and under another set. Now 69 00 00, "come home", the link's hold and a direction of the stick end its plan at once: the lean
   and the command it plans with are those of any run again. The wide stops (SF-1 at 30 and 25 deg) go when the body has been back within LIMIT_CALM_CD of its zeros
   for half a second, after 3 s at the latest: ended in the middle of a lean of 20 deg they would otherwise switch the motors off in that tick. */
static void limit_run_fades(void)
{
    if (!limit_run.on || limit_run.fades != 0u) { return; }
    const float side = limit_run.tip_side;
    limit_run_ends();
    limit_run.on = true;
    limit_run.fades = LIMIT_FADES;
    limit_run.tip_side = side;
}
static bool limit_plans(void) { return limit_run.on && limit_run.fades == 0u; }
#define ROUNDS_MOST 60000u /* ticks: 300 s, the longest drive whose arc goes in rounds (the second attack, F29: ordered again every 20 s it had no end) */
static void limit_run_step(const control_in_t *in, const settings_t *set, bool stick)
{
    if (!limit_run.on) { return; }
    if (stick) { limit_run_fades(); }
    if (limit_run.fades == 0u) { return; }
    const int32_t roll = in->att->roll_cd - set->zero_roll_cd, pitch = in->att->pitch_cd - set->zero_pitch_cd;
    const bool calm = roll < LIMIT_CALM_CD && roll > -LIMIT_CALM_CD && pitch < LIMIT_CALM_CD && pitch > -LIMIT_CALM_CD;
    limit_run.calm = calm ? (uint8_t)(limit_run.calm + 1u) : 0u;
    if (--limit_run.fades == 0u || limit_run.calm >= LIMIT_CALM_TICKS) { limit_run_ends(); }
}
#define ROOM_V            (DRIVE_SPEED_PER_PWM * (plan_cmd - ANS_FRICTION)) /* counts a tick: the speed that command holds, for a drive of strength 1 */
static float ride_down(void)
{
    if (!set_eight()) { return RIDE_DOWN / fmaxf(1.0f, ride.leans); }
    const float share = go.on ? fminf(1.0f, fmaxf(LEAN_SHARE_LEAST, go.far / LEAN_FULL_FAR)) : 1.0f;
    const float leans = limit_run.pitch != 0u ? lean_plan : dialled(DIAL_LEAN, set_nine() ? LEAN_NINE : LEAN_PLAN); /* (3.8.0: set 9's own, and the dial) */
    return leans * alg_acc_per_lean() * share / fmaxf(1.0f, ride.leans);
}
#ifndef RIDE_FULL
#define RIDE_FULL         20u         /* ticks */
#endif
#ifndef RIDE_FULL_SPAN
#define RIDE_FULL_SPAN    40.0f       /* ticks more, over which the brake eases ... */
#endif
#ifndef RIDE_FULL_LEAST
#define RIDE_FULL_LEAST   0.25f       /* ... to this share of RIDE_DOWN */
#endif
#ifndef RIDE_NEAR_UP
#define RIDE_NEAR_UP      8.0f        /* 1/s (ANS_NEAR: 4, which took the last 4 counts a tick of 38 half a second) */
#endif
#ifndef RIDE_JERK_UP
#define RIDE_JERK_UP      200.0f      /* counts a tick per s2 (ANS_JERK) */
#endif
#ifndef RIDE_LAG
#define RIDE_LAG          (-10.0f)    /* ticks: what the wheel is beside a plan that brakes when both stand. The body leans back first and the wheel runs on under it meanwhile, by lean / c;
                                         it gives that way back as the body comes up again, and a little more (simulated: with 30 it stood 10 cm short, with 0 1.4 cm, with -10 on its goal) */
#endif
#ifndef RIDE_BRISK
#define RIDE_BRISK        24.0f       /* counts a tick: up to here it speeds up at ANS_UP (set 4: to ANS_BRISK, 12), from here less and less, down to its driving law's own at the top:
                                         rolling the way it leans the weakest robot is caught from 7.4 deg at 0.33 m/s and from 2.9 at 0.51 (ANS_UP leans 5.0, SPRINT_UP 2.2) */
#endif
static __attribute__((noinline)) float ride_way(float speed) /* counts a plan at this speed still rolls once it is told to stop, and the wheel under it */
{
    const float fast = fabsf(speed), down = ride_down();
    if (set_eight()) {
        /* 3.7.0, set 8: ... as its brake really begins. Near its top speed the wheel has little room to run ahead, and the brake is only ROOM_RATE x that room
           (control.c, CT-54: can); it gets harder as the wheel slows, a = k (V - v), until it is the plan's own. Until 3.6.0 the way was counted as if the brake were
           the plan's own from the start: set 7 stood 4 cm past its goal, and a set that cruises faster 8 (simulated). With h the room at the start and x = down / (k h):
           the time until the brake is whole is ln(x) / k, and the way meanwhile V t - (down / k - h) / k. (ln by 2 z (1 + z2 / 3), z = (x - 1) / (x + 1): within 3 % to x = 8.) */
        const float top = set_nine() ? top9(lean_cmd9()) : ROOM_V * c.strength, room = fmaxf(ROOM_DOWN_LEAST / ROOM_RATE, top - fast);
        if (ROOM_RATE * room < down) {
            const float x = fminf(8.0f, down / (ROOM_RATE * room)), z = (x - 1.0f) / (x + 1.0f), t = 2.0f * z * (1.0f + z * z * (1.0f / 3.0f)) / ROOM_RATE;
            const float then = fmaxf(0.0f, top - down / ROOM_RATE);
            return 200.0f * (top * t - (down / ROOM_RATE - room) / ROOM_RATE) + then * (100.0f * then / down + RIDE_LAG) + 20.0f * down / RIDE_NEAR;
        }
    }
    return fast * (100.0f * fast / down + 100.0f * down / RIDE_JERK + RIDE_LAG) + 20.0f * down / RIDE_NEAR;
}
static uint16_t go_was;              /* 3.3.0: ticks for which a push that comes too late for its drive is refused: standing, the same frame begins the lab's whole program */
static void go_step(view_t *v)
{
    if (!go.on) { ride_arced = false; if (go_was > 0u) { go_was--; } return; }
    ride_arced = control_arcs() || (go.arced && !RIDE_AFTER_ARC);
    go_was = 300u;
    /* (3.8.0, set 9: rounds with their straights at a crawl are not of the order's 30 s: ten of them take two to three minutes. Their end is the arc's own,
       its wheels', any stop's and the pattern's.) */
    if (!v->running || !v->joy.released || h.stage != HOME_NOT || ++go.ticks > ((set_nine() && turn_arc_straight() != 0u) || (set_ten() && turn_eight()) ? ROUNDS_MOST : GO_MOST)) { go.on = false; return; } /* he drives, or it is called home */
    v->busy = true;
    v->goes = GO_SIDES;
    if (c.bumped || go.stopped) { /* a wall, or its reaction wheels spent: its own joystick stays as it is until it stands, as the app's would */
        go.stopped = true;
        if (c.bumped && (c.speed != 0.0f || c.retreat > 0.0f)) {
            v->joy.drive_target = (int8_t)(go.way > 0.0f ? JOY_SPEED_STRAIGHT : -JOY_SPEED_STRAIGHT);
            v->joy.released = false;
        } else if (!c.bumped) { /* it stands. Its reaction wheels were spent: it goes on once they are let down, as on the way home; a wall: the order is over */
            if (c.spent && c.rolled == 0 && !go.lets) { go.lets = true; go.let_ticks = 0; }
            if (go.lets) {
                float at;
                const bool winds = GO_SIDES ? go_winds(v, fmaxf(0.0f, go.left), true, &at) : fabsf(v->common) > go_ready(v);
                if (winds) { if (GO_SIDES) { turn_ready_at(at); } else { turn_calm_to(go_ready(v)); } }
                if (++go.let_ticks > GO_LETS || (go.let_ticks > GO_LETS_LEAST && !(GO_SIDES ? winds : turn_calms()))) {
                    go.lets = false;
                    go.let_ticks = 0;
                    if (++go.tries < GO_TRIES) { go.stopped = false; } else { go.on = false; }
                }
            } else if (!c.spent) {
                go.on = false;
            }
        }
        return;
    }
    float ps, pc;
    fw_sincos(turn_course() - h.faces, &ps, &pc);
    if (!go.begun) {
        const bool at_once = set_rides(); /* 3.3.0: none of these waits */
        if (!at_once && fabsf(c.speed) > GO_CREEPS && !c.stepping) { return; } /* it rolls out first (3.1.2: the last of a step back to its place is no reason to wait: it took a second) */
        /* 2.7.0: ... and sets out with wheels that have room: a half turn leaves 60 to 90 of A + B in them, and a drive that began so was cut short
           by spent wheels within two seconds, went on, was cut again (simulated: 1 robot in 24 lost a metre along the floor in six laps) */
        float at = 0.0f;
        if (!at_once && go.let_ticks < GO_LETS && (GO_SIDES ? go_winds(v, go.far, go.let_ticks > 0u, &at) : fabsf(v->common) > go_ready(v) + GO_OVER || (go.let_ticks > 0u && turn_calms()))) {
            if (GO_SIDES) { turn_ready_at(at); } else { turn_calm_to(go_ready(v)); }
            go.let_ticks++;
            go.let_down = true;
            return;
        }
        go.let_ticks = 0;
        /* 3.1.2: a few degrees off are steered back as it rolls. (Flight 8: 2.4 deg off after a half turn it waited 2.5 s for a sweep of the law's own that could not
           come, since this order counts as the drive being busy; from further off that sweep does come now: control_turn.c, drive_waits.) */
        const bool off = fabsf(wrapped(turn_course() - v->att->heading_deg)) > GO_FACES || (control_turning() && !turn_own());
        /* 2.9.3: ... but not after a let-down of its own: letting A + B down turns the body by what the tyre creeps, winding them up again to face the
           course undoes it, and a sweep back costs a second. It sets out, and steers there in its first hand's breadth (simulated: 80 units let down, 9 deg
           off, 2.5 s of waiting and a sweep, with 2.9.2's rule). */
        if (!at_once && off && go.waits < DRIVE_WAITS && !(go.let_down && fabsf(wrapped(turn_course() - v->att->heading_deg)) < GO_FACES_LET)) { go.waits++; v->drive_waits = true; return; } /* no drive begins until it faces its course */
        go.begun = true;
        go.x0 = h.x;
        go.y0 = h.y;
        go.px0 = h.px - h.gx; /* (3.9.0, set 10: from where the orders had it, so that what one drive stood beyond its mark is not added to the next) */
        go.py0 = h.py - h.gy;
        h.gx = h.gy = 0.0f;
        go.tx = go.px0 + go.way * go.far * pc;
        go.ty = go.py0 + go.way * go.far * ps;
    }
    /* Along its course, as the wheel has really rolled; less what it will have rolled by the time a slower plan has slowed it (the wheel follows its
       plan GO_LAG ticks late: without this every drive ended 10 to 18 cm beyond, simulated) */
    /* 3.1.0: an arc (a turn asked for while it rolls: control_turn.c) takes the course round, and the way that is still to go waits meanwhile. What
       it rolls while the arc waits for its speed is of the order's way: once that is used up the arc goes round at the speed it has or is given up
       (control_turn.c), and the drive ends after it. (Without this a wheel that never came to its speed, on the leash far from home or with a drive
       train that sticks, rolled straight on with its arc owed: 6 simulated robots in 32 went 2 to 4 m so.) */
    if (set_ten() && turn_eight_over()) { go.far = go.done; if (set_eleven()) { go.ring_left = true; go.left = 0.0f; } } /* 3.9.0, set 10 (CT-69): the endless eight ended by itself: the drive ends where it is */
    if (control_arcs()) {
        if (!go.arced) {
            go.arced = true;
            go.done = go.way * ((h.x - go.x0) * pc + (h.y - go.y0) * ps);
            arc_ahead.side = (int8_t)turn_arc_way(); /* 3.2.0: the next drive expects one to this side */
            arc_ahead.made = true;
        }
        if (!turn_arc_goes()) { go.done += go.way * v->drive; }
    } else if (go.arced) {
        if (!(set_ten() && turn_eight())) { go.done += go.way * v->drive; } /* (3.9.0, set 10: the tails of the endless eight are not of the order's way) */
        go.left = go.far - go.done - GO_LAG * fmaxf(0.0f, go.way * c.wheel);
    } else if (set_rides()) {
        /* 3.3.0: by the plan's own way, not the wheel's. The wheel rolls to and fro under the body as it speeds up, and a goal that goes by that wheel swings
           the plan with it (F24: 3 deg to and fro, and falls). What the wheel is off its plan, the hold on its place takes out. */
        go.done += go.way * c.speed;
        go.left = go.far - go.done - (ride_knows() && c.bold ? ride_way(set_eight() ? fmaxf(fabsf(c.speed), fabsf(v->drive_calm)) : c.speed) - GO_SHORT : ANS_GO_LAG * fabsf(c.speed)); /* (set 8: by the wheel, which runs ahead of its plan) */ /* (what the plan still rolls after its goal has come down) */
        if (set_rides() && go.braked) { go.left = 0.0f; } /* 3.4.0: once it brakes it brakes to its end (the plan gets slower, and what it still rolls with it) */
        else if (ride_knows() && c.bold && go.left <= GO_SHORT && fabsf(c.speed) > ride_down() / RIDE_NEAR) { go.braked = true; }
    } else {
        go.left = go.far - go.way * ((h.x - go.x0) * pc + (h.y - go.y0) * ps) - GO_LAG * fmaxf(0.0f, go.way * c.wheel);
    }
    /* (3.9.1: a ring that has left: while its turn out of the circle lasted the drive rolled on, at its speed, as it faced: 140 cm back past home, simulated,
       until the fence took it) */
    if (go.left > GO_SHORT || (control_arcs() && !go.ring_left)) {
        v->joy.drive_target = (int8_t)(go.way > 0.0f ? JOY_SPEED_STRAIGHT : -JOY_SPEED_STRAIGHT);
        v->joy.released = false;
    } else if (c.speed == 0.0f) {
        /* 3.4.0, set 5 (the owner, F25: "no overshoot of the place above 5 cm"; "correct its place"): it stands, and the wheel is not where the order said. A hard brake
           that the guard gave to the old law ends 12 to 25 cm long, a reversal at full speed 7 to 9 (simulated): it drives the rest, at most RIDE_PUTS times. */
        const float off = (go.tx - h.x) * pc + (go.ty - h.y) * ps;
        if (set_rides() && !go.arced && go.puts < RIDE_PUTS && fabsf(v->drive_calm) >= 1.0f && go.rests < RIDE_RESTS) { go.rests++; return; } /* the wheel still rolls out under its body */
        /* 3.9.0, set 10 (CT-68; flight 13: 23 pushes out of the calm were this drive of its own, 4.4 cm back to the mark in the middle one: it tipped 3.9 deg to set out,
           the belt held, and it let go with a command of 3,840. The owner: "If it stands calmly within 6 cm, it stays there and moves the mark") */
        if (set_rides() && !go.arced && go.puts < RIDE_PUTS && fabsf(off) > (set_ten() ? SILK_STAYS : RIDE_OFF) && fabsf(off) < RIDE_OFF_MOST) {
            go.puts++;
            go.rests = 0u;
            go.way = off > 0.0f ? 1.0f : -1.0f;
            go.far = go.left = fabsf(off);
            go.done = 0.0f;
            go.braked = false;
            return;
        }
        h.px = go.arced ? h.x : go.puts != 0u ? go.tx : go.px0 + go.way * go.far * pc; /* the plan is where the order said (after an arc: where it stands) */
        h.py = go.arced ? h.y : go.puts != 0u ? go.ty : go.py0 + go.way * go.far * ps;
        if (set_ten() && !go.arced) { /* ... and under set 10 where it stands, as long as that is within SILK_STAYS of the order's mark: the mark moves, and the next drive counts from the order's */
            const float gx = h.x - h.px, gy = h.y - h.py;
            if (gx * gx + gy * gy <= SILK_STAYS * SILK_STAYS) { h.gx = gx; h.gy = gy; h.px = h.x; h.py = h.y; }
        }
        go.on = false;
        c.note = NOTE_GONE;
        c.note_a = 0.06652f * ((h.x - go.x0) * pc + (h.y - go.y0) * ps);
        c.note_b = 0.06652f * h.beside;
    }
}

static void control_go_ends(void) { go.on = false; }

/* ---- 3.8.0 (F29): rules as dials, and the fence ----
   The owner: "RULES AS DIALS, the first ten: one frame, RAM only, bounded as in F28-LOG section 18, back to normal at power-off." Command 6C DD VV. Each row: the
   least and the most a dial takes; 0 is "as built", and so is every dial after switch-on, in the link's hold and after 6C FF FF. */
uint8_t dial[DIALS];
static const uint8_t DIAL_RANGE[DIALS][2] = {{2u, 60u}, {4u, 40u}, {10u, 20u}, {60u, 70u}, {10u, 20u}, {90u, 115u}, {1u, 7u}, {8u, 50u}, {46u, 60u}, {12u, 30u}, {20u, 40u}, {8u, 16u},
                                             {20u, 200u}, {4u, 100u}, {4u, 100u}, {4u, 100u}};
/* The fence (the owner, F29: "It went down the stairs although it knew it was outside. The landing is told once a flight; before the edge the robot brakes, stands and
   comes home; if it is outside it moves only inwards. Count in how unsure its place and heading are, and make the fence tighter after a hit or a fall. It holds without
   the PC and in limit runs too."). The landing is a box round home, the place where the hands let go: so far ahead, behind, to the left and to the right, as home faces
   (the dials DIAL_AHEAD to DIAL_RIGHT, 5 cm each; no fence until "ahead" is told). The place is the robot's own count (place_step). Every tick it asks where the wheel
   would stand if the plan braked now: beyond the fence, and further out than it is, ends what is under way (a drive by distance, the lab, an arc, a way home that was
   asked for, the stick); the plan brakes as every plan does (in a limit run as that run brakes: ending it first made the brake wait), the robot stands and comes home
   by itself, which ends a limit run. Outside, whatever would take it further out is ended the same way, so it moves only inwards; standing outside with nothing to do
   it comes home, FENCE_TRIES times. No balance is touched: a body that has to be caught is caught wherever it is.
   How unsure: FENCE_BASE where it began; the heading as a slope of the way ahead, FENCE_SLOPE as the hands set it down (4 deg), more with every tick of the
   run (FENCE_GROWS: 1.5 deg a minute) and with all it turned (FENCE_TURNS), FENCE_SLOPE_MOST at most (12 deg); FENCE_WAY of the way along it. After a wall was felt the box is FENCE_HIT cm tighter on
   every side, after a fall FENCE_FALL, FENCE_TIGHT_MOST in all, until power-off or until another landing is told. */
#define CM_PER_COUNT      0.006652f   /* 5.2 cm a quarter turn of the drive wheel, 780 counts */
#define FENCE_STEP        752         /* counts: 5 cm (the fence counts in whole counts: no soft float in it but the stopping way) */
#define FENCE_BASE        752         /* counts: 5 cm */
#define FENCE_SLOPE       72.0f       /* 1/1024: 4 deg, as the hands set it down */
#define FENCE_GROWS       0.0022f     /* 1/1024 a tick: 1.5 deg a minute (flight 11: the heading went 1 to 4 deg a minute in whole runs; flight 12: less, either way) */
#define FENCE_TURNS       0.0004f     /* 1/1024 for each deg/s of turning a tick: 0.45 per cent of all it turned, as the gyro's scale is known (flight 7: 0.3) */
#define FENCE_SLOPE_MOST  218.0f      /* 1/1024: 12 deg: so far the time takes it */
#define FENCE_SLOPE_END   373.0f      /* 1/1024: 20 deg: ... and so far what it turned (the first attack, F29: ten spins with a scale 0.3 per cent off are 11 deg, and 12 was the end) */
#define FENCE_WAY         31          /* 1/1024: 0.03 */
#define FENCE_HIT         FENCE_HIT_CM /* cm */
#define FENCE_FALL        5u
#define FENCE_TIGHT_MOST  25u
#define FENCE_SLACK       150         /* counts: 1 cm */
#define FENCE_LAG         40.0f       /* ticks the wheel rolls on before a brake bites */
#define FENCE_GAINS       0.08f       /* s: so long a plan that speeds up goes on doing so (simulated: a limit run at 15 deg gained 11 counts a tick more) */
#define FENCE_ARC         2.0f
#define FENCE_ROUND       0.5f        /* s */
#define FENCE_FAST        45.0f       /* counts a tick: 0.6 m/s */
#define FENCE_LATE        20.0f       /* counts for each (count a tick beyond FENCE_FAST) squared */
#define FENCE_TIPS        0.33f       /* ticks for each count a tick per s the plan speeds up by: the lean forward comes back first (RIDE_JERK) */
#define FENCE_MORE        1.5f        /* times the way a ride's own brake counts on */
#define FENCE_PROBE       300.0f      /* counts: 2 cm */
#define FENCE_GO_OVER     1500.0f     /* counts: 10 cm beyond a drive by distance's own end */
#define FENCE_TRIES       3u
#define FENCE_SLOWS       20u         /* ticks on end: as an arc begins its rate is small for a moment, and its circle seems wide */
#define FENCE_ARC_A       100.0f      /* counts for each count a tick, and ... */
#define FENCE_ARC_B       4.6f        /* ... for each squared: what set 9 rolls on once an arc is dropped and it brakes straight on (simulated: 14 cm from 0.22 m/s, 42 cm and 69 at most from 0.5) */
#define FENCE_RATE        20.0f       /* deg/s: from here on an arc is a circle */
#define FENCE_WIDER       1.25f       /* times the radius it goes round at: it gets faster, and wider with that */
enum { FENCE_FREE = 0, FENCE_BRAKES, FENCE_HOME };
/* 3.9.0 (F30, CT-64 under set 10): the doubt of the heading by what makes it. FLOWN, flight 13: the fence spoke 31 times and never rightly. Its doubt grew with the
   time (1.5 deg a minute) and with ALL the turning (0.45 per cent: 7,700 deg are 35), and was at its end of 12 and 20 deg in every long run; but the heading was 15.9 deg
   off after the first run, while the sensor warmed by 3 deg and had turned 630 deg, and 3.7 after the second, which turned 7,700. What moves the heading is the gyro's zero,
   and that goes with the warmth; a scale that is off turns the heading back as the robot turns back. So, under set 10, the doubt is the sum of:
   FENCE_SLOPE, as the hands set it down (4 deg);
   what the zero may have been off by in every tick so far (attitude_zero_unsure(): 0.006 deg/s always, and 0.013 for each degree the sensor is warmer than at its rest,
   less once the rests have shown the slope): large while the zero moves, small afterwards;
   FENCE_NET of where the turning stands now, left less right (the scale: it shrinks as the robot turns back), and FENCE_ALL of all of it (what each turn leaves: flown,
   7,700 deg left less than 3.7).
   FENCE_SLOPE_TEN at most (36 deg: the doubt is to hold what the heading may be off by, and a first run from cold may be 31 deg off at its end). It does not shrink while the robot stands: nothing the robot has sees its heading then (F27 tried the gyro three ways; F30 looked at
   what A + B gain in the standing seconds of flight 13, 75 windows: a scatter of 3 to 4 units/s, and no step with the zero's known error). */
#define FENCE_ZERO_NINE   0.025f      /* deg/s: the least the zero is unsure by while set 9 flies (that set keeps no line by the thermometer) */
#define FENCE_NET         0.08f       /* 1/1024 a deg: 0.45 per cent */
#define FENCE_ALL         0.0054f     /* 1/1024 a deg: 0.03 per cent */
#define FENCE_ZERO        0.0894f     /* 1/1024 for each deg/s the zero may be off, a tick */
#define FENCE_SLOPE_LOST  4096.0f      /* 1/1024, 3.9.1, set 11: the zero is lost (a knock, a thermometer that does not move): the doubt has this end instead, where only some 10 cm about home are inside: it comes home, and stays until a fix or a rest */
#define FENCE_SLOPE_TEN    744.0f      /* 1/1024: 36 deg. A first run from cold may be so far off at its end (a slope known to a third, 2,400 degree seconds of warmth) */
static struct { uint8_t tight, stage, tries, slows; bool ran, deaf; float doubt, zero, net, all; } fence; /* slows: ticks on end a circle reached beyond; FENCE_SLOWS: it gets slow */ /* tight: outlives a run, not a power-off; doubt: the heading's, as a slope in 1/1024 */

static bool fence_acts(void) { return fence.stage != FENCE_FREE; }
/* There is a fence once all four sides were told: told one after the other while it stood, the first alone was a landing with no room behind and beside, and the
   fence acted at once and refused the other three (flight 13's plan, simulated). */
static bool fenced(void) { return dial[DIAL_AHEAD] != 0u && dial[DIAL_BEHIND] != 0u && dial[DIAL_LEFT] != 0u && dial[DIAL_RIGHT] != 0u; }
static void fence_tighter(uint8_t cm) { fence.tight = (uint8_t)(fence.tight + cm > FENCE_TIGHT_MOST ? FENCE_TIGHT_MOST : fence.tight + cm); }

/* Counts this place is beyond the fence, on the side where that is most; negative: so far inside. */
static __attribute__((noinline)) int32_t fence_over(int32_t x, int32_t y)
{
    const int32_t ax = x < 0 ? -x : x, ay = y < 0 ? -y : y, tight = 150 * (int32_t)fence.tight + FENCE_BASE, slope = (int32_t)fence.doubt;
    const int32_t side = tight + ((slope * ax) >> 10), end = tight + ((FENCE_WAY * ax + slope * ay) >> 10);
    const int32_t a = x + end - FENCE_STEP * (int32_t)dial[DIAL_AHEAD], b = end - x - FENCE_STEP * (int32_t)dial[DIAL_BEHIND];
    const int32_t l = y + side - FENCE_STEP * (int32_t)dial[DIAL_LEFT], r = side - y - FENCE_STEP * (int32_t)dial[DIAL_RIGHT];
    const int32_t ends = a > b ? a : b, sides = l > r ? l : r;
    return ends > sides ? ends : sides;
}

static __attribute__((noinline)) void fence_step(view_t *v)
{
    if (!fenced() || !v->running || !h.let_go) { fence.stage = FENCE_FREE; fence.doubt = FENCE_SLOPE; fence.tries = 0u; fence.deaf = false; fence.slows = 0u; fence.zero = fence.net = fence.all = 0.0f; return; }
    fence.ran = true;
    /* (The attack of F30: counted under set 10 alone, a run that flew some blocks under set 9 came back with a doubt of 5 deg for a heading 5.5 off, and 23 of 64
       simulated robots were outside by up to 45 cm. What the doubt is made of is counted under every set; under set 9 the zero by what that set does not
       know of it.) */
    fence.zero += FENCE_ZERO * (set_ten() ? attitude_zero_unsure() : fmaxf(attitude_zero_unsure(), FENCE_ZERO_NINE));
    fence.net += DT * v->att->turn_rate;
    fence.all += DT * fabsf(v->att->turn_rate);
    if (set_ten()) {
        fence.doubt = fminf(set_eleven() && attitude_zero_lost() != 0u ? FENCE_SLOPE_LOST : FENCE_SLOPE_TEN, FENCE_SLOPE + fence.zero + FENCE_NET * fabsf(fence.net) + FENCE_ALL * fence.all);
    } else {
        fence.doubt = fminf(FENCE_SLOPE_END, fence.doubt + (fence.doubt < FENCE_SLOPE_MOST ? FENCE_GROWS : 0.0f) + FENCE_TURNS * fabsf(v->att->turn_rate));
    }
    if (v->joy.released && fence.stage == FENCE_FREE) { fence.deaf = false; } /* (the first attack, F29: let go for a moment while it still braked, the stick drove it on outwards) */
    if (fence.deaf) { v->joy = joy_map(JOY_RELEASED_ANGLE); } /* the stick that drove it to the fence is not heard again until it was let go once */
    /* Where it would stand: its plan rolling, so far ahead as the brake needs (the wheel is ahead of a plan that speeds up, and the plan brakes later than it is told:
       FENCE_MORE and FENCE_LAG; simulated, a sprint stood 30 cm on at most where this counts on 31); standing, a step the way it is asked to go. What the wheel
       rolls to keep the body up is not judged: that is no way it goes. */
    const float gains = fmaxf(0.0f, c.speed < 0.0f ? -c.plan_acc : c.plan_acc), fast = fmaxf(fabsf(c.speed), fabsf(v->drive_calm)) + FENCE_GAINS * gains; /* (a plan that still speeds up) */
    float stop = c.speed != 0.0f ? c.speed : v->joy.drive_target != 0 ? (float)v->joy.drive_target : go.on && !go.stopped ? go.way : 0.0f;
    if (stop != 0.0f) {
        const float beyond = fmaxf(0.0f, fast - FENCE_FAST); /* near the motor's top the wheel has no room to run ahead of the body: the brake comes late */
        stop = (stop < 0.0f ? -1.0f : 1.0f) * (c.speed == 0.0f ? FENCE_PROBE : (ride_knows() ? FENCE_MORE * ride_way(fast) : fast * (10.0f * fast + GO_LAG)) + fast * (FENCE_LAG + FENCE_TIPS * gains) + FENCE_LATE * beyond * beyond); /* (the old law: DR_DOWN) */
    }
    /* 3.8.0, set 9, in an arc by its speed alone: what its ride counts on is long while it is slow (the wheel's room is kept for standing up: 24 cm at 0.22 m/s,
       where it stands after 14 at most), and half as much again, twice in an arc, was 82 cm: every slalom ended at its first arc (flight 13's plan, simulated).
       (The same for a drive straight on let 7 of 32 slow drives to the side out by 6 cm: there the ride's own way stays.) */
    const float by_speed = fast * (FENCE_ARC_A + FENCE_ARC_B * fast);
    if (set_nine() && (control_arcs() || turn_arc_next()) && c.speed != 0.0f) { stop = stop < 0.0f ? -by_speed : by_speed; } /* (... and between two arcs of a path) */
    /* 3.9.1, set 11 (CT-71): a drive by distance ends by itself, and where is known: it is not judged further on than its own end and FENCE_GO_OVER. (Judged by
       its plan's speed alone, a drive of 36 cm to the side under the sprint's law was ended after 6 cm on a landing with 60 cm there: the plan sped up as for
       a sprint, and a sprint's brake needs 50 cm. Simulated, every one of 32.) */
    if (set_eleven() && go.on && !go.stopped && !go.arced && !control_arcs() && !turn_arc_next() && stop * go.way > 0.0f && fabsf(stop) > go.left + FENCE_GO_OVER) { stop = go.way * (go.left + FENCE_GO_OVER); }
    float beside = 0.0f;
    if (control_arcs() && c.speed != 0.0f) {
        /* In an arc the brake is slower (the lean into the curve comes up first: FENCE_ARC times the way) and the body turns on meanwhile, FENCE_ROUND s of its
           rate (simulated, 30 cm at 0.5 m/s: 42 cm and 54 deg in the middle, 69 cm at most). It stands at the end of that arc's chord. */
        float round = FENCE_ROUND * v->att->turn_rate * (c.speed < 0.0f ? -1.0f : 1.0f), sine, cosine;
        round = round > 90.0f ? 90.0f : round < -90.0f ? -90.0f : round;
        fw_sincos(0.5f * round, &sine, &cosine);
        if (!set_nine()) { stop *= FENCE_ARC; } /* (set 9: by its speed alone, above) */
        stop *= fabsf(round) > 5.0f ? sine * 114.59f / round : 1.0f;
        beside = stop * sine;
        stop *= cosine;
    }
    const int32_t now = fence_over((int32_t)h.x, (int32_t)h.y);
    const int32_t then = fence_over((int32_t)(h.x + stop * h.cosine - beside * h.sine), (int32_t)(h.y + stop * h.sine + beside * h.cosine));
    bool acts = then > 0 && then > now;
    /* 3.8.0, set 9 (flight 13's plan, simulated: with the chord above the fence ended every circle at speed and every slalom on a landing 1.2 m wide, and a brake
       straight out of a circle at 0.5 m/s does need 42 to 69 cm). An arc that goes round is a circle, and its place is known: its radius by the speed it rolls at and the rate
       it turns at (tighter than its plan's while it is slow, for a lean that was told), and no more than its plan's and a fifth while the rate still comes up; its
       centre beside the wheel. A round's straight is no circle: that is judged as a drive is. Judged is where it will be while it goes round, every 60 deg of what it has left; a point of it beyond the
       fence and the arc gets slow where it is, in its own circle (control.c, its speed), and at a crawl it ends as anything does here. */
    /* 3.9.0, set 10 (whole runs, simulated: every circle of 20 cm begun 90 cm ahead on the middle line was ended. As its rate came up it was judged 30 cm wide, 60 across
       where it is 36 to 40; it got slow, and slow it stayed until it crawled and was ended, well inside). Its plan's radius and a quarter, no more; and once all of it is
       inside again for as long as it was beyond, it goes on at its speed. Ended is only one that still reaches beyond at a crawl. */
    const bool ten = set_ten();
    const float rate = turn_arc_way(), radius = FENCE_WIDER * fminf(fabsf(v->drive_calm) * 11459.0f / (fabsf(c.turns_calm) + 1.0f), (ten ? 1.0f : 1.2f) * turn_arc_radius());
    const bool round = set_nine() && turn_arc_goes() && c.speed != 0.0f && turn_arc_straight() % 3u == 0u && (fabsf(c.turns_calm) > FENCE_RATE || (ten && fence.slows > 0u)); /* (set 10: slowed to a crawl it turns at 23 deg/s, and is a circle still) */ /* (no rounds, or a half round; and it does turn: an arc that only rolls on is a drive) */
    float ex = 0.0f, ey = 0.0f, reach = 0.0f;
    if (ten && turn_eight_disc(&ex, &ey, &reach)) {
        /* 3.9.0, set 10 (CT-69): the endless eight is judged as the whole figure, the disc round its crossing that its circles and their tails stay in: where that
           reaches beyond the fence the figure ends, and the robot, which is inside it, brakes, stands and comes home. (Judged circle by circle and as a drive
           straight on in between, the tails ended it: 39 cm of stopping way where it faces the side, simulated.) */
        static const float ROUND_X[8] = {1.0f, 0.7071f, 0.0f, -0.7071f, -1.0f, -0.7071f, 0.0f, 0.7071f}, ROUND_Y[8] = {0.0f, 0.7071f, 1.0f, 0.7071f, 0.0f, -0.7071f, -1.0f, -0.7071f};
        /* 3.9.1, set 11 (CT-73): the ring is judged with the doubt the heading had as it was placed. What the gyro is off by while it goes round turns no
           circle about home: a scale off by 0.5 per cent makes the true circle 0.5 per cent larger, about the same centre, and a zero off by 0.05 deg/s 0.1 per
           cent. (Judged with the doubt as it grows, 1.6 deg for each round more one way than the other, a ring of 35 cm was ended after a round or two:
           simulated, every one of 32, none of them nearer than 19 cm to an edge.) What the doubt has grown by holds again for all that follows the ring. */
        const float grown = fence.doubt;
        int32_t here = now;
        if (set_eleven() && (turn_ring() || turn_ring_stops())) { /* (... and while it turns out of its circle and brakes: judged with the doubt as it had grown there, every ring that was told to come home was ended by the fence as it left) */
            if (ring_doubt == 0.0f) { ring_doubt = fence.doubt; }
            fence.doubt = fminf(fence.doubt, ring_doubt);
            here = fence_over((int32_t)h.x, (int32_t)h.y);
        } else { ring_doubt = 0.0f; }
        int32_t most = -1000000;
        /* (3.9.1: the eight points are the same from tick to tick while the figure stays where it is: they are laid out once, and only judged in every tick.
           The ring's tick took 3.10 ms of 3.1 on the emulated chip.) */
        static struct { float x, y, reach; bool ring, have; int32_t px[8], py[8]; } rim;
        const bool ringed = set_eleven() && turn_ring();
        if (!rim.have || rim.x != ex || rim.y != ey || rim.reach != reach || rim.ring != ringed) {
            rim.x = ex; rim.y = ey; rim.reach = reach; rim.ring = ringed; rim.have = true;
            for (uint8_t i = 0u; i < 8u; i++) { /* eight points of its rim, and a twelfth more for what lies between them (3.9.1, the ring: its circle is known, and the points ahead, behind and to the sides are its own) */
                const float wide = ringed && i % 2u == 0u ? 1.0f : 1.08f;
                rim.px[i] = (int32_t)(ex + wide * reach * ROUND_X[i]); rim.py[i] = (int32_t)(ey + wide * reach * ROUND_Y[i]);
            }
        }
        for (uint8_t i = 0u; i < 8u; i++) {
            const int32_t there = fence_over(rim.px[i], rim.py[i]);
            most = there > most ? there : most;
        }
        acts = most > 0 && most > here;
        fence.doubt = grown;
        fence.slows = 0u;
    } else if (round) {
        ring_doubt = 0.0f;
        const float way = c.speed < 0.0f ? -rate : rate;
        float rx = way * radius * h.sine, ry = -way * radius * h.cosine, left = fminf(turn_arc_left(), 300.0f); /* from the circle's centre to the wheel */
        const float cx = h.x - rx, cy = h.y - ry;
        int32_t most = now;
        while (left > 0.0f) {
            const float step = fminf(left, 60.0f), was = rx;
            float sine, cosine;
            fw_sincos(rate < 0.0f ? -step : step, &sine, &cosine);
            rx = was * cosine - ry * sine; ry = was * sine + ry * cosine;
            const int32_t there = fence_over((int32_t)(cx + rx), (int32_t)(cy + ry));
            most = there > most ? there : most;
            left -= step;
        }
        if (turn_arc_left() < 300.0f) { /* ... and where it would stand once the arc is over and it rolls on as it faces then. (3.9.0, set 10, as first built, did not
                                           judge this while another arc waited, for a slalom that was ended at its first arc. The attack of F30: an arc that ends facing an
                                           edge with another behind it then left by up to 46 cm, 9 of 64 simulated robots, where set 9 keeps all 7 cm inside. It is judged.) */
            const float on = (rate < 0.0f ? -by_speed : by_speed) / radius;
            const int32_t there = fence_over((int32_t)(cx + rx - on * ry), (int32_t)(cy + ry + on * rx));
            most = there > most ? there : most;
        }
        const bool beyond = most > 0 && most > now;
        if (ten) { fence.slows = (uint8_t)(beyond ? (fence.slows < 2u * FENCE_SLOWS ? fence.slows + 1u : 2u * FENCE_SLOWS) : fence.slows == FENCE_SLOWS ? 0u : fence.slows > 0u ? fence.slows - 1u : 0u); }
        else { fence.slows = (uint8_t)(beyond ? (fence.slows < FENCE_SLOWS ? fence.slows + 1u : FENCE_SLOWS) : fence.slows < FENCE_SLOWS ? 0u : FENCE_SLOWS); }
        acts = fence.slows >= FENCE_SLOWS && (!ten || beyond) && (fast <= ROUND_CRAWL + 2.0f || turn_arc_left() < 300.0f); /* (an arc that ends soon is ended now, while it still faces as it came: getting slow in it, 3 of 32 were 8 cm out at its end) */
    } else if (fence.slows >= FENCE_SLOWS && !ten) { acts = true; } /* the arc it slowed ended meanwhile: so does the figure (set 10: it is judged as it rolls on, above) */
    else { fence.slows = 0u; }
    if (now <= 0) { fence.tries = 0u; }
    const bool idle = c.speed == 0.0f && v->joy.released && !go.on && h.stage == HOME_NOT && !control_turning() && !c.stepping
                      && !ring_home.owed; /* (3.9.1: a ring that was told to come home has left and stands at its rim: the way home begins in this tick, and is not the fence's) */
    if (fence.stage == FENCE_FREE && (acts || (now > FENCE_SLACK && idle && fence.tries < FENCE_TRIES))) {
        fence.stage = FENCE_BRAKES;
        fence.slows = 0u;
        fence.deaf = true;
        fence.tries++;
        h.stage = HOME_NOT;
        if (control_arcs()) { turn_drop(); } /* an arc ends here: it brakes straight on, as counted */
        else if (set_eleven() && turn_ring()) { turn_owes_none(); } /* 3.9.1: a ring the fence refused as it was placed (it still rolled straight on to its circle) is no ring any more: left asked, it was refused again in every tick, and at home */
        v->joy = joy_map(JOY_RELEASED_ANGLE);
        c.note = NOTE_FENCE; c.note_a = CM_PER_COUNT * h.x; c.note_b = CM_PER_COUNT * h.y;
    }
    if (fence.stage == FENCE_BRAKES) { /* whatever is ordered meanwhile makes way, but the way home */
        control_go_ends();
        lab_end();
        if (h.stage != HOME_NOT || (c.speed == 0.0f && fabsf(v->drive_calm) < 2.0f && control_home())) { fence.stage = FENCE_HOME; }
    } else if (h.stage == HOME_NOT) {
        fence.stage = FENCE_FREE; /* at home, or a new press of the stick ended the way there: what it asks is judged as anything is. (The way home itself is not judged) */
    }
}

/* 3.9.1 (F32, set 11; CT-72): the true place and heading, command 6A again (the owner: "command 6A again (true place and heading, bounded, blended in, RAM only), now
   also from the arrow keys"; 3.7.0 had it for a camera, 3.8.0 took it out). Three frames in a row, each with fourteen signed bits: cm ahead of home, cm to its left,
   0.1 deg from home's direction (left positive). With the third the fix is whole: what it differs by from what the robot counted, TRUTH_STEP and TRUTH_TURN at most,
   goes in over half a second. The place: home itself moves, with what is kept from it (the plan, a drive's line), so the robot stands where it stood and "come home"
   ends where home really is; the fence's landing is counted from home and moves with it. The heading: home's direction turns; the robot stands as it stood (3.7.0
   turned its course with it, and the body after it: at home the owner has just set it straight with his keys). A whole fix is the owner's word that he looked: the
   fence's doubt of the heading begins again at what his hands are trusted with (FENCE_SLOPE), and a knock is forgiven (attitude.c). */
#define TRUTH_FAR         1000        /* cm: a place further from home is none */
#define TRUTH_FRESH       200u        /* ticks: the three parts of a fix come within a second */
#define TRUTH_STEP        3000.0f     /* counts, 20 cm: the most one fix moves home */
#define TRUTH_TURN        15.0f       /* deg: the most one fix turns it */
#define TRUTH_SUM         45000.0f    /* counts, 3 m: the most all fixes of a run move home, ahead and to the side each. (3.7.0: 40 cm of a camera. As first built here: 90 cm and 120 deg. A run
                                         of 45 minutes has a fix after every block, and what the count is off by after a ring has one sign: simulated, 120 deg were used up after
                                         thirty blocks, the fixes after that took nothing and still took the fence's doubt back, and 6 of 32 robots were outside by up to 19 cm.) */
#define TRUTH_SUM_TURN    3600.0f     /* deg: ... and turn it: ten full turns (a gyro's scale 0.3 per cent off is 1 deg for each round of a ring more one way than the other) */
#define TRUTH_WHOLE       150.0f      /* counts, 1 cm, and ... */
#define TRUTH_WHOLE_TURN  0.5f        /* ... deg: a fix that a bound cut by more than this was not taken whole */
#define TRUTH_BLEND       0.01f       /* a tick: half a second */
static struct { int16_t x, y; uint8_t have; bool goes; uint16_t age; float d[3], sum[3], heading; } truth; /* d: what is still to go in, counts ahead and to the left, deg; sum: what this run's fixes took in all */
static void truth_ends(void) { memset(&truth, 0, sizeof truth); }
bool control_truth(uint8_t which, int16_t value)
{
    if (!set_eleven() || !h.let_go || h.stage != HOME_NOT || go.on || fence_acts()) { truth.have = 0u; return false; } /* no home yet, on the way to it, or in an order */
    const bool near = value >= -TRUTH_FAR && value <= TRUTH_FAR;
    if (which == 0u && near) { truth.x = value; truth.have = 1u; truth.age = 0u; return true; }
    if (which == 1u && truth.have == 1u && near) { truth.y = value; truth.have = 2u; return true; }
    if (which != 2u || truth.have != 2u || truth.age > TRUTH_FRESH || value < -1800 || value > 1800) { truth.have = 0u; return false; }
    truth.have = 0u;
    const float differs[3] = {(float)truth.x * (1.0f / CM_PER_COUNT) - h.x, (float)truth.y * (1.0f / CM_PER_COUNT) - h.y, wrapped(0.1f * (float)value - (truth.heading - h.faces))};
    bool whole = true;
    for (int i = 0; i < 3; i++) { /* bounded a fix, and bounded in all */
        const float most = i == 2 ? TRUTH_SUM_TURN : TRUTH_SUM, taken = truth.sum[i] - truth.d[i]; /* (what an earlier fix had not brought in yet is given up) */
        truth.d[i] = clampf(taken + clampf(differs[i], i == 2 ? TRUTH_TURN : TRUTH_STEP), most) - taken;
        truth.sum[i] = taken + truth.d[i];
        if (fabsf(truth.d[i] - differs[i]) > (i == 2 ? TRUTH_WHOLE_TURN : TRUTH_WHOLE)) { whole = false; }
    }
    truth.goes = true;
    /* Only a fix taken whole is his word that the robot now knows where it is: the doubt begins again and a knock is forgiven. One that a bound cut leaves the
       robot off what he said: the doubt stays, the note says so (a negative), and the app tells the fix again. */
    if (whole) {
        fence.zero = fence.net = fence.all = 0.0f;
        attitude_zero_forgiven();
    }
    c.note = NOTE_TRUTH; c.note_a = 10.0f * CM_PER_COUNT * (fabsf(truth.d[0]) + fabsf(truth.d[1])); c.note_b = 10.0f * truth.d[2];
    if (!whole) { c.note_a = -c.note_a - 1.0f; }
    return true;
}
static void truth_step(const view_t *v)
{
    truth.heading = v->att->heading_deg;
    if (truth.age < 60000u) { truth.age++; }
    if (!truth.goes) { return; } /* (nothing to bring in: no sums in the ticks of a run without a fix) */
    float s[3];
    for (int i = 0; i < 3; i++) { s[i] = truth.d[i] * TRUTH_BLEND; truth.d[i] = fabsf(truth.d[i]) < 0.02f ? 0.0f : truth.d[i] - s[i]; }
    if (s[0] == 0.0f && s[1] == 0.0f && s[2] == 0.0f) { truth.goes = false; return; }
    h.x += s[0]; h.px += s[0]; go.x0 += s[0]; go.px0 += s[0]; go.tx += s[0];
    h.y += s[1]; h.py += s[1]; go.y0 += s[1]; go.py0 += s[1]; go.ty += s[1];
    h.faces -= s[2];
}

static void dials_built(void) { memset(dial, 0, DIAL_AHEAD); }
uint8_t control_dial_is(uint8_t which) { return which < DIALS ? dial[which] : 0u; } /* (for the tests: not in the chip's program) */
/* What the stops go by in this tick (sf_sample_t; the rules themselves stay in sf_run.c). The owner, F29: "LIMIT RUNS only, told and ended as in 3.7.0: ... the stop
   for a drive at its limit after 200 ticks instead of 100; the reaction wheels' stop at 150 at once and 135 for half a second": under set 9, as long as SF-1 is wide
   there. The lean's dial: SF-1 front to back follows 4 deg behind it, from its 15 up to 20. */
void control_stops(uint8_t out[3])
{
    const bool nine = limit_run.on && set_nine();
    out[0] = dial[DIAL_CMD_TICKS] != 0u ? dial[DIAL_CMD_TICKS] : nine ? 20u : 0u;
    out[1] = (uint8_t)(dial[DIAL_WHEELS] | (nine ? 0x80u : 0u));
    out[2] = dial[DIAL_LEAN] > 11u ? (uint8_t)(dial[DIAL_LEAN] + 4u) : 0u;
}

bool control_dial(uint8_t which, uint8_t value)
{
    if (which == 0xFFu && value == 0xFFu) {
        dials_built();
    } else if (go.on || h.stage != HOME_NOT || which >= DIALS || (value != 0u && (value < DIAL_RANGE[which][0] || value > DIAL_RANGE[which][1])) || (value == 0u && which >= DIAL_AHEAD)
               || (which == DIAL_WHEELS && value % 10u != 0u)) {
        return false;
    } else {
        if (which >= DIAL_AHEAD && dial[which] != value) { fence.tight = 0u; } /* another landing: what was learnt of the old one is not held against it */
        dial[which] = value;
    }
    c.note = NOTE_DIAL; c.note_a = (float)which; c.note_b = (float)value;
    return true;
}

/* 3.3.0: a turn that is ordered in a drive by distance forward is an arc of it, as ever; any other drive, and the way home, make way. */
void control_turn_takes(float deg)
{
    (void)deg;
    h.stage = HOME_NOT;
    if (c.speed == 0.0f) { c.position = c.held_place = 0.0f; } /* it turns where it stands: no roll back to where it stood */
    if (go.on && !(go.way > 0.0f && !go.stopped && !c.bumped && variant.turn != 0u && variant.drive != 0u)) { go.on = false; }
}

/* 3.1.0 (F20), command 67 00 PP: the lab begins as "come home" does, standing, with nothing under way; 0 ends it at any time. */
bool control_lab(uint8_t program)
{
    if (program == LAB_END) { const bool was = lab_on(); lab_end(); return was; }
    if (program == LAB_PUSHES && go.on && go.begun && !go.stopped && !c.bumped && c.speed != 0.0f) { /* 3.3.0: in a drive by distance it is one push, at once */
        if (!lab_push_once()) { return false; }
        c.moment = BB_KIND_PUSH;
        c.moment_sub = c.speed < 0.0f ? 1u : 0u;
        return true;
    }
    if (set_rides() && ((program == LAB_PUSHES && go_was > 0u) || turn_owes())) { return false; }
    if (program > LAB_ORDERS || (control_turning() && !turn_own()) || c.rock_on || c.bumped || h.stage != HOME_NOT || !h.let_go || go.on || lab_on()) { return false; }
    return lab_begin(program);
}
static bool drives_itself(void) { return h.stage != HOME_NOT || go.on; }
static bool drive_by_distance(void) { return go.on && go.begun && !go.stopped; }
static float drive_left(void) { return go.left; }
static bool drive_arced(void) { return go.on && go.arced; }
static bool drive_arc_late(void) { return go.on && go.arced && go.done >= go.far; }

uint8_t variant_turn(void) { return variant.turn; }
uint8_t variant_drive(void) { return variant.drive; }
float drive_wall(void) { return c.wall; }
void drive_wall_forget(void) { c.wall = 0.0f; }
void control_variants(uint8_t *turn_variant, uint8_t *drive_variant) { *turn_variant = variant.turn; *drive_variant = variant.drive; }

bool control_choose(uint8_t turn_variant, uint8_t drive_variant)
{
    if (turn_variant >= TURN_VARIANTS || drive_variant >= DRIVE_VARIANTS) { return false; }
    if ((control_turning() && !turn_own()) || (fabsf(c.speed) > GO_CREEPS && !c.stepping) || c.rock_on || c.bumped || h.stage != HOME_NOT || go.on) { return false; } /* only standing, between two moves */
    const uint8_t before = variant.turn;
    variant.turn = turn_variant;
    variant.drive = drive_variant;
    variant.told = true;
    turn_law(before, turn_variant);
    return true;
}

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

static void start_from_zero(void) /* CT-8; only what was learned about the friction and the drive motor stays */
{
    const float kick = c.kick, tyre = c.tyre, strength = c.strength, speed = c.seen_speed, given = c.seen_given;
    memset(&c, 0, sizeof c);
    c.kick = kick;
    c.tyre = tyre;
    c.strength = strength;
    c.seen_speed = speed;
    c.seen_given = given;
    c.a.more = c.b.more = c.may = c.firm = 1.0f;
    arc_ahead.side = 0; /* 3.2.0: a run's first drive expects no arc (the run before may have been of another kind) */
    arc_ahead.made = false;
    c.in_hand = true; /* 2.4.0: a run that begins with the catch (it was already falling) is one he has just let go */
}

void control_init(void)
{
    memset(&ride, 0, sizeof ride);
    ride.leans = RIDE_LEANS_FIRST;
    c.kick = 1.0f;
    rest_volts = 24.0f; top_seen = 1.0f; /* 3.8.0 */
    c.strength = c.tyre = 1.0f;
    c.seen_speed = c.seen_given = 0.0f;
    memset(&learnt, 0, sizeof learnt);
    learnt.rub = 1.0f;
    memset(&variant, 0, sizeof variant);
    alg_init();
    hold_init(); /* (after alg_init: it says which law front to back) */
    lab_init();
    memset(&h, 0, sizeof h);
    memset(&aimed, 0, sizeof aimed);
    memset(dial, 0, sizeof dial);
    memset(&fence, 0, sizeof fence);
    start_from_zero();
    n_events = 0;
    zero_init();
    turn_init();
}

void control_told(control_told_t *out)
{
    memset(out, 0, sizeof *out);
    turn_told(out);
    out->plan_speed = (int16_t)fw_round(clampf(10.0f * c.speed, 127.0f));
    out->strength = (uint8_t)fw_round(fminf(63.0f, fmaxf(0.0f, 100.0f * (c.strength - 0.5f))));
    out->tyre = (uint8_t)fw_round(fminf(31.0f, fmaxf(0.0f, 10.0f * c.tyre)));
}

/* ---- sideways ---- */

static float calm(float *past, float now)
{
    if (c.seen == 0) { for (int i = 0; i < CALM_TAPS; i++) { past[i] = now; } }
    remember(past, CALM_TAPS, now);
    return recall(CALM, past, CALM_TAPS);
}

/* Roll, its rate and A - B without the frame's ringing, for all three parts of the law. */
static void calm_view(view_t *v)
{
    v->roll = calm(c.roll_in, v->att->roll_deg);
    v->roll_rate = calm(c.rate_in, v->att->roll_rate);
    v->opposed_calm = calm(c.opposed_in, v->opposed);
    c.seen = 1;
}

/* The change of A - B that keeps the body over its balance point, units/s2. */
static float balance_sideways(const view_t *v, float bound, uint8_t stage)
{
    const bool bounded = bound > 0.0f;
    const float lean_gain = (float)v->gain[0];
    float lean = v->roll - zero_roll_target();
    lean -= c.curve_lean; /* 2.3.0: into the curve, as a rider does (3.1.0: under every driving law, in an arc) */
    const float from_zero = lean;
    /* CT-13: in the hand the law's target gives way to where he holds it (below); stopping a fall, it is where that began; free, it comes back
       to the balance point. */
    if (stage != SF_STAGE_IN_HAND) { c.hold = towards(c.hold, 0.0f, HOLD_RETURNS * DT); }
    lean -= c.hold;
    if (stage != SF_STAGE_FREE) {
        c.trim = 0.0f;
    } else {
        /* The balance point moves with the place on the floor. The body's own motion shows it:
         * d(rate)/dt = FALL (lean - balance) + REACTION d(A - B)/dt, so balance = lean - (rest) / FALL, smoothed. */
        float gained = v->roll_rate - c.last_rate - REACTION * (v->opposed_calm - c.last_opposed);
        const float more = 0.01f * (float)v->gain[3] * (DT * (lean - c.trim) - gained / FALL);
        c.trim_room = towards(fmaxf(c.trim_room, TRIM_MAX), turn_curve_rate() != 0.0f ? ARC_TRIM : TRIM_MAX, ARC_TRIMS * DT);
        c.trim = clampf(c.trim + unwound(more, 1.0f, c.opposed_short), c.trim_room); /* a larger trim asks for more A - B */
        lean -= c.trim;
    }
    c.leans = lean + c.curve_lean; /* 3.1.0: deg it leans from where it balances: what an arc is steered by (control_turn.c) */
    c.last_rate = v->roll_rate;
    c.last_opposed = v->opposed_calm;
    /* The wheels idle apart, not at rest (FW_APART): the way they turn now, and from rest the way the first push sends them. */
    if (bounded || fabsf(v->opposed) < 1.0f) { c.apart = 0.0f; }
    else { c.apart = towards(c.apart, v->opposed > 0.0f ? FW_APART : -FW_APART, APART_RAMP * DT); }
    float acc = -(lean_gain * lean + 0.1f * (float)v->gain[1] * v->roll_rate - 0.01f * (float)v->gain[2] * (v->opposed - c.apart))
                - recall(ROLL_PAST, c.roll_past, ROLL_PASTS);
    if (stage == SF_STAGE_IN_HAND) { c.catching = 0; }
    else if (c.in_hand) { c.catching = CATCH_TICKS; } /* he let go in this tick, or it was started already falling */
    else if (c.catching > 0) { c.catching--; }
    acc = clampf(acc, c.catching > 0 ? CATCH_ACC_MAX : OPPOSED_ACC_MAX);
    if (bounded) { /* CT-13: a held body must not wind the wheels up */
        const float dir = acc > 0.0f ? 1.0f : -1.0f, room = bound - dir * v->opposed;
        acc = dir * fminf(fabsf(acc), 12.0f * room);
        /* The wheels have gone half of what they may and the body is still not there: hands hold it. The target gives way to them. */
        if (room < 0.5f * bound) { c.hold += HOLD_FOLLOWS * DT * (from_zero - c.hold); }
    }
    remember(c.roll_past, ROLL_PASTS, acc); /* as asked; drive_wheels_apart_and_together() puts in what the wheels really give */
    return acc;
}

/*
 * What the encoder shows is what arrived at the motor a tick or two ago, if the motor is as strong as the model's. A warm one, or one on a
 * low battery, gives less of everything: less push, but also less against friction and its own back voltage, and then the wheel
 * stays behind all the time. So its commands are multiplied by what it lacked lately.
 * That must not feed itself (S9): too much of it makes the body rock sideways, and a wheel that is driven to and fro while it
 * spins seems to lack even more, and so on until SF-3 stops the run. So while the body rocks, nothing is learned; nor during a
 * turn, whose short bursts and the slow braking after them would change the help from burst to burst.
 */
static void learn_strength(answer_t *w, const wheel_t *m, float speed)
{
    const float gained = speed - w->speed, u = w->u[1], push = u * speed > 0.0f ? m->push : m->brake;
    const bool spinning = fabsf(speed) > STRENGTH_SPEED && speed * w->speed > 0.0f;
    w->speed = speed;
    /* ... but for a wheel in a hard push: there the answer is far above anything that rocking does to it, and a weak motor found out late
       is a fall (2.0.1: at 70 % a start that began 0.3 deg off was lost with the wheels at 93). */
    const bool hard = w->acc[1] * speed > 0.0f && fabsf(w->acc[1]) > STRENGTH_HARD;
    if ((control_turning() || c.swing > STRENGTH_SWING) && !hard) { return; }
    if (!spinning || fabsf(u) >= (float)FLY_CMD_MAX) { return; }
    /* Both smoothed first: command and answer jump from tick to tick, and the answer is spread over some ticks. Tick by tick,
       a jumping command would always seem to be answered too weakly. */
    w->lacked += STRENGTH_SMOOTH * (0.2f * w->acc[0] + 0.8f * w->acc[1] - 200.0f * gained - w->lacked); /* the motors answer 0.8 ticks late */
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

/* ---- the wheels' commands ----
 *
 * A reaction wheel's motor pushes, or is reversed and brakes; in between the wheel only runs down, slowly. Its driver takes some ticks to
 * build a command up and begins at nothing after every reversal. 2.0.0 turned each wish into the exact command and so reversed its motors
 * every other tick; nothing of that arrived. So: a wheel that is to slow down a little is let run, with its driver kept up (PRIMED); what it
 * cannot give that way the other wheel gives, which can always push; and a motor is reversed only for what is still missing then.
 */

/* One wheel in this tick. */
typedef struct {
    const wheel_t *m;
    answer_t *w;
    float speed;   /* units, where it will be when the command arrives */
    float dir;     /* +1 or -1: the way it turns; at rest the way it was last driven, or is clearly asked to go */
    float hold;    /* PWM that just keeps this speed */
    float drag;    /* units/s2 that friction takes while it turns */
} spin_t;

static spin_t spin_of(const wheel_t *m, answer_t *w, float speed, float want)
{
    spin_t s = {m, w, speed, 1.0f, m->back * fabsf(speed) + m->dead, 0.0f};
    if (fabsf(speed) > REST_SPEED) {
        s.dir = speed > 0.0f ? 1.0f : -1.0f;
        s.drag = m->drag;
    } else { /* at rest: the way it was last driven, until it is asked the other way by more than a trifle */
        const float last = w->u[0] > 0.0f ? 1.0f : w->u[0] < 0.0f ? -1.0f : 0.0f;
        s.dir = last != 0.0f && want * last > -REST_TURN ? last : want < 0.0f ? -1.0f : 1.0f;
    }
    return s;
}

/* What the wheel gives of `acc` while its motor is not reversed: friction is all that slows it, and close to its limit nothing speeds it up. */
static float unreversed(const spin_t *s, float acc)
{
    return s->dir * fmaxf(governed(acc, s->speed) * s->dir, -s->drag);
}

/* `more` is still missing from this wheel. If that is a braking worth a reversal, it brakes, and gives it. */
static float braked(const spin_t *s, float more)
{
    const float braking = -more * s->dir;
    s->w->braking = braking > (s->w->braking || turn_full() ? BRAKE_KEEP : BRAKE_FROM) && s->drag != 0.0f;
    return s->w->braking ? more : 0.0f;
}

/* The PWM for this acceleration. */
static float command_for(const spin_t *s, float acc)
{
    const float over = acc * s->dir + s->drag;
    if (over > 0.0f) { return s->dir * (over / s->m->push + s->hold); }
    if (!s->w->braking) { return s->dir * PRIMED * s->hold; }
    return -s->dir * (-over / s->m->brake + s->m->brake_dead);
}

/* What the driver makes of the command, and the wheel of that: units/s2, as the data pack's dyn.driver() and dyn.fly_step(). */
static float arrives(const spin_t *s, float u)
{
    answer_t *w = s->w;
    const float had = u * w->acts < 0.0f ? 0.0f : fabsf(w->acts);
    w->acts = (u < 0.0f ? -1.0f : 1.0f) * fminf(fabsf(u), had + s->m->rise);
    const float along = w->acts * s->dir;
    if (along >= 0.0f) { return s->dir * (s->m->push * fmaxf(along - s->hold, 0.0f) - s->drag); }
    if (s->drag == 0.0f) { return -s->dir * s->m->push * fmaxf(-along - s->m->dead, 0.0f); } /* at rest the other way round is a push like any other */
    return -s->dir * (s->m->brake * fmaxf(-along - s->m->brake_dead, 0.0f) + s->drag);
}

static void drive_wheels_apart_and_together(const control_in_t *in, float opposed_acc, float common_acc, control_out_t *out)
{
    const float speed_a = 0.05f * (float)in->enc_fly_a, speed_b = 0.05f * (float)in->enc_fly_b;
    const float want_a = 0.5f * (common_acc + opposed_acc), want_b = 0.5f * (common_acc - opposed_acc);
    c.want_a = want_a;
    c.want_b = want_b;
    c.swing += 0.02f * (fabsf(in->att->roll_rate) - c.swing);
    learn_strength(&c.a, &WHEEL_A, speed_a);
    learn_strength(&c.b, &WHEEL_B, speed_b);
    const spin_t a = spin_of(&WHEEL_A, &c.a, speed_a + DT * c.a.acc[0], want_a), b = spin_of(&WHEEL_B, &c.b, speed_b + DT * c.b.acc[0], want_b);
    /* Balance goes first: what one wheel may not give, the other one gives. The body may turn a little then. */
    float acc_a = unreversed(&a, want_a), acc_b = unreversed(&b, want_b);
    const float short_a = want_a - acc_a, short_b = want_b - acc_b;
    acc_a = unreversed(&a, want_a - short_b);
    acc_b = unreversed(&b, want_b - short_a);
    /* What is missing even so can only come from a reversed motor: of A - B all of it, of A + B what a turn's burst asks for. */
    const float apart = (want_a - want_b) - (acc_a - acc_b), all = (want_a + want_b) - (acc_a + acc_b);
    const bool same_way = speed_a * speed_b > 0.0f; /* after a burst, or once one of them has run through standstill */
    const float slack = turn_firm() ? 0.0f : (turn_lets_down() || same_way) ? LETDOWN_SLACK : COMMON_SLACK;
    const float together = stalled() ? 0.0f : all - clampf(all, slack);
    acc_a += braked(&a, 0.5f * (together + apart));
    acc_b += braked(&b, 0.5f * (together - apart));
    const float limit = (float)FLY_CMD_MAX * 0.001f * (float)in->sup->authority_permille;
    float ua = command_for(&a, acc_a), ub = command_for(&b, acc_b);
    const float got_a = arrives(&a, clampf(ua, limit)), got_b = arrives(&b, clampf(ub, limit));
    c.roll_past[0] = got_a - got_b; /* the prediction counts on what the wheels get */
    remember(c.a.acc, 3, got_a);
    remember(c.b.acc, 3, got_b);
    ua *= helped(c.a.more);
    ub *= helped(c.b.more);
    ua = past_stall(&c.stall_a, &c.asked_a, ua, acc_a, in->enc_fly_a); /* in the hand as well (2.2.0): wheels that stick say nothing about who holds it */
    ub = past_stall(&c.stall_b, &c.asked_b, ub, acc_b, in->enc_fly_b);
    c.fly_a = clampf(towards(c.fly_a, ua, FLY_STEP), limit);
    c.fly_b = clampf(towards(c.fly_b, ub, FLY_STEP), limit);
    /* Only the limit itself counts here, not the 800 per tick: that passes within a few ticks. */
    c.opposed_short = (fabsf(ua) > limit && fabsf(c.fly_a) >= limit ? ua - c.fly_a : 0.0f) - (fabsf(ub) > limit && fabsf(c.fly_b) >= limit ? ub - c.fly_b : 0.0f);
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
    const float aim = first_size * fminf(c.kick, c.kick_most) * c.kick_dir;
    if (c.kick_tick > 0) {
        c.kick_tick++;
        if (c.kick_tick > 2) { c.kick_peak = fmaxf(c.kick_peak, speed * c.kick_dir); }
        if (c.kick_tick <= KICK_TICKS) {
            int left = KICK_TICKS + 1 - c.kick_tick;
            return (aim - KICK_LEFT[left] * c.torque_now) * KICK_SHARE[left];
        }
        /* 3.0.0: a kick that has started nothing by its second tick after is over at once, and the next one is larger (it waited out all of KICK_FOLLOW) */
        if (c.kick_tick <= KICK_TICKS + KICK_FOLLOW && !(c.urgent && c.kick_tick > KICK_TICKS + 2 && c.kick_peak <= 0.0f && speed == 0.0f)) { return u; }
        if (c.kick_peak < 1.0f) { c.kick *= c.urgent && c.kick_peak <= 0.0f ? KICK_UP : 1.04f; }
        if (c.kick_peak > 1.0f) { c.kick *= 0.99f; }
        c.kick = fminf(KICK_MOST, fmaxf(0.5f, c.kick));
        c.kick_tick = 0;
    }
    if (speed != 0.0f || fabsf(u) > KICK_PLAIN || first_size == 0.0f) { return u; }
    if (fabsf(u) < KICK_LEAST) { return 0.0f; }
    c.kick_tick = 1;
    c.kick_dir = u > 0.0f ? 1.0f : -1.0f;
    c.kick_peak = 0.0f;
    return (first_size * fminf(c.kick, c.kick_most) * c.kick_dir - KICK_LEFT[KICK_TICKS] * c.torque_now) * KICK_SHARE[KICK_TICKS];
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

/* Between what holds in calm and what holds in earnest. */
static float firmly(float calmly, float full) { return calmly + (full - calmly) * c.firm; }

/* The command that closes the gap: up to a small speed, with bounded force. */
static float take_up(float u, float motor)
{
    const float dir = u > 0.0f ? 1.0f : -1.0f;
    const float speed = TAKE_UP_SPEED + firmly(CALMLY_MORE, TAKE_UP_MORE) * 0.001f * fabsf(u);
    const float push = TAKE_UP_START + firmly(CALMLY_GAIN, TAKE_UP_GAIN) * (speed - dir * motor);
    return dir * fminf(TAKE_UP_MOST, fmaxf(0.0f, push));
}

/* What is added for the drive's friction at this pace. The model's exp(-x2) is taken as 1 / (1 + x2 + x2^2 / 2 + x2^3 / 6): the chip has no
   exponential function, and the two differ by less than 5 PWM at any pace. */
static float drive_friction(float pace)
{
    const float x2 = (pace / FRICTION_PACE) * (pace / FRICTION_PACE);
    return FRICTION_SHARE * (FRICTION_FAST + (FRICTION_CRAWL - FRICTION_FAST) / (1.0f + x2 * (1.0f + x2 * (0.5f + x2 / 6.0f))));
}

/*
 * How strong the drive motor is today: warm it turns 10 to 30 % slower for the same command (Q58). While the wheel rolls, its speed against what the
 * command would give tells it. The prior is a motor as the belt model has it, and what was learned stays until the robot is switched off.
 */
static void learn_drive(float motor, float friction)
{
    const float faster = motor - c.last_motor;
    c.last_motor = motor;
    c.calm_faster += 0.1f * (faster - c.calm_faster);
    c.calm_motor += 0.1f * (motor - c.calm_motor);
    c.calm_torque += 0.1f * (c.torque_now - c.calm_torque);
    const float dir = c.calm_motor > 0.0f ? 1.0f : -1.0f, given = dir * c.calm_torque - friction;
    /* 3.0.0 (CT-38): at a crawl, rolling evenly, the friction decides: what is given beyond what the speed takes is the friction itself */
    if (fabsf(c.calm_motor) >= RUB_FROM && fabsf(c.calm_motor) < RUB_TO && fabsf(c.calm_faster) < RUB_EVEN && motor * dir > 0.0f && !c.bumped && c.touch == 0u) {
        const float model = friction / FRICTION_SHARE, is = dir * c.calm_torque - fabsf(c.calm_motor) / (DRIVE_SPEED_PER_PWM * c.strength);
        learnt.rub = fminf(RUB_MOST, fmaxf(RUB_LEAST, learnt.rub + RUB_LEARNS * (is / (RUB_READS * model) - learnt.rub)));
    }
    if (fabsf(c.calm_motor) < DR_KNOWN || given < DR_GIVEN) { return; }
    c.seen_speed += dir * (c.calm_motor + DR_TAU * c.calm_faster);
    c.seen_given += DRIVE_SPEED_PER_PWM * given;
    if (c.seen_given > DR_MEMORY) { c.seen_speed *= DR_MEMORY / c.seen_given; c.seen_given = DR_MEMORY; }
    c.strength = fminf(DR_STRONGEST, fmaxf(DR_WEAKEST, (DR_PRIOR + c.seen_speed) / (DR_PRIOR + c.seen_given)));
}

/* 2.3.0: the speed the drive is to have when it is not 2.2.0's walk: a variant's, a wall's, a turn's. */
/* 2.9.3 (SF-6): a drive that lost its link stops as firmly as one that met a wall, and its plan stands half a second after it has come down, as the way
   home's does. Flight 5: the order ended 50 cm into a drive of 83, the plan slowed at DR_DOWN with the wheel 0.8 s behind it, and then hung just above
   nothing while the wheel crept on at 5 counts a tick for 8 s: no drive of its own was under way any more, so the plan never stood, the trim never
   learned why the wheel rolled, and nothing held the place. It came to rest at 103 cm, when the link was back. */
#ifndef LOST_DOWN
#define LOST_DOWN         20.0f       /* counts a tick per s */
#endif
#ifndef LOST_JERK
#define LOST_JERK         4.0f        /* times DR_JERK: how fast that braking comes on (a released stick: 2) */
#endif
static bool lost_stops;

/* 3.6.0 (F27, CT-54; algorithm/room.py, docs/ALGORITHM.md chapter 9): room to catch itself. A body that leans by q deg and tips at r deg/s is caught only by a wheel
   that gains dv = (w q + r)(1 + w tau) / c of speed: th'' = w2 th - c v', the part of the fall that grows is th + th'/w, a gain of speed dv takes dv c / w off it, and a
   motor that answers after tau has let it grow by 1 + w tau meanwhile. What the wheel can gain is what its motor has left: top speed less the speed it has. Flight 10 fell
   twice for it (and the simulated robot with flight 10's numbers the same way): at the end of an arc the plan's top speed went from 31 to 42 counts a tick, the plan sped
   up at 30 /s, the body tipped 4 to 5 deg forward for it at 0.42 m/s, the catch of that lean alone needed 0.64 m/s and the command stood at 6,000; a third of a second
   later the leg's hard brake began, which first runs the wheel further ahead. Set 7:
   - the top speed of a plan is the speed the wheel reaches at DRIVE_CMD_CATCH, by this robot's own motor as it learned it rolling (the battery is in that), less
     ROOM_DV, what the catch of ROOM_LEAN and ROOM_TIPS takes;
   - a plan gains speed only as fast as the lean that goes with it fits into what is left below that (a x (1 + w tau) / w counts a tick for a /s), so it comes up to
     its top speed without a corner; what the body leans beyond the plan's own lean comes off as well;
   - a brake begins only as hard as the wheel can run ahead for it below DRIVE_CMD_MAX, a body that still falls forward first: it gets harder as the wheel slows down;
   - the command itself may go beyond DRIVE_CMD_MAX, up to DRIVE_CMD_CATCH, only while the body falls the way the wheel is pushed (the owner, F27: "ONLY to catch a
     fall, never for a planned speed"): ROOM_OPENS PWM for each count a tick the catch needs. SF-5's clause for a command at its limit counts the limit of that tick. */
#define ROOM_W            6.6f        /* 1/s: how fast a fall grows (w2 = 44.5, flights 6 to 10) */
#define ROOM_PER_FALL     0.375f      /* counts a tick for each deg/s of w q + r: (1 + w tau) / c, tau = 0.146 s, c = 5.24 deg/s2 per count a tick per s */
/* (ROOM_RATE and ROOM_DOWN_LEAST: above, before ride_way) */
#define ROOM_LEAN         4.0f        /* deg and ... */
#define ROOM_TIPS         15.0f       /* ... deg/s: the fall that must always be caught (flight 10: 4 to 4.5 deg forward) */
#define ROOM_DV           ((ROOM_W * ROOM_LEAN + ROOM_TIPS) * ROOM_PER_FALL) /* 15.5 counts a tick, 0.21 m/s */
#define ROOM_OPENS        250.0f      /* PWM beyond DRIVE_CMD_MAX for each count a tick the catch needs beyond ROOM_FROM */
#define ROOM_FROM         2.0f        /* counts a tick */
#define ROOM_CALMS        0.1f        /* the share of a tick's need that is taken (the rate's noise is 5 deg/s) */
static struct { float need; int32_t limit; } catches = {0.0f, DRIVE_CMD_MAX};
int32_t control_drive_limit(void) { return catches.limit; }
#ifndef TOP_KEEPS9
#define TOP_KEEPS9        12.0f       /* counts a tick: what a limit run's plan under set 9 keeps below the top. The top is where the wheel ends, not where it gets to in time: out
                                         of a lean of 18 deg the command stood at 7,200 and the wheel was 5 below its top still when the body fell back (simulated with the flown
                                         top: keeping 0, 11 of 23 robots whole out of the deepest rung from 0.5 m/s and 13.7 deg leant in the middle; keeping 10 to 15, 19 to
                                         20 whole and 16 deg; keeping 20, less lean again. The brake itself keeps nothing there: with 8 kept, 44 of 48 whole for 40 from 0.25 m/s, and 13 deg for 15) */
#endif
/* 3.9.0, set 10 (the owner, F30: "the plan holds the command at 6,050 where a limit run allows 7,200, so it leant 12 degrees where 15 was told. Use the room").
   A circle's lean is its speed: in the arc of a limit run the plan keeps so much below the true top, not TOP_KEEPS9. */
#ifndef TOP_KEEPS_ARC
#define TOP_KEEPS_ARC     6.0f        /* counts a tick */
#endif
static __attribute__((noinline)) float room_top(void)
{
    /* 3.8.0, set 9: by the true top; a limit run keeps nothing back for a catch beside its own lean's way out ("falls are the purpose there"); the dial DIAL_KEEPS */
    if (set_nine()) { return top9(lean_cmd9()) - (limit_plans() ? (set_ten() && control_arcs() ? TOP_KEEPS_ARC : TOP_KEEPS9) : (ROOM_W * (dial[DIAL_KEEPS] != 0u ? (float)dial[DIAL_KEEPS] - 1.0f : ROOM_LEAN) + ROOM_TIPS) * ROOM_PER_FALL); }
    return DRIVE_SPEED_PER_PWM * c.strength * ((float)DRIVE_CMD_CATCH - ANS_FRICTION) - ROOM_DV;
}

#ifdef FW_PEEK /* only in the simulation (algorithm/room.py): what the plan was about in the last tick */
static float peek[12];
void control_peek(float *out);
void control_peek(float *out) { memcpy(out, peek, sizeof peek); }
#endif

#ifdef FW_SIM_DEBUG
float control_arcs_seen[8];
#endif
static float other_goal(const view_t *v, float goal, float *up)
{
    const uint8_t dv = variant.drive;
    if (dv != 0u && v->joy.drive_target != 0) {
        /* 3 keeps its speed until the heading strays (3.1.2: until 3.1.1 whatever the heading did) */
        const float may = dv == 3u ? fminf(1.0f, fmaxf(0.4f, 1.0f - (turn_strayed() - DR_STRAY) / (2.0f * DR_STRAYS))) : c.may;
        /* 3.1.2 (flight 8, run 5: a fall in a circle at 0.6 m/s with the command at its limit). In an arc the sprint has ARC_TOP, and an arc that goes round keeps the speed
           it began with: the plan gets no faster in it. And at any time a command that is near its limit for a while takes the plan down, so that the balance has the rest. */
#ifndef ANS_ARC_KEEPS
#define ANS_ARC_KEEPS 0
#endif
        if (!turn_arc_goes() || (set_rides() && !ANS_ARC_KEEPS && c.bold)) { c.arc_speed = 0.0f; } /* 3.3.0: it gets faster as it goes round: what a catch needs is kept free below */
        else if (c.arc_speed == 0.0f) { c.arc_speed = fmaxf(ARC_SLOWEST, fmaxf(fabsf(c.speed), fabsf(v->drive_calm))); }
        float top = fminf(drive_top() * (v->joy.turn != 0 ? CURVE_SHARE : 1.0f), !control_arcs() ? 1000.0f : set_eight() ? arc8 : c.arc_speed > 0.0f ? fminf(ARC_TOP, c.arc_speed) : ARC_TOP);
        /* 3.3.0: how fast it may plan is what the motor has less what a catch needs. A lean of q deg takes q / 0.74 counts a tick of wheel speed to catch, and
           the motor's lag costs more (algorithm/live/edge.py: 14 counts free catch 3 deg on the weakest of 12 robots, 7.9 on the fitted one). So the plan keeps
           ANS_RESERVE below the fastest this robot's motor can turn (learned as it rolls: c.strength) and below SF-5. */
        if (set_rides()) {
            const float cruise = dial[DIAL_PLAN_CMD] != 0u ? 100.0f * (float)dial[DIAL_PLAN_CMD] : (float)DRIVE_CMD_MAX; /* (3.8.0: the dial; set 9: by the true top) */
            const float fast = fminf((float)SF5_HIGH, set_nine() ? top9(cruise) : DRIVE_SPEED_PER_PWM * c.strength * (cruise - ANS_FRICTION));
            /* (3.8.0, set 9: not in the arc of a limit run. A circle's lean is its speed, v2 / (g r), and there the room below the true top bounds it in the next
               line. In every other run this reserve stays: without it a circle was planned at the room's edge, and the speed of a weak robot swung by 7 counts
               a tick at 1.6 Hz, and the circle's rate with it, simulated.) */
            if (!(set_nine() && limit_plans() && control_arcs() && c.bold && ride_knows())) { top = fminf(top, fmaxf(SPEED_TOP, fast - (!c.bold ? ANS_RESERVE_OLD : ride_knows() ? RIDE_RESERVE : ANS_RESERVE))); }
            if (set_eleven()) { /* 3.9.1 (CT-73): what these limits leave, for the ring's own speed */
                const float can = fminf(fmaxf(SPEED_TOP, fast - (!c.bold ? ANS_RESERVE_OLD : ride_knows() ? RIDE_RESERVE : ANS_RESERVE)), c.bold ? fmaxf(SPEED_TOP, room_top()) : 1000.0f);
                ring_can = ring_can == 0.0f ? can : ring_can + (can < ring_can ? RING_CAN_FALLS : RING_CAN_RISES) * DT * (can - ring_can);
            }
            if (set_seven() && c.bold) { top = fminf(top, fmaxf(SPEED_TOP, room_top())); } /* 3.6.0 (CT-54) */
            if (!(set_eight() && control_arcs())) { /* (3.7.0, set 8: not in an arc, where the speed is what spares the wheels) */
                top = fminf(top, fmaxf(ANS_DEEP_LEAST, top - (set_rides() ? RIDE_DEEP_SLOWS : ANS_DEEP_SLOWS) * fmaxf(0.0f, fabsf(v->common) - (set_rides() ? RIDE_DEEP : ANS_DEEP))));
            }
        }
        /* The wheel runs ahead of its plan when the body needs it, and SF-5 ends the run at 25 counts a tick for half a second: what the wheel
           has beyond GOVERN_FROM comes off the plan, twice over. */
        c.works += WORKS_EASES * DT * (fabsf(c.drive) - c.works);
        const float beyond = fmaxf(fmaxf(0.0f, fabsf(v->drive_calm) - (fminf(top, drive_top()) + (set_rides() ? ANS_AHEAD : 1.0f))), (c.works - WORKS_FROM) / WORKS_COUNT);
        goal = (v->joy.drive_target > 0 ? 1.0f : -1.0f) * fmaxf(DR_SLOW, DR_SLOW + (top - DR_SLOW) * may - GOVERN * beyond);
#ifdef FW_SIM_DEBUG
        control_arcs_seen[0] = top; control_arcs_seen[1] = may; control_arcs_seen[2] = beyond; control_arcs_seen[3] = arc8; control_arcs_seen[4] = arc_pays; control_arcs_seen[5] = room_top(); control_arcs_seen[6] = goal;
#endif
        /* 3.9.0, set 10 ("or creeps"): the drive of its own that puts it on its mark, from further off than SILK_STAYS, is a creep: 7 cm/s for 6 cm, 19 cm/s at most.
           (Driven as the order was, under the sprint's law, it leant 7 to 9 deg for 6 cm: the push again, simulated.) */
        if (set_ten() && go.on && go.puts != 0u) { goal = clampf(goal, fminf(SILK_CREEP_MOST, fmaxf(SILK_CREEP, SILK_CREEPS * go.far))); }
        *up = DRIVE_UP[dv];
        if (turn_readies()) { goal = 0.0f; } /* the reaction wheels are let down first */
    }
    /* (Only with the stick held: released, the plan stops anyway, and this rule set and cleared itself in every tick of the roll-out, a note each.) */
    if (dv != 0u && !c.bumped && v->joy.drive_target != 0 && turn_spent() && fabsf(c.speed) > BUMP_FROM) { /* its wheels are spent: it stops here, on its line */
        c.bumped = true;
        c.spent = true;
        c.retreat = 0.0f;
        c.note = NOTE_SPENT;
        c.note_a = 10.0f * c.speed;
    }
    if (c.bumped) { /* back from the wall, then nothing until the stick is released */
        if (c.retreat > 0.0f) { c.retreat -= fmaxf(0.0f, -c.wall * c.wheel); }
        c.retreat_ticks = c.retreat > 0.0f ? (uint16_t)(c.retreat_ticks + 1u) : 0u;
        if (c.retreat_ticks > RETREAT_MOST) { c.retreat = 0.0f; c.retreat_ticks = 0u; } /* it does not get away: this is where it stands */
        if (c.retreat <= 0.0f && c.retreat > -1.0f && c.speed == 0.0f) { c.retreat = -2.0f; c.note = NOTE_BACK; }
        if (c.retreat <= 0.0f && v->joy.drive_target == 0) {
            if (c.retreat > -1.0f) { c.note = NOTE_BACK; } /* the stick was let go first: told all the same */
            c.bumped = false;
        }
        *up = RETREAT_UP;
        return c.retreat > 0.0f ? -c.wall * RETREAT_SPEED : 0.0f;
    }
    if (v->joy.drive_target == 0) { /* a turn that rolls (control_turn.c, variant 2), and goes back to where it stood */
        const float rolls = turn_rolls();
        if (rolls != 0.0f) {
            c.rock_on = true;
            *up = ROCK_UP;
            goal = rolls;
        } else if (c.rock_on) {
            if (fabsf(c.rocked) < ROCK_HOME) { c.rock_on = false; c.rocked = 0.0f; }
            else { goal = c.rocked > 0.0f ? -ROCK_BACK : ROCK_BACK; }
        }
        if (c.rock_on) { c.rocked += c.wheel; }
    } else {
        c.rock_on = false;
        c.rocked = 0.0f;
    }
    return goal;
}

#ifndef ANS_WALL_STANDS
#define ANS_WALL_STANDS   1.5f        /* counts a tick */
#endif
#ifndef ANS_WALL_TICKS
#define ANS_WALL_TICKS    30          /* 0.15 s */
#endif
/* 2.3.0: is this a wall? (drive variants 1 and on) */
static void feel_wall(const view_t *v, float friction, float lean)
{
    /* 2.5.0: what the wheel and gravity do not explain of the pitch rate's change, over TOUCH_SPAN ticks (rates as the mean of 2 ticks, speeds of 3) */
    c.jolt_rate[c.jolt_at & 7u] = v->att->pitch_rate;
    c.jolt_wheel[c.jolt_at & 7u] = v->drive;
    c.jolt_at++;
#define JOLT_AGO(what, n) (what)[(uint8_t)(c.jolt_at - 1u - (n)) & 7u]
    const float rate_now = 0.5f * (JOLT_AGO(c.jolt_rate, 0) + JOLT_AGO(c.jolt_rate, 1)), rate_then = 0.5f * (JOLT_AGO(c.jolt_rate, TOUCH_SPAN) + JOLT_AGO(c.jolt_rate, TOUCH_SPAN + 1));
    const float wheel_now = (JOLT_AGO(c.jolt_wheel, 0) + JOLT_AGO(c.jolt_wheel, 1) + JOLT_AGO(c.jolt_wheel, 2)) / 3.0f;
    const float wheel_then = (JOLT_AGO(c.jolt_wheel, TOUCH_SPAN) + JOLT_AGO(c.jolt_wheel, TOUCH_SPAN + 1) + JOLT_AGO(c.jolt_wheel, TOUCH_SPAN + 2)) / 3.0f;
#undef JOLT_AGO
    const float jolt = rate_now - rate_then - PITCH_REACTION * (wheel_now - wheel_then) - PITCH_FALL * lean * (float)TOUCH_SPAN * DT;
    if (c.touch > 0u) { c.touch--; }
    if (set_eight()) {
        const int8_t pulls = c.drive > 0.0f ? 1 : c.drive < 0.0f ? -1 : c.pulls;
        if (pulls != c.pulls) { c.pulls = pulls; c.tips = JOLT_WAITS; } else if (c.tips > 0u) { c.tips--; }
    }
    /* No wall is felt in a step back to its place (5 cm/s; what holds it there ends the step after 6 s). With a sensor 10 ms late the pitch is restless,
       a jolt was taken for a touch in such a step, and the gentle answer to a wall that was not there let the robot fall (delay_proof.py: 1 of 99). */
    if (c.bumped || fabsf(c.speed) < BUMP_FROM || c.stepping) { c.bump_n = c.slow_n = 0; c.jolt_n = 0; c.behind = c.peak = 0.0f; c.side_on = false; c.side_n = 0; return; }
    const float way = c.speed > 0.0f ? 1.0f : -1.0f, lacks = way * (c.speed - v->drive_calm);
    /* 2.7.0: a touch from the side. A wall met at a slant stops no wheel and jolts little; it turns the body, and holds it turned against the
       steering. (Flight 3: the heading's rate jumps by 20 to 58 deg/s within 40 ms in free drives too, so a jolt of the heading says nothing; but
       the steering keeps a free drive within 2 deg, and the one drive that was 17 deg off was at a wall.) Once the heading was where the steering
       wants it in this drive, and is then SIDE_OFF from it for a quarter of a second: it lets go as at a wall, rolls back the way it came, and
       where it faces then is its course: it stops steering into what holds it. */
    const float strayed = turn_strayed();
    if (strayed < SIDE_ON && fabsf(v->drive_calm) > BUMP_FROM) { c.side_on = true; }
    c.side_n = c.side_on && strayed > SIDE_OFF && turn_curve_rate() == 0.0f && variant.drive != 0u && !turn_spent()
               && 0.5f * (fabsf(v->common) + fabsf(v->opposed)) < SIDE_ROOM ? (uint8_t)(c.side_n + 1u) : 0u;
    if (c.side_n >= SIDE_TICKS) {
        c.bumped = true;
        c.spent = false;
        c.wall = way;
        wall_felt(way);
        c.retreat = RETREAT_COUNTS;
        c.hard = false;
        c.speed = c.wheel;
        c.plan_acc = c.position = 0.0f;
        c.lead = c.lead_rate = 0.0f;
        c.moment = BB_KIND_BUMP;
        c.note = NOTE_HELD;
        c.note_a = 0.0f;
        c.note_b = 10.0f * strayed;
        c.bump_n = c.slow_n = 0;
        c.jolt_n = 0;
        c.behind = c.peak = 0.0f;
        c.side_on = false;
        c.side_n = 0;
        turn_course_by(wrapped(v->att->heading_deg - turn_course())); /* its course is where it faces ... */
        h.px = h.x;                                                   /* ... and its line goes through where it is */
        h.py = h.y;
        return;
    }
    /* ... also while it rolls out with the stick released (simulated: a wall met then was not felt, and SF-21 ended the run) */
    /* 3.7.0 (CT-58, set 8): not just after the motor's pull changed its side. A plan that leans 10 deg in half a second throws the motor through the belt's play; its
       speed jumps by 10 counts with no pull on the body, and that is 50 deg/s which wheel and gravity "do not explain". On the model before, short drives: "a wall"
       28 times in 32 runs with no wall there, and the answer to a wall (little push towards it) let 12 fall. A wall is met with the motor pulling as before. */
    c.jolt_n = fabsf(jolt) > TOUCH_JOLT && way * v->drive_calm > TOUCH_ROLLS && c.tips == 0u ? (uint8_t)(c.jolt_n + 1u) : 0u;
    if (c.jolt_n >= TOUCH_TICKS) { /* a touch: the plan lets go at once, and the law answers at once */
        c.bumped = true;
        c.spent = false;
        c.wall = way;
        wall_felt(way);
        c.retreat = RETREAT_COUNTS;
        c.hard = true;
        c.speed = c.plan_acc = c.position = 0.0f;
        c.lead = c.lead_rate = 0.0f;
        c.touch = TOUCH_FIRM;
        c.moment = BB_KIND_BUMP;
        c.note = NOTE_BUMP;
        c.note_a = jolt;
        c.note_b = c.behind;
        c.bump_n = c.slow_n = 0;
        c.jolt_n = 0;
        c.behind = c.peak = 0.0f;
        return;
    }
    if (variant.drive == 0u || v->joy.drive_target == 0) { c.bump_n = c.slow_n = 0; c.behind = c.peak = 0.0f; return; } /* the walk and a roll-out feel the touch alone */
    /* 2.7.0: and so does a plan that slows down by itself, at the end of a drive by distance or of the way home. Its wheel slows too, sometimes ahead of
       it (simulated: a wheel that had run ahead of its plan stood still 0.6 s before the plan did, 4 cm behind it; that was taken for a wall, and the
       gentle answer to a wall that was not there let the robot fall, 1 run of 12). */
    if (drive_by_distance() && way * c.plan_acc < -BUMP_BRAKES) { c.bump_n = c.slow_n = 0; c.behind = c.peak = 0.0f; return; }
    c.behind += way * (c.speed - c.wheel) - c.behind * DT / BUMP_FORGETS;
    c.peak = fmaxf(c.peak, way * v->drive_calm);
    /* The wheel slowing: well behind its plan, and it has lost a good part of the speed it had in this drive and of what it is to have. */
    /* A wheel that has not got going yet is no wall: a tyre that sticks at the start is as far behind (F7: 2 of 3 simulated robots, in a stride's first 1.5 s). */
    const bool slowing = c.behind > (c.peak >= BUMP_ROLLED ? BUMP_BEHIND : BUMP_STUCK) && way * v->drive_calm < BUMP_LOST * fminf(fmaxf(c.peak, BUMP_ROLLED), fabsf(c.speed));
    c.slow_n = slowing && !control_arcs() ? c.slow_n + 1 : 0; /* 3.1.0: not in an arc, where the wheel's speed swings with the lean: there a wall is felt by its jolt and by the motor's effort */
    const float effort = way * c.calm_torque - friction - fabsf(v->drive_calm) / DRIVE_SPEED_PER_PWM;
    const bool slow = lacks > fmaxf(BUMP_SLOWEST, BUMP_SLOW * fabsf(c.speed)) && way * c.calm_faster < BUMP_GAINS;
    /* 3.3.0: a hard start rolls the wheel back a little first and a reversal has it rolling the other way for half a second: behind the plan, with the motor
       working, and no wall. At a wall the wheel stands. (F24: with 2.7.0's rule alone 20 of 100 simulated robots fell, each at a wall that was not there.) */
    if (set_rides() && !(way * v->drive_calm > -ANS_WALL_STANDS && way * v->drive_calm < fmaxf(ANS_WALL_STANDS, 0.25f * fabsf(c.speed)))) { c.bump_n = c.slow_n = 0; return; }
    /* 3.6.0 (CT-56, set 7): the jolt counts only while the motor works towards what holds the wheel. A brisk start and a catch throw the body into the
       drive; it swings back, the wheel stands at the swing's turn and the body tips at 30 deg/s, with the motor pulling the other way: that was "a wall",
       and the gentle answer let it fall (flight 11's long runs, simulated: 3 falls in 192, all three this). Into real walls, 192 runs: felt as before. */
    const bool felt = slow && (effort > BUMP_EFFORT || (fabsf(v->att->pitch_rate) > BUMP_JOLT && !(set_seven() && effort < 0.0f))); /* a kerb tips the body the way it rolls, a wall at its front the other way */
    c.bump_n = felt ? c.bump_n + 1 : 0;
    if (c.bump_n < (set_rides() ? ANS_WALL_TICKS : BUMP_TICKS) && c.slow_n < (set_rides() ? ANS_WALL_TICKS : BUMP_SLOW_TICKS)) { return; }
    c.bumped = true;
    c.spent = false;
    c.wall = way;
    wall_felt(way);
    c.retreat = RETREAT_COUNTS;
    c.hard = c.bump_n >= BUMP_TICKS || way * v->drive_calm < TOUCH_ROLLS; /* the motor's effort or a jolt told it, or the wheel stands: something holds it */
    c.speed = c.plan_acc = c.position = 0.0f; /* the plan lets go (until 2.4.0 it went on from the wheel's speed: towards the wall) */
    if (!c.hard) { c.speed = c.wheel; }       /* ... but from the wheel's speed where nothing was felt but a wheel behind its plan: a rise in the floor, a carpet */
    c.lead = c.lead_rate = 0.0f;
    c.touch = TOUCH_FIRM;
    c.bump_n = 0;
    c.moment = BB_KIND_BUMP;
    c.note = NOTE_BUMP;
    c.note_a = 10.0f * lacks;
    c.note_b = c.behind;
    c.behind = c.peak = 0.0f;
    c.slow_n = 0;
}

#ifdef FW_SIM_DEBUG
float control_debug[20];
float control_ride[14];
float control_law[16];
#endif
#ifndef PLAN_AHEAD
#define PLAN_AHEAD        0.3f        /* share of its own speed a plan may be ahead of the wheel and still get faster (a wall is felt from 0.4: BUMP_SLOW) ... */
#endif
#ifndef PLAN_AHEAD_LEAST
#define PLAN_AHEAD_LEAST  6.0f        /* ... and at least so many counts a tick: a wheel that sticks as it sets out is that far behind. (3.0 was built first: a wheel the
                                         floor holds glides at 1 count a tick under 500 PWM, the plan stood 3 ahead of it and the push never grew: drives crept for 3 to
                                         5 s, six laps took 275 s for 249, and 23 drives in 100 waited over a second for 15; 512 simulated runs each) */
#endif
#ifndef PLAN_WAITS
#define PLAN_WAITS        0.5f        /* a tick: so fast the plan's gain of speed fades while it waits */
#endif
#ifndef PITCH_FIRMER
#define PITCH_FIRMER      1.0f
#endif
#ifndef PITCH_FIRMER_RATE
#define PITCH_FIRMER_RATE PITCH_FIRMER
#endif
#ifndef SPEED_FIRMER
#define SPEED_FIRMER      1.2f
#endif
#ifndef PLACE_FIRM
#define PLACE_FIRM        5.0f
#endif
#ifndef PLACE_NEAR
#define PLACE_NEAR        30.0f       /* counts (2 mm): so near its place the hold is the gentle one, and firm only beyond: a firm hold on the very place hunts to and fro across it.
                                         Quarter turns clean with it: 92 in 100 for 81 (simulated, the floor holding the wheel) */
#endif
#ifndef SLACK_TAUT
#define SLACK_TAUT        2.0f        /* counts: with less slack than this the belt is taut, and the law holds its place and its speed more firmly (3.0.0). With
                                         more it is the law of 2.9.4: a firm hand on a slack belt is what shook (flights 4 and 5) */
#endif
/* ---- 3.1.0 (F20): what holds the standing wheel is a set, and the set can be chosen in flight (command 67; the lab, control_lab.c) ----
   Flight 7: 3.0.0 stood jaggedly front to back, 59 of 1,138 seconds (flight 6, 2.9.4: 2 of 1,547). Its fast data shows one cycle, 3 to 4 times a
   second, in every such second: the wheel stands 2 mm off its place, the firm hold (PLACE_FIRM, beyond PLACE_NEAR) asks for more until a kick of 1000
   to 1500 PWM breaks it away, it hops 4 to 5 mm at 3 to 5 counts a tick, the body tips half a degree, and it stands 2 mm off on the other side:
   a firm hold against a wheel that sticks, hopping across the window the gentle hold was left. Inside a turn the same hold has one side to push
   against (what the sweep does to the wheel) and does not hop: 46 of 47 quarter turns were clean.
   So set 0, which the firmware begins with: 2.9.4's quiet stand, and 3.0.0's firm hold only while a turn is under way. The other sets are the
   suspects one by one, for the lab to try on the robot itself; set 3 is 3.0.0 as flown. A change of set, and a turn's begin and end, come on
   over HOLD_EASES.
   3.1.1 (F21, the owner's order: "the lab gets the simple laws"): two more ways to push at a wheel that sticks, for sets 1, 5 and 6. **The hum**: HUM_PWM
   one way and the other, tick by tick, beside the drive's command while the wheel is slower than HUM_BELOW, and no limit there on the command's change
   a tick: the wheel never comes to rest in its friction. **The simple law**: the law's own push, with rolling friction and the motor's strength as ever,
   and as much again up to SIMPLE_MORE; no kick, no push that grows, no take-up of the belt. The chief of staff's test on 3.1.0 (tight belt, 20 robots):
   jagged standing seconds 43 % as it was, 34 with the hum, 18 simple, 19 with both; quarter turns clean 76, 80, 76, 70 %. In drives the simple law
   halted on the way in 62 of 100 (30): so both hold only while the plan's speed is nothing, on a taut belt, out of the hand and away from a wall.
   3.1.2 (F22, flight 8: "smooth as flight 6"): the firm hold was on from a turn's order to its end, and it hopped wherever the body did not sweep: jagged
   standing seconds 18 of 30 while the wheels wound up and 23 of 40 while they were let down, 8 of 43 in the sweep. So `turn` 0 is firm only in the sweep
   itself; set 3 stays as flight 7 flew it (1: from the order to the end). The lab on the robot chose set 1: it is the firmware's own after switch-on. */
/* 3.6.0 (F27, for room in flash): what was the same in every row since 3.2.0 is no longer in the table: the standing hold's share of gain 8 beyond PLACE_NEAR counts
   (HOLD_PLACE), of gain 7 (HOLD_SPEED), the most a kick may be, of gain 9 (HOLD_KICK), a push at a standing wheel that does not grow, and the firm hold only while the
   body sweeps. The same numbers, tick for tick (algorithm/live/same.py). */
#define HOLD_PLACE        1.0f
#define HOLD_SPEED        1.0f
#define HOLD_KICK         1.6f
/* 3.7.0 (F28): the table of the sets' flags is gone with the sets 2, 3, 4 and 6 (control_parts.h: set_rides, set_seven, set_eight). What the flags were:
   hum (set 1 alone: 3.1.1, see above);
   answers (3.3.0, F24, the owner: "the robot must never ignore a command because it is busy balancing"): every order is taken in its tick and the newest wins; no wait,
       no leash, no let-down before a move; what limits it is what the motors have left (algorithm/live/edge.py; ANS_RESERVE, ANS_DEEP, ANS_ARC_STANDS, ANS_ROUND);
   alg (3.2.0): the algorithm (control_alg.c) balances, front to back and sideways; the old law beside it, for the hand, a wall and a catch;
   rides (3.4.0, F25, the owner: "brake and lean"): every drive brakes by leaning back as far as a robot that rolls one way and leans the other can be caught from
       (RIDE_DOWN), ends by its stopping distance, and speeds up hard for longer (RIDE_BRISK): these three are one now, sets 5 and up;
   laws (3.5.0, F26, the owner: "turning under the law"): an arc is planned from the model and steered by one feedback of sideways and round together, on what the motors
       can reach (control_alg.c: alg_side; control_turn.c: plan_step); below ALG_HAND_OVER, and on the spot, turns keep the rules of set 5;
   seven (3.6.0, F27): the planned speed keeps the room the wheel needs to catch the body (CT-54); the direction is kept by the line against the sensor's temperature and
       through the hands (CT-53, attitude.c); every arc is under the law (CT-55): these two are one now, sets 7 and up. */
uint8_t hold_now;
#ifndef ALG_LEAN_MOST
#define ALG_LEAN_MOST     6.0f        /* deg from where the algorithm finds the balance point, front to back or sideways: beyond, the old law has the robot back ... */
#endif
#ifndef QUIET_LONG
#define QUIET_LONG        100u        /* ticks since anything moved it: 0.5 s */
#endif
#ifndef PROVES
#define PROVES            300u        /* 3.3.0: ticks the algorithm stands under the closer guard of set 2 before it has this robot under the wider one: 1.5 s */
#endif
#ifndef ANS_TRIPS
#define ANS_TRIPS         3u          /* 3.3.0: ... and this often for the set that always answers: what it goes by (swinging to and fro) no shove and no start does. From the first time on it sets out as gently as the old law bears */
#endif
#define ALG_BACK          200u        /* ... for a second */
#ifndef ALG_SHAKE_MOST
#define ALG_SHAKE_MOST    12.0f       /* deg/s: the size of the body's rate, front to back or sideways, over a quarter of a second: beyond, the same (it stands at 3 to 6, sprints at 10 to 15) */
#endif
#ifndef ALG_SWAY_MOST
#define ALG_SWAY_MOST     7.0f        /* deg/s: ... and sideways, while no curve asks for a lean. (Flown, flights 6 to 8: it sways at 0.4, 9 times in 10 below 1.3. On the model before,
                                         3 of 400 robots swung up sideways under the algorithm within a second and a half, and a limit of 12 saw it when the wheels were at their stop.) */
#endif
#ifndef ALG_SWAY_ARC
#define ALG_SWAY_ARC      14.0f       /* ... and while one does, and for a second after: leaning in and standing up again is a rate too (flown: 9 times in 10 below 5.2; simulated up to 11) */
#endif
#define ALG_LEANS         200u        /* ticks: that second */
#ifndef ALG_TRIPS
#define ALG_TRIPS         3u          /* so often in one run, and the old law keeps the robot until the run ends */
#endif
/* 3.3.0: the guard of the set that always answers (alg_swings): deg/s, to and fro */
#ifndef ALG_SWING_MOST
#define ALG_SWING_MOST    15.0f
#endif
#ifndef ALG_SWING_SIDE
#define ALG_SWING_SIDE    8.0f
#endif
#ifndef SWINGS
#define SWINGS            5u          /* two and a half times to and fro */
#endif
/* 3.7.0 (F28), set 8: its guard (control_alg.c, alg_strays): deg/s of rate off the plan, to and fro without getting smaller, so many half swings in a row */
#ifndef STRAY_MOST
#define STRAY_MOST        20.0f
#endif
#ifndef STRAY_SIDE
#define STRAY_SIDE        12.0f
#endif
/* (F28, part B: twelve half swings, two seconds and more of a swing that does not die away. With six the old law took the robot back 58 times in 128 simulated runs of
   flight 12, nearly always in an arc at speed, and without the guard at all those runs ended no worse: 122 whole with six, 123 with none, 123 with twelve and 6
   take-backs; on robots 35 % off 90, 93 and 92. The old law is the last resort, not a second opinion in every curve.) */
#ifndef STRAYS
#define STRAYS            12u
#endif
/* 3.3.0: how the set that always answers sets out (F24-LOG): the plan's change of speed below ANS_BRISK, and how fast it comes on. */
#ifndef ANS_UP
#define ANS_UP            45.0f       /* counts a tick per s */
#endif
#ifndef ANS_UP_OLD
#define ANS_UP_OLD        20.0f
#endif
#ifndef ANS_JERK_OLD
#define ANS_JERK_OLD      60.0f
#endif
#ifndef ANS_BRISK
#define ANS_BRISK         12.0f       /* counts a tick */
#endif
#ifndef ANS_JERK
#define ANS_JERK          200.0f      /* counts a tick per s2 */
#endif
#ifndef ANS_NEAR
#define ANS_NEAR          4.0f        /* 1/s */
#endif
#ifndef LAW_ARC_TOP
#define LAW_ARC_TOP       36.0f       /* counts a tick, 0.48 m/s: the most in an arc under set 6 (ARC_TOP: 31). A degree of heading is cheaper the faster the wheel rolls (chapter 6: 0.56 units of A + B
                                         at 0.41 m/s, 0.47 at 0.48), and the plan keeps the lean within its bound by itself */
#endif
#ifndef LAW_ROLLS
#define LAW_ROLLS         12.0f       /* counts a tick (0.16 m/s): from here on the observer round takes the rolling tyre for the model's */
#endif
#define HUM_PWM           400.0f
#define HUM_BELOW         3.0f        /* counts a tick of the motor */
#define HOLD_EASES        10.0f       /* a second: so fast the hold on the place changes (5 to 1 in 0.4 s) */
#ifndef HOLD_FIRST
#define HOLD_FIRST        11u         /* (3.9.1, F32: set 11, the owner: "New behaviour is set 11; set 10 stays tick for tick"; `67 01 0A` is 3.9.0's robot again without a write. 3.9.0, F30: set 10, the owner: "Set 9 stays tick for tick as the way back ... New behaviour is set 10"; `67 01 09` is 3.8.0's robot again without a write. 3.8.0, F29: set 9, the owner: "New behaviour is set 9"; `67 01 08` is 3.7.0's robot again without a write.) The set after switch-on, and until the lab or the app chooses another (3.4.0, the owner: "a set of its own, on after switch-on"; until 3.3.0: 1).
                                         3.5.0 (F26; the owner: "set 6 is on after switch-on only if it beats set 5; otherwise ship it as a choice and say so"): it stays 5. Simulated, set 6
                                         beats it in the arcs, the slalom and the curves, and falls more often in the fast eight on one of the two judges (5 of 48 for 1).
                                         3.6.0 (F27; the owner: "set 7 is on after switch-on if it beats set 5 by the numbers"): it is 7. Simulated with flight 10's numbers, 48 robots
                                         each (algorithm/live/turns.py): arcs within 4 deg 94 in 100 for 90 in the slalom, 93 for 66 with a push, 94 for 85 to 87 in the curves; falls
                                         in the slalom 0 for 2 and 0 for 7; circles and the eight are set 5's own (the rules), 36 to 41 in 100 for 43 to 45 */
#endif
static struct { float place, near, speed; bool told, up; float hum; } grip; /* (up, hum: the hum's side, and what it adds in this tick) */

static void hold_init(void)
{
    memset(&grip, 0, sizeof grip);
    hold_now = HOLD_FIRST;
#ifdef ALG_TWO_LAWS
    alg_law(0u);
#endif
    grip.place = grip.speed = 1.0f;
    grip.near = PLACE_NEAR;
}

uint8_t control_hold(void) { return hold_now; }
bool control_answers(void) { return set_rides(); }
bool control_rides(void) { return set_rides(); }
bool control_laws(void) { return set_seven(); }
bool control_seven(void) { return set_seven(); }
bool control_alg_failed(void) { const bool it = c.alg_failed; c.alg_failed = false; return it; } /* once: the old law had to take the robot back from the algorithm */
bool control_lab_on(void) { return lab_on(); }
bool control_limit_run(uint8_t what, uint8_t value) /* command 69 KK VV; told once (note 30) */
{
    if (what == 0u) {
        if (value != 0u) { return false; }
        limit_run_fades();
    } else if (!set_eight() || go.on || h.stage != HOME_NOT) { /* (the gate: not in a drive by distance and not on the way home; a limit is told standing) */
        return false;
    } else if (what == 1u && value >= LIMIT_PITCH_LEAST && value <= LIMIT_PITCH_MOST) {
        limit_run.pitch = value;
        lean_plan = (float)value;
    } else if (what == 2u && value >= LIMIT_ROLL_LEAST && value <= LIMIT_ROLL_MOST) {
        limit_run.roll = value;
    } else if (what == 3u && value >= LIMIT_TIP_LEAST && value <= LIMIT_TIP_MOST && limit_run.tip_ticks == 0u) {
        limit_run.tip_side = limit_run.tip_side > 0.0f ? -1.0f : 1.0f;
        limit_run.tip = limit_run.tip_side * 0.1f * (float)value;
        limit_run.tip_ticks = LIMIT_TIP_TICKS;
    } else {
        return false;
    }
    if (what != 0u) { limit_run.on = true; limit_run.fades = 0u; limit_run.calm = 0u; plan_cmd = (float)DRIVE_CMD_CATCH; }
    c.note = NOTE_LIMIT; c.note_a = (float)what; c.note_b = what == 3u ? 10.0f * limit_run.tip : (float)value;
    return true;
}
void control_pwm_told(uint8_t khz, bool changed) /* command 6B: told (note 32). Driven at another rate, what the law found of its motor's strength counts a quarter: it is learnt again */
{
    if (changed) {
        c.seen_speed *= 0.25f;
        c.seen_given *= 0.25f;
    }
    c.note = NOTE_PWM; c.note_a = (float)khz; c.note_b = changed ? 1.0f : 0.0f;
}
#ifndef RIDE_FORGIVES
#define RIDE_FORGIVES     12000u      /* ticks: a minute */
#endif
static uint8_t alg_trips_most(void) { return set_rides() ? ANS_TRIPS : ALG_TRIPS; }
/* 3.3.0: a robot that swings under the algorithm while it stands, long after its last move, is not the robot the algorithm was computed for: the old law keeps it at once.
   One that swung in a hard start or a hard stop is given back to it (F24: the quick drive did that in every second drive, the model before F23 while it stood). */
static bool proves8; /* set 8 stands under the closer guard in this tick */
/* 3.8.0 (F29), set 9. The owner: "THE GENTLE MINUTE goes: a strike is forgiven after a few seconds, a start's first 2 seconds count for nothing." FLOWN, flight 12: all
   five strikes came within 2.4 s of a start, out of the hands, where a robot stands "long" from its first half second on and a strike counts three: the old law then
   had it for a minute, and every drive in that minute was gentle (0 of 8 legs reached 0.5 m/s, 32 of 40 otherwise; 73 % of flight 11's time). Under set 9:
   - for FRESH ticks after the hands let go a strike gives the robot to the old law for ALG_BACK, as ever, and counts nothing;
   - a strike in the proof of long standing (PROVES) may be the sign of a robot the algorithm does not hold: the proof begins anew, and no drive is bold until it
     is whole, 1.5 s of long standing under the algorithm without a strike: 4.5 s after the hands let go at the latest for a robot that swung out of them
     (simulated: the one robot in 48 that rocks under the algorithm, which set 8 finds in the start's first 1.5 s and keeps gentle for good, sprinted under a
     set 9 without this and fell); later than FRESH such a strike counts three as ever;
   - what a strike counted is forgiven, all of it, FORGIVES_S seconds after the last one (the dial DIAL_FORGIVES; under set 8 that dial is the minute);
   - a robot the algorithm does not hold is still kept from it: from the fourth strike that counted (STRIKES_FEW; one is taken off for each minute without a strike)
     forgiving takes the minute again. */
#define FRESH             400u        /* ticks: 2 s */
#define FORGIVES_S        4u          /* s */
#define STRIKES_FEW       3u
static bool fresh9(void) { return set_nine() && c.free_ticks < FRESH; }
static uint16_t forgives(void) { return dial[DIAL_FORGIVES] != 0u ? (uint16_t)(200u * dial[DIAL_FORGIVES]) : set_nine() && c.strikes <= STRIKES_FEW ? 200u * FORGIVES_S : RIDE_FORGIVES; }
static uint8_t trip_counts(void) { return fresh9() ? 0u : set_rides() && c.quiet_ticks >= QUIET_LONG && (!set_eight() || c.proven < PROVES) ? ANS_TRIPS : 1u; } /* (3.7.0, set 8: only while it proves itself) */
/* the guard struck: the old law has the robot for ALG_BACK (both strike sites; 3.8.0: one function, for room) */
static __attribute__((noinline)) void alg_struck(bool proving)
{
    const uint8_t counts = trip_counts();
    c.alg_bad = ALG_BACK; c.alg_failed = true; c.alg_trips = (uint8_t)(c.alg_trips + counts);
    if (counts != 0u && c.strikes < 250u) { c.strikes++; }
    if (set_nine() && proving) { c.proven = 0u; c.doubted = true; }
    c.note = NOTE_ALG; c.note_a = 10.0f * (set_eight() && !proving ? alg_stray(0) : alg_shake(0)); c.note_b = 10.0f * (set_eight() && !proving ? alg_stray(1) : alg_shake(1));
}
bool control_alg_locked(void) { return c.alg_trips >= alg_trips_most(); } /* ... so often in this run that it keeps it */

bool control_hold_choose(uint8_t set)
{
    if (set >= HOLD_SETS || ((HOLD_ARE >> set) & 1u) == 0u) { return false; }
    if (set < 11u && attitude_knocked()) { return false; } /* 3.9.1 (CT-71): a knock stands: it stays under the set whose fence knows of it (a knock is only counted under set 11) */
    grip.told = grip.told || set != hold_now;
    hold_now = set;
    if (!set_eight()) { limit_run_ends(); } /* (the gate: a limit run is set 8's; a set is chosen standing, so it ends at once) */
#ifdef ALG_TWO_LAWS
    alg_law(0u);
#endif
    return true;
}

/* 3.4.0, set 5: the lean that goes with an acceleration is this robot's own. The law's model says lean = -c / w2 x acceleration (ALG_LEAN_PER_ACC), and a plan that
   leans a robot by that gets the acceleration of the robot the model is of. One whose body answers the wheel 19 % less and tips 13 % faster gains speed 1.4 times as fast
   for that lean: its wheel was at 39 counts a tick where its plan was at 18, the plan and the wheel fought, and it fell (simulated: 2 robots of 48, in every run). The
   pitch's own equation says how to measure it: over a change of speed from one quiet lean to the next, the sum of the lean is -c / w2 times what the wheel gained,
   whatever the motor did. So each change of speed of RIDE_LEARN_FROM or more gives one reading, RIDE_LEARNS of it is taken, and the reference leans by that share, within
   ALG_TUNE_LEAST to ALG_TUNE_MOST per cent of the computed lean (the bound the owner gave the robot's own numbers, F23). RAM only; kept until power-off. */
static void ride_learns(const view_t *v, float lean)
{
    const bool changes = fabsf(c.plan_acc) > RIDE_LEARN_ACC;
    if (!set_rides() || !c.bold || !c.alg_pitch || c.bumped || control_arcs() || ride_arced) { ride.on = false; return; }
    if (!ride.on) {
        if (changes && fabsf(v->att->pitch_rate) < RIDE_LEARN_QUIET) { ride.on = true; ride.sum = 0.0f; ride.from = v->drive_calm; ride.ticks = 0u; ride.calm = 0u; }
        return;
    }
    ride.sum += lean * DT;
    ride.calm = !changes && fabsf(v->att->pitch_rate) < RIDE_LEARN_QUIET ? (uint8_t)(ride.calm + 1u) : 0u;
    if (++ride.ticks > RIDE_LEARN_MOST) { ride.on = false; return; }
    if (ride.calm >= RIDE_LEARN_CALM) {
        const float gained = v->drive_calm - ride.from;
        ride.on = false;
        if (fabsf(gained) >= RIDE_LEARN_FROM) {
            const float is = ride.sum / (gained * alg_lean_per_acc());
            ride.leans = alg_within(ride.leans + RIDE_LEARNS * (fminf(1.5f, fmaxf(0.5f, is)) - ride.leans));
            ride.read = (uint8_t)(ride.read < 250u ? ride.read + 1u : ride.read);
            c.note = NOTE_LEANS; c.note_a = 100.0f * ride.leans; c.note_b = 100.0f * is;
        }
    }
}

static void balance_front_to_back(const control_in_t *in, const view_t *v, control_out_t *out)
{
    const float limit = (float)DRIVE_CMD_MAX * 0.001f * (float)in->sup->authority_permille;
    const bool moving = c.speed != 0.0f;
    const bool firm_turn = turn_sweeps(); /* (3.6.0: every set that is left has this, see HOLD_PLACE) */
    const float told = 0.1f * (float)v->belt[BELT_SLACK], step = (float)v->belt[BELT_STEP];
    if (!learnt.known || told != learnt.told) { learnt.told = learnt.slack = told; learnt.known = true; } /* 3.0.0: page 6 is where the learning begins */
    const float slack = learnt.slack;
    const bool taut = slack < SLACK_TAUT;
    c.bold = set_rides() && taut && c.alg_trips == 0u; /* 3.3.0: where the old law has the robot (it swung under the algorithm, or its belt is loose) it sets out as gently as that law bears */
    /* 3.4.0, set 5 (the owner, F25: runs of 8 to 12 minutes): a swing is not held against the robot for the rest of a long run. It is bold again as soon as the algorithm has it
       again (after ALG_BACK, a second), and each RIDE_FORGIVES without a swing takes one swing off the run's count: three within that time still give it to the old law, for
       that long. (Under set 4 one swing in a drive's push made every later leg of the run gentle: simulated, one leg in twelve then ended 36 to 58 cm long.) */
    if (set_rides()) {
        c.bold = taut && c.alg_bad == 0u && !control_alg_locked() && (!c.doubted || c.proven >= PROVES);
        if (set_nine()) { /* 3.8.0: see fresh9() */
            if (c.alg_bad != 0u || !v->running || (c.alg_trips == 0u && c.strikes == 0u)) { c.trip_ticks = 0u; }
            else {
                c.trip_ticks++;
                if (c.alg_trips != 0u && c.trip_ticks >= forgives()) { c.alg_trips = 0u; }
                if (c.trip_ticks >= RIDE_FORGIVES) { c.trip_ticks = 0u; c.strikes--; c.alg_trips = 0u; }
            }
        } else
        if (c.alg_trips == 0u || c.alg_bad != 0u || !v->running) { c.trip_ticks = 0u; }
        else if (++c.trip_ticks >= forgives()) { c.trip_ticks = 0u; c.alg_trips = (uint8_t)(c.alg_trips - 1u); }
    }
    follow_belt(v->drive, slack);
    /* 3.1.0: the hold of this tick. A drive has 3.0.0's hold on its speed, as flown (no second of flight 7's 376 in a drive shook). */
    grip.place = towards(grip.place, !taut ? 1.0f : firm_turn ? PLACE_FIRM : HOLD_PLACE, HOLD_EASES * DT);
    grip.near = PLACE_NEAR;
    grip.speed = towards(grip.speed, !taut ? 1.0f : firm_turn || moving ? SPEED_FIRMER : HOLD_SPEED, HOLD_EASES * DT);
    c.kick_most = !taut || firm_turn || moving ? KICK_MOST : HOLD_KICK;
    const float fastest = 0.5f * (fabsf(v->common) + fabsf(v->opposed));
    const float share = fminf(1.0f, fmaxf(0.0f, fmaxf((DR_FULL - fastest) / DR_OVER, (DR_STRAY - turn_strayed()) / DR_STRAYS)));
    c.may = towards(c.may, v->joy.drive_target == 0 ? 1.0f : share, (v->joy.drive_target == 0 ? 1.0f : DR_EASES) * DT);
    float goal = v->running ? clampf((float)v->joy.drive_target, DR_SLOW + (SPEED_TOP - DR_SLOW) * c.may) : 0.0f, up = DR_UP;
    if (v->running && (variant.drive != 0u || c.bumped || c.rock_on || turn_rolls() != 0.0f)) { goal = other_goal(v, goal, &up); }
    if (goal != 0.0f && v->joy.drive_target != 0 && !c.bumped) { goal = clampf(goal, leash(goal > 0.0f ? 1.0f : -1.0f, fabsf(goal))); } /* 2.5.0 */
    /* 2.5.0: standing with nothing asked, off its place the way it faces: a small drive back, slower the nearer it is */
    const bool on_its_way = h.stage != HOME_NOT && h.stage != HOME_SETTLING; /* coming home, the drive home is the step */
    if (!(v->running && h.let_go && v->joy.released && goal == 0.0f && !control_turning() && !c.bumped && !c.rock_on && !on_its_way && !control_calibrating())) { /* (a calibration wants rest) */
        c.stepping = false;
        c.stood_ticks = 0;
    } else {
        if (c.speed == 0.0f && c.stood_ticks < 10000) { c.stood_ticks++; }
        /* Off for half a second on end: the wheel rocks a centimetre to and fro as it balances, and a rock past the line is no reason to move
           (the model's M6: small steps of 1 to 2 cm came 12 s and more after a drive, for as long as it stood). */
        c.off_ticks = fabsf(h.along) > STEP_FROM ? (c.off_ticks < 10000 ? c.off_ticks + 1 : c.off_ticks) : 0;
        if (!c.stepping && c.stood_ticks > STEP_WAITS && c.off_ticks > STEP_WAITS) {
            /* 3.9.0, set 10: off its place by 2 cm and more it stays where it stands and the mark moves there, as long as all it moved so is within SILK_STAYS of where
               the orders had it; beyond that it steps back as before. (A step of 2 to 4 cm at a crawl is what the belt holds and lets go: simulated, the wheel stood
               and slipped for the six seconds a step may take, and the step's end was a kick of 6,000.) */
            const float mx = h.along * h.cosine, my = h.along * h.sine, gx = h.gx + mx, gy = h.gy + my;
            if (set_ten() && gx * gx + gy * gy <= SILK_STAYS * SILK_STAYS) { h.px += mx; h.py += my; h.gx = gx; h.gy = gy; c.off_ticks = 0; }
            else { c.stepping = true; c.step_ticks = 0; }
        }
        if (c.stepping && (fabsf(h.along) < STEP_THERE || ++c.step_ticks > STEP_MOST)) {
            if (c.step_ticks > STEP_MOST) { h.px += h.along * h.cosine; h.py += h.along * h.sine; }
            c.stepping = false;
            c.stood_ticks = 0;
        }
        if (c.stepping) {
            const float want = clampf(-STEP_GAIN * h.along, STEP_TOP);
            goal = fabsf(want) < DR_SLOW ? (want < 0.0f ? -DR_SLOW : DR_SLOW) : want;
        }
    }
    if (moving == false && goal != 0.0f && v->joy.drive_target != 0) { c.moment = BB_KIND_DRIVE; }
    { /* 3.3.0: what is kept first of a run: a drive that gets fast, and what it does when it is to stop or to turn back from there */
        const bool fast_now = fabsf(c.speed) > BB_FAST_FROM, ends = (fast_now || c.was_fast) && goal * c.speed <= 0.0f;
        if (fast_now && !ends && !c.was_fast) { c.was_fast = true; c.moment = BB_KIND_FAST; c.moment_sub = c.speed < 0.0f ? 1u : 0u; }
        if (ends && fast_now && c.was_fast) { c.moment = BB_KIND_STOP; c.moment_sub = c.speed < 0.0f ? 1u : 0u; }
        if (ends || !fast_now) { c.was_fast = false; } /* (asked only near that speed: a tick has no time to spare) */
    }
    /* The plan: a speed with a limited change of its change, and the lean that goes with it. */
    /* 2.5.0: thrown back from a wall, the wheel rolls away under the body to catch it. The plan goes with it and slows down from there: with a plan that
       stood, the law braked the wheel at once, the body swung forward again, and the wheel was back at the wall (simulated: it rocked there until it fell). */
    if (c.bumped && c.retreat > RETREAT_COUNTS - WALL_CLEAR) { c.touch = TOUCH_FIRM; }
    if (c.touch > 0u && c.bumped && -c.wall * c.wheel > fmaxf(0.0f, -c.wall * c.speed)) { c.speed = c.wheel; c.plan_acc = 0.0f; }
    if (c.speed == 0.0f || goal != 0.0f || !v->running) { lost_stops = false; }
    const bool sprint = variant.drive == 3u && (v->joy.drive_target != 0 || fabsf(c.speed) > SPEED_TOP) && !c.bumped;
    const float ans_most = set_eight() && ride_knows() ? ride_down() * (LEAN_START / LEAN_PLAN) : ANS_UP; /* 3.7.0, set 8: a start leans as a stop does, once the robot has read its own lean (its first drive is set 7's) */
    const float ans_up = c.bold ? ans_most : ANS_UP_OLD, ans_jerk = c.bold ? ANS_JERK : ANS_JERK_OLD;
    if (set_rides() && goal != 0.0f && !c.bumped && !c.stepping) { up = fmaxf(up, fabsf(c.speed) < ANS_BRISK || goal * c.speed < 0.0f ? ans_up : up); }
    const float most = goal * c.speed >= 0.0f && fabsf(goal) > fabsf(c.speed) ? up : set_rides() && goal * c.speed < 0.0f ? up : (c.bumped ? RETREAT_DOWN : lost_stops ? LOST_DOWN : sprint ? SPRINT_DOWN : DR_DOWN);
    const float jerk = (goal == 0.0f ? (lost_stops ? LOST_JERK : 2.0f) * DR_JERK : DR_JERK) * (sprint ? SPRINT_JERK : 1.0f);
    const bool brisk = set_rides() && goal != 0.0f && !c.bumped && !c.stepping;
    /* 3.4.0 (F25, set 5): a plan that is to get slower or to turn round brakes at RIDE_DOWN, whatever asked for it (see RIDE_DOWN). Not at a wall, in a step back to its
       place, or when the link is lost (SF-6: that stop is gentle), and not where the old law has the robot. */
    const bool rides = ride_knows() && c.bold && !c.bumped && !c.stepping && !lost_stops && v->running && !ride_arced && !control_arcs() && fabsf(v->lean) < RIDE_UPRIGHT;
    const float acc_was = c.plan_acc;
    /* ... and a motor that has been at the end of its command for RIDE_FULL ticks cannot run the wheel ahead as the brake asks: the brake eases, down to RIDE_FULL_LEAST of it,
       before SF-5 ends the run for a command at its end (0.5 s; simulated: robots with a motor 13 to 17 % weaker stopped so in their second leg) */
    c.full = fabsf(c.drive) >= RIDE_CMD_FULL * limit ? (uint8_t)(c.full < 250u ? c.full + 1u : c.full) : (uint8_t)(c.full > 2u ? c.full - 2u : 0u);
    const float eased = c.full > RIDE_FULL ? fmaxf(RIDE_FULL_LEAST, 1.0f - (float)(c.full - RIDE_FULL) / RIDE_FULL_SPAN) : 1.0f;
    if (c.full > RIDE_FULL && fabsf(c.calm_faster) < 0.05f && fabsf(v->drive_calm) > 20.0f && !c.bumped && c.touch == 0u) { /* 3.8.0: see top9() */
        top_seen = fminf(top_seen, fmaxf(TOP_SEEN_LEAST, TOP_SEEN_MORE * fabsf(v->drive_calm) / (fabsf(c.drive) - ANS_FRICTION)));
    }
    if (rides && c.speed != 0.0f && goal * c.speed <= 0.0f) { /* (a goal that is only lower, by the governor, the arc or the wheels' room, is come down to as ever: SPRINT_DOWN) */
        /* 3.6.0 (CT-54), set 7: ... and a brake begins only as hard as the wheel can run ahead for it: a x (1 + w tau) / w counts a tick, below what the motor reaches at
           DRIVE_CMD_MAX, and after what a body that still falls forward needs. It gets harder as the wheel slows down. */
        const float can = !set_seven() ? ride_down() * eased
                        : fminf(ride_down(), fmaxf(ROOM_DOWN_LEAST, ((set_nine() ? top9(lean_cmd9()) : DRIVE_SPEED_PER_PWM * c.strength * (plan_cmd - ANS_FRICTION)) - fabsf(v->drive_calm) - catches.need) * ROOM_RATE)); /* (plan_cmd: DRIVE_CMD_MAX, but in a limit run; in 3.6.0's order, so that set 7 is the same to the bit) */
        c.plan_acc = towards(c.plan_acc, clampf(RIDE_NEAR * (goal - c.speed), can), RIDE_JERK * DT);
    } else if (set_rides() && go.on && go.braked && !c.bold && !c.bumped && !c.stepping && !lost_stops && v->running && c.speed != 0.0f && goal * c.speed <= 0.0f) {
        /* ... and a hard brake in which the guard gave the robot to the old law goes on at RIDE_DOWN_OLD: at SPRINT_DOWN the leg ended 20 to 58 cm long (simulated) */
        c.plan_acc = towards(c.plan_acc, clampf(RIDE_NEAR * (goal - c.speed), RIDE_DOWN_OLD), RIDE_JERK * DT);
    } else if (rides && brisk && fabsf(goal) >= fabsf(c.speed)) { /* ... and speeds up hard for longer (RIDE_BRISK), and up to its speed, not towards it (RIDE_NEAR_UP). (Only up: a goal
                                                                     that the governor took down a little was come down to at 8 /s and up to 45 too, and governor, plan and wheel
                                                                     swung at 2 Hz after a push on robots with a weak motor, until the command stayed at its end: simulated) */
        const float eases = set_eight() ? 0.0f : fminf(1.0f, fmaxf(0.0f, (fabsf(c.speed) - RIDE_BRISK) / fmaxf(1.0f, drive_top() - RIDE_BRISK))); /* (set 8: the room below its top speed eases it, `fits`) */
        c.plan_acc = towards(c.plan_acc, clampf((set_eight() ? LEAN_NEAR_UP : RIDE_NEAR_UP) * (goal - c.speed), fmaxf(most, ans_up + (most - ans_up) * eases)), (set_eight() ? LEAN_JERK_UP : fmaxf(jerk, RIDE_JERK_UP)) * DT);
    } else {
        c.plan_acc = towards(c.plan_acc, clampf((brisk ? ANS_NEAR : DR_NEAR) * (goal - c.speed), most), (brisk ? fmaxf(jerk, ans_jerk) : jerk) * DT);
    }
    /* 3.0.0 (CT-39): a plan does not run away from its wheel. On the tight belt the wheel gets up to speed half as fast as the dash's plan does (simulated:
       6.7 counts a tick in a second for the plan's 14); a plan at 21.6 over a wheel at 12 that lost a little speed in a place where the belt rubs
       more was "a wall" (the wheel lacks 40 % of its plan's speed, gains nothing, and the motor works), the answer to a wall is gentle, and the
       robot fell forward on the open floor at 0.2 m/s. The plan now gets no faster while it is PLAN_AHEAD of its speed ahead of the wheel, and at
       least PLAN_AHEAD_LEAST: a wheel at a real wall stops, the plan keeps what it has, and the wall is felt as before. */
    /* 3.4.0 (set 5): the plan's lean and the plan's speed are one motion. The lean that goes with an acceleration has to come first, and while the body tips towards it the
       wheel is behind the plan by the lean's rate / c (th'' = w2 th + c v': at 45 deg/s, 9 counts a tick). Until 3.3.0 the law was given the lean and the speed as if both
       could be had at once: it fought its own reference, a wheel that was behind for this reason alone was taken for one that sticks (PLAN_AHEAD_LEAST), the plan's gain of
       speed was halved tick by tick and the lean it had asked for with it, and a hard start swung five times a second (flight 9: 11.8 deg/s of tipping while it drives; the
       guard struck in 5 of 12 simulated starts once they were harder for longer). Set 5 tells the law the lean's rate (alg_pitch_jerk), counts the wheel's own share of it
       before it calls the plan ahead, and lets a plan that does wait ease off little by little. Without the old rule at all (simulated, play): no swing, no strike of the
       guard in 12 starts, 0.5 m/s after 1.3 s. */
    if (rides) { /* (the plan waits for a wheel that is RIDE_AHEAD behind what the plan and its lean ask of it, less and less over RIDE_AHEAD_SPAN: no corner, nothing to swing between) */
        const float behind = fabsf(c.speed + c.speed_lean) - fabsf(v->drive_calm) - fmaxf(RIDE_AHEAD, PLAN_AHEAD * fabsf(c.speed));
        /* ... and for a command that nears its end: a motor weaker than the plan thinks (the weakest of 48 simulated robots) ran at full command, the wheel fell behind,
           the body tipped on, and the start swung until it fell forward */
        const float room = fminf(1.0f, fmaxf(0.0f, (RIDE_CMD_FULL * limit - fabsf(c.drive)) / ((RIDE_CMD_FULL - RIDE_CMD_FROM) * limit)));
        /* 3.6.0 (CT-54), set 7: ... and a plan gains speed only as fast as the lean that goes with it fits into the room below its top speed */
        const float fits = !set_seven() ? 1000.0f : fmaxf(0.0f, room_top() - (set_eight() ? fabsf(c.speed) : fmaxf(fabsf(v->drive_calm), fabsf(c.speed)))) * ROOM_RATE;
        const float way = c.speed > 0.0f ? 1.0f : -1.0f;
        /* 3.7.0, set 8: ... and the plan asks what its own command has room for, by its own speed: LEAN_CMD of the command that is planned for, less what holds the
           plan's speed, as acceleration (kv / tau). Until 3.6.0 the gain of speed was taken back by the command as it was (`room`) and by the wheel as it ran (`fits`):
           both are the law's own answers to the body, so a body that swung took the plan's lean with it, and plan, lean and wheel swung together at 1.7 Hz, growing
           (simulated with a start that leans 9 deg: the 3 robots of 48 whose motor is 15 % weaker ended so). Set 8's plan does not look at them. */
        const float cmd8 = fmaxf(0.0f, ((set_nine() ? LEAN_CMD * top9(lean_cmd9()) : LEAN_CMD * ROOM_V * c.strength) - fabsf(c.speed)) * (1.0f / LEAN_TAU));
        const float cap = fminf(fits, (set_eight() ? fminf(ans_most, cmd8) : ans_most * room) * fminf(1.0f, fmaxf(0.0f, 1.0f - behind / RIDE_AHEAD_SPAN)));
        if (goal * c.speed > 0.0f && way * c.plan_acc > cap) { c.plan_acc = towards(acc_was, way * cap, RIDE_WAIT_JERK * DT); }
        /* 3.8.0, set 9: ... and the room below the top is no wish but the edge: a lean that is on it comes off as fast as the speed comes up (a' = -ROOM_RATE x a: at
           15 deg, 450 counts a tick per s2), and RIDE_WAIT_JERK is a third of that. (Simulated with the motor's true top: out of a hard stop at 18 deg the plan was at
           12 deg still when its speed had room for 5, the command stood at its end and the body fell back, as on flight 12.) */
        if (set_nine() && goal * c.speed > 0.0f && way * c.plan_acc > fits) { c.plan_acc = way * fmaxf(fits, way * acc_was - RIDE_JERK * DT); }
    } else if (goal * c.speed > 0.0f && c.plan_acc * c.speed > 0.0f && fabsf(c.speed) - fabsf(v->drive_calm) > fmaxf(PLAN_AHEAD_LEAST, PLAN_AHEAD * fabsf(c.speed))) {
        c.plan_acc *= PLAN_WAITS;
    }
    if (rides) { /* what the law is given: the plan's change of speed without its corners (the lean's rate must not jump: the wheel cannot), and the wheel's speed and place that go with it */
        const float led_was = c.acc_led, jerk_was = c.jerk_led;
        c.acc_led += (c.plan_acc - c.acc_led) / RIDE_LEADS;
        c.jerk_led = (c.acc_led - led_was) / DT;
        c.speed_lean = alg_pitch_jerk(c.jerk_led, c.acc_led, (c.jerk_led - jerk_was) / DT, ride.leans) - RIDE_LEADS * DT * c.acc_led;
        c.place_led = c.speed != 0.0f || c.plan_acc != 0.0f ? c.place_led + c.speed_lean : 0.0f;
    } else {
        if (c.speed_lean != 0.0f || c.acc_led != 0.0f) { (void)alg_pitch_jerk(0.0f, 0.0f, 0.0f, 1.0f); }
        c.speed_lean = c.acc_led = c.place_led = c.jerk_led = 0.0f;
    }
#ifdef FW_PEEK
    peek[0] = goal; peek[1] = rides ? 1.0f : 0.0f; peek[2] = c.speed; peek[3] = c.plan_acc; peek[4] = c.speed_lean; peek[5] = c.bold ? 1.0f : 0.0f; peek[6] = (float)c.full; peek[7] = control_arcs() ? 1.0f : 0.0f;
#endif
    c.speed += c.plan_acc * DT;
    /* 2.7.0: a plan that has come down stands after PLAN_STANDS at the latest, though the wheel still rolls: only a plan that stands lets the trim
       learn why it rolls (flight 3: 14 s at a walk with a plan of nearly nothing, 1.5 m past home). */
    c.lingers = (drives_itself() || lost_stops) && goal == 0.0f && c.speed != 0.0f && fabsf(c.speed) < 0.15f ? (uint8_t)(c.lingers < 250u ? c.lingers + 1u : 250u) : 0u;
    c.trim_most = drives_itself() || lost_stops ? PITCH_TRIM_AWAY : fmaxf(PITCH_TRIM_MAX, c.trim_most - PITCH_TRIM_RATE * DT);
    if (goal == 0.0f && fabsf(c.speed) < 0.15f && (fabsf(c.wheel) < DR_LET || c.lingers > PLAN_STANDS)) { c.speed = c.plan_acc = 0.0f; }
    if (moving && c.speed == 0.0f) { c.position = c.held_place = 0.0f; } /* stand where it is now */
    /* What the tyre takes: the less the faster the wheel really rolls. How much this one takes is learned from what is missing of the speed. */
    const float rolls = v->drive_calm;
    const float hold = DR_HOLD * c.tyre * clampf((c.speed + 0.15f * c.plan_acc) / DR_ON, 1.0f) / (1.0f + (rolls / DR_FADE) * (rolls / DR_FADE));
    if (fabsf(c.speed) > DR_ON && goal != 0.0f) { c.tyre = fminf(DR_TYREMOST, fmaxf(0.0f, c.tyre + DR_TYRE * DT * (c.speed - v->drive_calm) * (c.speed > 0.0f ? 1.0f : -1.0f))); }
    const float led = c.speed == 0.0f && goal == 0.0f ? 0.0f : DR_ACC * c.plan_acc + hold;
    c.lead_rate += DT * DR_LEAD * (DR_LEAD * (led - c.lead) - 2.0f * c.lead_rate);
    c.lead += DT * c.lead_rate;
    c.position = clampf(c.position + unwound(c.wheel - c.speed, 1.0f, c.drive_short), c.speed != 0.0f ? POSITION_DRIVING : POSITION_STANDING);

    if (v->running && c.speed == 0.0f) { /* as sideways */
        const float gained = v->att->pitch_rate - c.last_pitch_rate - PITCH_REACTION * (c.wheel - c.last_drive);
        const float off = v->att->pitch_deg - zero_pitch_target() - c.pitch_trim - (c.soon > 0u && !control_turning() ? LEAN_SOON : LEAN_PER_SPEED) * c.wheel;
        /* 2.7.0: a hold on its place that stays used the same way says that the balance point is another than the trim has it: the more of it, the
           faster the trim learns. (Flight 3: one run stood at +0.3 deg before "come home" and at -2.2 after. At 0.045 a second the trim was 2 deg
           behind when the drive home began, the wheel ran at 14 counts a tick for a plan of 8, and past home.) The wheel's rocking, a centimetre to
           and fro twice a second, is none of it: the hold is smoothed over a second first. */
        c.held_place += TRIM_HOLD_SHARE * (c.position - c.held_place);
        const float learn = fmaxf(!drives_itself() ? PITCH_TRIM_RATE : fminf(TRIM_AWAY, PITCH_TRIM_RATE * (1.0f + fmaxf(0.0f, fabsf(c.held_place) - TRIM_HOLD_FROM) / TRIM_HOLD_COUNTS)),
                                  1.0f / (c.stood + TRIM_SOON));
        c.stood += DT;
        c.pitch_trim = clampf(c.pitch_trim + unwound(learn * (DT * off - gained / PITCH_FALL), -1.0f, c.drive_short), c.trim_most);
    }
    const float from_zero = v->att->pitch_deg - zero_pitch_target() - c.pitch_trim - c.lead;
    if (in->sup->held_stage != SF_STAGE_IN_HAND) { c.hold_pitch = towards(c.hold_pitch, 0.0f, HOLD_RETURNS * DT); } /* as sideways */
    const float lean = from_zero - c.hold_pitch;
    const float rate = v->att->pitch_rate - c.lead_rate;
    c.falls_off = set_eight() && fabsf(ROOM_W * lean + rate) >= FALL_FROM;
    c.last_pitch_rate = v->att->pitch_rate;
    c.last_drive = c.wheel;

    float open = limit; /* 3.6.0 (CT-54): the command's limit in this tick */
    if (set_seven()) {
        const float body = v->att->pitch_deg - zero_pitch_target() - (c.alg_pitch ? alg_pitch_zero() : c.pitch_trim);
        const float falls = ROOM_W * body + v->att->pitch_rate, way = c.speed > 0.0f ? 1.0f : c.speed < 0.0f ? -1.0f : falls > 0.0f ? 1.0f : -1.0f;
        catches.need += ROOM_CALMS * (fmaxf(0.0f, way * falls) * ROOM_PER_FALL - catches.need);
        open = 0.001f * (float)in->sup->authority_permille * ((float)DRIVE_CMD_MAX + fminf((float)(DRIVE_CMD_CATCH - DRIVE_CMD_MAX), ROOM_OPENS * fmaxf(0.0f, fabsf(falls) * ROOM_PER_FALL - ROOM_FROM)));
    }
    if (set_nine()) { /* 3.8.0: ... and while the plan leans (LEAN_OPENS) */
        open = fmaxf(open, 0.001f * (float)in->sup->authority_permille * ((float)DRIVE_CMD_MAX + (float)(DRIVE_CMD_CATCH - DRIVE_CMD_MAX) * fminf(1.0f, fabsf(c.acc_led) * (1.0f / LEAN_OPENS))));
    }
    if (limit_run.on && set_eight()) { open = 0.001f * (float)in->sup->authority_permille * (float)(set_nine() ? DRIVE_CMD_FULL : DRIVE_CMD_CATCH); } /* 3.7.0: a limit run plans with all of it (3.8.0, set 9: 7,200) */
    catches.limit = set_seven() ? (int32_t)open : DRIVE_CMD_MAX;
    /* Standing, every reference is zero. Driving, the lean and the command that go with the speed. */
    const float steady = c.speed / DRIVE_SPEED_PER_PWM;
    const float leans = lean / FIRM_LEAN, tips = rate / FIRM_RATE;
    c.firm = control_turning() ? 1.0f : fmaxf(fminf(1.0f, leans * leans + tips * tips), c.firm - FIRM_FADES * DT);
    /* 2.9.3 (CT-37): the fast swing. Front to back the body can swing 9 times a second, half a degree each way, with the drive command going from 800
       one way to 2300 the other: flights 4 and 5 have it in every fifth second in which the wheel rolls at 3 to 8 counts a tick, after 3 of 4 hard catches,
       and never while it stands. It is the law's own answer to the tipping, come round too late; a robot whose drive holds the body 1.7 times harder than
       the model's shows it in simulation. The law counts how often the fast part of the pitch rate changes its side (a push or a catch does that once or
       twice, a swing 18 times a second) and answers leaning and tipping with less while that lasts. */
    c.rate_slow += SWING_SLOW * (rate - c.rate_slow);
    const float fast = rate - c.rate_slow;
    c.swings *= 1.0f - 1.0f / SWING_TICKS;
    if (fabsf(fast) > SWING_RATE && fast * c.swung <= 0.0f) { c.swings += c.swung != 0.0f ? 1.0f : 0.0f; c.swung = fast > 0.0f ? 1.0f : -1.0f; }
    const float tame = 1.0f - SWING_LESS * clampf((c.swings - SWING_FROM) / SWING_FULL, 1.0f) * (c.swings > SWING_FROM ? 1.0f : 0.0f);
    float u = tame * (firmly(CALMLY_LEAN, 1.0f) * PITCH_FIRMER * (float)v->gain[5] * lean + firmly(CALMLY_RATE, 1.0f) * PITCH_FIRMER_RATE * 0.1f * (float)v->gain[6] * rate)
              + firmly(CALMLY_SPEED, 1.0f) * grip.speed * (float)v->gain[7] * (c.wheel - c.speed)
              + 0.001f * (float)v->gain[8] * (c.position + (c.speed == 0.0f ? (grip.place - 1.0f) * (c.position - clampf(c.position, grip.near)) : 0.0f)) - PITCH_TORQUE * c.torque - PITCH_PAST_1 * c.pitch_past[0] - PITCH_PAST_2 * c.pitch_past[1];
    float asked;
    u = clampf(u, (float)DRIVE_CMD_MAX);
    if (in->sup->held_stage == SF_STAGE_IN_HAND) { /* CT-13: in the hand the drive wheel must not run away under him; as sideways */
        const float way = u > 0.0f ? 1.0f : -1.0f;
        u = way * fminf(fabsf(u), HELD_DRIVE_CMD * ((float)HELD_DRIVE - way * c.wheel));
        if (way * c.wheel > 0.5f * (float)HELD_DRIVE) { c.hold_pitch += HOLD_FOLLOWS * DT * (from_zero - c.hold_pitch); }
    }
    /* 2.5.0: no hard push into a wall it has felt; but a body that leans towards it by more than WALL_LEANS is held by no wall: then the wheel must go
       under it with all it has (a touch felt where no wall was: 1 fall in 96 runs in the room with the cap alone) */
    /* Both only for a wall that was felt as one. A wheel that was merely behind its plan has nothing in front of it that answers the body: held back like
       this, 1 simulated robot of 192 fell forward on the open floor, 0.6 s after a "wall" that was none. */
    if (c.hard && c.bumped && c.retreat > RETREAT_COUNTS - WALL_CLEAR && c.wall * lean < WALL_LEANS && c.wall * (u + steady) > WALL_PUSH) { u = c.wall * WALL_PUSH - steady; }
    if (c.hard && c.touch > 0u) { u = clampf(u, dial[DIAL_WALL] != 0u ? 100.0f * (float)dial[DIAL_WALL] : WALL_CATCH); } /* 2.5.0: the catch after a touch, see WALL_CATCH (more for a deep lean was tried: 8 of 16 instead of 12; F13 again, with his hands: 178 approaches of 192 good instead of 182) */
    c.torque += DRIVE_LAG * (c.pitch_past[2] - c.torque);
    const float push = u + steady, dir = push > 0.0f ? 1.0f : -1.0f;
    if (v->drive != 0.0f) { c.moved = v->drive > 0.0f ? 1.0f : -1.0f; c.moved_age = 0; }
    else if (c.moved_age < 1000) { c.moved_age++; }
    c.pace += 0.25f * (fabsf(v->drive) - c.pace);
    const float friction = drive_friction(c.pace);
    learn_drive(v->drive, friction);
    if (v->running && c.note == 0u && (fabsf(learnt.slack - learnt.told_slack) >= SLACK_TELLS || fabsf(learnt.rub - learnt.told_rub) >= RUB_TELLS)) {
        learnt.told_slack = learnt.slack; learnt.told_rub = learnt.rub;
        c.note = NOTE_BELT; c.note_a = 10.0f * learnt.slack; c.note_b = 100.0f * learnt.rub;
    }
    feel_wall(v, friction, lean);
    const float rolling = c.moved_age < FRICTION_TICKS ? friction * c.moved : 0.0f; /* standing still it gets none: the kick is for that */
    /* on a slack belt a push that grows fast is a blow (M9); 3.1.0: and standing outside a turn it is what hopped (the hold's set says) */
    c.urgent = taut && (c.speed != 0.0f || (firm_turn && (fabsf(lean) > URGENT_LEAN || fabsf(rate) > URGENT_RATE)));
    const bool quietly = taut && c.speed == 0.0f && !c.bumped && c.touch == 0u && in->sup->held_stage != SF_STAGE_IN_HAND; /* 3.1.1: here alone the hum and the simple law hold */
    const bool hums = quietly && (hold_now == 1u) && fabsf(v->drive) < HUM_BELOW;
    const float loose = 0.5f * slack - dir * c.gap;
    bool crossing = false;
    /* 2.9.1: a crossing that goes to and fro (see RELAY_FLIPS) */
    if (c.bumped) { c.wall_near = WALL_NEAR; } else if (c.wall_near > 0u) { c.wall_near--; }
    c.flips *= 1.0f - 1.0f / RELAY_TICKS;
    if (c.flips > RELAY_FLIPS) { c.relay = RELAY_HOLDS; } else if (c.relay > 0u) { c.relay--; }
    if (loose > BELT_TIGHT && fabsf(push) > TAKE_UP_LEAST && c.touch == 0u) {
        c.kick_tick = 0;
        crossing = true;
        if (c.took * dir < 0.0f) { c.flips += 1.0f; }
        c.took = dir;
        u = take_up(push, v->drive);
        asked = 0.0f; /* nothing of this reaches the body */
        /* 3.0.0 (CT-38): a motor in a gap turns at once under this push. One that stands has the belt against it: there is no gap on this side, whatever
           was believed, and the law's own push and its kick take over in the next tick (flight 6: it stood under 912 PWM for 0.3 s and more, and fell) */
        c.stuck = v->drive != 0.0f || dir * c.drive < 0.8f * TAKE_UP_START ? 0u : c.stuck < 250u ? (uint8_t)(c.stuck + 1u) : c.stuck;
        c.more_stuck = c.stuck > STUCK_GRACE ? fminf(STUCK_MOST, c.more_stuck + STUCK_GROWS) : 0.0f;
        u += dir * c.more_stuck;                   /* ... and until then this push grows too */
        if (c.stuck >= STUCK_GRACE + STUCK_TICKS && dir * c.drive >= STUCK_PUSH) {
            c.gap = dir * 0.5f * slack;
            c.stuck = 0;
            learnt.slack += SLACK_LEARNS * (fmaxf(0.0f, slack - loose) - learnt.slack);
            if (learnt.slack < 2.0f * SLACK_NONE) { learnt.slack = fminf(learnt.slack, SLACK_NONE); }
        }
    } else {
        asked = u;
        c.stuck = 0;
        /* A weak motor gets more, but no more than SF-5's third clause leaves to a healthy one: what goes beyond, the law itself must ask for. */
        const float stronger = dir * fminf(dir * push / c.strength, fmaxf(dir * push, DR_STRONGEST_CMD - dir * rolling));
        {
            u = past_friction(stronger + rolling, v->drive, (float)v->gain[9]);
            /* 3.0.0 (CT-38): a push at a wheel that does not move grows at once, in every tick, until it moves (not a kick's own ticks: it knows its size) */
            const bool pushed = c.urgent && v->drive == 0.0f && fabsf(u) > KICK_LEAST && (c.kick_tick == 0 || c.kick_tick > KICK_TICKS) && in->sup->held_stage != SF_STAGE_IN_HAND;
            c.more_stuck = pushed ? fminf(STUCK_MOST, c.more_stuck + STUCK_GROWS) : 0.5f * c.more_stuck;
            if (c.kick_tick == 0) { asked += (u > 0.0f ? 1.0f : -1.0f) * c.more_stuck; } /* a push of the law's own: the prediction counts on it */
            u += (u > 0.0f ? 1.0f : -1.0f) * c.more_stuck;
        }
    }
#ifdef FW_SIM_DEBUG
    control_debug[0] = push; control_debug[1] = u; control_debug[2] = c.gap; control_debug[3] = c.firm; control_debug[4] = c.wheel; control_debug[5] = lean;
    control_debug[6] = rate; control_debug[7] = c.position; control_debug[8] = (float)c.kick_tick; control_debug[9] = asked; control_debug[10] = c.kick; control_debug[11] = c.pitch_trim;
#endif
    const bool gently = crossing && c.relay > 0u && c.wall_near == 0u;
    const float rises = gently ? fminf(step, TAKE_UP_RISES) : step;
    c.drive = clampf(hums ? u : towards(c.drive, u, rises), limit);
    /* 3.2.0 (F23): the algorithm. Its observer sees every tick; it commands the drive while its set is chosen and the robot runs free on the open floor.
       In the hand, at a wall and on a slack belt the old law above has the robot, and takes it back for ALG_BACK if the body leans beyond ALG_LEAN_MOST
       under the algorithm: a law that is new must not be what lets it fall (the lab then drops that set). */
    {
        const float pitch = v->att->pitch_deg - zero_pitch_target();
        const bool may = v->running && in->sup->held_stage == SF_STAGE_FREE && !c.bumped && c.touch == 0u && !c.rock_on && taut;
        if (c.alg_bad > 0u) { c.alg_bad--; }
        c.free_ticks = !v->running || in->sup->held_stage != SF_STAGE_FREE ? 0u : c.free_ticks < FRESH ? (uint16_t)(c.free_ticks + 1u) : c.free_ticks;
        c.quiet_ticks = (c.speed != 0.0f && !c.stepping) || (control_turning() && !turn_own()) ? 0u : c.quiet_ticks < 10000u ? (uint16_t)(c.quiet_ticks + 1u) : c.quiet_ticks;
        bool on = set_rides() && may && c.alg_bad == 0u && c.alg_trips < alg_trips_most();
        if (on && !c.alg_pitch) { alg_pitch_from(pitch, c.pitch_trim + c.hold_pitch); }
        ride_learns(v, pitch - alg_pitch_zero());
#ifdef ALG_TWO_LAWS
        if (set_eight()) {
            /* F28 (C), a study on the PC, not in 3.7.0's chip: one law for the drive that moves the robot and one for the drive that holds it. This drive answers in
               15 ms while its belt runs through its play, one count wide, and in 148 ms once the belt pulls (flight 11). On the slow drive the law of 3.2.0 (computed
               for 34 ms) makes a disturbance on the encoder 3.7 times larger at 1.8 Hz, and the law computed for the slow drive 2.4 times (algorithm/both.py). Here the
               robot stands under the old one and takes the other while its plan rides, and gives it back after LAW_CALM ticks without. Simulated on 48 robots, twice:
               no fall under either; under the second law a leg of 1.46 m takes 6.3 s for 5.8, the long lean 1.56 s for 1.39, and standing is jagged for 1.2 to 2.6 %
               of the time for 0 to 0.3 %. Not better by the numbers: out of the chip, into the ledger. */
            const bool moves = rides || c.acc_led != 0.0f || c.speed_lean != 0.0f || c.place_led != 0.0f;
            c.law_calm = moves ? 0u : (uint8_t)(c.law_calm < 250u ? c.law_calm + 1u : 250u);
            alg_law(c.law_calm < LAW_CALM ? LAW_RIDE : 0u);
        }
#endif
        const float asks = c.acc_led != 0.0f || c.speed_lean != 0.0f || c.place_led != 0.0f ? alg_pitch(pitch, v->att->pitch_rate, v->drive, c.speed - RIDE_LEADS * DT * c.acc_led, c.acc_led, c.position - c.place_led, open)
                                                                                                : alg_pitch(pitch, v->att->pitch_rate, v->drive, c.speed, c.plan_acc, c.position, open);
        bool proving = false;
        if (set_eight()) {
            /* 3.7.0, set 8: the guard judges the body against what the plan asks (alg_strays): a planned lean and its rate are no fault. The closer guard (alg_shakes)
               judges only the first PROVES ticks of long standing, as since 3.4.0: there the algorithm proves that it holds this robot at all. (Simulated: the one robot
               of 48 whose motor is 14 % weaker and 16 % slower under a body that falls 15 % faster rocks by 2.5 deg under the algorithm while it stands; without this
               proof it rode so, and fell in its first hard start, under either law.) After that, a catch once the wheel stuck is no fault either. */
            const uint8_t shakes = alg_shakes(v->att->pitch_rate, v->roll_rate, ALG_SHAKE_MOST, c.alg_leans > 0u ? ALG_SWAY_ARC : ALG_SWAY_MOST);
            c.alg_shook = alg_strays(STRAY_MOST, STRAY_SIDE, dial[DIAL_STRAYS] != 0u ? dial[DIAL_STRAYS] : STRAYS);
            proving = c.quiet_ticks >= QUIET_LONG && c.proven < PROVES;
            if (proving) { c.alg_shook |= shakes; }
            if (on && proving) { c.proven++; }
            proves8 = proving;
        } else {
            c.alg_shook = alg_shakes(v->att->pitch_rate, v->roll_rate, ALG_SHAKE_MOST, c.alg_leans > 0u ? ALG_SWAY_ARC : ALG_SWAY_MOST);
            proving = c.quiet_ticks >= QUIET_LONG && c.proven < PROVES; /* (on the model before F23 the algorithm swings up within a quarter of a second to two seconds, or never) */
            if (set_rides()) {
                const uint8_t swings = alg_swings(v->att->pitch_rate, v->roll_rate, ALG_SWING_MOST, ALG_SWING_SIDE, SWINGS);
                if (!proving) { c.alg_shook = swings; }
                if (on && proving) { c.proven++; }
            } /* (sideways: judged in the next tick, where A - B is commanded) */
        }
        if (on && c.alg_pitch && ((c.alg_shook & 1u) != 0u || ((!set_rides() || proving) && fabsf(pitch - alg_pitch_zero()) > ALG_LEAN_MOST))) {
            on = false;
            alg_struck(proving);
        }
        if (on) {
            c.drive = asks;
            c.pitch_past[0] = asks - steady - rolling; /* what the old law's prediction counts on is what the motor got: it can take over in any tick */
            c.kick_tick = 0;
            c.more_stuck = 0.0f;
        }
        c.alg_pitch = on;
    }
    grip.up = !grip.up;
    const float hum = set_rides() ? alg_hum() : HUM_PWM;
    grip.hum = hums ? (grip.up ? hum : -hum) : 0.0f; /* beside the law's command, which the prediction and the lab's count of flips go by: over two ticks it is nothing */
    const bool own = asked != 0.0f && c.kick_tick == 0; /* the law's own push, not a kick or the belt's take-up */
    const float lacks = own ? u - c.drive : 0.0f;
    c.drive_short = fabsf(u) > limit && fabsf(c.drive) >= limit ? u - c.drive : 0.0f; /* the limit itself, as sideways */
    /* The prediction counts on what the motor gets, not on what was asked for. A kick is no push of the law's: it stays as asked. */
    remember(c.pitch_past, 3, asked - lacks);
    c.torque_now += DRIVE_LAG * (c.drive - c.torque_now);
    out->drive = -fw_round(clampf(c.drive + grip.hum, open)); /* HW-5: positive = backward */
}

/* SF-22: every number that lasts, and what came in. A comparison with a number that is none is false, so a limit may hide it. */
static bool all_finite(const attitude_t *a, float common_acc)
{
    const float all[] = {a->roll_deg, a->pitch_deg, a->heading_deg, a->roll_rate, a->pitch_rate, a->turn_rate, common_acc,
                         zero_roll_target(), c.roll_past[0], c.roll_past[ROLL_PASTS - 1], c.pitch_past[0], c.pitch_past[2], c.a.acc[0], c.a.acc[2],
                         c.b.acc[0], c.b.acc[2], c.a.more, c.b.more, c.swing, c.a.acts, c.b.acts, c.roll_in[0], c.rate_in[0], c.opposed_in[0],
                         c.a.lacked, c.a.worth, c.b.lacked, c.b.worth, c.trim, c.last_rate, c.pitch_trim, c.last_pitch_rate, c.last_drive, c.hold, c.hold_pitch, c.torque,
                         c.gap, c.wheel, c.position, c.speed, c.fly_a, c.fly_b, c.drive, c.kick, c.torque_now, c.pace, c.apart, c.calm_drive,
                         c.firm, c.plan_acc, c.lead, c.lead_rate, c.may, c.tyre, c.strength, c.seen_speed, c.seen_given, c.held_place, c.trim_most,
                         h.faces, h.x, h.y, h.px, h.py, h.sine, h.cosine, h.along, h.beside, h.aim, h.left, c.retreat, aimed.now,
                         learnt.slack, learnt.rub, c.more_stuck};
    for (size_t i = 0; i < sizeof all / sizeof all[0]; i++) {
        if (!fw_finite(all[i])) { return false; }
    }
    return true;
}

/* ---- one tick ---- */

/* SF-6 (2.9.1): a lost link ends every order as a released stick and a turn's end do, gently; the robot holds its place where that leaves it and
   balances on. Told once the link is back (NOTE_LINK). The stick itself is released by the supervisor. */
static struct { bool held; uint8_t ended; uint16_t ticks; } lost;   /* (lost_stops, above the plan: the drive it ended is still rolling out) */

static void link_step(const sup_out_t *sup, const view_t *v)
{
    if (!sup->motors_on) { lost.held = false; return; }
    if (sup->link_held && !lost.held) {
        lost.ended = (uint8_t)((control_turning() && !turn_own() ? 1u : 0u) | (go.on ? 2u : 0u) | (h.stage != HOME_NOT ? 4u : 0u) | (lost.ended & 8u));
        lost.ticks = 0;
        (void)control_turn_end();
        control_go_ends();
        lab_end();
        limit_run_fades(); /* 3.7.0 (the gate): no limit run without a link: the power switch is the only stop then */
        dials_built();     /* 3.8.0: and every rule is as built again (the landing stays: the fence holds without the PC) */
        h.stage = HOME_NOT;
        /* 2.9.3: it stops firmly, and the plan stands when it has (balance_front_to_back). 3.8.0 (the first attack, F29): with a landing told it stops as a drive
           that is ended does: the gentle stop needs four times the way, and the fence had counted on the brake (17 of 32 went up to 20 cm outside) */
        lost_stops = c.speed != 0.0f && !fenced();
        /* 2.9.3: and the black box keeps this second, if something was under way (flight 5: the drive's own slot holds its first second, the link went
           2 s later, and how it rolled on for half a metre was in no slot) */
        if (lost.ended != 0u || c.speed != 0.0f) { c.moment = BB_KIND_LINK; }
    }
    if (sup->link_held) { if (lost.ticks < 60000u) { lost.ticks++; } }
    else if (lost.held) { c.note = NOTE_LINK; c.note_a = (float)(SF6_LINK_TICKS + lost.ticks) / 20.0f; c.note_b = (float)lost.ended; }
    else { lost.ended = v->joy.released ? 0u : 8u; } /* what the stick held when the link went */
    lost.held = sup->link_held;
}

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
    v.starts = in->sup->motors_on;
    v.found_cd = in->sup->balance_cd;
    v.joy = joy_map(in->sup->direction_active ? in->sup->direction_angle : JOY_RELEASED_ANGLE);
    v.features = set->features;
    v.gain = set->gain;
    v.belt = set->belt;
    float common_acc = 0.0f;

    memset(out, 0, sizeof *out);
    n_events = 0;
    attitude_forward(set_seven());
    attitude_forward_ten(set_ten());
    free_ticks = in->sup->motors_on && h.let_go ? (uint16_t)(free_ticks < 60000u ? free_ticks + 1u : free_ticks) : 0u;
    attitude_forward_eleven(set_eleven(), free_ticks >= FREE_FROM);
    if (set_eleven() && in->sup->motors_on) { /* 3.9.1 (CT-71): the zero is lost: said once, as it happens */
        const uint8_t zero_lost = attitude_zero_lost();
        if (zero_lost != 0u && zero_lost != lost_said) { lost_owed = zero_lost; } /* (owed until a tick has no other note: said in the tick the motors came on, the start's own notes took its place, and a thermometer that stood was never named; simulated, every one of 32) */
        lost_said = zero_lost;
    } else {
        lost_said = lost_owed = 0u;
        if (felt_ran) { felt_ran = false; felt_owed = set_eleven(); } /* ... and the two readings once more when the motors go off */
    }
    link_step(in->sup, &v);
    limit_run_step(in, set, !v.joy.released);
    if (!in->sup->motors_on && fence.ran) { /* 3.8.0: a run that ended lying was a fall: the fence is tighter from now on */
        fence.ran = false;
        const int32_t roll = in->att->roll_cd - set->zero_roll_cd, pitch = in->att->pitch_cd - set->zero_pitch_cd;
        if (roll > LYING_CD || roll < -LYING_CD || pitch > LYING_CD || pitch < -LYING_CD) { fence_tighter(FENCE_FALL); }
    }
    if (v.run_started || !in->sup->motors_on) { start_from_zero(); alg_start(); h.let_go = false; h.stage = HOME_NOT; aimed.known = false; go.on = false; lab_end(); limit_run_ends(); truth_ends(); ring_can = ring_doubt = 0.0f; }
    if (c.soon > 0u) { c.soon--; }
    if (zero_waits > 0u) { zero_waits--; }
    if (v.run_started) { /* from where the hands hold it; 2.0.1 gave that to the trim, up to START_PITCH */
        c.hold = 0.0f;
        c.hold_pitch = 0.0f;
        /* 2.9.0: only as far as it is held still there. Since 2.4.0 the start is taken while he still raises it (flights 1 to 3: at 25 deg/s, 1.1 deg
           before upright): that angle is one it passes, no balance point, and a trim that began with it sent the wheel 7 cm to and fro (CT-28). */
        c.pitch_trim = clampf(in->att->pitch_deg - zero_pitch_target(), START_PITCH) * fminf(1.0f, fmaxf(0.0f, (START_MOVES - fabsf(in->att->pitch_rate)) / (START_MOVES - START_STILL)))
                       - clampf(START_LAGS * in->att->pitch_rate, START_LAG_MOST);   /* 2.9.2: and behind by how fast it comes up */
        c.soon = (uint16_t)(SOON_FOR / DT);
        scale_owed = attitude_scale_known();
        zero_waits = 400u;      /* 3.7.0: two seconds after the start, then every 30 s */
        fit_told.owed = true;   /* 2.8.0: every run tells what the filter has learnt of the sensor's misfit (note 11), 2 s after its start */
        fit_told.wait = FIT_TELLS_EVERY;
    }
    if (!in->sup->motors_on) {
        v.roll = v.att->roll_deg;
        v.roll_rate = v.att->roll_rate;
        v.opposed_calm = v.opposed;
        turn_abort(&v);
        turn_owes_none();
        zero_abort();
        zero_step(&v, false);
    } else {
        calm_view(&v);
        c.calm_drive += ROLL_CALM * (v.drive - c.calm_drive);
        /* 2.5.0: a step back to its place is no drive, and neither is a stick held after the drive ended at a wall or with its wheels spent: steering is
           for a wheel that rolls. Standing it wound A + B up by 18 units a second (simulated), and the next drive began with a wheel at its limit. */
        v.drive_waits = faces_first(&v);
        if (v.drive_waits) { v.joy = joy_map(JOY_RELEASED_ANGLE); }
        if ((v.joy.drive_target != 0 && !c.bumped) || (fabsf(c.speed) > ROLLS_PLAN && !c.stepping)) { c.rolled = 1; }
        else if (c.rolled > 0 && ++c.rolled > (fabsf(c.calm_drive) > ROLLS_ON ? ROLL_OUT_MOST : ROLL_OUT)) { c.rolled = 0; }
        v.drive_calm = c.calm_drive;
        v.in_hand = in->sup->held_stage == SF_STAGE_IN_HAND;
        place_step(&v);
        fence_step(&v);
        if (in->battery_mv > 15000u && fabsf(c.drive) < 1500.0f) { rest_volts += 0.01f * (0.001f * (float)in->battery_mv + TOP_SAG * (1.0f / 7200.0f) * fabsf(c.drive) - rest_volts); } /* 3.8.0: see top9() */
        v.busy = c.bumped || c.rock_on || c.speed != 0.0f || c.stepping;
        v.retreats = c.bumped && c.retreat > 0.0f;
        float had_turned, had_left;
        if (turn_held(&had_turned, &had_left)) { /* 2.7.0: a sweep that something held is told, and on the way home the other way round is tried */
            c.note = NOTE_HELD;
            c.note_a = 10.0f * had_turned;
            c.note_b = 10.0f * had_left;
            c.moment = BB_KIND_BUMP;
            if (h.stage == HOME_DRIVES && c.speed == 0.0f && !h.stopped) {
                h.barred = had_left > 0.0f ? 1.0f : -1.0f;
                h.stage = ++h.tries < HOME_TRIES && ++h.bumps <= HOME_BUMPS ? HOME_BEGINS : HOME_FACES;
            }
        }
        { /* 3.1.0: the lab gives its orders as the app would, while the robot stands with nothing asked */
            const lab_in_t now = {v.att->pitch_rate, v.att->roll_rate, c.drive, v.drive,
                                  v.running && h.let_go && v.joy.released && c.speed == 0.0f && !c.stepping && !control_turning() && !c.bumped && !c.rock_on && !go.on && h.stage == HOME_NOT,
                                  control_turning() && !turn_own(), go.on, v.running && (v.joy.released || go.on)}; /* (3.3.0: a push in a drive by distance, which has the stick's place) */
            lab_step(&now);
            if (lab_on() && !go.on) { v.busy = true; } /* (a push in a drive is none of the lab's own runs) */
        }
        if (in->sup->direction_active || c.bumped) { turn_owes_none(); } /* 3.3.0: he drives, or it is at a wall: the rest of an arc is not made any more */
        go_step(&v);
        if (ring_home.owed) { /* (a direction, a stop and the motors off give it up; a new order ends the ring by itself, and then this is the way home) */
            if (!v.running || in->sup->direction_active) { ring_home.owed = false; } /* (not by the stick as the tick has it: the drive that carries the ring holds it) */
            else if ((!turn_ring() && c.speed == 0.0f && fabsf(v.drive_calm) < 2.0f) || ++ring_home.ticks > RING_HOME_MOST) { /* (what is left of its turn out of the circle is given up: the way home turns it) */
                ring_home.owed = false;
                if (turn_ring()) { turn_owes_none(); }
                (void)control_home();
            }
        }
        come_home(&v);
        if ((v.joy.drive_target != 0 && !c.bumped) || (fabsf(c.speed) > ROLLS_PLAN && !c.stepping)) { c.rolled = 1; }
        v.aim = h.aim;
        v.rolls = c.rolled > 0;
        /* 3.1.0: forward only; an arc that is asked for before the wheel rolls goes round as it comes to roll. 3.1.2: also while the drive still waits to set out
           (flight 8: asked 0.7 s after the drive, before it had begun, the arc was taken for a turn on the spot, in 2 runs of 10) */
        v.arcs_may = go.on && !go.stopped && go.way > 0.0f && !c.bumped;
        v.arc_late = drive_arc_late();
        attitude_curves(v.rolls); /* a drive that is planned: the wheel is on the floor, and what it rolls round pushes the body sideways */
        v.top = control_arcs() ? fminf(drive_top(), set_seven() ? LAW_ARC_TOP : ARC_TOP) : drive_top();
        v.lean = c.leans;
        v.lean_asked = c.arc_lean;
        v.place_x = h.x; v.place_y = h.y; v.place_faces = h.faces;
        arc_told = set_ten() ? turn_eight_lean(arc_lean_most()) : 0.0f; /* 3.9.0, set 10: the endless eight tells its own lean, lap by lap */
        if (arc_told == 0.0f && !(set_ten() && turn_eight())) { arc_told = (float)limit_run.roll; }
        { const float told = 0.0174533f * arc_told; v.arc_tan = set_nine() ? told * (1.0f + 0.3333f * told * told) : 0.0f; }
        common_acc = turn_step(&v);
        if (set_nine() && in->sup->direction_active) { turn_owes_none(); } /* (the second attack, F29: a direction seen for one tick left the arc it ended owed, and the robot turned alone) */
        if (set_seven()) { alg_round(v.att->heading_deg, v.att->turn_rate, v.common, v.running && v.drive_calm >= LAW_ROLLS); } /* 3.5.0: the observer round */
        zero_step(&v, v.running && v.joy.released && c.speed == 0.0f && !control_turning());
        if (in->sup->held_stage == SF_STAGE_IN_HAND) { common_acc -= SOFT_COMMON * v.common; }
        c.turns_calm += ARC_FELT_EASES * DT * (v.att->turn_rate - c.turns_calm);
        if (control_arcs()) {
            /* 3.1.0: an arc. The lean its circle asks for, by the rate the circle asks for: the law sideways aims at it, and the steering goes by the lean
               the body has (control_turn.c). */
            const float circle = 57.29578f * fw_atan2(ARC_LEAN * v.drive_calm * turn_arc_rate(), 1.0f);
            c.arc_lean = towards(c.arc_lean, clampf(circle, arc_lean_most()), ARC_LEANS * DT);
            float arc_top = dialled(DIAL_ARC_TOP, LEAN_ARC_TOP); /* (3.8.0: the dials) */
            const float arc_up = dialled(DIAL_ARC_UP, LEAN_ARC_UP);
            if (set_ten() && turn_eight_speed() != 0.0f) { arc_top = fminf(arc_top, fmaxf(LEAN_ARC_LEAST, turn_eight_speed())); } /* 3.9.0, set 10: the eight is as fast as its radius leans so */
            const float ring_top = set_eleven() ? turn_ring_speed() : 0.0f; /* 3.9.1, set 11 (CT-73): the ring has a speed of its own, and comes to it as an arc's speed may change */
            /* 3.8.0, set 9: ... and so does an arc that goes round from its first tick, as every arc asked at speed does. Set 8 has what the arc before left there, or
               LEAN_ARC_LEAST after switch-on: its plan stepped from 29 counts a tick to 22 as the circle began, and it braked into the curve (simulated). */
            const uint8_t straight = set_nine() && turn_arc_straight() < 3u ? turn_arc_straight() : 0u;
            /* (... and stays RING_UNDER below what the plan's other limits leave: asked for more, the plan sat at the edge of its room, and the speed of the weakest
               two of 16 simulated robots swung between 0.2 and 0.55 m/s until their wheels were spent; 3 counts a tick below it they flew the ring calmly) */
            if (ring_top != 0.0f) {
                const float can = ring_can != 0.0f ? fmaxf(LEAN_ARC_LEAST, ring_can - RING_UNDER) : 1000.0f;
                arc8 = turn_arc_goes() ? towards(arc8, fminf(arc_top, fmaxf(LEAN_ARC_LEAST, fminf(ring_top, can))), arc_up * DT) : fminf(fminf(arc_top, can), fmaxf(ARC_TOP, fabsf(v.drive_calm)));
            }
            else if (fence.slows >= FENCE_SLOWS) { arc8 = towards(arc8, ROUND_CRAWL, ROUND_BRAKES * DT); } /* (the fence: a circle gets slow where it is) */
            else if (straight != 0u) { /* 3.8.0, set 9 (CT-66): a round's straight, at a crawl while the pull pays, and fast again before the next half round */
                if (arc_fast == 0.0f) { arc_fast = arc8; }
                arc8 = towards(arc8, straight == 1u ? ROUND_CRAWL : arc_fast, ROUND_BRAKES * DT);
            } else if (!turn_arc_goes() || (set_nine() && !arc9)) { arc8 = fminf(arc_top, fmaxf(ARC_TOP, fabsf(v.drive_calm))); } /* it begins at the speed it rolls at: a plan that stepped down to 31 braked at 8 deg as the arc began */
            else {
                const float asks = arc_told != 0.0f ? arc_up : clampf(LEAN_ARC_GAIN * arc_pays, arc_up);
                float gets = fabsf(circle) > arc_lean_most() ? -2.0f * arc_up : fabsf(circle) > arc_lean_most() - LEAN_ARC_ROOM ? fminf(asks, 0.0f) : asks;
                /* 3.8.0, set 9 (CT-65; the owner: "speeding up into the lean"): an arc that goes round tighter than it was told, for the lean that was told
                   (control_turn.c), gets faster until its own radius leans so. (A speed that followed the body's lean as well, 4 counts a tick per s for each
                   deg it leant further in than the curve held, gained nothing: simulated, the same circles, 0.03 m/s slower.) */
                if (set_nine() && turn_arc_tight()) { gets = arc_up; }
                arc8 = fminf(arc_top, fmaxf(LEAN_ARC_LEAST, arc8 + gets * DT));
            }
            if (straight == 0u) { arc_fast = 0.0f; }
            arc9 = true;
            c.curve_lean = clampf(c.curve_lean + ARC_FOLLOWS * DT * (ARC_FOLLOW * c.leans + (1.0f - ARC_FOLLOW) * c.arc_lean - c.curve_lean), arc_lean_most() + 2.0f);
        } else if (turn_curve_rate() != 0.0f) { /* a curve that is asked for by the stick: the rider's lean, by the rate the body does turn at and the rate that is planned */
            const float round = ARC_FELT * c.turns_calm + (1.0f - ARC_FELT) * turn_curve_rate();
            c.arc_lean = 0.0f;
            c.curve_lean = towards(c.curve_lean, clampf(57.29578f * fw_atan2(ARC_LEAN * v.drive_calm * round, 1.0f), arc_lean_most()), ARC_LEANS * DT);
        } else if (variant.drive == 3u && fabsf(c.curve_lean) <= CURVE_LEAN_MOST) {
            c.arc_lean = 0.0f;
            c.curve_lean = towards(c.curve_lean, clampf(CURVE_LEAN * v.drive_calm * v.att->turn_rate, CURVE_LEAN_MOST), CURVE_LEANS * DT); /* as it turns, asked for or not */
        } else {
            c.arc_lean = 0.0f;
            c.curve_lean = towards(c.curve_lean, 0.0f, ARC_LEANS * DT);
        }
        if (!control_arcs()) { arc9 = false; }
        float opposed_acc = balance_sideways(&v, in->sup->opposed_bounded ? (float)in->sup->opposed_bound : 0.0f, in->sup->held_stage);
        { /* 3.2.0 (F23): the algorithm, sideways; as front to back (below), and the old law has the catch out of the hand */
            /* 3.7.0, a limit run's tip on the spot (69 03 VV): the law is asked for a lean that nothing holds, for a quarter of a second, and then to stand again */
            if (limit_run.tip_ticks > 0u) { limit_run.tip_ticks--; }
            if (limit_run.tip_now != 0.0f || limit_run.tip_ticks > 0u) { limit_run.tip_now = towards(limit_run.tip_now, limit_run.tip_ticks > 0u ? limit_run.tip : 0.0f, LIMIT_TIPS * DT); }
            const float roll = v.roll - zero_roll_target(), lean_ref = c.curve_lean + limit_run.tip_now;
            bool on = set_rides() && v.running && in->sup->held_stage == SF_STAGE_FREE && !in->sup->opposed_bounded && c.catching == 0 && c.alg_bad == 0u && c.alg_trips < alg_trips_most();
            if (lean_ref != 0.0f) { c.alg_leans = ALG_LEANS; } else if (c.alg_leans > 0u) { c.alg_leans--; } /* the guard's limit sideways is wider while a curve leans it */
            if (on && !c.alg_roll) { alg_roll_from(roll, c.trim + c.hold); }
            const float asks = alg_roll(roll, v.roll_rate, v.opposed_calm, lean_ref, c.apart, set_rides() ? CATCH_ACC_MAX : OPPOSED_ACC_MAX); /* 3.3.0: near the edge all the motors have is what counts (algorithm/live/edge.py) */
            if (on && c.alg_roll && ((c.alg_shook & 2u) != 0u || (!set_rides() && fabsf(roll - alg_roll_zero() - lean_ref) > ALG_LEAN_MOST))) { /* it sways, or leans too far: the old law has it back */
                on = false;
                alg_struck(proves8);
            }
            if (on) { opposed_acc = asks; }
            c.alg_roll = on;
            /* 3.5.0 (F26), set 6: an arc that is planned is steered by the law of sideways and round together: both accelerations from one feedback (control_alg.c) */
            float rate = 0.0f, rate1 = 0.0f, rate2 = 0.0f;
            const uint8_t planned = on && set_seven() ? turn_planned(&rate, &rate1, &rate2) : 0u;
            if (planned != 0u) {
                alg_plan_t ahead;
                alg_side_plan(rate, rate1, rate2, v.drive_calm, c.apart, planned == 1u || !c.law_on, &ahead);
                c.curve_lean = c.arc_lean = alg_side(&ahead, turn_beside() + alg_heading() - v.att->heading_deg, v.drive_calm, CATCH_ACC_MAX, COMMON_ACC_MAX, &opposed_acc, &common_acc);
            }
            c.law_on = planned != 0u;
#ifdef FW_SIM_DEBUG
            control_law[0] = (float)planned; control_law[1] = rate; control_law[2] = c.curve_lean; control_law[3] = turn_beside(); control_law[4] = opposed_acc; control_law[5] = common_acc;
            control_law[6] = alg_pull(); control_law[7] = v.drive_calm; control_law[8] = v.common; control_law[9] = v.opposed; control_law[10] = roll - alg_roll_zero(); control_law[11] = v.att->turn_rate;
            control_law[12] = asks; control_law[13] = alg_heading() - v.att->heading_deg; control_law[14] = turn_course(); control_law[15] = v.att->heading_deg;
#endif
        }
        c.want_opposed = opposed_acc;
        float push_drive = 0.0f, push_opposed = 0.0f, push_common = 0.0f;
        lab_push(&push_drive, &push_opposed, &push_common); /* 3.1.0: the lab's own small pushes, known to the tick: beside what the law asks, and told (NOTE_PUSH) */
        if (push_opposed != 0.0f) { c.alg_leans = ALG_LEANS; } /* (a push of the lab's own sideways is no shaking) */
        arc_pays = turn_arc_goes() ? arc_pays + LEAN_ARC_EASES * DT * (-turn_arc_way() * clampf(common_acc, COMMON_ACC_MAX) - arc_pays) : 0.0f; /* 3.7.0, set 8: what the arc's heading costs the wheels */
        drive_wheels_apart_and_together(in, opposed_acc + push_opposed, clampf(common_acc, COMMON_ACC_MAX) + push_common, out);
        alg_roll_applied(opposed_acc + push_opposed, v.drive_calm, v.att->turn_rate);
        if (set_seven()) { alg_round_applied(clampf(common_acc, COMMON_ACC_MAX) + push_common, v.drive_calm); }
        balance_front_to_back(in, &v, out);
        if (push_drive != 0.0f) { out->drive = -fw_round(clampf(c.drive + grip.hum + push_drive, (float)DRIVE_CMD_MAX * 0.001f * (float)in->sup->authority_permille)); }
        alg_pitch_applied(c.drive + push_drive);
    }
    if (!all_finite(in->att, common_acc)) {
        control_init();
        memset(out, 0, sizeof *out);
        out->not_finite = true;
    }
    /* a turn that rolled is over when the wheel is back; 2.5.0: a sweep of the law's own, back onto the course, is no turn anybody waits for */
    out->flags = (uint16_t)(zero_flags() | ((control_turning() && !turn_own()) || c.rock_on || control_arcs() ? FLAG_TURNING : 0u) | (c.bumped ? FLAG_BUMPED : 0u)
                            | (h.stage != HOME_NOT || go.on || lab_on() || turn_owes() ? FLAG_HOMING : 0u));
    /* 2.3.0: what the law wanted, for the black box, and what the app is told once. Nothing acts on these. */
    out->box.turn_variant = variant.turn;
    out->box.drive_variant = variant.drive;
    turn_box(&out->box);
    out->box.bumped = c.bumped;
    out->box.behind = (int16_t)fw_round(clampf(c.behind, 32000.0f));
    out->box.retreats = c.retreat > 0.0f;
    /* 2.5.0 (the owner, F9: SF-21 is not sacred): it also waits while a touch is answered, but for no more than WALL_WAITS in a row: a robot that is lifted
       there, or held, still gets its motors switched off */
    const bool at_wall = out->box.retreats || c.touch > 0u;
    c.wall_ticks = at_wall ? (uint16_t)(c.wall_ticks < 60000u ? c.wall_ticks + 1u : c.wall_ticks) : 0u;
    const bool fell_off = c.falls_off && v.running;
    c.fall_ticks = fell_off ? (uint8_t)(c.fall_ticks < 250u ? c.fall_ticks + 2u : c.fall_ticks) : !v.running ? 0u : (uint8_t)(c.fall_ticks > 0u && grip.up ? c.fall_ticks - 1u : c.fall_ticks);
    c.falls_off = false;
    if (out->box.phase == 6u || out->box.phase == 7u || (at_wall && c.wall_ticks < WALL_WAITS) || (fell_off && c.fall_ticks <= 2u * FALL_WAITS)) { c.swept = SWEPT_TICKS; } else if (c.swept > 0u) { c.swept--; } /* sweeping, easing, back from a wall */
    out->swept = c.swept > 0u;
    out->box.firm = c.firm > 0.5f;
    out->box.want_a = (int16_t)fw_round(clampf(c.want_a, 4000.0f));
    out->box.want_b = (int16_t)fw_round(clampf(c.want_b, 4000.0f));
    out->box.plan_speed_q = (int16_t)fw_round(clampf(4.0f * c.speed, 127.0f));
#ifdef FW_SIM_DEBUG
    control_debug[12] = (float)out->box.phase; control_debug[13] = v.common; control_debug[14] = in->att->heading_deg; control_debug[15] = v.opposed;
    control_ride[0] = c.speed; control_ride[1] = c.plan_acc; control_ride[2] = c.acc_led; control_ride[3] = c.speed_lean; control_ride[4] = c.place_led; control_ride[5] = c.position;
    control_ride[6] = c.bold ? 1.0f : 0.0f; control_ride[7] = c.alg_pitch ? 1.0f : 0.0f; control_ride[8] = (float)c.alg_trips; control_ride[9] = alg_pitch_zero(); control_ride[10] = c.drive; control_ride[11] = ride.leans; control_ride[12] = c.strength; control_ride[13] = catches.need;
    control_debug[16] = c.speed; control_debug[17] = (float)go.let_ticks; control_debug[18] = (float)(go.on ? 1 : 0) + (go.begun ? 2.0f : 0.0f) + (go.stopped ? 4.0f : 0.0f); control_debug[19] = common_acc;
#endif
    if (c.in_hand && in->sup->held_stage != SF_STAGE_IN_HAND && in->sup->motors_on) { out->box.moment = BB_KIND_CATCH; } /* he let go: the catch */
    c.in_hand = in->sup->held_stage == SF_STAGE_IN_HAND;
    if (c.moment != 0u) { out->box.moment = c.moment; out->box.moment_sub = c.moment >= BB_KIND_FAST ? c.moment_sub : variant.drive; }
    if (c.note != 0u) { out->box.note = c.note; out->box.note_a = (int16_t)fw_round(clampf(c.note_a, 32000.0f)); out->box.note_b = (int16_t)fw_round(clampf(c.note_b, 32000.0f)); }
    else if (lost_owed != 0u) { out->box.note = NOTE_LOST; out->box.note_a = (int16_t)lost_owed; out->box.note_b = 0; lost_owed = 0u; } /* 3.9.1 (CT-71) */
    else if (variant.told) { out->box.note = NOTE_VARIANTS; variant.told = false; }
    else if (turn_pull_note(&out->box.note, &out->box.note_a, &out->box.note_b)) { } /* 3.1.2: what the last drive showed of the pull */
    else if (lab_note(&out->box.note, &out->box.note_a, &out->box.note_b)) { } /* 3.1.0: what the lab measured, slot by slot, and what it keeps */
    else if (grip.told) { grip.told = false; out->box.note = NOTE_HOLD; out->box.note_a = hold_now; out->box.note_b = 0; }
    else if (scale_owed && in->sup->motors_on) { /* 2.9.3, CT-33: what scale this run is flown with */
        scale_owed = false;
        out->box.note = NOTE_SCALE; out->box.note_a = attitude_scale(0); out->box.note_b = attitude_scale(1);
    }
    else if (set_eight() && in->sup->motors_on && zero_waits == 0u) { /* 3.7.0 (F28, part 6): forward drifts by the sensor's zero: what it is, and how warm the sensor */
        zero_waits = ZERO_TELLS_EVERY;
        out->box.note = NOTE_ZERO; attitude_zero_told(&out->box.note_a, &out->box.note_b);
        felt_owed = set_eleven(); felt_ran = true;
    }
    else if (felt_owed) { /* 3.9.1 (F32), set 11: the accelerometer's peak and the thermometer's stillness, after each note 33 and when the motors go off */
        felt_owed = false;
        out->box.note = NOTE_FELT; attitude_felt(felt_first, &out->box.note_a, &out->box.note_b);
        felt_first = !in->sup->motors_on;
    }
    else if (fit_told.wait > 0u) { fit_told.wait--; }
    else if (in->sup->motors_on && (fit_told.owed || fabsf(in->att->misfit_learnt[0] - fit_told.was[0]) >= FIT_TELLS || fabsf(in->att->misfit_learnt[1] - fit_told.was[1]) >= FIT_TELLS)) { /* 2.8.0, CT-26 */
        fit_told.was[0] = in->att->misfit_learnt[0]; fit_told.was[1] = in->att->misfit_learnt[1]; fit_told.wait = FIT_TELLS_EVERY; fit_told.owed = false;
        out->box.note = NOTE_FIT; out->box.note_a = (int16_t)fw_round(1e4f * fit_told.was[0]); out->box.note_b = (int16_t)fw_round(1e4f * fit_told.was[1]);
    }
    c.moment = c.note = 0;
    control_balance_point(&out->balance_roll_cd, &out->balance_pitch_cd);
    out->n_events = n_events;
    memcpy(out->events, events, sizeof events);
}
