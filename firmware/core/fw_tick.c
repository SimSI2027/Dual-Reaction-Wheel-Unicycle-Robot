/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The tick, in the order of TM-2. Skeleton: it is complete as far as the
 * safety core goes; attitude, control, commands and telemetry are the modules
 * of modules.h, still to be written (WORKPLAN). Until they exist this file is
 * only type-checked by the host tests, not linked.
 */
#include "fw_tick.h"

#include <string.h>

#include "modules.h"
#include "proto_parser.h"

#define FLY_COUNTS_PER_UNIT 20

static sup_t sup;
static pp_t parser;
static uint32_t tick_count;
static sup_motor_out_t last_motors;

void fw_init(const sup_boot_t *boot)
{
    sup_init(&sup, boot);
    pp_init(&parser);
    attitude_init();
    settings_init();
    control_init();
    commands_init();
    telemetry_init();
    tick_count = 0;
    memset(&last_motors, 0, sizeof last_motors);
}

static void take_frames(void)
{
    pp_frame_t frame;
    while (pp_next(&parser, tick_count, &frame)) { commands_handle(&frame, &sup); }
}

void fw_tick(const fw_tick_in_t *in, fw_tick_out_t *out)
{
    attitude_t att;
    sup_in_t sin;
    sup_out_t sout;
    control_in_t cin;
    control_out_t cout;
    telemetry_in_t tin;
    const settings_t *set = settings_get();

    tick_count++;

    /* 1. Input: the bytes since the last tick, complete frames acted on (TM-3: a stop acts in this tick). */
    for (uint16_t i = 0; i < in->rx_len; i++) {
        pp_push(&parser, in->rx[i], tick_count);
        take_frames();
    }
    take_frames(); /* the time limit of a frame that stopped half way (PR-4) */
    if (pp_take_raw_stop(&parser)) { sup_request_stop(&sup, SUP_SRC_KEY); } /* SF-17: the stop bytes always stop */
    if (in->button_click) { sup_button_click(&sup); }
    sup_flow_mark(&sup, SUP_FLOW_INPUT);

    /* 2. Attitude from the raw sensor data. */
    attitude_update(in->gyro, in->accel, in->sample_new, sup_motors_on(&sup), &att);

    /* 3. Safety: everything it looks at, then the rules. Commands are those written in the last tick. */
    memset(&sin, 0, sizeof sin);
    sin.s.roll_cd = att.roll_cd;
    sin.s.pitch_cd = att.pitch_cd;
    sin.s.zero_roll_cd = set->zero_roll_cd;
    sin.s.zero_pitch_cd = set->zero_pitch_cd;
    sin.s.fly_a = (int16_t)(in->enc_fly_a / FLY_COUNTS_PER_UNIT); /* cut towards 0, as in the data pack */
    sin.s.fly_b = (int16_t)(in->enc_fly_b / FLY_COUNTS_PER_UNIT);
    sin.s.drive = in->enc_drive;
    sin.s.cmd_a = last_motors.fly_a;
    sin.s.cmd_b = last_motors.fly_b;
    sin.s.cmd_drive = last_motors.drive;
    memcpy(sin.s.gyro_raw, in->gyro, sizeof sin.s.gyro_raw);
    sin.s.sample_new = in->sample_new;
    sin.s.battery_mv = in->battery_mv;
    sin.s.start_delay_us = in->start_delay_us;
    sin.s.prev_duration_us = in->prev_duration_us;
    sin.attitude_settled = att.settled;
    sup_step(&sup, &sin, &sout);

    /* 4. Control. It may compute what it likes: only the gate below reaches the pins. */
    cin.att = &att;
    cin.enc_fly_a = in->enc_fly_a;
    cin.enc_fly_b = in->enc_fly_b;
    cin.enc_drive = in->enc_drive;
    cin.sup = &sout;
    control_step(&cin, &cout);
    sup_flow_mark(&sup, SUP_FLOW_CONTROL);

    /* 5. Outputs, through the supervisor's gate (SF-11). */
    sup_gate_outputs(&sup, cout.fly_a, cout.fly_b, cout.drive, &out->motors);
    last_motors = out->motors;
    sup_flow_mark(&sup, SUP_FLOW_OUTPUT);

    /* 6. One USB frame, built from the state of this tick (PR-15). */
    tin.att = &att;
    tin.fly_a = sin.s.fly_a;
    tin.fly_b = sin.s.fly_b;
    tin.drive = sin.s.drive;
    tin.motors = out->motors;
    tin.sup = &sout;
    tin.battery_mv = in->battery_mv;
    tin.step_us = in->prev_duration_us;
    out->usb_len = telemetry_tick(&tin, &out->usb);

    /* 7. The watchdog is fed only if every stage above ran, once and in order (SF-10). */
    out->feed_watchdog = sup_watchdog_may_feed(&sup);
}
