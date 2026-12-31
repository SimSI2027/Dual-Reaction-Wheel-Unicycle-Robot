/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Safety supervisor: owns the mode (disarmed, soft start, balancing, fault
 * hold, hardware fault), the start checks, the link rules, the gates for
 * writes and updates, the watchdog feed and the last word on the motor
 * outputs. 04-safety SF-1 to SF-20; 03-control "Modes" and CT-13.
 *
 * Pure logic, integers only, no hardware. One sup_step() per tick, after the
 * frames of this tick were handed in and before the control runs (TM-2).
 */
#ifndef SUPERVISOR_H
#define SUPERVISOR_H

#include "fw_defs.h"
#include "sf_run.h"

/* Who asked (F3 event 3 "source"). */
typedef enum { SUP_SRC_NONE = 0, SUP_SRC_KEY = 1, SUP_SRC_BUTTON = 2, SUP_SRC_COMMAND = 3, SUP_SRC_FIRMWARE = 4 } sup_source_t;

/* What the boot code found (SF-10, SF-20, BL-4). */
typedef struct {
    bool reset_by_watchdog; /* this reset was the watchdog's */
    bool power_on_reset;    /* the power was fully off: the only thing that ends the watchdog lockout */
    uint16_t watchdog_resets; /* since power-on, this one included: sup_watchdog_count(), backup register 3 */
    bool sensor_ok;         /* angle sensor answered and identified itself */
    bool storage_ok;        /* EEPROM answered; false blocks no start, only saving (Q5) */
    bool clock_ok;          /* crystal and PLL locked (HW-1) */
    bool trial_unconfirmed; /* running as a trial image (BL-4) */
} sup_boot_t;

typedef struct {
    sf_sample_t s;
    bool attitude_settled;  /* the attitude filter has converged since power-on */
} sup_in_t;

/* F3 events (02-protocol). */
enum { SUP_EV_START_TAKEN = 1, SUP_EV_START_REFUSED = 2, SUP_EV_RUN_ENDED = 3, SUP_EV_DIRECTION_RELEASED = 9,
       SUP_EV_LINK = 10 }; /* 2.9.1 (SF-6): a = 1 the link is lost and it holds its place, 0 it is back; b = for how long it was lost, 0.1 s */
typedef struct { uint8_t id; int16_t a, b, c; } sup_event_t;
#define SUP_MAX_EVENTS 4

typedef struct {
    fw_mode_t mode;
    bool      motors_on;          /* Starting or Running: the only modes with motors (CT-1) */
    bool      run_started;        /* this tick: control starts from zero (CT-8) */
    uint16_t  authority_permille; /* soft-start share of full authority (CT-13) */
    bool      opposed_bounded;    /* it may be in the hand (CT-13): hold the wheels' speeds within the bounds */
    int16_t   opposed_bound;      /* that bound for |A - B| */
    int16_t   balance_cd;         /* 3.1.2: where the start found it to balance sideways, 0.01 deg from where it was believed to */
    uint8_t   held_stage;         /* sf_stage_t: in the hand the law follows where it is held; free, it brings the body upright */
    bool      direction_active;   /* a joystick direction is held (PR-10) */
    uint16_t  direction_angle;
    bool      link_held;          /* SF-6 (2.9.1): no valid frame for 1.0 s: every order ends, it holds its place */
    uint8_t   n_events;
    sup_event_t events[SUP_MAX_EVENTS];
} sup_out_t;

typedef struct { int16_t fly_a, fly_b, drive; bool enable; bool drive_fast; /* 3.7.0: the drive's PWM at 20 kHz, not 10 */ } sup_motor_out_t;

/* Watchdog flow stages, in the order of a tick (SF-10). */
enum { SUP_FLOW_INPUT = 1, SUP_FLOW_SAFETY = 2, SUP_FLOW_CONTROL = 4, SUP_FLOW_OUTPUT = 8, SUP_FLOW_ALL = 15 };

#define SUP_HISTORY (START_RATE_TICKS + 1)

typedef struct {
    fw_mode_t mode;
    uint8_t   reason;            /* page 4 field J */
    uint16_t  flags;             /* the flags this module owns: 8, 256, 512, 1024, 32768 */
    sf_run_t  run;
    uint32_t  tick;              /* ticks since power-on */
    uint32_t  run_ticks;
    uint32_t  link_age;          /* ticks since the last valid frame, saturating */
    bool      link_held;         /* SF-6 (2.9.1): the link is lost in a run, the robot holds its place */
    uint16_t  held_told;         /* ticks FLAG_LINK_HELD still stays after the link is back */
    uint32_t  held_for;          /* ticks the link has been lost for */
    bool      dir_active;
    uint16_t  dir_angle, dir_age;
    uint8_t   pending_start, pending_stop; /* sup_source_t */
    uint8_t   waiting_start;     /* 2.4.0: a start that was asked for and waits for a moment it can be taken in (sup_source_t) */
    uint16_t  wait_ticks;
    uint8_t   wait_reason;       /* what it waits for: 20, 21 or 22 */
    /* stillness (SF-12, SF-16, SF-19) */
    int32_t   still_roll_cd, still_pitch_cd;
    uint16_t  n_still;
    bool      lying;
    /* the last 0.1 s of angles (SF-13, reasons 20 and 21) */
    int16_t   hist_roll[SUP_HISTORY], hist_pitch[SUP_HISTORY];
    uint16_t  hist_pos, hist_count;
    /* sensor health with the motors off (SF-20) */
    uint16_t  win_ticks, win_late;
    bool      wdg_lockout, trial_unconfirmed, saving, no_storage;
    uint8_t   flow;
} sup_t;

void sup_init(sup_t *sup, const sup_boot_t *boot);

/*
 * SF-10 (Q3): the watchdog resets since power-on, from what the backup register
 * held and the cause of this reset. The boot code stores it back before the
 * first tick. Not 0 = every start is refused until the power has been off.
 */
uint16_t sup_watchdog_count(uint16_t stored, bool power_on_reset, bool reset_by_watchdog);

/* From the protocol layer, before sup_step() of the same tick. */
void sup_on_valid_frame(sup_t *sup);                 /* PR-8: any valid frame renews the link */
void sup_request_start(sup_t *sup, sup_source_t src);
void sup_request_stop(sup_t *sup, sup_source_t src); /* SF-17 */
void sup_button_click(sup_t *sup);                   /* SF-18: starts when off, stops when running */
void sup_set_direction(sup_t *sup, uint16_t angle);  /* a joystick frame (PR-9, PR-10) */

void sup_step(sup_t *sup, const sup_in_t *in, sup_out_t *out);

/* SF-22: the control law reports a number that is none. After sup_step() and before the gate: ends the run in this tick. */
void sup_stop_not_finite(sup_t *sup, sup_out_t *out);

/* Gates. */
bool sup_motors_on(const sup_t *sup);
bool sup_lying_still(const sup_t *sup);       /* motors off, lying, still for 2 s */
bool sup_may_save(const sup_t *sup);          /* false: the EEPROM never answered (Q5) */
bool sup_begin_write(sup_t *sup);             /* SF-16: true = the EEPROM write may start; starts are refused until sup_end_write */
void sup_end_write(sup_t *sup);
bool sup_may_enter_update(const sup_t *sup);  /* SF-19 */

/* SF-11: the only path from the control law to the motor pins. */
void sup_gate_outputs(const sup_t *sup, int32_t fly_a, int32_t fly_b, int32_t drive, sup_motor_out_t *out);

/* SF-10: the watchdog is fed only when every stage of this tick ran, in order. */
void sup_flow_mark(sup_t *sup, uint8_t stage);
bool sup_watchdog_may_feed(sup_t *sup);

#endif
