/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Fast data over Bluetooth (02-protocol PR-19): what a run needs recorded when
 * no USB cable is plugged in. Short binary frames between the status lines,
 * 50 or 25 a second, and one slow frame a second: the state in even seconds,
 * what the law learned and is about in odd ones (2.1.1). Off until an app asks
 * for it, and off again by itself: an app that does not know them never sees one.
 *
 * A frame is 13 bytes: a start byte with the top bit set (no byte of a status
 * line has it), 88 bits of values packed first value first, highest bit first,
 * and the CRC-8 of the command frames over the 12 bytes before it.
 *
 *   start   1 k k s s s s s    k: 0 data 50 a second, 1 data 25 a second, 2 state, 3 the law
 *                              s: data: the tick it was made in, / 4 or / 8, modulo 32; state and law: 0
 *
 * The tick makes the frames and puts them in a queue; the main loop sends them
 * (app/main.c). A full queue drops the newest frame, and the count in the
 * start byte shows the gap.
 */
#include <string.h>

#include "crc.h"
#include "modules.h"

#define KIND_STATE     2u
#define KIND_LAW       3u
#define STATE_TICKS    TICK_HZ   /* one slow frame a second: the state, in odd seconds the law; the state at once after a change of mode */
#define FLY_PER_CODE   5         /* encoder counts a tick for a quarter unit */
#define DRIVE_CODES    4         /* codes for one count a tick */
#define FLY_CMD_STEP   56        /* PWM for one code: 63 codes are 3528 */
#define DRIVE_CMD_STEP 96        /* 63 codes are 6048 */

static struct {
    uint8_t queue[FAST_QUEUE][FAST_FRAME_SIZE];
    uint8_t head, count;
    uint8_t level;                                        /* of the stretch that is being summed */
    uint8_t ticks;                                        /* summed so far */
    int32_t fly_a, fly_b, drive, cmd_a, cmd_b, cmd_drive; /* sums over the stretch */
    uint8_t late;                                         /* sensor samples that were late or missing since the last state frame */
    uint8_t mode_told;
    bool    state_told;                                   /* since it came on */
} fd;

void fast_init(void) { memset(&fd, 0, sizeof fd); }

/* ---- packing ---- */

typedef struct {
    uint8_t  frame[FAST_FRAME_SIZE];
    uint16_t at; /* bits written */
} packer_t;

static void begin(packer_t *p, uint8_t kind, uint8_t count)
{
    memset(p, 0, sizeof *p);
    p->frame[0] = (uint8_t)(0x80u | (uint32_t)(kind << 5) | (count & 31u));
    p->at = 8;
}

static void put(packer_t *p, uint32_t value, uint8_t bits)
{
    while (bits > 0u) { /* 3.3.0: as many bits at once as this byte has room for */
        const uint8_t room = (uint8_t)(8u - (p->at & 7u)), n = bits < room ? bits : room;
        bits = (uint8_t)(bits - n);
        p->frame[p->at >> 3] |= (uint8_t)(((value >> bits) & ((1u << n) - 1u)) << (room - n));
        p->at += n;
    }
}

/* A signed value in `bits` bits, two's complement; what does not fit stays at the largest value of its sign. */
static void put_signed(packer_t *p, int32_t value, uint8_t bits)
{
    const int32_t most = (int32_t)((1u << (bits - 1u)) - 1u);
    if (value > most) { value = most; }
    if (value < -most) { value = -most; }
    put(p, (uint32_t)value, bits);
}

static int32_t divided(int32_t sum, int32_t by) /* rounded, half away from zero */
{
    return sum >= 0 ? (sum + by / 2) / by : -((-sum + by / 2) / by);
}

static void queue(packer_t *p)
{
    p->frame[FAST_FRAME_SIZE - 1u] = crc8_smbus(p->frame, FAST_FRAME_SIZE - 1u);
    if (fd.count >= FAST_QUEUE) { return; }
    memcpy(fd.queue[(fd.head + fd.count) % FAST_QUEUE], p->frame, FAST_FRAME_SIZE);
    fd.count++;
}

/* A wheel's mean as a code. What the code cannot say stays in the sum for the next frame, so that the codes add up to the wheel's way: at 25 frames a
   second a code is two counts of the drive wheel, and rounding each frame by itself lost up to a count a frame, always the same way (F4-LOG). */
static int32_t carried(int32_t *sum, int32_t per_code)
{
    const int32_t code = divided(*sum, per_code);
    *sum -= code * per_code;
    return code;
}

/* ---- the two frames ---- */

static void data_frame(const fast_in_t *in, uint8_t ticks)
{
    packer_t p;
    begin(&p, (uint8_t)(fd.level - 1u), (uint8_t)(in->tick / ticks));
    put_signed(&p, divided(in->att->roll_cd, 2), 12);                   /* 0.02 deg, as it is in this tick; +-40.94 (until 3.6.0: 0.01 deg, +-20.47; a limit run leans further) */
    put_signed(&p, divided(in->att->pitch_cd, 2), 12);
    put(&p, (uint32_t)in->att->heading_cd, 14);                         /* 0.01 deg modulo 163.84: the state frame has the rest */
    put_signed(&p, carried(&fd.fly_a, FLY_PER_CODE * ticks), 10);       /* quarter units, the mean since the last frame */
    put_signed(&p, carried(&fd.fly_b, FLY_PER_CODE * ticks), 10);
    put_signed(&p, carried(&fd.drive, ticks / DRIVE_CODES), 9);         /* quarter counts a tick, the mean */
    put_signed(&p, divided(fd.cmd_a, FLY_CMD_STEP * ticks), 7);         /* the commands' means, as F1 has them */
    put_signed(&p, divided(fd.cmd_b, FLY_CMD_STEP * ticks), 7);
    put_signed(&p, divided(fd.cmd_drive, DRIVE_CMD_STEP * ticks), 7);
    queue(&p);
}

static void state_frame(const fast_in_t *in)
{
    packer_t p;
    begin(&p, KIND_STATE, 0);
    put(&p, in->tick, 24);                                              /* since power-on, modulo 23 hours */
    put(&p, in->mode, 3);
    put(&p, in->reason > 63u ? 63u : in->reason, 6);
    put(&p, in->battery_mv / 10u > 4095u ? 4095u : in->battery_mv / 10u, 12); /* 0.01 V */
    put(&p, (uint32_t)divided(in->att->heading_cd, 10), 18);            /* 0.1 deg, modulo 26214.4 */
    put_signed(&p, in->balance_roll_cd, 11);                            /* CT-14, 0.01 deg */
    put_signed(&p, in->balance_pitch_cd, 11);
    put(&p, fd.late, 3);
    queue(&p);
    fd.late = 0;
    fd.mode_told = in->mode;
    fd.state_told = true;
}

/* What the control law learned and is about (control_told_t): the link carries no byte more for it, it takes every other state frame's place. */
static void law_frame(const fast_in_t *in)
{
    const control_told_t *k = &in->told;
    packer_t p;
    begin(&p, KIND_LAW, 0);
    put(&p, k->phase > 15u ? 15u : k->phase, 4);
    put(&p, k->asked & 15u, 4);
    put(&p, k->age > 63u ? 63u : k->age, 6);
    put(&p, k->sweeps > 7u ? 7u : k->sweeps, 3);
    put_signed(&p, k->to_go, 12);
    put_signed(&p, k->plan_common, 8);
    put_signed(&p, k->plan_speed, 8);
    put(&p, k->grip, 8);
    put(&p, k->creep > 127u ? 127u : k->creep, 7);
    put(&p, k->stop_cost > 63u ? 63u : k->stop_cost, 6);
    put(&p, k->gentle > 15u ? 15u : k->gentle, 4);
    put(&p, k->strength > 63u ? 63u : k->strength, 6);
    put(&p, k->steering > 127u ? 127u : k->steering, 7);
    put(&p, k->tyre > 31u ? 31u : k->tyre, 5);
    queue(&p);
}

/* 2.3.0: a note for the app, in a frame that no fast data has (kind 2 with a count). false: no room now, or the fast data is off. */
bool fast_note(uint32_t tick, uint8_t what, uint8_t turn_variant, uint8_t drive_variant, int16_t a, int16_t b)
{
    packer_t p;
    if (fd.level == FAST_OFF || fd.count >= FAST_QUEUE) { return false; }
    begin(&p, 0, 0);
    p.frame[0] = BB_FRAME_NOTE;
    put(&p, tick, 24);
    put(&p, what & 15u, 4);
    put(&p, turn_variant & 15u, 4);
    put(&p, drive_variant & 15u, 4);
    put_signed(&p, a, 16);
    put_signed(&p, b, 16);
    put(&p, (uint32_t)what >> 4, 4); /* 3.1.0: the notes from 16 on; these bits were 0 until then */
    queue(&p);
    return true;
}

bool fast_law_due(uint32_t tick) { return tick % STATE_TICKS == 0u && ((tick / STATE_TICKS) & 1u) != 0u; }

void fast_tick(const fast_in_t *in)
{
    const uint8_t ticks = in->level == FAST_50 ? 4u : 8u;

    if (in->level != fd.level) { /* on, off or the other rate: what was summed is dropped, and off also what waits */
        const uint8_t head = fd.head, count = in->level == FAST_OFF ? 0u : fd.count;
        memset(&fd, 0, sizeof fd);
        fd.head = head;
        fd.count = count;
        fd.level = in->level;
    }
    if (fd.level == FAST_OFF) { return; }

    if (in->sample_late && fd.late < 7u) { fd.late++; }
    if (!fd.state_told || in->mode != fd.mode_told) { state_frame(in); }
    else if (fast_law_due(in->tick)) { law_frame(in); }
    else if (in->tick % STATE_TICKS == 0u) { state_frame(in); }

    fd.fly_a += in->enc_fly_a;
    fd.fly_b += in->enc_fly_b;
    fd.drive += in->enc_drive;
    fd.cmd_a += in->motors.fly_a;
    fd.cmd_b += in->motors.fly_b;
    fd.cmd_drive += in->motors.drive;
    fd.ticks++;
    if (in->tick % ticks != 0u) { return; }
    if (fd.ticks == ticks) { data_frame(in, ticks); }  /* the wheels' sums keep what their codes did not say */
    else { fd.fly_a = fd.fly_b = fd.drive = 0; }       /* the first stretch after it came on is short: no frame */
    fd.cmd_a = fd.cmd_b = fd.cmd_drive = 0;
    fd.ticks = 0;
}

uint16_t fast_take(uint8_t *dst, uint16_t max)
{
    uint16_t n = 0;
    while (fd.count > 0u && n + FAST_FRAME_SIZE <= max) {
        memcpy(dst + n, fd.queue[fd.head], FAST_FRAME_SIZE);
        fd.head = (uint8_t)((fd.head + 1u) % FAST_QUEUE);
        fd.count--;
        n = (uint16_t)(n + FAST_FRAME_SIZE);
    }
    return n;
}
