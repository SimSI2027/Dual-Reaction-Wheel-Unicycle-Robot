/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Numbers fixed by the specification (docs/firmware-spec). One place, so a
 * reviewer can check each against its requirement id. Nothing here is tunable
 * at run time: no gain or setting may weaken a safety rule (CT-16).
 */
#ifndef FW_DEFS_H
#define FW_DEFS_H

#include <stdbool.h>
#include <stdint.h>

#define FW_VERSION          380u   /* 3.8.0, settings page 4. (One digit a part; the app takes 200 to 399 for the open firmware, and tells any of them from the
                                      robot's own program, which shows no version there.) */
#define TICK_HZ             200u   /* TM-1: one control step per 5 ms */
#define TICKS_FROM_MS(ms)   ((uint32_t)(ms) / 5u)

/* Angles are in centi-degrees (0.01 deg), speeds in the data pack's units. */
#define CD(deg_x100)        ((int32_t)(deg_x100))

/* F2 mode byte (02-protocol). */
typedef enum {
    MODE_OFF = 0,        /* disarmed: motors off */
    MODE_STARTING = 1,   /* soft start: motors on, limited (CT-13) */
    MODE_RUNNING = 2,    /* balancing */
    MODE_FAULT_HOLD = 3, /* stopped by a rule; no start until still (SF-12) */
    MODE_HW_FAULT = 4    /* until power-off (SF-20) */
} fw_mode_t;

/* Reasons, settings page 4 field J (02-protocol). */
typedef enum {
    REASON_NONE = 0,
    REASON_TILT = 1,
    REASON_BATTERY = 2,
    REASON_FLY_SPEED = 3,
    REASON_FLY_CMD = 4,
    REASON_DRIVE_SPEED = 5,
    REASON_DRIVE_CMD = 6,
    REASON_LINK = 7,
    REASON_SENSOR = 8,
    REASON_WATCHDOG = 9,
    REASON_LATE = 10,
    REASON_HELD = 11,
    REASON_START_POSTURE = 20,
    REASON_START_MOVING = 21,
    REASON_START_WHEEL = 22,
    REASON_START_BATTERY = 23,
    REASON_START_UNSETTLED = 24,
    REASON_START_SAVING = 25,
    REASON_START_NO_LINK = 26,
    REASON_START_HW_FAULT = 27,
    REASON_START_TRIAL = 28
} fw_reason_t;

/* F3 event numbers beyond the supervisor's (02-protocol, "F3"). */
#define EVENT_SETTINGS  7
#define EVENT_COMMAND   8
#define SETTINGS_EVENT_TAKEN    1
#define SETTINGS_EVENT_REFUSED  2
#define SETTINGS_EVENT_SAVED    3
#define SETTINGS_EVENT_FAILED   4
#define SETTINGS_EVENT_DEFAULTS 5

/* Flags (02-protocol). Page 4 shows only FLAGS_V1_MASK; F2 carries all. */
#define FLAG_SAVED_IN_USE     1u
#define FLAG_NO_SAVED_BLOCK   2u
#define FLAG_UNSAVED_CHANGES  4u
#define FLAG_WATCHDOG_RESET   8u
#define FLAG_CAL_REFUSED      16u
#define FLAG_TURNING          32u
#define FLAG_CALIBRATING      64u
#define FLAG_CMD_REFUSED      128u
#define FLAG_HW_FAULT         256u
#define FLAG_INTERNAL_CLOCK   512u
#define FLAG_TRIAL            1024u
#define FLAG_ROLLED_BACK      2048u
#define FLAG_BUMPED           4096u /* 2.3.0: a drive ended by itself, at a wall or with its reaction wheels spent; until the stick is released */
#define FLAG_HOMING           16384u /* 2.5.0: it is on its way home (command 64): a turn, a drive, a turn, and the last centimetres; 2.7.0: or it drives by distance (command 65) */
#define FLAG_LINK_HELD        32768u /* 2.9.1: the link was lost in this run (SF-6): every order was ended, it holds its place; until 5 s after the link is back */
#define FLAG_BOX_WAITS        8192u /* 2.4.0: the black box of the last run has not been fetched whole yet (it is kept until the next run begins) */
#define FLAGS_V1_MASK         31u   /* what a 1.x app accepts on page 4 */

/* Output limits (HW-4, HW-5). */
#define FLY_CMD_MAX           3500
#define DRIVE_CMD_MAX         6000
#define DRIVE_CMD_FULL        7200   /* 3.8.0 (the owner, F29): all of it, in a limit run under set 9 only */
#define DRIVE_CMD_CATCH       7000   /* 3.6.0 (the owner, F27): of 7,200, only to catch a fall and only under the hold's set 7 (CT-54) */

/* SF-1 tilt. */
#define SF1_TILT_CD           1500   /* more than 15.00 deg from the zeros */
#define SF1_TICKS             6
/* 3.4.0 (the owner's approval, F25, 2026-12-29: "20 degrees front to back ONLY while it brakes (rolling one way, leaning the other); 15 degrees everywhere else and always
 * sideways"). Why: a robot that rolls one way and leans the other has the wheel's whole way down and up again to catch itself with; full power catches the fitted robot from
 * 36 deg at 0.5 m/s and the weakest of 24 from 29 (docs/firmware/history/FLIGHT-9-LOG.md), where 15 deg is too late for one that rolls the way it leans. */
#define SF1_BRAKE_CD          2000   /* front to back, while the drive wheel rolls at SF1_BRAKE_DRIVE or more against the lean, and the run is past its start */
#define SF1_BRAKE_DRIVE       3      /* counts a tick: 0.04 m/s */
#define SF1_BRAKE_FROM        200    /* ticks since the motors came on: a body that tips as they come on is no brake (the data pack's u9b-00: R1) */
/* 3.7.0 (the owner's approval, F28, 2026-12-30: "LIMIT RUNS only, told by one new frame, RAM only, over at the end of the run: the robot's lean stop at 30 degrees front to
 * back and 25 sideways"). In a limit run (command 69) the robot is to find where it can no longer catch itself: beyond these it has fallen, and its motors go off as ever. */
#define SF1_LIMIT_PITCH_CD    3000
#define SF1_LIMIT_ROLL_CD     2500
/* SF-2 battery. */
#define SF2_STOP_MV           22200
#define SF2_TICKS             1000
#define SF2_WARN_MV           22900
/* SF-3 flywheel speed. */
/* 2.0.1, decision CD-22 (F3-LOG): from what the motors were measured to do, not from caution. Recorded: 113 units, the holding command a straight
   line up to there, and at 100 the motors pushed as hard as at 40. Were 85, 72 and 60.
   2.9.2 (the owner's decision, F16, 2026-12-27): each stop 20 higher, 110 for 1 s, 120 for 0.5 s, 130 at once (were 90, 100 and 110). The control
   law asks a wheel for less from 100 on and for nothing more at 115 (control.c). What the motors still do up there: data pack, results/wheels-high.md. */
#define SF3_FAST              130    /* at once: beyond what the law can reach by itself */
#define SF3_FAST_TICKS        5
#define SF3_HIGH              120    /* above where the law stops asking: half a second there is a wheel it no longer holds */
#define SF3_HIGH_TICKS        100
#define SF3_LIMIT_FAST        150    /* 3.8.0 (the owner, F29): in a limit run under set 9, at once ... */
#define SF3_LIMIT_HIGH        135    /* ... and for half a second */
#define SF3_LONG              110    /* S7: the control law holds a runaway wheel just below SF3_HIGH */
#define SF3_LONG_TICKS        200    /* 1 s (owner's decision Q26, 2026-12-16; was 2 s), counted up at or above, down below */
/* SF-4 flywheel command at its limit. */
#define SF4_TICKS             60
/* SF-5 drive wheel. */
/* 3.0.0 (the owner's approval, F19, 2026-12-28: "SF-5's drive wheel stop may rise from 25 to at most 45 counts a tick (for 100 ticks) and from 40 to at most
   60 (for 10), so that it can drive up to about 0.5 m/s"): 38 and 55, where every version before had 25 and 40. Not the 45 and 60 he allows: the
   drives are planned at 25 counts a tick now (control.c, DRIVE_FAST; faster ones fell in simulation), and a stop sits 13 above its plan as it did.
   3.1.0 (the owner's approval, F20, the same day: "SF-5 may go up to 60 counts a tick (100 ticks) and 80 (10 ticks), for up to about 0.6 m/s"): 52 and 70.
   The sprint plans 38 (control.c, DRIVE_SPRINT; 42 fell forward in simulation with the drive's command at its end), and a stop sits 14 above it. */
#define SF5_FAST              70     /* above */
#define SF5_FAST_TICKS        10
#define SF5_HIGH              52     /* above */
#define SF5_HIGH_TICKS        100
/* 3.7.0 (the owner's decision, F28, 2026-12-31: "In LIMIT RUNS only, told and ended like the lean stop there: SF-5's limits go from above 70 counts a tick for
   10 ticks to above 95 for 10, and from above 52 for 100 ticks to above 70 for 100. In simulation 55 of 70 break-offs of flight 12's run B were this stop: we
   would have measured our rule, not the robot. Everywhere else SF-5 stays as it is.") A limit run is to show where the BODY can no longer be caught. At
   7,000 the motor holds about 70 counts a tick (0.93 m/s), so on the floor these are beyond what the wheel does for long; a wheel in the air passes them. */
#define SF5_LIMIT_FAST        95     /* above, for SF5_FAST_TICKS */
#define SF5_LIMIT_HIGH        70     /* above, for SF5_HIGH_TICKS */
#define SF5_CMD_TICKS         100
/* Third clause (owner's decision Q29, 2026-12-16): the motor works hard and the body stays where it is. A weak motor in the air
 * tops out below SF5_HIGH, and its command dips below the limit now and then. */
#define SF5_EFFORT            5000   /* at or above, either way */
#define SF5_EFFORT_PITCH_CD   100    /* pitch within 1.00 deg of where the stretch began */
#define SF5_EFFORT_TICKS      200    /* 1 s in a row */
#define SF5_EFFORT_LEAN_CD    250    /* S11: told to drive, with 2.50 deg of lean into the work: a carpet, not the air. Simulated: 2.8 or more there */
#define SF5_EFFORT_GRACE      200    /* ... and for 1 s after it was told to */
/* SF-21 (S7): a drive wheel that changes speed must tilt the body. One count a tick of the wheel gives the body 7 deg/s the
   other way, a lean adds what gravity does to it (the data pack's plant); both fade with 0.2 s, and so does what is measured. */
#define SF21_PUSH_CD_S        700    /* 0.01 deg/s per count a tick */
#define SF21_FADE_TICKS       40
#define SF21_EXPECTED_CD_S    7000   /* from 70 deg/s on it says something */
#define SF21_ANSWER_PERCENT   20     /* less of it than this is no answer */
#define SF21_TICKS            12     /* 60 ms; the recorded runs never had more than 5 */
/* SF-6 dead-man, SF-7 held direction. */
#define SF6_LINK_TICKS        200    /* 1.0 s (2.2.0; 3.0 s before): the app's frames come 0.2 to 0.44 s apart in every recorded run. 2.9.1: the link then
                                       counts as lost: every order ends, it holds its place and balances on (the owner's approval, 2026-12-26) */
#define SF6_OFF_TICKS         12600  /* 63 s without a valid frame: motors off, reason 7 (60 s, and the 3 s in which the app says so aloud: the board has no buzzer) */
#define SF6_TOLD_TICKS        1000   /* FLAG_LINK_HELD stays for 5 s after the link is back: the app sees it in the first status it reads */
#define SF7_HOLD_TICKS        120    /* 0.6 s */
/* SF-8 angle sensor. */
#define SF8_MISSING_TICKS     4
#define SF8_FROZEN_SAMPLES    20
#define SF8_JUMP_CD           1000   /* more than 10.00 deg between samples */
#define SF8_STEP_COUNTS       2460   /* S7: 150 deg/s from one sample to the next is no sample. Recorded: at most 39 */
#define SF8_WINDOW_TICKS      200    /* S7: more than ... */
#define SF8_WINDOW_MAX        20     /* ... 10 % bad ticks within the last second */
/* SF-9 late step. */
#define SF9_START_LATE_US     2500
#define SF9_DURATION_US       4000
#define SF9_TIMES             3
/* SF-12 fault hold, also "lying still for 2 s" (SF-16, SF-19). */
#define STILL_ANGLE_CD        100
#define STILL_WHEEL           3      /* below */
#define STILL_TICKS           400
/* SF-13 start checks. */
/* 2.4.0, the owner's order F8: he lifts it and lets go, nothing else. A start that cannot be taken yet is not refused: the robot waits, up to
   START_WAIT_TICKS, and takes the first tick in which it can be caught. That is judged by lean and speed together: where a free body is heading, its lean plus
   its speed times the time it falls e-fold in (0.12 s sideways, 0.14 s front to back). Flight 1: the rule "within 3 deg over half a second" refused 4 starts of
   6, each sent while he was still raising it. Until 2.3.0: 4 and 5 deg of lean, 3 deg in 0.5 s, 1.5 deg in 0.1 s, every wheel below 3, and no waiting. */
#define START_NEAR_ROLL_CD    550    /* heading for within 5.50 deg sideways of where it balanced last (3.1.2; until then 5.00 of the zero): what the wheels can catch (F6-LOG, B2) */
#define START_NEAR_PITCH_CD   500    /* ... and front to back */
#define START_HEAD_ROLL_X10   12     /* tenths: lean + this x what it moved in the last 0.1 s */
#define START_HEAD_PITCH_X10  14
#define START_FAR_CD          800    /* and itself no further than 8.00 deg off, whatever it is heading for */
#define START_RATE_CD         400    /* and slower than 40 deg/s: less than 4.00 deg ... (a free body 5 deg off that is heading for its zero has 41) */
#define START_RATE_TICKS      20     /* ... over the last 0.1 s */
#define START_WHEEL           8      /* every wheel below this: one that still coasts, or a tyre that rolls as he raises it, is nothing a person feels */
#define START_WAIT_TICKS      2000   /* 10 s: so long a start waits for posture, motion and wheels; then it is refused with what was missing */
#define START_BATTERY_MV      23000
#define USB_ONLY_MV           6000   /* HW-8 */
#define START_UPTIME_TICKS    1000   /* 5 s since power-on */
#define START_LINK_TICKS      200    /* a valid frame within the last 1.0 s */
/* CT-13 and SF-14: the held start (2.2.0, the owner's order F6; F6-LOG part B). The motors come on in his hands, gently; the catch
   begins when the body falls; hands that only moved it show in what the wheels' push did not do. Nothing here uses what the robot
   weighs or how strong its wheels are: the simulated robots differ by a factor of two in both, and so may his after a rebuild. */
#define SOFT_RAMP_TICKS       50     /* 0.25 s: the authority's ramp (default) */
#define HELD_MOST_TICKS       2000   /* 10 s to get to Running, then SF-14 ends the start; 0: built without the held start (easy_start.py --way 1) */
#define HELD_OPPOSED_X2       24     /* |A - B| in the hand: 12 each, so that the catch has nearly the wheels' whole range. At half of it the target gives way */
#define HELD_DRIVE            8      /* the drive wheel in the hand, counts per tick */
#define HELD_RATE_TICKS       8      /* a rate is the change of the angle over so many ticks: the frame rings, and a shorter look hears it */
#define HELD_FALLS_CDS        900    /* it falls: 9 deg/s away from the zero (his hands: 7 deg/s, 19 times of 20), ... */
#define HELD_FASTER_CDS       200    /* ... 2 deg/s more than 40 ms before, ... */
#define HELD_FALLS_TICKS      3      /* ... three ticks in a row */
#define HELD_LOOK_TICKS       20     /* hands in the catch: over 0.1 s ... */
#define HELD_PUSH_X2          30     /* ... the wheels changed by so much, 15 each, ... */
#define HELD_STILL_CD         30     /* ... and in that time it went no further than 0.3 deg, there and back (a catch turns it round) ... */
#define HELD_STAYS_CDS        600    /* ... at less than 6 deg/s: their push went into hands; */
#define HELD_WEIGHT_X2        9      /* ... not counting what gravity takes: 9 for each degree of lean in 0.1 s (control_parts.h: FALL / REACTION = 91 units/s2 per degree) */
#define HELD_NEAR_PUSH_X2     40     /* or, within HELD_OFF_CD of the zero: they changed by so much, 20 each, and it moved less than ... */
#define HELD_NEAR_STILL_CD    40     /* ... 0.4 deg, however fast: there gravity is too weak to have taken that push; */
#define HELD_ANSWER_CDS       500    /* ... and with either, its speed changed by less than 5 deg/s in that time: a free body answers such a push by 10 and more; */
#define HELD_BACK_TICKS       6      /* ... for so many ticks in a row */
#define HELD_OFF_CD           150    /* upright again: within 1.5 deg of the zero */
#define HELD_AGAIN_TICKS      100    /* for 0.5 s after hands were felt in a catch, the next one needs twice the fall: hands that did it once do it again */
#define HELD_QUIET_TICKS      60     /* for 0.3 s after the ramp, no wheel has been at half its bound, and it is within ... */
#define HELD_QUIET_ROLL_CD    75     /* ... 0.75 deg of its zero sideways and ... */
#define HELD_QUIET_PITCH_CD   100    /* ... 1 deg front to back, where the law's own target may be (control.c, START_PITCH): it may stand by itself; the catch's law tries */
#define HELD_TRY_TICKS        300    /* the same once the law has given way: 1.5 s within HELD_OFF_CD, the wheels within three quarters of their bounds */
#define HELD_TRY_PITCH_CD     200    /* ... and within 2 deg front to back: a free robot rocks 0.6 deg about a point up to 1 deg off there, on a drive wheel that sticks */
#define HELD_LAST_TICKS       200    /* 1 s before the start is given up it is tried once more, within HELD_OFF_CD, |A - B| under 35 and the drive wheel within its 8 */
#define HELD_GOOD_TICKS       60     /* 0.3 s upright again and no hands felt: it runs */
#define HELD_SETTLE_TICKS     60     /* 0.3 s for the wheels to come back within the bounds of the hand; then, beyond ... */
#define SF14_OPPOSED_X2       70     /* ... |A - B| 70, 35 each, or ... */
#define SF14_DRIVE            15     /* ... the drive wheel at more than 15, the law has lost them: hands on a wheel, the drive wheel in the air */
/* 3.1.2 (F22, the owner: "the firmware must take a balance point up to 4 degrees from the stored one sideways, at the start as well, by itself"). A weight on one
   side moves it, and no hand says so. A body that is let go does: it falls away from where it balances, by gravity's 68 (deg/s2) for each degree of lean, and
   what the wheels have pushed meanwhile is known. That is read as the catch begins; a reading more than BALANCE_SURE from where the balance was believed is taken,
   up to BALANCE_REACH from the stored zero, and the start and SF-1 go by it. A body that nobody has to hold for HELD_TRY_TICKS stands at its balance point. */
#define BALANCE_REACH_CD      450
#ifndef BALANCE_SURE_CD
#define BALANCE_SURE_CD       150
#endif
#define BALANCE_FALL          68     /* control_parts.h, FALL */
#define HELD_PAST             (HELD_LOOK_TICKS + HELD_RATE_TICKS + 1)
/* SF-20 sensor health with the motors off. */
#define SF20_WINDOW_TICKS     200
#define SF20_MAX_LATE         20     /* more than 10 % late: hardware fault */
/* "Lying": further than this from the zeros (QUESTIONS Q6). */
#define LYING_CD              1500

#endif
