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

enum { PARAMS = 85, NOISE = 12, STATE = 8192, RX = 32, HANDS_FREE = 0 };

int32_t port_size(void);
int32_t port_params(void);
void port_reset(void *w, const double *params, double floor, double roll, double pitch, const double *noise9, double *out);
void port_push(void *w, double roll, double pitch, double yaw, int32_t ticks);
void port_set(void *w, int32_t held, int32_t a, int32_t b, int32_t c, double floor);
void port_step(void *w, double a, double b, double c, int32_t enabled, const double *noise, double *out);
void sim_power_on(void);
void sim_tick(const int32_t *in, const uint8_t *rx, int32_t rx_len, int32_t *out, uint8_t *usb);

static double params[PARAMS], noise[NOISE], out[20], state[STATE / sizeof(double)];
static uint8_t rx[RX], usb[64];
static double view[20];
static uint64_t seed = 1;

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

/* What the pictures show. Leans: the body's own, from its balance point; readings: from the zeros in use. */
static void show(const int32_t *fw)
{
    view[0] = out[19];                 /* sideways, plus to its left, deg */
    view[1] = out[18];                 /* front to back, plus to its front, deg */
    view[2] = out[2];                  /* heading, plus to its left, deg */
    view[3] = out[6]; view[4] = out[7]; view[5] = out[8]; /* encoder counts of this step: A, B, drive wheel */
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
    port_reset(state, params, 1.0, roll, pitch, noise, out);
    port_set(state, 1, 0, 0, 0, 1.0);
    sim_power_on();
    show(0);
}

void EXPORT(hold)(int32_t held) { port_set(state, held, 0, 0, 0, 1.0); }

/* A shove from outside: deg/s2 for this many steps. */
void EXPORT(push)(double roll, double pitch, double yaw, int32_t steps) { port_push(state, roll, pitch, yaw, steps); }

/* One step: the sensors as they are, the firmware, the robot 5 ms later. */
void EXPORT(step)(int32_t bytes, int32_t given)
{
    int32_t in[15] = {0}, fw[11];
    for (int i = 0; i < 6; i++) { in[i] = (int32_t)out[9 + i]; }
    for (int i = 0; i < 3; i++) { in[6 + i] = (int32_t)out[6 + i]; }
    in[9] = 24000;  /* battery, mV */
    in[10] = 1;     /* a new sample */
    in[11] = 1700;  /* its last step took this long, us (BUDGET.md) */
    sim_tick(in, rx, bytes, fw, usb);
    if (!given) { draw(); }
    port_step(state, fw[0], fw[1], fw[2], fw[3], noise, out);
    show(fw);
}

/* Not what the check expects: the build would be of other sources. */
int32_t EXPORT(fits)(void) { return port_params() == PARAMS && port_size() <= STATE; }
