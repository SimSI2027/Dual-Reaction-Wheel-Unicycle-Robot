/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * A STAND-IN for the control law (work plan T6) behind its final interface. It
 * balances nothing: it asks for the fixed commands a test sets (0 by default),
 * takes no turn and no calibration, and keeps the balance point at the zeros
 * the robot came with. The model tests that need the control law are reported
 * as pending while this is linked.
 */
#include <string.h>

#include "modules.h"
#include "stub_control.h"

int32_t stub_fly_a, stub_fly_b, stub_drive;
bool stub_not_finite;

void control_init(void) { stub_fly_a = stub_fly_b = stub_drive = 0; stub_not_finite = false; }

void control_step(const control_in_t *in, control_out_t *out)
{
    memset(out, 0, sizeof *out);
    (void)in;
    out->fly_a = stub_fly_a;
    out->fly_b = stub_fly_b;
    out->drive = stub_drive;
    out->not_finite = stub_not_finite;
    out->balance_roll_cd = 300;
    out->balance_pitch_cd = 100;
}

bool control_turn_by(int16_t tenths_of_degree) { (void)tenths_of_degree; return false; }
bool control_turn_end(void) { return false; }
bool control_calibrate(void) { return false; }
bool control_turning(void) { return false; }
bool control_calibrating(void) { return false; }
bool control_choose(uint8_t turn_variant, uint8_t drive_variant) { return turn_variant == 0u && drive_variant == 0u; }
bool control_home(void) { return false; }
bool control_go(int16_t quarter_turns) { (void)quarter_turns; return false; }
bool control_arcs(void) { return false; }
bool control_lab(uint8_t program) { (void)program; return false; }
bool control_arc_radius(uint8_t cm) { (void)cm; return false; }
bool control_limit_run(uint8_t what, uint8_t value) { (void)what; (void)value; return false; }
bool control_limit_on(void) { return false; }
bool control_dial(uint8_t which, uint8_t value) { (void)which; (void)value; return false; }
bool control_truth(uint8_t which, int16_t value) { (void)which; (void)value; return false; }
uint8_t control_dial_is(uint8_t which) { (void)which; return 0; }
void control_pwm_told(uint8_t khz, bool changed) { (void)khz; (void)changed; }
bool control_lab_on(void) { return false; }
bool control_answers(void) { return false; }
bool control_hold_choose(uint8_t set) { return set == 0u; }
uint8_t control_hold(void) { return 0; }
int32_t control_drive_limit(void) { return DRIVE_CMD_MAX; }
void control_stops(uint8_t out[3]) { out[0] = out[1] = out[2] = 0u; }
void control_variants(uint8_t *turn_variant, uint8_t *drive_variant) { *turn_variant = *drive_variant = 0; }
void control_told(control_told_t *out) { memset(out, 0, sizeof *out); out->grip = 80; out->strength = 50; }

int16_t control_balances_at(void) { return 300; }

void control_balance_point(int16_t *roll_cd, int16_t *pitch_cd)
{
    *roll_cd = 300;
    *pitch_cd = 100;
}
