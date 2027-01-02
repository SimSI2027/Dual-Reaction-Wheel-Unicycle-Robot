/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Between the three files of the control law: control.c (balance, drive,
 * motor outputs), control_turn.c (heading and turns), control_zero.c (balance
 * point and calibration). Nobody else includes this. The public side is
 * modules.h; the derivation is docs/firmware/CONTROL.md.
 */
#ifndef CONTROL_PARTS_H
#define CONTROL_PARTS_H

#include "fw_math.h"

#include "joystick.h"
#include "modules.h"

#define DT       0.005f /* s, one tick */
#define FALL     68.0f  /* 1/s2: how fast the body falls sideways, data pack: w2r */
#define REACTION 0.75f  /* deg/s2 of roll per unit/s2 of A - B, data pack: kr */
#ifndef FW_APART
#define FW_APART          2.0f       /* units of A - B the wheels idle at (2.0.1: 20, 10 each, opposite ways; 2.0.3: hardly any more, the wheel's peak was made of it). A wheel near standstill has to be reversed for every small
                                         correction and its driver begins at nothing each time; apart, A - B grows by two pushes and shrinks by two wheels let run,
                                         and neither turns the body. 1.0.0 stood so on the robot (12 and 25) */
#endif

/* What one tick looks like to all three parts. Speeds are in reaction-wheel units (encoder counts / 20). */
typedef struct {
    const attitude_t *att;
    float opposed;          /* A - B: leans the body */
    float roll, roll_rate, opposed_calm; /* deg, deg/s, units: roll, its rate and A - B without the frame's ringing, 3 ticks late (control.c, CALM) */
    float common;           /* A + B: turns it */
    float drive;            /* drive wheel, counts per tick */
    float drive_calm;       /* the same, smoothed */
    bool  rolls;            /* a drive, or just after one: the heading is steered (control_turn.c) */
    bool  running;          /* the soft start is over */
    bool  run_started;      /* first tick of a run */
    bool  starts;           /* 3.1.2: the motors are on */
    int16_t found_cd;       /* 3.1.2: 0.01 deg from where it was believed to balance sideways: what the start has found */
    bool  in_hand;          /* 2.5.0: the start's first stage: he still holds it */
    bool  busy;             /* 2.5.0: the drive is at something of its own: back from a wall, the last centimetres to its place, the way home */
    bool  retreats;         /* 2.5.0: it rolls back from a wall it felt: a turn waits until it stands (it would roll back the way it then faces) */
    bool  goes;             /* 2.9.3: a drive by distance is under way: it makes its own wheels ready (control.c: go_ready), the dash's rule is not asked */
    float top;              /* 3.1.0: counts a tick: the top speed of the driving law that is chosen */
    float lean, lean_asked; /* 3.1.0: deg it leans sideways from where it balances, and the lean the law asks for (into a curve) */
    bool  arcs_may;         /* 3.1.0: a drive by distance rolls forward fast enough for a turn to be made as an arc (control_turn.c) */
    float arc_tan;          /* 3.8.0, set 9, a limit run: the tangent of the lean into an arc that was told (69 02 VV); 0: none */
    bool  arc_late;         /* ... and an arc that still waits for its speed has used up the drive's way: it goes round now, or not at all */
    float place_x, place_y, place_faces; /* 3.9.0, set 10: counts from home where the wheel stands, and home's direction, deg (the endless eight: control_turn.c) */
    bool  drive_waits;      /* 2.7.0: a drive is asked for and waits until the body faces its course: the law's own sweep comes sooner (control.c) */
    float aim;              /* 2.5.0: deg beside the course a drive steers to, back onto its line */
    joy_cmd_t joy;          /* what the joystick asks for */
    uint16_t features;
    const uint32_t *gain;
    const uint16_t *belt;   /* BELT_SLACK, BELT_STEP */
} view_t;

/* F3 event identifiers of this part (02-protocol). */
enum { EVENT_TURN_BEGUN = 4, EVENT_TURN_ENDED = 5, EVENT_CALIBRATION = 6 };
void control_event(uint8_t id, float a, float b, float c); /* rounded and limited to 16 bits */

/* control_turn.c: the change of A + B it wants, units/s per second. */
void  turn_init(void);
float turn_step(const view_t *v);
void  turn_abort(const view_t *v);      /* the motors went off */
bool  turn_held(float *turned, float *left); /* 2.7.0: once after a sweep that something held (a touch from the side): deg it had turned, deg still to go */
float turn_strayed(void);               /* deg the heading is off while the wheels steer in a drive */
float turn_beside(void);                /* 3.5.0: ... with its sign: + the body faces to the left of what it steers to */
bool  turn_firm(void);                  /* a burst: what it asks of A + B is worth reversing a motor for */
bool  turn_sweeps(void);                /* 3.1.2: the body sweeps round, or the sweep's push eases off */
bool  turn_full(void);                  /* 2.3.0: a fast drive has its wheels as fast as it may wind them: a motor is reversed for 5 units/s2 */
bool  turn_lets_down(void);             /* after a burst the wheels are let down: both turn the same way then */
void  turn_told(control_told_t *out);   /* its part of what a recording is told */
float turn_rolls(void);                 /* 2.3.0: counts a tick the turn wants the drive wheel to roll at meanwhile (variant 2); 0: it does not */
bool  turn_own(void);                   /* 2.5.0: the turn under way is the law's own, back onto the course: no command waits for it */
void  turn_course_by(float deg);        /* 2.5.0: the course moves by so much with no turn made for it: the drive that begins now steers there */
void  turn_ready_at(float at);          /* 3.1.2: standing, in this tick: bring the reaction wheels to just this of A + B */
float turn_pull(void);                  /* 3.1.2: units/s2 of A + B rolling forward winds them up by; positive: it pulls to the left */
bool  turn_pull_note(uint8_t *what, int16_t *a, int16_t *b); /* ... what a drive showed of it, once after it */
void  turn_calm_to(float to);          /* 2.7.0: standing, in this tick: let the reaction wheels down to this of A + B, either way */
bool  turn_eight(void);                 /* 3.9.0, set 10 (CT-69): the endless eight goes round */
uint8_t turn_eight_laps(void);
bool turn_eight_disc(float *x, float *y, float *reach); /* ... its crossing and how far it reaches from it, counts (false: no eight) */
bool turn_eight_over(void);            /* ... true once: it ended by itself */
float turn_eight_speed(void);          /* ... counts a tick it gets no faster than (0: no eight) */
bool turn_ring(void);                  /* 3.9.1, set 11 (CT-73): the ring goes round */
void turn_ring_leaves(void);           /* ... and is to leave where it next faces home */
bool turn_ring_stops(void);            /* ... it has left, and still turns out of its circle and brakes */
float turn_ring_speed(void);           /* ... counts a tick it is to roll at (0: no ring) */
float turn_eight_lean(float most);     /* ... deg the circle under way is told to lean (0: as its radius asks), `most` what the run allows */
bool  turn_calms(void);                 /* 2.5.0: standing, the reaction wheels are being brought to where the next drive has most of them */
void  turn_expects(float way);          /* 2.5.0: the next drive will be forward (+1) or backward (-1) */
float turn_winds(void);                 /* 2.5.0: +1: rolling forward speeds A + B up, -1: it slows them down (as learned) */
float turn_course(void);                /* 2.5.0: deg, the heading the run is to have */
bool  turn_readies(void);               /* 2.3.0: a drive lets its reaction wheels down before it rolls: the wheel waits */
void turn_owes_none(void);
uint8_t turn_arc_straight(void); /* 3.8.0, set 9: rounds are under way: 1 a straight at a crawl, 2 a straight getting fast again, 3 a half round; 0: none */
bool turn_arc_tight(void); /* 3.8.0: the arc under way goes round tighter than it was told, for the lean that was told */
bool turn_owes(void);        /* 3.3.0: part of an arc is still to be made on the spot */
void turn_drop(void);        /* 3.3.0: the turn that is asked for or under way makes way for a newer order; the course is where the body comes to rest */
bool turn_begin(int16_t tenths); /* a turn for the way home and the lab: as control_turn_by, but it ends no drive */
bool go_begin(int16_t quarters);    /* ... and a drive by distance the same way */
void control_turn_takes(float deg); /* 3.3.0: a turn was ordered: what it is not made in (a drive back, the way home) ends */
bool  turn_spent(void);                 /* drive variant 2: the reaction wheels have just what the stop will take; said once */
float turn_arc_rate(void);              /* 3.1.0: deg/s an arc's circle asks for; 0: no arc */
float turn_arc_left(void);              /* 3.8.0: deg the arc under way still has to go round; 360 for one of a full circle or more */
bool  turn_arc_next(void);              /* 3.8.0, set 9: another arc of the path waits for this one's end */
float turn_arc_radius(void);            /* 3.8.0: counts: the radius an arc is planned with (the one told, or the turning law's) */
float turn_arc_way(void);               /* 3.2.0: +1 the arc under way goes to the left, -1 to the right; 0: no arc */
uint8_t turn_planned(float *rate, float *rate1, float *rate2); /* 3.5.0, set 6: the arc under way is planned and the law steers it (0: no; 1: from this tick; 2: yes): the plan's turn rate ALG_AHEAD ticks ahead and its two derivatives */
bool  turn_arc_goes(void);              /* ... and it goes round: the wheel came to its speed, or the drive's way was used up waiting for it */
float turn_curve_rate(void);            /* deg/s the heading it steers to moves at: a curve */
void  turn_box(control_box_t *box);     /* its part of the black box's tick; takes what happens once */

/* 2.3.0: the laws aboard (control.c holds the choice). Variant 0 of each is 2.2.0's law, tick for tick. */
uint8_t variant_turn(void);
void  turn_law(uint8_t before, uint8_t now);   /* 2.9.0: the turning law was chosen (CT-27) */
uint8_t variant_drive(void);
float   drive_wall(void);               /* +1: the last drive ended at a wall ahead, -1: behind; 0: none since the last turn */
void    drive_wall_forget(void);

/* control_lab.c (3.1.0, F20): the lab. A run in which the robot goes through the sets of its hold by itself, measures each and keeps the best, and
   gives itself small known pushes. */
typedef struct {
    float pitch_rate, roll_rate; /* deg/s */
    float drive_cmd;             /* PWM: the drive's command of the tick before */
    float wheel;                 /* counts a tick: the drive wheel */
    bool  idle;                  /* it stands with nothing asked and nothing under way: an order may be given */
    bool  turning, going;        /* a turn that was asked for, a drive by distance: under way */
    bool  may;                   /* running, the stick released */
} lab_in_t;
/* 3.7.0 (F28, for room in flash and in the tick): the hold's sets that are left are 0 and 1 (the old law, without and with the hum: what the guard hands the robot to, and what
   the tests before 3.4.0 are of), 5 (3.4.0's ride), 7 (3.6.0's) and 8 (3.7.0's lean). 2, 3, 4 and 6 are gone (the owner, F28: "sets 5 and 7 stay tick for tick; every other set may
   go, but keep the old law the guard needs"), and the table of flags with them: what a set has follows from its number. */
extern uint8_t hold_now;               /* control.c: the set in use */
/* 3.8.0 (F29, for room in flash; the owner: "sets 5 and 7 may go, for room. Set 8 stays tick for tick as the way back. New behaviour is set 9"): the sets that are left
   are 0 and 1 (the old law), 8 (3.7.0's lean, tick for tick: algorithm/live/same.py) and 9 (3.8.0's). What was set 5's and set 7's is set 8's now, so the three questions
   below are one. The set is asked through a function that the compiler may take for the same all through one call of a function (it changes between two ticks only, by
   command 67 01 SS or at a start-up): what only sets 5 and 7 did then leaves the program by itself, 1.3 kB of it. */
uint8_t hold_is(void) __attribute__((const)); /* control_lab.c */
static inline bool set_rides(void) { return hold_is() >= 8u; }  /* the algorithm that always answers, brakes by leaning and ends an arc on its heading (3.2.0 to 3.4.0) */
static inline bool set_seven(void) { return hold_is() >= 8u; }  /* ... keeps room to catch itself, keeps its direction, every arc under the law (3.5.0, 3.6.0) */
static inline bool set_eight(void) { return hold_is() >= 8u; }  /* ... and leans (3.7.0) */
static inline bool set_nine(void)  { return hold_is() >= 9u; }  /* 3.8.0 (F29): the fence's ride: a strike is forgiven soon, the lean by the speed that is left, steering under the fall */
static inline bool set_ten(void)   { return hold_is() >= 10u; } /* 3.9.0 (F30): silk and long runs: a fence that doubts the heading by the gyro's zero, no push out of the calm, the plan's room in a limit run, circles that end on target, the endless eight */
static inline bool set_eleven(void) { return hold_is() >= 11u; } /* 3.9.1 (F32): the map and the ring: a knock and a stuck thermometer count in the fence's doubt, the owner's fix at home (6A) takes the doubt back, the ring */
/* 3.8.0 (F29): rules as dials (command 6C DD VV; the owner: "RULES AS DIALS, the first ten: one frame, RAM only, bounded as in F28-LOG section 18, back to normal at
   power-off"). A dial holds 0, "as built", or a value within its bounds (control.c: DIAL_RANGE); a stop's dial moves the number, never the rule. The last four are the
   landing, which the fence keeps the robot in: told once a flight, in steps of 5 cm from where the robot is let go. */
enum { DIAL_FORGIVES = 0, /* s until a strike of the guard is forgiven: 2 to 60 (set 8: 60; set 9: 4) */
       DIAL_STRAYS,       /* half swings before the guard gives the robot to the old law: 4 to 40 (12) */
       DIAL_CMD_TICKS,    /* tens of ticks the drive's command may be at its limit: 10 to 20 (10; a limit run under set 9: 20) */
       DIAL_PLAN_CMD,     /* hundreds of PWM a plan may count on: 60 to 70 (60) */
       DIAL_WHEELS,       /* units the reaction wheels' three stops are higher by: 10 or 20 (0) */
       DIAL_BURST,        /* A + B, a wheel each: where a turn's wind-up ends: 90 to 115 (100) */
       DIAL_KEEPS,        /* 1 + deg of lean the plan keeps the motor's room back for: 1 to 7 (5: 4 deg) */
       DIAL_SPRINT,       /* counts a tick the sprint plans: 8 to 50 (42 once it rides): from 38 on the rule, below it the speed a test pattern asks for */
       DIAL_ARC_TOP,      /* counts a tick an arc may plan: 46 to 60 (46) */
       DIAL_ARC_UP,       /* counts a tick per s an arc gains: 12 to 30 (12) */
       DIAL_WALL,         /* hundreds of PWM a wall that was felt is pushed with: 20 to 40 (20) */
       DIAL_LEAN,         /* deg a plan leans front to back outside a limit run: 8 to 16 (10.5); SF-1 follows 4 deg behind it, from its 15 up to 20 */
       DIAL_AHEAD, DIAL_BEHIND, DIAL_LEFT, DIAL_RIGHT, /* the landing, 5 cm each: ahead 20 to 200 (0: no fence), the others 4 to 100 */
       DIALS };
extern uint8_t dial[DIALS];
float dialled(uint8_t which, float built); /* the dial's value, or what is built where the dial is 0 (control_lab.c: one copy, not one at every use) */
void  lab_init(void);
bool  lab_begin(uint8_t program);
bool  lab_push_once(void);             /* 3.3.0: 67 00 02 in a drive by distance: one push */
void  lab_end(void);
bool  lab_on(void);
void  lab_step(const lab_in_t *in);
void  lab_push(float *drive_pwm, float *opposed_acc, float *common_acc);
bool  lab_note(uint8_t *what, int16_t *a, int16_t *b);

/* control_zero.c */
void  zero_init(void);
void  zero_step(const view_t *v, bool still_wanted); /* estimate, roll target, calibration; still_wanted: no drive, no turn */
void  zero_abort(void);
float zero_roll_target(void);           /* deg */
float zero_pitch_target(void);          /* deg */
uint16_t zero_flags(void);

static inline float towards(float x, float target, float step) { return x + clampf(target - x, step); }

#endif
