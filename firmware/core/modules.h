/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Interfaces of the modules that are still to be written (docs/firmware/
 * WORKPLAN.md names the task for each). They are fixed here so that the tick
 * (fw_tick.c) can be read and type-checked today, and so that each module can
 * be written and tested alone. All of them are portable: integers and
 * single-precision floats, no hardware, no heap, one static state each with an
 * *_init() that resets it (the model tests start many runs in one process).
 */
#ifndef FW_MODULES_H
#define FW_MODULES_H

#include "fw_defs.h"
#include "proto_parser.h"
#include "supervisor.h"

/* ---- settings (CT-16 to CT-18): 15 gains, the zeros, the drive belt, the features; RAM copy in use ---- */
#define SETTINGS_GAINS 15
#define SETTINGS_BELT  2
enum { BELT_SLACK, BELT_STEP };      /* 0.1 counts; PWM per tick (page 6) */
typedef struct {
    uint32_t gain[SETTINGS_GAINS];   /* pages 1 to 3, five per page */
    int16_t  zero_roll_cd, zero_pitch_cd;
    uint16_t belt[SETTINGS_BELT];    /* page 6: the drive belt's slack, the smooth push */
    uint16_t features;               /* bit 0 balance-point estimate, 1 heading hold, 2 common-speed bleed */
} settings_t;
void            settings_init(void);                                     /* the built-in values become those in use */
void            settings_defaults(settings_t *s);                        /* built-in gains, factory zeros 3.00 and 1.00 */
void            settings_bounds(uint8_t slot, uint32_t *lo, uint32_t *hi, uint32_t *def);
void            settings_belt_bounds(uint8_t slot, uint32_t *lo, uint32_t *hi, uint32_t *def);
bool            settings_in_bounds(const settings_t *s);                 /* every value within its slot's bounds, zeros in range */
const settings_t *settings_get(void);
bool            settings_set_gain(uint8_t slot, uint32_t value);         /* false: outside that slot's bounds, nothing changed */
bool            settings_set_zeros(int16_t roll_cd, int16_t pitch_cd);
bool            settings_set_features(uint16_t features);                /* bits 0 to 2 */
void            settings_factory(void);                                  /* command 32: gains, belt and zeros back, features kept */
bool            settings_apply(const settings_t *s);                     /* a whole saved record; false: out of bounds */

/* ---- attitude (CT-2 to CT-4): raw gyro and accelerometer in, angles out ---- */
#define GYRO_COUNTS_PER_DEG_S 16.4f
#define TEMP_RAW_PER_DEGREE   340.0f /* datasheet: degrees C = raw / 340 + 36.53 */
typedef struct {
    int32_t roll_cd, pitch_cd;       /* data-pack conventions: roll within +-90, pitch over the full circle */
    int32_t heading_cd;              /* unwrapped; left = growing */
    float   roll_deg, pitch_deg, heading_deg;      /* the same, for the control law */
    float   roll_rate, pitch_rate, turn_rate;      /* deg/s: how fast those three change; near upright only */
    float   rate_roll, rate_pitch, rate_yaw; /* counts, 16.4 per deg/s, bias-corrected, body axes (telemetry) */
    bool    settled;                 /* filter converged and gyro bias measured since power-on */
    float   misfit_learnt[2];        /* 2.8.0 (CT-26), rad: what the filter learnt of the sensor's misfit on top of board_config.h's: about the roll axis, the pitch axis */
} attitude_t;
typedef struct {                     /* from board_config.h: O5, O6 */
    uint8_t roll_axis, pitch_axis;   /* sensor axis (0 x, 1 y, 2 z) about which the body rolls, pitches */
    int8_t  roll_sign, pitch_sign;   /* +1: that axis' gyro reads positive while the angle grows */
    float   metres_per_count;        /* way over the floor per count of the drive encoder */
    float   height;                  /* m, of the sensor above the floor: it swings with the body */
    float   misfit_roll, misfit_pitch; /* rad: how much further left, forward the accelerometer says the gyro's own upright leans (2.0.3) */
} attitude_config_t;
void attitude_configure(const attitude_config_t *c); /* once, before the first tick; attitude_init() keeps it */
void attitude_init(void);
#define GYRO_SCALE_STEPS 4000.0f                      /* CT-33: command 66's two bytes are in steps of 1/4000, 0.025 per cent: up to 3.2 per cent either way */
void attitude_scale_set(int8_t left, int8_t right);  /* CT-33 (2.9.3): the gyro's scale as calibrated, turning to the left and to the right; RAM */
bool attitude_scale_known(void);
void attitude_zero_told(int16_t *rate, int16_t *warmth); /* 3.7.0, note 33: the zero about the vertical in use (0.001 deg/s) and the sensor's temperature (0.01 deg C) */
int8_t attitude_scale(int right);
void attitude_curves(bool on);                         /* 3.1.0, from the control law: it steers a curve or an arc (the roll then counts with the push towards the middle) */
void attitude_forward(bool on);                        /* 3.6.0 (CT-53), from the control law: the hold's set keeps the direction by the line against the temperature, and through the hands */
void attitude_forward_ten(bool on);                    /* 3.9.0 (CT-67), set 10: the zero goes with the warmth from the first run on; a rest that a knock moved begins the line again */
void attitude_forward_eleven(bool on, bool free);      /* 3.9.1 (CT-71), set 11: a knock and a thermometer that does not move count; free: the hands have let go for a second */
uint8_t attitude_zero_lost(void);                      /* ... 1: a knock stands, 2: the thermometer does not move; 0: neither, or another set */
bool attitude_knocked(void);                           /* ... a knock stands, whatever the set: a lower set is refused */
void attitude_zero_forgiven(void);                     /* ... the owner's fix at home (command 6A) forgives the knock */
void attitude_felt(bool start, int16_t *peak, int16_t *still); /* ... note 38: 0.01 g the accelerometer felt at most, samples the thermometer's raw reading stood at most, since the last note (start: between motors-on and free flight) */
float attitude_zero_unsure(void);                      /* ... and how far off the zero may be now, deg/s: what the fence's doubt of the heading grows by */
void attitude_heading_held(bool held);               /* from the control law: standing, no turn, the floor holds the body */
void attitude_temperature(int16_t raw);               /* the sensor's own, every tick, before attitude_update(): TEMP_RAW_PER_DEGREE a degree */
void attitude_update(const int16_t gyro[3], const int16_t accel[3], int16_t enc_drive, bool sample_new, bool motors_on, attitude_t *out);

/* ---- control (CT-5 to CT-15): balance, drive, heading, turns, balance point, calibration ---- */
typedef struct {
    const attitude_t *att;
    int16_t enc_fly_a, enc_fly_b;    /* raw counts this tick (20 per flywheel unit) */
    int16_t enc_drive;
    const sup_out_t *sup;            /* mode, soft-start authority, opposed bound, held direction */
    uint16_t battery_mv;             /* 3.8.0 (F29): as SF-2 reads it; below 15 V it is not a battery (the plan then counts on 24 V) */
} control_in_t;
/* What the law wanted in one tick, for the black box (2.3.0, PR-22). Read only. */
typedef struct {
    uint8_t phase;                   /* as control_told_t's */
    bool    bumped, retreats, firm;  /* a wall is felt; it rolls back from it; the full law, not the calm one */
    int16_t want_a, want_b;          /* units/s2: the acceleration asked of the reaction wheels A and B in this tick, the lab's own push with it (3.3.0: exact; until 3.2.0 A + B and A - B in turn) */
    int16_t plan_speed_q;            /* 0.25 counts a tick: the drive's planned speed */
    int16_t to_go_deg;               /* deg to the heading it holds or is to reach */
    uint8_t moment, moment_sub;      /* not 0: a moment worth keeping begins in this tick (BB_KIND_), and the variant it is made with */
    uint8_t turn_variant, drive_variant;
    int16_t behind;                  /* counts the drive wheel is behind its plan in a drive (it forgets in a second): a wall is felt from this */
    int16_t steering_x100;           /* what the law has learned of how rolling turns the body: A + B units/s2 per count a tick, in hundredths */
    uint8_t note;                    /* not 0: something to tell the app in this tick (NOTE_), with note_a and note_b */
    int16_t note_a, note_b;
} control_box_t;
typedef struct {
    int32_t  fly_a, fly_b, drive;    /* commands; the supervisor's gate has the last word */
    bool     not_finite;             /* SF-22: the attitude or the law holds a number that is none; commands 0, the law starts afresh */
    uint16_t flags;                  /* FLAG_TURNING, FLAG_CALIBRATING, FLAG_CAL_REFUSED */
    int16_t  balance_roll_cd, balance_pitch_cd; /* CT-14, reported in F2 */
    uint8_t  n_events;               /* F3 events 4 to 6 (turns, calibration) */
    sup_event_t events[2];
    control_box_t box;               /* 2.3.0: what the law wanted in this tick, for the black box; nothing acts on it */
    bool     swept;                  /* 2.3.0: a sweep turns the body, or the law rolls back from a wall, or did 0.3 s ago (for SF-21) */
} control_out_t;
void control_init(void);
void control_step(const control_in_t *in, control_out_t *out);
bool control_turn_by(int16_t tenths_of_degree);   /* command 10; false = not taken */
bool control_turn_end(void);                      /* command 11 */
bool control_home(void);                          /* 2.5.0, command 64: come home; false = not now */
bool control_go(int16_t quarter_turns);           /* 2.7.0, command 65: drive so many quarter turns of the drive wheel along the course (back: negative); false = not now */
bool control_calibrate(void);                     /* C1, command 20 */
int16_t control_balances_at(void);                /* 3.1.2: 0.01 deg, where the body balanced last sideways, within BALANCE_REACH_CD of the stored zero; that zero until a run has shown it */
bool control_turning(void);                       /* a turn by angle or a burst is in progress */
bool control_arcs(void);                          /* 3.1.0: an arc is under way: a turn that was asked for while a drive by distance rolled */
#define HOLD_SETS 12 /* 3.9.1: 11 the map and the ring (after switch-on; the owner, F32: "New behaviour is set 11; set 10 stays tick for tick"); 3.9.0: 10 silk (the owner, F30: "Set 9 stays tick for tick as the way back ... New behaviour is set 10");
                        until 3.9.0 it read: 10 silk (after switch-on; the owner, F30: "Set 9 stays tick for tick as the way back ... New behaviour is set 10"); 3.8.0: 9 the one that
                        leans by the speed that is left; 8 (3.7.0) the one that leans, tick for tick as it was: the way back; 0 and 1
                        the old law without and with the hum. 2, 3, 4 and 6 went with 3.7.0, 5 and 7 with 3.8.0 (the owner, F29: "sets 5 and 7 may go, for room"): refused */
#define HOLD_ARE  0xF03u /* bit SS: 67 01 SS is taken */
bool control_seven(void);
int32_t control_drive_limit(void); /* 3.6.0 (CT-54): the drive command's limit of the last tick: DRIVE_CMD_MAX, and under set 7 up to DRIVE_CMD_CATCH while it catches a fall */                          /* 3.6.0: the hold's set is one that keeps room to catch itself and keeps its direction (7) */
bool control_hold_choose(uint8_t set);            /* 3.1.0, command 67 01 SS: the set of the standing wheel's hold, 0 to HOLD_SETS - 1; RAM */
bool control_answers(void);     /* 3.3.0: the set in use is the one that always answers */
bool control_laws(void);        /* 3.5.0: ... and whose arcs are planned and steered by the law of sideways and round together (set 6) */
bool control_rides(void);       /* 3.4.0: ... and brakes by leaning back, and turns under the algorithm (set 5) */
uint8_t control_hold(void);
bool control_alg_failed(void);                     /* 3.2.0: once after the old law had to take the robot back from the algorithm */
bool control_limit_run(uint8_t what, uint8_t value); /* 3.7.0, command 69 KK VV: the limit run. 00 00 ends it; 01 VV the planned lean front to back, 8 to 26 deg; 02 VV into an arc, 8 to 22 deg;
                                                        03 VV a tip sideways on the spot, 0.5 to 10.0 deg in tenths. RAM, over with the run; only under set 8 */
bool control_limit_on(void);                         /* ... one is under way: SF-1 is at 30 deg front to back and 25 sideways, and a plan may count on DRIVE_CMD_CATCH */
void control_pwm_told(uint8_t khz, bool changed);    /* 3.7.0, command 6B: the drive's PWM rate was told (note 32); changed: its strength is learnt again */
bool control_lab_on(void);
bool control_truth(uint8_t which, int16_t value);   /* 3.9.1 (set 11), command 6A: the true place and heading, in three frames (0: cm ahead of home, 1: cm to its left, 2: 0.1 deg from home's direction); RAM only, bounded, blended in */
bool control_dial(uint8_t which, uint8_t value);     /* 3.8.0, command 6C DD VV: a rule as a dial, or a side of the landing; FF FF: every rule as built again (the landing stays). RAM */
uint8_t control_dial_is(uint8_t which);              /* what a dial holds (0: as built) */
void control_stops(uint8_t out[3]);                  /* 3.8.0: what the stops go by in this tick (sf_sample_t): [0] tens of ticks for a drive at its limit, [1] units the reaction
                                                        wheels' stops are higher by (bit 7: a limit run under set 9), [2] deg of SF-1 front to back; each 0: as built */
bool control_alg_locked(void);                     /* ... and it did so often in this run that the old law keeps the robot until the run ends */
enum { LAB_END = 0, LAB_ALL = 1, LAB_PUSHES = 2, LAB_SETS = 3, LAB_ORDERS = 4 };
bool control_arc_radius(uint8_t cm);              /* 3.1.0, command 67 02 RR: the radius of the arcs to come, 12 to 60 cm, 0: the turning law's; 45 and wider at any time, a tighter one only after the one before held */
bool control_lab(uint8_t program);                /* 3.1.0, command 67 00 PP: the lab: 0 ends it, 1 the sets and the pushes, 2 the pushes and the random orders, 3 the sets alone, 4 the random orders alone; false = not now */
bool control_calibrating(void);
void control_balance_point(int16_t *roll_cd, int16_t *pitch_cd); /* CT-14, kept between runs; command 24 */
/* What the law has learned and what it is about, for a recording (PR-19, the frame of kind 3): codes, each in its field's own unit. Read only: nothing acts on it. */
typedef struct {
    uint8_t phase;                   /* heading and turns: 0 holding, 1 a burst, 2 coasting after it, 3 its let-down; 4 planning, 5 winding up, 6 sweeping, 7 easing, 8 letting down, 9 the last degrees */
    uint8_t asked;                   /* bits: 8 a turn by angle, 4 a turn by key, 2 a drive is steered, 1 the burst is the heading hold's */
    uint8_t age;                     /* 0.1 s in this phase; 63: longer */
    uint8_t sweeps;                  /* sweeps and bursts of this turn so far; 7: more */
    int16_t to_go;                   /* 0.1 deg from where it faces to the heading it holds or is to reach */
    int16_t plan_common;             /* units: A + B as planned */
    int16_t plan_speed;              /* 0.1 counts a tick: the drive's planned speed, forward positive */
    uint8_t grip;                    /* 1/80: how much more than the model's this floor takes in a sweep */
    uint8_t creep;                   /* 1/40: how much more than the model's the body creeps while the wheels wind up or are let down */
    uint8_t stop_cost;               /* 0.03: what a stop costs the wheels, against what it should */
    uint8_t gentle;                  /* 1/15: how much slower than planned the wheels are wound up and let down */
    uint8_t strength;                /* 0.01 above 0.5: the drive motor's strength, 1 = the model's */
    uint8_t steering;                /* 0.1 units/s2 of A + B for each count a tick the drive wheel rolls */
    uint8_t tyre;                    /* 0.1: how much more than expected the tyre resists rolling */
} control_told_t;
void control_told(control_told_t *out);
/* 2.3.0 (PR-23): which of the turning and the driving laws aboard is used; RAM only, back to 0 at power-on. Taken with the motors off, or
   while it stands between two moves. false: not now, or no such variant. */
#define TURN_VARIANTS  4u            /* 2.5.0: 0 soft (the standard), 1 brisk, 2 and 3 as 1. (2.4.0: kept; rolling; soft; soft and rolling. 2.3.0: wound up; at once; rolling; kept) */
#define DRIVE_VARIANTS 4u            /* 0 a walk (8 counts a tick), 1 a dash (2.4.0; 2.3.0: a stride), 2 a run that holds its line, 3 a run that keeps its speed */
bool control_choose(uint8_t turn_variant, uint8_t drive_variant);
void control_variants(uint8_t *turn_variant, uint8_t *drive_variant);

/* ---- commands (02-protocol): what each valid frame does, and when it is refused (PR-11, PR-12) ---- */
#define COMMANDS_MAX_EVENTS 8
#define PAGE_ALL_FLAGS      5u       /* PR-17: reached by command 60 only */
#define PAGE_BELT           6u       /* PR-18: reached by command 61 only */
#define SAVE_MIN_TICKS      2000u    /* ST-4: at most one save in 10 s */
#define ADOPT_MIN_RUN_TICKS 2000u    /* command 24: after a run of at least 10 s */
typedef struct {
    uint8_t  page;                   /* 1 to 6, shown in the status line (PR-14, PR-17, PR-18) */
    uint8_t  fast;                   /* PR-19: FAST_OFF, FAST_50 or FAST_25 */
    bool     flags_asked;            /* a command 60 came, at flags_tick */
    uint32_t flags_tick;
    uint16_t flags;                  /* FLAG_CMD_REFUSED */
    uint16_t reset_request;          /* 0, or the word for the backup register (update mode); acted on by the main loop */
    bool     save_request;           /* command 30 passed its checks: the main loop runs the save */
    uint32_t save_tick;              /* when the last save was taken; 0 = none since power-on */
    uint8_t  n_events;               /* F3 events 7 and 8, for telemetry */
    sup_event_t events[COMMANDS_MAX_EVENTS];
} commands_state_t;
void commands_init(void);
void commands_handle(const pp_frame_t *frame, sup_t *sup); /* calls sup_on_valid_frame() first: PR-8 */
void commands_give_early(sup_t *sup); /* 3.3.0: every tick, after the frames */
void commands_settings_refused(void);                      /* a damaged settings frame was dropped (PR-11) */
void commands_clear_events(void);                          /* telemetry has taken them */
void commands_link_lost(void);                             /* PR-19: no valid frame for 3 s (FAST_LINK_TICKS); the fast data ends */
bool commands_pwm_fast(void);                     /* 3.7.0, command 6B: the drive's PWM is at 20 kHz (after switch-on), not at 10 */
bool commands_take_save_request(void);                     /* main loop */
uint16_t commands_take_reset_request(void);                /* main loop */
const commands_state_t *commands_state(void);

/* ---- telemetry (02-protocol F1, F2, F3) and status line (PR-13 to PR-18): bytes out ---- */
#define TELEMETRY_F1_SIZE  53u
/* core/sample.c: false for a gyro reading no body can have made (SF-8). Only for new samples, each once. */
void sample_init(void);
bool sample_good(const int16_t gyro[3]);

#define TELEMETRY_F2_SIZE  39u
#define TELEMETRY_F3_SIZE  16u
#define TELEMETRY_QUEUE    16u
#define TELEMETRY_EVENTS_PER_SECOND 5u   /* PR-15 */
typedef struct {
    const attitude_t *att;
    int16_t fly_a, fly_b, drive;     /* units */
    sup_motor_out_t motors;
    uint8_t mode, reason;
    uint16_t flags;                  /* all of them */
    int16_t zero_roll_cd, zero_pitch_cd, balance_roll_cd, balance_pitch_cd;
    uint16_t features, battery_mv, step_us;
    uint32_t tick;                   /* ticks since power-on */
    bool sample_late;
    uint32_t valid_frames, link_errors; /* totals since power-on */
    uint16_t watchdog_resets;
} telemetry_in_t;
void     telemetry_init(void);
void     telemetry_event(const sup_event_t *e, uint32_t tick); /* queued; a full queue drops the newest */
uint16_t telemetry_tick(const telemetry_in_t *in, const uint8_t **frame); /* one frame for this tick: F1, or F2 or F3 in its place */
void     telemetry_not_sent(void); /* the port was still busy: an event or F2 of this tick comes again in the next */

typedef struct {
    int32_t  roll_cd, pitch_cd;
    uint16_t battery_mv;
    int16_t  fly_a, fly_b, drive;
    uint8_t  page;                   /* 1 to 6 */
    uint32_t gain[SETTINGS_GAINS];
    uint16_t belt[SETTINGS_BELT];
    int16_t  zero_roll_cd, zero_pitch_cd;
    uint8_t  reason;
    uint16_t flags;
} status_in_t;
#define STATUS_LINE_MAX 128u
uint16_t status_line_format(char *dst, uint16_t size, const status_in_t *in); /* main loop only (TM-4); 0 = no room */

/* ---- fast data over Bluetooth (02-protocol PR-19): short binary frames between the status lines, for runs without the USB cable ---- */
#define FAST_FRAME_SIZE  13u
#define FAST_QUEUE       12u         /* frames that may wait for the link: a status line takes as long as three of them */
#define FAST_AGAIN_TICKS 200u        /* a command 60 less than a second after the one before, page 5 shown: the next level */
#define FAST_LINK_TICKS  600u        /* no valid frame for 3.0 s: the app is gone, the fast data ends. Longer than SF-6, so that a fall after it is still told */
enum { FAST_OFF = 0, FAST_50 = 1, FAST_25 = 2 }; /* the kind in a data frame's start byte is the level less one; asked for in the order off, 25, 50, off */
typedef struct {
    const attitude_t *att;
    int16_t  enc_fly_a, enc_fly_b, enc_drive; /* raw counts this tick */
    sup_motor_out_t motors;          /* as written to the pins */
    uint8_t  mode, reason;
    int16_t  balance_roll_cd, balance_pitch_cd;
    uint16_t battery_mv;
    uint32_t tick;
    bool     sample_late;
    uint8_t  level;                  /* FAST_OFF, FAST_50, FAST_25: what commands.c holds */
    control_told_t told;             /* filled in the ticks in which fast_law_due() says so */
} fast_in_t;
/* 2.3.0: a note for the app among the fast data (start byte 0xC4): a variant was chosen, a wall was felt, the robot stands again after one. Only while the fast data is on. */
enum { NOTE_VARIANTS = 1, NOTE_BUMP = 2, NOTE_BACK = 3, NOTE_HEADING_LET_GO = 4, NOTE_SPENT = 5,
       NOTE_PLACE = 6,   /* 2.5.0, once a second while it runs: a, b = where the wheel stands from home, cm ahead and cm to the left, as home faces */
       NOTE_FACES = 7,   /* ... and in the other half second: a = 0.1 deg it faces away from home's direction (left positive), b = 0.1 deg its course does */
       NOTE_HOME = 8,    /* it has come home: a = mm from home, b = 0.1 deg from home's direction, both as the robot counts them */
       NOTE_GONE = 9,    /* 2.7.0: a drive by distance (command 65) has ended as ordered: a = mm it rolled along its course (back: negative), b = mm beside its line */
       NOTE_HELD = 10,   /* 2.7.0: a touch from the side. A sweep that something held: a = 0.1 deg it had turned, b = 0.1 deg still to go (left positive).
                            A drive pushed off its heading: a = 0, b = 0.1 deg it was off */
       NOTE_FIT = 11,  /* 2.8.0: the sensor's misfit as learnt from its own turns (CT-26), told when it has moved by 0.1 per cent: a, b = 0.01 per cent of a turn
                            that was read as roll, as pitch, and no longer is */
       NOTE_LINK = 12,
       NOTE_BELT = 14,   /* 3.0.0 (CT-38): what it has learnt of its drive, told when that has moved: a = 0.1 counts of slack in the belt, b = per cent of the model's friction */
       NOTE_LAB = 15,    /* 3.1.0 (F20), the lab, after each slot: a = 100 x the slot + the hold's set, b = 0.1 of its score (the less the better) ... */
       NOTE_LAB_STAND = 16, /* ... a = 0.1 flips a second of the drive's command while it stood, b = 0.1 deg/s of the body's rate front to back ... */
       NOTE_LAB_SWAY = 17,  /* ... a = 0.1 deg/s of its rate sideways, b = 0.1 mm a second the standing wheel rolled ... */
       NOTE_LAB_MOVES = 18, /* ... a = mm the wheel went to and fro in its quarter turn, b = 0.1 s the turn and the short drive took */
       NOTE_LAB_BEST = 19,  /* the lab is over: a = the set it keeps, b = 0.1 of that set's score; a = -1: it ended before it could tell */
       NOTE_PUSH = 20,      /* a push of the lab's own begins: a = the axis (1 front to back, PWM on the drive; 2 sideways, units/s2 of A - B; 3 about the vertical, of A + B), b = its size, signed */
       NOTE_HOLD = 21,      /* the hold's set was chosen: a = the set; 3.1.1: b = 1 to 14, the slot of the lab that begins with it (0: chosen by command 67 01 SS) */
       NOTE_ARC = 22,       /* the radius of the arcs to come was asked for (67 02 RR): a = ten times the cm it has now, and 1 more if that is the one asked for */
       NOTE_ORDER = 23,     /* a random order of the lab's begins: a = what (1 the lean sideways, 0.01 deg; 2 the speed, 0.1 counts a tick; 3 the turn, 0.1 deg/s), b = its size; 0: it ends */
       NOTE_ALG = 25,       /* 3.2.0 (F23): the old law took the robot back from the algorithm: a, b = 0.1 deg/s of the body's rate front to back and sideways just then */
       NOTE_LAB_PAIR = 26,  /* 3.2.0: the lab, after each pair: a = 100 x the pairs so far + the set that was tried against set 1 (or the number that was changed, 10 to 13), b = 0.1 of the score's difference, old less new: positive, the new one is better */
       NOTE_LAB_SURE = 27,  /* 3.2.0: the lab is over: a = 0.1 of the winner's mean lead over the other in a pair, b = 0.1 of that lead in units of its own scatter (2.0: 20, about 19 in 20 sure) */
       NOTE_TUNE = 28,      /* 3.2.0: one of the algorithm's numbers was changed: a = which (0 firm, 1 hold, 2 side, 3 hum), b = per cent of the computed value (70 to 130) */
       NOTE_PULL = 24,      /* 3.1.2 (F22): a drive is over: a = 0.1 units/s2 of A + B by which rolling pulled the body in it (left positive), b = the same as the law now has it */
       NOTE_LIMIT = 30,     /* 3.7.0 (F28): a limit run was told (command 69): a = what (0 it ends, 1 the lean front to back, 2 the lean into an arc, 3 a tip on the spot), b = its value (deg; the tip: 0.1 deg, signed) */
       /* (31: 3.7.0's note that a true place and heading was taken, command 6A; 3.8.0 has no such frame) */
       NOTE_PWM = 32,       /* 3.7.0: the drive's PWM rate was chosen (command 6B): a = kHz, b = 1 if it changed */
       NOTE_ZERO = 33,      /* 3.7.0 (set 8): the gyro's zero about the vertical in use, 2 s after the start and every 30 s: a = 0.001 deg/s, b = the sensor's temperature, 0.01 deg C */
       NOTE_FENCE = 34,     /* 3.8.0 (F29): the fence ended what was under way: it brakes, stands and comes home: a, b = cm ahead of home and to its left, as the robot counts them */
       NOTE_EIGHT = 36,     /* 3.9.0 (F30, set 10): a lap of the endless eight is over: a = 100 x the laps + twice the lean told for the next, deg (negative: the body said no and the lean
                               stays, or the purse has no room for the circle to come and the figure ends here) */
       NOTE_EIGHT_PURSE = 37, /* ... and at its middle: a = what the lap before took from A + B, all in all */
       NOTE_DIAL = 35,      /* 3.8.0: a dial was set (command 6C DD VV): a = which (255: all rules back to as built), b = its value (0: as built) */
       NOTE_LEANS = 29,     /* 3.4.0 (F25, set 5): it has read its own lean for an acceleration in a change of speed: a = per cent of the computed lean it plans with now,
                               b = per cent this reading said */
       NOTE_TRUTH = 31,     /* 3.9.1 (F32, set 11; 3.7.0 had it for the camera): a fix of the true place and heading is whole (command 6A): a = mm it moves home by, b = 0.1 deg it turns home's direction by; 3.9.1: a bound cut it (told again, it takes the rest): a = -(mm) - 1 */
       NOTE_FELT = 38,      /* 3.9.1 (set 11): two readings of the real chip, after each note 33 and once when the motors go off: a = 0.01 g the accelerometer felt at most since the note before (the first of a run: between motors-on and free flight), b = samples the thermometer's raw reading stood at most, 6,000 at most */
       NOTE_LOST = 39,      /* 3.9.1 (set 11): the gyro's zero is lost, said once as it happens: a = 1 a knock was felt (the fence brings the robot home; the owner's fix there, or a still second with the motors off, forgives it), 2 the thermometer does not move (the doubt grows as a cold sensor's does); b = 0 */
       NOTE_RING = 40,      /* 3.9.1 (F32, set 11): a round of the ring is over: a = the rounds flown so far (negative: it was one to the right), b = 0.1 units of A + B the round took */
       NOTE_RING_ROUND = 41, /* ... and in the tick after: a = mm the wheel was off its circle at most in that round, as the robot counts, b = 0.1 deg it leant in the middle */
       NOTE_SCALE = 13 }; /* 2.9.3 (CT-33): a run begins with the gyro's scale told: a, b = to the left and to the right, in steps of 1/4000 */ /* 2.9.1 (SF-6): the link was lost and is back: a = 0.1 s it was lost for, b = what was ended then (1 a turn, 2 a drive by
                            distance, 4 the way home, 8 a stick that was held). It stands where those ended */
bool     fast_note(uint32_t tick, uint8_t what, uint8_t turn_variant, uint8_t drive_variant, int16_t a, int16_t b); /* false: no room, or off */
void     fast_init(void);
bool     fast_law_due(uint32_t tick);               /* this tick's slow frame is the law's (kind 3), not the state */
void     fast_tick(const fast_in_t *in);            /* every tick: sums, and queues a frame when one is due */
uint16_t fast_take(uint8_t *dst, uint16_t max);     /* main loop, the tick locked out: whole frames, oldest first; returns the bytes */

/* ---- the black box (2.3.0, PR-22): the interesting moments of a run tick by tick, fetched afterwards; core/blackbox.c ---- */
#define BB_RECORD       24u          /* 3.3.0: 16 until 3.2.0 */
#define BB_END_TICKS    316u         /* 1.1 s before the motors went off and 0.5 s after */
#define BB_EVENT_TICKS  230u
#define BB_PRE_TICKS    60u          /* of a moment, before what set it off */
#define BB_SLOTS        6u
#define BB_BYTES        ((BB_END_TICKS + 5u * BB_EVENT_TICKS) * BB_RECORD)
enum { BB_END = 0 };
enum { BB_KIND_END = 1, BB_KIND_START = 2, BB_KIND_TURN = 3, BB_KIND_BUMP = 4, BB_KIND_DRIVE = 5, BB_KIND_CATCH = 6,
       BB_KIND_LINK = 7 /* 2.9.3: the link was lost while it moved (SF-6): the half second before its order was ended, and the second after */,
       BB_KIND_FAST = 8, BB_KIND_ARC = 9, BB_KIND_STOP = 10, BB_KIND_PUSH = 11 /* 3.3.0: a drive gets beyond 0.3 m/s; an arc begins to go round; it is to stop or to turn back from
       beyond 0.3 m/s; a push of the lab in a drive. These four go before all other moments */ };
#define BB_FAST_FROM    22.5f        /* counts a tick: 0.3 m/s */
#define BB_FRAME_SIZE   FAST_FRAME_SIZE
#define BB_FRAME_BYTES  10u          /* of a slot in a data frame, after its start byte and its count */
#define BB_FRAME_SLOT   0xC1u        /* start bytes: kind 2 with a count that is not 0, which no state frame has */
#define BB_FRAME_DATA   0xC2u
#define BB_FRAME_END    0xC3u
#define BB_FRAME_NOTE   0xC4u
#define BB_FETCH_ALL    0x00FFu      /* command 62's argument: every slot, the end first; 0 to 5: one slot; BB_FETCH_STOP: enough */
#define BB_FETCH_STOP   0x0100u
#define BB_FETCH_HAVE   0x00FDu      /* 2.4.0: "I hold this run's box": the flag that it waits goes out. A slot that broke off is asked for again by its number */
typedef struct {
    int32_t  roll_cd, pitch_cd, heading_cd;
    int16_t  enc_fly_a, enc_fly_b, enc_drive;
    int16_t  cmd_a, cmd_b, cmd_drive;  /* as written to the pins */
    int16_t  roll_rate, pitch_rate, turn_rate; /* 0.1 deg/s, by the gyro */
    bool     motors_on, running;
    uint8_t  reason;
    uint32_t tick;
    control_box_t law;
} bb_in_t;
void     bb_init(void);
void     bb_tick(const bb_in_t *in);
bool     bb_recording(void);          /* a run, or the half second after it */
bool     bb_fetch(uint16_t which);    /* command 62; false: recording, or no such slot */
bool     bb_fetching(void);
bool     bb_waits(void);              /* 2.4.0: a run's box is there and no app has said it holds it (flag 8192) */
uint16_t bb_fetch_take(uint8_t *dst, uint16_t max); /* main loop, the tick locked out: whole frames; returns the bytes */

#endif
