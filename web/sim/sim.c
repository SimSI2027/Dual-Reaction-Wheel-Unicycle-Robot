/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The robot in the browser: the open firmware as it is (firmware/core) and the plant fitted to the real robot's recordings
 * (firmware/tests/model/plant_port.c), one 5 ms step after the other. It is the loop of firmware/tests/model/scenario.py in C;
 * web/check.py holds the two against each other. Nothing in here is a control law or a model of its own.
 */
#include <math.h>
#include <stdint.h>
#include <string.h>

#define EXPORT(name) __attribute__((export_name(#name))) name

enum { PARAMS = 96, NOISE = 12, STATE = 8192, RX = 32, HANDS_FREE = 0 };

int32_t port_size(void);
int32_t port_params(void);
void port_reset(void *w, const double *params, double floor, double roll, double pitch, const double *noise9, double *out);
void port_push(void *w, double roll, double pitch, double yaw, int32_t ticks);
void port_set(void *w, int32_t held, int32_t a, int32_t b, int32_t c, double floor);
void port_step(void *w, double a, double b, double c, int32_t enabled, const double *noise, double *out);
int32_t port_walls(void *w, double ahead, double behind, double kick);
void port_ground(void *w, double resist, double slope);
void sim_power_on(void);
#ifdef FIRST_HOLD
/* 3.4.0 (F25): the firmware's set after switch-on is 5, which rides. The page's robot is the model of before F23, the one the M tests fly (acceptance.py), and that
   model is no judge of the algorithm: there set 5 misses "come home" in one run of ten and ends at the cushion with the wheel-speed stop. So this page's robot is told
   the old law's set, as 3.3.0 had it after switch-on (command 67 01 01), and the page says so. web/check.py flies the firmware's own harness the same way. */
_Bool control_hold_choose(uint8_t set);
static void switch_on(void) { sim_power_on(); (void)control_hold_choose(FIRST_HOLD); }
#else
static void switch_on(void) { sim_power_on(); }
#endif
#ifdef WITH_KNOWN
void sim_sensor_known(double roll, double pitch);
#endif
#ifdef WITH_BELT
void sim_belt(int tenths); /* F19: page 6's slack of the drive belt, as if the app had written it (shim.c) */
#define LOOSE_BELT 85      /* 0.1 counts: this page's robot has the belt as it was until flight 6, and 3.0.0 has 1.0 built in, for the belt with its tension wheel.
                              firmware/tests/model/scenario.py tells a robot with a slack belt the same, and web/check.py holds the two to each other */
#endif
#ifdef WITH_BOX
void sim_box(int32_t *out);
#endif
void sim_tick(const int32_t *in, const uint8_t *rx, int32_t rx_len, int32_t *out, uint8_t *usb);

static double params[PARAMS], noise[NOISE], out[20], state[STATE / sizeof(double)];
static uint8_t rx[RX], usb[64];
static double view[20];
static int32_t box[11];
static uint64_t seed = 1;
static int32_t battery = 24000, powered = 1, pressed = 0;   /* W2: mV; the power switch; its own start button, once. As they stand here the check compares */
static double known[2];   /* F12: what the board's file knows of this robot's sensor beyond the bench's tilt (shim.c, sim_sensor_known); 2.8.0 on */

/* xorshift64* and Box-Muller: only for the small random pushes and the sensor's noise. */
static double uniform(void)
{
    seed ^= seed >> 12; seed ^= seed << 25; seed ^= seed >> 27;
    return ((double)((seed * 2685821657736338717ull) >> 11) + 0.5) / 9007199254740992.0;
}

static void draw(void)
{
    for (int i = 0; i < NOISE; i += 2) {
        const double size = sqrt(-2 * log(uniform())), way = 6.283185307179586 * uniform();
        noise[i] = size * cos(way);
        noise[i + 1] = size * sin(way);
    }
}

double *EXPORT(params_at)(void) { return params; }   /* the plant's numbers, as world.flatten() orders them */
double *EXPORT(noise_at)(void) { return noise; }     /* only the check writes here */
uint8_t *EXPORT(rx_at)(void) { return rx; }          /* bytes for the firmware, as they would come over Bluetooth */
double *EXPORT(view_at)(void) { return view; }
int32_t *EXPORT(box_at)(void) { return box; }        /* what the law told its black box in the last step (shim.c, sim_box); all 0 before 2.3.0 */

/* What the pictures show. Leans: the body's own, from its balance point; readings: from the zeros in use. */
static void show(const int32_t *fw)
{
    view[0] = out[19];                 /* sideways, plus to its left, deg */
    view[1] = out[18];                 /* front to back, plus to its front, deg */
    view[2] = out[2];                  /* heading, plus to its left, deg */
    view[3] = out[6]; view[4] = out[7]; view[5] = out[8]; /* encoder counts of this step: A, B, drive wheel */
    view[14] = out[0]; view[15] = out[1];                 /* the angles as scenario.py has them for a wall: with the balance point in them, deg */
    if (fw == 0) { return; }
    view[6] = fw[0]; view[7] = fw[1]; view[8] = fw[2];    /* motor commands */
    view[9] = fw[3];                   /* motors on */
    view[10] = fw[5];                  /* why it stopped or refused */
    view[11] = fw[6];                  /* flags */
    view[12] = (fw[9] - fw[7]) / 100.0; view[13] = (fw[10] - fw[8]) / 100.0; /* the firmware's own lean from its zeros */
}

/* Switched on, held upright by hands. given: the noise is in the buffer already. */
void EXPORT(power_on)(double roll, double pitch, uint32_t from, int32_t given)
{
    seed = 0x9E3779B97F4A7C15ull ^ ((uint64_t)from << 17) ^ from;
    if (!given) { draw(); }
    memset(view, 0, sizeof view);
    memset(box, 0, sizeof box);
    port_reset(state, params, 1.0, roll, pitch, noise, out);
    port_set(state, 1, 0, 0, 0, 1.0);
#ifdef WITH_KNOWN
    sim_sensor_known(known[0], known[1]);
#endif
    switch_on();
#ifdef WITH_BELT
    sim_belt(LOOSE_BELT);
#endif
    battery = 24000; powered = 1; pressed = 0;
    show(0);
}

/* W2, the app's Simulator page. The battery's voltage as the firmware measures it; the model's motors do not grow weaker with it. */
void EXPORT(charge)(int32_t mv) { battery = mv; }

/* The power switch. Off: no firmware runs and no motor turns, the body does what a body does. On: the firmware begins anew, the body stays where it is. */
void EXPORT(power)(int32_t on)
{
    if (on && !powered) {
#ifdef WITH_KNOWN
        sim_sensor_known(known[0], known[1]);
#endif
        switch_on();
#ifdef WITH_BELT
        sim_belt(LOOSE_BELT);
#endif
    }
    powered = on;
}

/* The start button on the robot itself. */
void EXPORT(button)(void) { pressed = 1; }

/* What board_config.h has of the sensor's misfit from 2.8.0 on (plant.json: known); an older firmware never hears of it. */
void EXPORT(knows)(double roll, double pitch) { known[0] = roll; known[1] = pitch; }

void EXPORT(hold)(int32_t held) { port_set(state, held, 0, 0, 0, 1.0); }

/* A hard wall, as flight 2 met it (plant_port.c): counts the tyre may still roll ahead and behind (negative: none there), and how hard the denied motor
   throws the body. Says whether the tyre was at one since it was last asked. */
int32_t EXPORT(walls)(double ahead, double behind, double kick) { return port_walls(state, ahead, behind, kick); }

/* What is under the drive wheel: rolling resistance and slope, deg (a carpet and the ridge at its edge). */
void EXPORT(ground)(double resist, double slope) { port_ground(state, resist, slope); }

/* A shove from outside: deg/s2 for this many steps. */
void EXPORT(push)(double roll, double pitch, double yaw, int32_t steps) { port_push(state, roll, pitch, yaw, steps); }

/* One step: the sensors as they are, the firmware, the robot 5 ms later. */
void EXPORT(step)(int32_t bytes, int32_t given)
{
    int32_t in[15] = {0}, fw[11];
    for (int i = 0; i < 6; i++) { in[i] = (int32_t)out[9 + i]; }
    for (int i = 0; i < 3; i++) { in[6 + i] = (int32_t)out[6 + i]; }
    in[9] = battery; /* mV */
    in[10] = 1;     /* a new sample */
    in[11] = 1700;  /* its last step took this long, us (BUDGET.md) */
    in[13] = pressed; pressed = 0;
    if (powered) {
        sim_tick(in, rx, bytes, fw, usb);
#ifdef WITH_BOX
        sim_box(box);
#endif
    } else {
        memset(fw, 0, sizeof fw);
        memset(box, 0, sizeof box);
    }
    if (!given) { draw(); }
    port_step(state, fw[0], fw[1], fw[2], fw[3], noise, out);
    show(fw);
}

/* Not what the check expects: the build would be of other sources. */
int32_t EXPORT(fits)(void) { return port_params() == PARAMS && port_size() <= STATE; }
