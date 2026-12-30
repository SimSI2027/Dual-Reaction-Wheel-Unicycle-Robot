/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The simulation's door into the firmware: flat arrays, so that the Python
 * side (fwcore.py) mirrors no structure. The firmware files are linked as they
 * are (AT-1). Two exceptions, built under another name and wrapped here: the
 * attitude filter, so that its output can be made to jump (fault M8), and the
 * running rules, so that scripts/false_stops.py can see how near SF-5's third
 * clause came, and what the same run does without it. Both do nothing unless asked.
 */
#include <string.h>

#include "fw_tick.h"

void attitude_update_real(const int16_t gyro[3], const int16_t accel[3], int16_t enc_drive, bool sample_new, bool motors_on, attitude_t *out);

static int32_t jump_cd;
static float heading_deg;

void attitude_update(const int16_t gyro[3], const int16_t accel[3], int16_t enc_drive, bool sample_new, bool motors_on, attitude_t *out)
{
    attitude_update_real(gyro, accel, enc_drive, sample_new, motors_on, out);
    heading_deg = out->heading_deg;
    out->roll_cd += jump_cd;
}

/* F27: the direction the firmware believes it faces, deg, as of the last tick (algorithm/forward.py holds it against the simulated truth). */
double sim_heading(void) { return (double)heading_deg; }

void sim_jump(int32_t roll_cd) { jump_cd = roll_cd; }

/* ---- SF-5's third clause, watched and switched off ---- */

fw_reason_t sf_run_step_real(sf_run_t *s, const sf_sample_t *in);

static struct { bool off; int32_t before, longest; } effort;

fw_reason_t sf_run_step(sf_run_t *s, const sf_sample_t *in)
{
    if (effort.off && s->n_effort >= SF5_EFFORT_TICKS - 1) { /* never gets there, but the stretch and its pitch go on */
        s->n_effort -= SF5_EFFORT_TICKS / 2;
        effort.before += SF5_EFFORT_TICKS / 2;
    }
    const fw_reason_t reason = sf_run_step_real(s, in);
    if (s->n_effort <= 1u) { effort.before = 0; }
    const int32_t now = effort.before + s->n_effort;
    if (now > effort.longest) { effort.longest = now; }
    return reason;
}

void sim_effort(int32_t off) { memset(&effort, 0, sizeof effort); effort.off = off != 0; }
int32_t sim_effort_longest(void) { return effort.longest; }

/* What the firmware is told about this body: the way per count of the drive encoder and the sensor's height, in metres. The simulated robot has its
   own numbers (world.py), so that a wrong measurement can be tried (scripts/sensitivity.py). The axes are the simulation's, as built in. */
static attitude_config_t told = {0, 1, 1, -1, 6.652073e-5f, 0.165f, 0.0384f, -0.0087f};

void sim_geometry(double metres_per_count, double height)
{
    told.metres_per_count = (float)metres_per_count;
    told.height = (float)height;
    attitude_configure(&told);
}

/* F12: what the board's file knows of this robot's sensor beyond the simulated tilt of bench day 6 (rad: so much of a turn about z the gyro reads about
   x as well, and about y). board_config.h has that from 2.8.0 on (flights 1 to 3); an older firmware is built without it and is told nothing here, so
   that every version meets the same sensor with what its own board file knew. Without this call, and for a robot whose sensor is the bench's: nothing. */
void sim_sensor_known(double roll, double pitch)
{
#if FW_VERSION >= 280u
    told.misfit_pitch = -0.0087f - (float)roll;
    told.misfit_roll = 0.0384f - (float)pitch;
#else
    (void)roll;
    (void)pitch;
#endif
    attitude_configure(&told);
}

/* F19: page 6's slack of the drive belt, in 0.1 counts, as if the app had written it (RAM). From 3.0.0 on the built-in value is 1.0 count, for the belt with
   its tension wheel; scenario.play tells 8.5 for a plant whose belt is slack, so that the tests made on the belt as it was until flight 6 still meet the
   firmware that was made for it. An older firmware has 8.5 built in and is told nothing here. */
void sim_belt(int tenths);
void sim_belt(int tenths)
{
#if FW_VERSION >= 300u
    ((settings_t *)settings_get())->belt[BELT_SLACK] = (uint16_t)tenths;
#else
    (void)tenths;
#endif
}

/* A power-on with everything healthy and an empty EEPROM. */
void sim_power_on(void)
{
    const sup_boot_t boot = {.sensor_ok = true, .storage_ok = true, .clock_ok = true, .power_on_reset = true};
    const storage_image_t empty = {.answered = true};
    jump_cd = 0;
    fw_init(&boot);
    fw_apply_stored(&empty);
}

/*
 * One tick. in: gyro 0-2, accel 3-5, encoder counts A B drive 6-8, battery mV 9,
 * new sample 10, last step us 11, start delay us 12, button click 13 (+ 2: a false edge on the ready line), the sensor's temperature raw 14.
 * out: commands A B drive 0-2, enable 3, USB bytes 4, reason 5, flags 6, zeros
 * roll pitch 7-8, roll and pitch estimate 9-10 (0.01 deg).
 */
void sim_tick(const int32_t *in, const uint8_t *rx, int32_t rx_len, int32_t *out, uint8_t *usb)
{
    fw_tick_in_t t;
    fw_tick_out_t o;
    status_in_t s;

    memset(&t, 0, sizeof t);
    for (int i = 0; i < 3; i++) {
        t.gyro[i] = (int16_t)in[i];
        t.accel[i] = (int16_t)in[3 + i];
    }
    t.enc_fly_a = (int16_t)in[6];
    t.enc_fly_b = (int16_t)in[7];
    t.enc_drive = (int16_t)in[8];
    t.battery_mv = (uint16_t)in[9];
    t.sample_new = in[10] != 0;
    t.prev_duration_us = (uint16_t)in[11];
    t.start_delay_us = (uint16_t)in[12];
    t.button_click = (in[13] & 1) != 0;
    t.false_edge = (in[13] & 2) != 0;
    t.temperature = (int16_t)in[14];
    t.rx = rx;
    t.rx_len = (uint16_t)rx_len;
    fw_tick(&t, &o);
    fw_status(&s);
    out[0] = o.motors.fly_a;
    out[1] = o.motors.fly_b;
    out[2] = o.motors.drive;
    out[3] = o.motors.enable;
    out[4] = o.usb_len;
    if (o.usb_len != 0u) { memcpy(usb, o.usb, o.usb_len); }
    out[5] = s.reason;
    out[6] = s.flags;
    out[7] = s.zero_roll_cd;
    out[8] = s.zero_pitch_cd;
    out[9] = s.roll_cd;
    out[10] = s.pitch_cd;
}

/* The fast data that waits for the Bluetooth link (PR-20): whole frames, at most max bytes; returns the bytes. */
int32_t sim_fast_take(uint8_t *dst, int32_t max) { return fw_fast_take(dst, (uint16_t)max); }

/* 2.3.0: what the law told the black box in the last tick: phase, bumped, retreats, the note (0: none) with its two values, the two variants, the moment */
const control_box_t *fw_box(void);
void sim_box(int32_t *out)
{
    const control_box_t *k = fw_box();
    const int32_t all[11] = {k->phase, k->bumped, k->retreats, k->note, k->note_a, k->note_b, k->turn_variant, k->drive_variant, k->moment, k->steering_x100, k->behind};
    memcpy(out, all, sizeof all);
}

/* What the control law learned and is about in this tick (control_told_t), as the law frame of the fast data codes it: the 14 fields in their order. */
void sim_told(int32_t *out)
{
    control_told_t k;
    control_told(&k);
    const int32_t all[14] = {k.phase, k.asked, k.age, k.sweeps, k.to_go, k.plan_common, k.plan_speed, k.grip, k.creep, k.stop_cost, k.gentle, k.strength, k.steering, k.tyre};
    memcpy(out, all, sizeof all);
}

/* ---- the control law alone, for the replay tests R5 and R6 ---- */

void sim_control_reset(void)
{
    settings_init();
    control_init();
}

bool sim_control_calibrate(void) { return control_calibrate(); }
bool sim_control_calibrating(void) { return control_calibrating(); }
int32_t sim_zero_roll_cd(void) { return settings_get()->zero_roll_cd; }

/* in: roll pitch heading (0.01 deg) 0-2, encoder counts A B drive 3-5, first tick of the run 6. rates: roll pitch yaw
   gyro counts. out: commands 0-2, balance point roll and pitch 3-4. */
void sim_control_step(const int32_t *in, const float *rates, int32_t *out)
{
    attitude_t att = {0};
    sup_out_t sup = {0};
    control_in_t c = {0};
    control_out_t o = {0};

    att.roll_cd = in[0];
    att.pitch_cd = in[1];
    att.heading_cd = in[2];
    att.rate_roll = rates[0];
    att.rate_pitch = rates[1];
    att.rate_yaw = rates[2];
    att.roll_deg = 0.01f * (float)in[0];
    att.pitch_deg = 0.01f * (float)in[1];
    att.heading_deg = 0.01f * (float)in[2];
    att.roll_rate = rates[0] / GYRO_COUNTS_PER_DEG_S;
    att.pitch_rate = rates[1] / GYRO_COUNTS_PER_DEG_S;
    att.turn_rate = rates[2] / GYRO_COUNTS_PER_DEG_S;
    att.settled = true;
    sup.mode = MODE_RUNNING;
    sup.motors_on = true;
    sup.run_started = in[6] != 0;
    sup.authority_permille = 1000;
    c.att = &att;
    c.enc_fly_a = (int16_t)in[3];
    c.enc_fly_b = (int16_t)in[4];
    c.enc_drive = (int16_t)in[5];
    c.sup = &sup;
    control_step(&c, &o);
    out[0] = o.fly_a;
    out[1] = o.fly_b;
    out[2] = o.drive;
    out[3] = o.balance_roll_cd;
    out[4] = o.balance_pitch_cd;
}

/* ---- the attitude filter alone, for the recordings ---- */

void sim_attitude_reset(void) { attitude_init(); }

/* raw: gyro 0-2, accelerometer 3-5. out: roll, pitch, heading (0.01 deg). */
void sim_attitude(const int32_t *raw, int32_t drive, int32_t motors_on, int32_t *out)
{
    attitude_t att;
    int16_t g[3], a[3];
    for (int i = 0; i < 3; i++) {
        g[i] = (int16_t)raw[i];
        a[i] = (int16_t)raw[3 + i];
    }
    attitude_update_real(g, a, (int16_t)drive, true, motors_on != 0, &att);
    out[0] = att.roll_cd;
    out[1] = att.pitch_cd;
    out[2] = att.heading_cd;
}
